cat << 'EOF' > /storage/emulated/0/Download/xuantam_rejoin_v4.8.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM REJOIN v4.8 - Multi-Account Roblox Auto-Rejoin + Cloud Web Sync
  Platform   : Android / Redfinger Cloud Phone (Termux + Root)
  Default    : Pet Simulator 99 (Place ID: 8737899170)
  Fixes v4.8 :
    - Manual Web API Key only (never auto-fills or overwrites user API key)
    - Added Target Filtering (Muc tieu nhan lenh: May ao / Tai khoan cu the)
    - Fixed Android 11+ clone package detection & protected local SVV link on empty web sync
    - Full 5-Module PS99 Bridge (Telemetry + Items, BXH HUD, Headless RAM, Console, TabName)
================================================================================
"""

import os
import re
import sys
import time
import json
import glob
import uuid
import base64
import shutil
import signal
import random
import sqlite3
import zipfile
import threading
import traceback
import subprocess
import urllib.error
import urllib.request

try:
    import ssl as _ssl_mod
    HAS_WORKING_SSL = True
except Exception:
    _ssl_mod = None
    HAS_WORKING_SSL = False

try:
    import termios
except Exception:
    termios = None

# ==============================================================================
# CONSTANTS & DEFAULT CONFIGURATION (PET SIMULATOR 99 PRE-SET)
# ==============================================================================
APP_TITLE = "XUANTAM"
PS99_PLACE_ID = "8737899170"
PS99_UNIVERSE_ID = 3317771874

DEFAULT_WEB_PANEL_URL = "https://nxuantam.pythonanywhere.com"
DEFAULT_DISCORD_HWID_URL = (
    "https://discord.com/channels/1453032030328721438/1539179968737706024/1541511232480219288"
)

BASE_DIR = "/storage/emulated/0/Download/xuantam_rejoin"
if not os.path.exists("/storage/emulated/0/Download"):
    BASE_DIR = os.path.expanduser("~/xuantam_rejoin")

CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
PACKAGES_PATH = os.path.join(BASE_DIR, "packages.json")
COOKIES_POOL_PATH = "/storage/emulated/0/Download/cookies.txt"
CUSTOM_POOL_PATH = os.path.join(BASE_DIR, "custom_accounts.txt")
DONE_CMDS_PATH = os.path.join(BASE_DIR, "done_remote_cmds.json")

DEFAULT_CONFIG = {
    "default_place_id": PS99_PLACE_ID,
    "active_launch_uri": f"roblox://placeId={PS99_PLACE_ID}",
    "active_label": f"Pet Sim 99 ({PS99_PLACE_ID})",
    "check_executor_method": "auto",
    "change_accounts": False,
    "change_accounts_custom": False,
    "change_acc_face_id": False,
    "change_acc_captcha_lock": True,
    "check_ui_time": 180,
    "boot_grace_sec": 130,
    "boot_settle_sec": 50,
    "noka_auth_wait_sec": 4,
    "crash_cooldown_sec": 18,
    "auto_clear_cache_on_crash": True,
    "auto_block": False,
    "hold_delta_mode": "auto",
    "stagger_delay_sec": 35,
    "loop_interval_sec": 5,
    "sync_interval_sec": 15,
    "autoexec_audit_sec": 12,
    "auto_sync_packages": True,
    "ram_pause_threshold": 90.0,
    "ram_kill_threshold": 96.0,
    "heartbeat_timeout_sec": 105,
    "auto_deploy_lua": True,
    "mask_usernames": True,
    "auto_reset_hwid": True,
    "discord_token": "",
    "discord_hwid_url": DEFAULT_DISCORD_HWID_URL,
    "hwid_reset_cooldown_sec": 8,
    # Web Panel Sync Settings (Manual API Key Entry)
    "web_panel_url": DEFAULT_WEB_PANEL_URL,
    "web_api_key": "",
    "web_device_name": "Redfinger-1",
    "web_sync_interval_sec": 10,
    "web_custom_lua": "",
    "last_web_script_hash": "",
    "last_web_svv_link": "__INIT__",
    "last_web_rejoin_cmd": 0,
    "last_web_hwid_cmd": 0,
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
# EMBEDDED 5-MODULE LUA AUTOEXECUTE SUITE (HEADLESS + BRIDGE + BXH + TRACK + TAB)
# ==============================================================================
LUA_HEADLESS_RAM = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v4.8: Crash-Safe Multi-Tab Headless + RAM Reporter
local HEADLESS_CFG_SIG = "xuantam_v92_safe_10tab_8_5"
if getgenv and getgenv().__XUANTAM_HEADLESS_SIG == HEADLESS_CFG_SIG and getgenv().__XUANTAM_HEADLESS_ACTIVE then return end
local HEADLESS_RUN_ID = 0
if getgenv then
    getgenv().__XUANTAM_DISABLED_RCONNS = {}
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
        for _, k in ipairs({ "__XUANTAM_HEADLESS_CONN", "__XUANTAM_HEADLESS_REP_CONN", "__XUANTAM_HEADLESS_FX_NET_CONN" }) do
            local c = g[k]
            if c then pcall(function() c:Disconnect() end) end
            g[k] = nil
        end
        pcall(function() game:GetService("RunService"):Set3dRenderingEnabled(true) end)
        pcall(function()
            local pl = game:GetService("Players").LocalPlayer
            local pg = pl and pl:FindFirstChildOfClass("PlayerGui")
            local bd = pg and pg:FindFirstChild("XuantamNo3dBackdrop")
            if bd then bd:Destroy() end
        end)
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

local DISABLE_3D_RENDER = true
local TARGET_FPS_CAP = 10
local IDLE_FPS_CAP = 5
local GOVERNOR_BOOT_CLOCK = os.clock()
local fpsBoostUntil = GOVERNOR_BOOT_CLOCK + 140

local function currentFpsCap()
    local nowC = os.clock()
    if IDLE_FPS_CAP >= TARGET_FPS_CAP or nowC < fpsBoostUntil or (nowC - GOVERNOR_BOOT_CLOCK) < 90 then
        return TARGET_FPS_CAP
    end
    local okWait, holdBoot = pcall(function()
        local rs = game:GetService("ReplicatedStorage")
        local lib = rs and rs:FindFirstChild("Library")
        if lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables"))) then
            local pl = game:GetService("Players").LocalPlayer
            if pl and pl:GetAttribute("__LOADED") ~= true and (nowC - GOVERNOR_BOOT_CLOCK) < 170 then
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

local FAST_FLAGS = {
    {"DFIntTextureCompositorActiveJobs", "TextureCompositorActiveJobs", "1"},
    {"DFIntPerformanceControlTextureQualityBestUtility", "PerformanceControlTextureQualityBestUtility", "-1"},
    {"DFIntCSGLevelOfDetailSwitchingDistance", "CSGLevelOfDetailSwitchingDistance", "0"},
    {"FFlagDebugSkyGray", "DebugSkyGray", "true"},
    {"DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1"},
    {"FIntFRMMinGrassDistance", "FRMMinGrassDistance", "0"},
    {"FIntFRMMaxGrassDistance", "FRMMaxGrassDistance", "0"},
    {"DFIntTaskSchedulerTargetFps", "TaskSchedulerTargetFps", "10"},
    {"FIntRenderLocalLightUpdatesMax", "RenderLocalLightUpdatesMax", "0"},
    {"FIntRenderLocalLightUpdatesMin", "RenderLocalLightUpdatesMin", "0"},
    {"DFIntHttpCacheCleanMinFilesRequired", "HttpCacheCleanMinFilesRequired", "1"},
    {"DFIntHttpCacheCleanMaxFilesToKeep", "HttpCacheCleanMaxFilesToKeep", "1"},
    {"DFIntHttpCacheCleanScheduleAfterMs", "HttpCacheCleanScheduleAfterMs", "20000"},
    {"FIntRenderMaxShadowAtlasUsageBeforeDownscale", "RenderMaxShadowAtlasUsageBeforeDownscale", "0"},
    {"FIntDebugForceMSAASamples", "DebugForceMSAASamples", "0"},
    {"FIntTerrainOTAMaxTextureSize", "TerrainOTAMaxTextureSize", "4"},
    {"DFIntTextureCompositorLowResFactor", "TextureCompositorLowResFactor", "4"},
    {"FFlagTextureCompositorEagerRebake", "TextureCompositorEagerRebake", "false"},
    {"FIntDebugTextureManagerSkipMips", "DebugTextureManagerSkipMips", "8"},
    {"DFIntDebugLimitMinTextureResolutionWhenSkipMips", "DebugLimitMinTextureResolutionWhenSkipMips", "8"},
    {"DFIntAssetPreloading", "AssetPreloading", "0"},
    {"DFIntNumAssetsMaxToPreload", "NumAssetsMaxToPreload", "0"},
    {"DFIntMaxMissedWorldStepsRemembered", "MaxMissedWorldStepsRemembered", "1"},
    {"DFFlagDisableDPIScale", "DisableDPIScale", "true"},
    {"FIntRenderMeshOptimizeVertexBuffer", "RenderMeshOptimizeVertexBuffer", "1"},
    {"FFlagVideoCaptureServiceEnabled", "VideoCaptureServiceEnabled", "false"},
    {"FIntGraphicsOptimizationModeFRMFrameRateTarget", "GraphicsOptimizationModeFRMFrameRateTarget", "1"},
    {"DFIntGraphicsOptimizationModePerformanceScalePercent", "GraphicsOptimizationModePerformanceScalePercent", "10"},
    {"FFlagFastGPULightCulling3", "FastGPULightCulling3", "true"},
    {"FFlagEnableInGameMenuChrome", "EnableInGameMenuChrome", "false"},
    {"FFlagEnableBubbleChatFromChatService", "EnableBubbleChatFromChatService", "false"},
    {"DFIntRenderClampRoughnessMax", "RenderClampRoughnessMax", "0"},
    {"DFIntPerformanceControlSoundCacheFixedHeadroomMB", "PerformanceControlSoundCacheFixedHeadroomMB", "1"},
    {"FIntVulkanAllocatorMaxPooledAllocationKB", "VulkanAllocatorMaxPooledAllocationKB", "32"},
    {"FIntLuauGcGoal", "LuauGcGoal", "105"},
    {"FIntLuauGcGoalStartup", "LuauGcGoalStartup", "130"},
    {"FIntLuauGcStartupWorkingSetMb", "LuauGcStartupWorkingSetMb", "24"},
    {"DFIntLuauGcStepMul", "LuauGcStepMul", "300"},
    {"DFIntLuauGcStepSizeKb", "LuauGcStepSizeKb", "16"},
    {"FIntDefaultMeshCacheSizeMB", "DefaultMeshCacheSizeMB", "2"},
    {"DFIntNetworkStreamingGCMaxMicroSecondLimit", "NetworkStreamingGCMaxMicroSecondLimit", "8000"},
    {"DFIntNetworkStreamingGCUrgentMaxMicroSecondLimit", "NetworkStreamingGCUrgentMaxMicroSecondLimit", "12000"},
    {"DFIntStreamJobNOUVolumeCap", "StreamJobNOUVolumeCap", "1000"},
    {"DFIntMaxClientSimulationRadius", "MaxClientSimulationRadius", "120"},
    {"FFlagAdServiceEnabled", "AdServiceEnabled", "false"},
    {"FFlagAnimationClipMemCacheEnabled", "AnimationClipMemCacheEnabled", "false"},
    {"FFlagRenderNoLowFrmBloom", "RenderNoLowFrmBloom", "true"},
    {"FFlagRenderReleaseDeviceCacheOnGarbageCollect", "RenderReleaseDeviceCacheOnGarbageCollect", "true"},
    {"DFIntUITextureHighMaxTotalTextureMemoryMB", "UITextureHighMaxTotalTextureMemoryMB", "8"},
    {"DFIntUITextureLowMaxTotalTextureMemoryMB", "UITextureLowMaxTotalTextureMemoryMB", "4"},
    {"DFIntRenderTextureTargetPercentUsageOfRam", "RenderTextureTargetPercentUsageOfRam", "8"},
    {"DFIntRenderTextureMipBias", "RenderTextureMipBias", "4"},
    {"FFlagRenderParticlesCapNonVisibleEmission", "RenderParticlesCapNonVisibleEmission", "true"},
    {"DFIntMaxAudibleSoundChannels", "MaxAudibleSoundChannels", "2"},
    {"FIntSoundCacheMinBudgetMB", "SoundCacheMinBudgetMB", "1"},
    {"FIntAnimationClipCacheBytes", "AnimationClipCacheBytes", "2097152"},
    {"DFIntTerrainGpuMeshMemoryTargetMib", "TerrainGpuMeshMemoryTargetMib", "2"},
    {"DFFlagStreamingUnsubscribedTerrainGCEveryStep", "StreamingUnsubscribedTerrainGCEveryStep", "true"},
    {"DFIntMemCacheMaxCapacityMB", "MemCacheMaxCapacityMB", "2"},
    {"FFlagHttpCacheForcedAssetEviction", "HttpCacheForcedAssetEviction", "true"},
    {"FFlagFixTextureCompositorFramebufferManagement2", "FixTextureCompositorFramebufferManagement2", "true"},
    {"DFIntMaxCompressedStreamsMemory", "MaxCompressedStreamsMemory", "16777216"},
    {"DFIntPhysicsStepLimitMaxFPS", "PhysicsStepLimitMaxFPS", "25"},
    {"DFIntPhysicsStepLimitDutyPercent", "PhysicsStepLimitDutyPercent", "50"},
    {"DFFlagRakNetCapSplitPacketAllocation", "RakNetCapSplitPacketAllocation", "true"},
    {"DFFlagRakNetLimitReceiveQueue", "RakNetLimitReceiveQueue", "true"},
    {"DFFlagRakNetEnsureAckSendLoopIsFinite", "RakNetEnsureAckSendLoopIsFinite", "true"},
    {"DFFlagRakNetDetectRecvThreadOverload", "RakNetDetectRecvThreadOverload", "true"},
    {"DFFlagPerformanceControlLowPowerTextureQualityEnabled", "PerformanceControlLowPowerTextureQualityEnabled", "true"},
    {"DFIntPerformanceControlLowPowerTextureQualityPercent", "PerformanceControlLowPowerTextureQualityPercent", "20"},
    {"DFFlagDebugMuteVoiceOutputThroughFmod", "DebugMuteVoiceOutputThroughFmod", "true"},
}

local function applyFastFlags()
    if not setfflag then return end
    for _, item in ipairs(FAST_FLAGS) do
        pcall(setfflag, item[2], item[3])
        pcall(setfflag, item[1], item[3])
    end
end

local function reapplyDynamicFastFlags()
    if not setfflag then return end
    for _, item in ipairs(FAST_FLAGS) do
        if item[1]:sub(1, 1) == "D" then
            pcall(setfflag, item[2], item[3])
            pcall(setfflag, item[1], item[3])
        end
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

local function applyEngineCaps(allowDisable3D)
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
    if allowDisable3D then
        pcall(function()
            local rs = game:GetService("RunService")
            rs:Set3dRenderingEnabled(not DISABLE_3D_RENDER)
        end)
    end
    pcall(function()
        local ws = game:GetService("Workspace")
        local lt = game:GetService("Lighting")
        if sethiddenproperty then
            pcall(sethiddenproperty, lt, "Technology", Enum.Technology.Compatibility)
            pcall(sethiddenproperty, lt, "PrioritizeLightingQuality", false)
            pcall(sethiddenproperty, ws, "PhysicsSteppingMethod", Enum.PhysicsSteppingMethod.Adaptive)
            pcall(sethiddenproperty, ws, "InterpolationThrottling", Enum.InterpolationThrottlingMode.Enabled)
            pcall(sethiddenproperty, ws, "MeshPartHeadsAndAccessories", Enum.MeshPartHeadsAndAccessories.Disabled)
            pcall(sethiddenproperty, ws, "ClientAnimatorThrottling", Enum.ClientAnimatorThrottlingMode.Enabled)
            pcall(sethiddenproperty, ws, "Retargeting", Enum.AnimatorRetargetingMode.Disabled)
        end
        lt.GlobalShadows = false
        lt.FogEnd = 9e9
        lt.Brightness = 0
        pcall(function() lt.EnvironmentDiffuseScale = 0; lt.EnvironmentSpecularScale = 0 end)
        if ws.StreamingEnabled then
            pcall(function() ws.StreamingMinRadius = 64; ws.StreamingTargetRadius = 128 end)
        end
    end)
    pcall(function()
        local stg = game:GetService("StarterGui")
        stg:SetCoreGuiEnabled(Enum.CoreGuiType.All, false)
        pcall(function() stg:SetCore("BadgesNotificationsActive", false) end)
        pcall(function() stg:SetCore("PointsNotificationsActive", false) end)
    end)
end

local PS99_RUNTIME_MUTE_GUIS = {
    ["GUIFX Holder"] = true, ["WelcomeBackFlyLayer"] = true, ["EggOpenAnimation"] = true,
    ["ArrowHolder"] = true, ["RandomDrops"] = true, ["GoalsSide"] = true, ["MainLeft"] = true,
    ["ProgressBars"] = true, ["Notifications"] = true, ["Tutorial"] = true, ["DummyGui"] = true,
    ["IslandChanged"] = true, ["RankUp"] = true, ["MasteryPerk"] = true, ["Rebirth"] = true,
    ["_PETMODELS"] = true, ["ExclusiveShop"] = true, ["Inventory"] = true, ["_MACHINES"] = true,
    ["Guilds"] = true, ["Rank"] = true, ["Leagues"] = true, ["_INSTANCES"] = true,
    ["_MISC"] = true, ["EventPass"] = true, ["InventorySelect"] = true, ["PaidPowerup"] = true,
    ["TradeWindow"] = true, ["ExclusiveRaffle"] = true, ["FeastPass"] = true, ["WagerWindow"] = true,
    ["Enchants"] = true, ["Mastery"] = true, ["Ultimates"] = true, ["TeleportMap"] = true,
    ["BoothHistory"] = true, ["SecurityPin"] = true, ["Message"] = true, ["BoothPrompt"] = true,
    ["FarmInventory"] = true, ["Box"] = true, ["FreePet"] = true, ["PlayerProfile"] = true,
    ["LoginStreak"] = true, ["InviteFriends"] = true, ["TradeHistory"] = true, ["Settings"] = true,
    ["LuckyBlockDeal"] = true, ["FantasypackDeal"] = true, ["StarterpackDeal"] = true,
    ["Changelog"] = true, ["RaidSummary"] = true, ["Keybinds"] = true, ["Goal"] = true,
}

task.spawn(function()
    if not game:IsLoaded() then game.Loaded:Wait() end
    task.wait(2.5)
    if not isCurrentRun() then return end

    applyFastFlags()
    applyEngineCaps(false)

    local Players = game:GetService("Players")
    local RunService = game:GetService("RunService")
    local Lighting = game:GetService("Lighting")
    local Workspace = game:GetService("Workspace")
    local ReplicatedStorage = game:GetService("ReplicatedStorage")
    local SoundService = game:GetService("SoundService")
    local VirtualUser = game:GetService("VirtualUser")
    local HttpService = game:GetService("HttpService")
    local Stats = game:GetService("Stats")

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    task.wait(3.0)
    if not isCurrentRun() then return end
    applyEngineCaps(true)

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
        if pg and not pg:FindFirstChild("XuantamNo3dBackdrop") then
            local sg = Instance.new("ScreenGui")
            sg.Name = "XuantamNo3dBackdrop"
            sg.DisplayOrder = -2147483648
            sg.IgnoreGuiInset = true
            sg.ResetOnSpawn = false
            local fr = Instance.new("Frame")
            fr.Size = UDim2.fromScale(1, 1)
            fr.BorderSizePixel = 0
            fr.BackgroundColor3 = Color3.fromRGB(10, 12, 16)
            fr.Parent = sg
            sg.Parent = pg
        end
        if pg then
            for _, sg in ipairs(pg:GetChildren()) do
                if sg:IsA("ScreenGui") and PS99_RUNTIME_MUTE_GUIS[sg.Name] then
                    pcall(function() sg.Enabled = false end)
                end
            end
            pg.ChildAdded:Connect(function(sg)
                if isCurrentRun() and sg:IsA("ScreenGui") and PS99_RUNTIME_MUTE_GUIS[sg.Name] then
                    pcall(function() sg.Enabled = false end)
                end
            end)
        end
    end)

    local function stripInst(inst)
        if not inst then return end
        local cls = inst.ClassName
        if cls == "ParticleEmitter" or cls == "Trail" or cls == "Beam" or cls == "Fire" or cls == "Smoke" or cls == "Sparkles" then
            pcall(function() inst.Enabled = false end)
        elseif cls == "PointLight" or cls == "SpotLight" or cls == "SurfaceLight" or cls == "Highlight" then
            pcall(function() inst.Enabled = false end)
        elseif cls == "BillboardGui" or cls == "SurfaceGui" then
            pcall(function() inst.Enabled = false end)
        elseif cls == "Decal" or cls == "Texture" then
            pcall(function() inst.Transparency = 1; inst.Texture = "" end)
        elseif cls == "Sound" then
            pcall(function()
                inst.Volume = 0
                if inst.Looped then inst.Looped = false; inst:Stop(); inst.SoundId = "" end
            end)
        elseif cls == "MeshPart" then
            pcall(function()
                inst.Material = Enum.Material.SmoothPlastic
                inst.CastShadow = false
                inst.Reflectance = 0
                inst.TextureID = ""
            end)
        elseif cls == "Part" or cls == "WedgePart" or cls == "CornerWedgePart" then
            pcall(function()
                inst.Material = Enum.Material.SmoothPlastic
                inst.CastShadow = false
                inst.Reflectance = 0
            end)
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

    task.spawn(function()
        local okD, desc = pcall(function() return Workspace:GetDescendants() end)
        if okD and desc then
            local t0 = os.clock()
            for i, inst in ipairs(desc) do
                if not isCurrentRun() then break end
                stripInst(inst)
                if (i % 64) == 0 and (os.clock() - t0) >= 0.002 then
                    task.wait()
                    t0 = os.clock()
                end
            end
        end
    end)

    local conn = Workspace.DescendantAdded:Connect(function(inst)
        if isCurrentRun() then stripInst(inst) end
    end)
    if getgenv then getgenv().__XUANTAM_HEADLESS_CONN = conn end
    if getgenv then getgenv().__XUANTAM_HEADLESS_DONE = true end

    local uid = tostring(lp.UserId)
    local optiPath = "oc_bridge/" .. uid .. "/opti_state.json"
    local function writeOptiState()
        if not writefile then return end
        local totalMb = 0
        pcall(function() totalMb = math.floor(Stats:GetTotalMemoryUsageMb() + 0.5) end)
        local payload = {
            user_id = uid,
            total_mb = totalMb,
            fps_cap = currentFpsCap(),
            no3d = DISABLE_3D_RENDER,
            ts = os.time(),
        }
        pcall(function()
            if makefolder then
                if not (isfolder and isfolder("oc_bridge")) then pcall(makefolder, "oc_bridge") end
                if not (isfolder and isfolder("oc_bridge/" .. uid)) then pcall(makefolder, "oc_bridge/" .. uid) end
            end
            writefile(optiPath, HttpService:JSONEncode(payload))
        end)
    end

    local tickCount = 0
    while isCurrentRun() do
        task.wait(15)
        if not isCurrentRun() then break end
        tickCount = tickCount + 1
        enforceFpsGovernor()
        if DISABLE_3D_RENDER then
            pcall(function() RunService:Set3dRenderingEnabled(false) end)
        end
        pcall(writeOptiState)
        if (tickCount % 2) == 0 then
            pcall(collectgarbage, "step", 200)
        end
        if (tickCount % 20) == 0 then
            reapplyDynamicFastFlags()
        end
    end
end)
"""

