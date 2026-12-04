#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
XUANTAM PS99 v10.0 - ULTRA HEADLESS EDITION (PET SIMULATOR 99)
Chuyên cho Pet Sim 99 (place 8737899170, universe 3317771874) trên Cloud Phone (Redfinger / UGPhone)

Tính năng lõi + Siêu tối ưu v10:
- Hard-link Deduplication (.so / .vdex / .odex) giữa các clone: tiết kiệm ~35MB/tab ở 0% CPU
- Pre-launch ClientAppSettings.json FFlags + Runtime setfflag: chặn ngốn VRAM/RAM ngay từ lúc boot
- Đo RAM chuẩn Container Cgroup (v1/v2) + đo PSS thực tế qua smaps_rollup (không bị ảo như RSS)
- Lua Companion v10: PS99 PotatoMode, O(1) Fast-Class Stripping, tắt LocalScript/RenderStepped/Remote VFX,
  rút gọn Tween/Debris, Dynamic FPS Governor (15 FPS boot -> 8 FPS idle, khóa setfpscap)
- CPU Thread & Cgroup Scheduler: SCHED_IDLE cho Audio/Telemetry, nice +19 cho GPU/Render, ưu tiên Lua/Worker A-D
- Nhận diện Universe ID (farm mọi world không bị kéo về spawn) + Bắt ngắt kết nối tức thì + 1 lệnh su / nhịp
"""

import os
import sys
import re
import time
import json
import shlex
import atexit
import signal
import hashlib
import subprocess
import tempfile
from collections import deque

try:
    os.nice(10)
except Exception:
    pass

R = "\033[0m"
B = "\033[1m"
D = "\033[2m"
RED = "\033[91m"
GRN = "\033[92m"
YLW = "\033[93m"
CYN = "\033[96m"

VERSION = "10.0"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "xuantam_ps99_config.json")
OLD_CONFIG_FILE = os.path.join(BASE_DIR, "xuantam_config.json")
PID_FILES = (
    os.path.join(BASE_DIR, "xuantam_ps99.pid"),
    os.path.join(BASE_DIR, "xuantam_rejoin.pid"),
)
PS99_PLACE_ID = "8737899170"
PS99_UNIVERSE_ID = "3317771874"

# -700: LMKD không giết được, nhưng vẫn thấp quyền hơn system_server (-900)
GAME_OOM_ADJ = -700

DEFAULT_CONFIG = {
    "place_id": PS99_PLACE_ID,
    "universe_id": PS99_UNIVERSE_ID,
    "vip_server_link": "",
    "allowed_place_ids": [],
    "selected_packages": [],
    "check_interval": 8,
    "heartbeat_timeout": 60,
    "hard_timeout": 110,
    "join_grace": 150,
    "rejoin_cooldown": 25,
    "session_release_wait": 8,
    "launch_gap": 20,
    "auto_clean_ram_min": 4,
    "ram_gate": True,
    "tab_ram_mb": 1150,           # PSS thực tế sau tối ưu headless (~950-1250MB/tab)
    "ram_reserve_mb": 600,
    "ram_low_mb": 0,              # 0 = tự tính (8% RAM, tối thiểu 300MB)
    "ram_critical_mb": 0,         # 0 = tự tính (4% RAM, tối thiểu 250MB)
    "rss_restart_mb": 2400,       # khởi động lại tab nếu PSS vượt mức rò rỉ này, 0 = tắt
    "lite_mode": True,
    "fps_cap": 15,                # FPS tối đa khi mới vào game / teleport
    "idle_fps_cap": 8,            # FPS khi đã vào map ổn định (giảm mạnh CPU)
    "disable_3d": True,           # tắt render 3D + ẩn UI rác của game (giữ UI Hub/Delta)
    "dedup_libs": True,           # hard-link dùng chung libroblox.so / .vdex giữa các clone
    "cpu_quota_pct": 160,         # giới hạn CPU mỗi tab (160 = 1.6 core), 0 = không giới hạn
    "disable_phantom_killer": True,
}

BLOAT_PACKAGES = (
    "com.android.vending",
    "com.google.android.apps.photos",
    "com.google.android.youtube",
    "com.google.android.gm",
    "com.google.android.videos",
    "com.google.android.music",
    "com.google.android.apps.docs",
    "com.google.android.apps.turbo",
    "com.google.android.apps.wellbeing",
    "com.google.android.feedback",
)

HB_GLOBS = (
    "/sdcard/*/Workspace/xuantam_hb_*.json",
    "/sdcard/Android/data/*/files/*/Workspace/xuantam_hb_*.json",
    "/sdcard/Android/data/*/files/*/*/Workspace/xuantam_hb_*.json",
    "/sdcard/Android/data/*/files/Workspace/xuantam_hb_*.json",
    "/data/data/*/files/*/Workspace/xuantam_hb_*.json",
    "/data/data/*/files/*/*/Workspace/xuantam_hb_*.json",
    "/data/data/*/files/Workspace/xuantam_hb_*.json",
)

HB_SCRIPT = (
    "for f in " + " ".join(HB_GLOBS) + "; do "
    "[ -f \"$f\" ] || continue; "
    "IFS= read -r l < \"$f\" 2>/dev/null; "
    "printf '%s\\n' \"$l\"; "
    "done"
)

# Native FFlags bơm vào ClientAppSettings.json trước khi mở game (cắt bộ nhớ đồ họa từ C++ boot)
HEADLESS_CLIENT_FFLAGS = {
    "DFFlagDebugPauseVoxelizer": "True",
    "DFIntTextureCompositorActiveJobs": "0",
    "FFlagDisablePostFx": "True",
    "DFFlagTextureQualityOverrideEnabled": "True",
    "DFIntTextureQualityOverride": "0",
    "DFIntPerformanceControlTextureQualityBestUtility": "-1",
    "DFIntCSGLevelOfDetailSwitchingDistance": "0",
    "DFIntCSGLevelOfDetailSwitchingDistanceL12": "0",
    "DFIntCSGLevelOfDetailSwitchingDistanceL23": "0",
    "DFIntCSGLevelOfDetailSwitchingDistanceL34": "0",
    "FIntRenderShadowIntensity": "0",
    "FFlagDebugSkyGray": "True",
    "DFIntDebugFRMQualityLevelOverride": "1",
    "FIntRomarkStartWithGraphicQualityLevel": "1",
    "FFlagLuaAppEnableLowMemoryMode": "True",
    "FIntFRMMinGrassDistance": "0",
    "FIntFRMMaxGrassDistance": "0",
    "FIntRenderGrassDetailStrands": "0",
    "FIntTaskSchedulerAutoThreadLimit": "2",
    "FIntTaskSchedulerThreadMin": "1",
    "FIntSoundServiceMaxChannels": "1",
    "DFIntDebugDynamicRenderKiloPixels": "16",
    "DFIntTextureCompositorLowResFactor": "4",
    "FIntDebugTextureManagerSkipMips": "8",
    "FIntTerrainArraySliceSize": "0",
    "FIntMSAASampleCount": "0",
    "DFIntMaxFrameBufferSize": "1",
    "FIntRenderLocalLightUpdatesMax": "0",
    "FIntRenderLocalLightUpdatesMin": "0",
    "DFIntHttpCacheCleanMinFilesRequired": "1",
    "DFIntHttpCacheCleanMaxFilesToKeep": "0",
    "FIntRenderMaxShadowAtlasUsageBeforeDownscale": "0",
    "DFIntLocalizationTableAnalyticsSenderMaxBytes": "0",
    "FFlagDebugForceFutureIsBrightPhase1": "True",
    "FIntDebugForceMSAASamples": "0",
    "FFlagGlobalWindRendering": "False",
    "FFlagGlobalWindActivated": "False",
    "FIntTerrainOTAMaxTextureSize": "4",
    "FIntRenderLocalLightFadeInMs": "0",
    "DFFlagDebugRenderForceTechnologyVoxel": "True",
    "DFIntAssetPreloading": "0",
    "DFIntNumAssetsMaxToPreload": "0",
    "FFlagPreloadAllFonts": "False",
    "FFlagPreloadMinimalFonts": "True",
    "DFIntMaxMissedWorldStepsRemembered": "1",
    "FFlagDebugDisableTelemetryEphemeralCounter": "True",
    "FFlagDebugDisableTelemetryEphemeralStat": "True",
    "FFlagDebugDisableTelemetryEventIngest": "True",
    "FFlagDebugDisableTelemetryPoint": "True",
    "FFlagDebugDisableTelemetryV2Counter": "True",
    "FFlagDebugDisableTelemetryV2Event": "True",
    "FFlagDebugDisableTelemetryV2Stat": "True",
}


# ----------------------------------------------------------------------------
# Single instance
# ----------------------------------------------------------------------------
def _remove_pid_file():
    try:
        with open(PID_FILES[0], "r") as f:
            if int(f.read().strip()) == os.getpid():
                os.remove(PID_FILES[0])
    except Exception:
        pass


def enforce_single_instance():
    me = os.getpid()
    for pf in PID_FILES:
        try:
            with open(pf, "r") as f:
                old = int(f.read().strip())
            if old != me:
                with open(f"/proc/{old}/cmdline", "rb") as f:
                    cmdline = f.read()
                if b"xuantam" in cmdline:
                    os.kill(old, signal.SIGKILL)
                    time.sleep(0.3)
        except Exception:
            pass
    try:
        with open(PID_FILES[0], "w") as f:
            f.write(str(me))
    except Exception:
        pass
    atexit.register(_remove_pid_file)


# ----------------------------------------------------------------------------
# Lua companion v10 (Heartbeat + Disconnect Detect + Ultra Headless PS99)
# ----------------------------------------------------------------------------
LUA_TEMPLATE = r"""-- [[ XUANTAM PS99 v10.0 - HEARTBEAT + DISCONNECT DETECT + ULTRA HEADLESS ]]
local LITE = __LITE__
local FPS_CAP = __FPS__
local IDLE_FPS_CAP = __IDLE_FPS__
local DISABLE_3D = __D3D__

local RUN_ID = 0
if getgenv then
    getgenv().__XUANTAM_HEADLESS_RUN = (tonumber(getgenv().__XUANTAM_HEADLESS_RUN) or 0) + 1
    RUN_ID = getgenv().__XUANTAM_HEADLESS_RUN
end
local function isCurrentRun()
    return (not getgenv) or (getgenv().__XUANTAM_HEADLESS_RUN == RUN_ID)
