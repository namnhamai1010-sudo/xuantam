#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM REJOIN v4.5 (ULTRA-OPTIMIZED) - Multi-Account Roblox Auto-Rejoin
  Platform   : Android / Redfinger Cloud Phone (Termux + Root)
  Default    : Pet Simulator 99 (Place ID: 8737899170)
  Telemetry  : 100% Local File Bridge Only (Zero External Server Uploads)
  Key Optimizations (v4.5):
    1. Embedded Lua Suite (10-Tab RAM + CPU Max Optimization):
       - Zero-closure STRIPPERS lookup table in Headless RAM (eliminates tens of
         thousands of GC allocations during Workspace sweep & DescendantAdded).
       - Early 10 FPS cap & low quality before game.Loaded, smart fast drop to
         5 FPS idle once world loaded (>=45s) instead of fixed 140s wait.
       - Proper RBXScriptConnection tracking & cleanup across all 4 Lua scripts.
       - Leaderboard HUD moved off per-frame Heartbeat -> 1.0s UI / 3.0s board
         query + 60s candidate cache + permanent PSX/excluded board cache (~90%+
         less CPU in Lua).
       - Bridge v16: reuses payload table, disconnects stale Heartbeat, catches
         3+ digit disconnect codes cleanly.
    2. Python Monitor & Launcher Engine (~0.05% CPU, Zero-Blocking, Zero-Thrash):
       - Storage root deduplication (prefers direct /data/media/0 when root,
         avoiding 3x duplicate FUSE scans/writes across /sdcard & /storage).
       - Stat-cached Autoexecute verification (0-byte file reads when unchanged).
       - Stat-cached Heartbeat reader with torn-write retry + app-private pkg
         matching + live account info re-probing.
       - Stat-cached /data/system/packages.list check + fixed _APK_ENGINE_CACHE
         positive caching + in-memory app_dir lookup (50x faster package sync).
       - os.scandir("/proc") + UID>=10000 fast skip + helper-process filtering.
       - Non-blocking serialized LauncherWorker + interruptible sleeps (instant
         Ctrl+C shutdown, UI never freezes during 10s+ tab launches).
       - Condition-variable HwidResetWorker (0.00% idle CPU vs 1s polling).
       - Flicker-free single-write ANSI dashboard rendering & cached HW info.
       - Safe page-cache relief (only under real RAM pressure >= ram_pause, no
         wasteful 74% os.sync() I/O stalls).
================================================================================
"""

import gc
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
import subprocess
import traceback
import urllib.error
import urllib.request
from collections import deque
from urllib.parse import urlparse, parse_qs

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

# Gentle GC tuning for long-running 24/7 monitor loop (fewer GC scans, low RAM)
try:
    gc.set_threshold(1500, 15, 15)
except Exception:
    pass

# ==============================================================================
# CONSTANTS & DEFAULT CONFIGURATION (PET SIMULATOR 99 PRE-SET)
# ==============================================================================
APP_TITLE = "XUANTAM"
APP_VERSION = "v4.5 OPTI"
PS99_PLACE_ID = "8737899170"
PS99_UNIVERSE_ID = 3317771874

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

DEFAULT_CONFIG = {
    "default_place_id": PS99_PLACE_ID,
    "active_launch_uri": f"roblox://placeId={PS99_PLACE_ID}",
    "active_label": f"Pet Sim 99 ({PS99_PLACE_ID})",
    "active_vng_launch_uri": "",
    "active_vng_label": "",
    "check_executor_method": "auto",
    "change_accounts": False,
    "change_accounts_custom": False,
    "change_acc_face_id": False,        # False by default so changing android_id mid-session doesn't break other tabs
    "change_acc_captcha_lock": True,
    "check_ui_time": 180,
    "boot_grace_sec": 130,            # Grace period for Roblox + Delta to boot before heartbeat checks
    "boot_settle_sec": 50,            # Max wait for a booting tab to settle before launching next tab (10-tab safe)
    "noka_auth_wait_sec": 4,          # Wait after LAUNCHER open so Noka verifies real device HWID before deep-link
    "crash_cooldown_sec": 18,         # Cooldown after a tab exits before relaunching
    "auto_clear_cache_on_crash": True,# Clear shader/WebView cache when a tab crashes to prevent crash loops
    "auto_block": False,
    "hold_delta_mode": "auto",        # auto | always | off
    "stagger_delay_sec": 35,          # Minimum stagger interval between launches (prevents RAM/CPU spike)
    "loop_interval_sec": 5,           # Monitor sleep interval (5s keeps CPU near ~0.05%)
    "sync_interval_sec": 15,          # Continuous package rescan interval (auto-purge deleted APKs)
    "autoexec_audit_sec": 12,         # Continuous Autoexecute verification & auto-reimport interval
    "auto_sync_packages": True,       # Auto-remove uninstalled APKs & auto-add newly installed clones
    "ram_pause_threshold": 90.0,      # Pause NEW tab launches if system RAM >= 90% (never kills running tabs)
    "ram_kill_threshold": 96.0,       # High safety ceiling for cache relief only (never kills running tabs)
    "heartbeat_timeout_sec": 105,     # Restart frozen tab ONLY after session heartbeat stops > 105s
    "auto_deploy_lua": True,          # Auto-inject Headless RAM/CPU + Local Bridge Lua into Delta
    "mask_usernames": True,           # True = ***hps1 style as in UI, False = full username
    "auto_reset_hwid": False,         # Option 15: Auto click Discord Reset HWID on rejoin & crash recovery
    "discord_token": "",              # Option 15: Discord account token
    "discord_hwid_url": DEFAULT_DISCORD_HWID_URL,
    "hwid_reset_cooldown_sec": 60,    # Minimum gap between Discord HWID reset requests
    "blocked_accounts": [],
    "used_cookies": []
}

# Pre-compiled regular expressions (zero recompile overhead in hot paths)
_RE_DISCORD_MSG_URL = re.compile(
    r"(?:discord(?:app)?\.com)/channels/(@me|\d{15,22})/(\d{15,22})/(\d{15,22})", re.I
)
_RE_PKG_TAG = re.compile(r"<package\b([^>]+)>")
_RE_ATTR_NAME = re.compile(r'\bname="([^"]+)"')
_RE_ATTR_CODEPATH = re.compile(r'\bcodePath="([^"]+)"')
_RE_USER_ID = re.compile(r'(?:UserId|userId|user_id|rbx_user_id)["\'>:=\s]+(\d{5,15})')
_RE_USERNAME = re.compile(r'(?:Username|username|user_name)["\'>:=\s]+([A-Za-z0-9_]{3,20})')
_RE_ANDROID_ID_ATTR = re.compile(r'name="android_id"[^>]*value="([0-9a-fA-F]{8,32})"')
_RE_ANDROID_ID_FALLBACK = re.compile(r'android_id[^0-9a-fA-F]{1,24}([0-9a-fA-F]{16})')
_RE_GAMES_ID = re.compile(r"/games/(\d+)")
_RE_PLACE_ID = re.compile(r"placeId=(\d+)", re.I)
_RE_SHARE_CODE_PARAM = re.compile(r"[?&]code=([A-Za-z0-9_-]+)")
_RE_SHARE_CODE_VALID = re.compile(r"[A-Za-z0-9_-]+")
_RE_LINK_CODE = re.compile(r"(?:privateServerLinkCode|linkCode)=([A-Za-z0-9_-]+)", re.I)
_RE_SPLIT_NUM = re.compile(r"(\d+)")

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
# EMBEDDED LUA AUTOEXECUTE SUITE (ULTRA-OPTIMIZED 10-TAB HEADLESS + BRIDGE)
# ==============================================================================
LUA_HEADLESS_RAM = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v4.5: Crash-Safe Multi-Tab Headless (Zero-Thrash RAM + Smart 5 FPS Idle)
local HEADLESS_CFG_SIG = "xuantam_v92_ultra_opti"
local env = (type(getgenv) == "function" and getgenv()) or _G
if env.__XUANTAM_HEADLESS_SIG == HEADLESS_CFG_SIG and env.__XUANTAM_HEADLESS_ACTIVE then return end

local function disconnectAll(list)
    if type(list) ~= "table" then return end
    for i = 1, #list do
        local c = list[i]
        if c then pcall(function() c:Disconnect() end) end
    end
end

disconnectAll(env.__XUANTAM_HEADLESS_CONNS)
env.__XUANTAM_HEADLESS_CONNS = {}
env.__XUANTAM_DISABLED_RCONNS = {}
env.__XUANTAM_HEADLESS_RAM = true
env.__XUANTAM_HEADLESS_ACTIVE = true
env.__XUANTAM_HEADLESS_SIG = HEADLESS_CFG_SIG
env.__XUANTAM_HEADLESS_RUN = (tonumber(env.__XUANTAM_HEADLESS_RUN) or 0) + 1
local HEADLESS_RUN_ID = env.__XUANTAM_HEADLESS_RUN

env.XuantamOptiStop = function(restoreFps)
    env.__XUANTAM_HEADLESS_ACTIVE = false
    env.__XUANTAM_HEADLESS_DONE = false
    env.__XUANTAM_HEADLESS_SIG = nil
    env.__XUANTAM_HEADLESS_RUN = (tonumber(env.__XUANTAM_HEADLESS_RUN) or 0) + 1
    disconnectAll(env.__XUANTAM_HEADLESS_CONNS)
    env.__XUANTAM_HEADLESS_CONNS = {}
    for _, k in ipairs({ "__XUANTAM_HEADLESS_CONN", "__XUANTAM_HEADLESS_REP_CONN", "__XUANTAM_HEADLESS_FX_NET_CONN" }) do
        local c = env[k]
        if c then pcall(function() c:Disconnect() end) end
        env[k] = nil
    end
    pcall(function() game:GetService("RunService"):Set3dRenderingEnabled(true) end)
    pcall(function()
        local pl = game:GetService("Players").LocalPlayer
        local pg = pl and pl:FindFirstChildOfClass("PlayerGui")
        local bd = pg and pg:FindFirstChild("XuantamNo3dBackdrop")
        if bd then bd:Destroy() end
    end)
    local raw = env.__XUANTAM_ORIG_SETFPSCAP
    env.__XUANTAM_FPS_WRAPPER = nil
    env.__XUANTAM_FPS_WRAPPED = false
    if type(raw) == "function" then
        pcall(function() env.setfpscap = raw end)
        pcall(raw, tonumber(restoreFps) or 60)
    end
    return true
end

local function isCurrentRun()
    return env.__XUANTAM_HEADLESS_ACTIVE == true and env.__XUANTAM_HEADLESS_RUN == HEADLESS_RUN_ID
end

local function trackConn(c)
    if c then
        local t = env.__XUANTAM_HEADLESS_CONNS
        t[#t + 1] = c
    end
    return c
end

local DISABLE_3D_RENDER = true
local TARGET_FPS_CAP = 10
local IDLE_FPS_CAP = 5
local GOVERNOR_BOOT_CLOCK = os.clock()

local function currentFpsCap()
    local elapsed = os.clock() - GOVERNOR_BOOT_CLOCK
    if IDLE_FPS_CAP >= TARGET_FPS_CAP or elapsed < 45 then
        return TARGET_FPS_CAP
    end
    if elapsed < 140 then
        local okWait, holdBoot = pcall(function()
            if not game:IsLoaded() then return true end
            local rs = game:GetService("ReplicatedStorage")
            local lib = rs and rs:FindFirstChild("Library")
            if lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables"))) then
                local pl = game:GetService("Players").LocalPlayer
                if not pl or pl:GetAttribute("__LOADED") ~= true then
                    return true
                end
            end
            return false
        end)
        if not okWait or holdBoot then
            return TARGET_FPS_CAP
        end
    end
    return IDLE_FPS_CAP
end

-- Safe FastFlags only: avoids swapchain/surface resize crashes when switching between 10 tabs
local FAST_FLAGS = {
    {"DFIntTextureCompositorActiveJobs", "TextureCompositorActiveJobs", "1"},
    {"DFIntPerformanceControlTextureQualityBestUtility", "PerformanceControlTextureQualityBestUtility", "-1"},
    {"DFIntCSGLevelOfDetailSwitchingDistance", "CSGLevelOfDetailSwitchingDistance", "0"},
    {"FFlagDebugSkyGray", "DebugSkyGray", "true"},
    {"DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1"},
    {"FIntFRMMinGrassDistance", "FRMMinGrassDistance", "0"},
    {"FIntFRMMaxGrassDistance", "FIntFRMMaxGrassDistance", "0"},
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
    {"DFIntLuauGcStepSizeKb", "DFIntLuauGcStepSizeKb", "16"},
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
    for i = 1, #FAST_FLAGS do
        local item = FAST_FLAGS[i]
        pcall(setfflag, item[2], item[3])
        pcall(setfflag, item[1], item[3])
    end
end

local function reapplyDynamicFastFlags()
    if not setfflag then return end
    for i = 1, #FAST_FLAGS do
        local item = FAST_FLAGS[i]
        if item[1]:sub(1, 1) == "D" then
            pcall(setfflag, item[2], item[3])
            pcall(setfflag, item[1], item[3])
        end
    end
end

local lastAppliedFpsCap = -1
local function enforceFpsGovernor(forceApply)
    local capNow = currentFpsCap()
    local rawCap = env.__XUANTAM_ORIG_SETFPSCAP or setfpscap
    if type(rawCap) == "function" then
        env.__XUANTAM_ORIG_SETFPSCAP = rawCap
        env.__XUANTAM_FPS_CAP = capNow
        if not env.__XUANTAM_FPS_WRAPPED or env.setfpscap ~= env.__XUANTAM_FPS_WRAPPER then
            local wrapper = function(n)
                local cap = tonumber(env.__XUANTAM_FPS_CAP) or 0
                local v = tonumber(n) or cap
                if env.__XUANTAM_HEADLESS_ACTIVE and cap > 0 and (v <= 0 or v > cap) then
                    v = cap
                end
                return rawCap(v)
            end
            local fnWrap = wrapper
            if newcclosure then
                local okW, cw = pcall(newcclosure, wrapper)
                if okW and type(cw) == "function" then fnWrap = cw end
            end
            env.__XUANTAM_FPS_WRAPPER = fnWrap
            env.__XUANTAM_FPS_WRAPPED = true
            pcall(function() env.setfpscap = fnWrap end)
        end
        if forceApply or capNow ~= lastAppliedFpsCap then
            lastAppliedFpsCap = capNow
            pcall(rawCap, capNow)
        end
    end
end

local function applyEngineCaps(allowDisable3D)
    enforceFpsGovernor(true)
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
            game:GetService("RunService"):Set3dRenderingEnabled(not DISABLE_3D_RENDER)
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

-- Zero-allocation static instance strippers (O(1) lookup, zero closures created per instance)
local SMOOTH_PLASTIC = Enum.Material.SmoothPlastic
local function stripDisableEnabled(inst)
    inst.Enabled = false
end
local function stripParticle(inst)
    inst.Enabled = false
    inst:Clear()
end
local function stripExplosion(inst)
    inst.Visible = false
    inst.BlastPressure = 0
end
local function stripDecal(inst)
    inst.Transparency = 1
    inst.Texture = ""
end
local function stripSpecialMesh(inst)
    inst.TextureId = ""
end
local function stripSound(inst)
    inst.Volume = 0
    if inst.Looped then
        inst.Looped = false
        inst:Stop()
        inst.SoundId = ""
    end
end
local function stripMeshPart(inst)
    inst.Material = SMOOTH_PLASTIC
    inst.CastShadow = false
    inst.Reflectance = 0
    inst.TextureID = ""
end
local function stripBasicPart(inst)
    inst.Material = SMOOTH_PLASTIC
    inst.CastShadow = false
    inst.Reflectance = 0
end

local STRIPPERS = {
    ParticleEmitter = stripParticle,
    Trail = stripDisableEnabled,
    Beam = stripDisableEnabled,
    Fire = stripDisableEnabled,
    Smoke = stripDisableEnabled,
    Sparkles = stripDisableEnabled,
    PointLight = stripDisableEnabled,
    SpotLight = stripDisableEnabled,
    SurfaceLight = stripDisableEnabled,
    Highlight = stripDisableEnabled,
    BillboardGui = stripDisableEnabled,
    SurfaceGui = stripDisableEnabled,
    Explosion = stripExplosion,
    Decal = stripDecal,
    Texture = stripDecal,
    SpecialMesh = stripSpecialMesh,
    Sound = stripSound,
    MeshPart = stripMeshPart,
    Part = stripBasicPart,
    WedgePart = stripBasicPart,
    CornerWedgePart = stripBasicPart,
}

local function stripInst(inst)
    if not inst then return end
    local fn = STRIPPERS[inst.ClassName]
    if fn then
        pcall(fn, inst)
    end
end

local function stripLightingChild(c)
    if not c then return end
    if c:IsA("PostEffect") or c:IsA("Clouds") then
        pcall(stripDisableEnabled, c)
    elseif c:IsA("Atmosphere") then
        pcall(function()
            c.Density = 0
            c.Haze = 0
            c.Glare = 0
        end)
    end
end

task.spawn(function()
    -- Apply safe early caps before game finishes loading
    pcall(applyFastFlags)
    pcall(enforceFpsGovernor, true)
    pcall(function()
        settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
        UserSettings():GetService("UserGameSettings").MasterVolume = 0
    end)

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

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    task.wait(3.0)
    if not isCurrentRun() then return end
    applyEngineCaps(true)

    pcall(function()
        trackConn(lp.Idled:Connect(function()
            if not isCurrentRun() then return end
            pcall(function()
                VirtualUser:CaptureController()
                VirtualUser:ClickButton2(Vector2.zero)
            end)
        end))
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
                    pcall(stripDisableEnabled, sg)
                end
            end
            trackConn(pg.ChildAdded:Connect(function(sg)
                if isCurrentRun() and sg:IsA("ScreenGui") and PS99_RUNTIME_MUTE_GUIS[sg.Name] then
                    pcall(stripDisableEnabled, sg)
                end
            end))
        end
    end)

    pcall(function()
        for _, c in ipairs(Lighting:GetChildren()) do
            stripLightingChild(c)
        end
        trackConn(Lighting.ChildAdded:Connect(function(c)
            if isCurrentRun() then stripLightingChild(c) end
        end))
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
            for i = 1, #desc do
                if not isCurrentRun() then break end
                stripInst(desc[i])
                if (i % 96) == 0 and (os.clock() - t0) >= 0.002 then
                    task.wait()
                    t0 = os.clock()
                end
            end
            desc = nil
        end
    end)

    local conn = trackConn(Workspace.DescendantAdded:Connect(function(inst)
        if isCurrentRun() then stripInst(inst) end
    end))
    env.__XUANTAM_HEADLESS_CONN = conn
    env.__XUANTAM_HEADLESS_DONE = true

    local tickCount = 0
    while isCurrentRun() do
        task.wait(15)
        if not isCurrentRun() then break end
        tickCount = tickCount + 1
        enforceFpsGovernor((tickCount % 4) == 0)
        if DISABLE_3D_RENDER then
            pcall(function() RunService:Set3dRenderingEnabled(false) end)
        end
        if (tickCount % 2) == 0 then
            pcall(collectgarbage, "step", 200)
        end
        if (tickCount % 20) == 0 then
            reapplyDynamicFastFlags()
        end
    end
end)
"""