LUA_CONSOLE_BRIDGE = r"""-- Managed by XUANTAM REJOIN v4.8: Heartbeat + Disconnect Detector + Remote Lua Runner
local BRIDGE_VER = 18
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
    local cmdPath = acctDir .. "/pending_cmd.json"

    local frames = 0
    local lastWin = os.clock()
    RunService.Heartbeat:Connect(function()
        frames = frames + 1
    end)

    local lastCmdId = ""
    local function pollRemoteCmd()
        if not (readfile and isfile and isfile(cmdPath)) then return end
        local okR, raw = pcall(readfile, cmdPath)
        if not okR or type(raw) ~= "string" or raw == "" then return end
        local okJ, obj = pcall(HttpService.JSONDecode, HttpService, raw)
        if type(obj) == "table" and type(obj.code) == "string" and obj.code ~= "" then
            local cid = tostring(obj.id or obj.ts or "")
            if cid ~= lastCmdId then
                lastCmdId = cid
                if delfile then pcall(delfile, cmdPath) else pcall(writefile, cmdPath, "") end
                if loadstring then
                    local fn = loadstring(obj.code)
                    if type(fn) == "function" then
                        task.spawn(function() pcall(fn) end)
                    end
                end
            end
        end
    end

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
    local loopIdx = 0
    while getgenv and getgenv().__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER do
        task.wait(2.0)
        loopIdx = loopIdx + 1
        pcall(pollRemoteCmd)
        if (loopIdx % 4) == 0 then
            pcall(writeHb)
        end
    end
end)
"""

LUA_PS99_LB = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v4.8: PS99 Latest Event Leaderboard HUD + Cloud Web Bridge
local LB_VER = 6
local env = (type(getgenv) == "function" and getgenv()) or _G
if env.__XUANTAM_PS99_LB_VER == LB_VER then return end
env.__XUANTAM_PS99_LB_VER = LB_VER