end

local fpsBoostUntil = os.clock() + 140
local function currentFpsCap()
    if IDLE_FPS_CAP >= FPS_CAP or os.clock() < fpsBoostUntil then
        return FPS_CAP
    end
    return IDLE_FPS_CAP
end

local function applyFastFlags()
    if not setfflag then return end
    local FFLAGS = {
        {"DFFlagDebugPauseVoxelizer", "DebugPauseVoxelizer", "true"},
        {"DFIntTextureCompositorActiveJobs", "TextureCompositorActiveJobs", "0"},
        {"FFlagDisablePostFx", "DisablePostFx", "true"},
        {"DFFlagTextureQualityOverrideEnabled", "TextureQualityOverrideEnabled", "true"},
        {"DFIntTextureQualityOverride", "TextureQualityOverride", "0"},
        {"DFIntPerformanceControlTextureQualityBestUtility", "PerformanceControlTextureQualityBestUtility", "-1"},
        {"DFIntCSGLevelOfDetailSwitchingDistance", "CSGLevelOfDetailSwitchingDistance", "0"},
        {"FIntRenderShadowIntensity", "RenderShadowIntensity", "0"},
        {"FFlagDebugSkyGray", "DebugSkyGray", "true"},
        {"DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1"},
        {"FFlagLuaAppEnableLowMemoryMode", "LuaAppEnableLowMemoryMode", "true"},
        {"FIntFRMMinGrassDistance", "FRMMinGrassDistance", "0"},
        {"FIntFRMMaxGrassDistance", "FRMMaxGrassDistance", "0"},
        {"FIntRenderGrassDetailStrands", "RenderGrassDetailStrands", "0"},
        {"FIntTaskSchedulerAutoThreadLimit", "TaskSchedulerAutoThreadLimit", "2"},
        {"DFIntTaskSchedulerTargetFps", "TaskSchedulerTargetFps", tostring(FPS_CAP)},
        {"FIntSoundServiceMaxChannels", "SoundServiceMaxChannels", "1"},
        {"DFIntDebugDynamicRenderKiloPixels", "DebugDynamicRenderKiloPixels", "16"},
        {"FIntMSAASampleCount", "MSAASampleCount", "0"},
        {"DFIntMaxFrameBufferSize", "MaxFrameBufferSize", "1"},
        {"FIntRenderLocalLightUpdatesMax", "RenderLocalLightUpdatesMax", "0"},
        {"FIntRenderLocalLightUpdatesMin", "RenderLocalLightUpdatesMin", "0"},
        {"FIntRenderMaxShadowAtlasUsageBeforeDownscale", "RenderMaxShadowAtlasUsageBeforeDownscale", "0"},
        {"FFlagGlobalWindRendering", "GlobalWindRendering", "false"},
        {"FFlagGlobalWindActivated", "GlobalWindActivated", "false"},
        {"FIntTerrainOTAMaxTextureSize", "TerrainOTAMaxTextureSize", "4"},
        {"DFIntTextureCompositorLowResFactor", "TextureCompositorLowResFactor", "4"},
        {"FIntDebugTextureManagerSkipMips", "DebugTextureManagerSkipMips", "8"},
        {"DFFlagDebugRenderForceTechnologyVoxel", "DebugRenderForceTechnologyVoxel", "true"},
        {"DFIntAssetPreloading", "AssetPreloading", "0"},
        {"DFIntNumAssetsMaxToPreload", "NumAssetsMaxToPreload", "0"},
        {"FFlagPreloadAllFonts", "PreloadAllFonts", "false"},
        {"FFlagPreloadMinimalFonts", "PreloadMinimalFonts", "true"},
        {"DFIntMaxMissedWorldStepsRemembered", "MaxMissedWorldStepsRemembered", "1"},
    }
    for _, item in ipairs(FFLAGS) do
        pcall(setfflag, item[2], item[3])
        pcall(setfflag, item[1], item[3])
    end
end

local function enforceFpsGovernor()
    if not LITE then return end
    local g = getgenv and getgenv() or nil
    local capNow = currentFpsCap()
    local rawCap = (g and g.__XUANTAM_ORIG_SETFPSCAP) or setfpscap
    if g and type(rawCap) == "function" then
        g.__XUANTAM_ORIG_SETFPSCAP = rawCap
        g.__XUANTAM_FPS_CAP = capNow
        if not g.__XUANTAM_FPS_WRAPPED or g.setfpscap ~= g.__XUANTAM_FPS_WRAPPER then
            local wrapper = function(n)
                local cap = tonumber(g.__XUANTAM_FPS_CAP) or 0
                local v = tonumber(n) or cap
                if cap > 0 and (v <= 0 or v > cap) then
                    v = cap
                end
                return rawCap(v)
            end
            g.__XUANTAM_FPS_WRAPPER = wrapper
            g.__XUANTAM_FPS_WRAPPED = true
            pcall(function() g.setfpscap = wrapper end)
        end
    end
    if type(rawCap) == "function" then
        pcall(rawCap, capNow)
    end
end

local function applyImmediateCaps()
    if not LITE then return end
    applyFastFlags()
    enforceFpsGovernor()
    pcall(function()
        settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
        settings().Rendering.MeshPartDetailLevel = Enum.MeshPartDetailLevel.Level01
    end)
    pcall(function()
        local ugs = UserSettings():GetService("UserGameSettings")
        ugs.MasterVolume = 0
        ugs.SavedQualityLevel = Enum.SavedQualitySetting.QualityLevel1
    end)
    if DISABLE_3D then
        pcall(function() game:GetService("RunService"):Set3dRenderingEnabled(false) end)
    end
    pcall(function()
        local ws = game:GetService("Workspace")
        local lt = game:GetService("Lighting")
        if sethiddenproperty then
            pcall(sethiddenproperty, lt, "Technology", Enum.Technology.Compatibility)
            pcall(sethiddenproperty, ws, "InterpolationThrottling", Enum.InterpolationThrottlingMode.Enabled)
            pcall(sethiddenproperty, ws, "MeshPartHeadsAndAccessories", Enum.MeshPartHeadsAndAccessories.Disabled)
        end
    end)
    pcall(function()
        game:GetService("StarterGui"):SetCoreGuiEnabled(Enum.CoreGuiType.All, false)
    end)
end

-- Áp dụng FFlags + 3D Off ngay lập tức ở 0s
applyImmediateCaps()