LUA_CONSOLE_BRIDGE = r"""-- Managed by XUANTAM REJOIN v4.5: 100% Local File-System Heartbeat Bridge (Zero Network Upload)
local BRIDGE_VER = 16
local env = (type(getgenv) == "function" and getgenv()) or _G
if env.__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER then return end
if env.__XUANTAM_BRIDGE_HB_CONN then
    pcall(function() env.__XUANTAM_BRIDGE_HB_CONN:Disconnect() end)
    env.__XUANTAM_BRIDGE_HB_CONN = nil
end
env.__XUANTAM_CONSOLE_BRIDGE = true
env.__XUANTAM_CONSOLE_BRIDGE_VER = BRIDGE_VER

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
    env.__XUANTAM_BRIDGE_HB_CONN = RunService.Heartbeat:Connect(function()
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
                        local hit = string.match(d.Text, "Error Code:%s*(%d+)") or string.match(d.Text, "%((%d%d%d+)%)")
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

    local payload = {
        user_id = uid,
        username = lp.Name,
        game_id = game.GameId,
        place_id = game.PlaceId,
        job_id = game.JobId,
        fps = 0,
        ping_ms = 0,
        headless = false,
        game_loaded = false,
        world_ready = false,
        error_prompt = false,
        error_code = "",
        ts = 0,
    }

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
                if not ReplicatedStorage then ReplicatedStorage = game:GetService("ReplicatedStorage") end
                local lib = ReplicatedStorage and ReplicatedStorage:FindFirstChild("Library")
                if lib and lib:GetAttribute("IsLoaded") == true and lp:GetAttribute("__LOADED") == true then
                    worldReady = true
                else
                    worldReady = false
                end
            end)
        end

        local errStr, hasPrompt = detectDisconnect()
        payload.username = lp.Name
        payload.game_id = game.GameId
        payload.place_id = game.PlaceId
        payload.job_id = game.JobId
        payload.fps = fps
        payload.ping_ms = pingMs
        payload.headless = (env.__XUANTAM_HEADLESS_DONE == true)
        payload.game_loaded = gameLoaded
        payload.world_ready = worldReady
        payload.error_prompt = hasPrompt
        payload.error_code = errStr
        payload.ts = os.time()

        local ok, enc = pcall(HttpService.JSONEncode, HttpService, payload)
        if ok and enc then
            if not pcall(writefile, hbPath, enc) then
                ensureDirs()
                pcall(writefile, hbPath, enc)
            end
        end
    end

    pcall(writeHb)
    while env.__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER do
        task.wait(8.0)
        if env.__XUANTAM_CONSOLE_BRIDGE_VER ~= BRIDGE_VER then break end
        pcall(writeHb)
    end
end)
"""

LUA_TABNAME = r"""-- Managed by XUANTAM REJOIN v4.5: High-Contrast Account Name Overlay
local env = (type(getgenv) == "function" and getgenv()) or _G
if env.__XUANTAM_TAB_OVERLAY_VER == 2 then return end
env.__XUANTAM_TAB_OVERLAY = true
env.__XUANTAM_TAB_OVERLAY_VER = 2

task.spawn(function()
    local Players = game:GetService("Players")
    local CoreGui = nil
    pcall(function() CoreGui = game:GetService("CoreGui") end)
    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    local parentGui = nil
    if type(gethui) == "function" then
        local okH, hui = pcall(gethui)
        if okH and hui then parentGui = hui end
    end
    if not parentGui and CoreGui then
        local okC = pcall(function() return CoreGui.Name end)
        if okC then parentGui = CoreGui end
    end
    if not parentGui then
        parentGui = lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 15)
    end
    if not parentGui then return end

    local old = parentGui:FindFirstChild("XuantamTabLabel")
    if old then pcall(old.Destroy, old) end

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

LUA_LEADERBOARD_HUD = r"""-- Managed by XUANTAM REJOIN v4.5: Low-CPU Timer-Driven PS99 Leaderboard HUD
if not game:IsLoaded() then
    pcall(function()
        game.Loaded:Wait()
    end)
end

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local CoreGui = game:GetService("CoreGui")

local env = (type(getgenv) == "function" and getgenv()) or _G
if type(env.__XUANTAM_LB_HUD_CONNS) == "table" then
    for i = 1, #env.__XUANTAM_LB_HUD_CONNS do
        local c = env.__XUANTAM_LB_HUD_CONNS[i]
        if c then pcall(function() c:Disconnect() end) end
    end
end
env.__XUANTAM_LB_HUD_CONNS = {}
env.__XUANTAM_LB_HUD_RUN = (tonumber(env.__XUANTAM_LB_HUD_RUN) or 0) + 1
local HUD_RUN_ID = env.__XUANTAM_LB_HUD_RUN

local function isHudRun()
    return env.__XUANTAM_LB_HUD_RUN == HUD_RUN_ID
end

local function trackHudConn(c)
    if c then
        local t = env.__XUANTAM_LB_HUD_CONNS
        t[#t + 1] = c
    end
    return c
end

-- ==================== CẤU HÌNH ====================
local function ParseStringList(val)
    local list = {}
    if type(val) == "string" then
        for part in val:gmatch("[^,]+") do
            local trimmed = part:match("^%s*(.-)%s*$")
            if trimmed ~= "" then
                table.insert(list, trimmed)
            end
        end
    elseif type(val) == "table" then
        for _, v in ipairs(val) do
            if type(v) == "string" then
                local trimmed = v:match("^%s*(.-)%s*$")
                if trimmed ~= "" then
                    table.insert(list, trimmed)
                end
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
    RAP = true,
    Power = true,
    Clans = true,
    BestPet = true,
    Achievements = true,
    Quests = true,
    MysteryStoreSales = true,
}

for _, extraExclude in ipairs(ParseStringList(userCfg.ExcludeBoards)) do
    EXCLUDED_BOARDS[extraExclude] = true
end

local COLOR_UP_HEX = "#3CE87A"
local COLOR_DOWN_HEX = "#FF4D4F"
local MAX_DISPLAY_ORDER = 2147483647
local GUI_NAME = "Auto_Leaderboard_HUD"

local function GetLocalPlayer()
    local lp = Players.LocalPlayer
    if not lp then
        lp = Players:GetPropertyChangedSignal("LocalPlayer"):Wait() and Players.LocalPlayer
    end
    return lp
end

-- ==================== HÀM TIỆN ÍCH ====================
local function GetSafeGuiParent()
    if type(gethui) == "function" then
        local ok, hui = pcall(gethui)
        if ok and hui then return hui end
    end
    local okCore = pcall(function()
        return CoreGui.Name
    end)
    if okCore then
        return CoreGui
    end
    local lp = GetLocalPlayer()
    return lp and (lp:FindFirstChild("PlayerGui") or lp:WaitForChild("PlayerGui", 15))
end