task.spawn(function()
    if tonumber(game.GameId) ~= 3317771874 then return end
    if not game:IsLoaded() then
        pcall(function() game.Loaded:Wait() end)
    end

    local Players = game:GetService("Players")
    local ReplicatedStorage = game:GetService("ReplicatedStorage")
    local UserInputService = game:GetService("UserInputService")
    local HttpService = game:GetService("HttpService")
    local CoreGui = game:GetService("CoreGui")

    local function ParseStringList(val)
        local list = {}
        if type(val) == "string" then
            for part in val:gmatch("[^,]+") do
                local trimmed = part:match("^%s*(.-)%s*$")
                if trimmed ~= "" then table.insert(list, trimmed) end
            end
        elseif type(val) == "table" then
            for _, v in ipairs(val) do
                if type(v) == "string" then
                    local trimmed = v:match("^%s*(.-)%s*$")
                    if trimmed ~= "" then table.insert(list, trimmed) end
                end
            end
        end
        return list
    end

    local userCfg = type(env.LeaderboardConfig) == "table" and env.LeaderboardConfig or {}
    local CONFIG = {
        PREFERRED_KEYWORDS = ParseStringList(userCfg.PreferredKeyword or userCfg.PREFERRED_KEYWORDS),
    }

    local EXCLUDED_BOARDS = {
        RAP = true, Power = true, Clans = true, BestPet = true,
        Achievements = true, Quests = true, MysteryStoreSales = true,
    }
    for _, extraExclude in ipairs(ParseStringList(userCfg.ExcludeBoards)) do
        EXCLUDED_BOARDS[extraExclude] = true
    end

    local COLOR_UP_HEX = "#3CE87A"
    local COLOR_DOWN_HEX = "#FF4D4F"
    local MAX_DISPLAY_ORDER = 2147483647
    local GUI_NAME = "Auto_Leaderboard_HUD"

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    local function GetSafeGuiParent()
        if type(gethui) == "function" then
            local ok, hui = pcall(gethui)
            if ok and hui then return hui end
        end
        local okCore = pcall(function() return CoreGui.Name end)
        if okCore then return CoreGui end
        return lp:FindFirstChild("PlayerGui") or lp:WaitForChild("PlayerGui", 15)
    end

    local function ForceHudAboveOverlays(sg)
        if not sg or not sg.Parent then return end
        sg.Enabled = true
        sg.DisplayOrder = MAX_DISPLAY_ORDER
        local containers = {}
        if type(gethui) == "function" then
            local ok, hui = pcall(gethui)
            if ok and hui then table.insert(containers, hui) end
        end
        table.insert(containers, CoreGui)
        if lp:FindFirstChild("PlayerGui") then
            table.insert(containers, lp.PlayerGui)
        end
        for _, container in ipairs(containers) do
            pcall(function()
                for _, child in ipairs(container:GetChildren()) do
                    if child:IsA("ScreenGui") and child ~= sg and child.Name ~= GUI_NAME then
                        if child.DisplayOrder >= MAX_DISPLAY_ORDER then
                            child.DisplayOrder = MAX_DISPLAY_ORDER - 5
                        end
                    end
                end
            end)
        end
    end

    local function EscapeRichText(str)
        return tostring(str or ""):gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;")
    end

    local function FormatCommas(value, fallback)
        if type(value) ~= "number" or value ~= value or value == math.huge or value == -math.huge then
            return fallback or "0"
        end
        local digits = string.format("%.0f", math.floor(math.abs(value)))
        local formatted = (digits:reverse():gsub("(%d%d%d)", "%1,"):reverse():gsub("^,", ""))
        return value < 0 and ("-" .. formatted) or formatted
    end

    local function FormatDeltaBadge(delta)
        if type(delta) ~= "number" or delta == 0 then return "" end
        if delta > 0 then
            return string.format(' | <font color="%s"><b>↑ %s</b></font>', COLOR_UP_HEX, FormatCommas(delta))
        else
            return string.format(' | <font color="%s"><b>↓ %s</b></font>', COLOR_DOWN_HEX, FormatCommas(math.abs(delta)))
        end
    end

    local function SafeRequire(parent, ...)
        local cur = parent
        for _, name in ipairs({ ... }) do
            if not cur then return nil end
            cur = cur:FindFirstChild(name)
        end
        if not cur or not cur:IsA("ModuleScript") then return nil end
        local ok, mod = pcall(require, cur)
        return ok and mod or nil
    end

    local function GetVietnamTime()
        return os.date("!%H:%M:%S", os.time() + 7 * 3600)
    end

    local LeaderboardCmds = nil
    local boardMetaCache = {}
    local boardContestFlag = {}
    local boardSourceHint = {}

    local function GetLibrary()
        return ReplicatedStorage:FindFirstChild("Library")
    end

    local function GetLeaderboardCmds()
        if LeaderboardCmds then return LeaderboardCmds end
        local lib = GetLibrary()
        if lib then
            LeaderboardCmds = SafeRequire(lib, "Client", "LeaderboardCmds")
        end
        return LeaderboardCmds
    end

    local function CollectCandidateBoardIds()
        local ids = {}
        local seen = {}
        local function AddId(id, meta, isContest, sourceHint)
            if type(id) == "string" and id ~= "" and not seen[id] then
                seen[id] = true
                table.insert(ids, id)
            end
            if type(id) == "string" then
                if type(meta) == "table" and not boardMetaCache[id] then
                    boardMetaCache[id] = meta
                end
                if isContest then boardContestFlag[id] = true end
                if type(sourceHint) == "string" and sourceHint ~= "" then
                    boardSourceHint[id] = sourceHint
                end
            end
        end

        local dirNames = { "LeaderboardContests", "LeaderboardsV2", "Leaderboards" }
        local lib = GetLibrary()
        local dir = lib and lib:FindFirstChild("Directory")
        if dir then
            for _, dName in ipairs(dirNames) do
                local isContest = (dName == "LeaderboardContests")
                local mod = SafeRequire(dir, dName)
                if type(mod) == "table" then
                    for k, v in pairs(mod) do AddId(k, v, isContest, dName) end
                end
            end
        end

        local rawDir = ReplicatedStorage:FindFirstChild("__DIRECTORY")
        if rawDir then
            for _, dName in ipairs(dirNames) do
                local isContest = (dName == "LeaderboardContests")
                local folder = rawDir:FindFirstChild(dName)
                if folder then
                    if folder:IsA("ModuleScript") then
                        local ok, mod = pcall(require, folder)
                        if ok and type(mod) == "table" then
                            for k, v in pairs(mod) do AddId(k, v, isContest, folder:GetFullName()) end
                        end
                    else
                        for _, child in ipairs(folder:GetChildren()) do
                            if child:IsA("ModuleScript") then
                                local ok, mod = pcall(require, child)
                                AddId(child.Name, ok and mod or nil, isContest, child:GetFullName())
                            end
                        end
                    end
                end
            end
        end

        local cmds = GetLeaderboardCmds()
        if cmds and type(cmds.GetAll) == "function" then
            local okAll, allBoards = pcall(cmds.GetAll)
            if okAll and type(allBoards) == "table" then
                for k, v in pairs(allBoards) do
                    if type(k) == "string" then AddId(k, v, false, nil)
                    elseif type(v) == "string" then AddId(v, nil, false, nil) end
                end
            end
        end
        return ids
    end

    local function ExtractRankAndScore(state)
        if type(state) ~= "table" then return nil, 0 end
        local myData = type(state.LocalPlayer) == "table" and state.LocalPlayer or state
        local rank, score = nil, 0
        local r = tonumber(myData.GlobalRank or myData.Rank or myData.Position or myData.Placement)
        if r and r >= 1 and r == r and r < math.huge then rank = math.floor(r) end
        local s = tonumber(myData.Score or myData.Points or myData.Value)
        if s and s >= 0 and s == s and s < math.huge then score = math.floor(s) end
        return rank, score
    end

    local function QueryBoard(boardId)
        local cmds = GetLeaderboardCmds()
        if not cmds then return nil, 0, nil end
        local rank, score, rawState = nil, 0, nil
        if type(cmds.Get) == "function" then
            local okGet, state = pcall(cmds.Get, boardId)
            if okGet and type(state) == "table" then
                rawState = state
                rank, score = ExtractRankAndScore(state)
            end
        end
        if not rank and score == 0 and type(cmds.GetData) == "function" then
            local okData, stateData = pcall(cmds.GetData, boardId)
            if okData and type(stateData) == "table" then
                rawState = rawState or stateData
                rank, score = ExtractRankAndScore(stateData)
            end
        end
        return rank, score, rawState
    end

    local function GetBoardTimestamps(meta, state)
        local startTs, endTs = 0, 0
        local function Scan(tbl)
            if type(tbl) ~= "table" then return end
            local s = tonumber(tbl.StartTime or tbl.StartTimestamp or tbl.StartsAt)
            if s and s > 1000000000 and s > startTs then startTs = s end
            local e = tonumber(tbl.EndTime or tbl.EndTimestamp or tbl.ExpireTime or tbl.EndsAt or tbl.FinishTime)
            if e and e > 1000000000 and e > endTs then endTs = e end
        end
        Scan(meta)
        Scan(state)
        if type(state) == "table" then
            Scan(state.Config)
            Scan(state.Metadata)
        end
        return startTs, endTs
    end

    local function IsPsxBoard(boardId, meta, state)
        local idLower = string.lower(tostring(boardId or ""))
        if string.find(idLower, "psx", 1, true) or string.find(idLower, "petsimx", 1, true) then return true end
        local hintLower = string.lower(tostring(boardSourceHint[boardId] or ""))
        if hintLower ~= "" and string.find(hintLower, "psx", 1, true) then return true end
        local function CheckTable(tbl)
            if type(tbl) ~= "table" then return false end
            if tbl.IsPSX == true or tbl.PSX == true then return true end
            for _, field in ipairs({ tbl.World, tbl.Game, tbl.Category, tbl.Group, tbl.Tag, tbl.Title, tbl.DisplayName }) do
                if type(field) == "string" then
                    local fl = string.lower(field)
                    if string.find(fl, "psx", 1, true) or string.find(fl, "pet simulator x", 1, true) then
                        return true
                    end
                end
            end
            return false
        end
        if CheckTable(meta) or CheckTable(state) then return true end
        if type(state) == "table" and (CheckTable(state.Config) or CheckTable(state.Metadata)) then return true end
        return false
    end

    local function IsBoardExpiredOrInactive(boardId, meta, state)
        if EXCLUDED_BOARDS[boardId] or IsPsxBoard(boardId, meta, state) then return true end
        local nowUnix = os.time()
        local function CheckFlags(tbl)
            if type(tbl) ~= "table" then return false end
            if tbl.Ended == true or tbl.Expired == true or tbl.Archived == true or tbl.Disabled == true or tbl.Hidden == true then
                return true
            end
            if tbl.Active == false or tbl.Enabled == false then return true end
            return false
        end
        if CheckFlags(meta) or CheckFlags(state) then return true end
        if type(state) == "table" and (CheckFlags(state.Config) or CheckFlags(state.Metadata)) then return true end
        local startTs, endTs = GetBoardTimestamps(meta, state)
        if endTs > 0 and endTs <= nowUnix then return true end
        if startTs > 0 and startTs > (nowUnix + 60) then return true end
        return false
    end

    local cachedBoardList = nil
    local lastListScan = 0

    local function GetLatestPS99Board()
        local now = os.clock()
        if not cachedBoardList or #cachedBoardList == 0 or (now - lastListScan) >= 20 then
            lastListScan = now
            cachedBoardList = CollectCandidateBoardIds()
        end

        local nowUnix = os.time()
        local validBoards = {}

        for idx, boardId in ipairs(cachedBoardList) do
            local meta = boardMetaCache[boardId]
            local rank, score, rawState = QueryBoard(boardId)
            if not IsBoardExpiredOrInactive(boardId, meta, rawState) then
                local hasActivity = (rank ~= nil) or (score > 0)
                local startTs, endTs = GetBoardTimestamps(meta, rawState)
                local isTimedActive = (endTs > nowUnix)
                local isContest = boardContestFlag[boardId] or (type(meta) == "table" and meta.Rewards ~= nil)
                local metaOrder = (type(meta) == "table" and tonumber(meta.Order or meta.Index)) or 0

                local priority = 1
                if isTimedActive then priority = priority + 8
                elseif isContest then priority = priority + 5 end
                if hasActivity then priority = priority + 2 end

                local idLower = string.lower(boardId)
                for _, kw in ipairs(CONFIG.PREFERRED_KEYWORDS) do
                    if kw ~= "" and string.find(idLower, string.lower(kw), 1, true) then
                        priority = priority + 20
                        break
                    end
                end

                table.insert(validBoards, {
                    boardId = boardId,
                    rank = rank,
                    score = score,
                    priority = priority,
                    startTs = startTs,
                    endTs = endTs,
                    metaOrder = metaOrder,
                    order = idx,
                })
            end
        end

        table.sort(validBoards, function(a, b)
            if a.priority ~= b.priority then return a.priority > b.priority end
            if a.startTs ~= b.startTs then return a.startTs > b.startTs end
            if a.endTs ~= b.endTs then return a.endTs > b.endTs end
            if a.metaOrder ~= b.metaOrder then return a.metaOrder > b.metaOrder end
            return a.order > b.order
        end)

        return validBoards[1] or { boardId = "None", rank = nil, score = 0 }
    end

    local function MakeDraggable(frame)
        local dragging = false
        local activeInput = nil
        local dragStart = Vector2.zero
        local startPos = frame.Position
        frame.InputBegan:Connect(function(input)
            if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
                dragging = true
                activeInput = input
                dragStart = Vector2.new(input.Position.X, input.Position.Y)
                startPos = frame.Position
            end
        end)
        UserInputService.InputChanged:Connect(function(input)
            if not dragging or input ~= activeInput then return end
            if input.UserInputType == Enum.UserInputType.MouseMovement or input.UserInputType == Enum.UserInputType.Touch then
                local delta = Vector2.new(input.Position.X, input.Position.Y) - dragStart
                frame.Position = UDim2.new(startPos.X.Scale, startPos.X.Offset + delta.X, startPos.Y.Scale, startPos.Y.Offset + delta.Y)
            end
        end)
        UserInputService.InputEnded:Connect(function(input)
            if input == activeInput then dragging = false; activeInput = nil end
        end)
    end

    local guiParent = GetSafeGuiParent()
    if not guiParent then return end
    local old = guiParent:FindFirstChild(GUI_NAME)
    if old then pcall(old.Destroy, old) end
    if lp:FindFirstChild("PlayerGui") then
        local oldPg = lp.PlayerGui:FindFirstChild(GUI_NAME)
        if oldPg then pcall(oldPg.Destroy, oldPg) end
    end

    local W, H = 275, 114
    local sg = Instance.new("ScreenGui")
    sg.Name = GUI_NAME
    sg.ResetOnSpawn = false
    sg.DisplayOrder = MAX_DISPLAY_ORDER
    sg.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
    sg.IgnoreGuiInset = true
    sg.Parent = guiParent
    ForceHudAboveOverlays(sg)

    local frame = Instance.new("Frame")
    frame.Name = "LeaderboardBox"
    frame.Size = UDim2.new(0, W, 0, H)
    frame.Position = UDim2.new(1, -(W + 12), 0, 56)
    frame.BackgroundColor3 = Color3.fromRGB(16, 18, 22)
    frame.BackgroundTransparency = 0.15
    frame.BorderSizePixel = 0
    frame.Active = true
    frame.ZIndex = 100
    frame.Parent = sg

    local corner = Instance.new("UICorner")
    corner.CornerRadius = UDim.new(0, 10)
    corner.Parent = frame

    local stroke = Instance.new("UIStroke")
    stroke.Color = Color3.fromRGB(36, 196, 255)
    stroke.Thickness = 1.4
    stroke.Transparency = 0.1
    stroke.Parent = frame

    local title = Instance.new("TextLabel")
    title.Size = UDim2.new(1, -18, 0, 20)
    title.Position = UDim2.new(0, 10, 0, 5)
    title.BackgroundTransparency = 1
    title.Text = "AUTO LB PS99"
    title.Font = Enum.Font.GothamBold
    title.TextSize = 12
    title.TextColor3 = Color3.fromRGB(48, 208, 255)
    title.TextXAlignment = Enum.TextXAlignment.Left
    title.ZIndex = 101
    title.Parent = frame

    local body = Instance.new("TextLabel")
    body.Size = UDim2.new(1, -18, 1, -26)
    body.Position = UDim2.new(0, 10, 0, 25)
    body.BackgroundTransparency = 1
    body.RichText = true
    body.Text = "Đang quét BXH PS99..."
    body.Font = Enum.Font.GothamMedium
    body.TextSize = 11
    body.LineHeight = 1.18
    body.TextColor3 = Color3.fromRGB(242, 246, 250)
    body.TextXAlignment = Enum.TextXAlignment.Left
    body.TextYAlignment = Enum.TextYAlignment.Top
    body.TextWrapped = true
    body.ZIndex = 101
    body.Parent = frame

    MakeDraggable(frame)

    local uid = tostring(lp.UserId)
    local acctDir = "oc_bridge/" .. uid
    local lbPath = acctDir .. "/leaderboard.json"
    local hudTracker = {}
    local lastText = ""
    local lastBridgeWrite = 0

    local function UpdateHudDeltas(b)
        local id = b and b.boardId
        if not id or id == "None" then return end
        local st = hudTracker[id]
        if not st then
            st = {
                lastRank = b.rank,
                rankDelta = 0,
                lastScore = (b.score and b.score > 0) and b.score or nil,
                scoreDelta = 0,
            }
            hudTracker[id] = st
        else
            if type(b.rank) == "number" then
                if type(st.lastRank) == "number" and b.rank ~= st.lastRank then
                    st.rankDelta = st.lastRank - b.rank
                end
                st.lastRank = b.rank
            end
            if type(b.score) == "number" and b.score > 0 then
                if type(st.lastScore) == "number" and b.score ~= st.lastScore then
                    st.scoreDelta = b.score - st.lastScore
                end
                st.lastScore = b.score
            end
        end
    end

    local function SyncLbToBridge(b)
        local st = hudTracker[b.boardId]
        local snap = {
            user_id = uid,
            username = lp.Name,
            board = tostring(b.boardId or "None"),
            rank = type(b.rank) == "number" and b.rank or 0,
            score = type(b.score) == "number" and b.score or 0,
            rank_delta = st and (st.rankDelta or 0) or 0,
            score_delta = st and (st.scoreDelta or 0) or 0,
            ts = os.time(),
        }
        env.__XUANTAM_PS99_LB = snap

        local now = os.clock()
        if writefile and (now - lastBridgeWrite) >= 5.0 then
            lastBridgeWrite = now
            pcall(function()
                if makefolder then
                    if not (isfolder and isfolder("oc_bridge")) then pcall(makefolder, "oc_bridge") end
                    if not (isfolder and isfolder(acctDir)) then pcall(makefolder, acctDir) end
                end
                writefile(lbPath, HttpService:JSONEncode(snap))
            end)
        end
    end

    local function StepRender()
        if not sg.Parent then return end
        ForceHudAboveOverlays(sg)

        local b = GetLatestPS99Board()
        UpdateHudDeltas(b)
        SyncLbToBridge(b)

        local accName = EscapeRichText(lp.Name or "Unknown")
        local st = hudTracker[b.boardId]
        local rankStr = b.rank and ("#" .. FormatCommas(b.rank)) or "Unranked"
        local scoreStr = FormatCommas(b.score)
        local rankDeltaBadge = st and FormatDeltaBadge(st.rankDelta) or ""
        local scoreDeltaBadge = st and FormatDeltaBadge(st.scoreDelta) or ""

        local nextText = table.concat({
            "Tên: " .. accName .. " | " .. GetVietnamTime(),
            "Board: " .. EscapeRichText(b.boardId),
            "Rank: " .. rankStr .. rankDeltaBadge,
            "Score: " .. scoreStr .. scoreDeltaBadge,
        }, "\n")

        if nextText ~= lastText then
            lastText = nextText
            body.Text = nextText
        end
    end

    pcall(StepRender)
    while env.__XUANTAM_PS99_LB_VER == LB_VER and sg.Parent do
        task.wait(1.2)
        pcall(StepRender)
    end
end)
"""

LUA_PS99_TRACK = r"""-- Managed by XUANTAM REJOIN v4.8: Pet Simulator 99 Telemetry + BXH + Items Bridge
local TRACK_VER = 5
if getgenv and getgenv().__XUANTAM_PS99_TRACK_VER == TRACK_VER then return end
if getgenv then getgenv().__XUANTAM_PS99_TRACK_VER = TRACK_VER end

task.spawn(function()
    if tonumber(game.GameId) ~= 3317771874 then return end
    if not game:IsLoaded() then game.Loaded:Wait() end

    local Players = game:GetService("Players")
    local HttpService = game:GetService("HttpService")
    local ReplicatedStorage = game:GetService("ReplicatedStorage")

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end
    if not writefile then return end

    local uid = tostring(lp.UserId)
    local acctDir = "oc_bridge/" .. uid
    local telPath = acctDir .. "/telemetry.json"

    local lib = ReplicatedStorage:WaitForChild("Library", 30)
    if not lib then return end
    while lib:GetAttribute("IsLoaded") ~= true do task.wait(0.5) end
    while lp:GetAttribute("__LOADED") ~= true do task.wait(0.5) end

    local SaveMod, CurrencyCmds, RAPCmds, ZoneCmds
    pcall(function() SaveMod = require(lib.Client.Save) end)
    pcall(function() CurrencyCmds = require(lib.Client.CurrencyCmds) end)
    pcall(function() RAPCmds = require(lib.Client.RAPCmds) end)
    pcall(function() ZoneCmds = require(lib.Client.ZoneCmds) end)

    local baseGems, baseEggs, baseClock = nil, nil, nil
    local cachedHuge, cachedTitanic, cachedGarg, lastPetScan = 0, 0, 0, 0
    local cachedItems = {}

    local function scanInventorySummary(inv)
        local hCnt, tCnt, gCnt = 0, 0, 0
        local itemCounts = {}
        if type(inv) ~= "table" then return hCnt, tCnt, gCnt, itemCounts end

        local pets = inv.Pet
        if type(pets) == "table" then
            for _, pData in pairs(pets) do
                if type(pData) == "table" and pData.id then
                    local pid = tostring(pData.id)
                    local amt = tonumber(pData._am) or 1
                    local pfx = (pData.pt == 1 and "Golden ") or (pData.pt == 2 and "Rainbow ") or ""
                    local sh = pData.sh and "Shiny " or ""
                    local fullName = sh .. pfx .. pid
                    if string.find(pid, "Gargantuan", 1, true) then
                        gCnt = gCnt + amt
                        itemCounts[fullName] = (itemCounts[fullName] or 0) + amt
                    elseif string.find(pid, "Titanic", 1, true) then
                        tCnt = tCnt + amt
                        itemCounts[fullName] = (itemCounts[fullName] or 0) + amt
                    elseif string.find(pid, "Huge", 1, true) then
                        hCnt = hCnt + amt
                        itemCounts[fullName] = (itemCounts[fullName] or 0) + amt
                    end
                end
            end
        end

        for _, cat in ipairs({ "Egg", "Lootbox", "Box", "Misc", "Fruit", "Potion", "Enchant", "Charm", "Hoverboard", "Booth" }) do
            local bucket = inv[cat]
            if type(bucket) == "table" then
                for _, d in pairs(bucket) do
                    if type(d) == "table" and d.id then
                        local iid = tostring(d.id)
                        local amt = tonumber(d._am) or 1
                        if amt > 0 then
                            local key = (cat == "Egg" or cat == "Lootbox" or cat == "Box") and iid or (cat .. ":" .. iid)
                            itemCounts[key] = (itemCounts[key] or 0) + amt
                        end
                    end
                end
            end
        end
        return hCnt, tCnt, gCnt, itemCounts
    end

    local function collectAndWrite()
        local save = nil
        if SaveMod and SaveMod.Get then
            pcall(function() save = SaveMod.Get() end)
        end
        if type(save) ~= "table" then return end

        local gems = 0
        if CurrencyCmds and CurrencyCmds.Get then
            pcall(function() gems = math.floor(tonumber(CurrencyCmds.Get("Diamonds")) or 0) end)
        end
        if gems <= 0 and tonumber(save.Diamonds) then
            gems = math.floor(tonumber(save.Diamonds))
        end

        local eggsHatched = tonumber(save.EggsHatched) or 0
        local nowC = os.clock()
        if baseGems == nil then
            baseGems = gems
            baseEggs = eggsHatched
            baseClock = nowC
        end
        local elapsedMin = math.max((nowC - baseClock) / 60, 0.25)
        local gemPerMin = math.max(0, math.floor((gems - baseGems) / elapsedMin))
        local eggPerMin = math.max(0, math.floor((eggsHatched - baseEggs) / elapsedMin))

        local rap = 0
        if RAPCmds and RAPCmds.Get then
            pcall(function() rap = math.floor(tonumber(RAPCmds.Get()) or 0) end)
        end
        if rap <= 0 then
            pcall(function()
                local ls = lp:FindFirstChild("leaderstats")
                local rObj = ls and ls:FindFirstChild("RAP")
                if rObj and tonumber(rObj.Value) then rap = math.floor(tonumber(rObj.Value)) end
            end)
        end

        local zoneNum, zoneName = 0, tostring(save.MaximumZone or save.LastZone or "")
        if ZoneCmds and ZoneCmds.GetMaximumZone then
            pcall(function()
                local zName, zData = ZoneCmds.GetMaximumZone()
                if zName then zoneName = tostring(zName) end
                if type(zData) == "table" and tonumber(zData.ZoneNumber) then
                    zoneNum = math.floor(tonumber(zData.ZoneNumber))
                end
            end)
        end

        if (nowC - lastPetScan) >= 25 then
            lastPetScan = nowC
            cachedHuge, cachedTitanic, cachedGarg, cachedItems = scanInventorySummary(save.Inventory)
        end

        local lbSnap = (getgenv and getgenv().__XUANTAM_PS99_LB) or nil
        local lbBoard = type(lbSnap) == "table" and tostring(lbSnap.board or "None") or "None"
        local lbRank = type(lbSnap) == "table" and (tonumber(lbSnap.rank) or 0) or 0
        local lbScore = type(lbSnap) == "table" and (tonumber(lbSnap.score) or 0) or 0
        local lbRankDelta = type(lbSnap) == "table" and (tonumber(lbSnap.rank_delta) or 0) or 0
        local lbScoreDelta = type(lbSnap) == "table" and (tonumber(lbSnap.score_delta) or 0) or 0

        local payload = {
            user_id = uid,
            username = lp.Name,
            rank = math.floor(tonumber(save.Rank) or 0),
            zone_num = zoneNum,
            zone_name = zoneName,
            gems = gems,
            gem_per_min = gemPerMin,
            egg_per_min = eggPerMin,
            rap = rap,
            huge = cachedHuge,
            titanic = cachedTitanic,
            gargantuan = cachedGarg,
            lb_board = lbBoard,
            lb_rank = lbRank,
            lb_score = lbScore,
            lb_rank_delta = lbRankDelta,
            lb_score_delta = lbScoreDelta,
            leaderboard = lbSnap or {},
            items = cachedItems,
            ts = os.time(),
        }
        pcall(function()
            if makefolder then
                if not (isfolder and isfolder("oc_bridge")) then pcall(makefolder, "oc_bridge") end
                if not (isfolder and isfolder(acctDir)) then pcall(makefolder, acctDir) end
            end
            writefile(telPath, HttpService:JSONEncode(payload))
        end)
    end

    task.wait(2.5)
    pcall(collectAndWrite)
    while getgenv and getgenv().__XUANTAM_PS99_TRACK_VER == TRACK_VER do
        task.wait(12.0)
        pcall(collectAndWrite)
    end
end)
"""

LUA_TABNAME = r"""-- Managed by XUANTAM REJOIN v4.8: High-Contrast Account Name Overlay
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