task.spawn(function()
    if not game:IsLoaded() then
        game.Loaded:Wait()
    end
    applyImmediateCaps()
    task.wait(1.5)

    local Players = game:GetService("Players")
    local VirtualUser = game:GetService("VirtualUser")
    local HttpService = game:GetService("HttpService")
    local GuiService = game:GetService("GuiService")
    local RunService = game:GetService("RunService")
    local Lighting = game:GetService("Lighting")
    local Workspace = game:GetService("Workspace")
    local ReplicatedStorage = game:GetService("ReplicatedStorage")
    local SoundService = game:GetService("SoundService")
    local TweenService = game:GetService("TweenService")
    local Debris = game:GetService("Debris")
    local CoreGuiSvc = game:GetService("CoreGui")

    local LocalPlayer = Players.LocalPlayer
    while not LocalPlayer do
        task.wait(0.5)
        LocalPlayer = Players.LocalPlayer
    end

    local USER_ID = tostring(LocalPlayer.UserId)
    local HB_FILE = "xuantam_hb_" .. USER_ID .. ".json"

    -- Anti-AFK
    pcall(function()
        LocalPlayer.Idled:Connect(function()
            VirtualUser:CaptureController()
            VirtualUser:ClickButton2(Vector2.new(0, 0))
        end)
    end)

    -- Phát hiện ngắt kết nối (kick / server update / mất mạng)
    local dc_flag, dc_code = false, ""
    pcall(function()
        GuiService.ErrorMessageChanged:Connect(function(msg)
            local code = ""
            pcall(function() code = tostring(GuiService:GetErrorCode()) end)
            if msg ~= nil and msg ~= "" and string.find(code, "Disconnect", 1, true) then
                dc_flag = true
                dc_code = code
            end
        end)
    end)

    -- Tăng FPS tạm thời khi Teleport để load map nhanh rồi tự hạ về IDLE_FPS_CAP
    pcall(function()
        LocalPlayer.OnTeleport:Connect(function(tpState)
            if tpState == Enum.TeleportState.Started or tpState == Enum.TeleportState.InProgress then
                fpsBoostUntil = os.clock() + 90
                enforceFpsGovernor()
                if LITE and DISABLE_3D then
                    pcall(function() RunService:Set3dRenderingEnabled(false) end)
                end
            end
        end)
    end)

    -- Ultra Headless Mode (PS99-Safe)
    if LITE then
        task.spawn(function()
            -- 1. Bật PotatoMode gốc của PS99 (tắt sinh VFX breakable/orb/egg từ nguồn)
            pcall(function()
                local lib = ReplicatedStorage:FindFirstChild("Library")
                local varsInst = lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables")))
                if varsInst and varsInst:IsA("ModuleScript") then
                    local okV, vars = pcall(require, varsInst)
                    if okV and type(vars) == "table" then
                        vars.PotatoMode = true
                    end
                end
            end)

            -- 2. Rút gọn Tween & Debris hiệu ứng (bảo vệ nhân vật & UI Hub)
            if hookfunction and newcclosure and getgenv and not getgenv().__XUANTAM_TWEEN_HOOKED then
                getgenv().__XUANTAM_TWEEN_HOOKED = true
                pcall(function()
                    local origCreate
                    origCreate = hookfunction(TweenService.Create, newcclosure(function(self, obj, info, props, ...)
                        if typeof(info) == "TweenInfo" and typeof(obj) == "Instance" then
                            local skip = obj:IsA("ValueBase") or obj:IsA("Camera") or obj:IsA("Humanoid") or obj.Name == "HumanoidRootPart"
                            local ch = Players.LocalPlayer and Players.LocalPlayer.Character
                            if not skip and ch and (obj == ch or obj:IsDescendantOf(ch)) then skip = true end
                            if not skip and obj:IsDescendantOf(CoreGuiSvc) then skip = true end
                            if not skip and gethui then
                                local okH, hui = pcall(gethui)
                                if okH and typeof(hui) == "Instance" and obj:IsDescendantOf(hui) then skip = true end
                            end
                            if not skip and (info.Time > 0.01 or info.RepeatCount ~= 0) then
                                info = TweenInfo.new(0.001, info.EasingStyle, info.EasingDirection, 0, false, 0)
                            end
                        end
                        return origCreate(self, obj, info, props, ...)
                    end))
                end)
                pcall(function()
                    local origAddItem
                    origAddItem = hookfunction(Debris.AddItem, newcclosure(function(self, item, lifetime, ...)
                        if typeof(item) == "Instance" then
                            local ch = Players.LocalPlayer and Players.LocalPlayer.Character
                            local isLocalChar = ch and (item == ch or item:IsDescendantOf(ch))
                            if not isLocalChar and (item:IsA("ParticleEmitter") or item:IsA("Sound")
                                or item:IsA("Explosion") or item:IsA("BillboardGui") or item:IsA("SurfaceGui")
                                or item:IsA("Beam") or item:IsA("Trail") or item:IsA("Light")) then
                                local lt = tonumber(lifetime) or 0
                                if lt > 0.05 then lifetime = 0.05 end
                            end
                        end
                        return origAddItem(self, item, lifetime, ...)
                    end))
                end)
            end

            -- 3. Whitelist core PS99 để tắt an toàn LocalScript / RenderStepped / Remote VFX
            local VISUAL_PATTERNS = {
                "eggopeningfrontend", "egg opening", "guifx", "worldfx", "machine animations",
                "vfx", "turkeyfx", "particle", "sound", "music", "ambient", "footstep",
                "minimap", "balloon", "rainbow trail", "arrow3d", "arrowpointer", "shake",
                "firework", "confetti", "wings hud", "ultimates hud", "leveling xp bar",
                "bottom buttons", "achievements", "weather", "popup", "toast", "banner",
                "lighting manager", "card flashing", "player statues", "mini leaderboards",
                "spawn leaderboards", "league leaderboards", "join event sidebar",
                "misc.water", "tilevisibility", "clientboat", "adddebris",
                "cameramodule", "dynamicthumbstick", "touchjump", "statue", "emote", "splash",
            }
            local CORE_WHITELIST = {
                "breakablefrontend", "leaderboardcmds", "tabcontroller", "instancingcmds",
                "clientplot", "plotcmds", "playerpet", "custompet", "petcmds", "petnetworking",
                "eggcmds", "customeggscmds", "eventupgradecmds", "machinecmds", "machines.",
                "boostcmds", "fruitcmds", "potioncmds", "enchantcmds", "lootboxcmds", "sprinklercmds",
                "presentcmds", "settingscmds", "currencycmds", "daycarecmds", "inventorycmds",
                "rapcmds", "globalexistcmds", "autofarmcmds", "orbcmds", "variables",
                "signal", "fflags", "auto tapper", "auto farm", "auto hatch", "autobreak",
                "network", "save", "smartcache", "clientlootable", "breakables", "orbs",
                "lootbags", "zone", "rebirth", "mastery", "quest", "merchant", "vending",
                "ultimate", "upgrade", "pad", "teleport", "pickup", "collect", "clan",
                "rank", "mining", "digsite", "fishing", "tycoon", "event", "boss", "hunt",
                "mail", "cannon", "arena", "island", "pass", "craft", "fusion", "gift",
                "mysterystorecmds", "buffcmds", "flexibleflagcmds", "foreverpacks", "hoverboard",
            }

            local function matchesAny(str, list)
                local low = string.lower(tostring(str or ""))
                for _, pat in ipairs(list) do
                    if low:find(pat, 1, true) then return true end
                end
                return false
            end

            local function isProtectedCore(str)
                local low = string.lower(tostring(str or ""))
                if low:find("eggopening", 1, true) or low:find("egg opening", 1, true)
                    or low:find("player statues", 1, true) or low:find("cameramodule", 1, true) then
                    return false
                end
                if low:find("controlmodule", 1, true) then return true end
                return matchesAny(low, CORE_WHITELIST)
            end

            local function pruneVisualScriptsAndLoops()
                pcall(function()
                    local ps = LocalPlayer:FindFirstChildOfClass("PlayerScripts")
                    if not ps then return end
                    for _, inst in ipairs(ps:GetDescendants()) do
                        if inst:IsA("LocalScript") and not inst.Disabled then
                            local full = inst:GetFullName()
                            if not isProtectedCore(full) and matchesAny(full, VISUAL_PATTERNS) then
                                pcall(function() inst.Disabled = true end)
                            end
                        end
                    end
                end)

                if getconnections then
                    local function scanSignal(sig, needVisualName)
                        if not sig then return end
                        local okC, conns = pcall(getconnections, sig)
                        if not okC or not conns then return end
                        for _, c in ipairs(conns) do
                            pcall(function()
                                if not c or not c.Enabled or not c.Function then return end
                                if iscclosure and iscclosure(c.Function) then return end
                                local okS, src = pcall(function() return debug and debug.info and debug.info(c.Function, "s") end)
                                if not okS or type(src) ~= "string" then return end
                                local isClient = src:find("^ReplicatedStorage%.") or src:find("^Players%.") or src:find("^StarterPlayer%.")
                                if not isClient or isProtectedCore(src) then return end
                                if needVisualName and not matchesAny(src, VISUAL_PATTERNS) then return end
                                c:Disable()
                            end)
                        end
                    end
                    scanSignal(RunService.RenderStepped, false)
                    pcall(function() if RunService.PreRender then scanSignal(RunService.PreRender, false) end end)
                    scanSignal(RunService.Heartbeat, true)
                    scanSignal(RunService.Stepped, true)
                end
            end

            local function muteVisualRemotes()
                if not getconnections then return end
                local fxPats = {"vfx", "fx", "effect", "sound", "audio", "music", "particle", "notification", "popup", "shake", "firework", "confetti", "explosion"}
                pcall(function()
                    local net = ReplicatedStorage:FindFirstChild("Network")
                    if not net then return end
                    local eggAnim = net:FindFirstChild("Eggs_PlayOpenAnimation")
                    if eggAnim and eggAnim:IsA("RemoteEvent") then
                        eggAnim.OnClientEvent:Connect(function() end)
                    end
                    for _, inst in ipairs(net:GetChildren()) do
                        if inst:IsA("RemoteEvent") and matchesAny(inst.Name, fxPats) then
                            local okC, conns = pcall(getconnections, inst.OnClientEvent)
                            if okC and conns then
                                for _, c in ipairs(conns) do
                                    pcall(function()
                                        if c and c.Enabled and c.Function and not (iscclosure and iscclosure(c.Function)) then
                                            local okS, src = pcall(function() return debug and debug.info and debug.info(c.Function, "s") end)
                                            if okS and type(src) == "string" and not isProtectedCore(src) then
                                                c:Disable()
                                            end
                                        end
                                    end)
                                end
                            end
                        end
                    end
                end)
            end

            -- 4. Tắt Lighting, Terrain, Sound, ScreenGui rác (giữ UI Hub/Xuantam/Kaitun/Delta)
            local function isProtectedGui(sg)
                local low = string.lower(sg.Name)
                return low:find("xuantam", 1, true) ~= nil
                    or low:find("kaitun", 1, true) ~= nil
                    or low:find("hub", 1, true) ~= nil
                    or low:find("delta", 1, true) ~= nil
                    or low:find("oneclick", 1, true) ~= nil
            end

            local function mutePlayerGuis()
                pcall(function()
                    local pg = LocalPlayer:FindFirstChildOfClass("PlayerGui")
                    if not pg then return end
                    for _, sg in ipairs(pg:GetChildren()) do
                        if sg:IsA("ScreenGui") and DISABLE_3D and not isProtectedGui(sg) then
                            pcall(function() sg.Enabled = false end)
                        end
                    end
                end)
            end

            pcall(function()
                Lighting.GlobalShadows = false
                Lighting.FogEnd = 9e9
                Lighting.Brightness = 0
                for _, c in ipairs(Lighting:GetChildren()) do
                    if c:IsA("PostEffect") or c:IsA("Clouds") then
                        c.Enabled = false
                    elseif c:IsA("Atmosphere") then
                        c.Density = 0; c.Glare = 0; c.Haze = 0
                    end
                end
            end)
            pcall(function()
                local t = Workspace:FindFirstChildOfClass("Terrain")
                if t then
                    t.WaterWaveSize = 0
                    t.WaterWaveSpeed = 0
                    t.WaterReflectance = 0
                    t.WaterTransparency = 1
                    pcall(function() t.Decoration = false end)
                end
            end)
            pcall(function()
                SoundService.AmbientReverb = Enum.ReverbType.NoReverb
                for _, s in ipairs(SoundService:GetDescendants()) do
                    if s:IsA("Sound") then s.Volume = 0; s:Stop() end
                end
            end)

            -- 5. O(1) Fast-Class Stripping (không pcall thừa trên Orb/Part thông thường)
            local STRIP_FAST = {
                ParticleEmitter = true, Trail = true, Beam = true, Fire = true, Smoke = true, Sparkles = true,
                Decal = true, Texture = true, Sound = true, BillboardGui = true, SurfaceGui = true,
                PointLight = true, SpotLight = true, SurfaceLight = true, Explosion = true, Highlight = true,
                SpecialMesh = true, MeshPart = true, Shirt = true, Pants = true, ShirtGraphic = true,
                CharacterMesh = true, ViewportFrame = true, VideoFrame = true, Animator = true,
                SurfaceAppearance = true, WrapLayer = true, WrapTarget = true,
            }
            local STRIP_INIT = {
                Part = true, WedgePart = true, CornerWedgePart = true, TrussPart = true, UnionOperation = true,
            }
            for k, v in pairs(STRIP_FAST) do STRIP_INIT[k] = v end

            local function strip(o)
                local cls = o.ClassName
                if cls == "ParticleEmitter" then
                    o.Enabled = false; o.Rate = 0; o.Texture = ""; o:Clear()
                elseif cls == "Trail" or cls == "Beam" then
                    o.Enabled = false; o.Texture = ""
                elseif cls == "Fire" or cls == "Smoke" or cls == "Sparkles" or cls == "SurfaceGui" then
                    o.Enabled = false
                elseif cls == "BillboardGui" then
                    o.Enabled = false; o.MaxDistance = 1
                elseif cls == "Decal" or cls == "Texture" then
                    o.Transparency = 1; o.Texture = ""
                elseif cls == "Sound" then
                    o.Volume = 0; o:Stop(); o.SoundId = ""
                elseif cls == "PointLight" or cls == "SpotLight" or cls == "SurfaceLight" then
                    o.Enabled = false; o.Brightness = 0
                elseif cls == "Highlight" then
                    o.Enabled = false; o.FillTransparency = 1; o.OutlineTransparency = 1
                elseif cls == "MeshPart" or cls == "Part" or cls == "WedgePart" or cls == "CornerWedgePart" or cls == "TrussPart" or cls == "UnionOperation" then
                    o.Material = Enum.Material.SmoothPlastic
                    o.Reflectance = 0
                    o.CastShadow = false
                    if cls == "MeshPart" then
                        pcall(function() o.TextureID = "" end)
                    end
                elseif cls == "SpecialMesh" then
                    pcall(function() o.TextureId = "" end)
                elseif cls == "SurfaceAppearance" and sethiddenproperty then
                    for _, prop in ipairs({"ColorMap", "MetalnessMap", "NormalMap", "RoughnessMap"}) do
                        pcall(sethiddenproperty, o, prop, "")
                    end
                elseif cls == "Shirt" then
                    o.ShirtTemplate = ""
                elseif cls == "Pants" then
                    o.PantsTemplate = ""
                elseif cls == "ShirtGraphic" then
                    o.Graphic = ""
                elseif cls == "ViewportFrame" or cls == "VideoFrame" then
                    o.Visible = false
                elseif cls == "Animator" then
                    local ch = LocalPlayer and LocalPlayer.Character
                    if not (ch and o:IsDescendantOf(ch)) then
                        for _, trk in ipairs(o:GetPlayingAnimationTracks()) do
                            pcall(function() trk:Stop(0) end)
                        end
                    end
                end
            end

            local function muteOtherPlayers()
                pcall(function()
                    for _, plr in ipairs(Players:GetPlayers()) do
                        if plr ~= LocalPlayer and plr.Character then
                            for _, inst in ipairs(plr.Character:GetDescendants()) do
                                if inst:IsA("Accessory") or inst:IsA("Hat") or inst:IsA("Shirt") or inst:IsA("Pants")
                                    or inst:IsA("CharacterMesh") or inst:IsA("SurfaceAppearance") then
                                    pcall(function() inst:Destroy() end)
                                elseif inst:IsA("BasePart") then
                                    inst.Transparency = 1
                                end
                            end
                        end
                    end
                end)
            end

            mutePlayerGuis()
            pruneVisualScriptsAndLoops()
            muteVisualRemotes()
            muteOtherPlayers()

            local n = 0
            for _, o in ipairs(Workspace:GetDescendants()) do
                if STRIP_INIT[o.ClassName] then
                    pcall(strip, o)
                    n = n + 1
                    if n % 300 == 0 then task.wait() end
                end
            end

            Workspace.DescendantAdded:Connect(function(o)
                if STRIP_FAST[o.ClassName] and isCurrentRun() then
                    pcall(strip, o)
                end
            end)

            Players.PlayerAdded:Connect(function(plr)
                plr.CharacterAdded:Connect(function()
                    task.wait(1.5)
                    if isCurrentRun() then muteOtherPlayers() end
                end)
            end)

            pcall(function()
                local pg = LocalPlayer:FindFirstChildOfClass("PlayerGui")
                if pg and DISABLE_3D then
                    pg.ChildAdded:Connect(function(sg)
                        if isCurrentRun() and sg:IsA("ScreenGui") and not isProtectedGui(sg) then
                            pcall(function() sg.Enabled = false end)
                        end
                    end)
                end
            end)

            -- Quét lại 1 lần sau 25s để bắt các listener muộn của PS99
            task.delay(25, function()
                if not isCurrentRun() then return end
                pruneVisualScriptsAndLoops()
                muteVisualRemotes()
                mutePlayerGuis()
            end)
        end)
    end

    -- Heartbeat + giữ khóa FPS/3D nhẹ nhàng
    local tickCount = 0
    while isCurrentRun() do
        tickCount = tickCount + 1
        if LITE then
            enforceFpsGovernor()
            if DISABLE_3D then
                pcall(function() RunService:Set3dRenderingEnabled(false) end)
            end
        end
        pcall(function()
            if writefile then
                writefile(HB_FILE, HttpService:JSONEncode({
                    user_id = USER_ID,
                    username = LocalPlayer.Name,
                    place_id = tostring(game.PlaceId),
                    game_id = tostring(game.GameId),
                    dc = dc_flag,
                    err = dc_code,
                    timestamp = os.time()
                }))
            end
        end)
        task.wait(8)
    end
end)
"""


def build_lua_companion(cfg):
    try:
        fps = max(5, min(60, int(cfg.get("fps_cap", 15))))
    except Exception:
        fps = 15
    try:
        idle_fps = max(5, min(fps, int(cfg.get("idle_fps_cap", 8))))
    except Exception:
        idle_fps = min(fps, 8)
    return (
        LUA_TEMPLATE
        .replace("__LITE__", "true" if cfg.get("lite_mode", True) else "false")
        .replace("__FPS__", str(fps))
        .replace("__IDLE_FPS__", str(idle_fps))
        .replace("__D3D__", "true" if cfg.get("disable_3d", True) else "false")
    )


def build_fflags_json(cfg):
    flags = dict(HEADLESS_CLIENT_FFLAGS)
    try:
        fps = max(8, min(60, int(cfg.get("fps_cap", 15))))
    except Exception:
        fps = 15
    flags["DFIntTaskSchedulerTargetFps"] = str(fps)
    return json.dumps(flags, indent=2) + "\n"


# ----------------------------------------------------------------------------
# System helper (Container-Aware RAM + PSS + 1-shot Snapshot)
# ----------------------------------------------------------------------------
class SystemHelper:
    def __init__(self):
        self.is_uid0 = hasattr(os, "geteuid") and os.geteuid() == 0
        self.has_root = self._check_root()
        self._cg_path = None
        self._cg_kind = None

    def _check_root(self):
        if self.is_uid0:
            return True
        try:
            res = subprocess.run(
                ["su", "-c", "id"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=4,
            )
            return "uid=0" in res.stdout
        except Exception:
            return False

    def run(self, cmd, root=True, timeout=12):
        try:
            if self.is_uid0 or not root or not self.has_root:
                proc = subprocess.run(
                    cmd,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=timeout,
                )
            else:
                proc = subprocess.run(
                    ["su", "-c", cmd],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=timeout,
                )
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
        except Exception as e:
            return -1, "", str(e)

    def _read_cgroup_limit_usage_mb(self, host_tot_mb):
        """Đọc giới hạn RAM thực tế của container (Redfinger/UGPhone/LXC) nếu có."""
        min_b = 512 * 1048576
        max_b = 512 * 1024 * 1048576
        cands = (
            ("/sys/fs/cgroup/memory", "v1"),
            ("/dev/memcg", "v1"),
            ("/sys/fs/cgroup", "v2"),
        )
        for path, kind in cands:
            try:
                if kind == "v1":
                    lim_f = os.path.join(path, "memory.limit_in_bytes")
                    use_f = os.path.join(path, "memory.usage_in_bytes")
                    if not os.path.isfile(lim_f):
                        continue
                    with open(lim_f, "r") as f:
                        lim_s = f.read().strip()
                    with open(use_f, "r") as f:
                        use_s = f.read().strip()
                    if not lim_s.isdigit() or not use_s.isdigit():
                        continue
                    lim_b, use_b = int(lim_s), int(use_s)
                    if not (min_b <= lim_b < max_b):
                        continue
                    lim_mb = lim_b // 1048576
                    if host_tot_mb > 0 and lim_mb > host_tot_mb:
                        continue
                    # Trừ cache có thể thu hồi trong memory.stat
                    reclaim_b = 0
                    stat_f = os.path.join(path, "memory.stat")
                    if os.path.isfile(stat_f):
                        st = {}
                        with open(stat_f, "r") as f:
                            for ln in f:
                                p = ln.split()
                                if len(p) >= 2 and p[1].isdigit():
                                    st[p[0]] = int(p[1])
                        cache_b = st.get("total_cache", st.get("cache", 0))
                        shmem_b = st.get("total_shmem", st.get("shmem", 0))
                        reclaim_b = max(0, cache_b - shmem_b)
                    used_mb = max(0, min(lim_mb, (use_b - reclaim_b) // 1048576))
                    return lim_mb, used_mb
                else:
                    lim_f = os.path.join(path, "memory.max")
                    cur_f = os.path.join(path, "memory.current")
                    if not os.path.isfile(lim_f):
                        continue
                    with open(lim_f, "r") as f:
                        lim_s = f.read().strip()
                    with open(cur_f, "r") as f:
                        cur_s = f.read().strip()
                    if not lim_s.isdigit() or not cur_s.isdigit():
                        continue
                    lim_b, cur_b = int(lim_s), int(cur_s)
                    if not (min_b <= lim_b < max_b):
                        continue
                    lim_mb = lim_b // 1048576
                    if host_tot_mb > 0 and lim_mb > host_tot_mb:
                        continue
                    used_mb = max(0, min(lim_mb, cur_b // 1048576))
                    return lim_mb, used_mb
            except Exception:
                continue
        return 0, 0

    def get_ram_info(self):
        """Trả về (total_mb, used_mb, avail_mb, pct, swap_free_mb) chuẩn xác cả trong LXC/Redfinger."""
        meminfo = {}
        try:
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        meminfo[parts[0].rstrip(":")] = int(parts[1])
        except Exception:
            return 0, 0, 0, 0.0, 0

        tot_kb = meminfo.get("MemTotal", 0)
        if tot_kb <= 0:
            return 0, 0, 0, 0.0, 0

        # Chặn giá trị MemAvailable bị leak từ máy chủ trong LXC container
        reclaim_bound_kb = (
            meminfo.get("MemFree", 0)
            + meminfo.get("Buffers", 0)
            + max(0, meminfo.get("Cached", 0) - meminfo.get("Shmem", 0))
            + meminfo.get("SReclaimable", 0)
        )
        if "MemAvailable" in meminfo:
            avail_kb = meminfo["MemAvailable"]
            if "MemFree" in meminfo and any(k in meminfo for k in ("Cached", "Buffers", "SReclaimable")):
                avail_kb = min(avail_kb, reclaim_bound_kb)
            if "AnonPages" in meminfo:
                anon_bound_kb = max(0, tot_kb - meminfo["AnonPages"] - meminfo.get("SUnreclaim", 0))
                avail_kb = min(avail_kb, anon_bound_kb)
        else:
            avail_kb = reclaim_bound_kb

        avail_kb = max(0, min(tot_kb, avail_kb))
        total_mb = tot_kb // 1024
        avail_mb = avail_kb // 1024
        used_mb = max(0, total_mb - avail_mb)
        swap_free_mb = meminfo.get("SwapFree", 0) // 1024

        cg_lim, cg_used = self._read_cgroup_limit_usage_mb(total_mb)
        if cg_lim > 0 and cg_lim < total_mb:
            total_mb = cg_lim
            used_mb = cg_used
            avail_mb = max(0, cg_lim - cg_used)

        pct = round((used_mb / total_mb) * 100, 1) if total_mb > 0 else 0.0
        return total_mb, used_mb, avail_mb, pct, swap_free_mb

    def get_cpu_load(self):
        try:
            with open("/proc/loadavg", "r") as f:
                return float(f.read().split()[0])
        except Exception:
            return 0.0

    def detect_clones(self):
        packages = set()
        keywords = (
            "roblox", "noka", "delta", "codex", "fluxus", "arceus",
            "hydrogen", "vega", "krnl", "trigon", "evon", "zam",
        )
        excluded = ("termux", "vmos", "redfinger", "ugphone", "cloudphone", "repair")

        scan_script = """
        pm list packages 2>/dev/null
        echo "===DATA==="
        ls -d /data/data/*/files/appData 2>/dev/null
        """
        rc, out, _ = self.run(scan_script, root=True, timeout=10)
        if rc == 0 and out:
            sec = "PKG"
            for line in out.splitlines():
                line = line.strip()
                if not line:
                    continue
                if line == "===DATA===":
                    sec = "DATA"
                    continue
                if sec == "PKG":
                    pkg = line.replace("package:", "").strip()
                    low = pkg.lower()
                    if any(k in low for k in keywords) and not any(x in low for x in excluded):
                        packages.add(pkg)
                elif sec == "DATA":
                    parts = line.split("/")
                    if len(parts) >= 4 and "." in parts[3]:
                        packages.add(parts[3].strip())
        return sorted(list(packages))

    def short_name(self, pkg):
        low = pkg.lower()
        nums = re.findall(r"\d+", pkg)
        suf = f"-{nums[-1]}" if nums else ""
        for tag, label in (("noka", "Noka"), ("zam", "Zam"), ("delta", "Delta"), ("codex", "Codex")):
            if tag in low:
                return f"{label}{suf}"
        if pkg == "com.roblox.client":
            return "Roblox"
        short = pkg.split(".")[-1]
        return f"{short[:8]}{suf}" if suf and not short.endswith(nums[-1]) else short[:10]

    def snapshot(self, packages):
        """1 lệnh su duy nhất: lấy PID + RSS + PSS thực (smaps_rollup) + toàn bộ file nhịp tim."""
        pkg_grep = "|".join(re.escape(p) for p in packages)
        script = (
            "ps -A -o PID,RSS,ARGS 2>/dev/null || ps -o PID,RSS,NAME 2>/dev/null; "
            "echo '===PSS==='; "
            f"for p in $(ps -A -o PID,ARGS 2>/dev/null | grep -E '{pkg_grep}' | grep -v grep | awk '{{print $1}}'); do "
            "  pss=$(awk '/^Pss:/{print $2; exit}' \"/proc/$p/smaps_rollup\" 2>/dev/null); "
            "  [ -n \"$pss\" ] && echo \"$p $pss\"; "
            "done; "
            "echo '===HB==='; " + HB_SCRIPT
        )
        _, out, _ = self.run(script, root=True, timeout=10)
        if not out or "===HB===" not in out or "===PSS===" not in out:
            return None
        ps_part, rest = out.split("===PSS===", 1)
        pss_part, hb_part = rest.split("===HB===", 1)
        ps_lines = ps_part.splitlines()
        if len(ps_lines) < 10:
            return None

        pss_by_pid = {}
        for line in pss_part.splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                pss_by_pid[parts[0]] = max(1, int(parts[1]) // 1024)

        stats = {p: {"pid": None, "rss_mb": 0} for p in packages}
        pkg_set = set(packages)
        for line in ps_lines[1:]:
            parts = line.split(None, 2)
            if len(parts) < 3 or not parts[0].isdigit() or not parts[1].isdigit():
                continue
            name = parts[2].split()[0]
            if name in pkg_set and stats[name]["pid"] is None:
                pid = parts[0]
                rss_mb = max(1, int(parts[1]) // 1024)
                stats[name]["pid"] = pid
                # Ưu tiên PSS thực tế (không bị cộng trùng thư viện shared) nếu kernel hỗ trợ
                stats[name]["rss_mb"] = pss_by_pid.get(pid, rss_mb)

        hb_map = {}
        for line in hb_part.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                data = json.loads(line)
                uid = str(data.get("user_id", "")).strip()
                if uid and data.get("timestamp", 0) >= hb_map.get(uid, {}).get("timestamp", 0):
                    hb_map[uid] = data
            except Exception:
                continue
        return stats, hb_map

    def read_account(self, pkg):
        if not self.has_root:
            return None, None
        path = f"/data/data/{pkg}/files/appData/LocalStorage/appStorage.json"
        rc, out, _ = self.run(f"cat {shlex.quote(path)} 2>/dev/null", root=True, timeout=3)
        if rc == 0 and out:
            try:
                data = json.loads(out)
                uid = str(data.get("UserId", "")).strip()
                uname = str(data.get("Username", "")).strip()
                if uid and uid != "-1":
                    return uid, uname or f"User_{uid}"
            except Exception:
                pass
        return None, None


# ----------------------------------------------------------------------------
# Optimizer (Hard-link Dedup + FFlags + Kernel Compactor + CPU Cgroup/Threads)
# ----------------------------------------------------------------------------
class SafeOptimizer:
    def __init__(self, sys_helper: SystemHelper):
        self.sys = sys_helper
        self._dedup_done = False

    def dedup_clone_libs(self, pkgs):
        """Gộp chung bản sao vật lý libroblox.so / .vdex / .odex giữa các clone bằng hard-link (0% CPU)."""
        if self._dedup_done or not self.sys.has_root or len(pkgs) < 2:
            return
        self._dedup_done = True
        t_lib = "/data/data/com.termux/files/usr/lib"
        py_c = f"env LD_LIBRARY_PATH={t_lib} {shlex.quote(sys.executable)}" if os.path.isdir(t_lib) else shlex.quote(sys.executable)
        py_dedup = (
            "import glob,hashlib,os,stat,subprocess\n"
            f"PKGS={list(pkgs)!r}\n"
            "def get_se(p):\n"
            "  try:\n"
            "    if hasattr(os,'getxattr'):\n"
            "      return os.getxattr(p,b'security.selinux').rstrip(b'\\x00').decode('utf-8','ignore')\n"
            "  except Exception: pass\n"
            "  try:\n"
            "    out=subprocess.check_output(['ls','-Z',p],stderr=subprocess.DEVNULL,text=True).strip()\n"
            "    return out.split()[0] if out else ''\n"
            "  except Exception: return ''\n"
            "def sha256(p):\n"
            "  h=hashlib.sha256()\n"
            "  with open(p,'rb') as f:\n"
            "    for ch in iter(lambda: f.read(1048576), b''): h.update(ch)\n"
            "  return h.hexdigest()\n"
            "groups={}\n"
            "for pkg in PKGS:\n"
            "  for pat in ("
            "f'/data/app/{pkg}-*/lib/arm64/*.so', f'/data/app/~~*/{pkg}-*/lib/arm64/*.so', "
            "f'/data/app/{pkg}-*/oat/arm64/*.vdex', f'/data/app/~~*/{pkg}-*/oat/arm64/*.vdex', "
            "f'/data/app/{pkg}-*/oat/arm64/*.odex', f'/data/app/~~*/{pkg}-*/oat/arm64/*.odex'):\n"
            "    for fp in glob.glob(pat):\n"
            "      if not os.path.isfile(fp) or os.path.islink(fp): continue\n"
            "      try:\n"
            "        st=os.stat(fp)\n"
            "        if st.st_size < 1048576: continue\n"
            "        key=(os.path.basename(fp), st.st_size, st.st_dev, st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode))\n"
            "        groups.setdefault(key, []).append((fp, st.st_ino))\n"
            "      except Exception: pass\n"
            "for key, items in groups.items():\n"
            "  if len(items) < 2 or len({ino for _, ino in items}) <= 1: continue\n"
            "  by_sig={}\n"
            "  for fp, ino in items:\n"
            "    se=get_se(fp)\n"
            "    if se: by_sig.setdefault((sha256(fp), se), []).append((fp, ino))\n"
            "  for _, matches in by_sig.items():\n"
            "    if len(matches) < 2: continue\n"
            "    canon_fp, canon_ino = matches[0]\n"
            "    for dst_fp, dst_ino in matches[1:]:\n"
            "      if dst_ino == canon_ino: continue\n"
            "      tmp_fp = dst_fp + '.xt_dedup'\n"
            "      try:\n"
            "        if os.path.exists(tmp_fp): os.remove(tmp_fp)\n"
            "        subprocess.check_call(['ln', canon_fp, tmp_fp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
            "        os.replace(tmp_fp, dst_fp)\n"
            "      except Exception:\n"
            "        try:\n"
            "          if os.path.exists(tmp_fp): os.remove(tmp_fp)\n"
            "        except Exception: pass\n"
        )
        self.sys.run(f"{py_c} -c {shlex.quote(py_dedup)} >/dev/null 2>&1 || true", root=True, timeout=45)

    def deploy_autoexec_and_fflags(self, pkgs, cfg):
        """Nạp Lua Companion v10 + Bơm Native ClientAppSettings.json FFlags cho mọi clone."""
        tmp_lua = os.path.join(BASE_DIR, ".tmp_companion.lua")
        tmp_ff = os.path.join(BASE_DIR, ".tmp_fflags.json")
        lite_on = bool(cfg.get("lite_mode", True))
        try:
            with open(tmp_lua, "w", encoding="utf-8") as f:
                f.write(build_lua_companion(cfg))
            if lite_on:
                with open(tmp_ff, "w", encoding="utf-8") as f:
                    f.write(build_fflags_json(cfg))
        except Exception:
            return 0

        find_cmd = (
            "find /sdcard /sdcard/Android/data /data/data -maxdepth 4 "
            "-iname 'autoexecute' -type d 2>/dev/null"
        )
        rc, out, _ = self.sys.run(find_cmd, root=True, timeout=8)
        ae_dirs = set()
        if rc == 0 and out:
            for line in out.splitlines():
                if line.strip():
                    ae_dirs.add(line.strip())

        for folder in ("Delta", "Noka", "Codex", "Zam"):
            if os.path.isdir(f"/sdcard/{folder}"):
                ae_dirs.add(f"/sdcard/{folder}/Autoexecute")
        if not ae_dirs:
            ae_dirs.update({"/sdcard/Delta/Autoexecute", "/sdcard/Noka/Autoexecute"})

        src_lua = shlex.quote(tmp_lua)
        cmds = []
        for d in ae_dirs:
            dq = shlex.quote(d)
            dst = shlex.quote(d + "/xuantam_rejoin_companion.lua")
            cmds.append(f"mkdir -p {dq} && cp -f {src_lua} {dst} && chmod 664 {dst}")

        # Bơm ClientAppSettings.json vào thư mục dữ liệu nội bộ của từng clone & executor
        if self.sys.has_root:
            src_ff = shlex.quote(tmp_ff)
            cs_dirs = ["/sdcard/Delta/ClientSettings", "/sdcard/Noka/ClientSettings"]
            for d in cs_dirs:
                dq = shlex.quote(d)
                dst = shlex.quote(d + "/ClientAppSettings.json")
                if lite_on:
                    cmds.append(f"mkdir -p {dq} && cp -f {src_ff} {dst} && chmod 664 {dst}")
                else:
                    cmds.append(f"rm -f {dst}")

            for pkg in pkgs:
                base = f"/data/data/{pkg}"
                dst_main = f"{base}/files/ClientSettings/ClientAppSettings.json"
                dst_exe = f"{base}/files/exe/ClientSettings/ClientAppSettings.json"
                if lite_on:
                    cmds.append(
                        f"if [ -d {shlex.quote(base)} ]; then "
                        f"  own=$(stat -L -c '%u:%g' {shlex.quote(base)} 2>/dev/null); "
                        f"  for t in {shlex.quote(dst_main)} {shlex.quote(dst_exe)}; do "
                        f"    dr=\"${{t%/*}}\"; "
                        f"    [ \"$t\" = {shlex.quote(dst_exe)} ] && [ ! -d {shlex.quote(base + '/files/exe')} ] && continue; "
                        f"    mkdir -p \"$dr\" && cp -f {src_ff} \"$t\" && [ -n \"$own\" ] && chown \"$own\" \"$dr\" \"$t\" && chmod 660 \"$t\"; "
                        f"  done; "
                        f"fi"
                    )
                else:
                    cmds.append(f"rm -f {shlex.quote(dst_main)} {shlex.quote(dst_exe)}")

        if cmds:
            self.sys.run(" ; ".join(cmds), root=True, timeout=15)

        for p in (tmp_lua, tmp_ff):
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
        return len(ae_dirs)

    def apply_system_tweaks(self, pkgs, cfg):
        """Chạy 1 lần lúc khởi động: tinh chỉnh VM kernel + chống Phantom Process Killer."""
        if not self.sys.has_root:
            return
        parts = [
            f"echo -500 > /proc/{os.getpid()}/oom_score_adj",
            "settings delete global activity_manager_constants",
            "settings put global window_animation_scale 0.0",
            "settings put global transition_animation_scale 0.0",
            "settings put global animator_duration_scale 0.0",
            "settings put global cached_apps_freezer disabled",
            "settings put global adaptive_battery_management_enabled 0",
            "echo 0 > /proc/sys/vm/page-cluster",
            "echo 60 > /proc/sys/vm/swappiness",
            "echo 130 > /proc/sys/vm/vfs_cache_pressure",
            "echo 0 > /proc/sys/vm/watermark_boost_factor",
        ]
        if cfg.get("disable_phantom_killer", True):
            parts += [
                "settings put global settings_enable_monitor_phantom_procs false",
                "device_config set_sync_disabled_for_tests persistent",
                "device_config put activity_manager max_phantom_processes 2147483647",
            ]
        for p in list(pkgs) + ["com.termux"]:
            q = shlex.quote(p)
            parts += [
                f"dumpsys deviceidle whitelist +{q}",
                f"cmd appops set {q} RUN_IN_BACKGROUND allow",
                f"cmd appops set {q} RUN_ANY_IN_BACKGROUND allow",
                f"am set-standby-bucket {q} active",
            ]
        cmd = " ; ".join(f"{p} >/dev/null 2>&1 || true" for p in parts)
        self.sys.run(cmd, root=True, timeout=25)
        self.sys.run("command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock", root=False, timeout=4)

    def trim_background(self, deep=False, alive_pids=None):
        """Dọn app rác bằng cmd activity force-stop (nhanh hơn am) + reclaim file cache an toàn."""
        bloat = " ; ".join(
            f"if pidof {p} >/dev/null 2>&1; then (cmd activity force-stop {p} >/dev/null 2>&1 || am force-stop {p} >/dev/null 2>&1 || true); fi"
            for p in BLOAT_PACKAGES
        )
        cmd = bloat
        if deep:
            pids_str = " ".join(str(int(p)) for p in (alive_pids or []))
            cmd += (
                " ; for bp in $(ps -A -o PID,ARGS 2>/dev/null"
                " | grep -E 'gservices|gms|android\\.process\\.media|android\\.process\\.acore'"
                " | grep -v grep | awk '{print $1}'); do"
                "   [ -d \"/proc/$bp\" ] || continue;"
                "   echo 3 > \"/proc/$bp/clear_refs\" 2>/dev/null || true;"
                "   echo file > \"/proc/$bp/reclaim\" 2>/dev/null || true;"
                " done ;"
                " up=$(awk '{print int($1)}' /proc/uptime 2>/dev/null);"
                " for wp in $(ps -A -o PID,ARGS 2>/dev/null | grep -E 'webview:sandboxed_process|chrom.*sandboxed_process' | grep -v grep | awk '{print $1}'); do"
                "   [ -r \"/proc/$wp/stat\" ] || continue;"
                "   st=$(awk '{print $22}' \"/proc/$wp/stat\" 2>/dev/null);"
                "   [ -n \"$st\" ] && [ -n \"$up\" ] && [ $(( up - st / 100 )) -ge 90 ] && kill -9 \"$wp\" >/dev/null 2>&1 || true;"
                " done ;"
            )
            if pids_str:
                cmd += (
                    f" for gp in {pids_str}; do"
                    "   [ -d \"/proc/$gp\" ] || continue;"
                    "   echo 3 > \"/proc/$gp/clear_refs\" 2>/dev/null || true;"
                    "   echo file > \"/proc/$gp/reclaim\" 2>/dev/null || true;"
                    " done ;"
                )
            cmd += " echo 1 > /proc/sys/vm/drop_caches 2>/dev/null || true"
        self.sys.run(cmd, root=True, timeout=14)

    def protect_oom(self, pids):
        if not self.sys.has_root or not pids:
            return
        ids = " ".join(str(int(p)) for p in pids)
        cmd = (
            f"for pid in {ids}; do "
            "  [ -d \"/proc/$pid\" ] || continue; "
            f"  echo {GAME_OOM_ADJ} > \"/proc/$pid/oom_score_adj\" 2>/dev/null || true; "
            "  ionice -c 2 -n 0 -p \"$pid\" >/dev/null 2>&1 || true; "
            "done"
        )
        self.sys.run(cmd, root=True, timeout=6)

    def tune_threads_and_cgroup(self, pid, cpu_quota_pct=160):
        """Ép lịch Thread (SCHED_IDLE cho Audio/Telemetry, nice +19 cho GPU/Render, ưu tiên Lua/Worker A-D)
        và đặt CPU Cgroup quota từng tab để chống lag dây chuyền."""
        if not self.sys.has_root or not pid:
            return
        quota_us = int(cpu_quota_pct) * 1000 if int(cpu_quota_pct or 0) > 0 else -1
        cmd = (
            f"pid={int(pid)}; "
            "[ -d \"/proc/$pid\" ] || exit 0; "
            "cpu_base=''; "
            "for cand in /dev/cpu /dev/cpuctl /sys/fs/cgroup/cpu; do "
            "  if [ -f \"$cand/cpu.shares\" ]; then cpu_base=\"$cand\"; break; fi; "
            "done; "
            "if [ -n \"$cpu_base\" ]; then "
            "  for d in \"$cpu_base\"/xt_tab_*; do "
            "    [ -d \"$d\" ] || continue; "
            "    op=\"${d##*_}\"; "
            "    [ ! -d \"/proc/$op\" ] && rmdir \"$d\" 2>/dev/null || true; "
            "  done; "
            "  cg=\"$cpu_base/xt_tab_$pid\"; "
            "  mkdir -p \"$cg\" 2>/dev/null || true; "
            "  if [ -d \"$cg\" ] && [ -f \"$cg/cgroup.procs\" ]; then "
            "    echo 256 > \"$cg/cpu.shares\" 2>/dev/null || true; "
            f"    if [ {quota_us} -gt 0 ] && [ -f \"$cg/cpu.cfs_period_us\" ] && [ -f \"$cg/cpu.cfs_quota_us\" ]; then "
            "      echo 100000 > \"$cg/cpu.cfs_period_us\" 2>/dev/null || true; "
            f"      echo {quota_us} > \"$cg/cpu.cfs_quota_us\" 2>/dev/null || true; "
            "    fi; "
            "    echo \"$pid\" > \"$cg/cgroup.procs\" 2>/dev/null || true; "
            "  fi; "
            "fi; "
            "for td in /proc/$pid/task/*; do "
            "  [ -f \"$td/comm\" ] || continue; "
            "  tid=\"${td##*/}\"; "
            "  IFS= read -r cn < \"$td/comm\" 2>/dev/null || continue; "
            "  case \"$cn\" in "
            "    *\"RBX Worker A\"*|*\"RBX Worker B\"*|*\"RBX Worker C\"*|*\"RBX Worker D\"*|*Lua*|*lua*|*Delta*|*Executor*) "
            "      renice -n -2 -p \"$tid\" >/dev/null 2>&1 || true ;; "
            "    *\"RBX Worker E\"*|*\"RBX Worker F\"*|*\"RBX Worker G\"*|*\"RBX Worker H\"*) "
            "      renice -n 16 -p \"$tid\" >/dev/null 2>&1 || true ;; "
            "    *FMOD*|*fmod*|*Audio*|*audio*|*Sound*|*sound*|*AAudio*|*OpenSL*|*MediaCodec*|*Crashpad*|*Telemetry*|*Analytics*|*Perfetto*) "
            "      chrt -i -p 0 \"$tid\" >/dev/null 2>&1 || true; "
            "      renice -n 19 -p \"$tid\" >/dev/null 2>&1 || true ;; "
            "    *RenderThread*|*hwuiTask*|*Profile*|*Jit*|*Shader*|*Vulkan*|*GLThread*|*Mali*|*mali*|*kgsl*|*GPU*|*EGL*|*HWC*) "
            "      renice -n 19 -p \"$tid\" >/dev/null 2>&1 || true ;; "
            "  esac; "
            "done"
        )
        self.sys.run(cmd, root=True, timeout=8)