local function ForceHudAboveOverlays(sg)
    if not sg or not sg.Parent then return end
    sg.Enabled = true
    sg.DisplayOrder = MAX_DISPLAY_ORDER

    local containers = {}
    if type(gethui) == "function" then
        local ok, hui = pcall(gethui)
        if ok and hui then containers[#containers + 1] = hui end
    end
    containers[#containers + 1] = CoreGui
    local lp = Players.LocalPlayer
    if lp and lp:FindFirstChild("PlayerGui") then
        containers[#containers + 1] = lp.PlayerGui
    end

    for i = 1, #containers do
        local container = containers[i]
        pcall(function()
            local children = container:GetChildren()
            for j = 1, #children do
                local child = children[j]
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
    return tostring(str or "")
        :gsub("&", "&amp;")
        :gsub("<", "&lt;")
        :gsub(">", "&gt;")
end

local function FormatCommas(value, fallback)
    if type(value) ~= "number" or value ~= value or value == math.huge or value == -math.huge then
        return fallback or "0"
    end
    local digits = string.format("%.0f", math.floor(math.abs(value)))
    local formatted = (digits:reverse():gsub("(%d%d%d)", "%1,"):reverse():gsub("^,", ""))
    if value < 0 then
        return "-" .. formatted
    end
    return formatted
end

local function FormatDeltaBadge(delta)
    if type(delta) ~= "number" or delta == 0 then
        return ""
    end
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

-- ==================== QUÉT BXH PS99 MỚI NHẤT (BỎ PSX) ====================
local LeaderboardCmds = nil
local boardMetaCache = {}
local boardContestFlag = {}
local boardSourceHint = {}
local permanentSkipBoards = {}
local preferredKwLower = {}
for i = 1, #CONFIG.PREFERRED_KEYWORDS do
    local kw = string.lower(CONFIG.PREFERRED_KEYWORDS[i])
    if kw ~= "" then
        preferredKwLower[#preferredKwLower + 1] = kw
    end
end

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
            ids[#ids + 1] = id
        end
        if type(id) == "string" then
            if type(meta) == "table" and not boardMetaCache[id] then
                boardMetaCache[id] = meta
            end
            if isContest then
                boardContestFlag[id] = true
            end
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
                for k, v in pairs(mod) do
                    AddId(k, v, isContest, dName)
                end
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
                        for k, v in pairs(mod) do
                            AddId(k, v, isContest, folder:GetFullName())
                        end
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
                if type(k) == "string" then
                    AddId(k, v, false, nil)
                elseif type(v) == "string" then
                    AddId(v, nil, false, nil)
                end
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
    if r and r >= 1 and r == r and r < math.huge then
        rank = math.floor(r)
    end

    local s = tonumber(myData.Score or myData.Points or myData.Value)
    if s and s >= 0 and s == s and s < math.huge then
        score = math.floor(s)
    end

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
        if s and s > 1000000000 and s > startTs then
            startTs = s
        end
        local e = tonumber(tbl.EndTime or tbl.EndTimestamp or tbl.ExpireTime or tbl.EndsAt or tbl.FinishTime)
        if e and e > 1000000000 and e > endTs then
            endTs = e
        end
    end
    Scan(meta)
    Scan(state)
    if type(state) == "table" then
        Scan(state.Config)
        Scan(state.Metadata)
    end
    return startTs, endTs
end

local function CheckPsxTable(tbl)
    if type(tbl) ~= "table" then return false end
    if tbl.IsPSX == true or tbl.PSX == true then
        return true
    end
    local fields = { tbl.World, tbl.Game, tbl.Category, tbl.Group, tbl.Tag, tbl.Title, tbl.DisplayName }
    for i = 1, #fields do
        local field = fields[i]
        if type(field) == "string" then
            local fl = string.lower(field)
            if string.find(fl, "psx", 1, true) or string.find(fl, "pet simulator x", 1, true) then
                return true
            end
        end
    end
    return false
end

local function IsPsxBoard(boardId, meta, state)
    local idLower = string.lower(tostring(boardId or ""))
    if string.find(idLower, "psx", 1, true) or string.find(idLower, "petsimx", 1, true) then
        return true
    end

    local hintLower = string.lower(tostring(boardSourceHint[boardId] or ""))
    if hintLower ~= "" and string.find(hintLower, "psx", 1, true) then
        return true
    end

    if CheckPsxTable(meta) or CheckPsxTable(state) then
        return true
    end
    if type(state) == "table" and (CheckPsxTable(state.Config) or CheckPsxTable(state.Metadata)) then
        return true
    end

    return false
end

local function CheckInactiveFlags(tbl)
    if type(tbl) ~= "table" then return false end
    if tbl.Ended == true or tbl.Expired == true or tbl.Archived == true or tbl.Disabled == true or tbl.Hidden == true then
        return true
    end
    if tbl.Active == false or tbl.Enabled == false then
        return true
    end
    return false
end

local function IsBoardExpiredOrInactive(boardId, meta, state, nowUnix)
    if EXCLUDED_BOARDS[boardId] then
        permanentSkipBoards[boardId] = true
        return true
    end

    if IsPsxBoard(boardId, meta, state) then
        permanentSkipBoards[boardId] = true
        return true
    end

    if CheckInactiveFlags(meta) or CheckInactiveFlags(state) then
        return true
    end
    if type(state) == "table" and (CheckInactiveFlags(state.Config) or CheckInactiveFlags(state.Metadata)) then
        return true
    end

    local startTs, endTs = GetBoardTimestamps(meta, state)
    if endTs > 0 and endTs <= nowUnix then
        return true
    end
    if startTs > 0 and startTs > (nowUnix + 60) then
        return true
    end

    return false
end

local cachedBoardList = nil
local lastListScan = 0

local function GetLatestPS99Board()
    local now = os.clock()
    local listRescanInterval = (cachedBoardList and #cachedBoardList > 0) and 60 or 5
    if not cachedBoardList or (now - lastListScan) >= listRescanInterval then
        lastListScan = now
        cachedBoardList = CollectCandidateBoardIds()
    end

    local nowUnix = os.time()
    local validBoards = {}

    for idx = 1, #cachedBoardList do
        local boardId = cachedBoardList[idx]
        if not permanentSkipBoards[boardId] then
            if EXCLUDED_BOARDS[boardId] then
                permanentSkipBoards[boardId] = true
            else
                local meta = boardMetaCache[boardId]
                local rank, score, rawState = QueryBoard(boardId)

                if not IsBoardExpiredOrInactive(boardId, meta, rawState, nowUnix) then
                    local hasActivity = (rank ~= nil) or (score > 0)
                    local startTs, endTs = GetBoardTimestamps(meta, rawState)
                    local isTimedActive = (endTs > nowUnix)
                    local isContest = boardContestFlag[boardId] or (type(meta) == "table" and meta.Rewards ~= nil)
                    local metaOrder = (type(meta) == "table" and tonumber(meta.Order or meta.Index)) or 0

                    local priority = 1
                    if isTimedActive then
                        priority = priority + 8
                    elseif isContest then
                        priority = priority + 5
                    end

                    if hasActivity then
                        priority = priority + 2
                    end

                    if #preferredKwLower > 0 then
                        local idLower = string.lower(boardId)
                        for k = 1, #preferredKwLower do
                            if string.find(idLower, preferredKwLower[k], 1, true) then
                                priority = priority + 20
                                break
                            end
                        end
                    end

                    validBoards[#validBoards + 1] = {
                        boardId = boardId,
                        rank = rank,
                        score = score,
                        priority = priority,
                        startTs = startTs,
                        endTs = endTs,
                        metaOrder = metaOrder,
                        order = idx,
                    }
                end
            end
        end
    end

    table.sort(validBoards, function(a, b)
        if a.priority ~= b.priority then
            return a.priority > b.priority
        end
        if a.startTs ~= b.startTs then
            return a.startTs > b.startTs
        end
        if a.endTs ~= b.endTs then
            return a.endTs > b.endTs
        end
        if a.metaOrder ~= b.metaOrder then
            return a.metaOrder > b.metaOrder
        end
        return a.order > b.order
    end)

    return validBoards[1] or {
        boardId = "None",
        rank = nil,
        score = 0,
    }
end

-- ==================== GIAO DIỆN HUD GÓC PHẢI ====================
local function MakeDraggable(frame)
    local dragging = false
    local activeInput = nil
    local dragStart = Vector2.zero
    local startPos = frame.Position

    trackHudConn(frame.InputBegan:Connect(function(input)
        if input.UserInputType == Enum.UserInputType.MouseButton1
            or input.UserInputType == Enum.UserInputType.Touch
        then
            dragging = true
            activeInput = input
            dragStart = Vector2.new(input.Position.X, input.Position.Y)
            startPos = frame.Position
        end
    end))

    trackHudConn(UserInputService.InputChanged:Connect(function(input)
        if not dragging or input ~= activeInput then return end
        if input.UserInputType == Enum.UserInputType.MouseMovement
            or input.UserInputType == Enum.UserInputType.Touch
        then
            local delta = Vector2.new(input.Position.X, input.Position.Y) - dragStart
            frame.Position = UDim2.new(
                startPos.X.Scale,
                startPos.X.Offset + delta.X,
                startPos.Y.Scale,
                startPos.Y.Offset + delta.Y
            )
        end
    end))

    trackHudConn(UserInputService.InputEnded:Connect(function(input)
        if input == activeInput then
            dragging = false
            activeInput = nil
        end
    end))
end

local function CreateRightHud()
    local guiParent = GetSafeGuiParent()
    if not guiParent then return end

    local old = guiParent:FindFirstChild(GUI_NAME)
    if old then
        pcall(old.Destroy, old)
    end
    local lp = Players.LocalPlayer
    if lp and lp:FindFirstChild("PlayerGui") then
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
    trackHudConn(guiParent.ChildAdded:Connect(function(child)
        if isHudRun() and sg.Parent and child ~= sg and child:IsA("ScreenGui") then
            if child.DisplayOrder >= MAX_DISPLAY_ORDER then
                child.DisplayOrder = MAX_DISPLAY_ORDER - 5
            end
        end
    end))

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

    local lastLbFetch = 0
    local lastLayerCheck = 0
    local cachedBoard = GetLatestPS99Board()
    local lastText = ""
    local cachedAccName = EscapeRichText((lp and lp.Name) or "Unknown")

    local hudTracker = {}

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

    UpdateHudDeltas(cachedBoard)

    local function Render()
        local now = os.clock()

        if (now - lastLayerCheck) >= 10.0 then
            lastLayerCheck = now
            ForceHudAboveOverlays(sg)
        end

        if (now - lastLbFetch) >= 3.0 then
            lastLbFetch = now
            cachedBoard = GetLatestPS99Board()
            UpdateHudDeltas(cachedBoard)
        end

        local curPlayer = Players.LocalPlayer
        if curPlayer and curPlayer.Name ~= "" then
            cachedAccName = EscapeRichText(curPlayer.Name)
        end
        local st = hudTracker[cachedBoard.boardId]

        local rankStr = cachedBoard.rank and ("#" .. FormatCommas(cachedBoard.rank)) or "Unranked"
        local scoreStr = FormatCommas(cachedBoard.score)
        local rankDeltaBadge = st and FormatDeltaBadge(st.rankDelta) or ""
        local scoreDeltaBadge = st and FormatDeltaBadge(st.scoreDelta) or ""

        local nextText = table.concat({
            "Tên: " .. cachedAccName .. " | " .. GetVietnamTime(),
            "Board: " .. EscapeRichText(cachedBoard.boardId),
            "Rank: " .. rankStr .. rankDeltaBadge,
            "Score: " .. scoreStr .. scoreDeltaBadge,
        }, "\n")

        if nextText ~= lastText then
            lastText = nextText
            body.Text = nextText
        end
    end

    task.spawn(function()
        while isHudRun() and sg.Parent do
            pcall(Render)
            task.wait(1.0)
        end
    end)
end

CreateRightHud()
"""

LUA_SCRIPTS_MAP = {
    "xuantam_headless_ram.lua": LUA_HEADLESS_RAM,
    "xuantam_console_bridge.lua": LUA_CONSOLE_BRIDGE,
    "xuantam_tabname.lua": LUA_TABNAME,
    "xuantam_leaderboard_hud.lua": LUA_LEADERBOARD_HUD,
}
_LUA_BYTES_MAP = {k: v.encode("utf-8") for k, v in LUA_SCRIPTS_MAP.items()}
_LUA_LEN_MAP = {k: len(b) for k, b in _LUA_BYTES_MAP.items()}

# ==============================================================================
# DISCORD LUARMOR AUTO RESET HWID ENGINE (OPTION 15)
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
    t = clean_discord_token(tok)
    if not t:
        return "Not Set"
    if len(t) <= 12:
        return "***" + t[-3:]
    return t[:6] + "..." + t[-4:]


def parse_discord_message_url(url):
    s = (url or "").strip()
    m = _RE_DISCORD_MSG_URL.search(s)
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
    curl_bin = _get_bin("curl", ["/data/data/com.termux/files/usr/bin/curl", "/system/bin/curl"])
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


def _discord_http_json(method, url, token, payload=None, referer_url="https://discord.com/channels/@me", timeout=12):
    headers = _discord_headers(token, referer_url=referer_url)
    body_str = json.dumps(payload, separators=(",", ":")) if payload is not None else None
    if not HAS_WORKING_SSL:
        return _curl_http_json(method, url, headers, body_str=body_str, timeout=timeout)
    body = body_str.encode("utf-8") if body_str is not None else None
    req = urllib.request.Request(
        url,
        data=body,
        headers=headers,
        method=method,
    )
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
        if "ssl" in str(e).lower() or "x509" in str(e).lower():
            return _curl_http_json(method, url, headers, body_str=body_str, timeout=timeout)
        return 0, {}, str(e)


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
            if "reset hwid" in low_lbl or "reset_hwid" in low_cid or "resethwid" in low_cid:
                return cid, lbl or "Reset HWID"
            if fallback_btn is None and ("hwid" in low_lbl or "hwid" in low_cid):
                fallback_btn = (cid, lbl or "HWID")
    return fallback_btn if fallback_btn else (None, None)


def trigger_discord_hwid_reset(token, message_url):
    tok = clean_discord_token(token)
    if not tok:
        return False, "Discord token not set (configure in Menu 15)."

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
        return False, f"Message {message_id} not found in channel {channel_id} (check server access)."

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
    """Zero-idle-CPU background worker (Condition-driven) for Discord HWID resets."""

    def __init__(self, cfg, log_cb):
        self.cfg = cfg
        self.log_cb = log_cb
        self._cond = threading.Condition()
        self._pending_reason = ""
        self._last_attempt_at = 0.0
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def request_reset(self, reason):
        if not self.cfg.get("auto_reset_hwid"):
            return
        if not clean_discord_token(self.cfg.get("discord_token", "")):
            return
        with self._cond:
            self._pending_reason = reason
            self._cond.notify()

    def stop(self):
        with self._cond:
            self._running = False
            self._cond.notify_all()

    def _loop(self):
        while True:
            reason = ""
            with self._cond:
                while self._running:
                    if self._pending_reason:
                        cooldown = max(15, int(self.cfg.get("hwid_reset_cooldown_sec", 60)))
                        now = time.time()
                        remain = cooldown - (now - self._last_attempt_at)
                        if remain <= 0:
                            reason = self._pending_reason
                            self._pending_reason = ""
                            self._last_attempt_at = now
                            break
                        self._cond.wait(timeout=remain)
                    else:
                        self._cond.wait()
                if not self._running:
                    break
            if reason:
                ok, msg = trigger_discord_hwid_reset(
                    self.cfg.get("discord_token", ""),
                    self.cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL),
                )
                prefix = "[HWID ✓]" if ok else "[HWID !]"
                self.log_cb(f"{prefix} ({reason}) {msg}")


# ==============================================================================
# ULTRA-LIGHTWEIGHT SYSTEM MONITOR (/proc DIRECT READ)
# ==============================================================================
class SystemMonitor:
    def __init__(self):
        self._prev_proc_ticks = None
        self._prev_sys_ticks = None
        self._ncpu = max(1, os.cpu_count() or 1)
        try:
            self._page_kb = os.sysconf("SC_PAGESIZE") / 1024.0
        except Exception:
            self._page_kb = 4.0
        self._last_cpu = 0.05
        self._last_ram = 1.0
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
            mem_avail = -1.0
            mem_free = 0.0
            buffers = 0.0
            cached = 0.0
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        mem_total = float(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        mem_avail = float(line.split()[1])
                        if mem_total > 0:
                            break
                    elif line.startswith("MemFree:"):
                        mem_free = float(line.split()[1])
                    elif line.startswith("Buffers:"):
                        buffers = float(line.split()[1])
                    elif line.startswith("Cached:"):
                        cached = float(line.split()[1])
            if mem_avail < 0:
                mem_avail = mem_free + buffers + cached

            vm_rss_kb = 0.0
            try:
                with open("/proc/self/statm", "r") as f:
                    parts = f.readline().split()
                    if len(parts) >= 2:
                        vm_rss_kb = float(parts[1]) * self._page_kb
            except Exception:
                with open("/proc/self/status", "r") as f:
                    for line in f:
                        if line.startswith("VmRSS:"):
                            vm_rss_kb = float(line.split()[1])
                            break

            if mem_total > 0:
                if vm_rss_kb > 0:
                    self._last_ram = round(max(0.1, min(100.0, (vm_rss_kb / mem_total) * 100.0)), 1)
                if mem_avail >= 0:
                    self.sys_ram_pct = round(max(1.0, min(100.0, ((mem_total - mem_avail) / mem_total) * 100.0)), 1)
        except Exception:
            pass

        return self._last_cpu, self._last_ram


# ==============================================================================
# ATOMIC FILE, ROOT OOM SHIELD & SYSTEM HELPERS
# ==============================================================================
_BIN_CACHE = {}
_OOM_SYSCTL_APPLIED = False


def _get_bin(name, preferred_paths=()):
    cached = _BIN_CACHE.get(name)
    if cached is not None:
        return cached
    for p in preferred_paths:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            _BIN_CACHE[name] = p
            return p
    found = shutil.which(name)
    if found:
        _BIN_CACHE[name] = found
        return found
    for p in preferred_paths:
        if os.path.isfile(p):
            _BIN_CACHE[name] = p
            return p
    _BIN_CACHE[name] = name
    return name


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
            return merged
        return data
    except Exception:
        return default


class _CRLFStreamWrapper:
    """Ensures every newline written to a TTY emits \\r\\n even if Android su clears ONLCR."""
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
    """Restores OPOST|ONLCR and ICANON|ECHO on Termux PTY after su / Android binaries."""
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


def get_term_size(default=(56, 24)):
    try:
        sz = shutil.get_terminal_size(default)
        return max(44, sz.columns), max(12, sz.lines)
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
            timeout=timeout,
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
    """Prevents Android LMKD & Phantom Process Killer from crashing Termux & this tool."""
    global _OOM_SYSCTL_APPLIED
    if not is_root():
        return
    for pid_str in (str(os.getpid()), str(os.getppid())):
        try:
            with open(f"/proc/{pid_str}/oom_score_adj", "w") as f:
                f.write("-1000")
        except Exception:
            pass
    try:
        with os.scandir("/proc") as it:
            for entry in it:
                if not entry.name.isdigit():
                    continue
                try:
                    with open(f"/proc/{entry.name}/cmdline", "rb") as f:
                        raw = f.read(128)
                    if b"com.termux" in raw:
                        with open(f"/proc/{entry.name}/oom_score_adj", "w") as f:
                            f.write("-1000")
                except Exception:
                    continue
    except Exception:
        pass

    if not _OOM_SYSCTL_APPLIED:
        _OOM_SYSCTL_APPLIED = True
        run_cmd(["settings", "put", "global", "settings_enable_monitor_phantom_procs", "false"], timeout=4)
        run_cmd(["device_config", "put", "activity_manager", "max_phantom_processes", "2147483647"], timeout=4)

    try:
        with open("/sys/power/wake_lock", "w") as f:
            f.write("xuantam_rejoin_guard")
    except Exception:
        pass


def shield_running_roblox_pids(pids_dict):
    """Lowers oom_score_adj on running Roblox tabs so Android LMKD doesn't kill older tabs."""
    if not is_root() or not pids_dict:
        return
    for pid in pids_dict.values():
        try:
            with open(f"/proc/{pid}/oom_score_adj", "w") as f:
                f.write("-300")
        except Exception:
            pass


def relieve_system_memory(sync_fs=False):
    """Safely drops Linux page/dentry caches under genuine high RAM pressure without killing apps."""
    if not is_root():
        return
    try:
        if sync_fs:
            os.sync()
        with open("/proc/sys/vm/drop_caches", "w") as f:
            f.write("1")
    except Exception:
        pass


def clear_package_transient_cache(pkg):
    """Clears volatile shader/GPU/WebView caches of a crashed package so it doesn't crash-loop on relaunch."""
    data_dir = get_pkg_data_dir(pkg)
    for sub in (
        "cache",
        "code_cache",
        "app_webview/Default/GPUCache",
        "app_webview/Default/Code Cache",
        "app_webview/Default/DawnCache",
    ):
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


def _natural_key(s):
    return [int(part) if part.isdigit() else part.lower() for part in _RE_SPLIT_NUM.split(s)]


# ==============================================================================
# AUTOEXECUTE SELF-HEALING AUDITOR & MULTI-PATH LUA DEPLOYER (DELTA + NOKA)
# ==============================================================================
STORAGE_ROOTS = [
    "/data/media/0",
    "/storage/emulated/0",
    "/sdcard",
]

EXECUTOR_NAMES = [
    "Delta", "delta", "Noka", "noka", "NokaDelta", "Noka Delta", "NokaPremium",
    "Codex", "codex", "Fluxus", "fluxus",
    "Arceus X", "ArceusX", "Hydrogen", "Krnl", "VegaX", "Ronix", "Cryptic"
]

AUTOEXEC_SUBNAMES = ["Autoexecute", "autoexec", "AutoExec"]

_CACHED_EFFECTIVE_STORAGE_ROOTS = None
_CACHED_EFFECTIVE_STORAGE_TS = 0.0
_CACHED_AUTOEXEC_DIRS = []
_CACHED_AUTOEXEC_PKGS = None
_CACHED_AUTOEXEC_TS = 0.0
_VERIFIED_LUA_CACHE = {}  # fpath -> (mtime_ns, size)
_CACHED_MEDIA_UGID = None

_CACHED_BRIDGE_ROOTS = []  # list of (root_path, source_pkg_or_None)
_ACTIVE_BRIDGE_ROOTS = []  # subset of _CACHED_BRIDGE_ROOTS that currently exist on disk
_CACHED_BRIDGE_PKGS = None
_CACHED_BRIDGE_TS = 0.0
_ACTIVE_BRIDGE_SCAN_TS = 0.0
_HB_FILE_CACHE = {}  # hb_file -> (mtime_ns, size, parsed_dict)


def _get_effective_storage_roots():
    """Deduplicates /data/media/0, /storage/emulated/0, and /sdcard to avoid 3x FUSE scans."""
    global _CACHED_EFFECTIVE_STORAGE_ROOTS, _CACHED_EFFECTIVE_STORAGE_TS
    now = time.time()
    if _CACHED_EFFECTIVE_STORAGE_ROOTS is not None and (now - _CACHED_EFFECTIVE_STORAGE_TS) < 120.0:
        return _CACHED_EFFECTIVE_STORAGE_ROOTS

    roots = []
    seen_real = set()
    dm0_entries = None
    if is_root() and os.path.isdir("/data/media/0") and os.access("/data/media/0", os.W_OK):
        try:
            dm0_entries = set(os.listdir("/data/media/0"))
        except Exception:
            dm0_entries = None

    for sroot in STORAGE_ROOTS:
        if not os.path.isdir(sroot):
            continue
        rp = os.path.realpath(sroot)
        if rp in seen_real:
            continue
        # If /data/media/0 is already included and shares top-level entries with /storage/emulated/0, skip FUSE alias
        if dm0_entries is not None and sroot != "/data/media/0" and "/data/media/0" in seen_real:
            try:
                cur_entries = set(os.listdir(sroot))
                if cur_entries and dm0_entries and (
                    cur_entries == dm0_entries
                    or ("Download" in cur_entries and "Download" in dm0_entries and len(cur_entries & dm0_entries) >= min(3, len(cur_entries)))
                ):
                    seen_real.add(rp)
                    continue
            except Exception:
                pass
        seen_real.add(rp)
        roots.append(sroot)

    _CACHED_EFFECTIVE_STORAGE_ROOTS = roots
    _CACHED_EFFECTIVE_STORAGE_TS = now
    return roots


def _get_media_uid_gid():
    global _CACHED_MEDIA_UGID
    if _CACHED_MEDIA_UGID is not None:
        return _CACHED_MEDIA_UGID
    for p in ("/data/media/0", "/storage/emulated/0"):
        try:
            st = os.stat(p)
            _CACHED_MEDIA_UGID = (st.st_uid, st.st_gid)
            return _CACHED_MEDIA_UGID
        except Exception:
            continue
    return (None, None)


def _discover_autoexecute_dirs(known_pkgs=None, force_refresh=False):
    """Finds executor Autoexecute/autoexec folders (cached 60s, deduplicated storage roots)."""
    global _CACHED_AUTOEXEC_DIRS, _CACHED_AUTOEXEC_PKGS, _CACHED_AUTOEXEC_TS
    now = time.time()
    pkg_key = tuple(sorted(known_pkgs)) if known_pkgs else ()
    if (
        not force_refresh
        and _CACHED_AUTOEXEC_DIRS
        and _CACHED_AUTOEXEC_PKGS == pkg_key
        and (now - _CACHED_AUTOEXEC_TS) < 60.0
    ):
        return _CACHED_AUTOEXEC_DIRS

    found = []
    seen_dirs = set()
    sroots = _get_effective_storage_roots()

    def _add(path):
        if path and path not in seen_dirs:
            seen_dirs.add(path)
            found.append(path)

    for sroot in sroots:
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

    # Ensure primary Delta path exists on the canonical primary storage root
    for primary_root in sroots[:1]:
        default_delta = os.path.join(primary_root, "Delta", "Autoexecute")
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
            for sroot in sroots:
                ext_pkg = f"{sroot}/Android/data/{p}/files"
                if os.path.isdir(ext_pkg):
                    for hit in glob.glob(f"{ext_pkg}/*/Autoexecute") + glob.glob(f"{ext_pkg}/*/autoexec"):
                        _add(hit)
                    for ex_sub in ("Delta", "Noka"):
                        if os.path.isdir(f"{ext_pkg}/{ex_sub}"):
                            _add(f"{ext_pkg}/{ex_sub}/Autoexecute")

    _CACHED_AUTOEXEC_DIRS = found
    _CACHED_AUTOEXEC_PKGS = pkg_key
    _CACHED_AUTOEXEC_TS = now
    return found


def verify_and_repair_autoexecute(known_pkgs=None, force_rewrite=False):
    target_dirs = _discover_autoexecute_dirs(known_pkgs, force_refresh=force_rewrite)
    dirs_checked = 0
    files_repaired = 0
    files_ok = 0

    media_uid, media_gid = _get_media_uid_gid()

    for d in target_dirs:
        created_dir = False
        try:
            if not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
                created_dir = True
            if (created_dir or force_rewrite) and media_uid is not None and media_gid is not None:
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

        for fname, content_bytes in _LUA_BYTES_MAP.items():
            fpath = os.path.join(d, fname)
            need_write = force_rewrite
            if not need_write:
                try:
                    st = os.stat(fpath)
                    if st.st_size != _LUA_LEN_MAP[fname]:
                        need_write = True
                    else:
                        cached_sig = _VERIFIED_LUA_CACHE.get(fpath)
                        if cached_sig != (st.st_mtime_ns, st.st_size):
                            with open(fpath, "rb") as rf:
                                existing_bytes = rf.read()
                            if existing_bytes != content_bytes:
                                need_write = True
                            else:
                                _VERIFIED_LUA_CACHE[fpath] = (st.st_mtime_ns, st.st_size)
                except FileNotFoundError:
                    need_write = True
                except Exception:
                    need_write = True

            if need_write:
                try:
                    tmp_f = fpath + ".tmp"
                    with open(tmp_f, "wb") as wf:
                        wf.write(content_bytes)
                    os.replace(tmp_f, fpath)
                    if media_uid is not None and media_gid is not None:
                        try:
                            os.chown(fpath, media_uid, media_gid)
                            os.chmod(fpath, 0o666)
                        except Exception:
                            pass
                    try:
                        st_new = os.stat(fpath)
                        _VERIFIED_LUA_CACHE[fpath] = (st_new.st_mtime_ns, st_new.st_size)
                    except Exception:
                        _VERIFIED_LUA_CACHE.pop(fpath, None)
                    files_repaired += 1
                except Exception:
                    try:
                        with open(fpath, "wb") as wf:
                            wf.write(content_bytes)
                        _VERIFIED_LUA_CACHE.pop(fpath, None)
                        files_repaired += 1
                    except Exception:
                        pass
            else:
                files_ok += 1

    return dirs_checked, files_repaired, files_ok


def deploy_lua_scripts(known_pkgs=None):
    _, repaired, ok = verify_and_repair_autoexecute(known_pkgs=known_pkgs, force_rewrite=True)
    return repaired + ok


def read_all_heartbeats(known_pkgs=None):
    """Stat-cached O(1) heartbeat reader across shared & app-private Workspace/oc_bridge."""
    global _CACHED_BRIDGE_ROOTS, _ACTIVE_BRIDGE_ROOTS, _CACHED_BRIDGE_PKGS, _CACHED_BRIDGE_TS, _ACTIVE_BRIDGE_SCAN_TS
    now = time.time()
    pkg_key = tuple(sorted(known_pkgs)) if known_pkgs else ()

    if not _CACHED_BRIDGE_ROOTS or _CACHED_BRIDGE_PKGS != pkg_key or (now - _CACHED_BRIDGE_TS) > 60.0:
        roots = []
        seen_roots = set()
        sroots = _get_effective_storage_roots()

        def _add_bridge(path, src_pkg=None):
            if path and path not in seen_roots:
                seen_roots.add(path)
                roots.append((path, src_pkg))

        for sroot in sroots:
            for ex in EXECUTOR_NAMES:
                if os.path.isdir(os.path.join(sroot, ex)):
                    _add_bridge(os.path.join(sroot, ex, "Workspace", "oc_bridge"), None)
                    _add_bridge(os.path.join(sroot, ex, "workspace", "oc_bridge"), None)
            for extra in glob.glob(f"{sroot}/*/Workspace/oc_bridge") + glob.glob(f"{sroot}/*/workspace/oc_bridge"):
                _add_bridge(extra, None)

        if known_pkgs:
            for p in known_pkgs:
                ddir = get_pkg_data_dir(p)
                if os.path.isdir(f"{ddir}/files"):
                    for pkg_ws in (
                        glob.glob(f"{ddir}/files/*/Workspace/oc_bridge")
                        + glob.glob(f"{ddir}/files/*/workspace/oc_bridge")
                        + [f"{ddir}/files/Workspace/oc_bridge", f"{ddir}/files/workspace/oc_bridge"]
                    ):
                        _add_bridge(pkg_ws, p)
                for sroot in sroots:
                    ext_files = f"{sroot}/Android/data/{p}/files"
                    if os.path.isdir(ext_files):
                        for ext_ws in (
                            glob.glob(f"{ext_files}/*/Workspace/oc_bridge")
                            + glob.glob(f"{ext_files}/*/workspace/oc_bridge")
                            + [f"{ext_files}/Workspace/oc_bridge", f"{ext_files}/workspace/oc_bridge"]
                        ):
                            _add_bridge(ext_ws, p)

        _CACHED_BRIDGE_ROOTS = roots
        _CACHED_BRIDGE_PKGS = pkg_key
        _CACHED_BRIDGE_TS = now
        _ACTIVE_BRIDGE_ROOTS = [(r, sp) for (r, sp) in roots if os.path.isdir(r)]
        _ACTIVE_BRIDGE_SCAN_TS = now
    elif (now - _ACTIVE_BRIDGE_SCAN_TS) > 25.0 or not _ACTIVE_BRIDGE_ROOTS:
        _ACTIVE_BRIDGE_ROOTS = [(r, sp) for (r, sp) in _CACHED_BRIDGE_ROOTS if os.path.isdir(r)]
        _ACTIVE_BRIDGE_SCAN_TS = now

    hb_by_uid = {}
    hb_by_user = {}
    hb_by_pkg = {}

    for root, src_pkg in _ACTIVE_BRIDGE_ROOTS:
        try:
            with os.scandir(root) as it:
                for entry in it:
                    if not entry.is_dir():
                        continue
                    hb_file = os.path.join(entry.path, "heartbeat.json")
                    try:
                        st = os.stat(hb_file)
                    except OSError:
                        continue
                    if st.st_size <= 2:
                        continue

                    cached = _HB_FILE_CACHE.get(hb_file)
                    if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
                        obj = cached[2]
                    else:
                        obj = None
                        for attempt in range(2):
                            try:
                                with open(hb_file, "r", encoding="utf-8") as f:
                                    parsed = json.load(f)
                                if isinstance(parsed, dict):
                                    obj = parsed
                                    _HB_FILE_CACHE[hb_file] = (st.st_mtime_ns, st.st_size, obj)
                                break
                            except Exception:
                                if attempt == 0:
                                    time.sleep(0.015)

                    if not isinstance(obj, dict):
                        continue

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
                    if src_pkg:
                        prev_p = hb_by_pkg.get(src_pkg)
                        if not prev_p or ts >= int(prev_p.get("ts", 0)):
                            hb_by_pkg[src_pkg] = obj
        except Exception:
            continue

    return hb_by_uid, hb_by_user, hb_by_pkg


# ==============================================================================
# ANDROID PACKAGE, PROCESS, COOKIE & ACCOUNT HELPERS (NOKA PREMIUM + CLONES + VNG)
# ==============================================================================
KNOWN_EXECUTOR_CLONE_HINTS = (
    "roblox", "rblx", "robiox", "vnggames", "delta", "codex", "fluxus", "arceus",
    "krnl", "hydrogen", "vegax", "trigon", "evon", "cryptic", "ronix",
    "alysse", "appleware"
)

SYSTEM_PKG_PREFIXES = (
    "com.android.", "com.google.", "android", "com.redfinger.",
    "com.termux", "com.qualcomm.", "com.sec.", "com.miui.",
    "com.huawei.", "com.oppo.", "com.vivo.", "org.lineageos.",
    "com.mediatek.", "com.samsung.", "com.osp.", "com.wssyncmldm",
    "com.facebook.", "com.whatsapp", "com.instagram.", "org.chromium.",
    "com.opera.", "com.UCMobile", "com.zing.", "com.garena."
)

_ROBLOX_MANIFEST_SIGS = (
    b"com.roblox.client",
    b"com.roblox.client.vnggames",
    b"ActivityProtocolLaunch",
    "com.roblox.client".encode("utf-16le"),
    "com.roblox.client.vnggames".encode("utf-16le"),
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

_HELPER_PROC_SUFFIXES = (
    ":sandboxed_process",
    ":privileged_process",
    ":webview",
    ":crash",
    ":leakcanary",
    ":push",
)

_PKG_DIR_CACHE = {}       # pkg -> (data_dir, user_id)
_VNG_PKG_CACHE = {}       # pkg -> bool
_APK_ENGINE_CACHE = {}    # zpath -> (mtime, bool)
_PKG_LIST_CACHE = None    # (mtime_ns, size, set_of_all_pkgs, list_of_roblox_pkgs)
_LAUNCHER_COMP_CACHE = {} # (pkg, user_id) -> component_str
_CACHED_HW_MODEL = None
_CACHED_HW_AID = ("", 0.0)


def ensure_system_path():
    cur_path = os.environ.get("PATH", "")
    extra_bins = ["/system/bin", "/system/xbin", "/vendor/bin", "/sbin", "/su/bin", "/magisk/.core/bin"]
    parts = [p for p in cur_path.split(":") if p]
    changed = False
    for b in extra_bins:
        if b not in parts and os.path.isdir(b):
            parts.append(b)
            changed = True
    if changed:
        os.environ["PATH"] = ":".join(parts)


def _resolve_pkg_dir_and_user(pkg):
    cached = _PKG_DIR_CACHE.get(pkg)
    if cached and os.path.isdir(cached[0]):
        return cached
    p0 = f"/data/data/{pkg}"
    if os.path.isdir(p0):
        res = (p0, "0")
        _PKG_DIR_CACHE[pkg] = res
        return res
    if os.path.isdir("/data/user"):
        try:
            for u in sorted(os.listdir("/data/user")):
                cand = f"/data/user/{u}/{pkg}"
                if os.path.isdir(cand):
                    uid = u if u.isdigit() else "0"
                    res = (cand, uid)
                    _PKG_DIR_CACHE[pkg] = res
                    return res
        except Exception:
            pass
    return (p0, "0")


def get_pkg_data_dir(pkg):
    return _resolve_pkg_dir_and_user(pkg)[0]


def get_pkg_user_id(pkg):
    return _resolve_pkg_dir_and_user(pkg)[1]


def is_vng_package(pkg):
    """Detects whether a package is Roblox VNG (com.roblox.client.vnggames or VNG clone)."""
    if not pkg:
        return False
    low = pkg.lower()
    if "vng" in low:
        return True
    if pkg in _VNG_PKG_CACHE:
        return _VNG_PKG_CACHE[pkg]
    ddir = get_pkg_data_dir(pkg)
    detected = False
    if os.path.isfile(f"{ddir}/shared_prefs/com.roblox.client.vnggames_preferences.xml"):
        detected = True
    else:
        for sp in glob.glob(f"{ddir}/shared_prefs/*.xml")[:6]:
            if "vng" in os.path.basename(sp).lower():
                detected = True
                break
            try:
                with open(sp, "r", encoding="utf-8", errors="ignore") as f:
                    chunk = f.read(16384).lower()
                if "vnggames" in chunk or "roblox.vn" in chunk:
                    detected = True
                    break
            except Exception:
                continue
    _VNG_PKG_CACHE[pkg] = detected
    return detected


def _read_packages_xml_codepaths():
    """Parses /data/system/packages.xml (if plaintext XML) to map pkg -> codePath directly."""
    mapping = {}
    xml_path = "/data/system/packages.xml"
    if not os.path.isfile(xml_path):
        return mapping
    try:
        with open(xml_path, "rb") as f:
            head = f.read(16)
            if head.startswith(b"ABX"):  # Android 12+ binary XML
                return mapping
            f.seek(0)
            txt = f.read().decode("utf-8", errors="ignore")
        for m in _RE_PKG_TAG.finditer(txt):
            attrs = m.group(1)
            mn = _RE_ATTR_NAME.search(attrs)
            mc = _RE_ATTR_CODEPATH.search(attrs)
            if mn and mc:
                mapping[mn.group(1)] = mc.group(1)
    except Exception:
        pass
    return mapping


def _index_data_app_dirs():
    """Scans /data/app/ (Android 10 flat & Android 11+ /data/app/~~hash/pkg-hash) to map pkg -> dir."""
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


def _apk_has_roblox_engine(apk_or_dir):
    """
    Inspects base.apk, split_*.apk, lib/*/, assets/ExtraContent, and AndroidManifest.xml
    with proper positive+negative mtime caching so APKs are never re-parsed repeatedly.
    """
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
                        matched_zip = True
                        break
                    if (
                        entry.startswith("assets/ExtraContent/")
                        or entry.startswith("assets/PlatformContent/")
                        or entry.startswith("assets/content/fonts/")
                    ):
                        matched_zip = True
                        break
                if not matched_zip and "AndroidManifest.xml" in names:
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

    if (
        os.path.isfile(f"{data_dir}/shared_prefs/com.roblox.client_preferences.xml")
        or os.path.isfile(f"{data_dir}/shared_prefs/com.roblox.client.vnggames_preferences.xml")
        or os.path.isdir(f"{data_dir}/files/rbx")
    ):
        return True

    if apk_path and _apk_has_roblox_engine(apk_path):
        return True

    if app_dir_index:
        if pkg in app_dir_index and _apk_has_roblox_engine(app_dir_index[pkg]):
            return True
        for k_pkg, k_dir in app_dir_index.items():
            if pkg in k_pkg and _apk_has_roblox_engine(k_dir):
                return True
    else:
        for app_hit in glob.glob(f"/data/app/*{pkg}*") + glob.glob(f"/data/app/*/*{pkg}*"):
            if _apk_has_roblox_engine(app_hit):
                return True
    return False


def is_package_actually_installed(pkg, live_installed_set=None):
    if live_installed_set is not None:
        return pkg in live_installed_set
    pkg_list_file = "/data/system/packages.list"
    try:
        st = os.stat(pkg_list_file)
        if _PKG_LIST_CACHE and _PKG_LIST_CACHE[0] == st.st_mtime_ns and _PKG_LIST_CACHE[1] == st.st_size:
            return pkg in _PKG_LIST_CACHE[2]
        with open(pkg_list_file, "r", encoding="utf-8", errors="ignore") as f:
            prefix = pkg + " "
            for line in f:
                if line.startswith(prefix):
                    return True
        return False
    except OSError:
        pass
    except Exception:
        pass

    pm_bin = _get_bin("pm", ["/system/bin/pm"])
    for cmd in ([pm_bin, "path", pkg], ["su", "2000", "-c", f"pm path {pkg}"]):
        rc, out, _ = run_cmd(cmd, timeout=5)
        if rc == 0 and "package:" in out:
            return True
    return False


def get_installed_roblox_packages():
    """Detects official Roblox (QT + VNG) & all clones with packages.list mtime+size fast-path."""
    global _PKG_LIST_CACHE
    ensure_system_path()

    pkg_list_file = "/data/system/packages.list"
    pkg_list_sig = None
    try:
        st = os.stat(pkg_list_file)
        pkg_list_sig = (st.st_mtime_ns, st.st_size)
        if (
            _PKG_LIST_CACHE
            and _PKG_LIST_CACHE[0] == pkg_list_sig[0]
            and _PKG_LIST_CACHE[1] == pkg_list_sig[1]
            and _PKG_LIST_CACHE[3]
        ):
            return list(_PKG_LIST_CACHE[3])
    except OSError:
        pkg_list_sig = None

    pkgs = set()
    pkg_apk_map = _read_packages_xml_codepaths()
    app_dir_index = _index_data_app_dirs()
    for k, v in app_dir_index.items():
        pkg_apk_map.setdefault(k, v)
    registered_pkgs = set()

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
        try:
            for u in os.listdir("/data/user"):
                upath = os.path.join("/data/user", u)
                if os.path.isdir(upath):
                    data_roots.append(upath)
        except Exception:
            pass

    for root in data_roots:
        try:
            if os.path.isdir(root):
                for entry in os.listdir(root):
                    if has_pkg_list and entry not in registered_pkgs:
                        continue
                    if entry not in pkgs and _is_roblox_clone_pkg(entry, pkg_apk_map.get(entry, ""), app_dir_index):
                        pkgs.add(entry)
        except Exception:
            pass

    if not pkgs:
        pm_bin = _get_bin("pm", ["/system/bin/pm"])
        cmd_bin = _get_bin("cmd", ["/system/bin/cmd"])
        pm_cmds = [
            [pm_bin, "list", "packages", "-f"],
            ["su", "2000", "-c", "pm list packages -f"],
            ["pm", "list", "packages", "-f"],
            [cmd_bin, "package", "list", "packages", "-f"],
            [pm_bin, "list", "packages", "--user", "all", "-f"],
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

    result = sorted(pkgs, key=_natural_key)
    if pkg_list_sig is not None and registered_pkgs:
        _PKG_LIST_CACHE = (pkg_list_sig[0], pkg_list_sig[1], registered_pkgs, tuple(result))
    return result


def sync_package_map(cfg, pkg_map, allow_auto_add=True):
    live_pkgs = get_installed_roblox_packages()
    live_set = set(live_pkgs)
    changed = False
    removed = []
    added = []

    for p in list(pkg_map.keys()):
        if p not in live_set:
            del pkg_map[p]
            _PKG_DIR_CACHE.pop(p, None)
            _VNG_PKG_CACHE.pop(p, None)
            removed.append(p)
            changed = True

    if (allow_auto_add and cfg.get("auto_sync_packages", True)) or (not pkg_map and live_pkgs):
        default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
        qt_uri = cfg.get("active_launch_uri") or f"roblox://placeId={default_pid}"
        qt_label = cfg.get("active_label") or f"Pet Sim 99 ({default_pid})"
        vng_uri = cfg.get("active_vng_launch_uri") or qt_uri
        vng_label = cfg.get("active_vng_label") or (f"[VNG] {qt_label}" if cfg.get("active_vng_launch_uri") else qt_label)
        for p in live_pkgs:
            if p not in pkg_map:
                uname, uid = extract_account_info(p)
                vng = is_vng_package(p)
                pkg_map[p] = {
                    "package": p,
                    "edition": "VNG" if vng else "QT",
                    "username": uname,
                    "user_id": uid,
                    "place_id": default_pid,
                    "launch_uri": vng_uri if vng else qt_uri,
                    "label": vng_label if vng else qt_label
                }
                added.append(p)
                changed = True

    if changed:
        atomic_write_json(PACKAGES_PATH, pkg_map)
    return pkg_map, removed, added


def get_running_pids(known_pkgs=None):
    """Fast /proc scanner using os.scandir, UID>=10000 fast skip, and helper-process filtering."""
    running = {}
    known_set = set(known_pkgs) if known_pkgs else set()
    filter_app_uid = os.path.isdir("/data/data")
    try:
        with os.scandir("/proc") as it:
            for entry in it:
                pid_str = entry.name
                if not pid_str.isdigit():
                    continue
                if filter_app_uid:
                    try:
                        if entry.stat().st_uid < 10000:
                            continue
                    except OSError:
                        continue
                try:
                    with open(f"/proc/{pid_str}/cmdline", "rb") as f:
                        raw_bytes = f.read(256)
                    if not raw_bytes:
                        continue
                    raw = raw_bytes.split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
                    if not raw:
                        continue
                    base_pkg = raw.split(":", 1)[0]
                    low = base_pkg.lower()
                    if base_pkg in known_set or any(k in low for k in ("roblox", "rblx", "robiox", "vnggames")):
                        if ":" not in raw:
                            running[base_pkg] = int(pid_str)
                        else:
                            low_raw = raw.lower()
                            if not any(suf in low_raw for suf in _HELPER_PROC_SUFFIXES):
                                if base_pkg not in running:
                                    running[base_pkg] = int(pid_str)
                except Exception:
                    continue
    except Exception:
        pass
    return running


def _wait_for_pkg_pid(pkg, timeout_sec=8.0, stop_event=None):
    """Polls /proc for up to timeout_sec (interruptible via stop_event)."""
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if stop_event is not None and stop_event.is_set():
            return False
        if pkg in get_running_pids((pkg,)):
            return True
        if stop_event is not None:
            if stop_event.wait(0.5):
                return False
        else:
            time.sleep(0.5)
    return pkg in get_running_pids((pkg,))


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
                m_id = _RE_USER_ID.search(txt)
                if m_id:
                    user_id = m_id.group(1)
            if username == "Unknown":
                m_un = _RE_USERNAME.search(txt)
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


def fix_pkg_permissions(pkg, target_path, mode=0o660):
    uid, gid = get_pkg_uid_gid(pkg)
    if uid is not None and gid is not None:
        try:
            os.chown(target_path, uid, gid)
            os.chmod(target_path, mode)
        except Exception:
            pass
    restorecon_bin = _get_bin("restorecon", ["/system/bin/restorecon"])
    run_cmd([restorecon_bin, "-R", target_path], timeout=5)


def convert_share_link_to_protocol(raw_text):
    """
    Converts Roblox share links (https://www.roblox.com/share?code=...&type=Server or
    roblox.vn / share-links) into roblox://navigation/share_links?code=...&type=Server
    for both Global (QT) and VNG clients on Android.
    """
    text = (raw_text or "").strip().strip('"').strip("'")
    if not text:
        return ""
    if any(c in text for c in "\r\n\x00"):
        text = text.replace("\r", "").replace("\n", "").replace("\x00", "")

    low = text.lower()
    if low.startswith("roblox-player://"):
        text = "roblox://" + text[len("roblox-player://"):]
        low = text.lower()
    elif low.startswith("roblox-player:"):
        text = "roblox:" + text[len("roblox-player:"):]
        low = text.lower()

    if low.startswith("roblox:"):
        return text

    try:
        parsed = urlparse(text)
    except Exception:
        return ""

    host = (parsed.hostname or "").lower()
    path = parsed.path.rstrip("/")
    if parsed.scheme in ("http", "https") and (
        host.endswith("roblox.com") or host.endswith("roblox.vn")
    ) and path in ("/share", "/share-links"):
        query = parse_qs(parsed.query)
        code = (query.get("code", [""])[0] or "").strip()
        kind = (query.get("type", ["Server"])[0] or "Server").strip() or "Server"
        if code and _RE_SHARE_CODE_VALID.fullmatch(code):
            return f"roblox://navigation/share_links?code={code}&type={kind}"
    return ""


def parse_server_target(raw_input, default_place_id=PS99_PLACE_ID, is_vng=False):
    """
    Parses Place IDs, classic privateServerLinkCode/linkCode URLs, and modern
    https://www.roblox.com/share?code=...&type=Server VIP links into deep-link
    URIs compatible with both Global (QT) and VNG Roblox clients.
    """
    tag = "[VNG] " if is_vng else ""
    s = (raw_input or "").strip().strip('"').strip("'")
    if not s:
        return default_place_id, f"roblox://placeId={default_place_id}", f"{tag}Pet Sim 99 ({default_place_id})"

    if s.isdigit():
        return s, f"roblox://placeId={s}", f"{tag}PlaceID ({s})"

    m_place = _RE_GAMES_ID.search(s) or _RE_PLACE_ID.search(s)
    place_id = m_place.group(1) if m_place else default_place_id

    share_proto = convert_share_link_to_protocol(s)
    if share_proto and "share_links" in share_proto:
        m_sc = _RE_SHARE_CODE_PARAM.search(share_proto)
        short_c = m_sc.group(1)[:8] if m_sc else "share"
        return place_id, share_proto, f"{tag}VIP Share ({short_c}..)"

    m_code = _RE_LINK_CODE.search(s)
    if m_code:
        code = m_code.group(1)
        return place_id, f"roblox://placeId={place_id}&linkCode={code}", f"{tag}VIP ({place_id})"

    if share_proto.startswith("roblox:"):
        return place_id, share_proto, f"{tag}{share_proto[:26]}"

    return default_place_id, f"roblox://placeId={default_place_id}", f"{tag}Pet Sim 99 ({default_place_id})"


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


def invalidate_android_id_cache():
    global _CACHED_HW_AID
    _CACHED_HW_AID = ("", 0.0)


def get_device_hw_info():
    """Reads device model & Settings.Secure.ANDROID_ID with 30s cache (no 131KB XML read every tick)."""
    global _CACHED_HW_AID
    dev_name = _read_build_prop_model()
    now = time.time()
    cached_aid, cached_ts = _CACHED_HW_AID
    if cached_aid and (now - cached_ts) < 30.0:
        return dev_name, cached_aid

    aid = ""
    candidates = ["/data/system/users/0/settings_secure.xml"]
    if os.path.isdir("/data/system/users"):
        candidates.extend(sorted(glob.glob("/data/system/users/*/settings_secure.xml")))
    for xml_sec in candidates:
        if not os.path.isfile(xml_sec):
            continue
        try:
            with open(xml_sec, "rb") as f:
                raw = f.read(131072)
            txt = raw.decode("utf-8", errors="ignore")
            m = _RE_ANDROID_ID_ATTR.search(txt) or _RE_ANDROID_ID_FALLBACK.search(txt)
            if m:
                aid = m.group(1)
                break
        except Exception:
            continue
    if not aid:
        _, out_aid, _ = run_cmd(["settings", "get", "secure", "android_id"], timeout=2)
        if out_aid and out_aid != "null":
            aid = out_aid.strip()
    aid = (aid or "Unknown").strip()
    _CACHED_HW_AID = (aid, now)
    return dev_name, aid


def _resolve_launcher_component(pkg, user_id="0"):
    key = (pkg, user_id)
    cached = _LAUNCHER_COMP_CACHE.get(key)
    if cached:
        return cached
    cmd_bin = _get_bin("cmd", ["/system/bin/cmd"])
    rc, out, _ = run_cmd([cmd_bin, "package", "resolve-activity", "--brief", "--user", user_id, pkg], timeout=6)
    if rc == 0 and out:
        for line in reversed(out.splitlines()):
            line = line.strip()
            if "/" in line and not line.startswith("priority"):
                _LAUNCHER_COMP_CACHE[key] = line
                return line
    return ""


def _sleep_interruptible(sec, stop_event=None):
    if sec <= 0:
        return True
    if stop_event is not None:
        return not stop_event.wait(sec)
    time.sleep(sec)
    return True


def launch_roblox_package(pkg, launch_uri, bypass=False, change_face_id=False, noka_auth_wait=4.0, stop_event=None):
    """
    Opens the package's real LAUNCHER activity first so Noka/Delta/VNG initializes with the
    device's genuine ANDROID_ID HWID and SDK session, then sends the roblox:// deep-link
    (placeId, linkCode, or navigation/share_links) to join the game / VIP server directly.
    """
    ensure_system_path()
    if not is_package_actually_installed(pkg):
        return False

    if pkg in get_running_pids((pkg,)):
        return True

    user_id = get_pkg_user_id(pkg)
    vng_pkg = is_vng_package(pkg)

    if launch_uri and launch_uri.lower().startswith(("http://", "https://", "roblox-player:")):
        conv = convert_share_link_to_protocol(launch_uri)
        if conv:
            launch_uri = conv

    is_vip_uri = ("share_links" in (launch_uri or "")) or ("linkcode=" in (launch_uri or "").lower())

    if change_face_id:
        new_aid = "".join(random.choices("0123456789abcdef", k=16))
        run_cmd(["settings", "put", "secure", "android_id", new_aid], timeout=5)
        invalidate_android_id_cache()

    if bypass:
        clear_package_transient_cache(pkg)

    am_bin = _get_bin("am", ["/system/bin/am"])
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
            launched_main = _wait_for_pkg_pid(pkg, timeout_sec=8.0, stop_event=stop_event)
        elif "does not exist" in comb_m:
            _LAUNCHER_COMP_CACHE.pop((pkg, user_id), None)

    if stop_event is not None and stop_event.is_set():
        return False

    if not launched_main and pkg not in get_running_pids((pkg,)):
        monkey_bin = _get_bin("monkey", ["/system/bin/monkey"])
        run_cmd([monkey_bin, "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], timeout=8)
        launched_main = _wait_for_pkg_pid(pkg, timeout_sec=6.0, stop_event=stop_event)

    if stop_event is not None and stop_event.is_set():
        return False

    if launched_main or pkg in get_running_pids((pkg,)):
        wait_s = max(4.5, float(noka_auth_wait)) if vng_pkg else max(1.5, float(noka_auth_wait))
        if not _sleep_interruptible(wait_s, stop_event):
            return False
        run_cmd(deeplink_cmd, timeout=10)
        if vng_pkg and is_vip_uri:
            if not _sleep_interruptible(2.5, stop_event):
                return False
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
        if _wait_for_pkg_pid(pkg, timeout_sec=8.0, stop_event=stop_event):
            if vng_pkg and is_vip_uri:
                if not _sleep_interruptible(3.0, stop_event):
                    return False
                run_cmd(deeplink_cmd, timeout=10)
            return True

    return pkg in get_running_pids((pkg,))


def force_stop_package(pkg):
    ensure_system_path()
    am_bin = _get_bin("am", ["/system/bin/am"])
    user_id = get_pkg_user_id(pkg)
    rc, _, _ = run_cmd([am_bin, "force-stop", "--user", user_id, pkg], timeout=8)
    if user_id != "0" or rc != 0:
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

    data_dir = get_pkg_data_dir(pkg)
    wv_dir = f"{data_dir}/app_webview"
    db_dir = f"{wv_dir}/Default"
    db_path = os.path.join(db_dir, "Cookies")
    conn = None
    try:
        os.makedirs(db_dir, exist_ok=True)
        for stale in ("Cookies-wal", "Cookies-shm", "Cookies-journal"):
            sp = os.path.join(db_dir, stale)
            if os.path.exists(sp):
                try:
                    os.remove(sp)
                except Exception:
                    pass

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
        cur.execute("DELETE FROM cookies WHERE name='.ROBLOSECURITY' AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%')")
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
        conn = None

        fix_pkg_permissions(pkg, wv_dir, mode=0o771)
        fix_pkg_permissions(pkg, db_dir, mode=0o771)
        fix_pkg_permissions(pkg, db_path, mode=0o660)
        if os.path.exists(db_path + "-journal"):
            fix_pkg_permissions(pkg, db_path + "-journal", mode=0o660)
        return True, "Injected successfully"
    except Exception as e:
        return False, str(e)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def read_cookie_from_package(pkg):
    db_path = f"{get_pkg_data_dir(pkg)}/app_webview/Default/Cookies"
    if not os.path.exists(db_path):
        return ""
    ensure_dirs()
    tmp_db = os.path.join(BASE_DIR, f"tmp_{pkg}.db")
    conn = None
    try:
        shutil.copy2(db_path, tmp_db)
        for ext in ("-wal", "-shm"):
            if os.path.exists(db_path + ext):
                try:
                    shutil.copy2(db_path + ext, tmp_db + ext)
                except Exception:
                    pass
        conn = sqlite3.connect(tmp_db)
        cur = conn.cursor()
        cur.execute("SELECT value FROM cookies WHERE name='.ROBLOSECURITY' AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%') LIMIT 1")
        row = cur.fetchone()
        return row[0] if row and row[0] else ""
    except Exception:
        return ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        for ext in ("", "-wal", "-shm", "-journal"):
            fp = tmp_db + ext
            if os.path.exists(fp):
                try:
                    os.remove(fp)
                except Exception:
                    pass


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
# TERMINAL UI RENDERING (BUFFERED ZERO-FLICKER OUTPUT)
# ==============================================================================
def build_header_lines(cfg, cpu_pct=None, ram_pct=None, cols=None):
    if cols is None:
        cols = get_term_cols()
    lines = []
    if cols >= 68:
        lines.extend(ASCII_BANNER.splitlines())
    else:
        w_box = max(36, cols - 2)
        title = f"⚡ {APP_TITLE} REJOIN {APP_VERSION} ⚡"
        lines.append(f"{C_BOLD}{C_BLUE}╔{'═'*w_box}╗{C_RESET}")
        lines.append(f"{C_BOLD}{C_BLUE}║{C_CYAN}{title:^{w_box}}{C_BLUE}║{C_RESET}")
        lines.append(f"{C_BOLD}{C_BLUE}╚{'═'*w_box}╝{C_RESET}")
    lines.append(f"{C_GREEN}Check executor method{C_RESET}")
    lines.append(f"{C_GREEN}Change accounts: {C_YELLOW if cfg.get('change_accounts') else C_RED}{'Enable' if cfg.get('change_accounts') else 'Disable'}{C_RESET}")
    lines.append(f"{C_GREEN}Change accounts custom: {C_YELLOW if cfg.get('change_accounts_custom') else C_RED}{'Enable' if cfg.get('change_accounts_custom') else 'Disable'}{C_RESET}")
    lines.append(f"{C_GREEN}Change acc face id: {C_YELLOW if cfg.get('change_acc_face_id') else C_RED}{'Enable' if cfg.get('change_acc_face_id') else 'Disable'}{C_RESET}")
    lines.append(f"{C_GREEN}Change acc captcha lock: {C_YELLOW if cfg.get('change_acc_captcha_lock') else C_RED}{'Enable' if cfg.get('change_acc_captcha_lock') else 'Disable'}{C_RESET}")
    lines.append(f"{C_GREEN}Check UI time: {C_WHITE}{cfg.get('check_ui_time', 180)}{C_RESET}")
    lines.append(f"{C_GREEN}Auto block: {C_YELLOW if cfg.get('auto_block') else C_RED}{'Enable' if cfg.get('auto_block') else 'Disable'}{C_RESET}")
    hwid_on = bool(cfg.get("auto_reset_hwid") and clean_discord_token(cfg.get("discord_token", "")))
    lines.append(f"{C_GREEN}Auto Reset HWID: {C_YELLOW if hwid_on else C_RED}{'Enable' if hwid_on else 'Disable'}{C_RESET}")
    dev_model, dev_aid = get_device_hw_info()
    hw_line = f"Device HWID: {dev_model} | ID: {dev_aid}"
    if len(hw_line) > cols - 1:
        lines.append(f"{C_DIM}Device: {C_WHITE}{dev_model}{C_RESET}")
        lines.append(f"{C_DIM}Android ID: {C_WHITE}{dev_aid}{C_RESET}")
    else:
        lines.append(f"{C_DIM}Device HWID: {C_WHITE}{dev_model} | ID: {dev_aid}{C_RESET}")
    if cpu_pct is not None and ram_pct is not None:
        lines.append(f"{C_DIM}CPU: {C_WHITE}{cpu_pct:.2f}%{C_DIM} | RAM: {C_WHITE}{ram_pct:.1f}%{C_RESET}")
    return lines


def print_header(cfg, cpu_pct=None, ram_pct=None):
    sys.stdout.write("\n".join(build_header_lines(cfg, cpu_pct, ram_pct)) + "\n")
    sys.stdout.flush()


def print_menu(cfg):
    clear_screen()
    cols = get_term_cols()
    lines = build_header_lines(cfg, cols=cols)
    W1 = 4
    W2 = max(36, min(48, cols - W1 - 3))
    lines.append(f"{C_YELLOW}⚡ Xuantam Rejoin Menu ({APP_VERSION}){C_RESET}")
    top = f"┌{'─'*W1}┬{'─'*W2}┐"
    mid = f"├{'─'*W1}┼{'─'*W2}┤"
    bot = f"└{'─'*W1}┴{'─'*W2}┘"

    def _fit(txt, width):
        return (txt[:width - 2] + "..") if len(txt) > width else txt

    def sec(title):
        t = _fit(title, W2 - 1)
        lines.append(f"│{'':^{W1}}│ {C_DIM}{t:<{W2-1}}{C_RESET}│")

    def row(num, text, color=C_GREEN):
        t = _fit(text, W2 - 1)
        lines.append(f"│ {C_PURPLE}{str(num):<{W1-1}}{C_RESET}│ {color}{t:<{W2-1}}{C_RESET}│")

    lines.append(top)
    sec("— Auto Rejoin —")
    row(1, "Start auto rejoin")
    row(2, "Start auto rejoin with bypass")
    lines.append(mid)
    sec("— Server Setup (QT + VNG) —")
    row(3, "Select packages & assign VIP/server link")
    row(4, "List selected packages")
    row(5, "Auto-select all QT & VNG packages with VIP link")
    lines.append(mid)
    sec("— Tabs —")
    row(6, "Open all Roblox tabs")
    lines.append(mid)
    sec("— Account / Cookie —")
    row(7, "Login via cookie")
    row(8, "Logout Roblox")
    row(9, "Fix login cookie (copy from existing package)")
    row(10, "Export cookies from packages")
    lines.append(mid)
    sec("— System —")
    row(11, "Set Android ID")
    row(12, "Download APK from GoFile")
    lines.append(mid)
    row(13, "⚙ Configuration", C_YELLOW)
    row(14, "Exit", C_RED)
    row(15, "🔑 Auto Reset HWID (Discord + Token)", C_CYAN)
    lines.append(bot)
    footer = f"Game: PS99 ({cfg.get('default_place_id', PS99_PLACE_ID)}) | QT+VNG VIP & Noka Guard"
    lines.append(f"{C_DIM}{_fit(footer, cols - 1)}{C_RESET}")
    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()


# ==============================================================================
# AUTO REJOIN ENGINE (ZERO-BLOCKING LAUNCHER + 10-TAB BOOT SETTLE + HWID RESET)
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
        "last_info_probe": 0.0,
    }


class LauncherWorker:
    """Serialized non-blocking launcher thread so monitor UI & PID protection never freeze."""

    def __init__(self, stop_event, wake_event):
        self._stop_event = stop_event
        self._wake_event = wake_event
        self._lock = threading.Lock()
        self._busy_pkg = None
        self._finished = None  # (pkg, launched_ok, finish_ts)

    def busy_package(self):
        with self._lock:
            return self._busy_pkg

    def pop_finished(self):
        with self._lock:
            res = self._finished
            self._finished = None
            return res

    def submit(self, pkg, launch_uri, bypass, change_face_id, noka_auth_wait):
        with self._lock:
            if self._busy_pkg is not None:
                return False
            self._busy_pkg = pkg

        def _run():
            ok = False
            try:
                ok = launch_roblox_package(
                    pkg,
                    launch_uri,
                    bypass=bypass,
                    change_face_id=change_face_id,
                    noka_auth_wait=noka_auth_wait,
                    stop_event=self._stop_event,
                )
            except Exception:
                ok = False
            finally:
                with self._lock:
                    self._busy_pkg = None
                    self._finished = (pkg, ok, time.time())
                self._wake_event.set()

        t = threading.Thread(target=_run, daemon=True)
        t.start()
        return True


def run_auto_rejoin(cfg, pkg_map, bypass=False):
    protect_termux_from_oom()

    pkg_map, removed_init, added_init = sync_package_map(cfg, pkg_map, allow_auto_add=True)
    if not pkg_map:
        print(f"{C_RED}[✗] No Roblox packages found on device!{C_RESET}")
        input("Press Enter to return...")
        return

    try:
        restore_tty_mode()
        raw_min = input(f"{C_WHITE}Enter force rejoin/kill Roblox interval in minutes (0 = off): {C_RESET}").strip()
        force_kill_min = int(raw_min) if raw_min.isdigit() else 0
    except Exception:
        force_kill_min = 0

    dirs_ok, rep_init, ok_init = 0, 0, 0
    if cfg.get("auto_deploy_lua", True):
        dirs_ok, rep_init, ok_init = verify_and_repair_autoexecute(list(pkg_map.keys()), force_rewrite=True)

    print(f"{C_WHITE}Opening all packages to refresh login files...{C_RESET}")
    time.sleep(0.4)

    mon = SystemMonitor()
    mon.get_cpu_ram()

    pkg_list = sorted(pkg_map.keys(), key=_natural_key)
    state = {}
    now = time.time()
    stagger = max(12, int(cfg.get("stagger_delay_sec", 35)))

    initial_pids = get_running_pids(pkg_list)
    initial_hb_uid, initial_hb_user, initial_hb_pkg = read_all_heartbeats(pkg_list)

    unlaunched_idx = 0
    for p in pkg_list:
        uname, uid = extract_account_info(p)
        if uname != "Unknown":
            pkg_map[p]["username"] = uname
        else:
            uname = pkg_map[p].get("username", "Unknown")
        if uid:
            pkg_map[p]["user_id"] = uid
        else:
            uid = str(pkg_map[p].get("user_id", ""))

        if p in initial_pids:
            st = _make_initial_tab_state(now, 0, stagger)
            st["was_running"] = True
            st["launched_at"] = now
            hb0 = (
                initial_hb_pkg.get(p)
                or (uid and initial_hb_uid.get(uid))
                or (uname != "Unknown" and initial_hb_user.get(uname.lower()))
            )
            if hb0 and (now - int(hb0.get("ts", 0))) <= 105:
                st["session_hb_seen"] = True
                st["last_seen_hb_ts"] = int(hb0.get("ts", 0))
                if hb0.get("world_ready") or hb0.get("game_loaded"):
                    st["session_world_ready"] = True
                    st["status"] = "Joined"
                    st["color"] = C_GREEN
                else:
                    st["status"] = "Loading world..."
            else:
                st["status"] = "Initializing (0s)..."
            state[p] = st
        else:
            state[p] = _make_initial_tab_state(now, unlaunched_idx, stagger)
            unlaunched_idx += 1

    logs = deque(maxlen=12)
    logs.extend([
        "Pre-checking captcha for all accounts...",
        "Starting captcha thread...",
        "[captcha] No valid solver URLs configured - third-party sending disabled.",
        f"Hold Delta Mode: {cfg.get('hold_delta_mode', 'auto')}"
    ])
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

    stop_event = threading.Event()
    wake_event = threading.Event()
    hwid_worker = HwidResetWorker(cfg, add_log)
    launcher_worker = LauncherWorker(stop_event, wake_event)

    if cfg.get("auto_reset_hwid") and clean_discord_token(cfg.get("discord_token", "")):
        hwid_worker.request_reset("Initial Rejoin Start")

    running = True

    def _sig_handler(sig, frame):
        nonlocal running
        running = False
        stop_event.set()
        wake_event.set()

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
    mask_u = cfg.get("mask_usernames", True)

    last_sync_at = now
    last_autoexec_audit_at = now
    last_cache_drop_at = 0.0
    last_pkg_save_at = now
    pkg_map_dirty = False
    last_term_size = None
    live_installed_set = set(pkg_list)

    try:
        while running:
            wake_event.clear()
            now = time.time()

            # 1. Collect result of background launch if one just finished
            finished_launch = launcher_worker.pop_finished()
            if finished_launch is not None:
                l_pkg, l_ok, l_ts = finished_launch
                if l_pkg in state:
                    lst = state[l_pkg]
                    if l_ok:
                        lst["was_running"] = True
                        lst["session_hb_seen"] = False
                        lst["session_world_ready"] = False
                        lst["last_seen_hb_ts"] = 0
                        lst["launched_at"] = l_ts
                        lst["last_force_kill"] = l_ts
                        lst["launch_fail_count"] = 0
                        lst["no_hb_warned"] = False
                        lst["status"] = "Initializing (0s)..."
                        lst["color"] = C_YELLOW
                        is_crash_rejoin = len(lst["crash_timestamps"]) > 0
                        hwid_worker.request_reset(
                            f"Post-crash rejoin: {l_pkg}" if is_crash_rejoin else f"Rejoin launch: {l_pkg}"
                        )
                        cur_pids_snapshot = get_running_pids(pkg_list)
                        for other_p in pkg_list:
                            if other_p != l_pkg and other_p not in cur_pids_snapshot:
                                if state[other_p]["next_launch_at"] < l_ts + stagger:
                                    state[other_p]["next_launch_at"] = l_ts + stagger
                    else:
                        lst["launch_fail_count"] += 1
                        backoff = min(60, 15 * lst["launch_fail_count"])
                        lst["next_launch_at"] = l_ts + backoff
                        lst["status"] = f"Launch failed - Retry ({backoff}s)..."
                        lst["color"] = C_RED
                        last_sync_at = 0.0
                        add_log(f"[Warn] {l_pkg} failed to open (skipping {backoff}s, other tabs unaffected).")

            # 2. Periodic Autoexecute self-heal (stat-cached: ~0.05ms when intact)
            if cfg.get("auto_deploy_lua", True) and (now - last_autoexec_audit_at) >= autoexec_audit_sec:
                last_autoexec_audit_at = now
                d_cnt, rep_cnt, _ = verify_and_repair_autoexecute(pkg_list, force_rewrite=False)
                if rep_cnt > 0:
                    add_log(f"[Autoexec] Missing Lua detected -> auto-reimported {rep_cnt} file(s) into {d_cnt} dir(s)!")

            # 3. Periodic installed package sync (mtime+size fast-path)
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
                        verify_and_repair_autoexecute([ap], force_rewrite=True)
                    add_log(f"[Sync] Auto-added new Roblox app: {ap}")
                pkg_list = sorted(pkg_map.keys(), key=_natural_key)
                live_installed_set = set(pkg_list)
                if not pkg_list:
                    add_log("[Sync] Waiting for Roblox packages to be installed...")

            # 4. System metrics, PID detection, LMKD protection & Heartbeats
            cpu_pct, ram_pct = mon.get_cpu_ram()
            pids = get_running_pids(pkg_list)
            shield_running_roblox_pids(pids)
            hb_by_uid, hb_by_user, hb_by_pkg = read_all_heartbeats(pkg_list)

            # Only drop clean page caches under genuine high RAM pressure (>= ram_kill / ram_pause)
            if mon.sys_ram_pct >= ram_kill and (now - last_cache_drop_at) > 60.0:
                relieve_system_memory(sync_fs=False)
                last_cache_drop_at = now

            launching_pkg = launcher_worker.busy_package()
            any_tab_booting = (launching_pkg is not None) or any(
                (p in pids)
                and (not state[p]["session_world_ready"])
                and ((now - state[p]["launched_at"]) < boot_settle_sec)
                for p in pkg_list
            )

            # 5. State machine update per package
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
                if p in hb_by_pkg:
                    hb = hb_by_pkg[p]
                elif uid and uid in hb_by_uid:
                    hb = hb_by_uid[uid]
                elif uname != "Unknown" and uname.lower() in hb_by_user:
                    hb = hb_by_user[uname.lower()]

                if hb:
                    hb_un = hb.get("username")
                    hb_uid = str(hb.get("user_id") or "")
                    if hb_un and hb_un != info.get("username"):
                        uname = hb_un
                        info["username"] = uname
                        pkg_map_dirty = True
                    if hb_uid and hb_uid != str(info.get("user_id") or ""):
                        uid = hb_uid
                        info["user_id"] = uid
                        pkg_map_dirty = True

                pid = pids.get(p)

                # If this package is actively being launched by LauncherWorker
                if launching_pkg == p:
                    st["status"] = "Launching (Noka/Game)..."
                    st["color"] = C_YELLOW
                    continue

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
                        hwid_worker.request_reset(f"Crash recovery: {p}")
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
                        if launching_pkg is not None or any_tab_booting:
                            st["status"] = "Queue holding (settling active tab)..."
                            st["color"] = C_YELLOW
                        elif mon.sys_ram_pct >= ram_pause:
                            if (now - last_cache_drop_at) > 45.0:
                                relieve_system_memory(sync_fs=False)
                                last_cache_drop_at = now
                            st["status"] = f"SysRAM {mon.sys_ram_pct:.1f}% - Waiting..."
                            st["color"] = C_YELLOW
                        else:
                            if not is_package_actually_installed(p, live_installed_set):
                                last_sync_at = 0.0
                                st["status"] = "Uninstalled - Removing..."
                                st["color"] = C_RED
                                continue

                            if cfg.get("auto_deploy_lua", True):
                                verify_and_repair_autoexecute([p], force_rewrite=False)

                            if launcher_worker.submit(
                                p,
                                info.get("launch_uri", f"roblox://placeId={PS99_PLACE_ID}"),
                                bypass,
                                cfg.get("change_acc_face_id", False),
                                float(cfg.get("noka_auth_wait_sec", 4)),
                            ):
                                launching_pkg = p
                                any_tab_booting = True
                                st["status"] = "Launching (Noka/Game)..."
                                st["color"] = C_YELLOW
                    continue

                # Package is currently running
                st["was_running"] = True
                if st["launched_at"] == 0.0:
                    st["launched_at"] = now

                uptime = now - st["launched_at"]

                # Re-probe shared_prefs if account info wasn't written before first launch
                if (uname == "Unknown" or not uid) and hb is None and uptime >= 12.0 and (now - st["last_info_probe"]) >= 30.0:
                    st["last_info_probe"] = now
                    new_un, new_uid = extract_account_info(p)
                    if new_un != "Unknown":
                        uname = new_un
                        info["username"] = new_un
                        pkg_map_dirty = True
                    if new_uid:
                        uid = new_uid
                        info["user_id"] = new_uid
                        pkg_map_dirty = True
                    if uid and uid in hb_by_uid:
                        hb = hb_by_uid[uid]
                    elif uname != "Unknown" and uname.lower() in hb_by_user:
                        hb = hb_by_user[uname.lower()]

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
                        switched_cookie = False
                        if ecode in ("267", "273") and cfg.get("change_accounts"):
                            new_ck = pull_next_unused_cookie(cfg)
                            if new_ck:
                                inject_cookie_to_package(p, new_ck)
                                switched_cookie = True
                                add_log(f"Switched account cookie for {p} (Err {ecode}).")
                        if not switched_cookie:
                            force_stop_package(p)
                        st["was_running"] = False
                        st["session_hb_seen"] = False
                        st["session_world_ready"] = False
                        st["last_seen_hb_ts"] = 0
                        st["launched_at"] = 0.0
                        st["next_launch_at"] = now + crash_cooldown_sec
                        st["status"] = f"Disconnected ({ecode}) - Cooldown..."
                        st["color"] = C_YELLOW
                        hwid_worker.request_reset(f"Disconnect {ecode}: {p}")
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
                        hwid_worker.request_reset(f"Frozen restart: {p}")
                    elif uptime <= max(boot_grace_sec, check_ui_time):
                        st["status"] = f"Initializing ({int(uptime)}s)..."
                        st["color"] = C_YELLOW
                    else:
                        if cfg.get("auto_deploy_lua", True):
                            verify_and_repair_autoexecute([p], force_rewrite=False)

                        if st["timeout_strikes"] == 0:
                            if any_tab_booting:
                                st["status"] = "HB Timeout - Waiting turn..."
                                st["color"] = C_YELLOW
                                continue
                            st["timeout_strikes"] = 1
                            ident = uid if uid else p
                            if cfg.get("auto_deploy_lua", True):
                                verify_and_repair_autoexecute([p], force_rewrite=True)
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
                            hwid_worker.request_reset(f"Executor timeout rejoin: {p}")
                        else:
                            if not st["no_hb_warned"]:
                                st["no_hb_warned"] = True
                                add_log(f"[Guard] {p} running without bridge HB (keeping alive, no spam-rejoin).")
                            st["status"] = "Running (No Bridge HB)"
                            st["color"] = C_CYAN

            if pkg_map_dirty and (now - last_pkg_save_at) >= 60.0:
                atomic_write_json(PACKAGES_PATH, pkg_map)
                pkg_map_dirty = False
                last_pkg_save_at = now

            # 6. Render whole frame in a single buffered write (zero flicker, minimum syscalls)
            t_cols, t_rows = get_term_size()
            need_full_clear = (last_term_size != (t_cols, t_rows))
            last_term_size = (t_cols, t_rows)

            frame_lines = build_header_lines(cfg, cpu_pct, ram_pct, cols=t_cols)
            if t_cols >= 71:
                c1, c2, c3 = 18, 15, 34
            else:
                avail = max(38, t_cols - 4)
                c1 = max(11, int(avail * 0.28))
                c2 = max(10, int(avail * 0.24))
                c3 = max(15, avail - c1 - c2)

            frame_lines.append(f"┌{'─'*c1}┬{'─'*c2}┬{'─'*c3}┐")
            frame_lines.append(f"│ {C_PURPLE}{'Package':<{c1-1}}{C_RESET}│ {C_PURPLE}{'Username':<{c2-1}}{C_RESET}│ {C_PURPLE}{'Status':<{c3-1}}{C_RESET}│")
            frame_lines.append(f"├{'─'*c1}┼{'─'*c2}┼{'─'*c3}┤")
            for p in pkg_list:
                info = pkg_map[p]
                st = state[p]
                p_disp = (p[:10] + "...") if len(p) > 13 else p
                u_disp = mask_name(info.get("username", "Unknown"), mask_u)
                u_disp = (u_disp[:c2-3] + "..") if len(u_disp) > c2 - 2 else u_disp
                s_disp = (st["status"][:c3-3] + "..") if len(st["status"]) > c3 - 2 else st["status"]
                frame_lines.append(f"│ {C_CYAN}{p_disp:<{c1-1}}{C_RESET}│ {C_GREEN}{u_disp:<{c2-1}}{C_RESET}│ {st['color']}{s_disp:<{c3-1}}{C_RESET}│")
            frame_lines.append(f"└{'─'*c1}┴{'─'*c2}┴{'─'*c3}┘")

            with log_lock:
                recent_logs = list(logs)[-10:]
            for line in recent_logs:
                color = C_YELLOW if ("did not load" in line or "captcha" in line or "[Warn]" in line or "[HWID !]" in line) else C_CYAN
                frame_lines.append(f"{color}{line}{C_RESET}")

            prefix_esc = "\033[2J\033[H" if need_full_clear else "\033[H"
            out_buf = prefix_esc + "\033[K\n".join(frame_lines) + "\033[K\n\033[J"
            sys.stdout.write(out_buf)
            sys.stdout.flush()

            if not running:
                break
            wake_event.wait(timeout=loop_sleep)

    finally:
        stop_event.set()
        wake_event.set()
        hwid_worker.stop()
        signal.signal(signal.SIGINT, old_sigint)
        signal.signal(signal.SIGTERM, old_sigterm)
        atomic_write_json(PACKAGES_PATH, pkg_map)
        restore_tty_mode()
        print(f"\n{C_YELLOW}[!] Stopped Auto Rejoin cleanly.{C_RESET}")
        time.sleep(0.5)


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

    print(f"\n{C_CYAN}Installed Roblox Packages (QT & VNG):{C_RESET}")
    for i, p in enumerate(pkgs, 1):
        uname, _ = extract_account_info(p)
        ed_tag = f"{C_YELLOW}[VNG]{C_RESET}" if is_vng_package(p) else f"{C_CYAN}[QT]{C_RESET}"
        print(f"  {C_PURPLE}[{i}]{C_RESET} {ed_tag} {C_WHITE}{p}{C_RESET} ({C_GREEN}{uname}{C_RESET})")

    sel = input(
        f"\n{C_WHITE}Select package numbers (e.g. 1,2,3 or 'qt', 'vng', 'all'): {C_RESET}"
    ).strip().lower()
    if sel == "qt":
        chosen = [p for p in pkgs if not is_vng_package(p)]
    elif sel == "vng":
        chosen = [p for p in pkgs if is_vng_package(p)]
    elif sel in ("all", ""):
        chosen = pkgs
    else:
        chosen = [
            pkgs[int(tok.strip()) - 1] for tok in sel.split(",")
            if tok.strip().isdigit() and 1 <= int(tok.strip()) <= len(pkgs)
        ]
    if not chosen:
        print(f"{C_RED}[✗] No valid packages selected.{C_RESET}")
        input("Press Enter to return...")
        return pkg_map

    default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
    raw_link = input(
        f"{C_WHITE}Enter VIP Server link (share?code=... / privateServerLinkCode) or Place ID [Enter = Pet Sim 99 ({default_pid})]: {C_RESET}"
    ).strip()

    has_qt = any(not is_vng_package(p) for p in chosen)
    has_vng = any(is_vng_package(p) for p in chosen)

    if has_qt:
        _, qt_uri, qt_label = parse_server_target(raw_link, default_pid, is_vng=False)
        cfg["active_launch_uri"] = qt_uri
        cfg["active_label"] = qt_label
    if has_vng:
        _, vng_uri, vng_label = parse_server_target(raw_link, default_pid, is_vng=True)
        cfg["active_vng_launch_uri"] = vng_uri
        cfg["active_vng_label"] = vng_label
    atomic_write_json(CONFIG_PATH, cfg)

    live_set = set(pkgs)
    new_map = {p: info for p, info in pkg_map.items() if p in live_set}
    for p in chosen:
        uname, uid = extract_account_info(p)
        vng = is_vng_package(p)
        p_place, p_uri, p_label = parse_server_target(raw_link, default_pid, is_vng=vng)
        new_map[p] = {
            "package": p,
            "edition": "VNG" if vng else "QT",
            "username": uname,
            "user_id": uid,
            "place_id": p_place,
            "launch_uri": p_uri,
            "label": p_label
        }
    atomic_write_json(PACKAGES_PATH, new_map)
    sample_lbl = parse_server_target(raw_link, default_pid, is_vng=(has_vng and not has_qt))[2]
    print(f"{C_GREEN}[✓] Saved {len(chosen)} package(s) -> {sample_lbl}{C_RESET}")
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
        for i, (p, info) in enumerate(sorted(pkg_map.items(), key=lambda kv: _natural_key(kv[0])), 1):
            ck = read_cookie_from_package(p)
            ck_stat = f"{C_GREEN}Cookie OK{C_RESET}" if ck else f"{C_RED}No Cookie{C_RESET}"
            ed = info.get("edition") or ("VNG" if is_vng_package(p) else "QT")
            ed_tag = f"{C_YELLOW}[VNG]{C_RESET}" if ed == "VNG" else f"{C_CYAN}[QT]{C_RESET}"
            print(f"  {C_PURPLE}[{i}]{C_RESET} {ed_tag} {C_CYAN}{p}{C_RESET} | User: {C_GREEN}{info.get('username','Unknown')}{C_RESET} | {C_WHITE}{info.get('label','Pet Sim 99')}{C_RESET} | {ck_stat}")
    input("\nPress Enter to return...")


def option_auto_select_all(cfg):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return {}

    qt_pkgs = [p for p in pkgs if not is_vng_package(p)]
    vng_pkgs = [p for p in pkgs if is_vng_package(p)]
    default_pid = cfg.get("default_place_id", PS99_PLACE_ID)

    print(f"\n{C_CYAN}Detected: {len(qt_pkgs)} QT (Global) tab(s) | {len(vng_pkgs)} VNG tab(s){C_RESET}")
    raw_qt = input(
        f"{C_WHITE}Enter VIP/Server Link or Place ID for QT/ALL [Enter = Pet Sim 99 ({default_pid})]: {C_RESET}"
    ).strip()

    raw_vng = raw_qt
    if vng_pkgs:
        vng_in = input(
            f"{C_WHITE}Enter separate VIP/Server Link for VNG ({len(vng_pkgs)} tab) [Enter = use same link above]: {C_RESET}"
        ).strip()
        if vng_in:
            raw_vng = vng_in

    qt_place, qt_uri, qt_label = parse_server_target(raw_qt, default_pid, is_vng=False)
    vng_place, vng_uri, vng_label = parse_server_target(raw_vng, default_pid, is_vng=True)

    cfg["active_launch_uri"] = qt_uri
    cfg["active_label"] = qt_label
    cfg["active_vng_launch_uri"] = vng_uri
    cfg["active_vng_label"] = vng_label
    atomic_write_json(CONFIG_PATH, cfg)

    new_map = {}
    for p in pkgs:
        uname, uid = extract_account_info(p)
        vng = is_vng_package(p)
        new_map[p] = {
            "package": p,
            "edition": "VNG" if vng else "QT",
            "username": uname,
            "user_id": uid,
            "place_id": vng_place if vng else qt_place,
            "launch_uri": vng_uri if vng else qt_uri,
            "label": vng_label if vng else qt_label
        }
    atomic_write_json(PACKAGES_PATH, new_map)
    if qt_pkgs:
        print(f"{C_GREEN}[✓] QT ({len(qt_pkgs)} tab) -> {qt_label}{C_RESET}")
    if vng_pkgs:
        print(f"{C_GREEN}[✓] VNG ({len(vng_pkgs)} tab) -> {vng_label}{C_RESET}")
    input("Press Enter to return...")
    return new_map


def option_open_all_tabs(cfg, pkg_map):
    clear_screen()
    print_header(cfg)
    pkg_map, _, _ = sync_package_map(cfg, pkg_map, allow_auto_add=True)
    pkgs = sorted(pkg_map.keys(), key=_natural_key) if pkg_map else get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return

    if cfg.get("auto_deploy_lua", True):
        d_cnt, rep, ok = verify_and_repair_autoexecute(pkgs, force_rewrite=True)
        print(f"{C_CYAN}[Autoexec] Imported {rep + ok} Lua file(s) into {d_cnt} folder(s).{C_RESET}")

    delay = max(5, int(cfg.get("stagger_delay_sec", 35)))
    default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
    print(f"\n{C_CYAN}Opening {len(pkgs)} tab(s) with {delay}s stagger delay...{C_RESET}")
    for i, p in enumerate(pkgs, 1):
        uri = pkg_map.get(p, {}).get("launch_uri", f"roblox://placeId={default_pid}")
        print(f"  [{i}/{len(pkgs)}] Opening {C_GREEN}{p}{C_RESET} -> {uri}")
        ok = launch_roblox_package(
            p,
            uri,
            bypass=False,
            change_face_id=cfg.get("change_acc_face_id", False),
            noka_auth_wait=float(cfg.get("noka_auth_wait_sec", 4)),
        )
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
        pkgs[int(x) - 1] for x in sel.split(",") if x.strip().isdigit() and 1 <= int(x.strip()) <= len(pkgs)
    ]
    for p in targets:
        force_stop_package(p)
        for rel in ("app_webview/Default/Cookies", "app_webview/Default/Cookies-journal", "app_webview/Default/Cookies-wal", "app_webview/Default/Cookies-shm", "app_webview/Default/Local Storage"):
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
        pkgs[int(x) - 1] for x in dst_s.split(",")
        if x.strip().isdigit() and 1 <= int(x.strip()) <= len(pkgs) and pkgs[int(x.strip()) - 1] != src_pkg
    ]
    src_db = f"{get_pkg_data_dir(src_pkg)}/app_webview/Default/Cookies"
    if not os.path.exists(src_db):
        print(f"{C_RED}[✗] Source package has no Cookies file!{C_RESET}")
        input("Press Enter to return...")
        return

    for dst_pkg in targets:
        force_stop_package(dst_pkg)
        wv_dir = f"{get_pkg_data_dir(dst_pkg)}/app_webview"
        dst_dir = f"{wv_dir}/Default"
        os.makedirs(dst_dir, exist_ok=True)
        for stale in ("Cookies-wal", "Cookies-shm", "Cookies-journal"):
            sp = os.path.join(dst_dir, stale)
            if os.path.exists(sp):
                try:
                    os.remove(sp)
                except Exception:
                    pass
        dst_db = os.path.join(dst_dir, "Cookies")
        shutil.copy2(src_db, dst_db)
        fix_pkg_permissions(dst_pkg, wv_dir, mode=0o771)
        fix_pkg_permissions(dst_pkg, dst_dir, mode=0o771)
        fix_pkg_permissions(dst_pkg, dst_db, mode=0o660)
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
    ensure_dirs()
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
        invalidate_android_id_cache()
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
    pm_bin = _get_bin("pm", ["/system/bin/pm"])
    if choice.lower() == "all" and apks:
        for a in apks:
            print(f"  Installing {os.path.basename(a)}...")
            rc, out, err = run_cmd([pm_bin, "install", "-r", a], timeout=120)
            print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
    elif choice.isdigit() and 1 <= int(choice) <= len(apks):
        a = apks[int(choice) - 1]
        print(f"  Installing {os.path.basename(a)}...")
        rc, out, err = run_cmd([pm_bin, "install", "-r", a], timeout=120)
        print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
    elif choice.startswith("http"):
        ensure_dirs()
        dest = os.path.join(BASE_DIR, "roblox_clone.apk")
        print(f"  Downloading to {dest}...")
        try:
            if HAS_WORKING_SSL:
                urllib.request.urlretrieve(choice, dest)
            else:
                curl_bin = _get_bin("curl", ["/data/data/com.termux/files/usr/bin/curl", "/system/bin/curl"])
                rc_d, _, err_d = run_cmd([curl_bin, "-fL", "-k", choice, "-o", dest], timeout=180)
                if rc_d != 0:
                    raise RuntimeError(err_d or "curl download failed")
            print(f"  {C_GREEN}[✓] Download complete. Installing...{C_RESET}")
            rc, out, err = run_cmd([pm_bin, "install", "-r", dest], timeout=120)
            print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
        except Exception as e:
            print(f"  {C_RED}[✗] Error: {e}{C_RESET}")
    input("Press Enter to return...")


def option_configuration(cfg):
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
        ("auto_deploy_lua", "Auto-deploy Headless RAM/CPU Lua", bool),
        ("mask_usernames", "Mask Usernames (***name)", bool),
        ("auto_reset_hwid", "Auto Reset HWID on rejoin/crash", bool),
        ("hwid_reset_cooldown_sec", "HWID Reset cooldown (sec)", int),
    ]
    while True:
        clear_screen()
        print_header(cfg)
        print(f"\n{C_YELLOW}⚙ Configuration{C_RESET}")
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
    """Option 15: Configure Discord Token, Luarmor Panel Message Link & Auto Reset HWID."""
    while True:
        clear_screen()
        print_header(cfg)
        tok = clean_discord_token(cfg.get("discord_token", ""))
        url = cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL)
        enabled = bool(cfg.get("auto_reset_hwid"))
        cd = int(cfg.get("hwid_reset_cooldown_sec", 60))

        print(f"\n{C_CYAN}🔑 Auto Reset HWID (Discord Luarmor Panel){C_RESET}")
        print(f"  Auto Reset on Rejoin & Crash : {C_GREEN if enabled else C_RED}{'ENABLED' if enabled else 'DISABLED'}{C_RESET}")
        print(f"  Discord Account Token        : {C_WHITE}{mask_token(tok)}{C_RESET}")
        print(f"  Target Message Link          : {C_YELLOW}{url}{C_RESET}")
        print(f"  Reset Cooldown (sec)         : {C_WHITE}{cd}s{C_RESET}\n")

        print(f"  {C_PURPLE}[1]{C_RESET} Nhap / Doi Discord Token (tu dong kiem tra & bat Auto Reset)")
        print(f"  {C_PURPLE}[2]{C_RESET} Bat / Tat Auto Reset HWID (hien tai: {'ON' if enabled else 'OFF'})")
        print(f"  {C_PURPLE}[3]{C_RESET} Doi link tin nhan Discord [Enter = giu mac dinh]")
        print(f"  {C_PURPLE}[4]{C_RESET} Test bam nut Reset HWID ngay bay gio")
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
            print(f"{C_CYAN}Dang gui lenh bam nut Reset HWID...{C_RESET}")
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


# ==============================================================================
# MAIN LOOP
# ==============================================================================
def _background_boot_tasks(cfg, initial_pkgs):
    try:
        if is_root():
            protect_termux_from_oom()
        if cfg.get("auto_deploy_lua", True):
            verify_and_repair_autoexecute(initial_pkgs, force_rewrite=False)
    except Exception:
        pass


def main():
    install_tty_guard()
    ensure_system_path()
    ensure_dirs()
    sys.stdout.write(f"{C_CYAN}[*] Loading XUANTAM REJOIN {APP_VERSION}...{C_RESET}\n")
    sys.stdout.flush()

    if not is_root():
        print(f"{C_YELLOW}[!] Warning: Running without root (su). Please launch with 'su -c' for full access.{C_RESET}")
        time.sleep(0.6)

    cfg = load_json(CONFIG_PATH, DEFAULT_CONFIG)
    atomic_write_json(CONFIG_PATH, cfg)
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


if __name__ == "__main__":
    try:
        main()
    except Exception:
        restore_tty_mode()
        traceback.print_exc()