LUA_SCRIPTS_MAP = {
    "oneclick_headless_ram.lua": LUA_HEADLESS_RAM,
    "oneclick_console_bridge.lua": LUA_CONSOLE_BRIDGE,
    "oneclick_ps99_lb.lua": LUA_PS99_LB,
    "oneclick_ps99_track.lua": LUA_PS99_TRACK,
    "oneclick_tabname.lua": LUA_TABNAME,
}

PROTECTED_LUA_NAMES = set(LUA_SCRIPTS_MAP.keys())

# ==============================================================================
# HTTP JSON ENGINE + DISCORD EBLANS/LUARMOR AUTO RESET HWID + CLOUD WEB SYNC
# ==============================================================================
DISCORD_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _build_super_properties():
    props = {
        "os": "Windows",
        "browser": "Chrome",
        "device": "",
        "system_locale": "en-US",
        "browser_user_agent": DISCORD_USER_AGENT,
        "browser_version": "131.0.0.0",
        "os_version": "10",
        "referrer": "",
        "referring_domain": "",
        "referrer_current": "",
        "referring_domain_current": "",
        "release_channel": "stable",
        "client_build_number": 346892,
        "client_event_source": None,
    }
    return base64.b64encode(json.dumps(props, separators=(",", ":")).encode("utf-8")).decode("ascii")


_SUPER_PROPS_B64 = _build_super_properties()


def clean_discord_token(raw_token):
    tok = (raw_token or "").strip().strip('"').strip("'")
    if tok.lower().startswith("bearer "):
        tok = tok[7:].strip()
    return tok


def mask_token(tok):
    t = (tok or "").strip()
    if not t:
        return "Not Set"
    if len(t) <= 10:
        return "***" + t[-3:]
    return t[:6] + "..." + t[-4:]


def parse_discord_message_url(url):
    s = (url or "").strip()
    m = re.search(
        r"(?:discord(?:app)?\.com)/channels/(@me|\d{15,22})/(\d{15,22})/(\d{15,22})",
        s,
        re.I,
    )
    if not m:
        return None, None, None
    return m.group(1), m.group(2), m.group(3)


def _discord_headers(token, referer_url="https://discord.com/channels/@me"):
    return {
        "Authorization": clean_discord_token(token),
        "Content-Type": "application/json",
        "Accept": "*/*",
        "User-Agent": DISCORD_USER_AGENT,
        "X-Super-Properties": _SUPER_PROPS_B64,
        "X-Discord-Locale": "en-US",
        "Origin": "https://discord.com",
        "Referer": referer_url,
    }


def _curl_http_json(method, url, headers, body_str=None, timeout=12):
    curl_bin = None
    for cand in ("/data/data/com.termux/files/usr/bin/curl", "/system/bin/curl", "curl"):
        if cand == "curl" or os.path.isfile(cand):
            curl_bin = cand
            break
    if not curl_bin:
        return 0, {}, "curl not available"
    cmd = [curl_bin, "-sS", "-k", "-m", str(timeout), "-X", method, "-w", "\n%{http_code}"]
    for k, v in headers.items():
        cmd.extend(["-H", f"{k}: {v}"])
    if body_str is not None:
        cmd.extend(["--data-raw", body_str])
    cmd.append(url)
    rc, out, err = run_cmd(cmd, timeout=timeout + 3)
    if rc != 0 or "\n" not in out:
        return 0, {}, err or f"curl rc={rc}"
    raw_body, code_str = out.rsplit("\n", 1)
    try:
        status = int(code_str.strip())
    except Exception:
        status = 0
    try:
        data = json.loads(raw_body) if raw_body.strip() else {}
    except Exception:
        data = {"raw": raw_body[:200]}
    return status, data, ""


def _http_json_request(method, url, headers, payload=None, timeout=12):
    body_str = json.dumps(payload, separators=(",", ":")) if payload is not None else None
    if not HAS_WORKING_SSL:
        return _curl_http_json(method, url, headers, body_str=body_str, timeout=timeout)
    body = body_str.encode("utf-8") if body_str is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.getcode()
            raw = resp.read().decode("utf-8", errors="ignore")
            data = json.loads(raw) if raw.strip() else {}
            return status, data, ""
    except urllib.error.HTTPError as e:
        raw = ""
        try:
            raw = e.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        try:
            data = json.loads(raw) if raw.strip() else {}
        except Exception:
            data = {"raw": raw[:200]}
        return e.code, data, str(e)
    except Exception as e:
        if "ssl" in str(e).lower() or "x509" in str(e).lower() or "certificate" in str(e).lower():
            return _curl_http_json(method, url, headers, body_str=body_str, timeout=timeout)
        return 0, {}, str(e)


def _discord_http_json(method, url, token, payload=None, referer_url="https://discord.com/channels/@me", timeout=12):
    headers = _discord_headers(token, referer_url=referer_url)
    return _http_json_request(method, url, headers, payload=payload, timeout=timeout)


def validate_discord_token(token):
    tok = clean_discord_token(token)
    if not tok:
        return False, "Empty token"
    code, data, err = _discord_http_json("GET", "https://discord.com/api/v9/users/@me", tok)
    if code == 200 and isinstance(data, dict) and data.get("id"):
        uname = data.get("username", "unknown")
        uid = data.get("id", "")
        return True, f"{uname} (ID: {uid})"
    msg = data.get("message", err) if isinstance(data, dict) else err
    return False, f"HTTP {code}: {msg}"


def find_reset_hwid_button(message_obj):
    if not isinstance(message_obj, dict):
        return None, None
    fallback_btn = None
    for row in message_obj.get("components", []) or []:
        for comp in row.get("components", []) or []:
            if comp.get("type") != 2:
                continue
            cid = comp.get("custom_id")
            if not cid:
                continue
            lbl = str(comp.get("label") or "").strip()
            low_lbl = lbl.lower()
            low_cid = str(cid).lower()
            if (
                "reset hwid" in low_lbl
                or "reset_hwid" in low_cid
                or "resethwid" in low_cid
                or "eblans" in low_lbl
            ):
                return cid, lbl or "Reset HWID"
            if fallback_btn is None and ("hwid" in low_lbl or "hwid" in low_cid or "reset" in low_lbl):
                fallback_btn = (cid, lbl or "HWID")
    return fallback_btn if fallback_btn else (None, None)


def trigger_discord_hwid_reset(token, message_url):
    tok = clean_discord_token(token)
    if not tok:
        return False, "Discord token not set (configure in Menu 15 or Web Panel)."

    guild_id, channel_id, message_id = parse_discord_message_url(message_url)
    if not channel_id or not message_id:
        return False, f"Invalid Discord message URL: {message_url}"

    referer = f"https://discord.com/channels/{guild_id}/{channel_id}"
    fetch_url = f"https://discord.com/api/v9/channels/{channel_id}/messages?around={message_id}&limit=5"
    code, msgs, err = _discord_http_json("GET", fetch_url, tok, referer_url=referer)
    if code != 200 or not isinstance(msgs, list):
        detail = msgs.get("message", err) if isinstance(msgs, dict) else err
        return False, f"Fetch message failed (HTTP {code}: {detail})"

    target_msg = None
    for m in msgs:
        if isinstance(m, dict) and str(m.get("id")) == str(message_id):
            target_msg = m
            break
    if not target_msg:
        return False, f"Message {message_id} not found in channel {channel_id}."

    app_id = str(
        target_msg.get("application_id")
        or (target_msg.get("author") or {}).get("id")
        or ""
    )
    if not app_id:
        return False, "Could not resolve application_id from target message."

    custom_id, btn_label = find_reset_hwid_button(target_msg)
    if not custom_id:
        return False, f"No 'Reset HWID' button found on message {message_id}."

    nonce = str(((int(time.time() * 1000) - 1420070400000) << 22) | random.randint(0, 0x3FFFFF))
    payload = {
        "type": 3,
        "nonce": nonce,
        "guild_id": None if guild_id == "@me" else str(guild_id),
        "channel_id": str(channel_id),
        "message_flags": int(target_msg.get("flags", 0)),
        "message_id": str(message_id),
        "application_id": app_id,
        "session_id": uuid.uuid4().hex,
        "data": {
            "component_type": 2,
            "custom_id": custom_id,
        },
    }
    post_code, post_data, post_err = _discord_http_json(
        "POST",
        "https://discord.com/api/v9/interactions",
        tok,
        payload=payload,
        referer_url=referer,
    )
    if post_code in (200, 204):
        return True, f"Clicked '{btn_label}' OK (HTTP {post_code})"
    if post_code == 429 and isinstance(post_data, dict):
        wait_s = post_data.get("retry_after", "?")
        return False, f"Discord rate-limited (429), retry after {wait_s}s"
    detail = post_data.get("message", post_err) if isinstance(post_data, dict) else post_err
    return False, f"Interaction failed (HTTP {post_code}: {detail})"


class HwidResetWorker:
    """Queued background worker: guarantees Reset HWID fires on every tab crash & rejoin."""

    def __init__(self, cfg, log_cb):
        self.cfg = cfg
        self.log_cb = log_cb
        self._lock = threading.Lock()
        self._queue = []
        self._last_attempt_at = 0.0
        self._last_reason_ts = {}
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def request_reset(self, reason, bypass_cooldown=False, min_dedup_sec=5.0):
        tok = clean_discord_token(self.cfg.get("discord_token", ""))
        if not tok:
            return
        if not bypass_cooldown and not self.cfg.get("auto_reset_hwid", True):
            return
        now = time.time()
        with self._lock:
            last_same = self._last_reason_ts.get(reason, 0.0)
            if not bypass_cooldown and (now - last_same) < min_dedup_sec:
                return
            self._last_reason_ts[reason] = now
            if len(self._queue) < 12:
                self._queue.append((reason, bool(bypass_cooldown)))
            if bypass_cooldown:
                self._last_attempt_at = 0.0

    def stop(self):
        self._running = False

    def _loop(self):
        while self._running:
            item = None
            now = time.time()
            cooldown = max(4, int(self.cfg.get("hwid_reset_cooldown_sec", 8)))
            with self._lock:
                if self._queue:
                    _, is_urgent = self._queue[0]
                    if is_urgent or (now - self._last_attempt_at) >= cooldown:
                        item = self._queue.pop(0)
                        self._last_attempt_at = now
            if item:
                reason, _ = item
                ok, msg = trigger_discord_hwid_reset(
                    self.cfg.get("discord_token", ""),
                    self.cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL),
                )
                prefix = "[HWID Eblans ✓]" if ok else "[HWID Eblans !]"
                self.log_cb(f"{prefix} ({reason}) {msg}")
            time.sleep(0.5)


def build_web_report_payload(cfg, pkg_map):
    pkgs = sorted(pkg_map.keys())
    hb_by_uid, _, tel_by_uid, opti_by_uid, lb_by_uid = read_all_bridge_data(pkgs)
    now = int(time.time())
    accounts_out = {}

    all_uids = set(hb_by_uid.keys()) | set(tel_by_uid.keys()) | set(opti_by_uid.keys()) | set(lb_by_uid.keys())
    for uid in all_uids:
        hb = dict(hb_by_uid.get(uid) or {})
        tel = dict(tel_by_uid.get(uid) or {})
        opti = dict(opti_by_uid.get(uid) or {})
        lb = dict(lb_by_uid.get(uid) or {})

        latest_ts = max(
            int(hb.get("ts", 0)),
            int(tel.get("ts", 0)),
            int(opti.get("ts", 0)),
            int(lb.get("ts", 0)),
        )
        if latest_ts > 0 and (now - latest_ts) <= 300:
            if lb:
                tel["lb_board"] = lb.get("board") or tel.get("lb_board", "None")
                tel["lb_rank"] = int(lb.get("rank") or tel.get("lb_rank") or 0)
                tel["lb_score"] = int(lb.get("score") or tel.get("lb_score") or 0)
                tel["lb_rank_delta"] = int(lb.get("rank_delta") or tel.get("lb_rank_delta") or 0)
                tel["lb_score_delta"] = int(lb.get("score_delta") or tel.get("lb_score_delta") or 0)
                tel["leaderboard"] = lb
                if not tel.get("username") and lb.get("username"):
                    tel["username"] = lb["username"]
                if not tel.get("user_id"):
                    tel["user_id"] = str(uid)
            accounts_out[str(uid)] = {
                "heartbeat": hb,
                "telemetry": tel,
                "opti_state": opti,
                "leaderboard": lb,
            }

    return {
        "device_name": (cfg.get("web_device_name") or "Redfinger-1").strip(),
        "accounts": accounts_out,
    }


def push_web_sync_once(cfg, pkg_map):
    base_url = (cfg.get("web_panel_url") or DEFAULT_WEB_PANEL_URL).strip().rstrip("/")
    api_key = (cfg.get("web_api_key") or "").strip()
    if not base_url or not api_key:
        return False, "Chưa nhập Web API Key (vào Menu 16 để dán key)", {}

    dev_name = (cfg.get("web_device_name") or "Redfinger-1").strip()
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-API-Key": api_key,
        "X-Device-Name": dev_name,
        "User-Agent": "XuantamRejoin/4.8",
    }

    sync_url = f"{base_url}/api/client/sync?device_name={urllib.request.quote(dev_name)}"
    code_s, data_s, err_s = _http_json_request("GET", sync_url, headers, timeout=10)
    if code_s != 200 or not isinstance(data_s, dict) or not data_s.get("ok"):
        msg = data_s.get("error", err_s) if isinstance(data_s, dict) else err_s
        return False, f"Sync HTTP {code_s}: {msg}", {}

    report_payload = build_web_report_payload(cfg, pkg_map)
    pushed_cnt = len(report_payload["accounts"])
    if pushed_cnt > 0:
        code_r, data_r, err_r = _http_json_request(
            "POST", f"{base_url}/api/client/report", headers, payload=report_payload, timeout=10
        )
        if code_r != 200 or not (isinstance(data_r, dict) and data_r.get("ok")):
            msg_r = data_r.get("error", err_r) if isinstance(data_r, dict) else err_r
            return False, f"Report HTTP {code_r}: {msg_r}", data_s

    return True, f"OK ({pushed_cnt} acc online)", data_s