# ----------------------------------------------------------------------------
# Engine
# ----------------------------------------------------------------------------
class XuantamEngine:
    def __init__(self):
        self.sys = SystemHelper()
        self.cfg = self.load_config()
        self.opt = SafeOptimizer(self.sys)
        self.instances = {}
        self.events = deque(maxlen=5)
        self.start_time = time.time()
        self.last_clean = time.time()
        self.last_panic = 0.0
        self.last_launch = 0.0
        self.last_sacrifice = 0.0
        self.crit_hits = 0
        self.running_count = 0
        self.tab_cap = None
        self.cap_until = 0.0
        self.pressure_latch = False

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                merged = dict(DEFAULT_CONFIG)
                merged.update(saved)
                return merged
            except Exception:
                pass
        cfg = dict(DEFAULT_CONFIG)
        if os.path.exists(OLD_CONFIG_FILE):
            try:
                with open(OLD_CONFIG_FILE, "r", encoding="utf-8") as f:
                    old = json.load(f)
                for k in ("place_id", "vip_server_link", "selected_packages"):
                    if k in old:
                        cfg[k] = old[k]
            except Exception:
                pass
        self.save_config(cfg)
        return dict(cfg)

    def save_config(self, cfg=None):
        if cfg is not None:
            self.cfg = cfg
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def ci(self, key, default, lo=0):
        try:
            return max(lo, int(self.cfg.get(key, default)))
        except Exception:
            return default

    def log(self, msg):
        self.events.append(f"{time.strftime('%H:%M:%S')} {msg}")

    def get_targets(self):
        all_pkgs = self.sys.detect_clones()
        sel = self.cfg.get("selected_packages", [])
        if sel:
            valid = [p for p in sel if p in all_pkgs]
            return valid if valid else all_pkgs
        return all_pkgs

    def get_deep_url(self):
        vip = str(self.cfg.get("vip_server_link", "")).strip()
        pid = str(self.cfg.get("place_id", PS99_PLACE_ID)).strip()
        return vip if (vip.startswith("http") or vip.startswith("roblox://")) else f"roblox://placeId={pid}"

    def ok_places(self):
        ok = {str(self.cfg.get("place_id", PS99_PLACE_ID)).strip()}
        for p in self.cfg.get("allowed_place_ids", []) or []:
            ok.add(str(p).strip())
        return ok

    def am_open(self, pkg, fallback=False):
        url = shlex.quote(self.get_deep_url())
        cmd = f"am start -a android.intent.action.VIEW -d {url} -p {pkg} >/dev/null 2>&1"
        if fallback:
            cmd += f" || monkey -p {pkg} -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1"
        self.sys.run(cmd, root=True, timeout=8)

    def nudge(self, pkg, reason):
        info = self.instances[pkg]
        now = time.time()
        if now - info["last_nudge"] < 18:
            return
        if info["nudges"] >= 3:
            self.schedule_relaunch(pkg, hard=True, reason="gọi vào game 3 lần không được")
            return
        info["last_nudge"] = now
        info["nudges"] += 1
        info["state"] = "JOINING"
        self.log(f"{self.sys.short_name(pkg)}: {reason} -> đưa vào game ({info['nudges']}/3)")
        self.am_open(pkg)

    def schedule_relaunch(self, pkg, hard, reason, delay=0, force=False):
        info = self.instances[pkg]
        now = time.time()
        if info["launch_at"]:
            return False
        cd = min(300, self.ci("rejoin_cooldown", 25) * (2 ** min(info["streak"], 3)))
        if not force and info["last_rj"] and now - info["last_rj"] < cd:
            return False
        info["last_rj"] = now
        info["rejoin"] += 1
        info["streak"] += 1
        info["nudges"] = 0
        info["dc_seen"] = 0.0
        short = self.sys.short_name(pkg)
        if hard:
            wait = self.ci("session_release_wait", 8)
            self.log(f"{short}: {reason} -> đóng & chờ {wait}s nhả phiên server")
            # Xóa cache runtime nhẹ (giữ nguyên login cookie & appStorage) để tránh phình ổ/RAM
            self.sys.run(
                f"am force-stop {pkg}; rm -rf /data/data/{pkg}/cache/http/* /data/data/{pkg}/code_cache/* 2>/dev/null || true",
                root=True,
                timeout=6,
            )
            info["state"] = "CLOSING"
            info["launch_at"] = now + wait
        else:
            self.log(f"{short}: {reason} -> xếp hàng mở lại")
            info["state"] = "OFFLINE"
            info["launch_at"] = now + delay
        return True

    def expected_tab_mb(self):
        vals = sorted(i["rss_mb"] for i in self.instances.values()
                      if i["state"] == "ONLINE" and i["rss_mb"] >= 450)
        if vals:
            return vals[len(vals) // 2]
        return self.ci("tab_ram_mb", 1150, 400)

    def launch_allowed(self, pkg, now):
        if self.tab_cap is not None and now < self.cap_until and self.running_count >= self.tab_cap:
            return False, f"đang giới hạn {self.tab_cap} tab sau khi RAM cạn"
        if not self.cfg.get("ram_gate", True):
            return True, ""
        tot, used, avail, pct, _ = self.sys.get_ram_info()
        if tot <= 0:
            return True, ""
        exp = self.expected_tab_mb()
        pending = 0
        for p, i in self.instances.items():
            if p != pkg and i["state"] in ("BOOTING", "LOADING", "JOINING"):
                pending += max(0, exp - i["rss_mb"])
        need = exp + self.ci("ram_reserve_mb", 600)
        if avail - pending < need:
            return False, f"trống {avail}M, tab đang load sẽ ăn thêm {pending}M, cần {need}M"
        return True, ""

    def run_pending_launch(self, pkg, now):
        info = self.instances[pkg]
        if now < info["launch_at"]:
            return
        if now - self.last_launch < self.ci("launch_gap", 20):
            return
        ok, why = self.launch_allowed(pkg, now)
        if not ok:
            info["state"] = "WAIT-RAM"
            if now - info["wait_log"] > 90:
                info["wait_log"] = now
                self.log(f"{self.sys.short_name(pkg)}: chờ RAM ({why})")
            return
        info["launch_at"] = 0.0
        info["launched_at"] = now
        info["last_nudge"] = now
        info["state"] = "BOOTING"
        info["warned_nohb"] = False
        self.last_launch = now
        self.log(f"Đang mở {self.sys.short_name(pkg)}...")
        self.am_open(pkg, fallback=True)

    def refresh_account(self, pkg):
        info = self.instances[pkg]
        now = time.time()
        if now - info["acct_t"] < 30:
            return
        info["acct_t"] = now
        uid, uname = self.sys.read_account(pkg)
        if uid:
            info["user_id"] = uid
        if uname:
            info["username"] = uname

    def busy_elsewhere(self, pkg):
        return any(i["launch_at"] or i["state"] in ("BOOTING", "LOADING", "CLOSING")
                   for p, i in self.instances.items() if p != pkg)

    def step(self, pkg, now, st, hb_map):
        info = self.instances[pkg]

        if info["user_id"] == "Unknown":
            self.refresh_account(pkg)

        if info["launch_at"]:
            self.run_pending_launch(pkg, now)
            return None

        pid = st.get("pid")
        rss = st.get("rss_mb", 0)
        since_launch = (now - info["launched_at"]) if info["launched_at"] else 1e9

        if not pid:
            info["rss_mb"] = 0
            info["hb_age"] = None
            if info["state"] == "BOOTING" and since_launch < 45:
                return None
            was_up = info["state"] in ("ONLINE", "LOADING", "JOINING", "BOOTING", "NO-HB", "DISCONNECTED")
            self.schedule_relaunch(
                pkg, hard=False,
                reason="app đã tắt" if was_up else "app chưa chạy",
                delay=self.ci("session_release_wait", 8) if was_up else 0,
            )
            return None

        info["rss_mb"] = rss
        hb_to = self.ci("heartbeat_timeout", 60, 20)
        hard_to = max(self.ci("hard_timeout", 110), hb_to + 30)
        grace = self.ci("join_grace", 150)
        hb = hb_map.get(info["user_id"])

        lim = self.ci("rss_restart_mb", 2400)
        if (lim > 0 and rss > lim and info["state"] == "ONLINE" and since_launch > 600
                and not self.busy_elsewhere(pkg)):
            self.schedule_relaunch(pkg, hard=True, reason=f"PSS tab {rss}M > {lim}M (rò rỉ)")
            return pid

        if hb:
            try:
                ts = float(hb.get("timestamp", 0) or 0)
            except Exception:
                ts = 0.0
            age = max(0.0, now - ts)
            info["hb_age"] = int(age)
            if hb.get("username"):
                info["username"] = hb["username"]

            fresh = age <= hb_to and (not info["launched_at"] or ts >= info["launched_at"] - 5)
            if fresh:
                place = str(hb.get("place_id", "")).strip()
                gid = str(hb.get("game_id", "")).strip()
                uni = str(self.cfg.get("universe_id", "")).strip()
                vip = str(self.cfg.get("vip_server_link", "")).strip()
                info["world"] = "home" if place == str(self.cfg.get("place_id", "")).strip() else "sub"

                if hb.get("dc"):
                    info["state"] = "DISCONNECTED"
                    if not info["dc_seen"]:
                        info["dc_seen"] = now
                    if now - info["dc_seen"] >= 6:
                        short_err = str(hb.get("err", "")).replace("Enum.ConnectionError.", "")
                        self.schedule_relaunch(pkg, hard=True, reason=f"bị ngắt kết nối ({short_err})")
                elif (place in ("", "0") or vip or place in self.ok_places()
                      or (uni and gid == uni) or "game_id" not in hb):
                    info["state"] = "ONLINE"
                    info["nudges"] = 0
                    info["streak"] = 0
                    info["dc_seen"] = 0.0
                else:
                    self.nudge(pkg, f"đang ở game khác (place {place})")
            elif since_launch < grace:
                info["state"] = "LOADING"
            elif age < hard_to:
                self.nudge(pkg, "mất nhịp tim")
            else:
                self.schedule_relaunch(pkg, hard=True, reason=f"mất nhịp tim {int(age)}s")
        else:
            info["hb_age"] = None
            if rss < 70 and since_launch > 55:
                self.schedule_relaunch(pkg, hard=True, reason="tiến trình đứng (<70MB)")
            elif not info["launched_at"]:
                info["state"] = "ONLINE" if rss >= 180 else "LOADING"
            elif since_launch < grace:
                info["state"] = "LOADING"
                if rss >= 200 and since_launch > 75:
                    self.nudge(pkg, "chưa vào map")
            else:
                info["state"] = "NO-HB"
                if not info["warned_nohb"]:
                    info["warned_nohb"] = True
                    self.log(f"{self.sys.short_name(pkg)}: không thấy nhịp tim - kiểm tra Autoexecute")
        return pid

    def protect_all(self, now, alive):
        oom_list = []
        quota_pct = self.ci("cpu_quota_pct", 160, 0)
        for pkg, pid in alive.items():
            info = self.instances[pkg]
            if info["prot_pid"] != pid:
                info.update(prot_pid=pid, prot_t=0.0, tune_n=0, tune_t=now)
            if now - info["prot_t"] >= 60:
                oom_list.append(pid)
                info["prot_t"] = now
            if info["tune_n"] < 2 and now - info["tune_t"] >= (30 if info["tune_n"] == 0 else 120):
                self.opt.tune_threads_and_cgroup(pid, cpu_quota_pct=quota_pct)
                info["tune_n"] += 1
                info["tune_t"] = now
        if oom_list:
            self.opt.protect_oom(oom_list)

    def ram_guard(self, now, tot, avail, pct, proc):
        if tot <= 0:
            return
        low = self.ci("ram_low_mb", 0) or max(300, int(tot * 0.08))
        crit = self.ci("ram_critical_mb", 0) or max(250, int(tot * 0.04))

        # Hysteresis: bật áp lực RAM ở >=82%, tắt khi về <=70% để tránh giật cục
        if pct >= 82.0 or avail < low:
            self.pressure_latch = True
        elif pct <= 70.0 and avail >= low * 2:
            self.pressure_latch = False

        alive_pids = [v["pid"] for v in proc.values() if v["pid"]]

        if avail < low and now - self.last_panic >= 60:
            self.last_panic = now
            self.last_clean = now
            self.log(f"RAM trống còn {avail}M -> dọn khẩn cấp & nén file cache")
            self.opt.trim_background(deep=True, alive_pids=alive_pids)
        else:
            m = self.ci("auto_clean_ram_min", 4)
            if m > 0 and now - self.last_clean >= m * 60:
                self.last_clean = now
                self.opt.trim_background(deep=self.pressure_latch, alive_pids=alive_pids)

        self.crit_hits = self.crit_hits + 1 if avail < crit else 0
        if self.crit_hits >= 2 and now - self.last_sacrifice >= 120:
            alive = {p: v for p, v in proc.items() if v["pid"]}
            if len(alive) >= 2:
                victim = max(alive, key=lambda p: alive[p]["rss_mb"])
                self.last_sacrifice = now
                self.crit_hits = 0
                self.tab_cap = len(alive) - 1
                self.cap_until = now + 1800
                self.log(f"RAM cạn ({avail}M) -> đóng {self.sys.short_name(victim)} "
                         f"({alive[victim]['rss_mb']}M), hạ còn {self.tab_cap} tab trong 30 phút")
                self.schedule_relaunch(victim, hard=True, reason="RAM cạn", force=True)

    def render(self):
        tot, used, avail, pct, swap_free = self.sys.get_ram_info()
        cpu = self.sys.get_cpu_load()
        up = int(time.time() - self.start_time)
        h, m, s = up // 3600, (up % 3600) // 60, up % 60
        rt = f"{GRN}ROOT{R}" if self.sys.has_root else f"{RED}NO-ROOT{R}"
        rc = GRN if pct < 80 else (YLW if pct < 90 else RED)

        L = [
            f"{CYN}{B}XUANTAM PS99 v{VERSION}{R} [{rt}] | {h:02d}:{m:02d}:{s:02d}",
            f"RAM:{rc}{used}/{tot}M ({pct}%){R} | Trống:{CYN}{avail}M{R} | Swap:{D}{swap_free}M{R} | CPU:{YLW}{cpu}{R}",
        ]

        running = [i for i in self.instances.values() if i["rss_mb"] > 0]
        if tot and running:
            sum_pss = sum(i["rss_mb"] for i in running)
            avg = sum_pss // len(running)
            overhead = max(700, used - sum_pss)
            cap = max(1, int((tot - overhead - self.ci("ram_reserve_mb", 600)) / max(avg, 1)))
            col = YLW if len(self.instances) > cap else D
            L.append(f"{col}Tab TB ~{avg}M (PSS) | sức chứa ước tính ~{cap} tab (cấu hình {len(self.instances)}){R}")
        if self.tab_cap is not None and time.time() < self.cap_until:
            L.append(f"{YLW}Đang giới hạn {self.tab_cap} tab do RAM cạn{R}")
        L.append("")

        for pkg, info in self.instances.items():
            st = info["state"]
            if st == "ONLINE":
                col = GRN
            elif st in ("LOADING", "BOOTING", "JOINING", "CLOSING"):
                col = CYN
            elif st in ("NO-HB", "WAIT-RAM"):
                col = YLW
            else:
                col = RED
            ram_s = f"{info['rss_mb']}M" if info["rss_mb"] > 0 else "-"
            hb_s = f"{info['hb_age']}s" if info.get("hb_age") is not None else "-"
            L.append(f" • {info['username']} ({self.sys.short_name(pkg)}) -> {col}{st}{R} | {ram_s} | "
                     f"HB:{hb_s} | {info['world']} | RJ:{info['rejoin']}")

        if self.events:
            L.append("")
            L.extend(f"{D}{e}{R}" for e in self.events)
        L.append(f"\n{D}Ctrl+C để dừng{R}")
        sys.stdout.write("\033[H\033[J" + "\n".join(L) + "\n")
        sys.stdout.flush()

    def start(self):
        enforce_single_instance()
        try:
            signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        except Exception:
            pass

        print(f"{YLW}[*] PS99 v{VERSION}: tối ưu kernel, dedup thư viện .so & nạp FFlags/Autoexecute "
              f"(Lite: {'BẬT' if self.cfg.get('lite_mode', True) else 'TẮT'}, "
              f"3D: {'TẮT' if self.cfg.get('disable_3d', True) else 'BẬT'}, "
              f"FPS: {self.cfg.get('fps_cap', 15)}->{self.cfg.get('idle_fps_cap', 8)})...{R}")
        pkgs = self.get_targets()
        if not pkgs:
            print(f"{RED}[!] Không tìm thấy Roblox/Clone nào. Kiểm tra quyền Root (su).{R}")
            return

        if self.cfg.get("dedup_libs", True):
            self.opt.dedup_clone_libs(pkgs)
        self.opt.apply_system_tweaks(pkgs, self.cfg)
        self.opt.trim_background(deep=False)
        self.opt.deploy_autoexec_and_fflags(pkgs, self.cfg)
        self.start_time = time.time()

        for pkg in pkgs:
            uid, uname = self.sys.read_account(pkg)
            self.instances[pkg] = {
                "user_id": uid or "Unknown",
                "username": uname or self.sys.short_name(pkg),
                "state": "INIT",
                "rss_mb": 0,
                "rejoin": 0,
                "streak": 0,
                "hb_age": None,
                "world": "-",
                "last_rj": 0.0,
                "last_nudge": 0.0,
                "launch_at": 0.0,
                "launched_at": 0.0,
                "nudges": 0,
                "dc_seen": 0.0,
                "wait_log": 0.0,
                "acct_t": time.time(),
                "warned_nohb": False,
                "prot_pid": None,
                "prot_t": 0.0,
                "tune_n": 0,
                "tune_t": 0.0,
            }

        os.system("clear")
        try:
            while True:
                now = time.time()
                snap = self.sys.snapshot(pkgs)
                if snap is None:
                    self.log("su/ps không phản hồi - bỏ qua nhịp này (không rejoin bừa)")
                    self.render()
                    time.sleep(4)
                    continue

                proc, hb_map = snap
                tot, used, avail, pct, _ = self.sys.get_ram_info()
                self.running_count = sum(1 for v in proc.values() if v["pid"])
                self.ram_guard(now, tot, avail, pct, proc)

                alive = {}
                for pkg in pkgs:
                    pid = self.step(pkg, now, proc.get(pkg, {}), hb_map)
                    if pid:
                        alive[pkg] = pid

                self.protect_all(now, alive)
                self.render()

                pending = any(i["launch_at"] for i in self.instances.values())
                time.sleep(2 if pending else max(5, self.ci("check_interval", 8)))

        except KeyboardInterrupt:
            print(f"\n{YLW}[!] Đã dừng.{R}")


def main():
    eng = XuantamEngine()
    args = sys.argv[1:]

    if args and args[0].lower() in ("ram", "clean"):
        _, _, before, _, _ = eng.sys.get_ram_info()
        print(f"{YLW}[*] Đang dọn RAM nền sâu & nén file cache...{R}")
        eng.opt.trim_background(deep=True)
        time.sleep(1)
        _, _, after, pct, _ = eng.sys.get_ram_info()
        diff = after - before
        sign = "+" if diff >= 0 else ""
        print(f"{GRN}[✔] Xong! RAM trống: {after}MB ({sign}{diff}MB) | Dùng: {pct}%{R}")
        return

    if args:
        val = args[0].strip()
        if val.isdigit():
            eng.cfg["place_id"] = val
            eng.cfg["vip_server_link"] = ""
            eng.save_config()
        elif val.startswith("http") or val.startswith("roblox://"):
            eng.cfg["vip_server_link"] = val
            eng.save_config()

    eng.start()


if __name__ == "__main__":
    main()
