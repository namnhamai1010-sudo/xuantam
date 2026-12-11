#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM REJOIN v5.2 - Anti-Lag & Anti-Crash Multi-Account Roblox Auto-Rejoin
  Platform   : Android / Redfinger / CloudEmulator (Termux + Root)
  Default    : Pet Simulator 99 (Place ID: 8737899170)
  Telemetry  : 100% Local File Bridge Only (Zero External Server Uploads)
  Updates v5.2:
    - Replaced Option 15 with Auto RS HWID Eblans (Discord Luarmor Interaction):
      * Prompts for Discord Account Token + pre-configured Eblans Reset HWID
        message link (https://discord.com/channels/1453032030328721438/1539179968737706024/1541511232480219288).
      * Automatically clicks Reset HWID once on Auto-Rejoin startup and
        automatically on game crash / disconnect / freeze with anti-spam rate
        limiting so multi-tab bursts never spam Discord.
================================================================================
"""

import os
import re
import sys
import ssl
import time
import json
import glob
import base64
import shutil
import signal
import random
import hashlib
import sqlite3
import zipfile
import threading
import subprocess
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

# ==============================================================================
# CONSTANTS & DEFAULT CONFIGURATION (PET SIMULATOR 99 PRE-SET)
# ==============================================================================
APP_TITLE = "XUANTAM"
PS99_PLACE_ID = "8737899170"
PS99_UNIVERSE_ID = 3317771874
DEFAULT_EBLANS_MSG_URL = "https://discord.com/channels/1453032030328721438/1539179968737706024/1541511232480219288"

BASE_DIR = "/storage/emulated/0/Download/xuantam_rejoin"
if not os.path.exists("/storage/emulated/0/Download"):
    BASE_DIR = os.path.expanduser("~/xuantam_rejoin")

CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
PACKAGES_PATH = os.path.join(BASE_DIR, "packages.json")
COOKIES_POOL_PATH = "/storage/emulated/0/Download/cookies.txt"
CUSTOM_POOL_PATH = os.path.join(BASE_DIR, "custom_accounts.txt")

DEFAULT_CONFIG = {
    "default_place_id": PS99_PLACE_ID,
    "active_launch_uri": f"roblox://placeId={PS99_PLACE_ID}",
    "active_label": f"Pet Sim 99 ({PS99_PLACE_ID})",
    "unified_hwid": True,             # Share 1 real HWID across clones
    "hwid_mode": "host",              # "host" = keep & export this device's real HWID
    "machine_hwid": "",               # 16-char hex for Android SSAID sync
    "real_machine_hwid": "",          # Full native gethwid() captured from this device's executor
    "real_client_id": "",             # Full native RbxAnalyticsService:GetClientId() captured from this device
    "synced_hwid": "",                # Optional synced HWID
    "synced_client_id": "",           # Optional synced ClientId
    "eblans_auto_rs": True,           # Auto Reset HWID via Discord Eblans panel on boot & crash/kick
    "eblans_token": "",               # Discord account token for auto Reset HWID
    "eblans_msg_url": DEFAULT_EBLANS_MSG_URL,
    "eblans_rs_cooldown_sec": 15,     # Anti-spam minimum seconds between auto Reset HWID calls
    "eblans_app_id": "",              # Cached Luarmor bot application_id
    "eblans_custom_id": "",           # Cached Reset HWID button custom_id
    "check_executor_method": "auto",
    "change_accounts": False,
    "change_accounts_custom": False,
    "change_acc_face_id": False,      # Locked False when unified_hwid is enabled
    "change_acc_captcha_lock": True,
    "check_ui_time": 180,
    "boot_grace_sec": 135,            # Grace period for Roblox + Executor to boot before heartbeat checks
    "boot_settle_sec": 45,            # Keep launch lock active 45s so Tab 2 never crashes Tab 1
    "crash_cooldown_sec": 18,         # Cooldown after a tab exits before relaunching
    "auto_block": False,
    "hold_delta_mode": "auto",        # auto | always | off
    "stagger_delay_sec": 45,          # Stagger interval between launches (safe for multi-tab)
    "loop_interval_sec": 5,           # Monitor sleep interval (5s keeps CPU ~0.15%)
    "sync_interval_sec": 15,          # Continuous package rescan interval (auto-purge deleted APKs)
    "autoexec_audit_sec": 15,         # Continuous Autoexecute verification & auto-reimport interval
    "auto_sync_packages": True,       # Auto-remove uninstalled APKs & auto-add newly installed clones
    "ram_pause_threshold": 91.0,      # Pause NEW tab launches if system RAM >= 91%
    "ram_kill_threshold": 96.5,       # High safety ceiling for cache relief only (never kills tabs)
    "cpu_pause_threshold": 85.0,      # Pause NEW tab launch while system CPU >= 85%
    "heartbeat_timeout_sec": 115,     # Restart frozen tab ONLY after session heartbeat stops > 115s
    "auto_deploy_lua": True,          # Auto-inject Crash-Safe Headless + Local Bridge + HWID Lua
    "mask_usernames": True,           # True = ***hps1 style as in UI, False = full username
    "blocked_accounts": [],
    "used_cookies": []
}

# ANSI Color Palette
C_RESET  = "\033[0m"
C_BOLD   = "\033[1m"
C_DIM    = "\033[2m"
C_CYAN   = "\033[96m"
C_BLUE   = "\033[94m"
C_GREEN  = "\033[92m"
C_YELLOW = "\033[93m"
C_RED    = "\033[91m"
C_WHITE  = "\033[97m"
C_PURPLE = "\033[95m"

ASCII_BANNER = f"""{C_BOLD}{C_BLUE}
 ██╗  ██╗██╗   ██╗ █████╗ ███╗   ██╗████████╗ █████╗ ███╗   ███╗
 ╚██╗██╔╝██║   ██║██╔══██╗████╗  ██║╚══██╔══╝██╔══██╗████╗ ████║
  ╚███╔╝ ██║   ██║███████║██╔██╗ ██║   ██║   ███████║██╔████╔██║
  ██╔██╗ ██║   ██║██╔══██║██║╚██╗██║   ██║   ██╔══██║██║╚██╔╝██║
 ██╔╝ ██╗╚██████╔╝██║  ██║██║ ╚████║   ██║   ██║  ██║██║ ╚═╝ ██║
 ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝   ╚═╝  ╚═╝╚═╝     ╚═╝{C_RESET}"""

# ==============================================================================
# EMBEDDED LUA AUTOEXECUTE SUITE (CRASH-SAFE HEADLESS + UNIFIED HWID + BRIDGE)
# ==============================================================================
LUA_HEADLESS_RAM = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.2: Crash-Safe Headless (10 FPS Boot / 6 FPS Idle + Zero Swapchain Thrash)
local HEADLESS_CFG_SIG = "xuantam_v96_safe_10_6"
if getgenv and getgenv().__XUANTAM_HEADLESS_SIG == HEADLESS_CFG_SIG and getgenv().__XUANTAM_HEADLESS_ACTIVE then return end
local HEADLESS_RUN_ID = 0
if getgenv then
    getgenv().__XUANTAM_HEADLESS_RAM = true
    getgenv().__XUANTAM_HEADLESS_ACTIVE = true
    getgenv().__XUANTAM_HEADLESS_SIG = HEADLESS_CFG_SIG
    getgenv().__XUANTAM_HEADLESS_RUN = (tonumber(getgenv().__XUANTAM_HEADLESS_RUN) or 0) + 1
    HEADLESS_RUN_ID = getgenv().__XUANTAM_HEADLESS_RUN

    getgenv().XuantamOptiStop = function(restoreFps)
        local g = getgenv()
        g.__XUANTAM_HEADLESS_ACTIVE = false
        g.__XUANTAM_HEADLESS_DONE = false
        g.__XUANTAM_HEADLESS_SIG = nil
        g.__XUANTAM_HEADLESS_RUN = (tonumber(g.__XUANTAM_HEADLESS_RUN) or 0) + 1
        for _, k in ipairs({ "__XUANTAM_HEADLESS_CONN", "__XUANTAM_HEADLESS_GUI_CONN" }) do
            local c = g[k]
            if c then pcall(function() c:Disconnect() end) end
            g[k] = nil
        end
        pcall(function() game:GetService("RunService"):Set3dRenderingEnabled(true) end)
        local raw = g.__XUANTAM_ORIG_SETFPSCAP
        g.__XUANTAM_FPS_WRAPPER = nil
        g.__XUANTAM_FPS_WRAPPED = false
        if type(raw) == "function" then
            pcall(function() g.setfpscap = raw end)
            pcall(raw, tonumber(restoreFps) or 60)
        end
        return true
    end
end

local function isCurrentRun()
    if not getgenv then return true end
    local g = getgenv()
    return g.__XUANTAM_HEADLESS_ACTIVE == true and g.__XUANTAM_HEADLESS_RUN == HEADLESS_RUN_ID
end

local TARGET_FPS_CAP = 10
local IDLE_FPS_CAP = 6
local GOVERNOR_BOOT_CLOCK = os.clock()
local fpsBoostUntil = GOVERNOR_BOOT_CLOCK + 90

local function currentFpsCap()
    local nowC = os.clock()
    if nowC < fpsBoostUntil or (nowC - GOVERNOR_BOOT_CLOCK) < 60 then
        return TARGET_FPS_CAP
    end
    local okWait, holdBoot = pcall(function()
        local rs = game:GetService("ReplicatedStorage")
        local lib = rs and rs:FindFirstChild("Library")
        if lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables"))) then
            local pl = game:GetService("Players").LocalPlayer
            if pl and pl:GetAttribute("__LOADED") ~= true and (nowC - GOVERNOR_BOOT_CLOCK) < 130 then
                return true
            end
        end
        return false
    end)
    if okWait and holdBoot then
        return TARGET_FPS_CAP
    end
    return IDLE_FPS_CAP
end

-- Safe rendering/lighting/grass FastFlags ONLY (no C++ allocator/Vulkan pool flags that cause native SIGSEGV)
local SAFE_FAST_FLAGS = {
    {"DFFlagDebugPauseVoxelizer", "DebugPauseVoxelizer", "true"},
    {"DFIntCSGLevelOfDetailSwitchingDistance", "CSGLevelOfDetailSwitchingDistance", "0"},
    {"FFlagDebugSkyGray", "DebugSkyGray", "true"},
    {"DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1"},
    {"FIntFRMMinGrassDistance", "FRMMinGrassDistance", "0"},
    {"FIntFRMMaxGrassDistance", "FRMMaxGrassDistance", "0"},
    {"FIntRenderLocalLightUpdatesMax", "RenderLocalLightUpdatesMax", "0"},
    {"FIntRenderLocalLightUpdatesMin", "RenderLocalLightUpdatesMin", "0"},
    {"FIntRenderMaxShadowAtlasUsageBeforeDownscale", "RenderMaxShadowAtlasUsageBeforeDownscale", "0"},
    {"FIntDebugForceMSAASamples", "DebugForceMSAASamples", "0"},
    {"FIntTerrainOTAMaxTextureSize", "TerrainOTAMaxTextureSize", "4"},
    {"FIntDebugTextureManagerSkipMips", "DebugTextureManagerSkipMips", "4"},
    {"FFlagVideoCaptureServiceEnabled", "VideoCaptureServiceEnabled", "false"},
    {"FIntGraphicsOptimizationModeFRMFrameRateTarget", "GraphicsOptimizationModeFRMFrameRateTarget", "6"},
    {"FFlagFastGPULightCulling3", "FastGPULightCulling3", "true"},
    {"FFlagEnableBubbleChatFromChatService", "EnableBubbleChatFromChatService", "false"},
    {"DFIntRenderClampRoughnessMax", "RenderClampRoughnessMax", "0"},
    {"FFlagAdServiceEnabled", "AdServiceEnabled", "false"},
    {"FFlagRenderNoLowFrmBloom", "RenderNoLowFrmBloom", "true"},
    {"DFIntRenderTextureMipBias", "RenderTextureMipBias", "3"},
    {"FFlagRenderParticlesCapNonVisibleEmission", "RenderParticlesCapNonVisibleEmission", "true"},
    {"DFIntMaxAudibleSoundChannels", "MaxAudibleSoundChannels", "1"},
    {"DFFlagDebugMuteVoiceOutputThroughFmod", "DebugMuteVoiceOutputThroughFmod", "true"},
}

local function applySafeFastFlagsOnce()
    if not setfflag then return end
    for _, item in ipairs(SAFE_FAST_FLAGS) do
        pcall(setfflag, item[2], item[3])
        pcall(setfflag, item[1], item[3])
    end
end

local function enforceFpsGovernor()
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
                if g.__XUANTAM_HEADLESS_ACTIVE and cap > 0 and (v <= 0 or v > cap) then
                    v = cap
                end
                return rawCap(v)
            end
            local fnWrap = wrapper
            if newcclosure then
                local okW, cw = pcall(newcclosure, wrapper)
                if okW and type(cw) == "function" then fnWrap = cw end
            end
            g.__XUANTAM_FPS_WRAPPER = fnWrap
            g.__XUANTAM_FPS_WRAPPED = true
            pcall(function() g.setfpscap = fnWrap end)
        end
    end
    if type(rawCap) == "function" then
        pcall(rawCap, capNow)
    end
end

local function applyEngineCaps()
    enforceFpsGovernor()
    pcall(function()
        settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
        settings().Rendering.MeshPartDetailLevel = Enum.MeshPartDetailLevel.Level01
    end)
    pcall(function()
        local ugs = UserSettings():GetService("UserGameSettings")
        ugs.MasterVolume = 0
        ugs.SavedQualityLevel = Enum.SavedQualitySetting.QualityLevel1
        pcall(function() ugs.ReducedMotion = true end)
        pcall(function() ugs.VignetteEnabled = false end)
    end)
    pcall(function()
        local ws = game:GetService("Workspace")
        local lt = game:GetService("Lighting")
        if sethiddenproperty then
            pcall(sethiddenproperty, lt, "Technology", Enum.Technology.Compatibility)
            pcall(sethiddenproperty, lt, "PrioritizeLightingQuality", false)
            pcall(sethiddenproperty, ws, "InterpolationThrottling", Enum.InterpolationThrottlingMode.Enabled)
            pcall(sethiddenproperty, ws, "ClientAnimatorThrottling", Enum.ClientAnimatorThrottlingMode.Enabled)
            pcall(sethiddenproperty, ws, "Retargeting", Enum.AnimatorRetargetingMode.Disabled)
        end
        lt.GlobalShadows = false
        lt.FogEnd = 9e9
        lt.Brightness = 0
        pcall(function() lt.EnvironmentDiffuseScale = 0; lt.EnvironmentSpecularScale = 0 end)
        if ws.StreamingEnabled then
            pcall(function() ws.StreamingMinRadius = 64; ws.StreamingTargetRadius = 112 end)
        end
    end)
end

applySafeFastFlagsOnce()
applyEngineCaps()

local PS99_RUNTIME_MUTE_GUIS = {
    ["GUIFX Holder"] = true, ["WelcomeBackFlyLayer"] = true, ["EggOpenAnimation"] = true,
    ["ArrowHolder"] = true, ["RandomDrops"] = true, ["GoalsSide"] = true,
    ["ProgressBars"] = true, ["Notifications"] = true, ["Tutorial"] = true, ["DummyGui"] = true,
    ["IslandChanged"] = true, ["RankUp"] = true, ["MasteryPerk"] = true, ["Rebirth"] = true,
    ["_PETMODELS"] = true, ["ExclusiveShop"] = true, ["_MACHINES"] = true,
    ["Guilds"] = true, ["Leagues"] = true, ["_INSTANCES"] = true,
    ["_MISC"] = true, ["EventPass"] = true, ["PaidPowerup"] = true,
    ["ExclusiveRaffle"] = true, ["FeastPass"] = true, ["WagerWindow"] = true,
    ["BoothHistory"] = true, ["Message"] = true, ["BoothPrompt"] = true,
    ["FreePet"] = true, ["PlayerProfile"] = true,
    ["LoginStreak"] = true, ["InviteFriends"] = true, ["TradeHistory"] = true,
    ["LuckyBlockDeal"] = true, ["FantasypackDeal"] = true, ["StarterpackDeal"] = true,
    ["Changelog"] = true, ["RaidSummary"] = true, ["Keybinds"] = true,
}

-- O(1) lookup tables so PS99 coin/orb spawns never trigger pcall storms
local FX_DISABLE_CLASSES = {
    ParticleEmitter = true,
    Trail = true,
    Beam = true,
    Fire = true,
    Smoke = true,
    Sparkles = true,
    Explosion = true,
    Highlight = true,
}

local LIGHT_DISABLE_CLASSES = {
    PointLight = true,
    SpotLight = true,
    SurfaceLight = true,
}

task.spawn(function()
    if not game:IsLoaded() then game.Loaded:Wait() end
    applyEngineCaps()

    local Players = game:GetService("Players")
    local RunService = game:GetService("RunService")
    local Lighting = game:GetService("Lighting")
    local Workspace = game:GetService("Workspace")
    local ReplicatedStorage = game:GetService("ReplicatedStorage")
    local SoundService = game:GetService("SoundService")
    local VirtualUser = game:GetService("VirtualUser")

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    pcall(function()
        lp.Idled:Connect(function()
            if not isCurrentRun() then return end
            pcall(function()
                VirtualUser:CaptureController()
                VirtualUser:ClickButton2(Vector2.zero)
            end)
        end)
    end)

    pcall(function()
        local lib = ReplicatedStorage:FindFirstChild("Library")
        local varsInst = lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables")))
        if varsInst and varsInst:IsA("ModuleScript") then
            local okV, vars = pcall(require, varsInst)
            if okV and type(vars) == "table" then vars.PotatoMode = true end
        end
    end)

    pcall(function()
        local pg = lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 5)
        if pg then
            for _, sg in ipairs(pg:GetChildren()) do
                if sg:IsA("ScreenGui") and PS99_RUNTIME_MUTE_GUIS[sg.Name] then
                    pcall(function() sg.Enabled = false end)
                end
            end
            local gconn = pg.ChildAdded:Connect(function(sg)
                if isCurrentRun() and sg:IsA("ScreenGui") and PS99_RUNTIME_MUTE_GUIS[sg.Name] then
                    pcall(function() sg.Enabled = false end)
                end
            end)
            if getgenv then getgenv().__XUANTAM_HEADLESS_GUI_CONN = gconn end
        end
    end)

    local function stripInstOnce(inst)
        local cls = inst.ClassName
        if FX_DISABLE_CLASSES[cls] or LIGHT_DISABLE_CLASSES[cls] then
            inst.Enabled = false
        elseif cls == "Decal" or cls == "Texture" then
            inst.Transparency = 1
        elseif cls == "Sound" then
            inst.Volume = 0
            if inst.Looped then inst.Looped = false; inst:Stop() end
        elseif cls == "MeshPart" or cls == "Part" or cls == "WedgePart" then
            inst.Material = Enum.Material.SmoothPlastic
            inst.CastShadow = false
            inst.Reflectance = 0
        end
    end

    pcall(function()
        for _, c in ipairs(Lighting:GetChildren()) do
            if c:IsA("PostEffect") then pcall(function() c.Enabled = false end) end
        end
        local ter = Workspace:FindFirstChildOfClass("Terrain")
        if ter then
            ter.WaterWaveSize = 0
            ter.WaterWaveSpeed = 0
            ter.WaterReflectance = 0
            ter.WaterTransparency = 1
            pcall(function() ter.Decoration = false end)
        end
        SoundService.AmbientReverb = Enum.ReverbType.NoReverb
    end)

    -- Throttled one-time cleanup pass on initial map parts (yields frequently to avoid frame hitch)
    task.spawn(function()
        local okD, desc = pcall(function() return Workspace:GetDescendants() end)
        if okD and desc then
            local t0 = os.clock()
            for i, inst in ipairs(desc) do
                if not isCurrentRun() then break end
                pcall(stripInstOnce, inst)
                if (i % 32) == 0 and (os.clock() - t0) >= 0.002 then
                    task.wait()
                    t0 = os.clock()
                end
            end
        end
        -- Disable 3D rendering ONCE after initial cleanup (never hammer in a loop)
        pcall(function() RunService:Set3dRenderingEnabled(false) end)
        pcall(collectgarbage, "step", 500)
    end)

    -- Ultra-cheap O(1) filter on newly spawned objects (ignores normal parts/orbs with zero pcall)
    local conn = Workspace.DescendantAdded:Connect(function(inst)
        local cls = inst.ClassName
        if FX_DISABLE_CLASSES[cls] or LIGHT_DISABLE_CLASSES[cls] then
            inst.Enabled = false
        end
    end)
    if getgenv then getgenv().__XUANTAM_HEADLESS_CONN = conn end
    if getgenv then getgenv().__XUANTAM_HEADLESS_DONE = true end

    local tickCount = 0
    while isCurrentRun() do
        task.wait(15)
        if not isCurrentRun() then break end
        tickCount = tickCount + 1
        enforceFpsGovernor()
        if (tickCount % 2) == 0 then
            pcall(collectgarbage, "step", 250)
        end
    end
end)
"""

LUA_CONSOLE_BRIDGE = r"""-- Managed by XUANTAM REJOIN v5.2: 100% Local File-System Heartbeat Bridge (Zero Network Upload)
local BRIDGE_VER = 17
if getgenv and getgenv().__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER then return end
if getgenv then
    getgenv().__XUANTAM_CONSOLE_BRIDGE = true
    getgenv().__XUANTAM_CONSOLE_BRIDGE_VER = BRIDGE_VER
end

task.spawn(function()
    local Players = game:GetService("Players")
    local HttpService = game:GetService("HttpService")
    local RunService = game:GetService("RunService")
    local GuiService = game:GetService("GuiService")
    local CoreGui = nil
    pcall(function() CoreGui = game:GetService("CoreGui") end)
    local ReplicatedStorage = nil
    pcall(function() ReplicatedStorage = game:GetService("ReplicatedStorage") end)

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    if not writefile then return end

    local uid = tostring(lp.UserId)
    local rootDir = "oc_bridge"
    local acctDir = rootDir .. "/" .. uid
    local function ensureDirs()
        if makefolder then
            if not (isfolder and isfolder(rootDir)) then pcall(makefolder, rootDir) end
            if not (isfolder and isfolder(acctDir)) then pcall(makefolder, acctDir) end
        end
    end
    ensureDirs()
    local hbPath = acctDir .. "/heartbeat.json"

    local frames = 0
    local lastWin = os.clock()
    RunService.Heartbeat:Connect(function()
        frames = frames + 1
    end)

    local function detectDisconnect()
        local errCode = 0
        pcall(function()
            local ec = GuiService:GetErrorCode()
            if ec and ec.Value and ec.Value > 0 then errCode = ec.Value end
        end)
        if errCode > 0 then return tostring(errCode), true end

        local hasPrompt = false
        local promptCode = ""
        pcall(function()
            if not CoreGui then return end
            local rpq = CoreGui:FindFirstChild("RobloxPromptGui")
            local ov = rpq and rpq:FindFirstChild("promptOverlay")
            local ep = ov and ov:FindFirstChild("ErrorPrompt")
            if ep and (not ep:IsA("GuiObject") or ep.Visible) then
                hasPrompt = true
                for _, d in ipairs(ep:GetDescendants()) do
                    if d:IsA("TextLabel") and type(d.Text) == "string" and d.Text ~= "" then
                        local hit = string.match(d.Text, "Error Code:%s*(%d+)") or string.match(d.Text, "%((%d%d%d)%)")
                        if hit then promptCode = hit break end
                    end
                end
            end
        end)
        if hasPrompt then
            return (promptCode ~= "" and promptCode or "PROMPT"), true
        end
        return "", false
    end

    local function writeHb()
        local now = os.clock()
        local dt = math.max(now - lastWin, 0.5)
        local fps = math.floor((frames / dt) + 0.5)
        frames = 0
        lastWin = now

        local pingMs = 0
        pcall(function()
            if lp.GetNetworkPing then
                pingMs = math.floor(lp:GetNetworkPing() * 1000 + 0.5)
            end
        end)

        local gameLoaded = false
        pcall(function() gameLoaded = (game:IsLoaded() == true) end)
        local worldReady = gameLoaded
        if gameLoaded and tonumber(game.GameId) == 3317771874 then
            pcall(function()
                local lib = ReplicatedStorage and ReplicatedStorage:FindFirstChild("Library")
                if lib and lib:GetAttribute("IsLoaded") == true and lp:GetAttribute("__LOADED") == true then
                    worldReady = true
                else
                    worldReady = false
                end
            end)
        end

        local errStr, hasPrompt = detectDisconnect()
        local payload = {
            user_id = uid,
            username = lp.Name,
            hwid = (getgenv and getgenv().__XUANTAM_MACHINE_HWID) or "",
            native_hwid = (getgenv and getgenv().__XUANTAM_NATIVE_HWID) or "",
            native_client_id = (getgenv and getgenv().__XUANTAM_NATIVE_CLIENT_ID) or "",
            game_id = game.GameId,
            place_id = game.PlaceId,
            job_id = game.JobId,
            fps = fps,
            ping_ms = pingMs,
            headless = (getgenv and getgenv().__XUANTAM_HEADLESS_DONE == true) or false,
            game_loaded = gameLoaded,
            world_ready = worldReady,
            error_prompt = hasPrompt,
            error_code = errStr,
            ts = os.time(),
        }
        local ok, enc = pcall(HttpService.JSONEncode, HttpService, payload)
        if ok and enc then
            if not pcall(writefile, hbPath, enc) then
                ensureDirs()
                pcall(writefile, hbPath, enc)
            end
        end
    end

    pcall(writeHb)
    while getgenv and getgenv().__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER do
        task.wait(8.0)
        pcall(writeHb)
    end
end)
"""

LUA_TABNAME = r"""-- Managed by XUANTAM REJOIN v5.2: High-Contrast Account Name Overlay
if getgenv and getgenv().__XUANTAM_TAB_OVERLAY then return end
if getgenv then getgenv().__XUANTAM_TAB_OVERLAY = true end

task.spawn(function()
    local Players = game:GetService("Players")
    local CoreGui = game:GetService("CoreGui")
    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    local parentGui = (gethui and gethui()) or CoreGui
    local old = parentGui:FindFirstChild("XuantamTabLabel")
    if old then old:Destroy() end

    local sg = Instance.new("ScreenGui")
    sg.Name = "XuantamTabLabel"
    sg.ResetOnSpawn = false
    sg.IgnoreGuiInset = true
    sg.DisplayOrder = 999999
    sg.Parent = parentGui

    local lbl = Instance.new("TextLabel")
    lbl.Name = "AccountName"
    lbl.Size = UDim2.new(0, 175, 0, 20)
    lbl.Position = UDim2.new(0.5, -87, 0, 2)
    lbl.BackgroundColor3 = Color3.fromRGB(10, 12, 16)
    lbl.BackgroundTransparency = 0.15
    lbl.BorderSizePixel = 0
    lbl.Font = Enum.Font.GothamBold
    lbl.TextSize = 11
    lbl.TextColor3 = Color3.fromRGB(255, 255, 255)
    lbl.TextTruncate = Enum.TextTruncate.AtEnd
    lbl.Text = "XUANTAM | " .. lp.Name
    lbl.Parent = sg

    local corner = Instance.new("UICorner")
    corner.CornerRadius = UDim.new(0, 5)
    corner.Parent = lbl
end)
"""

LUA_UNIFIED_HWID_TEMPLATE = r"""-- [XUANTAM_HWID_GUARD_START]
-- Managed by XUANTAM REJOIN v5.2: Zero-Race 5-Layer HWID + ClientId + HTTP Fingerprint Sync
do
    local HWID_MODE = "__HWID_MODE__"
    local TARGET_HWID = "__TARGET_HWID__"
    local TARGET_CID = "__TARGET_CLIENT_ID__"

    local g = (getgenv and getgenv()) or _G
    if not g.__XUANTAM_HWID_INIT_DONE then
        g.__XUANTAM_HWID_INIT_DONE = true

        local nativeHwid = ""
        local hwidFnNames = {
            "gethwid", "get_hwid", "GetHWID", "get_hw_id",
            "getdeviceid", "GetDeviceId", "get_device_id",
            "getfingerprint", "GetFingerprint", "get_fingerprint"
        }
        for _, fnName in ipairs(hwidFnNames) do
            local fn = g[fnName] or _G[fnName]
            if type(fn) == "function" then
                local ok, res = pcall(fn)
                if ok and type(res) == "string" and #res >= 8 then
                    nativeHwid = res
                    break
                end
            end
        end

        local nativeClientId = ""
        local okRbx, rbx = pcall(function() return game:GetService("RbxAnalyticsService") end)
        if okRbx and rbx then
            local okCid, cid = pcall(function() return rbx:GetClientId() end)
            if okCid and type(cid) == "string" and #cid >= 8 then
                nativeClientId = cid
            end
        end

        g.__XUANTAM_NATIVE_HWID = nativeHwid
        g.__XUANTAM_NATIVE_CLIENT_ID = nativeClientId

        local effectiveHwid = ""
        local effectiveCid = ""
        if HWID_MODE == "synced" and TARGET_HWID ~= "" and TARGET_HWID ~= "__TARGET_HWID__" then
            effectiveHwid = TARGET_HWID
            if TARGET_CID ~= "" and TARGET_CID ~= "__TARGET_CLIENT_ID__" then
                effectiveCid = TARGET_CID
            else
                local hex = string.gsub(string.lower(effectiveHwid), "[^0-9a-f]", "")
                if #hex == 0 then hex = "0123456789abcdef0123456789abcdef" end
                while #hex < 32 do hex = hex .. hex end
                effectiveCid = string.sub(hex, 1, 8) .. "-" .. string.sub(hex, 9, 12) .. "-4" .. string.sub(hex, 14, 16) .. "-a" .. string.sub(hex, 18, 20) .. "-" .. string.sub(hex, 21, 32)
            end
        else
            effectiveHwid = (TARGET_HWID ~= "" and TARGET_HWID ~= "__TARGET_HWID__") and TARGET_HWID or nativeHwid
            effectiveCid = (TARGET_CID ~= "" and TARGET_CID ~= "__TARGET_CLIENT_ID__") and TARGET_CID or nativeClientId
        end

        g.__XUANTAM_MACHINE_HWID = effectiveHwid ~= "" and effectiveHwid or nativeHwid
        g.__XUANTAM_MACHINE_UUID = effectiveCid ~= "" and effectiveCid or nativeClientId

        local function wrapC(fn)
            if newcclosure then
                local ok, cc = pcall(newcclosure, fn)
                if ok and type(cc) == "function" then return cc end
            end
            return fn
        end

        local function escPat(s)
            return (string.gsub(s, "([%^%$%(%)%%%.%[%]%*%+%-%?])", "%%%1"))
        end

        local function rewriteStr(str)
            if type(str) ~= "string" or str == "" then return str end
            local out = str
            if effectiveHwid ~= "" and nativeHwid ~= "" and effectiveHwid ~= nativeHwid then
                out = string.gsub(out, escPat(nativeHwid), effectiveHwid)
                out = string.gsub(out, escPat(string.lower(nativeHwid)), effectiveHwid)
                out = string.gsub(out, escPat(string.upper(nativeHwid)), effectiveHwid)
            end
            if effectiveCid ~= "" and nativeClientId ~= "" and effectiveCid ~= nativeClientId then
                out = string.gsub(out, escPat(nativeClientId), effectiveCid)
                out = string.gsub(out, escPat(string.lower(nativeClientId)), effectiveCid)
                out = string.gsub(out, escPat(string.upper(nativeClientId)), effectiveCid)
            end
            return out
        end

        if effectiveHwid ~= "" then
            local returnSyncedHwid = wrapC(function()
                return effectiveHwid
            end)
            for _, fnName in ipairs(hwidFnNames) do
                local orig = g[fnName] or _G[fnName]
                if type(orig) == "function" and hookfunction then
                    pcall(hookfunction, orig, returnSyncedHwid)
                end
                pcall(function() g[fnName] = returnSyncedHwid end)
                pcall(function() _G[fnName] = returnSyncedHwid end)
            end
        end

        local returnSyncedClientId = nil
        if effectiveCid ~= "" and okRbx and rbx then
            returnSyncedClientId = wrapC(function()
                return effectiveCid
            end)
            if hookfunction and type(rbx.GetClientId) == "function" then
                pcall(hookfunction, rbx.GetClientId, returnSyncedClientId)
            end
        end

        if HWID_MODE == "synced" and effectiveHwid ~= "" then
            local fpHeaderKeys = {
                "Noka-Fingerprint", "Delta-Fingerprint", "Exploit-Guid", "Fingerprint",
                "Sw-Fingerprint", "Codex-Fingerprint", "Flux-Fingerprint",
                "Arceus-Fingerprint", "Hydrogen-Fingerprint", "X-Hwid"
            }
            local function patchRequestTable(req)
                if type(req) ~= "table" then return req end
                if type(req.Url) == "string" then
                    req.Url = rewriteStr(req.Url)
                end
                if type(req.Body) == "string" then
                    req.Body = rewriteStr(req.Body)
                end
                local hdrs = type(req.Headers) == "table" and req.Headers or {}
                local newHdrs = {}
                for k, v in pairs(hdrs) do
                    local lk = string.lower(tostring(k))
                    if string.find(lk, "fingerprint", 1, true) or string.find(lk, "hwid", 1, true) or string.find(lk, "guid", 1, true) then
                        newHdrs[k] = effectiveHwid
                    elseif type(v) == "string" then
                        newHdrs[k] = rewriteStr(v)
                    else
                        newHdrs[k] = v
                    end
                end
                for _, hk in ipairs(fpHeaderKeys) do
                    newHdrs[hk] = effectiveHwid
                end
                req.Headers = newHdrs
                return req
            end

            local function hookHttpFn(holder, key)
                if type(holder) ~= "table" then return end
                local orig = holder[key]
                if type(orig) ~= "function" then return end
                if hookfunction then
                    local oldFn
                    oldFn = hookfunction(orig, wrapC(function(req, ...)
                        return oldFn(patchRequestTable(req), ...)
                    end))
                else
                    holder[key] = wrapC(function(req, ...)
                        return orig(patchRequestTable(req), ...)
                    end)
                end
            end

            for _, fnKey in ipairs({"request", "http_request"}) do
                hookHttpFn(g, fnKey)
                if _G ~= g then hookHttpFn(_G, fnKey) end
            end
            if type(g.syn) == "table" then hookHttpFn(g.syn, "request") end
            if type(_G.syn) == "table" and _G.syn ~= g.syn then hookHttpFn(_G.syn, "request") end
            if type(g.http) == "table" then hookHttpFn(g.http, "request") end
            if type(_G.http) == "table" and _G.http ~= g.http then hookHttpFn(_G.http, "request") end
        end

        if hookmetamethod and getnamecallmethod and not g.__XUANTAM_MM_HWID_HOOKED then
            g.__XUANTAM_MM_HWID_HOOKED = true
            local oldNc
            oldNc = hookmetamethod(game, "__namecall", wrapC(function(self, ...)
                local m = getnamecallmethod()
                if self == rbx and m == "GetClientId" and effectiveCid ~= "" then
                    return effectiveCid
                end
                if self == game and (m == "HttpGet" or m == "HttpGetAsync") then
                    local url, a2, a3 = ...
                    if type(url) == "string" then
                        return oldNc(self, rewriteStr(url), a2, a3)
                    end
                elseif self == game and (m == "HttpPost" or m == "HttpPostAsync") then
                    local url, body, a3, a4, a5 = ...
                    if type(url) == "string" or type(body) == "string" then
                        return oldNc(self, rewriteStr(url), rewriteStr(body), a3, a4, a5)
                    end
                end
                return oldNc(self, ...)
            end))

            if returnSyncedClientId then
                local oldIdx
                oldIdx = hookmetamethod(game, "__index", wrapC(function(self, k)
                    if self == rbx and k == "GetClientId" then
                        return returnSyncedClientId
                    end
                    return oldIdx(self, k)
                end))
            end
        end

        if writefile and nativeHwid ~= "" then
            task.spawn(function()
                pcall(function()
                    if makefolder and not (isfolder and isfolder("oc_bridge")) then
                        pcall(makefolder, "oc_bridge")
                    end
                    local hs = game:GetService("HttpService")
                    local data = hs:JSONEncode({
                        native_hwid = nativeHwid,
                        native_client_id = nativeClientId,
                        mode = HWID_MODE,
                        ts = os.time()
                    })
                    writefile("oc_bridge/real_hwid.json", data)
                end)
            end)
        end
    end
end
-- [XUANTAM_HWID_GUARD_END]
"""

GUARD_START_MARKER = "-- [XUANTAM_HWID_GUARD_START]"
GUARD_END_MARKER = "-- [XUANTAM_HWID_GUARD_END]"


def _lua_escape(s):
    return (s or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", "").replace("\r", "")


def build_hwid_guard_lua(cfg):
    mode = cfg.get("hwid_mode", "host")
    if mode == "synced" and cfg.get("synced_hwid"):
        target_hwid = cfg.get("synced_hwid", "")
        target_cid = cfg.get("synced_client_id", "")
    else:
        mode = "host"
        target_hwid = cfg.get("real_machine_hwid", "")
        target_cid = cfg.get("real_client_id", "")
    return (
        LUA_UNIFIED_HWID_TEMPLATE
        .replace("__HWID_MODE__", _lua_escape(mode))
        .replace("__TARGET_HWID__", _lua_escape(target_hwid))
        .replace("__TARGET_CLIENT_ID__", _lua_escape(target_cid))
    ).strip() + "\n"


def _strip_existing_hwid_guard(text):
    if GUARD_START_MARKER in text and GUARD_END_MARKER in text:
        s_idx = text.index(GUARD_START_MARKER)
        e_idx = text.index(GUARD_END_MARKER) + len(GUARD_END_MARKER)
        after = text[e_idx:].lstrip("\r\n")
        before = text[:s_idx].rstrip("\r\n")
        return (before + "\n" + after).lstrip("\r\n") if before else after
    return text


def build_lua_scripts_map(cfg):
    scripts = {
        "xuantam_headless_ram.lua": LUA_HEADLESS_RAM,
        "xuantam_console_bridge.lua": LUA_CONSOLE_BRIDGE,
        "xuantam_tabname.lua": LUA_TABNAME,
    }
    if cfg.get("unified_hwid", True):
        scripts["00_xuantam_unified_hwid.lua"] = build_hwid_guard_lua(cfg)
    return scripts


# ==============================================================================
# AUTO RS HWID EBLANS (DISCORD LUARMOR INTERACTION ENGINE)
# ==============================================================================
_EBLANS_LOCK = threading.Lock()
_EBLANS_LAST_RS_TS = 0.0
_EBLANS_IN_FLIGHT = False

_DISCORD_SUPER_PROPS = base64.b64encode(json.dumps({
    "os": "Android",
    "browser": "Chrome",
    "device": "",
    "system_locale": "vi-VN",
    "browser_user_agent": "Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "browser_version": "131.0.0.0",
    "os_version": "15",
    "referrer": "",
    "referring_domain": "",
    "referrer_current": "",
    "referring_domain_current": "",
    "release_channel": "stable",
    "client_build_number": 351284,
    "client_event_source": None
}, separators=(",", ":")).encode("utf-8")).decode("ascii")


def mask_discord_token(tok):
    t = (tok or "").strip()
    if not t:
        return "Chua nhap"
    if len(t) <= 14:
        return t[:4] + "***" + t[-3:]
    return t[:10] + "..." + t[-6:]


def parse_discord_message_url(url):
    m = re.search(r"discord(?:app)?\.com/channels/(\d+|@me)/(\d+)/(\d+)", (url or "").strip())
    if not m:
        return "", "", ""
    return m.group(1), m.group(2), m.group(3)


def _discord_http_json(method, url, token, payload=None, timeout=8):
    headers = {
        "Authorization": token.strip().strip('"').strip("'"),
        "User-Agent": "Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
        "X-Super-Properties": _DISCORD_SUPER_PROPS,
        "Origin": "https://discord.com",
        "Referer": "https://discord.com/channels/@me",
    }
    body_bytes = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")

    req = urllib.request.Request(url, data=body_bytes, headers=headers, method=method)
    ctx = ssl._create_unverified_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            status = resp.getcode()
            raw = resp.read().decode("utf-8", errors="ignore")
            data = json.loads(raw) if raw else None
            return status, data, ""
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")[:180]
        except Exception:
            pass
        return e.code, None, err_body or str(e.reason)
    except Exception as e:
        return -1, None, str(e)


def _find_reset_hwid_button(components):
    """Recursively locates the Reset HWID button custom_id inside Discord message components."""
    fallback_cid = ""
    for comp in (components or []):
        if not isinstance(comp, dict):
            continue
        ctype = comp.get("type")
        if ctype == 2:  # Button
            label = str(comp.get("label") or "").lower()
            cid = str(comp.get("custom_id") or "")
            if cid:
                if "reset" in label and "hwid" in label:
                    return cid
                if "reset" in cid.lower() or "hwid" in cid.lower():
                    fallback_cid = cid
        sub = comp.get("components")
        if isinstance(sub, list):
            hit = _find_reset_hwid_button(sub)
            if hit:
                return hit
    return fallback_cid


def execute_eblans_reset_hwid_once(cfg):
    """Sends a Discord button interaction click on the Eblans Luarmor Reset HWID panel."""
    token = (cfg.get("eblans_token") or "").strip()
    if not token:
        return False, "Chua cai Token Discord (Muc 15)"

    msg_url = (cfg.get("eblans_msg_url") or DEFAULT_EBLANS_MSG_URL).strip()
    guild_id, channel_id, message_id = parse_discord_message_url(msg_url)
    if not (channel_id and message_id):
        return False, "Link tin nhan Discord khong hop le"

    app_id = str(cfg.get("eblans_app_id") or "").strip()
    custom_id = str(cfg.get("eblans_custom_id") or "").strip()

    # Fetch message metadata if button IDs are not cached yet
    if not (app_id and custom_id):
        fetch_url = f"https://discord.com/api/v9/channels/{channel_id}/messages?around={message_id}&limit=5"
        st, msgs, err = _discord_http_json("GET", fetch_url, token, timeout=8)
        if st == 401:
            return False, "Token Discord het han hoac sai (401)"
        if st == 403:
            return False, "Acc Discord khong co quyen xem kenh nay (403)"
        if st != 200 or not isinstance(msgs, list):
            return False, f"Khong doc duoc tin nhan ({st}: {err[:60]})"

        target_msg = None
        for m in msgs:
            if isinstance(m, dict) and str(m.get("id")) == str(message_id):
                target_msg = m
                break
        if not target_msg:
            return False, "Khong tim thay tin nhan Reset HWID trong kenh"

        app_id = str(target_msg.get("application_id") or target_msg.get("author", {}).get("id") or "").strip()
        custom_id = _find_reset_hwid_button(target_msg.get("components", []))
        if not (app_id and custom_id):
            return False, "Khong tim thay nut Reset HWID tren bang Luarmor"

        cfg["eblans_app_id"] = app_id
        cfg["eblans_custom_id"] = custom_id
        atomic_write_json(CONFIG_PATH, cfg)

    # Dispatch Discord Button Interaction (type 3)
    nonce = str((int(time.time() * 1000) - 1420070400000) << 22)
    session_id = hashlib.md5(f"{token}:{os.getpid()}".encode("utf-8")).hexdigest()
    payload = {
        "type": 3,
        "nonce": nonce,
        "channel_id": channel_id,
        "message_flags": 0,
        "message_id": message_id,
        "application_id": app_id,
        "session_id": session_id,
        "data": {
            "component_type": 2,
            "custom_id": custom_id
        }
    }
    if guild_id and guild_id != "@me":
        payload["guild_id"] = guild_id

    st_post, _, err_post = _discord_http_json(
        "POST",
        "https://discord.com/api/v9/interactions",
        token,
        payload=payload,
        timeout=8
    )
    if st_post in (200, 204):
        return True, "Da an Reset HWID Eblans thanh cong!"

    # Clear cached button IDs if Discord rejected stale component metadata and retry once
    if st_post in (400, 404) and (cfg.get("eblans_app_id") or cfg.get("eblans_custom_id")):
        cfg["eblans_app_id"] = ""
        cfg["eblans_custom_id"] = ""
        atomic_write_json(CONFIG_PATH, cfg)
        return execute_eblans_reset_hwid_once(cfg)

    return False, f"Loi bam nut Discord ({st_post}: {err_post[:60]})"


def trigger_eblans_reset_hwid(cfg, reason="auto", force=False, log_fn=None, blocking=False):
    """
    Rate-limited, non-spammy wrapper for Eblans Auto Reset HWID.
    Coalesces multi-tab crash bursts into a single Discord API request.
    """
    global _EBLANS_LAST_RS_TS, _EBLANS_IN_FLIGHT

    if not force and not cfg.get("eblans_auto_rs", True):
        return False, "Auto RS HWID dang tat"
    if not (cfg.get("eblans_token") or "").strip():
        return False, "Chua nhap Token Discord"

    cooldown = max(5, int(cfg.get("eblans_rs_cooldown_sec", 15)))
    now = time.time()

    with _EBLANS_LOCK:
        if _EBLANS_IN_FLIGHT:
            return False, "Dang gui lenh RS HWID..."
        if not force and (now - _EBLANS_LAST_RS_TS) < cooldown:
            rem = int(cooldown - (now - _EBLANS_LAST_RS_TS))
            return False, f"Chong spam RS (cho {rem}s)"
        _EBLANS_LAST_RS_TS = now
        _EBLANS_IN_FLIGHT = True

    def _worker():
        global _EBLANS_IN_FLIGHT
        try:
            ok, msg = execute_eblans_reset_hwid_once(cfg)
            if log_fn:
                tag = "[Eblans RS ✓]" if ok else "[Eblans RS !]"
                log_fn(f"{tag} ({reason}) {msg}")
            return ok, msg
        finally:
            with _EBLANS_LOCK:
                _EBLANS_IN_FLIGHT = False

    if blocking:
        return _worker()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return True, "Dang tu dong RS HWID Eblans..."


# ==============================================================================
# ULTRA-LIGHTWEIGHT SYSTEM MONITOR (/proc DIRECT READ -> ~0.13% CPU)
# ==============================================================================
class SystemMonitor:
    def __init__(self):
        self._prev_proc_ticks = None
        self._prev_sys_ticks = None
        self._prev_sys_idle = None
        self._ncpu = max(1, os.cpu_count() or 1)
        self._last_cpu = 0.13
        self._last_ram = 0.1
        self.sys_ram_pct = 50.0
        self.sys_cpu_pct = 25.0

    def get_cpu_ram(self):
        try:
            with open("/proc/self/stat", "r") as f:
                s_line = f.read()
            after_comm = s_line.rsplit(")", 1)[1].split()
            proc_ticks = float(after_comm[11]) + float(after_comm[12])

            with open("/proc/stat", "r") as f:
                c_line = f.readline()
            if c_line.startswith("cpu "):
                fields = [float(x) for x in c_line.split()[1:8]]
                sys_ticks = sum(fields)
                idle_ticks = fields[3] + (fields[4] if len(fields) > 4 else 0.0)
                if self._prev_proc_ticks is not None and self._prev_sys_ticks is not None:
                    d_proc = proc_ticks - self._prev_proc_ticks
                    d_sys = sys_ticks - self._prev_sys_ticks
                    d_idle = idle_ticks - (self._prev_sys_idle or idle_ticks)
                    if d_sys > 0:
                        per_core = d_sys / float(self._ncpu)
                        usage = max(0.01, min(100.0, (d_proc / max(1.0, per_core)) * 100.0))
                        self._last_cpu = round(usage, 2)
                        sys_busy = max(0.0, min(100.0, ((d_sys - d_idle) / d_sys) * 100.0))
                        self.sys_cpu_pct = round(sys_busy, 1)
                self._prev_proc_ticks = proc_ticks
                self._prev_sys_ticks = sys_ticks
                self._prev_sys_idle = idle_ticks
        except Exception:
            pass

        try:
            mem_total = 0.0
            mem_avail = 0.0
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        mem_total = float(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        mem_avail = float(line.split()[1])
                    if mem_total > 0 and mem_avail > 0:
                        break
            vm_rss = 0.0
            with open("/proc/self/status", "r") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        vm_rss = float(line.split()[1])
                        break
            if mem_total > 0:
                if vm_rss > 0:
                    self._last_ram = round(max(0.1, min(100.0, (vm_rss / mem_total) * 100.0)), 1)
                if mem_avail > 0:
                    self.sys_ram_pct = round(max(1.0, min(100.0, ((mem_total - mem_avail) / mem_total) * 100.0)), 1)
        except Exception:
            pass

        return self._last_cpu, self._last_ram


# ==============================================================================
# ATOMIC FILE, UNIFIED MACHINE HWID & ANTI-LAG / ANTI-CRASH TUNING
# ==============================================================================
_PKG_UID_CACHE = {}
_PROTECTED_PIDS = set()


def ensure_dirs():
    try:
        os.makedirs(BASE_DIR, exist_ok=True)
    except Exception:
        pass


def atomic_write_json(path, data):
    ensure_dirs()
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass


def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(default, dict) and isinstance(data, dict):
            merged = dict(default)
            merged.update(data)
            if merged.get("unified_hwid", True):
                merged["change_acc_face_id"] = False
            return merged
        return data
    except Exception:
        return default


def run_cmd(cmd, timeout=12):
    try:
        res = subprocess.run(
            cmd,
            shell=isinstance(cmd, str),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout
        )
        return res.returncode, (res.stdout or "").strip(), (res.stderr or "").strip()
    except Exception as e:
        return -1, "", str(e)


def is_root():
    try:
        return os.geteuid() == 0
    except Exception:
        return False


def normalize_hwid_hex(raw_val):
    cleaned = re.sub(r"[^0-9a-fA-F]", "", (raw_val or "").strip()).lower()
    if len(cleaned) >= 16:
        return cleaned[:16]
    return ""


def get_or_init_machine_hwid(cfg):
    """Returns ONE stable 16-char hex HWID persisted in config.json for the entire device."""
    existing = normalize_hwid_hex(cfg.get("machine_hwid", ""))
    if existing:
        if cfg.get("machine_hwid") != existing:
            cfg["machine_hwid"] = existing
            atomic_write_json(CONFIG_PATH, cfg)
        return existing

    _, cur_aid, _ = run_cmd(["settings", "get", "secure", "android_id"], timeout=4)
    cand = normalize_hwid_hex(cur_aid)
    if not cand or cand == "0000000000000000":
        seed_parts = []
        for prop in ("ro.serialno", "ro.boot.serialno", "ro.product.model", "ro.build.fingerprint"):
            _, pv, _ = run_cmd(["getprop", prop], timeout=3)
            if pv:
                seed_parts.append(pv)
        if seed_parts:
            cand = hashlib.sha256("|".join(seed_parts).encode("utf-8")).hexdigest()[:16]
        else:
            cand = "".join(random.choices("0123456789abcdef", k=16))

    cfg["machine_hwid"] = cand
    atomic_write_json(CONFIG_PATH, cfg)
    return cand


def normalize_full_hwid(raw_val):
    s = re.sub(r"\s+", "", (raw_val or "").strip())
    if 8 <= len(s) <= 256:
        return s
    return ""


def get_all_bridge_roots(known_pkgs=None):
    roots = []
    for sroot in STORAGE_ROOTS:
        for ex in EXECUTOR_NAMES:
            cand = os.path.join(sroot, ex, "Workspace", "oc_bridge")
            if cand not in roots:
                roots.append(cand)
        for extra in glob.glob(f"{sroot}/*/Workspace/oc_bridge") + glob.glob(f"{sroot}/*/workspace/oc_bridge"):
            if extra not in roots:
                roots.append(extra)
    pkgs = known_pkgs if known_pkgs is not None else get_installed_roblox_packages()
    for p in pkgs:
        ddir = get_pkg_data_dir(p)
        for pkg_ws in glob.glob(f"{ddir}/files/*/Workspace/oc_bridge") + glob.glob(f"{ddir}/files/*/workspace/oc_bridge"):
            if pkg_ws not in roots:
                roots.append(pkg_ws)
        for sroot in STORAGE_ROOTS:
            for ext_ws in glob.glob(f"{sroot}/Android/data/{p}/files/*/Workspace/oc_bridge"):
                if ext_ws not in roots:
                    roots.append(ext_ws)
    return roots


def read_captured_real_hwid(cfg, known_pkgs=None):
    """Reads true native gethwid() & GetClientId() captured by 00_xuantam_unified_hwid.lua."""
    best_ts = -1
    best_hwid = ""
    best_cid = ""

    for root in get_all_bridge_roots(known_pkgs):
        if not os.path.isdir(root):
            continue
        rh_file = os.path.join(root, "real_hwid.json")
        if os.path.isfile(rh_file):
            try:
                with open(rh_file, "r", encoding="utf-8") as f:
                    obj = json.load(f)
                if isinstance(obj, dict):
                    nh = normalize_full_hwid(obj.get("native_hwid", ""))
                    nc = re.sub(r"\s+", "", str(obj.get("native_client_id", "")).strip())
                    ts = int(obj.get("ts", 0))
                    if nh and ts >= best_ts:
                        best_ts = ts
                        best_hwid = nh
                        best_cid = nc
            except Exception:
                pass
        try:
            for sub in os.listdir(root):
                hb_file = os.path.join(root, sub, "heartbeat.json")
                if not os.path.isfile(hb_file):
                    continue
                try:
                    with open(hb_file, "r", encoding="utf-8") as f:
                        obj = json.load(f)
                    if isinstance(obj, dict):
                        nh = normalize_full_hwid(obj.get("native_hwid", ""))
                        nc = re.sub(r"\s+", "", str(obj.get("native_client_id", "")).strip())
                        ts = int(obj.get("ts", 0))
                        if nh and ts >= best_ts:
                            best_ts = ts
                            best_hwid = nh
                            best_cid = nc
                except Exception:
                    continue
        except Exception:
            continue

    changed = False
    if best_hwid and cfg.get("real_machine_hwid") != best_hwid:
        cfg["real_machine_hwid"] = best_hwid
        changed = True
    if best_cid and cfg.get("real_client_id") != best_cid:
        cfg["real_client_id"] = best_cid
        changed = True
    if changed:
        atomic_write_json(CONFIG_PATH, cfg)

    return cfg.get("real_machine_hwid", ""), cfg.get("real_client_id", "")


def _rewrite_ssaid_xml_text(xml_text, target_pkgs, hwid_16):
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return xml_text, 0

    updated = 0
    seen_pkgs = set()
    max_id = 0

    for elem in root.findall("setting"):
        sid = elem.get("id", "")
        if sid.isdigit():
            max_id = max(max_id, int(sid))
        pkg = elem.get("package", "")
        if pkg in target_pkgs:
            seen_pkgs.add(pkg)
            if elem.get("value") != hwid_16 or elem.get("defaultValue") != hwid_16:
                elem.set("value", hwid_16)
                elem.set("defaultValue", hwid_16)
                updated += 1

    for pkg in sorted(target_pkgs):
        if pkg not in seen_pkgs:
            max_id += 1
            new_el = ET.SubElement(root, "setting")
            new_el.set("id", str(max_id))
            new_el.set("name", "userkey")
            new_el.set("value", hwid_16)
            new_el.set("package", pkg)
            new_el.set("defaultValue", hwid_16)
            new_el.set("defaultSysSet", "false")
            new_el.set("tag", "null")
            updated += 1

    if updated == 0:
        return xml_text, 0

    out_xml = '<?xml version=\'1.0\' encoding=\'UTF-8\' standalone=\'yes\' ?>\n' + ET.tostring(root, encoding="unicode")
    return out_xml, updated


def sync_unified_android_id(cfg, pkgs=None):
    """Synchronizes ONE unified machine HWID across global android_id & per-package SSAID."""
    hwid_16 = get_or_init_machine_hwid(cfg)
    if not is_root():
        return hwid_16, 0

    run_cmd(["settings", "put", "secure", "android_id", hwid_16], timeout=4)

    target_pkgs = set(pkgs or get_installed_roblox_packages())
    total_updated = 0

    ssaid_files = sorted(glob.glob("/data/system/users/*/settings_ssaid.xml"))
    if not ssaid_files and os.path.isfile("/data/system/users/0/settings_ssaid.xml"):
        ssaid_files = ["/data/system/users/0/settings_ssaid.xml"]

    for sfile in ssaid_files:
        try:
            with open(sfile, "rb") as f:
                raw = f.read()
            if not raw:
                continue

            bak_file = sfile + ".xuantam_bak"
            if not os.path.exists(bak_file):
                try:
                    shutil.copy2(sfile, bak_file)
                except Exception:
                    pass

            is_abx = raw.startswith(b"ABX\x00")
            if is_abx:
                if not (os.path.exists("/system/bin/abx2xml") and os.path.exists("/system/bin/xml2abx")):
                    continue
                tmp_xml = os.path.join(BASE_DIR, "tmp_ssaid.xml")
                tmp_abx = os.path.join(BASE_DIR, "tmp_ssaid.abx")
                rc1, _, _ = run_cmd(["/system/bin/abx2xml", sfile, tmp_xml], timeout=6)
                if rc1 != 0 or not os.path.isfile(tmp_xml):
                    continue
                with open(tmp_xml, "r", encoding="utf-8", errors="ignore") as rf:
                    xml_str = rf.read()
                new_xml, cnt = _rewrite_ssaid_xml_text(xml_str, target_pkgs, hwid_16)
                if cnt > 0:
                    with open(tmp_xml, "w", encoding="utf-8") as wf:
                        wf.write(new_xml)
                    rc2, _, _ = run_cmd(["/system/bin/xml2abx", tmp_xml, tmp_abx], timeout=6)
                    if rc2 == 0 and os.path.isfile(tmp_abx):
                        os.replace(tmp_abx, sfile)
                        os.chown(sfile, 1000, 1000)
                        os.chmod(sfile, 0o600)
                        run_cmd(["restorecon", sfile], timeout=4)
                        total_updated += cnt
                for tf in (tmp_xml, tmp_abx):
                    if os.path.exists(tf):
                        try:
                            os.remove(tf)
                        except Exception:
                            pass
            else:
                xml_str = raw.decode("utf-8", errors="ignore")
                new_xml, cnt = _rewrite_ssaid_xml_text(xml_str, target_pkgs, hwid_16)
                if cnt > 0:
                    tmp_out = sfile + ".tmp"
                    with open(tmp_out, "w", encoding="utf-8") as wf:
                        wf.write(new_xml)
                    os.replace(tmp_out, sfile)
                    os.chown(sfile, 1000, 1000)
                    os.chmod(sfile, 0o600)
                    run_cmd(["restorecon", sfile], timeout=4)
                    total_updated += cnt
        except Exception:
            continue

    return hwid_16, total_updated


def protect_termux_from_oom():
    """Prevents Android LMKD & Phantom Process Killer from crashing Termux & tunes VM/UI responsiveness."""
    if not is_root():
        return
    for pid_str in [str(os.getpid()), str(os.getppid())]:
        try:
            with open(f"/proc/{pid_str}/oom_score_adj", "w") as f:
                f.write("-1000")
        except Exception:
            pass
    try:
        for pid_str in os.listdir("/proc"):
            if not pid_str.isdigit():
                continue
            try:
                with open(f"/proc/{pid_str}/cmdline", "rb") as f:
                    raw = f.read().replace(b"\x00", b"").decode("utf-8", errors="ignore")
                if "com.termux" in raw:
                    with open(f"/proc/{pid_str}/oom_score_adj", "w") as f:
                        f.write("-1000")
            except Exception:
                continue
    except Exception:
        pass

    run_cmd(["settings", "put", "global", "settings_enable_monitor_phantom_procs", "false"], timeout=4)
    run_cmd(["device_config", "put", "activity_manager", "max_phantom_processes", "2147483647"], timeout=4)
    run_cmd(["device_config", "put", "activity_manager", "max_cached_processes", "64"], timeout=4)
    run_cmd(["settings", "put", "global", "activity_manager_constants", "max_cached_processes=64"], timeout=4)

    run_cmd(["settings", "put", "global", "window_animation_scale", "0"], timeout=3)
    run_cmd(["settings", "put", "global", "transition_animation_scale", "0"], timeout=3)
    run_cmd(["settings", "put", "global", "animator_duration_scale", "0"], timeout=3)
    for vm_path, vm_val in (
        ("/proc/sys/vm/swappiness", "100"),
        ("/proc/sys/vm/vfs_cache_pressure", "200"),
    ):
        try:
            if os.path.exists(vm_path):
                with open(vm_path, "w") as f:
                    f.write(vm_val)
        except Exception:
            pass

    try:
        with open("/sys/power/wake_lock", "w") as f:
            f.write("xuantam_rejoin_guard")
    except Exception:
        pass


def tune_android_for_multi_tab(pkgs):
    if not is_root() or not pkgs:
        return
    for p in pkgs:
        run_cmd(["dumpsys", "deviceidle", "whitelist", f"+{p}"], timeout=4)
        run_cmd(["cmd", "appops", "set", p, "RUN_IN_BACKGROUND", "allow"], timeout=4)
        run_cmd(["cmd", "appops", "set", p, "RUN_ANY_IN_BACKGROUND", "allow"], timeout=4)


def scan_and_protect_roblox_pids(known_pkgs=None):
    global _PROTECTED_PIDS
    running = {}
    known_list = list(known_pkgs) if known_pkgs else []
    known_set = set(known_list)
    uid_to_pkg = {}
    for p in known_list:
        uid, _ = get_pkg_uid_gid(p)
        if uid is not None and uid >= 10000:
            uid_to_pkg[uid] = p

    can_write_oom = is_root()
    live_pid_ints = set()

    try:
        for pid_str in os.listdir("/proc"):
            if not pid_str.isdigit():
                continue
            pid_int = int(pid_str)
            live_pid_ints.add(pid_int)
            matched_pkg = None
            is_main_proc = False

            try:
                with open(f"/proc/{pid_str}/cmdline", "rb") as f:
                    raw = f.read().replace(b"\x00", b"").decode("utf-8", errors="ignore").strip()
                if raw:
                    base_pkg = raw.split(":")[0]
                    low = base_pkg.lower()
                    if base_pkg in known_set or any(k in low for k in ("roblox", "rblx", "robiox", "noka")):
                        matched_pkg = base_pkg
                        is_main_proc = (":" not in raw)

                if not matched_pkg and uid_to_pkg:
                    st = os.stat(f"/proc/{pid_str}")
                    matched_pkg = uid_to_pkg.get(st.st_uid)

                if matched_pkg:
                    if is_main_proc or matched_pkg not in running:
                        running[matched_pkg] = pid_int
                    if can_write_oom and pid_int not in _PROTECTED_PIDS:
                        try:
                            with open(f"/proc/{pid_str}/oom_score_adj", "w") as f:
                                f.write("-800")
                            _PROTECTED_PIDS.add(pid_int)
                        except Exception:
                            pass
            except Exception:
                continue
    except Exception:
        pass

    if _PROTECTED_PIDS:
        _PROTECTED_PIDS.intersection_update(live_pid_ints)

    return running


def get_running_pids(known_pkgs=None):
    return scan_and_protect_roblox_pids(known_pkgs)


def relieve_system_memory():
    if not is_root():
        return
    try:
        os.sync()
        with open("/proc/sys/vm/drop_caches", "w") as f:
            f.write("1")
    except Exception:
        pass


def clear_screen():
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def mask_name(name, enabled=True):
    if not name or name == "Unknown":
        return "Unknown"
    if not enabled:
        return name
    if len(name) <= 4:
        return "***" + name[-1:]
    return "***" + name[-4:]


# ==============================================================================
# AUTOEXECUTE SELF-HEALING AUDITOR & MULTI-PATH LUA DEPLOYER
# ==============================================================================
STORAGE_ROOTS = [
    "/storage/emulated/0",
    "/sdcard",
    "/data/media/0",
]

EXECUTOR_NAMES = [
    "Delta", "delta", "Noka", "noka", "Codex", "codex", "Fluxus", "fluxus",
    "Arceus X", "ArceusX", "Hydrogen", "Krnl", "VegaX", "Ronix", "Cryptic"
]

AUTOEXEC_SUBNAMES = ["Autoexecute", "autoexec", "AutoExec"]

_CACHED_BRIDGE_ROOTS = []
_CACHED_BRIDGE_TS = 0.0


def _discover_autoexecute_dirs(known_pkgs=None):
    found = []

    def _add(path):
        if path and path not in found:
            found.append(path)

    for sroot in STORAGE_ROOTS:
        if not os.path.isdir(sroot):
            continue
        for ex in EXECUTOR_NAMES:
            ex_dir = os.path.join(sroot, ex)
            if os.path.isdir(ex_dir):
                matched_sub = False
                for sub in AUTOEXEC_SUBNAMES:
                    cand = os.path.join(ex_dir, sub)
                    if os.path.isdir(cand):
                        _add(cand)
                        matched_sub = True
                if not matched_sub:
                    _add(os.path.join(ex_dir, "Autoexecute"))
        for pat in (
            f"{sroot}/*Delta*/Autoexecute",
            f"{sroot}/*delta*/autoexec",
            f"{sroot}/*Noka*/Autoexecute",
            f"{sroot}/*noka*/autoexec",
            f"{sroot}/*Codex*/Autoexecute",
            f"{sroot}/*Fluxus*/Autoexecute",
            f"{sroot}/*Arceus*/Autoexecute",
        ):
            for hit in glob.glob(pat):
                _add(hit)

    for default_delta in ("/storage/emulated/0/Delta/Autoexecute", "/data/media/0/Delta/Autoexecute"):
        parent = os.path.dirname(os.path.dirname(default_delta))
        if os.path.isdir(parent):
            _add(default_delta)

    if known_pkgs:
        for p in known_pkgs:
            ddir = get_pkg_data_dir(p)
            for pat in (
                f"{ddir}/files/*/Autoexecute",
                f"{ddir}/files/*/autoexec",
                f"{ddir}/files/Delta/Autoexecute",
                f"{ddir}/app_delta/Autoexecute",
            ):
                for hit in glob.glob(pat):
                    _add(hit)
            for sroot in STORAGE_ROOTS:
                ext_pkg = f"{sroot}/Android/data/{p}/files"
                if os.path.isdir(ext_pkg):
                    for hit in glob.glob(f"{ext_pkg}/*/Autoexecute") + glob.glob(f"{ext_pkg}/*/autoexec"):
                        _add(hit)

    return found


def verify_and_repair_autoexecute(cfg, known_pkgs=None, force_rewrite=False):
    scripts_map = build_lua_scripts_map(cfg)
    managed_names = set(scripts_map.keys()) | {"00_xuantam_unified_hwid.lua", "xuantam_unified_hwid.lua"}
    unified_on = bool(cfg.get("unified_hwid", True))
    guard_header = build_hwid_guard_lua(cfg) if unified_on else ""

    target_dirs = _discover_autoexecute_dirs(known_pkgs)
    dirs_checked = 0
    files_repaired = 0
    files_ok = 0

    media_uid, media_gid = None, None
    try:
        st = os.stat("/data/media/0")
        media_uid, media_gid = st.st_uid, st.st_gid
    except Exception:
        try:
            st = os.stat("/storage/emulated/0")
            media_uid, media_gid = st.st_uid, st.st_gid
        except Exception:
            pass

    for d in target_dirs:
        try:
            if not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
            if media_uid is not None and media_gid is not None:
                try:
                    os.chown(os.path.dirname(d), media_uid, media_gid)
                    os.chmod(os.path.dirname(d), 0o777)
                    os.chown(d, media_uid, media_gid)
                    os.chmod(d, 0o777)
                except Exception:
                    pass
        except Exception:
            continue

        if not os.path.isdir(d):
            continue
        dirs_checked += 1

        legacy_hwid_lua = os.path.join(d, "xuantam_unified_hwid.lua")
        if os.path.isfile(legacy_hwid_lua):
            try:
                os.remove(legacy_hwid_lua)
            except Exception:
                pass
        if not unified_on:
            old_hwid_lua = os.path.join(d, "00_xuantam_unified_hwid.lua")
            if os.path.isfile(old_hwid_lua):
                try:
                    os.remove(old_hwid_lua)
                except Exception:
                    pass

        ordered_items = []
        if "00_xuantam_unified_hwid.lua" in scripts_map:
            ordered_items.append(("00_xuantam_unified_hwid.lua", scripts_map["00_xuantam_unified_hwid.lua"]))
        for fname, content in scripts_map.items():
            if fname != "00_xuantam_unified_hwid.lua":
                ordered_items.append((fname, content))

        for fname, content in ordered_items:
            fpath = os.path.join(d, fname)
            need_write = force_rewrite
            if not need_write:
                if not os.path.isfile(fpath):
                    need_write = True
                else:
                    try:
                        with open(fpath, "r", encoding="utf-8", errors="ignore") as rf:
                            existing = rf.read()
                        if existing != content:
                            need_write = True
                    except Exception:
                        need_write = True

            if need_write:
                try:
                    tmp_f = fpath + ".tmp"
                    with open(tmp_f, "w", encoding="utf-8") as wf:
                        wf.write(content)
                    os.replace(tmp_f, fpath)
                    if media_uid is not None and media_gid is not None:
                        try:
                            os.chown(fpath, media_uid, media_gid)
                            os.chmod(fpath, 0o666)
                        except Exception:
                            pass
                    files_repaired += 1
                except Exception:
                    try:
                        with open(fpath, "w", encoding="utf-8") as wf:
                            wf.write(content)
                        files_repaired += 1
                    except Exception:
                        pass
            else:
                files_ok += 1

        try:
            for entry in os.listdir(d):
                if entry in managed_names or entry.endswith(".tmp"):
                    continue
                if not entry.lower().endswith((".lua", ".txt")):
                    continue
                upath = os.path.join(d, entry)
                if not os.path.isfile(upath):
                    continue
                try:
                    with open(upath, "r", encoding="utf-8", errors="ignore") as rf:
                        orig_txt = rf.read()
                    clean_body = _strip_existing_hwid_guard(orig_txt)
                    desired_txt = (guard_header + "\n" + clean_body) if unified_on else clean_body
                    if orig_txt != desired_txt:
                        tmp_u = upath + ".tmp"
                        with open(tmp_u, "w", encoding="utf-8") as wf:
                            wf.write(desired_txt)
                        os.replace(tmp_u, upath)
                        if media_uid is not None and media_gid is not None:
                            try:
                                os.chown(upath, media_uid, media_gid)
                                os.chmod(upath, 0o666)
                            except Exception:
                                pass
                        files_repaired += 1
                except Exception:
                    continue
        except Exception:
            pass

    return dirs_checked, files_repaired, files_ok


def read_all_heartbeats(known_pkgs=None):
    global _CACHED_BRIDGE_ROOTS, _CACHED_BRIDGE_TS
    now = time.time()

    if not _CACHED_BRIDGE_ROOTS or (now - _CACHED_BRIDGE_TS) > 25.0:
        roots = []
        for sroot in STORAGE_ROOTS:
            for ex in EXECUTOR_NAMES:
                cand = os.path.join(sroot, ex, "Workspace", "oc_bridge")
                if cand not in roots:
                    roots.append(cand)
            for extra in glob.glob(f"{sroot}/*/Workspace/oc_bridge") + glob.glob(f"{sroot}/*/workspace/oc_bridge"):
                if extra not in roots:
                    roots.append(extra)
        if known_pkgs:
            for p in known_pkgs:
                ddir = get_pkg_data_dir(p)
                for pkg_ws in glob.glob(f"{ddir}/files/*/Workspace/oc_bridge") + glob.glob(f"{ddir}/files/*/workspace/oc_bridge"):
                    if pkg_ws not in roots:
                        roots.append(pkg_ws)
                for sroot in STORAGE_ROOTS:
                    for ext_ws in glob.glob(f"{sroot}/Android/data/{p}/files/*/Workspace/oc_bridge"):
                        if ext_ws not in roots:
                            roots.append(ext_ws)
        _CACHED_BRIDGE_ROOTS = roots
        _CACHED_BRIDGE_TS = now

    hb_by_uid = {}
    hb_by_user = {}
    for root in _CACHED_BRIDGE_ROOTS:
        if not os.path.isdir(root):
            continue
        try:
            for sub in os.listdir(root):
                hb_file = os.path.join(root, sub, "heartbeat.json")
                if not os.path.isfile(hb_file):
                    continue
                try:
                    with open(hb_file, "r", encoding="utf-8") as f:
                        obj = json.load(f)
                    if isinstance(obj, dict):
                        uid = str(obj.get("user_id", ""))
                        uname = str(obj.get("username", "")).lower()
                        ts = int(obj.get("ts", 0))
                        if uid:
                            prev = hb_by_uid.get(uid)
                            if not prev or ts >= int(prev.get("ts", 0)):
                                hb_by_uid[uid] = obj
                        if uname:
                            prev_u = hb_by_user.get(uname)
                            if not prev_u or ts >= int(prev_u.get("ts", 0)):
                                hb_by_user[uname] = obj
                except Exception:
                    continue
        except Exception:
            continue
    return hb_by_uid, hb_by_user


# ==============================================================================
# ANDROID PACKAGE, PROCESS, COOKIE & ACCOUNT HELPERS
# ==============================================================================
KNOWN_EXECUTOR_CLONE_HINTS = (
    "roblox", "rblx", "robiox", "delta", "noka", "codex", "fluxus", "arceus",
    "krnl", "hydrogen", "vegax", "trigon", "evon", "cryptic", "ronix",
    "alysse", "appleware"
)

SYSTEM_PKG_PREFIXES = (
    "com.android.", "com.google.", "android", "com.redfinger.",
    "com.termux", "com.qualcomm.", "com.sec.", "com.miui.",
    "com.huawei.", "com.oppo.", "com.vivo.", "org.lineageos."
)


def ensure_system_path():
    cur_path = os.environ.get("PATH", "")
    extra_bins = ["/system/bin", "/system/xbin", "/vendor/bin", "/sbin", "/su/bin", "/magisk/.core/bin"]
    parts = [p for p in cur_path.split(":") if p]
    for b in extra_bins:
        if b not in parts and os.path.isdir(b):
            parts.append(b)
    os.environ["PATH"] = ":".join(parts)


def get_pkg_data_dir(pkg):
    p0 = f"/data/data/{pkg}"
    if os.path.isdir(p0):
        return p0
    for hit in sorted(glob.glob(f"/data/user/*/{pkg}")):
        if os.path.isdir(hit):
            return hit
    return p0


def get_pkg_user_id(pkg):
    if os.path.isdir(f"/data/data/{pkg}"):
        return "0"
    for hit in sorted(glob.glob(f"/data/user/*/{pkg}")):
        parts = hit.split("/")
        if len(parts) >= 4 and parts[3].isdigit():
            return parts[3]
    return "0"


def _apk_has_roblox_engine(apk_or_dir):
    if not apk_or_dir:
        return False
    check_dirs = []
    apk_files = []
    if os.path.isfile(apk_or_dir):
        apk_files.append(apk_or_dir)
        check_dirs.append(os.path.dirname(apk_or_dir))
    elif os.path.isdir(apk_or_dir):
        check_dirs.append(apk_or_dir)

    for d in check_dirs:
        for lib_hit in glob.glob(os.path.join(d, "lib", "*", "libroblox.so")):
            if os.path.exists(lib_hit):
                return True
        for zf in glob.glob(os.path.join(d, "*.apk")):
            if zf not in apk_files:
                apk_files.append(zf)

    for zpath in apk_files[:4]:
        try:
            with zipfile.ZipFile(zpath, "r") as zf:
                for entry in zf.namelist():
                    if entry.endswith("libroblox.so") or "com/roblox/client" in entry:
                        return True
        except Exception:
            continue
    return False


def _is_roblox_clone_pkg(pkg, apk_path=""):
    low = pkg.lower()
    if low.startswith(SYSTEM_PKG_PREFIXES):
        return False
    if any(k in low for k in KNOWN_EXECUTOR_CLONE_HINTS):
        return True

    data_dir = get_pkg_data_dir(pkg)
    for lib_hit in glob.glob(f"{data_dir}/lib/*/libroblox.so"):
        if os.path.exists(lib_hit):
            return True

    if apk_path and _apk_has_roblox_engine(apk_path):
        return True

    for app_hit in (
        glob.glob(f"/data/app/*{pkg}*")
        + glob.glob(f"/data/app/*/*{pkg}*")
    ):
        if _apk_has_roblox_engine(app_hit):
            return True
    return False


def is_package_actually_installed(pkg, live_installed_set=None):
    if live_installed_set is not None:
        return pkg in live_installed_set
    pkg_list_file = "/data/system/packages.list"
    if os.path.isfile(pkg_list_file):
        try:
            with open(pkg_list_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith(pkg + " "):
                        return True
            return False
        except Exception:
            pass
    pm_bin = "/system/bin/pm" if os.path.exists("/system/bin/pm") else "pm"
    rc, out, _ = run_cmd([pm_bin, "path", pkg], timeout=5)
    return rc == 0 and "package:" in out


def get_installed_roblox_packages():
    ensure_system_path()
    pkgs = set()
    pkg_apk_map = {}
    registered_pkgs = set()

    pkg_list_file = "/data/system/packages.list"
    has_pkg_list = os.path.isfile(pkg_list_file)
    if has_pkg_list:
        try:
            with open(pkg_list_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 4:
                        p_name = parts[0].strip()
                        d_path = parts[3].strip()
                        registered_pkgs.add(p_name)
                        apk_guess = ""
                        for tok in parts[4:]:
                            if tok.startswith("/data/app/") or tok.endswith(".apk"):
                                apk_guess = tok
                                break
                        if p_name:
                            pkg_apk_map[p_name] = apk_guess
                        if d_path and os.path.isdir(d_path):
                            if _is_roblox_clone_pkg(p_name, apk_guess):
                                pkgs.add(p_name)
        except Exception:
            has_pkg_list = False

    data_roots = ["/data/data"]
    if os.path.isdir("/data/user"):
        for u in os.listdir("/data/user"):
            upath = os.path.join("/data/user", u)
            if os.path.isdir(upath):
                data_roots.append(upath)

    for root in data_roots:
        try:
            if os.path.isdir(root):
                for entry in os.listdir(root):
                    if has_pkg_list and entry not in registered_pkgs:
                        continue
                    if entry not in pkgs and _is_roblox_clone_pkg(entry, pkg_apk_map.get(entry, "")):
                        pkgs.add(entry)
        except Exception:
            pass

    if not pkgs:
        pm_cmds = [
            ["/system/bin/pm", "list", "packages", "-f"],
            ["pm", "list", "packages", "-f"],
            ["/system/bin/cmd", "package", "list", "packages", "-f"],
            ["/system/bin/pm", "list", "packages", "--user", "all", "-f"],
        ]
        for cmd in pm_cmds:
            rc, out, _ = run_cmd(cmd, timeout=10)
            if rc == 0 and out:
                found_any_line = False
                for line in out.splitlines():
                    line = line.strip()
                    if not line.startswith("package:"):
                        continue
                    found_any_line = True
                    body = line[len("package:"):]
                    apk_path = ""
                    pkg_name = body
                    if "=" in body:
                        apk_path, pkg_name = body.rsplit("=", 1)
                    pkg_name = pkg_name.strip()
                    if pkg_name and pkg_name not in pkgs and _is_roblox_clone_pkg(pkg_name, apk_path):
                        pkgs.add(pkg_name)
                if found_any_line and pkgs:
                    break

    return sorted(pkgs)


def sync_package_map(cfg, pkg_map, allow_auto_add=True):
    live_pkgs = get_installed_roblox_packages()
    live_set = set(live_pkgs)
    changed = False
    removed = []
    added = []

    for p in list(pkg_map.keys()):
        if p not in live_set:
            del pkg_map[p]
            _PKG_UID_CACHE.pop(p, None)
            removed.append(p)
            changed = True

    if (allow_auto_add and cfg.get("auto_sync_packages", True)) or (not pkg_map and live_pkgs):
        default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
        active_uri = cfg.get("active_launch_uri") or f"roblox://placeId={default_pid}"
        active_label = cfg.get("active_label") or f"Pet Sim 99 ({default_pid})"
        for p in live_pkgs:
            if p not in pkg_map:
                uname, uid = extract_account_info(p)
                pkg_map[p] = {
                    "package": p,
                    "username": uname,
                    "user_id": uid,
                    "place_id": default_pid,
                    "launch_uri": active_uri,
                    "label": active_label
                }
                added.append(p)
                changed = True

    if changed:
        atomic_write_json(PACKAGES_PATH, pkg_map)
    return pkg_map, removed, added


def extract_account_info(pkg):
    username = "Unknown"
    user_id = ""
    base = get_pkg_data_dir(pkg)
    if not os.path.isdir(base):
        return username, user_id

    candidates = glob.glob(f"{base}/shared_prefs/*.xml") + glob.glob(f"{base}/files/*.json")
    for path in candidates:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read(65536)
            if not user_id:
                m_id = re.search(r'(?:UserId|userId|user_id|userid|RobloxUserId)["\'>:=\s]+(\d{5,15})', txt)
                if m_id:
                    user_id = m_id.group(1)
            if username == "Unknown":
                m_un = re.search(r'(?:Username|username|user_name)["\'>:=\s]+([A-Za-z0-9_]{3,20})', txt)
                if m_un and m_un.group(1).lower() not in ("true", "false", "null", "roblox"):
                    username = m_un.group(1)
            if username != "Unknown" and user_id:
                break
        except Exception:
            continue
    return username, user_id


def get_pkg_uid_gid(pkg):
    cached = _PKG_UID_CACHE.get(pkg)
    if cached is not None:
        return cached
    try:
        st = os.stat(get_pkg_data_dir(pkg))
        res = (st.st_uid, st.st_gid)
        _PKG_UID_CACHE[pkg] = res
        return res
    except Exception:
        return None, None


def fix_pkg_permissions(pkg, target_path):
    uid, gid = get_pkg_uid_gid(pkg)
    if uid is not None and gid is not None:
        try:
            os.chown(target_path, uid, gid)
            os.chmod(target_path, 0o660)
        except Exception:
            pass
    run_cmd(["restorecon", "-R", target_path], timeout=5)


def parse_server_target(raw_input, default_place_id=PS99_PLACE_ID):
    s = (raw_input or "").strip()
    pid_fallback = default_place_id or PS99_PLACE_ID
    if not s:
        return pid_fallback, f"roblox://placeId={pid_fallback}", f"Pet Sim 99 ({pid_fallback})"

    if s.isdigit():
        return s, f"roblox://placeId={s}", f"PlaceID ({s})"

    m_place = re.search(r'/games/(\d+)', s) or re.search(r'placeId=(\d+)', s, re.I)
    place_id = m_place.group(1) if m_place else pid_fallback

    m_code = re.search(r'(?:privateServerLinkCode|linkCode)=([A-Za-z0-9_-]+)', s, re.I)
    if m_code:
        code = m_code.group(1)
        return place_id, f"roblox://placeId={place_id}&linkCode={code}", f"VIP ({place_id})"

    if "roblox.com/share" in s:
        return place_id, s, "Share Server Link"

    if s.startswith("roblox://"):
        return place_id, s, s[:28]

    return pid_fallback, f"roblox://placeId={pid_fallback}", f"Pet Sim 99 ({pid_fallback})"


def _resolve_launcher_component(pkg, user_id="0"):
    cmd_bin = "/system/bin/cmd" if os.path.exists("/system/bin/cmd") else "cmd"
    rc, out, _ = run_cmd([cmd_bin, "package", "resolve-activity", "--brief", "--user", user_id, pkg], timeout=6)
    if rc == 0 and out:
        for line in reversed(out.splitlines()):
            line = line.strip()
            if "/" in line and not line.startswith("priority"):
                return line
    return ""


def _wait_until_pkg_alive(pkg, timeout_sec=5.0):
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        pids = scan_and_protect_roblox_pids([pkg])
        if pkg in pids:
            return True
        time.sleep(0.5)
    return False


def launch_roblox_package(pkg, launch_uri, bypass=False, change_face_id=False, unified_hwid=True):
    ensure_system_path()
    if not is_package_actually_installed(pkg):
        return False

    data_dir = get_pkg_data_dir(pkg)
    user_id = get_pkg_user_id(pkg)

    if change_face_id and not unified_hwid:
        new_aid = "".join(random.choices("0123456789abcdef", k=16))
        run_cmd(["settings", "put", "secure", "android_id", new_aid], timeout=5)

    if bypass and pkg not in scan_and_protect_roblox_pids([pkg]):
        for sub in ["cache", "code_cache", "app_webview/Default/GPUCache", "app_webview/Default/Code Cache"]:
            cpath = f"{data_dir}/{sub}"
            if os.path.isdir(cpath):
                try:
                    shutil.rmtree(cpath, ignore_errors=True)
                except Exception:
                    pass

    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    cmd1 = [
        am_bin, "start",
        "--user", user_id,
        "-p", pkg,
        "-a", "android.intent.action.VIEW",
        "-d", launch_uri,
        "--activity-single-top"
    ]
    rc, out, err = run_cmd(cmd1, timeout=10)
    combined = (out + " " + err).lower()
    if rc == 0 and "error:" not in combined and "unable to resolve" not in combined:
        if _wait_until_pkg_alive(pkg, timeout_sec=5.0):
            return True

    for act in (
        f"{pkg}/com.roblox.client.ActivityProtocolLaunch",
        f"{pkg}/com.roblox.client.startup.ActivitySplash",
        f"{pkg}/com.roblox.client.ActivityNativeMain",
    ):
        cmd2 = [
            am_bin, "start",
            "--user", user_id,
            "-n", act,
            "-a", "android.intent.action.VIEW",
            "-d", launch_uri
        ]
        rc2, out2, err2 = run_cmd(cmd2, timeout=8)
        comb2 = (out2 + " " + err2).lower()
        if rc2 == 0 and "error:" not in comb2 and "does not exist" not in comb2:
            if _wait_until_pkg_alive(pkg, timeout_sec=5.0):
                return True

    comp = _resolve_launcher_component(pkg, user_id)
    if comp:
        run_cmd([am_bin, "start", "--user", user_id, "-n", comp], timeout=8)
    else:
        monkey_bin = "/system/bin/monkey" if os.path.exists("/system/bin/monkey") else "monkey"
        run_cmd([monkey_bin, "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], timeout=8)

    if _wait_until_pkg_alive(pkg, timeout_sec=4.5):
        run_cmd(cmd1, timeout=8)
        return True
    return False


def force_stop_package(pkg):
    ensure_system_path()
    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    user_id = get_pkg_user_id(pkg)
    run_cmd([am_bin, "force-stop", "--user", user_id, pkg], timeout=8)
    run_cmd([am_bin, "force-stop", pkg], timeout=8)


# ==============================================================================
# COOKIE INJECTION / EXPORT / FIX
# ==============================================================================
def inject_cookie_to_package(pkg, cookie_val):
    cookie_val = cookie_val.strip()
    if not cookie_val:
        return False, "Empty cookie"
    force_stop_package(pkg)
    time.sleep(0.4)

    db_dir = f"{get_pkg_data_dir(pkg)}/app_webview/Default"
    db_path = os.path.join(db_dir, "Cookies")
    try:
        os.makedirs(db_dir, exist_ok=True)
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cookies'")
        if not cur.fetchone():
            cur.execute("""
                CREATE TABLE cookies(
                    creation_utc INTEGER NOT NULL,
                    host_key TEXT NOT NULL,
                    top_frame_site_key TEXT NOT NULL,
                    name TEXT NOT NULL,
                    value TEXT NOT NULL,
                    encrypted_value BLOB NOT NULL,
                    path TEXT NOT NULL,
                    expires_utc INTEGER NOT NULL,
                    is_secure INTEGER NOT NULL,
                    is_httponly INTEGER NOT NULL,
                    last_access_utc INTEGER NOT NULL,
                    has_expires INTEGER NOT NULL,
                    is_persistent INTEGER NOT NULL,
                    priority INTEGER NOT NULL,
                    samesite INTEGER NOT NULL,
                    source_scheme INTEGER NOT NULL,
                    source_port INTEGER NOT NULL,
                    last_update_utc INTEGER NOT NULL
                )
            """)
        cur.execute("DELETE FROM cookies WHERE name='.ROBLOSECURITY' AND host_key LIKE '%roblox.com%'")
        now_webkit = int((time.time() + 11644473600) * 1000000)
        exp_webkit = now_webkit + (365 * 24 * 3600 * 1000000)

        cur.execute("PRAGMA table_info(cookies)")
        cols = [row[1] for row in cur.fetchall()]
        row_data = {
            "creation_utc": now_webkit,
            "host_key": ".roblox.com",
            "top_frame_site_key": "",
            "name": ".ROBLOSECURITY",
            "value": cookie_val,
            "encrypted_value": b"",
            "path": "/",
            "expires_utc": exp_webkit,
            "is_secure": 1,
            "is_httponly": 1,
            "last_access_utc": now_webkit,
            "has_expires": 1,
            "is_persistent": 1,
            "priority": 1,
            "samesite": 0,
            "source_scheme": 2,
            "source_port": 443,
            "last_update_utc": now_webkit,
            "source_type": 0,
            "has_cross_site_ancestor": 0,
        }
        use_cols = [c for c in cols if c in row_data]
        placeholders = ",".join(["?"] * len(use_cols))
        sql = f"INSERT INTO cookies ({','.join(use_cols)}) VALUES ({placeholders})"
        cur.execute(sql, [row_data[c] for c in use_cols])
        conn.commit()
        conn.close()

        fix_pkg_permissions(pkg, db_path)
        if os.path.exists(db_path + "-journal"):
            fix_pkg_permissions(pkg, db_path + "-journal")
        return True, "Injected successfully"
    except Exception as e:
        return False, str(e)


def read_cookie_from_package(pkg):
    db_path = f"{get_pkg_data_dir(pkg)}/app_webview/Default/Cookies"
    if not os.path.exists(db_path):
        return ""
    tmp_db = os.path.join(BASE_DIR, f"tmp_{pkg}.db")
    try:
        shutil.copy2(db_path, tmp_db)
        conn = sqlite3.connect(tmp_db)
        cur = conn.cursor()
        cur.execute("SELECT value FROM cookies WHERE name='.ROBLOSECURITY' AND host_key LIKE '%roblox.com%' LIMIT 1")
        row = cur.fetchone()
        conn.close()
        os.remove(tmp_db)
        return row[0] if row and row[0] else ""
    except Exception:
        if os.path.exists(tmp_db):
            try:
                os.remove(tmp_db)
            except Exception:
                pass
        return ""


def pull_next_unused_cookie(cfg):
    pool_file = CUSTOM_POOL_PATH if cfg.get("change_accounts_custom") else COOKIES_POOL_PATH
    if not os.path.exists(pool_file):
        return ""
    used = set(cfg.get("used_cookies", []))
    try:
        with open(pool_file, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                ck = line.strip()
                if "_|WARNING:" in ck:
                    ck = ck[ck.index("_|WARNING:"):]
                if ck and ck not in used:
                    used.add(ck)
                    cfg["used_cookies"] = list(used)
                    atomic_write_json(CONFIG_PATH, cfg)
                    return ck
    except Exception:
        pass
    return ""


# ==============================================================================
# TERMINAL UI RENDERING
# ==============================================================================
def print_header(cfg, cpu_pct=None, ram_pct=None, sys_ram=None, sys_cpu=None):
    print(ASCII_BANNER)
    def _short_hw(s):
        if not s:
            return "Chua doc (Mo 1 tab)"
        return f"{s[:10]}...{s[-6:]} ({len(s)}c)" if len(s) > 20 else s

    if not cfg.get("unified_hwid", True):
        hwid_disp = "Per-Clone (OFF)"
    elif cfg.get("hwid_mode") == "synced" and cfg.get("synced_hwid"):
        hwid_disp = f"SYNCED -> {_short_hw(cfg.get('synced_hwid'))}"
    else:
        hwid_disp = f"HOST -> {_short_hw(cfg.get('real_machine_hwid'))}"
    face_id_on = bool(cfg.get("change_acc_face_id")) and not bool(cfg.get("unified_hwid", True))
    eblans_on = bool(cfg.get("eblans_auto_rs", True)) and bool((cfg.get("eblans_token") or "").strip())
    eblans_disp = f"Enable ({mask_discord_token(cfg.get('eblans_token'))})" if eblans_on else ("Chua co Token" if cfg.get("eblans_auto_rs", True) else "Disable")
    print(f"{C_GREEN}Unified HWID Status : {C_CYAN}{hwid_disp}{C_RESET}")
    print(f"{C_GREEN}Auto RS HWID Eblans : {C_YELLOW if eblans_on else C_RED}{eblans_disp}{C_RESET}")
    print(f"{C_GREEN}Change accounts: {C_YELLOW if cfg.get('change_accounts') else C_RED}{'Enable' if cfg.get('change_accounts') else 'Disable'}{C_RESET}")
    print(f"{C_GREEN}Change accounts custom: {C_YELLOW if cfg.get('change_accounts_custom') else C_RED}{'Enable' if cfg.get('change_accounts_custom') else 'Disable'}{C_RESET}")
    print(f"{C_GREEN}Change acc face id: {C_YELLOW if face_id_on else C_RED}{'Enable' if face_id_on else 'Disable'}{C_RESET}")
    print(f"{C_GREEN}Change acc captcha lock: {C_YELLOW if cfg.get('change_acc_captcha_lock') else C_RED}{'Enable' if cfg.get('change_acc_captcha_lock') else 'Disable'}{C_RESET}")
    print(f"{C_GREEN}Check UI time: {C_WHITE}{cfg.get('check_ui_time', 180)}{C_RESET}")
    print(f"{C_GREEN}Auto block: {C_YELLOW if cfg.get('auto_block') else C_RED}{'Enable' if cfg.get('auto_block') else 'Disable'}{C_RESET}")
    if cpu_pct is not None and ram_pct is not None:
        extra = ""
        if sys_ram is not None and sys_cpu is not None:
            extra = f" | SysCPU: {C_WHITE}{sys_cpu:.1f}%{C_DIM} | SysRAM: {C_WHITE}{sys_ram:.1f}%"
        print(f"{C_DIM}          CPU: {C_WHITE}{cpu_pct:.2f}%{C_DIM} | RAM: {C_WHITE}{ram_pct:.1f}%{extra}{C_RESET}")


def print_menu(cfg):
    clear_screen()
    print_header(cfg)
    print(f"              {C_YELLOW}⚡ Xuantam Rejoin v5.2 Menu{C_RESET}")
    W1, W2 = 4, 48
    top = f"┌{'─'*W1}┬{'─'*W2}┐"
    mid = f"├{'─'*W1}┼{'─'*W2}┤"
    bot = f"└{'─'*W1}┴{'─'*W2}┘"

    def sec(title):
        print(f"│{'':^{W1}}│ {C_DIM}{title:<{W2-1}}{C_RESET}│")

    def row(num, text, color=C_GREEN):
        print(f"│ {C_PURPLE}{str(num):<{W1-1}}{C_RESET}│ {color}{text:<{W2-1}}{C_RESET}│")

    print(top)
    sec("— Auto Rejoin —")
    row(1, "Start auto rejoin")
    row(2, "Start auto rejoin with bypass")
    print(mid)
    sec("— Server Setup —")
    row(3, "Select packages & assign server link")
    row(4, "List selected packages")
    row(5, "Auto-select all Roblox packages with one link")
    print(mid)
    sec("— Tabs —")
    row(6, "Open all Roblox tabs")
    print(mid)
    sec("— Account / Cookie —")
    row(7, "Login via cookie")
    row(8, "Logout Roblox")
    row(9, "Fix login cookie (copy from existing package)")
    row(10, "Export cookies from packages")
    print(mid)
    sec("— System & Unified HWID —")
    row(11, "Set / Sync Unified Machine HWID (1 HWID all tabs)")
    row(12, "Download APK from GoFile")
    print(mid)
    row(13, "⚙ Configuration", C_YELLOW)
    row(14, "Exit", C_RED)
    row(15, "Auto RS HWID Eblans (Token & Discord Auto-RS)", C_CYAN)
    print(bot)
    print(f"{C_DIM}Default: PS99 ({cfg.get('default_place_id', PS99_PLACE_ID)}) | Crash-Safe Headless + Auto RS Eblans{C_RESET}")


# ==============================================================================
# AUTO REJOIN ENGINE (CRASH-SAFE HEADLESS + OOM SHIELD + AUTO RS EBLANS)
# ==============================================================================
def _make_initial_tab_state(now, idx, stagger):
    return {
        "status": "Initializing" if idx == 0 else f"Waiting turn to launch ({idx * stagger}s)...",
        "color": C_YELLOW,
        "next_launch_at": now + (idx * stagger),
        "launched_at": 0.0,
        "last_force_kill": now,
        "was_running": False,
        "session_hb_seen": False,
        "last_seen_hb_ts": 0,
        "timeout_strikes": 0,
        "launch_fail_count": 0,
        "crash_timestamps": [],
        "no_hb_warned": False,
    }


def run_auto_rejoin(cfg, pkg_map, bypass=False):
    protect_termux_from_oom()

    pkg_map, removed_init, added_init = sync_package_map(cfg, pkg_map, allow_auto_add=True)
    if not pkg_map:
        print(f"{C_RED}[✗] No Roblox packages found on device!{C_RESET}")
        input("Press Enter to return...")
        return

    try:
        raw_min = input(f"{C_WHITE}Enter force rejoin/kill Roblox interval in minutes (0 = off): {C_RESET}").strip()
        force_kill_min = int(raw_min) if raw_min.isdigit() else 0
    except Exception:
        force_kill_min = 0

    pkg_list = sorted(pkg_map.keys())
    tune_android_for_multi_tab(pkg_list)

    hwid_synced_cnt = 0
    machine_hwid = get_or_init_machine_hwid(cfg)
    if cfg.get("unified_hwid", True):
        cfg["change_acc_face_id"] = False
        machine_hwid, hwid_synced_cnt = sync_unified_android_id(cfg, pkg_list)

    dirs_ok, rep_init, ok_init = 0, 0, 0
    if cfg.get("auto_deploy_lua", True):
        dirs_ok, rep_init, ok_init = verify_and_repair_autoexecute(cfg, pkg_list, force_rewrite=True)

    # Auto Reset HWID Eblans 1 time right when starting Auto Rejoin
    startup_rs_log = ""
    if cfg.get("eblans_auto_rs", True) and (cfg.get("eblans_token") or "").strip():
        print(f"{C_CYAN}[*] Dang tu dong bam Reset HWID Eblans lan dau truoc khi mo game...{C_RESET}")
        ok_rs, msg_rs = trigger_eblans_reset_hwid(cfg, reason="startup", force=False, blocking=True)
        startup_rs_log = f"[Eblans RS {'✓' if ok_rs else '!'}] (startup) {msg_rs}"

    print(f"{C_WHITE}Starting Anti-Lag / Anti-Crash Rejoin | Unified HWID: {machine_hwid}...{C_RESET}")
    time.sleep(0.5)

    mon = SystemMonitor()
    mon.get_cpu_ram()

    state = {}
    now = time.time()
    stagger = max(15, int(cfg.get("stagger_delay_sec", 45)))

    for idx, p in enumerate(pkg_list):
        uname, uid = extract_account_info(p)
        if uname != "Unknown":
            pkg_map[p]["username"] = uname
        if uid:
            pkg_map[p]["user_id"] = uid
        state[p] = _make_initial_tab_state(now, idx, stagger)

    logs = [
        f"[HWID] Unified Machine HWID: {machine_hwid} (SSAID synced: {hwid_synced_cnt})",
        f"[Guard] Crash-Safe Headless (10/6 FPS) + OOM (-800) + ZRAM active.",
        f"Hold Delta Mode: {cfg.get('hold_delta_mode', 'auto')}"
    ]
    if startup_rs_log:
        logs.append(startup_rs_log)
    if cfg.get("auto_deploy_lua", True):
        logs.append(f"[Autoexec] Verified {dirs_ok} folder(s) ({rep_init + ok_init} Lua files ready).")
    if removed_init:
        logs.append(f"[Sync] Removed uninstalled package(s): {', '.join(removed_init)}")
    if added_init:
        logs.append(f"[Sync] Auto-detected package(s): {', '.join(added_init)}")

    def add_log(msg):
        logs.append(msg)
        if len(logs) > 12:
            logs.pop(0)

    running = True
    def _sig_handler(sig, frame):
        nonlocal running
        running = False

    old_sigint = signal.signal(signal.SIGINT, _sig_handler)
    old_sigterm = signal.signal(signal.SIGTERM, _sig_handler)

    check_ui_time = max(90, int(cfg.get("check_ui_time", 180)))
    boot_grace_sec = max(60, int(cfg.get("boot_grace_sec", 135)))
    boot_settle_sec = max(25, int(cfg.get("boot_settle_sec", 45)))
    crash_cooldown_sec = max(10, int(cfg.get("crash_cooldown_sec", 18)))
    hb_timeout = max(60, int(cfg.get("heartbeat_timeout_sec", 115)))
    loop_sleep = max(3, int(cfg.get("loop_interval_sec", 5)))
    sync_interval = max(10, int(cfg.get("sync_interval_sec", 15)))
    autoexec_audit_sec = max(8, int(cfg.get("autoexec_audit_sec", 15)))
    ram_pause = float(cfg.get("ram_pause_threshold", 91.0))
    ram_kill = float(cfg.get("ram_kill_threshold", 96.5))
    cpu_pause = float(cfg.get("cpu_pause_threshold", 85.0))
    blocked_set = set(cfg.get("blocked_accounts", []))

    last_sync_at = now
    last_autoexec_audit_at = now
    last_cache_drop_at = 0.0

    try:
        while running:
            now = time.time()

            # ------------------------------------------------------------------
            # 0A. CONTINUOUS AUTOEXECUTE AUDITOR (Auto-reimports missing Lua)
            # ------------------------------------------------------------------
            if cfg.get("auto_deploy_lua", True) and (now - last_autoexec_audit_at) >= autoexec_audit_sec:
                last_autoexec_audit_at = now
                d_cnt, rep_cnt, _ = verify_and_repair_autoexecute(cfg, pkg_list, force_rewrite=False)
                if rep_cnt > 0:
                    add_log(f"[Autoexec] Missing Lua detected -> auto-reimported {rep_cnt} file(s) into {d_cnt} dir(s)!")

            # ------------------------------------------------------------------
            # 0B. CONTINUOUS PACKAGE SYNC (Purges uninstalled apps, adds clones)
            # ------------------------------------------------------------------
            if (now - last_sync_at) >= sync_interval:
                last_sync_at = now
                pkg_map, rem_pkgs, add_pkgs = sync_package_map(cfg, pkg_map, allow_auto_add=True)
                for rp in rem_pkgs:
                    state.pop(rp, None)
                    add_log(f"[Sync] Auto-removed uninstalled app: {rp}")
                for ap in add_pkgs:
                    uname, uid = extract_account_info(ap)
                    if uname != "Unknown":
                        pkg_map[ap]["username"] = uname
                    if uid:
                        pkg_map[ap]["user_id"] = uid
                    state[ap] = _make_initial_tab_state(now, 0, stagger)
                    tune_android_for_multi_tab([ap])
                    if cfg.get("unified_hwid", True):
                        sync_unified_android_id(cfg, [ap])
                    if cfg.get("auto_deploy_lua", True):
                        verify_and_repair_autoexecute(cfg, [ap], force_rewrite=True)
                    add_log(f"[Sync] Auto-added new Roblox app: {ap}")
                pkg_list = sorted(pkg_map.keys())
                if not pkg_list:
                    add_log("[Sync] Waiting for Roblox packages to be installed...")

            cpu_pct, ram_pct = mon.get_cpu_ram()
            pids = scan_and_protect_roblox_pids(pkg_list)
            hb_by_uid, hb_by_user = read_all_heartbeats(pkg_list)
            if not cfg.get("real_machine_hwid"):
                prev_rh = cfg.get("real_machine_hwid", "")
                new_rh, _ = read_captured_real_hwid(cfg, pkg_list)
                if new_rh and new_rh != prev_rh:
                    verify_and_repair_autoexecute(cfg, pkg_list, force_rewrite=True)
                    add_log(f"[HWID] Captured real device HWID: {new_rh[:12]}... ({len(new_rh)} chars)")

            # ------------------------------------------------------------------
            # 0C. SAFE CACHE RELIEF ONLY (Never kills already-running tabs!)
            # ------------------------------------------------------------------
            if mon.sys_ram_pct >= ram_kill and (now - last_cache_drop_at) > 35:
                relieve_system_memory()
                last_cache_drop_at = now

            any_tab_booting = any(
                (p in pids) and ((now - state[p]["launched_at"]) < boot_settle_sec)
                for p in pkg_list
            )
            launched_this_tick = False

            # ------------------------------------------------------------------
            # 1. PER-PACKAGE STATE MACHINE
            # ------------------------------------------------------------------
            for p in pkg_list:
                info = pkg_map[p]
                st = state[p]
                uname = info.get("username", "Unknown")
                uid = str(info.get("user_id", ""))

                if cfg.get("auto_block") and (uname in blocked_set or uid in blocked_set or p in blocked_set):
                    st["status"] = "Blocked"
                    st["color"] = C_RED
                    continue

                hb = None
                if uid and uid in hb_by_uid:
                    hb = hb_by_uid[uid]
                elif uname != "Unknown" and uname.lower() in hb_by_user:
                    hb = hb_by_user[uname.lower()]

                if hb:
                    if hb.get("username"):
                        uname = hb["username"]
                        info["username"] = uname
                    if hb.get("user_id"):
                        uid = str(hb["user_id"])
                        info["user_id"] = uid

                pid = pids.get(p)

                # A. Scheduled force-kill interval check
                if force_kill_min > 0 and pid and (not any_tab_booting) and (now - st["last_force_kill"]) >= (force_kill_min * 60):
                    force_stop_package(p)
                    st["was_running"] = False
                    st["session_hb_seen"] = False
                    st["last_seen_hb_ts"] = 0
                    st["last_force_kill"] = now
                    st["launched_at"] = 0.0
                    st["no_hb_warned"] = False
                    st["next_launch_at"] = now + crash_cooldown_sec
                    st["status"] = f"Scheduled restart ({crash_cooldown_sec}s)..."
                    st["color"] = C_YELLOW
                    any_tab_booting = True
                    continue

                # B. Process NOT running (waiting in queue OR exited/crashed)
                if not pid:
                    if st["was_running"]:
                        st["was_running"] = False
                        st["session_hb_seen"] = False
                        st["last_seen_hb_ts"] = 0
                        st["launched_at"] = 0.0
                        st["no_hb_warned"] = False
                        st["crash_timestamps"] = [t for t in st["crash_timestamps"] if (now - t) < 180]
                        st["crash_timestamps"].append(now)
                        crashes_recent = len(st["crash_timestamps"])
                        cooldown = crash_cooldown_sec if crashes_recent < 3 else min(75, crash_cooldown_sec * crashes_recent)
                        st["next_launch_at"] = now + cooldown
                        st["status"] = f"Exited - Cooldown ({cooldown}s)..."
                        st["color"] = C_YELLOW
                        add_log(f"[Recover] {p} exited -> waiting {cooldown}s before clean rejoin.")
                        trigger_eblans_reset_hwid(cfg, reason=f"crash:{p}", force=False, log_fn=add_log, blocking=False)
                        continue

                    if now < st["next_launch_at"]:
                        rem = int(st["next_launch_at"] - now)
                        if st["launch_fail_count"] > 0:
                            st["status"] = f"Launch failed - Retry ({rem}s)..."
                        else:
                            st["status"] = f"Waiting turn to launch ({rem}s)..."
                        st["color"] = C_YELLOW
                    else:
                        if launched_this_tick or any_tab_booting:
                            st["status"] = "Queue holding (Tab booting)..."
                            st["color"] = C_YELLOW
                        elif mon.sys_ram_pct >= ram_pause:
                            if (now - last_cache_drop_at) > 30:
                                relieve_system_memory()
                                last_cache_drop_at = now
                            st["status"] = f"SysRAM {mon.sys_ram_pct:.1f}% - Waiting..."
                            st["color"] = C_YELLOW
                        elif mon.sys_cpu_pct >= cpu_pause and len(pids) >= 2:
                            st["status"] = f"SysCPU {mon.sys_cpu_pct:.0f}% - Waiting settle..."
                            st["color"] = C_YELLOW
                        else:
                            if not is_package_actually_installed(p):
                                last_sync_at = 0.0
                                st["status"] = "Uninstalled - Removing..."
                                st["color"] = C_RED
                                continue

                            if cfg.get("auto_deploy_lua", True):
                                verify_and_repair_autoexecute(cfg, [p], force_rewrite=False)

                            st["status"] = "Initializing"
                            st["color"] = C_YELLOW
                            launched_this_tick = True
                            launched_ok = launch_roblox_package(
                                p,
                                info.get("launch_uri", f"roblox://placeId={PS99_PLACE_ID}"),
                                bypass=bypass,
                                change_face_id=False if cfg.get("unified_hwid", True) else cfg.get("change_acc_face_id", False),
                                unified_hwid=cfg.get("unified_hwid", True)
                            )
                            now_after = time.time()
                            if launched_ok:
                                any_tab_booting = True
                                st["was_running"] = True
                                st["session_hb_seen"] = False
                                st["last_seen_hb_ts"] = 0
                                st["launched_at"] = now_after
                                st["last_force_kill"] = now_after
                                st["launch_fail_count"] = 0
                                st["no_hb_warned"] = False
                                for other_p in pkg_list:
                                    if other_p != p and other_p not in pids:
                                        if state[other_p]["next_launch_at"] < now_after + stagger:
                                            state[other_p]["next_launch_at"] = now_after + stagger
                            else:
                                st["launch_fail_count"] += 1
                                backoff = min(60, 15 * st["launch_fail_count"])
                                st["next_launch_at"] = now_after + backoff
                                st["status"] = f"Launch failed - Retry ({backoff}s)..."
                                st["color"] = C_RED
                                last_sync_at = 0.0
                                add_log(f"[Warn] {p} failed to open (skipping {backoff}s, other tabs unaffected).")
                    continue

                # C. Process IS running -> Monitor session lifecycle & fresh heartbeat
                st["was_running"] = True
                if st["launched_at"] == 0.0:
                    st["launched_at"] = now

                uptime = now - st["launched_at"]
                hb_ts = int(hb.get("ts", 0)) if hb else 0
                is_fresh_session_hb = bool(hb and hb_ts >= int(st["launched_at"] - 3))
                hb_age = (now - hb_ts) if is_fresh_session_hb else 999999

                if is_fresh_session_hb and hb_age <= hb_timeout:
                    st["session_hb_seen"] = True
                    st["last_seen_hb_ts"] = hb_ts
                    st["timeout_strikes"] = 0
                    st["no_hb_warned"] = False

                    if hb.get("error_prompt") or hb.get("error_code"):
                        ecode = str(hb.get("error_code") or "Disconnect")
                        if any_tab_booting:
                            st["status"] = f"DC ({ecode}) - Waiting turn..."
                            st["color"] = C_YELLOW
                            continue
                        if ecode in ("267", "273") and cfg.get("change_accounts"):
                            new_ck = pull_next_unused_cookie(cfg)
                            if new_ck:
                                inject_cookie_to_package(p, new_ck)
                                add_log(f"Switched account cookie for {p} (Err {ecode}).")
                        force_stop_package(p)
                        st["was_running"] = False
                        st["session_hb_seen"] = False
                        st["last_seen_hb_ts"] = 0
                        st["launched_at"] = 0.0
                        st["next_launch_at"] = now + crash_cooldown_sec
                        st["status"] = f"Disconnected ({ecode}) - Cooldown..."
                        st["color"] = C_YELLOW
                        any_tab_booting = True
                        trigger_eblans_reset_hwid(cfg, reason=f"dc:{ecode}", force=False, log_fn=add_log, blocking=False)
                        continue

                    if hb.get("world_ready") or hb.get("game_loaded"):
                        st["status"] = "Joined"
                        st["color"] = C_GREEN
                    else:
                        st["status"] = "Loading world..."
                        st["color"] = C_YELLOW
                else:
                    if st["session_hb_seen"] and hb_age > hb_timeout:
                        if any_tab_booting:
                            st["status"] = "Frozen - Waiting turn..."
                            st["color"] = C_YELLOW
                            continue
                        add_log(f"[Freeze] {p} heartbeat froze > {hb_timeout}s -> restarting cleanly.")
                        force_stop_package(p)
                        st["was_running"] = False
                        st["session_hb_seen"] = False
                        st["last_seen_hb_ts"] = 0
                        st["launched_at"] = 0.0
                        st["next_launch_at"] = now + crash_cooldown_sec
                        st["status"] = f"Frozen - Cooldown ({crash_cooldown_sec}s)..."
                        st["color"] = C_YELLOW
                        any_tab_booting = True
                        trigger_eblans_reset_hwid(cfg, reason=f"freeze:{p}", force=False, log_fn=add_log, blocking=False)
                    elif uptime <= max(boot_grace_sec, check_ui_time):
                        st["status"] = f"Initializing ({int(uptime)}s)..."
                        st["color"] = C_YELLOW
                    else:
                        if cfg.get("auto_deploy_lua", True):
                            verify_and_repair_autoexecute(cfg, [p], force_rewrite=True)

                        st["timeout_strikes"] += 1
                        if st["timeout_strikes"] == 1 and not any_tab_booting:
                            ident = uid if uid else p
                            add_log(f"Executor did not load within {check_ui_time}s for {ident} -> re-imported Lua & restarting once.")
                            force_stop_package(p)
                            st["was_running"] = False
                            st["session_hb_seen"] = False
                            st["last_seen_hb_ts"] = 0
                            st["launched_at"] = 0.0
                            st["next_launch_at"] = now + crash_cooldown_sec
                            st["status"] = f"Re-importing Lua ({crash_cooldown_sec}s)..."
                            st["color"] = C_YELLOW
                            any_tab_booting = True
                        else:
                            if not st["no_hb_warned"]:
                                st["no_hb_warned"] = True
                                add_log(f"[Guard] {p} running without bridge HB (keeping alive, no spam-rejoin).")
                            st["status"] = "Running (No Bridge HB)"
                            st["color"] = C_CYAN

            # ------------------------------------------------------------------
            # 2. RENDER MONITOR SCREEN
            # ------------------------------------------------------------------
            clear_screen()
            print_header(cfg, cpu_pct, ram_pct, mon.sys_ram_pct, mon.sys_cpu_pct)

            c1, c2, c3 = 18, 15, 34
            print(f"┌{'─'*c1}┬{'─'*c2}┬{'─'*c3}┐")
            print(f"│ {C_PURPLE}{'Package':<{c1-1}}{C_RESET}│ {C_PURPLE}{'Username':<{c2-1}}{C_RESET}│ {C_PURPLE}{'Status':<{c3-1}}{C_RESET}│")
            print(f"├{'─'*c1}┼{'─'*c2}┼{'─'*c3}┤")
            for p in pkg_list:
                info = pkg_map[p]
                st = state[p]
                p_disp = (p[:10] + "...") if len(p) > 13 else p
                u_disp = mask_name(info.get("username", "Unknown"), cfg.get("mask_usernames", True))
                u_disp = (u_disp[:c2-3] + "..") if len(u_disp) > c2 - 2 else u_disp
                s_disp = (st["status"][:c3-3] + "..") if len(st["status"]) > c3 - 2 else st["status"]
                print(f"│ {C_CYAN}{p_disp:<{c1-1}}{C_RESET}│ {C_GREEN}{u_disp:<{c2-1}}{C_RESET}│ {st['color']}{s_disp:<{c3-1}}{C_RESET}│")
            print(f"└{'─'*c1}┴{'─'*c2}┴{'─'*c3}┘")
            print(f"{C_DIM}Active Tabs: {len(pids)}/{len(pkg_list)} | Boot Lock: {'BUSY' if any_tab_booting else 'READY'}{C_RESET}")

            for line in logs[-10:]:
                color = C_YELLOW if ("did not load" in line or "captcha" in line or "[Warn]" in line or "[Eblans RS !]" in line) else C_CYAN
                print(f"{color}{line}{C_RESET}")

            for _ in range(loop_sleep * 2):
                if not running:
                    break
                time.sleep(0.5)

    finally:
        signal.signal(signal.SIGINT, old_sigint)
        signal.signal(signal.SIGTERM, old_sigterm)
        atomic_write_json(PACKAGES_PATH, pkg_map)
        print(f"\n{C_YELLOW}[!] Stopped Auto Rejoin cleanly.{C_RESET}")
        time.sleep(0.8)


# ==============================================================================
# INTERACTIVE MENU HANDLERS (OPTIONS 3 TO 15)
# ==============================================================================
def option_select_packages_and_link(cfg, pkg_map):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return pkg_map

    print(f"\n{C_CYAN}Installed Roblox Packages:{C_RESET}")
    for i, p in enumerate(pkgs, 1):
        uname, _ = extract_account_info(p)
        print(f"  {C_PURPLE}[{i}]{C_RESET} {C_WHITE}{p}{C_RESET} ({C_GREEN}{uname}{C_RESET})")

    sel = input(f"\n{C_WHITE}Select package numbers (e.g. 1,2,3 or 'all'): {C_RESET}").strip().lower()
    chosen = pkgs if (sel == "all" or sel == "") else [
        pkgs[int(tok.strip()) - 1] for tok in sel.split(",")
        if tok.strip().isdigit() and 1 <= int(tok.strip()) <= len(pkgs)
    ]
    if not chosen:
        print(f"{C_RED}[✗] No valid packages selected.{C_RESET}")
        input("Press Enter to return...")
        return pkg_map

    default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
    raw_link = input(
        f"{C_WHITE}Enter Private Server link or Place ID [Enter = Pet Sim 99 ({default_pid})]: {C_RESET}"
    ).strip()
    place_id, launch_uri, label = parse_server_target(raw_link, default_pid)
    cfg["active_launch_uri"] = launch_uri
    cfg["active_label"] = label
    atomic_write_json(CONFIG_PATH, cfg)

    live_set = set(pkgs)
    new_map = {p: info for p, info in pkg_map.items() if p in live_set}
    for p in chosen:
        uname, uid = extract_account_info(p)
        new_map[p] = {
            "package": p,
            "username": uname,
            "user_id": uid,
            "place_id": place_id,
            "launch_uri": launch_uri,
            "label": label
        }
    atomic_write_json(PACKAGES_PATH, new_map)
    print(f"{C_GREEN}[✓] Saved {len(chosen)} package(s) -> {label}{C_RESET}")
    input("Press Enter to return...")
    return new_map


def option_list_selected(cfg, pkg_map):
    clear_screen()
    print_header(cfg)
    pkg_map, removed, _ = sync_package_map(cfg, pkg_map, allow_auto_add=False)
    if removed:
        print(f"{C_YELLOW}[Sync] Auto-cleaned uninstalled package(s): {', '.join(removed)}{C_RESET}")
    print(f"\n{C_YELLOW}Selected Packages ({len(pkg_map)}):{C_RESET}")
    if not pkg_map:
        print(f"{C_DIM}  (None configured yet. Use Option 3 or 5){C_RESET}")
    else:
        for i, (p, info) in enumerate(sorted(pkg_map.items()), 1):
            ck = read_cookie_from_package(p)
            ck_stat = f"{C_GREEN}Cookie OK{C_RESET}" if ck else f"{C_RED}No Cookie{C_RESET}"
            print(f"  {C_PURPLE}[{i}]{C_RESET} {C_CYAN}{p}{C_RESET} | User: {C_GREEN}{info.get('username','Unknown')}{C_RESET} | {C_WHITE}{info.get('label','Pet Sim 99')}{C_RESET} | {ck_stat}")
    input("\nPress Enter to return...")


def option_auto_select_all(cfg):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return {}

    default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
    raw_link = input(
        f"\n{C_WHITE}Enter Server Link / Place ID for ALL {len(pkgs)} tabs [Enter = Pet Sim 99 ({default_pid})]: {C_RESET}"
    ).strip()
    place_id, launch_uri, label = parse_server_target(raw_link, default_pid)
    cfg["active_launch_uri"] = launch_uri
    cfg["active_label"] = label
    atomic_write_json(CONFIG_PATH, cfg)

    new_map = {}
    for p in pkgs:
        uname, uid = extract_account_info(p)
        new_map[p] = {
            "package": p,
            "username": uname,
            "user_id": uid,
            "place_id": place_id,
            "launch_uri": launch_uri,
            "label": label
        }
    atomic_write_json(PACKAGES_PATH, new_map)
    print(f"{C_GREEN}[✓] Auto-selected all {len(new_map)} Roblox package(s) -> {label}{C_RESET}")
    input("Press Enter to return...")
    return new_map


def option_open_all_tabs(cfg, pkg_map):
    clear_screen()
    print_header(cfg)
    protect_termux_from_oom()
    pkg_map, _, _ = sync_package_map(cfg, pkg_map, allow_auto_add=True)
    pkgs = sorted(pkg_map.keys()) if pkg_map else get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return

    tune_android_for_multi_tab(pkgs)
    if cfg.get("unified_hwid", True):
        hwid, cnt = sync_unified_android_id(cfg, pkgs)
        print(f"{C_CYAN}[HWID] Unified Machine HWID: {hwid} (synced {cnt} SSAID entries).{C_RESET}")

    if cfg.get("auto_deploy_lua", True):
        d_cnt, rep, ok = verify_and_repair_autoexecute(cfg, pkgs, force_rewrite=True)
        print(f"{C_CYAN}[Autoexec] Imported {rep + ok} Lua file(s) into {d_cnt} folder(s).{C_RESET}")

    delay = max(15, int(cfg.get("stagger_delay_sec", 45)))
    default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
    print(f"\n{C_CYAN}Opening {len(pkgs)} tab(s) with {delay}s settle delay + OOM protection...{C_RESET}")
    for i, p in enumerate(pkgs, 1):
        scan_and_protect_roblox_pids(pkgs)
        uri = pkg_map.get(p, {}).get("launch_uri", f"roblox://placeId={default_pid}")
        print(f"  [{i}/{len(pkgs)}] Opening {C_GREEN}{p}{C_RESET} -> {uri}")
        ok = launch_roblox_package(
            p,
            uri,
            bypass=False,
            change_face_id=False if cfg.get("unified_hwid", True) else cfg.get("change_acc_face_id", False),
            unified_hwid=cfg.get("unified_hwid", True)
        )
        if not ok:
            print(f"  {C_RED}[!] {p} failed to open - skipping without delay.{C_RESET}")
            continue
        scan_and_protect_roblox_pids(pkgs)
        if i < len(pkgs):
            time.sleep(delay)
    print(f"{C_GREEN}[✓] All Roblox tabs opened.{C_RESET}")
    input("Press Enter to return...")


def option_login_cookie(cfg):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return

    print(f"\n{C_CYAN}Available Packages:{C_RESET}")
    for i, p in enumerate(pkgs, 1):
        print(f"  {C_PURPLE}[{i}]{C_RESET} {p}")
    print(f"  {C_PURPLE}[B]{C_RESET} Bulk import from {COOKIES_POOL_PATH} (1 cookie per tab)")

    choice = input(f"\n{C_WHITE}Choose package number or 'B': {C_RESET}").strip().upper()
    if choice == "B":
        if not os.path.exists(COOKIES_POOL_PATH):
            print(f"{C_RED}[✗] File not found: {COOKIES_POOL_PATH}{C_RESET}")
            input("Press Enter to return...")
            return
        with open(COOKIES_POOL_PATH, "r", encoding="utf-8", errors="ignore") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        for p, ck in zip(pkgs, lines):
            if "_|WARNING:" in ck:
                ck = ck[ck.index("_|WARNING:"):]
            ok, msg = inject_cookie_to_package(p, ck)
            print(f"  {p}: {C_GREEN if ok else C_RED}{msg}{C_RESET}")
    elif choice.isdigit() and 1 <= int(choice) <= len(pkgs):
        target_pkg = pkgs[int(choice) - 1]
        ck = input(f"{C_WHITE}Paste .ROBLOSECURITY cookie: {C_RESET}").strip()
        if "_|WARNING:" in ck:
            ck = ck[ck.index("_|WARNING:"):]
        ok, msg = inject_cookie_to_package(target_pkg, ck)
        print(f"  {target_pkg}: {C_GREEN if ok else C_RED}{msg}{C_RESET}")
    else:
        print(f"{C_RED}[✗] Invalid choice.{C_RESET}")
    input("Press Enter to return...")


def option_logout_roblox(cfg):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    for i, p in enumerate(pkgs, 1):
        print(f"  {C_PURPLE}[{i}]{C_RESET} {p}")
    sel = input(f"\n{C_WHITE}Select package numbers to logout (e.g. 1,2 or 'all'): {C_RESET}").strip().lower()
    targets = pkgs if sel == "all" else [
        pkgs[int(x)-1] for x in sel.split(",") if x.strip().isdigit() and 1 <= int(x.strip()) <= len(pkgs)
    ]
    for p in targets:
        force_stop_package(p)
        for rel in ["app_webview/Default/Cookies", "app_webview/Default/Cookies-journal", "app_webview/Default/Local Storage"]:
            fp = f"{get_pkg_data_dir(p)}/{rel}"
            try:
                if os.path.isdir(fp):
                    shutil.rmtree(fp, ignore_errors=True)
                elif os.path.exists(fp):
                    os.remove(fp)
            except Exception:
                pass
        print(f"  {C_GREEN}[✓] Logged out {p}{C_RESET}")
    input("Press Enter to return...")


def option_fix_login_cookie(cfg):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    if len(pkgs) < 2:
        print(f"{C_YELLOW}[!] Need at least 2 Roblox packages to copy login cookie.{C_RESET}")
        input("Press Enter to return...")
        return
    for i, p in enumerate(pkgs, 1):
        uname, _ = extract_account_info(p)
        print(f"  {C_PURPLE}[{i}]{C_RESET} {p} ({uname})")
    src_i = input(f"\n{C_WHITE}Source package number (existing logged-in package): {C_RESET}").strip()
    dst_s = input(f"{C_WHITE}Target package numbers (e.g. 2,3 or 'all'): {C_RESET}").strip().lower()
    if not (src_i.isdigit() and 1 <= int(src_i) <= len(pkgs)):
        print(f"{C_RED}[✗] Invalid source.{C_RESET}")
        input("Press Enter to return...")
        return
    src_pkg = pkgs[int(src_i) - 1]
    targets = [p for p in pkgs if p != src_pkg] if dst_s == "all" else [
        pkgs[int(x)-1] for x in dst_s.split(",")
        if x.strip().isdigit() and 1 <= int(x.strip()) <= len(pkgs) and pkgs[int(x)-1] != src_pkg
    ]
    src_db = f"{get_pkg_data_dir(src_pkg)}/app_webview/Default/Cookies"
    if not os.path.exists(src_db):
        print(f"{C_RED}[✗] Source package has no Cookies file!{C_RESET}")
        input("Press Enter to return...")
        return

    for dst_pkg in targets:
        force_stop_package(dst_pkg)
        dst_dir = f"{get_pkg_data_dir(dst_pkg)}/app_webview/Default"
        os.makedirs(dst_dir, exist_ok=True)
        dst_db = os.path.join(dst_dir, "Cookies")
        shutil.copy2(src_db, dst_db)
        fix_pkg_permissions(dst_pkg, dst_db)
        print(f"  {C_GREEN}[✓] Copied login cookie & fixed UID permissions -> {dst_pkg}{C_RESET}")
    input("Press Enter to return...")


def option_export_cookies(cfg):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    out_file = os.path.join(BASE_DIR, "exported_cookies.txt")
    exported = []
    for p in pkgs:
        ck = read_cookie_from_package(p)
        uname, _ = extract_account_info(p)
        if ck:
            exported.append(f"{p}|{uname}|{ck}")
            print(f"  {C_GREEN}[✓] {p} ({uname}){C_RESET}")
        else:
            print(f"  {C_DIM}[-] {p} (no cookie){C_RESET}")
    with open(out_file, "w", encoding="utf-8") as f:
        f.write("\n".join(exported))
    print(f"\n{C_CYAN}Saved {len(exported)} cookie(s) to: {out_file}{C_RESET}")
    input("Press Enter to return...")


def option_set_android_id(cfg):
    clear_screen()
    print_header(cfg)
    cur_hwid = get_or_init_machine_hwid(cfg)
    _, cur_global_aid, _ = run_cmd(["settings", "get", "secure", "android_id"], timeout=5)
    print(f"\n{C_CYAN}Unified Machine HWID (All Clones): {C_WHITE}{cur_hwid}{C_RESET}")
    print(f"{C_DIM}Global secure android_id         : {cur_global_aid}{C_RESET}")
    print(f"{C_DIM}Unified HWID Mode                : {'ON' if cfg.get('unified_hwid', True) else 'OFF'}{C_RESET}")

    val = input(
        f"\n{C_WHITE}Enter 16-char hex HWID [Enter = keep & sync '{cur_hwid}', 'new' = random]: {C_RESET}"
    ).strip()
    if val.lower() == "new":
        val = "".join(random.choices("0123456789abcdef", k=16))
    elif not val:
        val = cur_hwid

    norm = normalize_hwid_hex(val)
    if not norm:
        print(f"{C_RED}[✗] Invalid HWID (must be at least 16 hex chars).{C_RESET}")
        input("Press Enter to return...")
        return

    cfg["unified_hwid"] = True
    cfg["machine_hwid"] = norm
    cfg["change_acc_face_id"] = False
    atomic_write_json(CONFIG_PATH, cfg)

    pkgs = get_installed_roblox_packages()
    _, synced_cnt = sync_unified_android_id(cfg, pkgs)
    d_cnt, rep, ok = verify_and_repair_autoexecute(cfg, pkgs, force_rewrite=True)

    print(f"{C_GREEN}[✓] Unified Machine HWID locked to: {norm}{C_RESET}")
    print(f"{C_GREEN}[✓] Synced {synced_cnt} clone SSAID entries + {rep + ok} Lua files across {d_cnt} executor dir(s).{C_RESET}")
    if synced_cnt > 0:
        print(f"{C_YELLOW}[Note] If clones were already booted before this sync, reboot once so Android reloads SSAID cache.{C_RESET}")
    input("Press Enter to return...")


def option_download_apk(cfg):
    clear_screen()
    print_header(cfg)
    print(f"\n{C_CYAN}Download / Install APK{C_RESET}")
    dl_dir = "/storage/emulated/0/Download"
    apks = glob.glob(os.path.join(dl_dir, "*.apk")) if os.path.isdir(dl_dir) else []
    if apks:
        print(f"{C_YELLOW}Local APKs in Download:{C_RESET}")
        for i, a in enumerate(apks, 1):
            print(f"  [{i}] {os.path.basename(a)}")
    choice = input(f"\n{C_WHITE}Enter APK number, 'all' to install all, or paste GoFile/direct URL: {C_RESET}").strip()
    if choice.lower() == "all" and apks:
        for a in apks:
            print(f"  Installing {os.path.basename(a)}...")
            rc, out, err = run_cmd(["pm", "install", "-r", a], timeout=120)
            print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
    elif choice.isdigit() and 1 <= int(choice) <= len(apks):
        a = apks[int(choice) - 1]
        print(f"  Installing {os.path.basename(a)}...")
        rc, out, err = run_cmd(["pm", "install", "-r", a], timeout=120)
        print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
    elif choice.startswith("http"):
        dest = os.path.join(BASE_DIR, "roblox_clone.apk")
        print(f"  Downloading to {dest}...")
        try:
            urllib.request.urlretrieve(choice, dest)
            print(f"  {C_GREEN}[✓] Download complete. Installing...{C_RESET}")
            rc, out, err = run_cmd(["pm", "install", "-r", dest], timeout=120)
            print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
        except Exception as e:
            print(f"  {C_RED}[✗] Error: {e}{C_RESET}")
    if cfg.get("unified_hwid", True):
        sync_unified_android_id(cfg)
    input("Press Enter to return...")


def option_configuration(cfg):
    while True:
        clear_screen()
        print_header(cfg)
        print(f"\n{C_YELLOW}⚙ Configuration{C_RESET}")
        items = [
            ("default_place_id", "Default Place ID (Pet Sim 99)", str),
            ("eblans_auto_rs", "Auto RS HWID Eblans (Boot & Crash)", bool),
            ("eblans_rs_cooldown_sec", "Eblans RS anti-spam cooldown (sec)", int),
            ("unified_hwid", "Unified Single Machine HWID (All Tabs)", bool),
            ("machine_hwid", "Machine HWID (16-char hex)", str),
            ("boot_settle_sec", "Boot settle lock per tab (sec)", int),
            ("stagger_delay_sec", "Stagger delay between tabs (sec)", int),
            ("cpu_pause_threshold", "CPU pause NEW launch threshold (%)", float),
            ("ram_pause_threshold", "RAM pause NEW launch threshold (%)", float),
            ("ram_kill_threshold", "RAM cache-relief threshold (%)", float),
            ("check_ui_time", "Check UI time (sec)", int),
            ("boot_grace_sec", "Boot grace time before freeze check (sec)", int),
            ("crash_cooldown_sec", "Post-crash cooldown (sec)", int),
            ("sync_interval_sec", "Auto-rescan packages interval (sec)", int),
            ("autoexec_audit_sec", "Autoexec verify & re-import interval (sec)", int),
            ("auto_sync_packages", "Auto-sync installed/deleted packages", bool),
            ("hold_delta_mode", "Hold Delta Mode (auto/always/off)", str),
            ("change_accounts", "Change accounts", bool),
            ("change_accounts_custom", "Change accounts custom", bool),
            ("change_acc_face_id", "Change acc face id", bool),
            ("change_acc_captcha_lock", "Change acc captcha lock", bool),
            ("auto_block", "Auto block", bool),
            ("auto_deploy_lua", "Auto-deploy Crash-Safe Headless + HWID Lua", bool),
            ("mask_usernames", "Mask Usernames (***name)", bool),
        ]
        for idx, (k, label, _) in enumerate(items, 1):
            print(f"  {C_PURPLE}[{idx:2d}]{C_RESET} {label:<42}: {C_CYAN}{cfg.get(k)}{C_RESET}")
        print(f"  {C_PURPLE}[ 0]{C_RESET} Back to Menu")

        sel = input(f"\n{C_WHITE}Select setting to edit: {C_RESET}").strip()
        if sel == "0" or sel == "":
            break
        if sel.isdigit() and 1 <= int(sel) <= len(items):
            key, label, typ = items[int(sel) - 1]
            if typ is bool:
                cfg[key] = not bool(cfg.get(key))
                if cfg.get("unified_hwid", True):
                    cfg["change_acc_face_id"] = False
            else:
                val = input(f"Enter new value for {label}: ").strip()
                if val:
                    try:
                        if key == "machine_hwid":
                            norm = normalize_hwid_hex(val)
                            if norm:
                                cfg[key] = norm
                        else:
                            cfg[key] = typ(val)
                    except Exception:
                        pass
            atomic_write_json(CONFIG_PATH, cfg)
            if key in ("unified_hwid", "machine_hwid") and cfg.get("unified_hwid", True):
                sync_unified_android_id(cfg)
                verify_and_repair_autoexecute(cfg, force_rewrite=True)
    return cfg


def option_auto_rs_hwid_eblans(cfg):
    """Mục 15: Auto RS HWID Eblans (nhập Token acc + link tin nhắn Discord để tự động bấm Reset HWID)."""
    clear_screen()
    print_header(cfg)
    cur_tok = (cfg.get("eblans_token") or "").strip()
    cur_url = (cfg.get("eblans_msg_url") or DEFAULT_EBLANS_MSG_URL).strip()
    auto_on = bool(cfg.get("eblans_auto_rs", True))
    cd_sec = max(5, int(cfg.get("eblans_rs_cooldown_sec", 15)))

    print(f"\n{C_YELLOW}═══ [15] AUTO RS HWID EBLANS (DISCORD LUARMOR) ═══{C_RESET}")
    print(f"  {C_WHITE}Trạng thái Auto RS :{C_RESET} {C_GREEN + 'BẬT (Tự RS khi mở Rejoin & khi crash/văng game)' if auto_on else C_RED + 'TẮT'}{C_RESET}")
    print(f"  {C_WHITE}Token acc hiện tại :{C_RESET} {C_CYAN}{mask_discord_token(cur_tok)}{C_RESET}")
    print(f"  {C_WHITE}Link tin nhắn RS   :{C_RESET} {C_CYAN}{cur_url}{C_RESET}")
    print(f"  {C_WHITE}Chống spam RS      :{C_RESET} {C_DIM}Tối thiểu {cd_sec}s / lần (tránh spam Discord khi nhiều tab văng cùng lúc){C_RESET}")
    print(f"{C_DIM}────────────────────────────────────────────────────────────────{C_RESET}")

    new_tok = input(f"{C_WHITE}Nhập Token acc Discord (Enter = giữ nguyên): {C_RESET}").strip().strip('"').strip("'")
    print(f"{C_DIM}Link tin nhắn mặc định: {DEFAULT_EBLANS_MSG_URL}{C_RESET}")
    new_url = input(f"{C_WHITE}Nhập Link tin nhắn RS HWID (Enter = dùng link trên): {C_RESET}").strip()

    changed = False
    if new_tok:
        cfg["eblans_token"] = new_tok
        cfg["eblans_app_id"] = ""
        cfg["eblans_custom_id"] = ""
        cfg["eblans_auto_rs"] = True
        changed = True

    target_url = new_url if new_url else (cur_url or DEFAULT_EBLANS_MSG_URL)
    if target_url != cfg.get("eblans_msg_url"):
        g_id, c_id, m_id = parse_discord_message_url(target_url)
        if c_id and m_id:
            cfg["eblans_msg_url"] = target_url
            cfg["eblans_app_id"] = ""
            cfg["eblans_custom_id"] = ""
            changed = True
        else:
            print(f"{C_RED}[✗] Link tin nhắn không đúng định dạng Discord! Giữ lại link cũ.{C_RESET}")

    if changed:
        atomic_write_json(CONFIG_PATH, cfg)
        print(f"{C_GREEN}[✓] Đã lưu cấu hình Auto RS HWID Eblans!{C_RESET}")

    while True:
        print(f"\n{C_WHITE}Tùy chọn nhanh:{C_RESET}")
        print(f"  {C_PURPLE}[T]{C_RESET} Test bấm nút Reset HWID ngay bây giờ")
        print(f"  {C_PURPLE}[B]{C_RESET} Bật / Tắt Auto RS HWID (Hiện tại: {'BẬT' if cfg.get('eblans_auto_rs', True) else 'TẮT'})")
        print(f"  {C_PURPLE}[C]{C_RESET} Chỉnh thời gian chống spam RS (Hiện tại: {cfg.get('eblans_rs_cooldown_sec', 15)}s)")
        print(f"  {C_PURPLE}[0]{C_RESET} Quay lại Menu chính")

        act = input(f"{C_WHITE}Chọn [T/B/C/0]: {C_RESET}").strip().lower()
        if act == "0" or act == "":
            break
        elif act == "t":
            print(f"{C_CYAN}[*] Đang gửi lệnh bấm Reset HWID lên Discord Eblans...{C_RESET}")
            ok, msg = trigger_eblans_reset_hwid(cfg, reason="manual_test", force=True, blocking=True)
            print(f"  {C_GREEN + '[✓] ' if ok else C_RED + '[✗] '}{msg}{C_RESET}")
        elif act == "b":
            cfg["eblans_auto_rs"] = not bool(cfg.get("eblans_auto_rs", True))
            atomic_write_json(CONFIG_PATH, cfg)
            print(f"  {C_GREEN}[✓] Auto RS HWID Eblans: {'BẬT' if cfg['eblans_auto_rs'] else 'TẮT'}{C_RESET}")
        elif act == "c":
            raw_cd = input(f"  {C_WHITE}Nhập số giây tối thiểu giữa 2 lần tự RS (khuyên dùng 15-30s): {C_RESET}").strip()
            if raw_cd.isdigit() and int(raw_cd) >= 5:
                cfg["eblans_rs_cooldown_sec"] = int(raw_cd)
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"  {C_GREEN}[✓] Đã đặt chống spam RS = {cfg['eblans_rs_cooldown_sec']}s{C_RESET}")
            else:
                print(f"  {C_RED}[✗] Vui lòng nhập số >= 5 giây.{C_RESET}")


# ==============================================================================
# MAIN LOOP
# ==============================================================================
def main():
    ensure_system_path()
    ensure_dirs()
    if not is_root():
        print(f"{C_YELLOW}[!] Warning: Running without root (su). Please launch with 'su -c' for full access.{C_RESET}")
        time.sleep(1.0)
    else:
        protect_termux_from_oom()

    cfg = load_json(CONFIG_PATH, DEFAULT_CONFIG)
    if not cfg.get("eblans_msg_url"):
        cfg["eblans_msg_url"] = DEFAULT_EBLANS_MSG_URL
    if cfg.get("unified_hwid", True):
        cfg["change_acc_face_id"] = False
    get_or_init_machine_hwid(cfg)
    read_captured_real_hwid(cfg)
    atomic_write_json(CONFIG_PATH, cfg)

    pkg_map = load_json(PACKAGES_PATH, {})
    pkg_map, _, _ = sync_package_map(cfg, pkg_map, allow_auto_add=False)

    if cfg.get("unified_hwid", True):
        sync_unified_android_id(cfg, list(pkg_map.keys()) if pkg_map else None)

    if cfg.get("auto_deploy_lua", True):
        verify_and_repair_autoexecute(cfg, list(pkg_map.keys()), force_rewrite=False)

    while True:
        print_menu(cfg)
        choice = input(f"{C_WHITE}Enter choice: {C_RESET}").strip()
        if choice == "1":
            run_auto_rejoin(cfg, pkg_map, bypass=False)
        elif choice == "2":
            run_auto_rejoin(cfg, pkg_map, bypass=True)
        elif choice == "3":
            pkg_map = option_select_packages_and_link(cfg, pkg_map)
        elif choice == "4":
            option_list_selected(cfg, pkg_map)
        elif choice == "5":
            pkg_map = option_auto_select_all(cfg)
        elif choice == "6":
            option_open_all_tabs(cfg, pkg_map)
        elif choice == "7":
            option_login_cookie(cfg)
        elif choice == "8":
            option_logout_roblox(cfg)
        elif choice == "9":
            option_fix_login_cookie(cfg)
        elif choice == "10":
            option_export_cookies(cfg)
        elif choice == "11":
            option_set_android_id(cfg)
        elif choice == "12":
            option_download_apk(cfg)
        elif choice == "13":
            cfg = option_configuration(cfg)
        elif choice == "14":
            print(f"{C_GREEN}Exited XUANTAM REJOIN.{C_RESET}")
            break
        elif choice == "15":
            option_auto_rs_hwid_eblans(cfg)


if __name__ == "__main__":
    main()