def _dispatch_remote_lua_cmds(pending_cmds, known_pkgs=None, target_user_id=""):
    if not isinstance(pending_cmds, dict) or not pending_cmds:
        return 0
    done_list = load_json(DONE_CMDS_PATH, [])
    if not isinstance(done_list, list):
        done_list = []

    t_uid = str(target_user_id or "").strip()
    dispatched = 0
    bridge_roots = _get_bridge_roots(known_pkgs)
    for cmd_id, cmd_obj in pending_cmds.items():
        if cmd_id in done_list or not isinstance(cmd_obj, dict):
            continue
        cmd_target_uid = str(cmd_obj.get("target_user_id") or cmd_obj.get("user_id") or t_uid).strip()
        wrote_any = False
        for root in bridge_roots:
            if not os.path.isdir(root):
                continue
            for sub in os.listdir(root):
                if cmd_target_uid and cmd_target_uid not in ("all", "0") and str(sub) != cmd_target_uid:
                    continue
                acct_dir = os.path.join(root, sub)
                if os.path.isdir(acct_dir):
                    try:
                        with open(os.path.join(acct_dir, "pending_cmd.json"), "w", encoding="utf-8") as f:
                            json.dump(cmd_obj, f)
                        wrote_any = True
                    except Exception:
                        pass
        if wrote_any:
            done_list.append(cmd_id)
            dispatched += 1

    if dispatched > 0:
        atomic_write_json(DONE_CMDS_PATH, done_list[-60:])
    return dispatched


class WebPanelSyncWorker:
    """Background cloud sync & remote command executor for Xuantam Cloud Panel."""

    def __init__(self, cfg, pkg_map, state, log_cb, hwid_worker, remote_rejoin_flag):
        self.cfg = cfg
        self.pkg_map = pkg_map
        self.state = state
        self.log_cb = log_cb
        self.hwid_worker = hwid_worker
        self.remote_rejoin_flag = remote_rejoin_flag
        self._running = True
        self._first_sync = True
        self._last_err_logged = 0.0
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def _matches_web_target(self, remote_cfg):
        """Checks 'Mục tiêu nhận lệnh (Rejoin / AutoExe / Lua)' from Web Panel."""
        t_dev = str(
            remote_cfg.get("target_device")
            or remote_cfg.get("device_target")
            or ""
        ).strip()
        t_user = str(
            remote_cfg.get("target_user")
            or remote_cfg.get("target_account")
            or remote_cfg.get("target_uid")
            or ""
        ).strip()
        t_raw = str(remote_cfg.get("target") or "").strip()

        my_dev = (self.cfg.get("web_device_name") or "Redfinger-1").strip().lower()
        if t_dev and t_dev.lower() not in ("all", "*", "toàn bộ", "toàn bộ máy & tài khoản"):
            if t_dev.lower() != my_dev:
                return False, ""

        if t_raw and t_raw.lower() not in ("all", "*", "toàn bộ", "toàn bộ máy & tài khoản"):
            if t_raw.startswith("device:"):
                if t_raw.split(":", 1)[1].strip().lower() != my_dev:
                    return False, ""
            elif t_raw.startswith("user:") or t_raw.startswith("uid:"):
                t_user = t_raw.split(":", 1)[1].strip()
            else:
                matched_acc = any(
                    t_raw.lower() in (
                        str(info.get("username", "")).lower(),
                        str(info.get("user_id", "")).lower(),
                        p.lower(),
                    )
                    for p, info in self.pkg_map.items()
                )
                if t_raw.lower() != my_dev and not matched_acc:
                    return False, ""
                if matched_acc and t_raw.lower() != my_dev:
                    t_user = t_raw

        if t_user and t_user.lower() not in ("all", "*", "toàn bộ"):
            has_user = any(
                t_user.lower() in (
                    str(info.get("username", "")).lower(),
                    str(info.get("user_id", "")).lower(),
                    p.lower(),
                )
                for p, info in self.pkg_map.items()
            )
            if not has_user:
                return False, ""
            return True, t_user

        return True, ""

    def _apply_remote_config(self, remote_cfg):
        if not isinstance(remote_cfg, dict) or not remote_cfg:
            return
        cfg = self.cfg
        cfg_changed = False
        is_targeted, target_acc = self._matches_web_target(remote_cfg)

        # 0. Sync Discord Token & Reset HWID Message Link from Web Panel
        web_tok = clean_discord_token(
            remote_cfg.get("discord_token") or remote_cfg.get("discord_user_token") or ""
        )
        if web_tok and web_tok != clean_discord_token(cfg.get("discord_token", "")):
            cfg["discord_token"] = web_tok
            cfg["auto_reset_hwid"] = True
            cfg_changed = True
            self.log_cb("[Web] Synced Discord User Token & enabled Auto Reset HWID Eblans.")

        web_hwid_url = (
            remote_cfg.get("discord_hwid_url")
            or remote_cfg.get("hwid_message_url")
            or remote_cfg.get("reset_hwid_url")
            or ""
        ).strip()
        if web_hwid_url and web_hwid_url != (cfg.get("discord_hwid_url") or ""):
            _, c_id, m_id = parse_discord_message_url(web_hwid_url)
            if c_id and m_id:
                cfg["discord_hwid_url"] = web_hwid_url
                cfg_changed = True
                self.log_cb("[Web] Updated Discord HWID Reset message link.")

        # 1. Server VIP Link
        svv = (remote_cfg.get("svv_link") or "").strip()
        prev_svv = cfg.get("last_web_svv_link", "__INIT__")
        if svv != prev_svv:
            cfg["last_web_svv_link"] = svv
            cfg_changed = True
            if svv and is_targeted:
                pid, uri, lbl = parse_server_target(svv, cfg.get("default_place_id", PS99_PLACE_ID))
                if uri != cfg.get("active_launch_uri"):
                    cfg["active_launch_uri"] = uri
                    cfg["active_label"] = lbl
                    for p in list(self.pkg_map.keys()):
                        self.pkg_map[p]["place_id"] = pid
                        self.pkg_map[p]["launch_uri"] = uri
                        self.pkg_map[p]["label"] = lbl
                    atomic_write_json(PACKAGES_PATH, self.pkg_map)
                    self.log_cb(f"[Web] Updated Server Link -> {lbl}")

        # 2. AutoExe Script
        r_hash = (remote_cfg.get("script_hash") or "").strip()
        web_lua = (remote_cfg.get("autoexe_script") or remote_cfg.get("lua_script") or "").strip()
        if r_hash and r_hash != (cfg.get("last_web_script_hash") or ""):
            cfg["last_web_script_hash"] = r_hash
            cfg_changed = True
            if is_targeted:
                cfg["web_custom_lua"] = web_lua
                d_cnt, _, _ = verify_and_repair_autoexecute(
                    list(self.pkg_map.keys()),
                    force_rewrite=True,
                    web_custom_lua=web_lua,
                    force_clean_custom=True
                )
                self.log_cb(f"[Web] Cleaned old AutoExe & pushed new script ({r_hash[:8]}) -> {d_cnt} dir(s)!")

        # 3. Remote Rejoin Target / All
        r_rejoin = int(remote_cfg.get("rejoin_nonce") or remote_cfg.get("rejoin_cmd_id") or 0)
        prev_rejoin = int(cfg.get("last_web_rejoin_cmd", 0))
        if r_rejoin > prev_rejoin:
            cfg["last_web_rejoin_cmd"] = r_rejoin
            cfg_changed = True
            if not self._first_sync and is_targeted:
                self.remote_rejoin_flag[0] = target_acc if target_acc else "__ALL__"
                self.log_cb(f"[Web] Received remote REJOIN command ({target_acc or 'ALL'}) from dashboard!")

        # 4. Remote HWID Reset
        r_hwid = int(remote_cfg.get("hwid_reset_nonce") or remote_cfg.get("reset_hwid_cmd_id") or 0)
        prev_hwid = int(cfg.get("last_web_hwid_cmd", 0))
        if r_hwid > prev_hwid:
            cfg["last_web_hwid_cmd"] = r_hwid
            cfg_changed = True
            if not self._first_sync and is_targeted:
                self.log_cb("[Web] Received remote RESET HWID command from dashboard!")
                self.hwid_worker.request_reset("Web Panel Remote Trigger", bypass_cooldown=True)

        # 5. Remote Lua Commands (Console Bridge)
        if is_targeted:
            sent_cmds = _dispatch_remote_lua_cmds(
                remote_cfg.get("pending_cmds"),
                list(self.pkg_map.keys()),
                target_user_id=target_acc,
            )
            if sent_cmds > 0:
                self.log_cb(f"[Web] Sent {sent_cmds} remote Lua command(s) to running tabs!")

        if cfg_changed:
            atomic_write_json(CONFIG_PATH, cfg)

    def _loop(self):
        while self._running:
            interval = max(6, int(self.cfg.get("web_sync_interval_sec", 10)))
            if (self.cfg.get("web_api_key") or "").strip():
                ok, msg, remote_cfg = push_web_sync_once(self.cfg, self.pkg_map)
                if ok:
                    if self._first_sync:
                        self.log_cb(f"[Web] Connected to Xuantam Cloud Panel ({msg}).")
                    self._apply_remote_config(remote_cfg)
                    self._first_sync = False
                else:
                    now = time.time()
                    if (now - self._last_err_logged) > 60:
                        self._last_err_logged = now
                        self.log_cb(f"[Web !] Sync failed: {msg}")
            for _ in range(interval * 2):
                if not self._running:
                    break
                time.sleep(0.5)


# ==============================================================================
# ULTRA-LIGHTWEIGHT SYSTEM MONITOR (/proc DIRECT READ -> ~0.13% CPU)
# ==============================================================================
class SystemMonitor:
    def __init__(self):
        self._prev_proc_ticks = None
        self._prev_sys_ticks = None
        self._ncpu = max(1, os.cpu_count() or 1)
        self._last_cpu = 0.13
        self._last_ram = 1.2
        self.sys_ram_pct = 50.0

    def get_cpu_ram(self):
        try:
            with open("/proc/self/stat", "r") as f:
                s_line = f.read()
            after_comm = s_line.rsplit(")", 1)[1].split()
            proc_ticks = float(after_comm[11]) + float(after_comm[12])

            with open("/proc/stat", "r") as f:
                c_line = f.readline()
            if c_line.startswith("cpu "):
                sys_ticks = sum(float(x) for x in c_line.split()[1:8])
                if self._prev_proc_ticks is not None and self._prev_sys_ticks is not None:
                    d_proc = proc_ticks - self._prev_proc_ticks
                    d_sys = sys_ticks - self._prev_sys_ticks
                    if d_sys > 0:
                        per_core = d_sys / float(self._ncpu)
                        usage = max(0.01, min(100.0, (d_proc / max(1.0, per_core)) * 100.0))
                        self._last_cpu = round(usage, 2)
                self._prev_proc_ticks = proc_ticks
                self._prev_sys_ticks = sys_ticks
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
# ATOMIC FILE, ROOT OOM SHIELD & SYSTEM HELPERS
# ==============================================================================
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
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
        if isinstance(default, dict) and isinstance(data, dict):
            merged = dict(default)
            merged.update(data)
            return merged
        return data
    except Exception:
        return default


class _CRLFStreamWrapper:
    def __init__(self, stream):
        self._stream = stream

    def write(self, data):
        if not data:
            return 0
        if isinstance(data, str) and "\n" in data:
            data = data.replace("\r\n", "\n").replace("\n", "\r\n")
        return self._stream.write(data)

    def flush(self):
        return self._stream.flush()

    def isatty(self):
        return getattr(self._stream, "isatty", lambda: False)()

    def fileno(self):
        return self._stream.fileno()

    def __getattr__(self, name):
        return getattr(self._stream, name)


def restore_tty_mode():
    if termios is None:
        return
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            if not getattr(stream, "isatty", lambda: False)():
                continue
            fd = stream.fileno()
            attrs = termios.tcgetattr(fd)
            attrs[1] |= (termios.OPOST | termios.ONLCR)
            attrs[3] |= (termios.ICANON | termios.ECHO | termios.ISIG)
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
        except Exception:
            pass


def install_tty_guard():
    restore_tty_mode()
    try:
        if getattr(sys.stdout, "isatty", lambda: False)() and not isinstance(sys.stdout, _CRLFStreamWrapper):
            sys.stdout = _CRLFStreamWrapper(sys.stdout)
        if getattr(sys.stderr, "isatty", lambda: False)() and not isinstance(sys.stderr, _CRLFStreamWrapper):
            sys.stderr = _CRLFStreamWrapper(sys.stderr)
    except Exception:
        pass


def get_term_cols(default=56):
    try:
        cols = shutil.get_terminal_size((default, 24)).columns
        return max(44, cols)
    except Exception:
        return default


def run_cmd(cmd, timeout=10):
    try:
        res = subprocess.run(
            cmd,
            shell=isinstance(cmd, str),
            stdin=subprocess.DEVNULL,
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


def protect_termux_from_oom():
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

    try:
        with open("/sys/power/wake_lock", "w") as f:
            f.write("xuantam_rejoin_guard")
    except Exception:
        pass


def shield_running_roblox_pids(pids_dict):
    if not is_root() or not pids_dict:
        return
    for _, pid in pids_dict.items():
        try:
            with open(f"/proc/{pid}/oom_score_adj", "w") as f:
                f.write("-300")
        except Exception:
            pass


def relieve_system_memory():
    if not is_root():
        return
    try:
        os.sync()
        with open("/proc/sys/vm/drop_caches", "w") as f:
            f.write("1")
    except Exception:
        pass


def clear_package_transient_cache(pkg):
    data_dir = get_pkg_data_dir(pkg)
    for sub in [
        "cache",
        "code_cache",
        "app_webview/Default/GPUCache",
        "app_webview/Default/Code Cache",
        "app_webview/Default/DawnCache",
    ]:
        cpath = f"{data_dir}/{sub}"
        if os.path.isdir(cpath):
            try:
                shutil.rmtree(cpath, ignore_errors=True)
            except Exception:
                pass


def clear_screen():
    restore_tty_mode()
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
# AUTOEXECUTE SELF-HEALING AUDITOR & MULTI-PATH LUA DEPLOYER (DELTA + NOKA)
# ==============================================================================
STORAGE_ROOTS = [
    "/storage/emulated/0",
    "/sdcard",
    "/data/media/0",
]

EXECUTOR_NAMES = [
    "Delta", "delta", "Noka", "noka", "NokaDelta", "Noka Delta", "NokaPremium",
    "Codex", "codex", "Fluxus", "fluxus",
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
                f"{ddir}/files/Noka/Autoexecute",
                f"{ddir}/app_delta/Autoexecute",
            ):
                for hit in glob.glob(pat):
                    _add(hit)
            for ex_sub in ("Delta", "Noka"):
                if os.path.isdir(f"{ddir}/files/{ex_sub}"):
                    _add(f"{ddir}/files/{ex_sub}/Autoexecute")
            for sroot in STORAGE_ROOTS:
                ext_pkg = f"{sroot}/Android/data/{p}/files"
                if os.path.isdir(ext_pkg):
                    for hit in glob.glob(f"{ext_pkg}/*/Autoexecute") + glob.glob(f"{ext_pkg}/*/autoexec"):
                        _add(hit)
                    for ex_sub in ("Delta", "Noka"):
                        if os.path.isdir(f"{ext_pkg}/{ex_sub}"):
                            _add(f"{ext_pkg}/{ex_sub}/Autoexecute")

    return found


def verify_and_repair_autoexecute(known_pkgs=None, force_rewrite=False, web_custom_lua=None, force_clean_custom=False):
    target_dirs = _discover_autoexecute_dirs(known_pkgs)
    dirs_checked = 0
    files_repaired = 0
    files_ok = 0

    if web_custom_lua is None:
        cfg_tmp = load_json(CONFIG_PATH, DEFAULT_CONFIG)
        web_custom_lua = cfg_tmp.get("web_custom_lua") or ""

    scripts_to_deploy = dict(LUA_SCRIPTS_MAP)
    if web_custom_lua.strip():
        scripts_to_deploy["xuantam_cloud_autoexe.lua"] = web_custom_lua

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

        for fpath in glob.glob(os.path.join(d, "*")):
            fname = os.path.basename(fpath)
            if not os.path.isfile(fpath) or fname in PROTECTED_LUA_NAMES:
                continue
            if force_clean_custom or fname in ("xuantam_headless_ram.lua", "xuantam_console_bridge.lua", "xuantam_tabname.lua", "xuantam_web_custom.lua"):
                try:
                    os.remove(fpath)
                except Exception:
                    pass
            elif not web_custom_lua.strip() and fname == "xuantam_cloud_autoexe.lua":
                try:
                    os.remove(fpath)
                except Exception:
                    pass

        for fname, content in scripts_to_deploy.items():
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

    return dirs_checked, files_repaired, files_ok


def deploy_lua_scripts(known_pkgs=None):
    _, repaired, ok = verify_and_repair_autoexecute(known_pkgs=known_pkgs, force_rewrite=True)
    return repaired + ok


def _get_bridge_roots(known_pkgs=None):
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
    return _CACHED_BRIDGE_ROOTS


def _read_json_file_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def read_all_bridge_data(known_pkgs=None):
    roots = _get_bridge_roots(known_pkgs)
    hb_by_uid = {}
    hb_by_user = {}
    tel_by_uid = {}
    opti_by_uid = {}
    lb_by_uid = {}

    for root in roots:
        if not os.path.isdir(root):
            continue
        try:
            for sub in os.listdir(root):
                acct_dir = os.path.join(root, sub)
                if not os.path.isdir(acct_dir):
                    continue

                hb = _read_json_file_safe(os.path.join(acct_dir, "heartbeat.json"))
                if hb:
                    uid = str(hb.get("user_id") or sub)
                    uname = str(hb.get("username") or "").lower()
                    ts = int(hb.get("ts", 0))
                    prev = hb_by_uid.get(uid)
                    if not prev or ts >= int(prev.get("ts", 0)):
                        hb_by_uid[uid] = hb
                    if uname:
                        prev_u = hb_by_user.get(uname)
                        if not prev_u or ts >= int(prev_u.get("ts", 0)):
                            hb_by_user[uname] = hb

                tel = _read_json_file_safe(os.path.join(acct_dir, "telemetry.json"))
                if tel:
                    uid = str(tel.get("user_id") or sub)
                    ts = int(tel.get("ts", 0))
                    prev_t = tel_by_uid.get(uid)
                    if not prev_t or ts >= int(prev_t.get("ts", 0)):
                        tel_by_uid[uid] = tel

                opti = _read_json_file_safe(os.path.join(acct_dir, "opti_state.json"))
                if opti:
                    uid = str(opti.get("user_id") or sub)
                    ts = int(opti.get("ts", 0))
                    prev_o = opti_by_uid.get(uid)
                    if not prev_o or ts >= int(prev_o.get("ts", 0)):
                        opti_by_uid[uid] = opti

                lb = _read_json_file_safe(os.path.join(acct_dir, "leaderboard.json"))
                if lb:
                    uid = str(lb.get("user_id") or sub)
                    ts = int(lb.get("ts", 0))
                    prev_l = lb_by_uid.get(uid)
                    if not prev_l or ts >= int(prev_l.get("ts", 0)):
                        lb_by_uid[uid] = lb
        except Exception:
            continue

    return hb_by_uid, hb_by_user, tel_by_uid, opti_by_uid, lb_by_uid


def read_all_heartbeats(known_pkgs=None):
    hb_by_uid, hb_by_user, _, _, _ = read_all_bridge_data(known_pkgs)
    return hb_by_uid, hb_by_user


# ==============================================================================
# ANDROID PACKAGE, PROCESS, COOKIE & ACCOUNT HELPERS (NOKA PREMIUM + CLONES)
# ==============================================================================
KNOWN_EXECUTOR_CLONE_HINTS = (
    "roblox", "rblx", "robiox", "delta", "codex", "fluxus", "arceus",
    "krnl", "hydrogen", "vegax", "trigon", "evon", "cryptic", "ronix",
    "alysse", "appleware", "xuantam"
)

SYSTEM_PKG_PREFIXES = (
    "com.android.", "com.google.", "android", "com.redfinger.",
    "com.termux", "com.qualcomm.", "com.sec.", "com.miui.",
    "com.huawei.", "com.oppo.", "com.vivo.", "org.lineageos.",
    "com.mediatek.", "com.samsung.", "com.osp.", "com.wssyncmldm",
    "com.facebook.", "com.whatsapp", "com.instagram.", "org.chromium.",
    "com.opera.", "com.UCMobile", "com.vng.", "com.zing.", "com.garena."
)

_ROBLOX_MANIFEST_SIGS = (
    b"com.roblox.client",
    b"ActivityProtocolLaunch",
    "com.roblox.client".encode("utf-16le"),
    "ActivityProtocolLaunch".encode("utf-16le"),
)

_ENGINE_SO_HINTS = (
    "libroblox.so",
    "libdelta",
    "libcodex",
    "libfluxus",
    "libarceus",
    "libhydrogen",
    "libronix",
    "libcryptic",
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


def _read_packages_xml_codepaths():
    mapping = {}
    xml_path = "/data/system/packages.xml"
    if not os.path.isfile(xml_path):
        return mapping
    try:
        with open(xml_path, "rb") as f:
            head = f.read(16)
            if head.startswith(b"ABX"):
                return mapping
            f.seek(0)
            txt = f.read().decode("utf-8", errors="ignore")
        for m in re.finditer(r'<package\b([^>]+)>', txt):
            attrs = m.group(1)
            mn = re.search(r'\bname="([^"]+)"', attrs)
            mc = re.search(r'\bcodePath="([^"]+)"', attrs)
            if mn and mc:
                mapping[mn.group(1)] = mc.group(1)
    except Exception:
        pass
    return mapping


def _index_data_app_dirs():
    idx = {}
    for pattern in ("/data/app/*", "/data/app/*/*"):
        for d in glob.glob(pattern):
            if not os.path.isdir(d):
                continue
            bname = os.path.basename(d)
            if bname.startswith("~~") or bname.startswith("vmdl"):
                continue
            pkg_part = bname.split("-", 1)[0].strip()
            if "." in pkg_part and pkg_part not in idx:
                idx[pkg_part] = d
    return idx


_APK_ENGINE_CACHE = {}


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
        for lib_hit in glob.glob(os.path.join(d, "lib", "*", "*.so")):
            low_so = os.path.basename(lib_hit).lower()
            if any(h in low_so for h in _ENGINE_SO_HINTS):
                return True
        for zf in sorted(glob.glob(os.path.join(d, "*.apk"))):
            if zf not in apk_files:
                apk_files.append(zf)

    for zpath in apk_files[:4]:
        try:
            st_m = os.path.getmtime(zpath)
            cached = _APK_ENGINE_CACHE.get(zpath)
            if cached and cached[0] == st_m:
                if cached[1]:
                    return True
                continue
        except Exception:
            st_m = None
        matched_zip = False
        try:
            with zipfile.ZipFile(zpath, "r") as zf:
                names = zf.namelist()
                for entry in names:
                    low_e = entry.lower()
                    if any(h in low_e for h in _ENGINE_SO_HINTS):
                        return True
                    if (
                        entry.startswith("assets/ExtraContent/")
                        or entry.startswith("assets/PlatformContent/")
                        or entry.startswith("assets/content/fonts/")
                    ):
                        return True
                if "AndroidManifest.xml" in names:
                    try:
                        with zf.open("AndroidManifest.xml") as mf:
                            manifest_bytes = mf.read(131072)
                        if any(sig in manifest_bytes for sig in _ROBLOX_MANIFEST_SIGS):
                            matched_zip = True
                    except Exception:
                        pass
        except Exception:
            continue
        if st_m is not None:
            _APK_ENGINE_CACHE[zpath] = (st_m, matched_zip)
        if matched_zip:
            return True
    return False


def _is_roblox_clone_pkg(pkg, apk_path="", app_dir_index=None):
    low = pkg.lower()
    if low.startswith(SYSTEM_PKG_PREFIXES):
        return False
    if any(k in low for k in KNOWN_EXECUTOR_CLONE_HINTS):
        return True

    data_dir = get_pkg_data_dir(pkg)
    for lib_hit in glob.glob(f"{data_dir}/lib/*/*.so"):
        if any(h in os.path.basename(lib_hit).lower() for h in _ENGINE_SO_HINTS):
            return True

    if os.path.isfile(f"{data_dir}/shared_prefs/com.roblox.client_preferences.xml") or os.path.isdir(f"{data_dir}/files/rbx"):
        return True

    if apk_path and _apk_has_roblox_engine(apk_path):
        return True

    if app_dir_index and pkg in app_dir_index:
        if _apk_has_roblox_engine(app_dir_index[pkg]):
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
    if os.path.isdir(get_pkg_data_dir(pkg)):
        return True
    pkg_list_file = "/data/system/packages.list"
    if os.path.isfile(pkg_list_file):
        try:
            with open(pkg_list_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith(pkg + " "):
                        return True
        except Exception:
            pass
    for cmd in (
        ["/system/bin/pm", "path", pkg],
        ["su", "2000", "-c", f"pm path {pkg}"],
    ):
        rc, out, _ = run_cmd(cmd, timeout=5)
        if rc == 0 and "package:" in out:
            return True
    return False


def get_installed_roblox_packages():
    ensure_system_path()
    pkgs = set()
    pkg_apk_map = _read_packages_xml_codepaths()
    app_dir_index = _index_data_app_dirs()
    for k, v in app_dir_index.items():
        pkg_apk_map.setdefault(k, v)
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
                        apk_guess = pkg_apk_map.get(p_name, "")
                        for tok in parts[4:]:
                            if tok.startswith("/data/app/") or tok.endswith(".apk"):
                                apk_guess = tok
                                break
                        if p_name and apk_guess:
                            pkg_apk_map[p_name] = apk_guess
                        if d_path and os.path.isdir(d_path):
                            if _is_roblox_clone_pkg(p_name, apk_guess, app_dir_index):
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
                    if has_pkg_list and registered_pkgs and entry not in registered_pkgs:
                        continue
                    if entry not in pkgs and _is_roblox_clone_pkg(entry, pkg_apk_map.get(entry, ""), app_dir_index):
                        pkgs.add(entry)
        except Exception:
            pass

    if not pkgs:
        pm_cmds = [
            ["/system/bin/pm", "list", "packages", "-f"],
            ["su", "2000", "-c", "pm list packages -f"],
            ["pm", "list", "packages", "-f"],
            ["/system/bin/cmd", "package", "list", "packages", "-f"],
            ["/system/bin/pm", "list", "packages", "--user", "all", "-f"],
            ["su", "2000", "-c", "pm list packages --user all -f"],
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
                    if pkg_name and pkg_name not in pkgs and _is_roblox_clone_pkg(pkg_name, apk_path, app_dir_index):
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


def get_running_pids(known_pkgs=None):
    running = {}
    known_set = set(known_pkgs) if known_pkgs else set()
    try:
        for pid_str in os.listdir("/proc"):
            if not pid_str.isdigit():
                continue
            try:
                with open(f"/proc/{pid_str}/cmdline", "rb") as f:
                    raw = f.read().replace(b"\x00", b"").decode("utf-8", errors="ignore").strip()
                if not raw:
                    continue
                base_pkg = raw.split(":")[0]
                low = base_pkg.lower()
                if base_pkg in known_set or any(k in low for k in ("roblox", "rblx", "robiox", "xuantam")):
                    if ":" not in raw:
                        running[base_pkg] = int(pid_str)
                    elif base_pkg not in running:
                        running[base_pkg] = int(pid_str)
            except Exception:
                continue
    except Exception:
        pass
    return running


def _wait_for_pkg_pid(pkg, timeout_sec=8.0):
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if pkg in get_running_pids([pkg]):
            return True
        time.sleep(0.5)
    return pkg in get_running_pids([pkg])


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
                m_id = re.search(r'(?:UserId|userId|user_id)["\'>:=\s]+(\d{5,15})', txt)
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
    try:
        st = os.stat(get_pkg_data_dir(pkg))
        return st.st_uid, st.st_gid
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
    if not s:
        return default_place_id, f"roblox://placeId={default_place_id}", f"Pet Sim 99 ({default_place_id})"

    if s.isdigit():
        return s, f"roblox://placeId={s}", f"PlaceID ({s})"

    m_place = re.search(r'/games/(\d+)', s) or re.search(r'placeId=(\d+)', s, re.I)
    place_id = m_place.group(1) if m_place else default_place_id

    m_code = re.search(r'(?:privateServerLinkCode|linkCode)=([A-Za-z0-9_-]+)', s, re.I)
    if m_code:
        code = m_code.group(1)
        return place_id, f"roblox://placeId={place_id}&linkCode={code}", f"VIP ({place_id})"

    if "roblox.com/share" in s:
        return place_id, s, "Share Server Link"

    if s.startswith("roblox://"):
        return place_id, s, s[:28]

    return default_place_id, f"roblox://placeId={default_place_id}", f"Pet Sim 99 ({default_place_id})"


_CACHED_HW_MODEL = None


def _read_build_prop_model():
    global _CACHED_HW_MODEL
    if _CACHED_HW_MODEL:
        return _CACHED_HW_MODEL
    brand, model = "", ""
    for bp in ("/system/build.prop", "/vendor/build.prop", "/product/build.prop"):
        if not os.path.isfile(bp):
            continue
        try:
            with open(bp, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if not model and line.startswith("ro.product.model="):
                        model = line.split("=", 1)[1].strip()
                    elif not brand and line.startswith("ro.product.manufacturer="):
                        brand = line.split("=", 1)[1].strip()
                    elif not model and line.startswith("ro.product.vendor.model="):
                        model = line.split("=", 1)[1].strip()
                    elif not brand and line.startswith("ro.product.vendor.manufacturer="):
                        brand = line.split("=", 1)[1].strip()
            if brand and model:
                break
        except Exception:
            continue
    if not model:
        _, model, _ = run_cmd(["getprop", "ro.product.model"], timeout=2)
    if not brand:
        _, brand, _ = run_cmd(["getprop", "ro.product.manufacturer"], timeout=2)
    _CACHED_HW_MODEL = f"{brand} {model}".strip() if (brand or model) else "Android Device"
    return _CACHED_HW_MODEL


def get_device_hw_info():
    dev_name = _read_build_prop_model()
    aid = ""
    for xml_sec in ["/data/system/users/0/settings_secure.xml"] + sorted(glob.glob("/data/system/users/*/settings_secure.xml")):
        if not os.path.isfile(xml_sec):
            continue
        try:
            with open(xml_sec, "rb") as f:
                raw = f.read(131072)
            txt = raw.decode("utf-8", errors="ignore")
            m = re.search(r'name="android_id"[^>]*value="([0-9a-fA-F]{8,32})"', txt)
            if not m:
                m = re.search(r'android_id[^0-9a-fA-F]{1,24}([0-9a-fA-F]{16})', txt)
            if m:
                aid = m.group(1)
                break
        except Exception:
            continue
    if not aid:
        _, out_aid, _ = run_cmd(["settings", "get", "secure", "android_id"], timeout=2)
        if out_aid and out_aid != "null":
            aid = out_aid.strip()
    return dev_name, (aid or "Unknown").strip()


def _resolve_launcher_component(pkg, user_id="0"):
    cmd_bin = "/system/bin/cmd" if os.path.exists("/system/bin/cmd") else "cmd"
    rc, out, _ = run_cmd([cmd_bin, "package", "resolve-activity", "--brief", "--user", user_id, pkg], timeout=6)
    if rc == 0 and out:
        for line in reversed(out.splitlines()):
            line = line.strip()
            if "/" in line and not line.startswith("priority"):
                return line
    return ""


def launch_roblox_package(pkg, launch_uri, bypass=False, change_face_id=False, noka_auth_wait=4.0):
    ensure_system_path()
    if not is_package_actually_installed(pkg):
        return False

    if pkg in get_running_pids([pkg]):
        return True

    user_id = get_pkg_user_id(pkg)

    if change_face_id:
        new_aid = "".join(random.choices("0123456789abcdef", k=16))
        run_cmd(["settings", "put", "secure", "android_id", new_aid], timeout=5)

    if bypass:
        clear_package_transient_cache(pkg)

    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    deeplink_cmd = [
        am_bin, "start",
        "--user", user_id,
        "-p", pkg,
        "-a", "android.intent.action.VIEW",
        "-d", launch_uri,
        "-f", "0x20000000"
    ]

    comp = _resolve_launcher_component(pkg, user_id)
    launched_main = False
    if comp:
        rc_m, out_m, err_m = run_cmd(
            [am_bin, "start", "--user", user_id, "-n", comp, "-a", "android.intent.action.MAIN",
             "-c", "android.intent.category.LAUNCHER", "-f", "0x10000000"],
            timeout=10
        )
        comb_m = (out_m + " " + err_m).lower()
        if rc_m == 0 and "error:" not in comb_m and "does not exist" not in comb_m:
            launched_main = _wait_for_pkg_pid(pkg, timeout_sec=8.0)

    if not launched_main and pkg not in get_running_pids([pkg]):
        monkey_bin = "/system/bin/monkey" if os.path.exists("/system/bin/monkey") else "monkey"
        run_cmd([monkey_bin, "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], timeout=8)
        launched_main = _wait_for_pkg_pid(pkg, timeout_sec=6.0)

    if launched_main or pkg in get_running_pids([pkg]):
        time.sleep(max(1.5, float(noka_auth_wait)))
        run_cmd(deeplink_cmd, timeout=10)
        return True

    cmd1 = [
        am_bin, "start",
        "--user", user_id,
        "-p", pkg,
        "-a", "android.intent.action.VIEW",
        "-d", launch_uri,
        "-f", "0x10000000"
    ]
    rc, out, err = run_cmd(cmd1, timeout=10)
    combined = (out + " " + err).lower()
    if rc == 0 and "error:" not in combined and "unable to resolve" not in combined:
        if _wait_for_pkg_pid(pkg, timeout_sec=8.0):
            return True

    return pkg in get_running_pids([pkg])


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
def print_header(cfg, cpu_pct=None, ram_pct=None):
    cols = get_term_cols()
    if cols >= 68:
        print(ASCII_BANNER)
    else:
        w_box = max(36, cols - 2)
        title = "⚡ XUANTAM REJOIN v4.8 ⚡"
        print(f"{C_BOLD}{C_BLUE}╔{'═'*w_box}╗{C_RESET}")
        print(f"{C_BOLD}{C_BLUE}║{C_CYAN}{title:^{w_box}}{C_BLUE}║{C_RESET}")
        print(f"{C_BOLD}{C_BLUE}╚{'═'*w_box}╝{C_RESET}")
    print(f"{C_GREEN}Check executor method{C_RESET}")
    print(f"{C_GREEN}Change accounts: {C_YELLOW if cfg.get('change_accounts') else C_RED}{'Enable' if cfg.get('change_accounts') else 'Disable'}{C_RESET}")
    print(f"{C_GREEN}Change accounts custom: {C_YELLOW if cfg.get('change_accounts_custom') else C_RED}{'Enable' if cfg.get('change_accounts_custom') else 'Disable'}{C_RESET}")
    print(f"{C_GREEN}Change acc face id: {C_YELLOW if cfg.get('change_acc_face_id') else C_RED}{'Enable' if cfg.get('change_acc_face_id') else 'Disable'}{C_RESET}")
    print(f"{C_GREEN}Change acc captcha lock: {C_YELLOW if cfg.get('change_acc_captcha_lock') else C_RED}{'Enable' if cfg.get('change_acc_captcha_lock') else 'Disable'}{C_RESET}")
    print(f"{C_GREEN}Check UI time: {C_WHITE}{cfg.get('check_ui_time', 180)}{C_RESET}")
    print(f"{C_GREEN}Auto block: {C_YELLOW if cfg.get('auto_block') else C_RED}{'Enable' if cfg.get('auto_block') else 'Disable'}{C_RESET}")
    hwid_on = bool(cfg.get("auto_reset_hwid", True) and clean_discord_token(cfg.get("discord_token", "")))
    web_on = bool((cfg.get("web_api_key") or "").strip())
    print(f"{C_GREEN}Auto Reset HWID Eblans: {C_YELLOW if hwid_on else C_RED}{'Enable' if hwid_on else 'Disable (No Token)'}{C_RESET} | {C_GREEN}Web Sync: {C_YELLOW if web_on else C_RED}{'ON (' + cfg.get('web_device_name','Cloud') + ')' if web_on else 'OFF (No Key)'}{C_RESET}")
    dev_model, dev_aid = get_device_hw_info()
    hw_line = f"Device HWID: {dev_model} | ID: {dev_aid}"
    if len(hw_line) > cols - 1:
        print(f"{C_DIM}Device: {C_WHITE}{dev_model}{C_RESET}")
        print(f"{C_DIM}Android ID: {C_WHITE}{dev_aid}{C_RESET}")
    else:
        print(f"{C_DIM}Device HWID: {C_WHITE}{dev_model} | ID: {dev_aid}{C_RESET}")
    if cpu_pct is not None and ram_pct is not None:
        print(f"{C_DIM}CPU: {C_WHITE}{cpu_pct:.2f}%{C_DIM} | RAM: {C_WHITE}{ram_pct:.1f}%{C_RESET}")


def print_menu(cfg):
    clear_screen()
    print_header(cfg)
    cols = get_term_cols()
    W1 = 4
    W2 = max(36, min(48, cols - W1 - 3))
    print(f"{C_YELLOW}⚡ Xuantam Rejoin Menu{C_RESET}")
    top = f"┌{'─'*W1}┬{'─'*W2}┐"
    mid = f"├{'─'*W1}┼{'─'*W2}┤"
    bot = f"└{'─'*W1}┴{'─'*W2}┘"

    def _fit(txt, width):
        return (txt[:width - 2] + "..") if len(txt) > width else txt

    def sec(title):
        t = _fit(title, W2 - 1)
        print(f"│{'':^{W1}}│ {C_DIM}{t:<{W2-1}}{C_RESET}│")

    def row(num, text, color=C_GREEN):
        t = _fit(text, W2 - 1)
        print(f"│ {C_PURPLE}{str(num):<{W1-1}}{C_RESET}│ {color}{t:<{W2-1}}{C_RESET}│")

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
    sec("— System & Cloud Web —")
    row(11, "Set Android ID")
    row(12, "Download APK from GoFile")
    print(mid)
    row(13, "⚙ Configuration", C_YELLOW)
    row(14, "Exit", C_RED)
    row(15, "🔑 Auto Reset HWID Eblans (Discord + Token)", C_CYAN)
    row(16, "🌐 Web Panel Sync (API Key + Device)", C_CYAN)
    print(bot)
    footer = f"Game: PS99 ({cfg.get('default_place_id', PS99_PLACE_ID)}) | 5-Module BXH Bridge + Cloud Sync"
    print(f"{C_DIM}{_fit(footer, cols - 1)}{C_RESET}")


# ==============================================================================
# AUTO REJOIN ENGINE (ZERO-COLLISION + 10-TAB BOOT SETTLE + WEB PANEL SYNC)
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
        "session_world_ready": False,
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

    dirs_ok, rep_init, ok_init = 0, 0, 0
    if cfg.get("auto_deploy_lua", True):
        dirs_ok, rep_init, ok_init = verify_and_repair_autoexecute(
            list(pkg_map.keys()), force_rewrite=True, web_custom_lua=cfg.get("web_custom_lua", "")
        )

    print(f"{C_WHITE}Opening all packages to refresh login files...{C_RESET}")
    time.sleep(0.5)

    mon = SystemMonitor()
    mon.get_cpu_ram()

    pkg_list = sorted(pkg_map.keys())
    state = {}
    now = time.time()
    stagger = max(12, int(cfg.get("stagger_delay_sec", 35)))

    for idx, p in enumerate(pkg_list):
        uname, uid = extract_account_info(p)
        if uname != "Unknown":
            pkg_map[p]["username"] = uname
        if uid:
            pkg_map[p]["user_id"] = uid
        state[p] = _make_initial_tab_state(now, idx, stagger)

    logs = [
        "Pre-checking captcha for all accounts...",
        "Starting captcha thread...",
        f"Hold Delta Mode: {cfg.get('hold_delta_mode', 'auto')}"
    ]
    if cfg.get("auto_deploy_lua", True):
        logs.append(f"[Autoexec] Verified {dirs_ok} folder(s) ({rep_init + ok_init} Lua files ready).")
    if removed_init:
        logs.append(f"[Sync] Removed uninstalled package(s): {', '.join(removed_init)}")
    if added_init:
        logs.append(f"[Sync] Auto-detected package(s): {', '.join(added_init)}")

    log_lock = threading.Lock()
    def add_log(msg):
        with log_lock:
            logs.append(msg)
            if len(logs) > 12:
                logs.pop(0)

    remote_rejoin_flag = [""]
    hwid_worker = HwidResetWorker(cfg, add_log)
    web_worker = WebPanelSyncWorker(cfg, pkg_map, state, add_log, hwid_worker, remote_rejoin_flag)

    if clean_discord_token(cfg.get("discord_token", "")):
        cfg["auto_reset_hwid"] = True
        hwid_worker.request_reset("Initial Rejoin Start", bypass_cooldown=True)

    running = True
    def _sig_handler(sig, frame):
        nonlocal running
        running = False

    old_sigint = signal.signal(signal.SIGINT, _sig_handler)
    old_sigterm = signal.signal(signal.SIGTERM, _sig_handler)

    check_ui_time = max(90, int(cfg.get("check_ui_time", 180)))
    boot_grace_sec = max(60, int(cfg.get("boot_grace_sec", 130)))
    boot_settle_sec = max(25, int(cfg.get("boot_settle_sec", 50)))
    crash_cooldown_sec = max(10, int(cfg.get("crash_cooldown_sec", 18)))
    hb_timeout = max(55, int(cfg.get("heartbeat_timeout_sec", 105)))
    loop_sleep = max(3, int(cfg.get("loop_interval_sec", 5)))
    sync_interval = max(10, int(cfg.get("sync_interval_sec", 15)))
    autoexec_audit_sec = max(8, int(cfg.get("autoexec_audit_sec", 12)))
    ram_pause = float(cfg.get("ram_pause_threshold", 90.0))
    ram_kill = float(cfg.get("ram_kill_threshold", 96.0))
    blocked_set = set(cfg.get("blocked_accounts", []))

    last_sync_at = now
    last_autoexec_audit_at = now
    last_cache_drop_at = 0.0

    try:
        while running:
            now = time.time()

            if remote_rejoin_flag[0]:
                target_sel = remote_rejoin_flag[0]
                remote_rejoin_flag[0] = ""
                hwid_worker.request_reset(f"Web Rejoin ({target_sel})", bypass_cooldown=True)
                rejoin_idx = 0
                for p in pkg_list:
                    info = pkg_map.get(p, {})
                    is_match = (
                        target_sel == "__ALL__"
                        or target_sel.lower() in (
                            str(info.get("username", "")).lower(),
                            str(info.get("user_id", "")).lower(),
                            p.lower(),
                        )
                    )
                    if is_match:
                        force_stop_package(p)
                        state[p] = _make_initial_tab_state(now, rejoin_idx, stagger)
                        state[p]["status"] = f"Web Rejoin ({rejoin_idx * stagger}s)..."
                        rejoin_idx += 1
                time.sleep(0.5)
                continue

            if cfg.get("auto_deploy_lua", True) and (now - last_autoexec_audit_at) >= autoexec_audit_sec:
                last_autoexec_audit_at = now
                d_cnt, rep_cnt, _ = verify_and_repair_autoexecute(
                    pkg_list, force_rewrite=False, web_custom_lua=cfg.get("web_custom_lua", "")
                )
                if rep_cnt > 0:
                    add_log(f"[Autoexec] Missing Lua detected -> auto-reimported {rep_cnt} file(s) into {d_cnt} dir(s)!")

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
                    if cfg.get("auto_deploy_lua", True):
                        verify_and_repair_autoexecute([ap], force_rewrite=True, web_custom_lua=cfg.get("web_custom_lua", ""))
                    add_log(f"[Sync] Auto-added new Roblox app: {ap}")
                pkg_list = sorted(pkg_map.keys())
                if not pkg_list:
                    add_log("[Sync] Waiting for Roblox packages to be installed...")

            cpu_pct, ram_pct = mon.get_cpu_ram()
            pids = get_running_pids(pkg_list)
            shield_running_roblox_pids(pids)
            hb_by_uid, hb_by_user = read_all_heartbeats(pkg_list)

            if mon.sys_ram_pct >= ram_kill and (now - last_cache_drop_at) > 35:
                relieve_system_memory()
                last_cache_drop_at = now

            any_tab_booting = any(
                (p in pids)
                and (not state[p]["session_world_ready"])
                and ((now - state[p]["launched_at"]) < boot_settle_sec)
                for p in pkg_list
            )
            launched_this_tick = False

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

                if force_kill_min > 0 and pid and (not any_tab_booting) and (now - st["last_force_kill"]) >= (force_kill_min * 60):
                    force_stop_package(p)
                    st["was_running"] = False
                    st["session_hb_seen"] = False
                    st["session_world_ready"] = False
                    st["last_seen_hb_ts"] = 0
                    st["last_force_kill"] = now
                    st["launched_at"] = 0.0
                    st["no_hb_warned"] = False
                    st["next_launch_at"] = now + crash_cooldown_sec
                    st["status"] = f"Scheduled restart ({crash_cooldown_sec}s)..."
                    st["color"] = C_YELLOW
                    any_tab_booting = True
                    hwid_worker.request_reset(f"Scheduled restart: {p}", bypass_cooldown=True)
                    continue

                if not pid:
                    if st["was_running"]:
                        st["was_running"] = False
                        st["session_hb_seen"] = False
                        st["session_world_ready"] = False
                        st["last_seen_hb_ts"] = 0
                        st["launched_at"] = 0.0
                        st["no_hb_warned"] = False
                        st["crash_timestamps"] = [t for t in st["crash_timestamps"] if (now - t) < 240]
                        st["crash_timestamps"].append(now)
                        crashes_recent = len(st["crash_timestamps"])
                        cooldown = crash_cooldown_sec if crashes_recent < 2 else min(75, crash_cooldown_sec * crashes_recent)
                        st["next_launch_at"] = now + cooldown
                        st["status"] = f"Crashed - Cooldown ({cooldown}s)..."
                        st["color"] = C_YELLOW
                        if cfg.get("auto_clear_cache_on_crash", True) and crashes_recent >= 2:
                            clear_package_transient_cache(p)
                            add_log(f"[Recover] {p} crashed x{crashes_recent} -> cleared cache, wait {cooldown}s.")
                        else:
                            add_log(f"[Recover] {p} crashed/exited -> waiting {cooldown}s before clean rejoin.")
                        hwid_worker.request_reset(f"Vang tab: {p}", bypass_cooldown=True)
                        continue

                    if now < st["next_launch_at"]:
                        rem = int(st["next_launch_at"] - now)
                        if st["launch_fail_count"] > 0:
                            st["status"] = f"Launch failed - Retry ({rem}s)..."
                        elif st["crash_timestamps"]:
                            st["status"] = f"Crashed - Cooldown ({rem}s)..."
                        else:
                            st["status"] = f"Waiting turn to launch ({rem}s)..."
                        st["color"] = C_YELLOW
                    else:
                        if launched_this_tick or any_tab_booting:
                            st["status"] = "Queue holding (settling active tab)..."
                            st["color"] = C_YELLOW
                        elif mon.sys_ram_pct >= ram_pause:
                            if (now - last_cache_drop_at) > 25:
                                relieve_system_memory()
                                last_cache_drop_at = now
                            st["status"] = f"SysRAM {mon.sys_ram_pct:.1f}% - Waiting..."
                            st["color"] = C_YELLOW
                        else:
                            if not is_package_actually_installed(p):
                                last_sync_at = 0.0
                                st["status"] = "Uninstalled - Removing..."
                                st["color"] = C_RED
                                continue

                            if mon.sys_ram_pct >= 74.0 and (now - last_cache_drop_at) > 20:
                                relieve_system_memory()
                                last_cache_drop_at = now

                            if cfg.get("auto_deploy_lua", True):
                                verify_and_repair_autoexecute([p], force_rewrite=False, web_custom_lua=cfg.get("web_custom_lua", ""))

                            is_crash_rejoin = len(st["crash_timestamps"]) > 0
                            if clean_discord_token(cfg.get("discord_token", "")):
                                hwid_worker.request_reset(
                                    f"Rejoin vo lai: {p}" if is_crash_rejoin else f"Mo tab: {p}",
                                    bypass_cooldown=True
                                )
                                time.sleep(1.2)

                            st["status"] = "Initializing"
                            st["color"] = C_YELLOW
                            launched_this_tick = True
                            launched_ok = launch_roblox_package(
                                p,
                                info.get("launch_uri", f"roblox://placeId={PS99_PLACE_ID}"),
                                bypass=bypass,
                                change_face_id=cfg.get("change_acc_face_id", False),
                                noka_auth_wait=float(cfg.get("noka_auth_wait_sec", 4))
                            )
                            now_after = time.time()
                            if launched_ok:
                                any_tab_booting = True
                                st["was_running"] = True
                                st["session_hb_seen"] = False
                                st["session_world_ready"] = False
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
                        st["session_world_ready"] = False
                        st["last_seen_hb_ts"] = 0
                        st["launched_at"] = 0.0
                        st["next_launch_at"] = now + crash_cooldown_sec
                        st["status"] = f"Disconnected ({ecode}) - Cooldown..."
                        st["color"] = C_YELLOW
                        any_tab_booting = True
                        hwid_worker.request_reset(f"Disconnect {ecode}: {p}", bypass_cooldown=True)
                        continue

                    if hb.get("world_ready") or hb.get("game_loaded"):
                        st["session_world_ready"] = True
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
                        st["session_world_ready"] = False
                        st["last_seen_hb_ts"] = 0
                        st["launched_at"] = 0.0
                        st["next_launch_at"] = now + crash_cooldown_sec
                        st["status"] = f"Frozen - Cooldown ({crash_cooldown_sec}s)..."
                        st["color"] = C_YELLOW
                        any_tab_booting = True
                        hwid_worker.request_reset(f"Frozen restart: {p}", bypass_cooldown=True)
                    elif uptime <= max(boot_grace_sec, check_ui_time):
                        st["status"] = f"Initializing ({int(uptime)}s)..."
                        st["color"] = C_YELLOW
                    else:
                        if cfg.get("auto_deploy_lua", True):
                            verify_and_repair_autoexecute([p], force_rewrite=True, web_custom_lua=cfg.get("web_custom_lua", ""))

                        st["timeout_strikes"] += 1
                        if st["timeout_strikes"] == 1 and not any_tab_booting:
                            ident = uid if uid else p
                            add_log(f"Executor did not load within {check_ui_time}s for {ident} -> re-imported Lua & restarting once.")
                            force_stop_package(p)
                            st["was_running"] = False
                            st["session_hb_seen"] = False
                            st["session_world_ready"] = False
                            st["last_seen_hb_ts"] = 0
                            st["launched_at"] = 0.0
                            st["next_launch_at"] = now + crash_cooldown_sec
                            st["status"] = f"Re-importing Lua ({crash_cooldown_sec}s)..."
                            st["color"] = C_YELLOW
                            any_tab_booting = True
                            hwid_worker.request_reset(f"Executor timeout rejoin: {p}", bypass_cooldown=True)
                        else:
                            if not st["no_hb_warned"]:
                                st["no_hb_warned"] = True
                                add_log(f"[Guard] {p} running without bridge HB (keeping alive, no spam-rejoin).")
                            st["status"] = "Running (No Bridge HB)"
                            st["color"] = C_CYAN

            clear_screen()
            print_header(cfg, cpu_pct, ram_pct)

            t_cols = get_term_cols()
            if t_cols >= 71:
                c1, c2, c3 = 18, 15, 34
            else:
                avail = max(38, t_cols - 4)
                c1 = max(11, int(avail * 0.28))
                c2 = max(10, int(avail * 0.24))
                c3 = max(15, avail - c1 - c2)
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

            with log_lock:
                recent_logs = list(logs[-10:])
            for line in recent_logs:
                color = C_YELLOW if ("did not load" in line or "captcha" in line or "[Warn]" in line or "[HWID Eblans !]" in line or "[Web !]" in line) else C_CYAN
                print(f"{color}{line}{C_RESET}")

            for _ in range(loop_sleep * 2):
                if not running:
                    break
                time.sleep(0.5)

    finally:
        web_worker.stop()
        hwid_worker.stop()
        signal.signal(signal.SIGINT, old_sigint)
        signal.signal(signal.SIGTERM, old_sigterm)
        atomic_write_json(PACKAGES_PATH, pkg_map)
        print(f"\n{C_YELLOW}[!] Stopped Auto Rejoin cleanly.{C_RESET}")
        time.sleep(0.8)


# ==============================================================================
# INTERACTIVE MENU HANDLERS (OPTIONS 3 TO 16)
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
    pkg_map, _, _ = sync_package_map(cfg, pkg_map, allow_auto_add=True)
    pkgs = sorted(pkg_map.keys()) if pkg_map else get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return

    if cfg.get("auto_deploy_lua", True):
        d_cnt, rep, ok = verify_and_repair_autoexecute(pkgs, force_rewrite=True, web_custom_lua=cfg.get("web_custom_lua", ""))
        print(f"{C_CYAN}[Autoexec] Imported {rep + ok} Lua file(s) into {d_cnt} folder(s).{C_RESET}")

    tok = clean_discord_token(cfg.get("discord_token", ""))
    delay = max(5, int(cfg.get("stagger_delay_sec", 35)))
    default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
    print(f"\n{C_CYAN}Opening {len(pkgs)} tab(s) with {delay}s stagger delay...{C_RESET}")
    for i, p in enumerate(pkgs, 1):
        relieve_system_memory()
        if tok:
            ok_hw, msg_hw = trigger_discord_hwid_reset(tok, cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL))
            print(f"  {C_CYAN}[HWID Eblans]{C_RESET} {msg_hw}")
            if ok_hw:
                time.sleep(1.0)
        uri = pkg_map.get(p, {}).get("launch_uri", f"roblox://placeId={default_pid}")
        print(f"  [{i}/{len(pkgs)}] Opening {C_GREEN}{p}{C_RESET} -> {uri}")
        ok = launch_roblox_package(p, uri, bypass=False, change_face_id=cfg.get("change_acc_face_id", False), noka_auth_wait=float(cfg.get("noka_auth_wait_sec", 4)))
        if not ok:
            print(f"  {C_RED}[!] {p} failed to open - skipping without delay.{C_RESET}")
            continue
        shield_running_roblox_pids(get_running_pids(pkgs))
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
    _, cur_id, _ = run_cmd(["settings", "get", "secure", "android_id"], timeout=5)
    print(f"\n{C_CYAN}Current Android ID: {C_WHITE}{cur_id}{C_RESET}")
    val = input(f"{C_WHITE}Enter new 16-char hex Android ID [Enter = Generate Random]: {C_RESET}").strip()
    if not val:
        val = "".join(random.choices("0123456789abcdef", k=16))
    rc, _, err = run_cmd(["settings", "put", "secure", "android_id", val], timeout=5)
    if rc == 0:
        print(f"{C_GREEN}[✓] Android ID updated to: {val}{C_RESET}")
    else:
        print(f"{C_RED}[✗] Failed: {err}{C_RESET}")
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
            if HAS_WORKING_SSL:
                urllib.request.urlretrieve(choice, dest)
            else:
                curl_bin = "/data/data/com.termux/files/usr/bin/curl" if os.path.isfile("/data/data/com.termux/files/usr/bin/curl") else "curl"
                rc_d, _, err_d = run_cmd([curl_bin, "-fL", "-k", choice, "-o", dest], timeout=180)
                if rc_d != 0:
                    raise RuntimeError(err_d or "curl download failed")
            print(f"  {C_GREEN}[✓] Download complete. Installing...{C_RESET}")
            rc, out, err = run_cmd(["pm", "install", "-r", dest], timeout=120)
            print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
        except Exception as e:
            print(f"  {C_RED}[✗] Error: {e}{C_RESET}")
    input("Press Enter to return...")


def option_configuration(cfg):
    while True:
        clear_screen()
        print_header(cfg)
        print(f"\n{C_YELLOW}⚙ Configuration{C_RESET}")
        items = [
            ("default_place_id", "Default Place ID (Pet Sim 99)", str),
            ("check_ui_time", "Check UI time (sec)", int),
            ("boot_grace_sec", "Boot grace time before freeze check (sec)", int),
            ("boot_settle_sec", "10-Tab boot settle wait per tab (sec)", int),
            ("noka_auth_wait_sec", "Noka HWID auth wait before deep-link (sec)", int),
            ("crash_cooldown_sec", "Post-crash cooldown (sec)", int),
            ("auto_clear_cache_on_crash", "Clear shader/WebView cache on crash", bool),
            ("stagger_delay_sec", "Stagger delay between tabs (sec)", int),
            ("sync_interval_sec", "Auto-rescan packages interval (sec)", int),
            ("autoexec_audit_sec", "Autoexec verify & re-import interval (sec)", int),
            ("auto_sync_packages", "Auto-sync installed/deleted packages", bool),
            ("ram_pause_threshold", "RAM pause NEW launch threshold (%)", float),
            ("ram_kill_threshold", "RAM cache-relief threshold (%)", float),
            ("hold_delta_mode", "Hold Delta Mode (auto/always/off)", str),
            ("change_accounts", "Change accounts", bool),
            ("change_accounts_custom", "Change accounts custom", bool),
            ("change_acc_face_id", "Change acc face id", bool),
            ("change_acc_captcha_lock", "Change acc captcha lock", bool),
            ("auto_block", "Auto block", bool),
            ("auto_deploy_lua", "Auto-deploy 5-Module PS99 BXH Lua Suite", bool),
            ("mask_usernames", "Mask Usernames (***name)", bool),
            ("auto_reset_hwid", "Auto Reset HWID Eblans on crash & rejoin", bool),
            ("hwid_reset_cooldown_sec", "HWID Reset cooldown (sec)", int),
            ("web_sync_interval_sec", "Web Panel sync interval (sec)", int),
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
            else:
                val = input(f"Enter new value for {label}: ").strip()
                if val:
                    try:
                        cfg[key] = typ(val)
                    except Exception:
                        pass
            atomic_write_json(CONFIG_PATH, cfg)
    return cfg


def option_auto_reset_hwid(cfg):
    while True:
        clear_screen()
        print_header(cfg)
        tok = clean_discord_token(cfg.get("discord_token", ""))
        url = cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL)
        enabled = bool(cfg.get("auto_reset_hwid", True))
        cd = int(cfg.get("hwid_reset_cooldown_sec", 8))

        print(f"\n{C_CYAN}🔑 Auto Reset HWID Key Eblans (Discord Panel){C_RESET}")
        print(f"  Auto Reset on Vang Tab & Rejoin : {C_GREEN if enabled else C_RED}{'ENABLED' if enabled else 'DISABLED'}{C_RESET}")
        print(f"  Discord Account Token           : {C_WHITE}{mask_token(tok)}{C_RESET}")
        print(f"  Target Message Link             : {C_YELLOW}{url}{C_RESET}")
        print(f"  Reset Cooldown (sec)            : {C_WHITE}{cd}s{C_RESET}\n")

        print(f"  {C_PURPLE}[1]{C_RESET} Nhap / Doi Discord Token (tu dong kiem tra & bat Auto Reset)")
        print(f"  {C_PURPLE}[2]{C_RESET} Bat / Tat Auto Reset HWID (hien tai: {'ON' if enabled else 'OFF'})")
        print(f"  {C_PURPLE}[3]{C_RESET} Doi link tin nhan Discord [Enter = giu mac dinh]")
        print(f"  {C_PURPLE}[4]{C_RESET} Test bam nut Reset HWID Key Eblans ngay bay gio")
        print(f"  {C_PURPLE}[5]{C_RESET} Xoa Discord Token")
        print(f"  {C_PURPLE}[0]{C_RESET} Quay lai Menu chinh")

        sel = input(f"\n{C_WHITE}Chon muc (0-5): {C_RESET}").strip()
        if sel == "0" or sel == "":
            break
        elif sel == "1":
            raw_tok = input(f"{C_WHITE}Nhap Discord Token cua acc: {C_RESET}").strip()
            cleaned = clean_discord_token(raw_tok)
            if not cleaned:
                print(f"{C_RED}[✗] Token trong!{C_RESET}")
                input("Press Enter...")
                continue
            print(f"{C_CYAN}Dang kiem tra token voi Discord...{C_RESET}")
            ok, info = validate_discord_token(cleaned)
            cfg["discord_token"] = cleaned
            if ok:
                cfg["auto_reset_hwid"] = True
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_GREEN}[✓] Token hop le: {info} -> Da BAT Auto Reset HWID!{C_RESET}")
            else:
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_RED}[✗] Token loi ({info}). Da luu token nhung hay kiem tra lai!{C_RESET}")
            input("Press Enter...")
        elif sel == "2":
            if not enabled and not tok:
                print(f"{C_YELLOW}[!] Hay nhap Discord Token o muc [1] truoc.{C_RESET}")
                input("Press Enter...")
                continue
            cfg["auto_reset_hwid"] = not enabled
            atomic_write_json(CONFIG_PATH, cfg)
            print(f"{C_GREEN}[✓] Auto Reset HWID: {'ENABLED' if cfg['auto_reset_hwid'] else 'DISABLED'}{C_RESET}")
            time.sleep(0.8)
        elif sel == "3":
            new_url = input(
                f"{C_WHITE}Dan link tin nhan Discord [Enter = {DEFAULT_DISCORD_HWID_URL}]: {C_RESET}"
            ).strip()
            if not new_url:
                new_url = DEFAULT_DISCORD_HWID_URL
            g_id, c_id, m_id = parse_discord_message_url(new_url)
            if not c_id or not m_id:
                print(f"{C_RED}[✗] Link tin nhan Discord khong hop le!{C_RESET}")
            else:
                cfg["discord_hwid_url"] = new_url
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_GREEN}[✓] Da luu link (Guild={g_id}, Channel={c_id}, Msg={m_id}){C_RESET}")
            input("Press Enter...")
        elif sel == "4":
            if not tok:
                print(f"{C_RED}[✗] Chua nhap Discord Token! Chon [1] de nhap truoc.{C_RESET}")
                input("Press Enter...")
                continue
            print(f"{C_CYAN}Dang gui lenh bam nut Reset HWID Key Eblans...{C_RESET}")
            ok, msg = trigger_discord_hwid_reset(tok, url)
            print(f"{C_GREEN if ok else C_RED}[{'✓' if ok else '✗'}] {msg}{C_RESET}")
            input("Press Enter...")
        elif sel == "5":
            cfg["discord_token"] = ""
            cfg["auto_reset_hwid"] = False
            atomic_write_json(CONFIG_PATH, cfg)
            print(f"{C_YELLOW}[✓] Da xoa Discord Token va tat Auto Reset HWID.{C_RESET}")
            time.sleep(0.8)

    return cfg


def option_web_panel_sync(cfg, pkg_map):
    """Option 16: Configure Master API Key & Device Name for Xuantam Cloud Panel."""
    while True:
        clear_screen()
        print_header(cfg)
        w_url = cfg.get("web_panel_url", DEFAULT_WEB_PANEL_URL)
        w_key = (cfg.get("web_api_key") or "").strip()
        w_dev = cfg.get("web_device_name", "Redfinger-1")

        print(f"\n{C_CYAN}🌐 Xuantam Cloud Panel Sync (BXH + Pets/Items){C_RESET}")
        print(f"  Web Panel URL   : {C_YELLOW}{w_url}{C_RESET}")
        print(f"  Master API Key  : {C_GREEN if w_key else C_RED}{mask_token(w_key)}{C_RESET}")
        print(f"  Ten Thiet Bi    : {C_WHITE}{w_dev}{C_RESET}\n")

        print(f"  {C_PURPLE}[1]{C_RESET} Nhap Master API Key (copy tu web)")
        print(f"  {C_PURPLE}[2]{C_RESET} Dat ten may ao / thiet bi (VD: Redfinger-1, Cloud-2)")
        print(f"  {C_PURPLE}[3]{C_RESET} Doi URL Web Panel [Enter = {DEFAULT_WEB_PANEL_URL}]")
        print(f"  {C_PURPLE}[4]{C_RESET} Test dong bo BXH & Kho len Web ngay bay gio")
        print(f"  {C_PURPLE}[5]{C_RESET} Xoa API Key (tat dong bo Web)")
        print(f"  {C_PURPLE}[0]{C_RESET} Quay lai Menu chinh")

        sel = input(f"\n{C_WHITE}Chon muc (0-5): {C_RESET}").strip()
        if sel == "0" or sel == "":
            break
        elif sel == "1":
            new_key = input(f"{C_WHITE}Dan Master API Key (xt_...): {C_RESET}").strip()
            if not new_key:
                print(f"{C_RED}[✗] API Key trong!{C_RESET}")
                input("Press Enter...")
                continue
            cfg["web_api_key"] = new_key
            atomic_write_json(CONFIG_PATH, cfg)
            print(f"{C_CYAN}Dang kiem tra ket noi toi Web Panel...{C_RESET}")
            ok, msg, _ = push_web_sync_once(cfg, pkg_map)
            print(f"{C_GREEN if ok else C_RED}[{'✓' if ok else '✗'}] {msg}{C_RESET}")
            input("Press Enter...")
        elif sel == "2":
            new_dev = input(f"{C_WHITE}Nhap ten thiet bi (VD: Redfinger-1): {C_RESET}").strip()
            if new_dev:
                cfg["web_device_name"] = new_dev
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_GREEN}[✓] Da doi ten thiet bi thanh: {new_dev}{C_RESET}")
            time.sleep(0.7)
        elif sel == "3":
            new_url = input(f"{C_WHITE}Nhap URL Web [Enter = {DEFAULT_WEB_PANEL_URL}]: {C_RESET}").strip()
            cfg["web_panel_url"] = (new_url or DEFAULT_WEB_PANEL_URL).rstrip("/")
            atomic_write_json(CONFIG_PATH, cfg)
            print(f"{C_GREEN}[✓] Da luu URL: {cfg['web_panel_url']}{C_RESET}")
            time.sleep(0.7)
        elif sel == "4":
            if not w_key:
                print(f"{C_RED}[✗] Chua nhap API Key! Chon [1] truoc.{C_RESET}")
                input("Press Enter...")
                continue
            print(f"{C_CYAN}Dang day du lieu BXH & Pets/Items len {w_url}...{C_RESET}")
            ok, msg, _ = push_web_sync_once(cfg, pkg_map)
            print(f"{C_GREEN if ok else C_RED}[{'✓' if ok else '✗'}] {msg}{C_RESET}")
            input("Press Enter...")
        elif sel == "5":
            cfg["web_api_key"] = ""
            atomic_write_json(CONFIG_PATH, cfg)
            print(f"{C_YELLOW}[✓] Da xoa API Key.{C_RESET}")
            time.sleep(0.7)

    return cfg


# ==============================================================================
# MAIN LOOP
# ==============================================================================
def _background_boot_tasks(cfg, initial_pkgs):
    try:
        if is_root():
            protect_termux_from_oom()
        if cfg.get("auto_deploy_lua", True):
            verify_and_repair_autoexecute(initial_pkgs, force_rewrite=False, web_custom_lua=cfg.get("web_custom_lua", ""))
    except Exception:
        pass


def main():
    install_tty_guard()
    ensure_system_path()
    ensure_dirs()
    sys.stdout.write(f"{C_CYAN}[*] Loading XUANTAM REJOIN v4.8...{C_RESET}\n")
    sys.stdout.flush()

    if not is_root():
        print(f"{C_YELLOW}[!] Warning: Running without root (su). Please launch with 'su -c' for full access.{C_RESET}")
        time.sleep(0.6)

    cfg = load_json(CONFIG_PATH, DEFAULT_CONFIG)
    pkg_map = load_json(PACKAGES_PATH, {})

    threading.Thread(
        target=_background_boot_tasks,
        args=(cfg, list(pkg_map.keys())),
        daemon=True
    ).start()

    while True:
        try:
            print_menu(cfg)
            restore_tty_mode()
            choice = input(f"{C_WHITE}Enter choice: {C_RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            restore_tty_mode()
            print(f"\n{C_GREEN}Exited XUANTAM REJOIN.{C_RESET}")
            break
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
            cfg = option_auto_reset_hwid(cfg)
        elif choice == "16":
            cfg = option_web_panel_sync(cfg, pkg_map)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        restore_tty_mode()
        traceback.print_exc()
EOF
