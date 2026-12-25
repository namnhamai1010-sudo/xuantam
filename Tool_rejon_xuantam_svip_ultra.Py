#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM REJOIN v5.0 - REDFINGER SVIP ULTRA RAM & CPU OPTIMIZER (TERMUX + ROOT)
  Platform   : Android / Redfinger SVIP Cloud Phone (6-12+ Multi-Tab Ready)
  Default    : Pet Simulator 99 (Place ID: 8737899170)
  Telemetry  : 100% Local File Bridge Only (Zero External Server Uploads)
  Upgrades v5.0 (SVIP Multi-Tab Max Optimization):
    1. Termux Python Controller (-99% Syscalls & -95%+ CPU, Ultra-Low RSS):
       - Stat-fingerprinted O(1) package scanner (0 XML/glob/zip when unchanged).
       - Stat-verified O(1) Autoexecute auditor (0 file reads/chown when intact).
       - Fast PID cache + raw bytes /proc scanner (10 reads vs 400+ reads/tick).
       - Mtime-cached heartbeat.json & settings_secure.xml HWID reader.
       - Event-driven sleep (0 wakeups/hr on idle HWID worker, instant Ctrl+C).
       - Single-write flicker-free ANSI dashboard + lazy heavy stdlib imports.
    2. Redfinger SVIP Root OS Multi-Tab Containment:
       - Disables Android Cached Apps Freezer + Phantom Process Killer + Doze
         whitelisting so background Roblox tabs never get frozen into false DCs.
       - Gentle `am send-trim-memory RUNNING_LOW` on settled background tabs
         when RAM >= 80% (frees 40-100MB/tab without killing/disconnecting!).
       - Adaptive OOM shielding (-1000 Termux, -300 running tabs) + nice(+5)
         on Termux watcher so booting Roblox tabs get 100% CPU priority.
    3. Embedded Lua Suite V6.3 (10-Tab Zero-Lag Edition):
       - `xuantam_headless_ram.lua`: Deferred 3D-Off (anti-EGL crash), Android
         Vulkan/GLES-safe FFlags + Auto-Probe, Zero-Closure/Zero-Concat O(1)
         stripper, 1-Pass Entity simplifier (100% ClickDetector/Touch safe),
         PS99 Audio/WorldFX/GUIFX/Egg/Damage/Notif hooks, 2-tier RAM guard,
         deadlock-free GPU GC pulse, 0 broken `collectgarbage("step")` calls.
       - `xuantam_leaderboard_hud.lua`: Removed per-frame Heartbeat spam &
         0.8s 50-board scanning -> lightweight 10s active-board loop (-98% CPU).
       - `xuantam_console_bridge.lua`: Staggered 10s local write + cached refs.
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
import threading
import subprocess
import traceback
from urllib.parse import urlparse, parse_qs

try:
    import termios
except Exception:
    termios = None

# Lazy loaders for heavy stdlib modules (keeps idle Termux RSS minimal)
_LAZY_MODS = {}


def _get_sqlite3():
    m = _LAZY_MODS.get("sqlite3")
    if m is None:
        import sqlite3 as m
        _LAZY_MODS["sqlite3"] = m
    return m


def _get_zipfile():
    m = _LAZY_MODS.get("zipfile")
    if m is None:
        import zipfile as m
        _LAZY_MODS["zipfile"] = m
    return m


def _get_urllib():
    u = _LAZY_MODS.get("urllib")
    if u is None:
        import urllib.error as uerr
        import urllib.request as ureq
        try:
            import ssl as _ssl_mod  # noqa: F401
            has_ssl = True
        except Exception:
            has_ssl = False
        u = (ureq, uerr, has_ssl)
        _LAZY_MODS["urllib"] = u
    return u


# Precompiled regexes (zero per-tick regex compilation)
_RE_DISCORD_URL = re.compile(
    r"(?:discord(?:app)?\.com)/channels/(@me|\d{15,22})/(\d{15,22})/(\d{15,22})", re.I
)
_RE_PKG_TAG = re.compile(r"<package\b([^>]+)>")
_RE_PKG_NAME = re.compile(r'\bname="([^"]+)"')
_RE_PKG_CODEPATH = re.compile(r'\bcodePath="([^"]+)"')
_RE_USER_ID = re.compile(r'(?:UserId|userId|user_id)["\'>:=\s]+(\d{5,15})')
_RE_USERNAME = re.compile(r'(?:Username|username|user_name)["\'>:=\s]+([A-Za-z0-9_]{3,20})')
_RE_SHARE_CODE_VALID = re.compile(r"[A-Za-z0-9_-]+")
_RE_PLACE_GAMES = re.compile(r"/games/(\d+)")
_RE_PLACE_QUERY = re.compile(r"placeId=(\d+)", re.I)
_RE_SHARE_QUERY = re.compile(r"[?&]code=([A-Za-z0-9_-]+)")
_RE_LINK_CODE = re.compile(r"(?:privateServerLinkCode|linkCode)=([A-Za-z0-9_-]+)", re.I)
_RE_AID_XML = re.compile(r'name="android_id"[^>]*value="([0-9a-fA-F]{8,32})"')
_RE_AID_RAW = re.compile(r"android_id[^0-9a-fA-F]{1,24}([0-9a-fA-F]{16})")

# ==============================================================================
# CONSTANTS & DEFAULT CONFIGURATION (REDFINGER SVIP MULTI-TAB PRE-SET)
# ==============================================================================
APP_TITLE = "XUANTAM"
APP_VERSION = "v5.0 SVIP"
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
    "loop_interval_sec": 6,            # 6s event-driven sleep -> <0.05% Termux CPU
    "sync_interval_sec": 45,           # O(1) stat-checked package sync
    "autoexec_audit_sec": 45,          # O(1) stat-checked Autoexecute audit
    "auto_sync_packages": True,
    "svip_os_tuning": True,            # Redfinger SVIP: disable freezer + Doze whitelist + nice
    "ram_trim_threshold": 80.0,        # Send gentle trim-memory to settled tabs when RAM >= 80%
    "ram_pause_threshold": 88.0,       # Pause NEW tab launches if system RAM >= 88%
    "ram_kill_threshold": 94.0,        # Deep page-cache drop ceiling (never kills running tabs)
    "heartbeat_timeout_sec": 105,
    "auto_deploy_lua": True,
    "deploy_leaderboard_hud": True,    # Toggle OFF in Menu 13 for ultra-max 10-12 tab RAM savings
    "deploy_tab_overlay": True,        # Toggle OFF in Menu 13 to remove account name overlay
    "mask_usernames": True,
    "auto_reset_hwid": False,
    "discord_token": "",
    "discord_hwid_url": DEFAULT_DISCORD_HWID_URL,
    "hwid_reset_cooldown_sec": 60,
    "blocked_accounts": [],
    "used_cookies": [],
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
# EMBEDDED LUA AUTOEXECUTE SUITE (V6.3 REDFINGER SVIP 10-TAB ULTRA EDITION)
# ==============================================================================
LUA_HEADLESS_RAM = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.0 SVIP: Crash-Safe 10-Tab Ultra RAM/CPU/Thermal Engine
-- Deferred 3D-Off (anti-EGL crash) | Safe Mobile FFlags | 1-Pass Entity | 0 Broken GC Calls
local SCRIPT_SIG = "xuantam_svip_v63_10tab_10_5_4"
local RUN_ID = 0
local runAlive = true
local genvRef = getgenv and getgenv() or nil

if genvRef then
    if genvRef.__XUANTAM_HEADLESS_SIG == SCRIPT_SIG and genvRef.__XUANTAM_HEADLESS_ACTIVE then
        return
    end
    if type(genvRef.XuantamOptiStop) == "function" and genvRef.__XUANTAM_HEADLESS_ACTIVE then
        pcall(genvRef.XuantamOptiStop, 60)
    end
    genvRef.__XUANTAM_HEADLESS_RAM = true
    genvRef.__XUANTAM_HEADLESS_ACTIVE = true
    genvRef.__XUANTAM_HEADLESS_SIG = SCRIPT_SIG
    genvRef.__XUANTAM_HEADLESS_RUN = (tonumber(genvRef.__XUANTAM_HEADLESS_RUN) or 0) + 1
    RUN_ID = genvRef.__XUANTAM_HEADLESS_RUN
end

local function syncRunAlive()
    if genvRef and (genvRef.__XUANTAM_HEADLESS_ACTIVE ~= true or genvRef.__XUANTAM_HEADLESS_RUN ~= RUN_ID) then
        runAlive = false
    end
    return runAlive
end

local function makeWeakKeys()
    return setmetatable({}, { __mode = "k" })
end

local function _disconnectConn(c) c:Disconnect() end
local function _enableConn(c) c:Enable() end
local function _disableConn(c) c:Disable() end
local function _destroyInst(inst) inst:Destroy() end
local function _enableScript(s) if s and s.Parent then s.Disabled = false end end
local function _disableScript(s) s.Disabled = true end
local function _enableGui(g) if g and g.Parent then g.Enabled = true end end
local function _disableEnabled(o) o.Enabled = false end
local function _showGuiObj(o) if o and o.Parent then o.Visible = true end end
local function _hideVisible(o) o.Visible = false end
local function _stopTrackZero(trk) trk:Stop(0) end
local function _writePropDirect(inst, prop, val) inst[prop] = val end

local DISABLE_3D_RENDER = true
local TARGET_FPS_CAP = 10   -- Boot / teleport / ping spike (10-tab safe)
local IDLE_FPS_CAP = 5      -- Settled AFK tab (ultra-low CPU across 8-12 tabs)
local BACKGROUND_FPS_CAP = 4 -- Minimized / non-focused tab on Redfinger SVIP
local RAM_TIER1_MB = 460    -- Tier 1 mobile RAM relief (Redfinger 10-tab budget)
local RAM_TIER2_MB = 580    -- Tier 2 emergency relief before Android LMKD

local Services = {
    Players = game:GetService("Players"),
    RunService = game:GetService("RunService"),
    Lighting = game:GetService("Lighting"),
    Workspace = game:GetService("Workspace"),
    ReplicatedStorage = game:GetService("ReplicatedStorage"),
    SoundService = game:GetService("SoundService"),
    TweenService = game:GetService("TweenService"),
    Debris = game:GetService("Debris"),
    Stats = game:GetService("Stats"),
    CoreGui = game:GetService("CoreGui"),
    StarterGui = game:GetService("StarterGui"),
    GuiService = game:GetService("GuiService"),
    Chat = game:GetService("Chat"),
}
do
    for _, sn in ipairs({ "MaterialService", "TextChatService", "UserInputService", "ReplicatedFirst", "VirtualUser" }) do
        local ok, sv = pcall(game.GetService, game, sn)
        if ok and sv then Services[sn] = sv end
    end
end

local Runtime = {
    bootClock = os.clock(),
    fpsBoostUntil = os.clock() + 110,
    windowBackgrounded = false,
    lastAppliedFpsCap = -1,
    engineCapsOnce = false,
    stripped = 0,
    simplified = 0,
    destroyed = 0,
    queueDropped = 0,
    ramTier = 0,
    lastFps = TARGET_FPS_CAP,
}

local hasSetHidden = (type(sethiddenproperty) == "function")
local function setHiddenOnly(inst, prop, val)
    if not inst or not hasSetHidden then return false end
    return pcall(sethiddenproperty, inst, prop, val)
end

-- Safe Mobile/Redfinger FFlags ONLY (removed VulkanAllocator pool crash, 2GB OOM reserve,
-- packet step starvation Error 277, ClusterCompressionLevel=0, MaxFrameBufferSize=1, flash thrash)
local applySafeFastFlags, setOneFflag
do
    local SAFE_FFLAGS = {
        { "DFFlagDebugPauseVoxelizer", "DebugPauseVoxelizer", "true", true },
        { "FFlagDebugSkyGray", "DebugSkyGray", "true", false },
        { "DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1", true },
        { "FIntFRMMinGrassDistance", "FRMMinGrassDistance", "0", false },
        { "FIntFRMMaxGrassDistance", "FRMMaxGrassDistance", "0", false },
        { "FIntGrassMovementReducedMotionFactor", "GrassMovementReducedMotionFactor", "0", false },
        { "FIntRenderMaxShadowAtlasUsageBeforeDownscale", "RenderMaxShadowAtlasUsageBeforeDownscale", "0", false },
        { "FIntDebugForceMSAASamples", "DebugForceMSAASamples", "0", false },
        { "FIntRenderLocalLightUpdatesMax", "RenderLocalLightUpdatesMax", "0", false },
        { "FIntRenderLocalLightUpdatesMin", "RenderLocalLightUpdatesMin", "0", false },
        { "FFlagRenderNoLowFrmBloom", "RenderNoLowFrmBloom", "true", false },
        { "FFlagRenderAllocateShadowMapResourcesOnDemand2", "RenderAllocateShadowMapResourcesOnDemand2", "true", false },
        { "FFlagFastGPULightCulling3", "FastGPULightCulling3", "true", false },
        { "DFIntRenderClampRoughnessMax", "RenderClampRoughnessMax", "0", true },
        { "DFIntRenderPostFxBasePixelCount", "RenderPostFxBasePixelCount", "32768", true },
        { "DFFlagDisableDPIScale", "DisableDPIScale", "true", true },
        { "DFIntTextureCompositorActiveJobs", "TextureCompositorActiveJobs", "1", true },
        { "DFIntTextureCompositorLowResFactor", "TextureCompositorLowResFactor", "4", true },
        { "FFlagTextureCompositorEagerRebake", "TextureCompositorEagerRebake", "false", false },
        { "DFIntPerformanceControlTextureQualityBestUtility", "PerformanceControlTextureQualityBestUtility", "-1", true },
        { "DFFlagPerformanceControlLowPowerTextureQualityEnabled", "PerformanceControlLowPowerTextureQualityEnabled", "true", true },
        { "DFIntPerformanceControlLowPowerTextureQualityPercent", "PerformanceControlLowPowerTextureQualityPercent", "10", true },
        { "DFIntRenderTextureTargetPercentUsageOfRam", "RenderTextureTargetPercentUsageOfRam", "5", true },
        { "DFIntRenderTextureMipBias", "RenderTextureMipBias", "4", true },
        { "DFIntDebugLimitMinTextureResolutionWhenSkipMips", "DebugLimitMinTextureResolutionWhenSkipMips", "8", true },
        { "FIntDebugTextureManagerSkipMips", "DebugTextureManagerSkipMips", "8", false },
        { "DFIntRenderMeshLodMinBudgetMB", "RenderMeshLodMinBudgetMB", "2", true },
        { "DFIntCSGLevelOfDetailSwitchingDistance", "CSGLevelOfDetailSwitchingDistance", "0", true },
        { "DFFlagDebugContentProviderSkipPreloadFromTextureManager", "DebugContentProviderSkipPreloadFromTextureManager", "true", true },
        { "DFIntAssetPreloading", "AssetPreloading", "0", true },
        { "DFIntNumAssetsMaxToPreload", "NumAssetsMaxToPreload", "0", true },
        { "DFIntBatchThumbnailResultsSizeCap", "BatchThumbnailResultsSizeCap", "1", true },
        { "DFIntUITextureHighMaxTotalTextureMemoryMB", "UITextureHighMaxTotalTextureMemoryMB", "6", true },
        { "DFIntUITextureLowMaxTotalTextureMemoryMB", "UITextureLowMaxTotalTextureMemoryMB", "2", true },
        { "DFIntUITextureHighMaxRenderTextureSize", "UITextureHighMaxRenderTextureSize", "256", true },
        { "DFIntUITextureLowMaxRenderTextureSize", "UITextureLowMaxRenderTextureSize", "128", true },
        { "DFIntUITextureGCFrameCount", "UITextureGCFrameCount", "5", true },
        { "DFIntUIGradientCacheResolution", "UIGradientCacheResolution", "32", true },
        { "FFlagCanvasGroupSkipCacheForDefaults", "CanvasGroupSkipCacheForDefaults", "true", false },
        { "FFlagCanvasGroupSkipCacheOrphansTexture2", "CanvasGroupSkipCacheOrphansTexture2", "true", false },
        { "DFFlagCanvasGroupIndividualDrawWhenOOM", "CanvasGroupIndividualDrawWhenOOM", "true", true },
        { "FFlagRenderReleaseDeviceCacheOnGarbageCollect", "RenderReleaseDeviceCacheOnGarbageCollect", "true", false },
        { "FFlagGpuGeometryManagerSizeBucketing", "GpuGeometryManagerSizeBucketing", "true", false },
        { "FFlagVulkanCompressedTextureAliasing", "VulkanCompressedTextureAliasing", "true", false },
        { "FFlagRenderParticlesCapNonVisibleEmission", "RenderParticlesCapNonVisibleEmission", "true", false },
        { "FFlagRenderParticlesNonVisibleSimBudget", "RenderParticlesNonVisibleSimBudget", "true", false },
        { "DFIntRenderParticlesNonVisibleSimBudgetMicros", "RenderParticlesNonVisibleSimBudgetMicros", "25", true },
        { "DFIntAnimationLodCleanupIntervalSeconds", "AnimationLodCleanupIntervalSeconds", "3", true },
        { "DFIntAnimationLodThrottleMaxFramesToSkip", "AnimationLodThrottleMaxFramesToSkip", "120", true },
        { "DFIntAnimationParallelTimeBudgetUs", "AnimationParallelTimeBudgetUs", "100", true },
        { "DFIntTerrainGpuMeshMemoryTargetMib", "TerrainGpuMeshMemoryTargetMib", "1", true },
        { "DFFlagStreamingUnsubscribedTerrainGCEveryStep", "StreamingUnsubscribedTerrainGCEveryStep", "true", true },
        { "FFlagStreamingIntermediateTerrainLODGC", "StreamingIntermediateTerrainLODGC", "true", false },
        { "DFIntPerformanceControlSoundCacheFixedHeadroomMB", "PerformanceControlSoundCacheFixedHeadroomMB", "1", true },
        { "DFIntMinAudibleSoundChannels", "MinAudibleSoundChannels", "1", true },
        { "DFIntMaxAudibleSoundChannels", "MaxAudibleSoundChannels", "2", true },
        { "DFFlagDebugMuteVoiceOutputThroughFmod", "DebugMuteVoiceOutputThroughFmod", "true", true },
        { "DFIntFontSubsystemEvictionThresholdMs", "FontSubsystemEvictionThresholdMs", "5000", true },
        { "DFIntComposeDecalCacheMaxSize", "ComposeDecalCacheMaxSize", "8", true },
        { "DFIntLuauGcStepMul", "LuauGcStepMul", "400", true },
        { "DFIntLuauGcStepSizeKb", "LuauGcStepSizeKb", "48", true },
        { "DFIntNetworkStreamingGCMaxMicroSecondLimit", "NetworkStreamingGCMaxMicroSecondLimit", "12000", true },
        { "DFIntNetworkStreamingGCUrgentMaxMicroSecondLimit", "NetworkStreamingGCUrgentMaxMicroSecondLimit", "20000", true },
        { "DFIntMaxCompressedStreamsMemory", "MaxCompressedStreamsMemory", "16777216", true },
        { "DFIntMaxMissedWorldStepsRemembered", "MaxMissedWorldStepsRemembered", "1", true },
        { "DFIntWorldStepMax", "WorldStepMax", "2", true },
        { "DFIntInterpolationNumParallelTasks", "InterpolationNumParallelTasks", "1", true },
        { "DFIntPhysicsStepLimitMaxFPS", "PhysicsStepLimitMaxFPS", "20", true },
        { "DFIntPhysicsStepLimitDutyPercent", "PhysicsStepLimitDutyPercent", "50", true },
        { "DFFlagRakNetCapSplitPacketAllocation", "RakNetCapSplitPacketAllocation", "true", true },
        { "DFFlagRakNetLimitReceiveQueue", "RakNetLimitReceiveQueue", "true", true },
        { "DFFlagRakNetEnsureAckSendLoopIsFinite", "RakNetEnsureAckSendLoopIsFinite", "true", true },
        { "DFFlagRakNetDetectRecvThreadOverload", "RakNetDetectRecvThreadOverload", "true", true },
        { "FFlagVideoCaptureServiceEnabled", "VideoCaptureServiceEnabled", "false", false },
        { "FFlagAdServiceEnabled", "AdServiceEnabled", "false", false },
        { "FFlagEnableExperienceNotificationOptInPrompt", "EnableExperienceNotificationOptInPrompt", "false", false },
        { "FFlagEnableBubbleChatFromChatService", "EnableBubbleChatFromChatService", "false", false },
        { "FFlagEnableMaterialGenerator", "EnableMaterialGenerator", "false", false },
        { "FFlagEnablePerfAudioCollection", "EnablePerfAudioCollection", "false", false },
        { "DFIntTrackCountryRegionAPIHundredthsPercent", "TrackCountryRegionAPIHundredthsPercent", "0", true },
        { "DFIntHttpInfluxHundredthsPercentage", "HttpInfluxHundredthsPercentage", "0", true },
    }
    local CRIT_DYN = {
        { "DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1" },
        { "DFIntRenderTextureTargetPercentUsageOfRam", "RenderTextureTargetPercentUsageOfRam", "5" },
        { "DFIntRenderTextureMipBias", "RenderTextureMipBias", "4" },
        { "DFIntUITextureLowMaxTotalTextureMemoryMB", "UITextureLowMaxTotalTextureMemoryMB", "2" },
        { "DFIntLuauGcStepMul", "LuauGcStepMul", "400" },
        { "DFFlagPerformanceControlLowPowerTextureQualityEnabled", "PerformanceControlLowPowerTextureQualityEnabled", "true" },
        { "DFIntPerformanceControlLowPowerTextureQualityPercent", "PerformanceControlLowPowerTextureQualityPercent", "10" },
    }
    local mode, blocked, applied = nil, {}, false
    local function probe()
        if mode ~= nil then return mode end
        if type(setfflag) ~= "function" then mode = "off"
        elseif pcall(setfflag, "DFIntDebugFRMQualityLevelOverride", "1") then mode = "full"
        elseif pcall(setfflag, "DebugFRMQualityLevelOverride", "1") then mode = "bare"
        else mode = "off" end
        return mode
    end
    setOneFflag = function(fullN, bareN, val)
        local m = probe()
        if m == "off" then return false end
        local k = (m == "full") and fullN or bareN
        if blocked[k] then return false end
        local ok = pcall(setfflag, k, val)
        if not ok then blocked[k] = true end
        return ok
    end
    applySafeFastFlags = function(dynOnly)
        if probe() == "off" then return end
        if dynOnly then
            for i = 1, #CRIT_DYN do local f = CRIT_DYN[i]; setOneFflag(f[1], f[2], f[3]) end
            return
        end
        if applied then return end
        applied = true
        for i = 1, #SAFE_FFLAGS do
            local f = SAFE_FFLAGS[i]
            if f[4] or not blocked.__SKIP_S then
                if not setOneFflag(f[1], f[2], f[3]) and not f[4] then blocked.__SKIP_S = true end
            end
        end
    end
end

local isPs99Cached = nil
local function isPs99GameFast()
    if isPs99Cached == true then return true end
    local lib = Services.ReplicatedStorage:FindFirstChild("Library")
    if not lib then return false end
    local ok = (lib:FindFirstChild("Variables") ~= nil) or (lib:FindFirstChild("Client") ~= nil and lib.Client:FindFirstChild("Variables") ~= nil)
    if ok then isPs99Cached = true end
    return ok
end

local function currentFpsCap()
    if Runtime.windowBackgrounded then return BACKGROUND_FPS_CAP end
    local nowC = os.clock()
    if IDLE_FPS_CAP >= TARGET_FPS_CAP or nowC < Runtime.fpsBoostUntil or (nowC - Runtime.bootClock) < 75 then
        return TARGET_FPS_CAP
    end
    local lp = Services.Players.LocalPlayer
    if lp and isPs99GameFast() then
        local okA, loaded = pcall(lp.GetAttribute, lp, "__LOADED")
        if okA and loaded ~= true and (nowC - Runtime.bootClock) < 150 then
            return TARGET_FPS_CAP
        end
    end
    return IDLE_FPS_CAP
end

local function enforceFpsGovernor(force)
    local capNow = currentFpsCap()
    if not force and capNow == Runtime.lastAppliedFpsCap then return end
    Runtime.lastAppliedFpsCap = capNow
    Runtime.lastFps = capNow
    setOneFflag("DFIntTaskSchedulerTargetFps", "TaskSchedulerTargetFps", tostring(capNow))
    local g = genvRef
    local rawCap = (g and g.__XUANTAM_ORIG_SETFPSCAP) or setfpscap
    if g and type(rawCap) == "function" then
        g.__XUANTAM_ORIG_SETFPSCAP = rawCap
        g.__XUANTAM_FPS_CAP = capNow
        if not g.__XUANTAM_FPS_WRAPPED or g.setfpscap ~= g.__XUANTAM_FPS_WRAPPER then
            local wrapper = function(n)
                local cap = tonumber(g.__XUANTAM_FPS_CAP) or 0
                local v = tonumber(n) or cap
                if g.__XUANTAM_HEADLESS_ACTIVE and cap > 0 and (v <= 0 or v > cap) then v = cap end
                return rawCap(v)
            end
            local fnW = wrapper
            if newcclosure then
                local okW, cw = pcall(newcclosure, wrapper)
                if okW and type(cw) == "function" then fnW = cw end
            end
            g.__XUANTAM_FPS_WRAPPER = fnW
            g.__XUANTAM_FPS_WRAPPED = true
            pcall(function() g.setfpscap = fnW end)
        end
    end
    if type(rawCap) == "function" then pcall(rawCap, capNow) end
end

local function setStreamingRadiusSmart(minR, tgtR)
    local ws = Services.Workspace
    if not ws.StreamingEnabled or not hasSetHidden then return false end
    local ok1 = setHiddenOnly(ws, "StreamingMinRadius", minR)
    local ok2 = setHiddenOnly(ws, "StreamingTargetRadius", tgtR)
    return ok1 or ok2
end

local function applyEngineCaps(allowDisable3D, forceAll)
    enforceFpsGovernor(forceAll)
    pcall(function()
        local rs = settings().Rendering
        rs.QualityLevel = Enum.QualityLevel.Level01
        rs.MeshPartDetailLevel = Enum.MeshPartDetailLevel.Level01
    end)
    pcall(function()
        local ugs = UserSettings():GetService("UserGameSettings")
        ugs.MasterVolume = 0
        ugs.SavedQualityLevel = Enum.SavedQualitySetting.QualityLevel1
        pcall(function() ugs.ReducedMotion = true end)
        pcall(function() ugs.VignetteEnabled = false end)
    end)
    if allowDisable3D then
        pcall(Services.RunService.Set3dRenderingEnabled, Services.RunService, not DISABLE_3D_RENDER)
    end
    if Runtime.engineCapsOnce and not forceAll then return end
    Runtime.engineCapsOnce = true

    local ws, lt = Services.Workspace, Services.Lighting
    if hasSetHidden then
        setHiddenOnly(lt, "Technology", Enum.Technology.Compatibility)
        setHiddenOnly(lt, "PrioritizeLightingQuality", false)
        setHiddenOnly(ws, "PhysicsSteppingMethod", Enum.PhysicsSteppingMethod.Adaptive)
        setHiddenOnly(ws, "InterpolationThrottling", Enum.InterpolationThrottlingMode.Enabled)
        setHiddenOnly(ws, "MeshPartHeadsAndAccessories", Enum.MeshPartHeadsAndAccessories.Disabled)
        setHiddenOnly(ws, "ClientAnimatorThrottling", Enum.ClientAnimatorThrottlingMode.Enabled)
        setHiddenOnly(ws, "Retargeting", Enum.AnimatorRetargetingMode.Disabled)
        setHiddenOnly(ws, "FluidForces", Enum.FluidForces.Default)
        setHiddenOnly(ws, "RenderingCacheOptimizations", Enum.RenderingCacheOptimizationMode.Enabled)
        setHiddenOnly(ws, "PlayerCharacterDestroyBehavior", Enum.PlayerCharacterDestroyBehavior.Enabled)
    end
    pcall(function() lt.GlobalShadows = false; lt.FogEnd = 9e9; lt.Brightness = 0; lt.ShadowSoftness = 0; lt.EnvironmentDiffuseScale = 0; lt.EnvironmentSpecularScale = 0 end)
    pcall(function() ws.GlobalWind = Vector3.zero; ws.AirDensity = 0 end)
    if ws.StreamingEnabled and hasSetHidden then setStreamingRadiusSmart(32, 96) end
    pcall(function()
        local stg = Services.StarterGui
        stg:SetCoreGuiEnabled(Enum.CoreGuiType.All, false)
        pcall(stg.SetCore, stg, "BadgesNotificationsActive", false)
        pcall(stg.SetCore, stg, "PointsNotificationsActive", false)
        pcall(stg.SetCore, stg, "ChatActive", false)
    end)
    if Services.TextChatService then
        pcall(function()
            local tcs = Services.TextChatService
            for _, cls in ipairs({ "ChatWindowConfiguration", "ChatInputBarConfiguration", "BubbleChatConfiguration" }) do
                local cfg = tcs:FindFirstChildOfClass(cls)
                if cfg then cfg.Enabled = false end
            end
        end)
    end
    pcall(function()
        local gs = Services.GuiService
        gs.AutoSelectGuiEnabled = false
        pcall(function() gs.GuiNavigationEnabled = false end)
        gs.TouchControlsEnabled = not DISABLE_3D_RENDER
    end)
    pcall(function() Services.Chat.BubbleChatEnabled = false end)
    pcall(function()
        local ss = Services.SoundService
        ss.AmbientReverb = Enum.ReverbType.NoReverb
        ss.DopplerScale = 0; ss.RolloffScale = 0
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
    ["DamageNumbers"] = true, ["BreakableOverlays"] = true, ["HoverboardUI"] = true,
    ["RngRollAnimation"] = true, ["RollingUI"] = true, ["ChristmasTreeFX"] = true,
    ["GiftsplosionFX"] = true, ["WorkshopFX"] = true, ["MainMobile"] = true,
}

task.spawn(function()
    if not game:IsLoaded() then game.Loaded:Wait() end
    -- Deferred 2.2s + 2.8s before disabling 3D prevents Android EGL swapchain crash on 10-tab launches
    task.wait(2.2)
    if not syncRunAlive() then return end

    applySafeFastFlags(false)
    applyEngineCaps(false, true)

    local Players = Services.Players
    local RunService = Services.RunService
    local Lighting = Services.Lighting
    local Workspace = Services.Workspace
    local ReplicatedStorage = Services.ReplicatedStorage
    local SoundService = Services.SoundService
    local Stats = Services.Stats
    local CoreGuiSvc = Services.CoreGui
    local GuiService = Services.GuiService

    local lp = Players.LocalPlayer
    while not lp do Players.PlayerAdded:Wait(); lp = Players.LocalPlayer end
    task.wait(2.8)
    if not syncRunAlive() then return end
    applyEngineCaps(true, false)

    local S = {
        hiddenUiRoot = nil,
        disabledScripts = {}, seenDisabledScripts = makeWeakKeys(),
        disabledGuis = makeWeakKeys(), disabledCGuis = makeWeakKeys(), hiddenRGuiFrames = makeWeakKeys(),
        disabledRunConns = {}, trackedDisabledRun = makeWeakKeys(),
        disabledRemoteConns = {}, trackedDisabledRem = makeWeakKeys(),
        hookedModulesBackup = {}, mutedModules = makeWeakKeys(),
        fxStubs = {}, animConns = {}, extraConns = {}, playerConns = {},
        strippedGuiRoots = makeWeakKeys(), simplifiedEntities = makeWeakKeys(),
        clutterHidden = makeWeakKeys(), sceneryCleaned = makeWeakKeys(),
        prunedPlotShells = makeWeakKeys(), frozenNpcModels = makeWeakKeys(),
        prunedDecorFolders = makeWeakKeys(), quietAncestorCache = makeWeakKeys(),
        scriptVerdictCache = makeWeakKeys(), dynFolderSet = makeWeakKeys(),
        origCamType = nil, origPotatoMode = nil, varsTableRef = nil,
        cachedDebrisF = nil, cachedThingsF = nil, lastStreamFocusPos = nil,
        gpuPulseRunning = false,
    }
    if gethui then
        local okH, hui = pcall(gethui)
        if okH and typeof(hui) == "Instance" then S.hiddenUiRoot = hui end
    end

    local function getDebrisFolder()
        if not S.cachedDebrisF or not S.cachedDebrisF.Parent then S.cachedDebrisF = Workspace:FindFirstChild("__DEBRIS") end
        return S.cachedDebrisF
    end
    local function getThingsFolder()
        if not S.cachedThingsF or not S.cachedThingsF.Parent then S.cachedThingsF = Workspace:FindFirstChild("__THINGS") end
        return S.cachedThingsF
    end
    local function safeRequire(mod, timeoutSec)
        local box = nil
        task.spawn(function() box = { pcall(require, mod) } end)
        local t0, lim = os.clock(), timeoutSec or 2.5
        while box == nil and (os.clock() - t0) < lim do task.wait(0.05) end
        if box == nil then return false, "timeout" end
        return box[1], box[2]
    end

    if genvRef then
        local env = genvRef
        env.XuantamToggle3D = function(forceState)
            if not syncRunAlive() then return false end
            if forceState ~= nil then DISABLE_3D_RENDER = not (forceState == true)
            else DISABLE_3D_RENDER = not DISABLE_3D_RENDER end
            pcall(RunService.Set3dRenderingEnabled, RunService, not DISABLE_3D_RENDER)
            pcall(function() GuiService.TouchControlsEnabled = not DISABLE_3D_RENDER end)
            pcall(function()
                local pg = lp:FindFirstChildOfClass("PlayerGui")
                local bd = pg and pg:FindFirstChild("XuantamNo3dBackdrop")
                if bd then bd.Enabled = DISABLE_3D_RENDER end
            end)
            pcall(function()
                local cam = Workspace.CurrentCamera
                if cam then
                    if DISABLE_3D_RENDER then
                        if S.origCamType == nil then S.origCamType = cam.CameraType end
                        cam.CameraType = Enum.CameraType.Scriptable
                    else
                        cam.CameraType = S.origCamType or Enum.CameraType.Custom
                    end
                end
            end)
            IDLE_FPS_CAP = DISABLE_3D_RENDER and 5 or 30
            TARGET_FPS_CAP = DISABLE_3D_RENDER and 10 or 60
            enforceFpsGovernor(true)
            return not DISABLE_3D_RENDER
        end

        env.XuantamStats = function()
            local ramMb = 0
            pcall(function() ramMb = math.floor(Stats:GetTotalMemoryUsageMb() + 0.5) end)
            local info = string.format(
                "[XUANTAM SVIP V6.3] 3D=%s | FPS=%d | RAM=%dMB (Tier %d) | Strip=%d | Simp=%d | Del=%d | QDrop=%d",
                tostring(not DISABLE_3D_RENDER), Runtime.lastFps, ramMb, Runtime.ramTier,
                Runtime.stripped, Runtime.simplified, Runtime.destroyed, Runtime.queueDropped
            )
            print(info)
            return info
        end

        env.XuantamOptiStop = function(restoreFps)
            runAlive = false
            env.__XUANTAM_HEADLESS_ACTIVE = false
            env.__XUANTAM_HEADLESS_DONE = false
            env.__XUANTAM_HEADLESS_SIG = nil
            env.__XUANTAM_HEADLESS_RUN = (tonumber(env.__XUANTAM_HEADLESS_RUN) or 0) + 1
            for _, k in ipairs({ "__XUANTAM_HEADLESS_CONN", "__XUANTAM_HEADLESS_REP_CONN", "__XUANTAM_HEADLESS_FX_NET_CONN" }) do
                local c = env[k]; if c then pcall(_disconnectConn, c) end; env[k] = nil
            end
            for i = 1, #S.extraConns do pcall(_disconnectConn, S.extraConns[i]) end; table.clear(S.extraConns)
            for p, c in pairs(S.playerConns) do pcall(_disconnectConn, c); S.playerConns[p] = nil end
            for a, c in pairs(S.animConns) do pcall(_disconnectConn, c); S.animConns[a] = nil end
            for inst, sc in pairs(S.fxStubs) do pcall(_disconnectConn, sc); S.fxStubs[inst] = nil end
            for i = 1, #S.disabledRunConns do pcall(_enableConn, S.disabledRunConns[i]) end; table.clear(S.disabledRunConns)
            for i = 1, #S.disabledRemoteConns do pcall(_enableConn, S.disabledRemoteConns[i]) end; table.clear(S.disabledRemoteConns)
            for i = 1, #S.hookedModulesBackup do local b = S.hookedModulesBackup[i]; pcall(function() b.tbl[b.key] = b.orig end) end; table.clear(S.hookedModulesBackup)
            if S.varsTableRef ~= nil and S.origPotatoMode ~= nil then pcall(function() S.varsTableRef.PotatoMode = S.origPotatoMode end) end
            for i = 1, #S.disabledScripts do pcall(_enableScript, S.disabledScripts[i]) end; table.clear(S.disabledScripts)
            for sg in pairs(S.disabledGuis) do pcall(_enableGui, sg) end
            for cg in pairs(S.disabledCGuis) do pcall(_enableGui, cg) end
            for rf in pairs(S.hiddenRGuiFrames) do pcall(_showGuiObj, rf) end
            if S.origCamType ~= nil then pcall(function() local cam = Workspace.CurrentCamera; if cam then cam.CameraType = S.origCamType end end); S.origCamType = nil end
            pcall(function() local pg = lp:FindFirstChildOfClass("PlayerGui"); local bd = pg and pg:FindFirstChild("XuantamNo3dBackdrop"); if bd then bd:Destroy() end end)
            pcall(RunService.Set3dRenderingEnabled, RunService, true)
            pcall(function() GuiService.TouchControlsEnabled = true; GuiService.AutoSelectGuiEnabled = true end)
            pcall(function() Services.Chat.BubbleChatEnabled = true end)
            local raw = env.__XUANTAM_ORIG_SETFPSCAP
            env.__XUANTAM_FPS_WRAPPER = nil; env.__XUANTAM_FPS_WRAPPED = false
            if type(raw) == "function" then pcall(function() env.setfpscap = raw end); pcall(raw, tonumber(restoreFps) or 60) end
            return true
        end
    end

    local Ops = {}

    -- [A] Hook TweenService & Debris
    do
        local PURE_FX = {
            ParticleEmitter = true, Sound = true, Explosion = true, BillboardGui = true, SurfaceGui = true,
            Beam = true, Trail = true, PointLight = true, SpotLight = true, SurfaceLight = true,
        }
        local function isCollapsible(obj, props)
            if obj:IsA("ValueBase") or obj:IsA("Camera") or obj:IsA("Humanoid") or obj:IsA("Seat") or obj:IsA("VehicleSeat") or obj:IsA("BodyMover") or obj:IsA("Constraint") then return false end
            if obj.Name == "HumanoidRootPart" then return false end
            local ch = lp.Character
            if ch and (obj == ch or obj:IsDescendantOf(ch)) then return false end
            if obj:IsDescendantOf(CoreGuiSvc) or (S.hiddenUiRoot and obj:IsDescendantOf(S.hiddenUiRoot)) then return false end
            if type(props) == "table" and (props.CFrame ~= nil or props.Position ~= nil or props.WorldPivot ~= nil) then
                if obj:IsA("BasePart") or obj:IsA("Model") then
                    local df, tf = getDebrisFolder(), getThingsFolder()
                    if not ((df and obj:IsDescendantOf(df)) or (tf and obj:IsDescendantOf(tf))) then return false end
                end
            end
            return true
        end
        if hookfunction and newcclosure and genvRef and not genvRef.__XT_SVIP_TWEEN_HOOKED then
            genvRef.__XT_SVIP_TWEEN_HOOKED = true
            pcall(function()
                local COLLAPSED = TweenInfo.new(0.001, Enum.EasingStyle.Linear, Enum.EasingDirection.Out, 0, false, 0)
                local origCreate
                origCreate = hookfunction(Services.TweenService.Create, newcclosure(function(self, obj, info, props, ...)
                    if genvRef.__XUANTAM_HEADLESS_ACTIVE and typeof(info) == "TweenInfo" and typeof(obj) == "Instance" then
                        if info.Time > 0.01 or info.RepeatCount ~= 0 then
                            local okC, col = pcall(isCollapsible, obj, props)
                            if okC and col then info = COLLAPSED end
                        end
                    end
                    return origCreate(self, obj, info, props, ...)
                end))
            end)
            pcall(function()
                local origAdd
                origAdd = hookfunction(Services.Debris.AddItem, newcclosure(function(self, item, lt, ...)
                    if genvRef.__XUANTAM_HEADLESS_ACTIVE and typeof(item) == "Instance" and (tonumber(lt) or 0) > 0.02 then
                        local ch = lp.Character
                        if not (ch and (item == ch or item:IsDescendantOf(ch))) then
                            local nm = item.Name
                            if nm ~= "Medium" and nm ~= "Small" and nm ~= "Large" and not nm:find("SafeFloor", 1, true) and not nm:find("Arrow", 1, true) then
                                local df = getDebrisFolder()
                                if PURE_FX[item.ClassName] or (df and item:IsDescendantOf(df)) then lt = 0.02 end
                            end
                        end
                    end
                    return origAdd(self, item, lt, ...)
                end))
            end)
        end
    end

    -- [B] Visual Scripts, Render Loops, FX Remotes & PS99 Client Modules
    do
        local VIS_PAT = {
            "eggopeningfrontend", "egg opening", "guifx", "worldfx", "machine animations", "vfx", "turkeyfx",
            "particle", "sound", "music", "ambient", "footstep", "minimap", "balloon", "rainbow trail", "guifx.rainbow",
            "arrow3d", "arrowpointer", "camerashake", "screenshake", "screen shake", "firework", "confetti",
            "wings hud", "ultimates hud", "leveling xp bar", "bottom buttons", "hide important ui", "achievements",
            "weather", "popup", "toast", "banner", "lighting manager", "card flashing", "player statues",
            "mini leaderboards", "spawn leaderboards", "league leaderboards", "trials monday", "join event sidebar",
            "adminshows", "misc.water", "tilevisibility", "pumpkintycooncmds.shore", "clientboat", "blunder",
            "statue", "emotes", "emotewheel", "emote wheel", "splash", "ripple", "bobbing",
            "notificationinstance", "coinsounds", "breakprofiler", "damagenumber",
            "cameramodule", "dynamicthumbstick", "touchjump", "touchthumbstick", "snowflakes", "sleighfx", "workshopfx",
        }
        local CORE_KEEP = {
            "breakablefrontend", "leaderboardcmds", "tabcontroller", "instancingcmds", "clientplot", "plotcmds",
            "playerpet", "custompet", "petcmds", "petnetworking", "eggcmds", "customeggscmds", "eventupgradecmds",
            "machinecmds", "boostcmds", "fruitcmds", "potioncmds", "enchantcmds", "lootboxcmds", "sprinklercmds",
            "presentcmds", "settingscmds", "currencycmds", "daycarecmds", "inventorycmds", "rapcmds",
            "autofarmcmds", "orbcmds", "variables", "signal", "fflags", "auto farm", "auto hatch", "autobreak",
            "network", "save", "smartcache", "breakables", "orbs", "lootbags", "zone", "rebirth", "mastery",
            "quest", "merchant", "ultimate", "upgrade", "teleport", "pickup", "collect", "clan", "rank",
            "event", "boss", "mail", "craft", "gift", "workshop", "christmas", "sleigh", "rng", "hoverboard",
        }
        local HARD_PROT = { "handshake", "anticheat", "anti-cheat", "antiafk", "idled", "kick", "ping", "replicat", "loader", "remote", "network", "teleport", "controlmodule", "adddebris" }
        local REMOTE_FX_PAT = { "vfx", "fx", "effect", "sound", "audio", "music", "particle", "notification", "popup", "camerashake", "screenshake", "firework", "confetti", "toast", "banner", "explosion" }
        local REMOTE_KEEP = { "breakable", "orb", "lootbag", "egg", "pet", "trade", "mail", "currency", "item", "inventory", "teleport", "zone", "instance", "damage", "reward", "hatch", "quest", "rank", "booth", "claim", "ping" }
        local PS99_EXACT_FX = {
            ["TNT_Animate"] = true, ["Breakables_UpdatePets"] = true, ["Breakables_Bonus"] = true,
            ["Breakables_DestroyEffect"] = true, ["Enchant_Equip_Animation"] = true,
            ["Random Events: Coin Jar Data"] = true, ["Fruits: Activated"] = true,
            ["Potions: Activated"] = true, ["Potions: Particles"] = true,
            ["XPPotions: Particles"] = true, ["New Machine VFX"] = true, ["Magic Orbs: Fire"] = true,
            ["Lootbags_Effect"] = true, ["Gold Machine: Activate"] = true, ["Rainbow Machine: Activate"] = true,
            ["Eggs_PlayOpenAnimation"] = true, ["Orbs: Render"] = true,
        }
        local PROT_GUI_KW = { "xuantam", "auto_leaderboard", "kaitun", "dashboard", "hub", "delta", "noka", "codex", "arceus", "krnl", "fluent", "rayfield", "orion", "windui", "luarmor" }

        local function matchLow(low, list)
            for i = 1, #list do if low:find(list[i], 1, true) then return true end end
            return false
        end
        local SVC_PRE = { "Players." .. lp.Name .. ".", "Workspace." .. lp.Name .. ".", "ReplicatedStorage.", "ReplicatedFirst.", "StarterPlayer." }
        local function relPath(str)
            local sp = tostring(str or "")
            for i = 1, #SVC_PRE do
                local pre = SVC_PRE[i]
                if sp:sub(1, #pre) == pre then return sp:sub(#pre + 1) end
            end
            return sp
        end
        local function isCoreLow(low)
            if matchLow(low, HARD_PROT) then return true end
            if low:find("eggopening", 1, true) or low:find("egg opening", 1, true)
                or low:find("worldfx", 1, true) or low:find("guifx", 1, true) or low:find("ultimates hud", 1, true)
                or low:find("damagenumber", 1, true) or low:find("coinsounds", 1, true) or low:find("breakprofiler", 1, true)
                or low:find("cameramodule", 1, true) or low:find("dynamicthumbstick", 1, true)
                or low:find("touchjump", 1, true) or low:find("touchthumbstick", 1, true) then
                return false
            end
            return matchLow(low, CORE_KEEP)
        end

        Ops.isProtectedGui = function(sg)
            if not sg then return true end
            local n = sg.Name
            if n == "Main" or n == "XuantamNo3dBackdrop" or n == "XuantamTabLabel" or n == "Auto_Leaderboard_HUD" then return true end
            local low = string.lower(n)
            for i = 1, #PROT_GUI_KW do if low:find(PROT_GUI_KW[i], 1, true) then return true end end
            if n == "_FullscreenTestGui" or n == "_DeviceTestGui" then return false end
            if not isPs99GameFast() then return true end
            return not PS99_RUNTIME_MUTE_GUIS[n]
        end

        Ops.disableVisualLocalScripts = function()
            if not isPs99GameFast() then return end
            local ps = lp:FindFirstChildOfClass("PlayerScripts")
            if not ps then return end
            for _, inst in ipairs(ps:GetDescendants()) do
                if inst.ClassName == "LocalScript" and not inst.Disabled then
                    local v = S.scriptVerdictCache[inst]
                    if v == nil then
                        local low = string.lower(relPath(inst:GetFullName()))
                        v = (not isCoreLow(low) and matchLow(low, VIS_PAT)) and "d" or "k"
                        S.scriptVerdictCache[inst] = v
                    end
                    if v == "d" and pcall(_disableScript, inst) and not S.seenDisabledScripts[inst] then
                        S.seenDisabledScripts[inst] = true
                        S.disabledScripts[#S.disabledScripts + 1] = inst
                    end
                end
            end
        end

        local rCache = {}
        Ops.pruneVisualRenderLoops = function(coreOnly)
            if not getconnections then return end
            local function scan(sig)
                if not sig then return end
                local okC, conns = pcall(getconnections, sig)
                if not okC or type(conns) ~= "table" then return end
                for i = 1, #conns do
                    local c = conns[i]
                    if c and c.Enabled then
                        local fn = c.Function
                        if fn and not (iscclosure and iscclosure(fn)) then
                            local okS, src = pcall(debug.info, fn, "s")
                            if okS and type(src) == "string" and src ~= "" and src ~= "[C]" then
                                local v = rCache[src]
                                if v == nil then
                                    local isG = (src:sub(1, 18) == "ReplicatedStorage." or src:sub(1, 8) == "Players." or src:sub(1, 14) == "StarterPlayer.")
                                    if isG then
                                        local low = string.lower(relPath(src))
                                        v = (not isCoreLow(low) and matchLow(low, VIS_PAT)) and "d" or "k"
                                    else
                                        v = "k"
                                    end
                                    rCache[src] = v
                                end
                                if v == "d" and pcall(_disableConn, c) and not S.trackedDisabledRun[c] then
                                    S.trackedDisabledRun[c] = true
                                    S.disabledRunConns[#S.disabledRunConns + 1] = c
                                end
                            end
                        end
                    end
                end
            end
            scan(RunService.RenderStepped)
            scan(RunService.Heartbeat)
            if not coreOnly then
                if RunService.PreRender then scan(RunService.PreRender) end
                if RunService.PreAnimation then scan(RunService.PreAnimation) end
                scan(RunService.Stepped)
            end
        end

        local function FX_NOOP() end
        local fxCache, fxNetWatched, fxDirty, fxWatchConn = nil, nil, true, nil
        Ops.muteVisualRemoteListeners = function()
            if not getconnections or not isPs99GameFast() then return end
            local nf = ReplicatedStorage:FindFirstChild("Network")
            if nf and fxNetWatched ~= nf then
                fxNetWatched, fxDirty = nf, true
                if fxWatchConn then pcall(_disconnectConn, fxWatchConn) end
                fxWatchConn = nf.ChildAdded:Connect(function() if runAlive then fxDirty = true end end)
                if genvRef then
                    if genvRef.__XUANTAM_HEADLESS_FX_NET_CONN then pcall(_disconnectConn, genvRef.__XUANTAM_HEADLESS_FX_NET_CONN) end
                    genvRef.__XUANTAM_HEADLESS_FX_NET_CONN = fxWatchConn
                end
            end
            if fxCache == nil or fxDirty then
                local tgt = nf or ReplicatedStorage
                local okD, desc = pcall(tgt.GetDescendants, tgt)
                if not okD or not desc then return end
                local found = {}
                for i = 1, #desc do
                    local inst = desc[i]
                    local cls = inst.ClassName
                    if cls == "RemoteEvent" or cls == "UnreliableRemoteEvent" then
                        local nm = inst.Name
                        if PS99_EXACT_FX[nm] then
                            found[#found + 1] = { inst, true }
                        else
                            local low = string.lower(nm)
                            if matchLow(low, REMOTE_FX_PAT) and not matchLow(low, REMOTE_KEEP) then
                                found[#found + 1] = { inst, false }
                            end
                        end
                    end
                end
                fxCache, fxDirty = found, false
            end
            for i = 1, #fxCache do
                local e = fxCache[i]
                local inst, exact = e[1], e[2]
                if inst and inst.Parent then
                    local okC, conns = pcall(getconnections, inst.OnClientEvent)
                    if okC and type(conns) == "table" then
                        local stub = S.fxStubs[inst]
                        local disAny, hasOth = false, false
                        for j = 1, #conns do
                            local c = conns[j]
                            if c and c ~= stub and c.Enabled then
                                local fn = c.Function
                                if not fn or (iscclosure and iscclosure(fn)) or fn == FX_NOOP then
                                    hasOth = true
                                else
                                    local okS, src = pcall(debug.info, fn, "s")
                                    if okS and type(src) == "string" and (src:sub(1, 18) == "ReplicatedStorage." or src:sub(1, 8) == "Players.") then
                                        if exact or not isCoreLow(string.lower(relPath(src))) then
                                            if pcall(_disableConn, c) then
                                                disAny = true
                                                if not S.trackedDisabledRem[c] then
                                                    S.trackedDisabledRem[c] = true
                                                    S.disabledRemoteConns[#S.disabledRemoteConns + 1] = c
                                                end
                                            end
                                        else hasOth = true end
                                    else hasOth = true end
                                end
                            end
                        end
                        if disAny and not stub and not hasOth then
                            local okSt, stC = pcall(inst.OnClientEvent.Connect, inst.OnClientEvent, FX_NOOP)
                            if okSt and stC then S.fxStubs[inst] = stC end
                        end
                    end
                end
            end
        end

        local NOOP_OBJ = {}
        local function NOOP_FN() return NOOP_OBJ end
        setmetatable(NOOP_OBJ, { __index = function() return NOOP_FN end, __newindex = function() end, __call = function() return NOOP_OBJ end })
        local function hookRev(tbl, k, rep)
            local orig = tbl[k]
            if type(orig) == "function" and orig ~= rep and pcall(function() tbl[k] = rep end) then
                S.hookedModulesBackup[#S.hookedModulesBackup + 1] = { tbl = tbl, key = k, orig = orig }
            end
        end
        local function neuterMod(mi, skipPfx)
            if not mi or mi.ClassName ~= "ModuleScript" or S.mutedModules[mi] then return end
            S.mutedModules[mi] = true
            local okM, mod = safeRequire(mi, 2.5)
            if okM and type(mod) == "table" then
                for k, v in pairs(mod) do
                    if type(v) == "function" then
                        local kl = string.lower(tostring(k))
                        local sk = false
                        if skipPfx then for i = 1, #skipPfx do if kl:sub(1, #skipPfx[i]) == skipPfx[i] then sk = true; break end end end
                        if not sk then hookRev(mod, k, NOOP_FN) end
                    end
                end
            end
        end
        Ops.muteVisualWorldFxModules = function()
            local lib = ReplicatedStorage:FindFirstChild("Library")
            if not lib then return end
            local au = lib:FindFirstChild("Audio"); if au then neuterMod(au, { "is", "has", "get" }) end
            local cli = lib:FindFirstChild("Client"); if not cli then return end
            for _, fn in ipairs({ "WorldFX", "GUIFX" }) do
                local f = cli:FindFirstChild(fn)
                if f then for _, sub in ipairs(f:GetDescendants()) do if sub.ClassName == "ModuleScript" then neuterMod(sub, { "is", "has", "get" }) end end end
            end
            for _, en in ipairs({ "EggOpeningFrontend", "EggOpeningCmds" }) do
                local em = cli:FindFirstChild(en)
                if em and em.ClassName == "ModuleScript" and not S.mutedModules[em] then
                    S.mutedModules[em] = true
                    local okE, mod = safeRequire(em, 2.5)
                    if okE and type(mod) == "table" then for _, k in ipairs({ "Play", "OpenEgg", "Animate", "Render" }) do hookRev(mod, k, NOOP_FN) end end
                end
            end
            for _, mn in ipairs({ "CurrencyBurst", "DamageNumbers" }) do local fm = cli:FindFirstChild(mn); if fm then neuterMod(fm, { "is", "has", "get" }) end end
            local nm = cli:FindFirstChild("NotificationCmds")
            if nm and nm.ClassName == "ModuleScript" and not S.mutedModules[nm] then
                S.mutedModules[nm] = true
                local okN, mod = safeRequire(nm, 2.5)
                if okN and type(mod) == "table" then
                    if type(mod.Message) == "table" then for k, v in pairs(mod.Message) do if type(v) == "function" then hookRev(mod.Message, k, NOOP_FN) end end end
                    hookRev(mod, "Alert", NOOP_FN)
                end
            end
        end
    end

    -- [C] Zero-Closure / Zero-Concat Fast Stripper + Terrain/Lighting/Audio
    local STRIP_FAST_CLASSES, STRIP_INITIAL_CLASSES, STRIP_REP_CLASSES
    local MAT_SMOOTH = Enum.Material.SmoothPlastic
    do
        local ZERO_LIFE, ZERO_SIZE, ONE_TR = NumberRange.new(0), NumberSequence.new(0), NumberSequence.new(1)
        local LOD_DIS, FLUID_COL = Enum.ModelLevelOfDetail.Disabled, Enum.FluidFidelity.UseCollisionGeometry
        local UNSAFE_ANC = { INTERACT = true, Breakables = true, Lootbags = true, Orbs = true }
        local mAudioCol, mFluidF, mMeshTex, mMeshDbl, mMeshFluid, mModelLod, mSaProps = 0, 0, 0, 0, 0, 0, 0
        local function probeMode(inst, prop, val)
            if pcall(_writePropDirect, inst, prop, val) then return 1 end
            if hasSetHidden and pcall(sethiddenproperty, inst, prop, val) then return 2 end
            return -1
        end
        local function isLocalAnim(inst)
            local ch = lp.Character
            if ch and inst:IsDescendantOf(ch) then return true end
            local m = inst:FindFirstAncestorOfClass("Model")
            return m ~= nil and m.Name == lp.Name
        end
        Ops.silenceAnimator = function(anim)
            if not anim or anim.ClassName ~= "Animator" or isLocalAnim(anim) then return end
            pcall(_writePropDirect, anim, "PreferLodEnabled", true)
            local okT, trks = pcall(anim.GetPlayingAnimationTracks, anim)
            if okT and trks then for i = 1, #trks do pcall(_stopTrackZero, trks[i]) end end
            if not S.animConns[anim] then
                local okC, c = pcall(anim.AnimationPlayed.Connect, anim.AnimationPlayed, function(t) if runAlive then pcall(_stopTrackZero, t) end end)
                if okC and c then S.animConns[anim] = c end
            end
        end
        local function isParentSafe(p)
            if not p or p == Workspace then return true end
            local c = S.quietAncestorCache[p]; if c ~= nil then return c end
            local cur, safe = p, true
            while cur and cur ~= Workspace do
                if UNSAFE_ANC[cur.Name] or cur:FindFirstChildOfClass("Humanoid") ~= nil then safe = false; break end
                cur = cur.Parent
            end
            if cur ~= Workspace then safe = false end
            S.quietAncestorCache[p] = safe; return safe
        end
        local function stripBasePart(i)
            i.Material = MAT_SMOOTH; i.Reflectance = 0; i.CastShadow = false
            if mAudioCol == 1 then i.AudioCanCollide = false elseif mAudioCol == 2 then pcall(sethiddenproperty, i, "AudioCanCollide", false) elseif mAudioCol == 0 then mAudioCol = probeMode(i, "AudioCanCollide", false) end
            if mFluidF == 1 then i.EnableFluidForces = false elseif mFluidF == 2 then pcall(sethiddenproperty, i, "EnableFluidForces", false) elseif mFluidF == 0 then mFluidF = probeMode(i, "EnableFluidForces", false) end
            if not i.CanCollide and i.ClassName ~= "Seat" and i.ClassName ~= "VehicleSeat" then
                local p = i.Parent
                if p and isParentSafe(p) and i:FindFirstChildOfClass("TouchTransmitter") == nil and i:FindFirstChildOfClass("ClickDetector") == nil and i:FindFirstChildOfClass("ProximityPrompt") == nil then
                    i.CanTouch = false; i.CanQuery = false
                end
            end
        end
        local function stripMeshPart(i)
            stripBasePart(i)
            if mMeshTex == 1 then i.TextureID = "" elseif mMeshTex == 2 then pcall(sethiddenproperty, i, "TextureID", "") elseif mMeshTex == 0 then mMeshTex = probeMode(i, "TextureID", "") end
            if i.DoubleSided then
                if mMeshDbl == 1 then i.DoubleSided = false elseif mMeshDbl == 2 then pcall(sethiddenproperty, i, "DoubleSided", false) elseif mMeshDbl == 0 then mMeshDbl = probeMode(i, "DoubleSided", false) end
            end
            if mMeshFluid == 1 then i.FluidFidelity = FLUID_COL elseif mMeshFluid == 2 then pcall(sethiddenproperty, i, "FluidFidelity", FLUID_COL) elseif mMeshFluid == 0 then mMeshFluid = probeMode(i, "FluidFidelity", FLUID_COL) end
        end
        local function stripSA(i)
            if mSaProps == 1 then i.ColorMap = ""; i.MetalnessMap = ""; i.NormalMap = ""; i.RoughnessMap = ""
            elseif mSaProps == 2 then pcall(sethiddenproperty, i, "ColorMap", ""); pcall(sethiddenproperty, i, "MetalnessMap", ""); pcall(sethiddenproperty, i, "NormalMap", ""); pcall(sethiddenproperty, i, "RoughnessMap", "")
            elseif mSaProps == 0 then mSaProps = probeMode(i, "ColorMap", ""); if mSaProps == 1 then i.MetalnessMap = ""; i.NormalMap = ""; i.RoughnessMap = "" end end
        end
        local function stripSound(s) s.Volume = 0; if s.Looped then s.Looped = false; s:Stop(); s.SoundId = "" end end
        local function stripParticle(i) i.Enabled = false; i.Rate = 0; i.Lifetime = ZERO_LIFE; i.Size = ZERO_SIZE; i.Transparency = ONE_TR; i.Texture = ""; i:Clear() end
        local function stripBeam(i) i.Enabled = false; i.Texture = ""; i.Segments = 1; i.Transparency = ONE_TR; i.Width0 = 0; i.Width1 = 0 end
        local function stripTrail(i) i.Enabled = false; i.Texture = ""; i.Lifetime = 0; i.MinLength = 9999; i.Transparency = ONE_TR end
        local function stripFire(i) i.Enabled = false; i.Size = 0; i.Heat = 0 end
        local function stripSmoke(i) i.Enabled = false; i.Opacity = 0; i.Size = 0 end
        local function stripLight(i) i.Enabled = false; i.Brightness = 0 end
        local function stripHighlight(i) i.Enabled = false; i.FillTransparency = 1; i.OutlineTransparency = 1 end
        local function stripDecal(i) i.Transparency = 1; i.Texture = "" end
        local function stripSpecialMesh(i) i.TextureId = "" end
        local function stripBillboard(i) i.Enabled = false; i.MaxDistance = 1 end
        local function stripSurfaceGui(i) i.Enabled = false; i.PixelsPerStud = 1 end
        local function stripModelLod(i)
            if DISABLE_3D_RENDER and i.LevelOfDetail ~= LOD_DIS then
                if mModelLod == 1 then i.LevelOfDetail = LOD_DIS elseif mModelLod == 2 then pcall(sethiddenproperty, i, "LevelOfDetail", LOD_DIS) elseif mModelLod == 0 then mModelLod = probeMode(i, "LevelOfDetail", LOD_DIS) end
            end
        end

        local HANDLERS = {
            MeshPart = stripMeshPart, Part = stripBasePart, WedgePart = stripBasePart, CornerWedgePart = stripBasePart,
            TrussPart = stripBasePart, UnionOperation = stripBasePart, SpawnLocation = stripBasePart,
            SurfaceAppearance = stripSA, WrapLayer = _disableEnabled, BillboardGui = stripBillboard, SurfaceGui = stripSurfaceGui,
            Decal = stripDecal, Texture = stripDecal, ParticleEmitter = stripParticle, Trail = stripTrail, Beam = stripBeam,
            Fire = stripFire, Smoke = stripSmoke, Sparkles = _disableEnabled, PointLight = stripLight, SpotLight = stripLight,
            SurfaceLight = stripLight, Highlight = stripHighlight, ForceField = _hideVisible, SelectionBox = _hideVisible,
            SpecialMesh = stripSpecialMesh, Sound = stripSound, ViewportFrame = _hideVisible, Animator = Ops.silenceAnimator, Model = stripModelLod,
        }
        STRIP_FAST_CLASSES = {
            ParticleEmitter = true, Trail = true, Beam = true, Fire = true, Smoke = true, Sparkles = true,
            Decal = true, Texture = true, Sound = true, BillboardGui = true, SurfaceGui = true,
            PointLight = true, SpotLight = true, SurfaceLight = true, Highlight = true, ForceField = true,
            SelectionBox = true, SpecialMesh = true, MeshPart = true, Part = true, WedgePart = true,
            CornerWedgePart = true, TrussPart = true, UnionOperation = true, SurfaceAppearance = true,
            WrapLayer = true, ViewportFrame = true, Animator = true,
        }
        STRIP_INITIAL_CLASSES = { SpawnLocation = true, Model = true }
        for k, v in pairs(STRIP_FAST_CLASSES) do STRIP_INITIAL_CLASSES[k] = v end
        STRIP_REP_CLASSES = { Sound = true, ParticleEmitter = true, Trail = true, Beam = true, Decal = true, Texture = true, SurfaceAppearance = true, PointLight = true, SpotLight = true, SurfaceLight = true, Highlight = true, MeshPart = true, SpecialMesh = true }

        local function stripUnsafe(inst)
            local nm = inst.Name
            if nm:find("SafeFloor", 1, true) then return end
            if nm == "Highlight" and inst.Parent and inst.Parent.Name == "RenderedEggs" then return end
            local h = HANDLERS[inst.ClassName]
            if h then h(inst); Runtime.stripped += 1
            elseif inst:IsA("SoundEffect") then inst.Enabled = false; Runtime.stripped += 1 end
        end
        Ops.stripInstance = function(inst) if inst then pcall(stripUnsafe, inst) end end

        Ops.clearTerrainVoxels = function()
            local ter = Workspace:FindFirstChildOfClass("Terrain")
            if not ter then return end
            pcall(ter.Clear, ter)
            pcall(function() ter.WaterWaveSize = 0; ter.WaterWaveSpeed = 0; ter.WaterReflectance = 0; ter.WaterTransparency = 1 end)
            setHiddenOnly(ter, "Decoration", false)
        end
        Ops.stripLightingAndTerrain = function()
            pcall(function()
                local lib = ReplicatedStorage:FindFirstChild("Library")
                local vi = lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables")))
                if vi and vi.ClassName == "ModuleScript" then
                    local okV, vars = safeRequire(vi, 2.5)
                    if okV and type(vars) == "table" then
                        if S.origPotatoMode == nil then S.origPotatoMode = vars.PotatoMode end
                        S.varsTableRef = vars; vars.PotatoMode = true
                    end
                end
            end)
            pcall(function()
                for _, c in ipairs(Lighting:GetChildren()) do
                    if c:IsA("PostEffect") or c.ClassName == "Clouds" then pcall(_disableEnabled, c)
                    elseif c.ClassName == "Atmosphere" then pcall(function() c.Density = 0; c.Haze = 0; c.Glare = 0 end)
                    elseif c.ClassName == "Sky" then pcall(function() c.SkyboxBk = ""; c.SkyboxDn = ""; c.SkyboxFt = ""; c.SkyboxLf = ""; c.SkyboxRt = ""; c.SkyboxUp = ""; c.StarCount = 0; c.CelestialBodiesShown = false end) end
                end
            end)
            Ops.clearTerrainVoxels()
            if Services.MaterialService then setHiddenOnly(Services.MaterialService, "Use2022Materials", false) end
            pcall(function()
                for _, s in ipairs(SoundService:GetDescendants()) do
                    if s.ClassName == "Sound" then pcall(stripSound, s)
                    elseif s.ClassName == "SoundGroup" then pcall(_writePropDirect, s, "Volume", 0)
                    elseif s:IsA("SoundEffect") then pcall(_disableEnabled, s) end
                end
            end)
        end
    end

    -- [D] 1-Pass Entity Simplifier, Scenery, Other Players, Backdrop & Chunked Sweep
    do
        local ENTITY_DEL = {
            SpecialMesh = true, Decal = true, Texture = true, ParticleEmitter = true, Trail = true, Beam = true,
            Fire = true, Smoke = true, Sparkles = true, BillboardGui = true, SurfaceGui = true, PointLight = true,
            SpotLight = true, SurfaceLight = true, Highlight = true, SurfaceAppearance = true, Sound = true,
            Animator = true, AnimationController = true, Motor6D = true, Weld = true,
        }
        local INTERACT = { ClickDetector = true, TouchTransmitter = true, ProximityPrompt = true }
        local protScratch = {}
        local function safeDel(inst) if pcall(_destroyInst, inst) then Runtime.destroyed += 1 end end
        local function setMinPart(p, hideTr, noTouch, allowQ)
            if hideTr then p.Transparency = 1 end
            p.CastShadow = false; p.Material = MAT_SMOOTH; p.Reflectance = 0; p.CanCollide = false
            if noTouch then p.CanTouch = false; p.CanQuery = allowQ end
        end

        Ops.simplifyEntityModel = function(model, isPick)
            if not model or not model.Parent or S.simplifiedEntities[model] then return end
            S.simplifiedEntities[model] = true; Runtime.simplified += 1
            if model.ClassName ~= "Model" and model:IsA("BasePart") then
                pcall(setMinPart, model, DISABLE_3D_RENDER, not isPick, false)
                for _, d in ipairs(model:GetChildren()) do if ENTITY_DEL[d.ClassName] then safeDel(d) end end
                return
            end
            local keep = (model.ClassName == "Model") and (model.PrimaryPart or model:FindFirstChild("HumanoidRootPart") or model:FindFirstChildWhichIsA("BasePart")) or nil
            local isBrk = (model.Parent and model.Parent.Name == "Breakables") == true
            if keep and keep:IsA("BasePart") then pcall(setMinPart, keep, DISABLE_3D_RENDER, not isPick, isBrk) end
            local okD, desc = pcall(model.GetDescendants, model)
            if not okD or not desc or #desc == 0 then return end
            local hasProt = false
            for i = 1, #desc do
                local d = desc[i]
                if INTERACT[d.ClassName] then
                    local anc = d.Parent
                    while anc and anc ~= model do protScratch[anc] = true; hasProt = true; anc = anc.Parent end
                end
            end
            for i = 1, #desc do
                local d = desc[i]
                if d ~= keep and d.Parent and not INTERACT[d.ClassName] then
                    if ENTITY_DEL[d.ClassName] then safeDel(d)
                    elseif d:IsA("BasePart") then
                        if hasProt and protScratch[d] then pcall(setMinPart, d, DISABLE_3D_RENDER, false, true)
                        else safeDel(d) end
                    end
                end
            end
            if hasProt then table.clear(protScratch) end
        end

        local DEBRIS_KEEP = { PERSISTENT = true, TravelingMerchant = true, Currency = true, GREYBOX_WIP = true, Ragdolls = true, ASSETS = true, Medium = true, Small = true, Large = true, Arrow = true, ArrowPointer = true, ArrowPointer3D = true }
        Ops.cleanTopDebris = function(folder)
            if not folder then return end
            for _, c in ipairs(folder:GetChildren()) do
                local cn = c.Name
                if not (c.ClassName == "Folder" or DEBRIS_KEEP[cn] or cn:sub(-3) == "Tag" or cn:sub(1, 1) == "_" or cn:find("SafeFloor", 1, true) or cn:find("Arrow", 1, true)) then
                    safeDel(c)
                end
            end
        end

        local OTHER_DEL = { Accessory = true, Hat = true, Shirt = true, Pants = true, ShirtGraphic = true, CharacterMesh = true, SurfaceAppearance = true, WrapLayer = true, WrapTarget = true, FaceControls = true, IKControl = true }
        local function ghostP(p) p.Transparency = 1; p.CastShadow = false; p.CanCollide = false; p.CanTouch = false; p.CanQuery = false; p.Massless = true end
        Ops.freezeChar = function(ch, isOther)
            if not ch then return end
            local aS = ch:FindFirstChild("Animate"); if aS and aS.ClassName == "LocalScript" then pcall(_disableScript, aS) end
            local hum = ch:FindFirstChildOfClass("Humanoid")
            if hum then
                if isOther then pcall(_writePropDirect, hum, "EvaluateStateMachine", false) end
                local anim = hum:FindFirstChildOfClass("Animator")
                if anim then
                    if isOther then Ops.silenceAnimator(anim)
                    else local okT, ts = pcall(anim.GetPlayingAnimationTracks, anim); if okT and ts then for i = 1, #ts do pcall(_stopTrackZero, ts[i]) end end end
                end
            end
            for _, inst in ipairs(ch:GetDescendants()) do
                if isOther and (OTHER_DEL[inst.ClassName] or inst:IsA("Accessory")) then safeDel(inst)
                else Ops.stripInstance(inst); if isOther and inst:IsA("BasePart") then pcall(ghostP, inst) end end
            end
        end

        Ops.setupGuis = function(topOnly)
            local pg = lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 4)
            if not pg then return end
            if not topOnly and not pg:FindFirstChild("XuantamNo3dBackdrop") then
                pcall(function()
                    local sg = Instance.new("ScreenGui")
                    sg.Name = "XuantamNo3dBackdrop"; sg.DisplayOrder = -2147483648
                    sg.IgnoreGuiInset = true; sg.ResetOnSpawn = false; sg.Enabled = DISABLE_3D_RENDER
                    local fr = Instance.new("Frame")
                    fr.Size = UDim2.fromScale(1, 1); fr.BorderSizePixel = 0; fr.BackgroundColor3 = Color3.fromRGB(10, 12, 16); fr.Parent = sg
                    sg.Parent = pg
                end)
            end
            for _, sg in ipairs(pg:GetChildren()) do
                if sg.ClassName == "ScreenGui" and sg.Enabled and not Ops.isProtectedGui(sg) then
                    if pcall(_disableEnabled, sg) then S.disabledGuis[sg] = true end
                end
            end
        end

        Ops.purgeEntitiesAndDecor = function()
            local tf = getThingsFolder()
            if tf then
                local t0, cnt = os.clock(), 0
                for _, sn in ipairs({ "Pets", "Breakables", "Orbs", "Lootbags", "Ornaments" }) do
                    local sub = tf:FindFirstChild(sn)
                    if sub then
                        local isPick = (sn == "Orbs" or sn == "Lootbags")
                        for _, item in ipairs(sub:GetChildren()) do
                            if not runAlive then break end
                            if not S.simplifiedEntities[item] then
                                Ops.simplifyEntityModel(item, isPick)
                                cnt += 1
                                if (cnt % 24) == 0 and ((os.clock() - t0) >= 0.0012 or (cnt % 72) == 0) then task.wait(); t0 = os.clock() end
                            end
                        end
                    end
                end
            end
            for _, dn in ipairs({ "__DEBRIS", "Debris" }) do Ops.cleanTopDebris(Workspace:FindFirstChild(dn)) end
            local mapF = Workspace:FindFirstChild("Map")
            if mapF and isPs99GameFast() then
                local MAP_DECOR = { DECORATIONS = true, Decorations = true, Props = true, Trees = true, Foliage = true, Clouds = true }
                for _, zone in ipairs(mapF:GetChildren()) do
                    if not runAlive then break end
                    for _, sub in ipairs(zone:GetChildren()) do
                        if sub.ClassName == "Folder" and MAP_DECOR[sub.Name] and not S.prunedDecorFolders[sub] then
                            S.prunedDecorFolders[sub] = true
                            for idx, it in ipairs(sub:GetChildren()) do
                                safeDel(it)
                                if (idx % 128) == 0 then task.wait() end
                            end
                        end
                    end
                end
            end
        end

        Ops.sweepSubtree = function(container, clsSet)
            if not container or not container.Parent then return end
            local okD, desc = pcall(container.GetDescendants, container)
            if not okD or not desc then return end
            local t0 = os.clock()
            for i = 1, #desc do
                if not runAlive then break end
                local inst = desc[i]
                if clsSet[inst.ClassName] then Ops.stripInstance(inst) end
                if (i % 64) == 0 and ((os.clock() - t0) >= 0.0012 or (i % 160) == 0) then task.wait(); t0 = os.clock() end
            end
        end

        local SKIP_WS = { Terrain = true, Camera = true, __DEBRIS = true, Debris = true }
        local SKIP_TH = { Pets = true, Breakables = true, Orbs = true, Lootbags = true, Plots = true }
        Ops.sweepWorkspaceChunked = function()
            for _, top in ipairs(Workspace:GetChildren()) do
                if not runAlive then break end
                local tn = top.Name
                if not SKIP_WS[tn] and top.ClassName ~= "Camera" and top.ClassName ~= "Terrain" then
                    if tn == "__THINGS" then
                        for _, sub in ipairs(top:GetChildren()) do
                            if not runAlive then break end
                            if not SKIP_TH[sub.Name] then Ops.sweepSubtree(sub, STRIP_INITIAL_CLASSES); task.wait() end
                        end
                    elseif Players:FindFirstChild(tn) == nil then
                        Ops.sweepSubtree(top, STRIP_INITIAL_CLASSES); task.wait()
                    end
                end
            end
        end
    end

    -- Boot sequence (chunked across frames -> 0 stutter on 10-tab launches)
    Ops.stripLightingAndTerrain()
    Ops.disableVisualLocalScripts()
    Ops.pruneVisualRenderLoops(false)
    Ops.muteVisualRemoteListeners()
    Ops.muteVisualWorldFxModules()
    Ops.setupGuis(false)
    task.wait()
    if not runAlive then return end

    for _, plr in ipairs(Players:GetPlayers()) do
        if plr ~= lp and plr.Character then Ops.freezeChar(plr.Character, true) end
    end
    if lp.Character then Ops.freezeChar(lp.Character, false) end

    task.spawn(function()
        if not runAlive then return end
        Ops.purgeEntitiesAndDecor()
        task.wait()
        if not runAlive then return end
        Ops.sweepWorkspaceChunked()
        Ops.sweepSubtree(ReplicatedStorage, STRIP_REP_CLASSES)
    end)

    -- [E] Unified Zero-Closure Queue (1.2ms/frame budget + auto-recovery)
    do
        local eq, epq, eqSet = {}, {}, makeWeakKeys()
        local eqH, eqT = 1, 0
        local sq, sqSet = {}, makeWeakKeys()
        local sqH, sqT = 1, 0
        local draining = false
        local Q_MAX, F_MAX, F_BUDGET = 4096, 80, 0.0012
        local LOW_PRIO = { Part = true, WedgePart = true, CornerWedgePart = true, TrussPart = true, UnionOperation = true }
        local LOW_CAP = math.floor(Q_MAX * 0.45)

        local function drain()
            pcall(function()
                while runAlive and (eqH <= eqT or sqH <= sqT) do
                    local t0, w = os.clock(), 0
                    while runAlive and eqH <= eqT and w < 20 do
                        local m, pk = eq[eqH], epq[eqH]
                        eq[eqH], epq[eqH] = nil, nil; eqH += 1
                        if m then eqSet[m] = nil; if m.Parent and not S.simplifiedEntities[m] then pcall(Ops.simplifyEntityModel, m, pk) end end
                        w += 1; if (w % 8) == 0 and (os.clock() - t0) >= F_BUDGET then break end
                    end
                    while runAlive and sqH <= sqT and w < F_MAX do
                        if (w % 16) == 0 and (os.clock() - t0) >= F_BUDGET then break end
                        local inst = sq[sqH]; sq[sqH] = nil; sqH += 1
                        if inst then sqSet[inst] = nil; if inst.Parent then Ops.stripInstance(inst) end end
                        w += 1
                    end
                    if (eqH <= eqT or sqH <= sqT) and runAlive then task.wait() end
                end
            end)
            if not runAlive or eqH > eqT then table.clear(eq); table.clear(epq); eqH, eqT = 1, 0 end
            if not runAlive or sqH > sqT then table.clear(sq); sqH, sqT = 1, 0 end
            draining = false
            if runAlive and (eqH <= eqT or sqH <= sqT) then draining = true; task.defer(drain) end
        end
        local function kick() if not draining then draining = true; task.defer(drain) end end

        local wDyn = makeWeakKeys()
        local function bindSub(sub, isPk)
            if not sub or wDyn[sub] then return end
            wDyn[sub] = true; S.dynFolderSet[sub] = true
            S.extraConns[#S.extraConns + 1] = sub.ChildAdded:Connect(function(it)
                if not runAlive or not it or eqSet[it] or S.simplifiedEntities[it] then return end
                eqSet[it] = true; eqT += 1; eq[eqT] = it; epq[eqT] = isPk; kick()
            end)
        end
        local function bindThings(tf)
            if not tf then return end
            for _, sn in ipairs({ "Pets", "Breakables", "Orbs", "Lootbags" }) do
                local sub = tf:FindFirstChild(sn)
                if sub then bindSub(sub, sn == "Orbs" or sn == "Lootbags") end
            end
            S.extraConns[#S.extraConns + 1] = tf.ChildAdded:Connect(function(ch)
                if runAlive and ch then
                    local n = ch.Name
                    if n == "Pets" or n == "Breakables" or n == "Orbs" or n == "Lootbags" then bindSub(ch, n == "Orbs" or n == "Lootbags") end
                end
            end)
        end
        bindThings(getThingsFolder())

        local wsConn = Workspace.DescendantAdded:Connect(function(inst)
            if not runAlive then return end
            local cls = inst.ClassName
            if not STRIP_FAST_CLASSES[cls] or sqSet[inst] then return end
            local p = inst.Parent
            if p then
                if S.dynFolderSet[p] then return end
                local gp = p.Parent; if gp and S.dynFolderSet[gp] then return end
                local ggp = gp and gp.Parent; if ggp and S.dynFolderSet[ggp] then return end
            end
            if cls == "ParticleEmitter" and (not inst.Enabled) and inst.Rate == 0 then return
            elseif (cls == "Decal" or cls == "Texture") and inst.Transparency == 1 then return
            elseif cls == "Sound" and inst.Volume == 0 and not inst.Looped then return
            elseif cls == "MeshPart" and (not inst.CastShadow) and inst.Material == MAT_SMOOTH and inst.TextureID == "" then return end
            local qLen = sqT - sqH + 1
            if LOW_PRIO[cls] and qLen >= LOW_CAP then return end
            if qLen >= Q_MAX then Runtime.queueDropped += 1; return end
            sqSet[inst] = true; sqT += 1; sq[sqT] = inst; kick()
        end)
        local repConn = ReplicatedStorage.DescendantAdded:Connect(function(inst)
            if runAlive and STRIP_REP_CLASSES[inst.ClassName] then Ops.stripInstance(inst) end
        end)
        if genvRef then genvRef.__XUANTAM_HEADLESS_CONN = wsConn; genvRef.__XUANTAM_HEADLESS_REP_CONN = repConn end
    end

    -- [F] Anti-AFK, Focus Saver, Player/GUI Watchers
    if Services.VirtualUser then
        local vu = Services.VirtualUser
        S.extraConns[#S.extraConns + 1] = lp.Idled:Connect(function()
            if runAlive then pcall(function() vu:CaptureController(); vu:ClickButton2(Vector2.zero) end) end
        end)
    end
    if Services.UserInputService then
        pcall(function()
            S.extraConns[#S.extraConns + 1] = Services.UserInputService.WindowFocusReleased:Connect(function()
                if runAlive then Runtime.windowBackgrounded = true; enforceFpsGovernor(true) end
            end)
            S.extraConns[#S.extraConns + 1] = Services.UserInputService.WindowFocused:Connect(function()
                if runAlive then Runtime.windowBackgrounded = false; enforceFpsGovernor(true) end
            end)
        end)
    end
    pcall(function()
        local pg = lp:FindFirstChildOfClass("PlayerGui")
        if pg then
            S.extraConns[#S.extraConns + 1] = pg.ChildAdded:Connect(function(sg)
                if runAlive and sg.ClassName == "ScreenGui" and not Ops.isProtectedGui(sg) and sg.Enabled then
                    if pcall(_disableEnabled, sg) then S.disabledGuis[sg] = true end
                end
            end)
        end
    end)
    local function hookPlr(plr)
        if not plr or S.playerConns[plr] then return end
        S.playerConns[plr] = plr.CharacterAdded:Connect(function(ch)
            task.delay(0.3, function() if runAlive and ch and ch.Parent then Ops.freezeChar(ch, plr ~= lp) end end)
        end)
    end
    for _, p in ipairs(Players:GetPlayers()) do hookPlr(p) end
    S.extraConns[#S.extraConns + 1] = Players.PlayerAdded:Connect(hookPlr)
    S.extraConns[#S.extraConns + 1] = Players.PlayerRemoving:Connect(function(plr)
        local c = S.playerConns[plr]; if c then pcall(_disconnectConn, c); S.playerConns[plr] = nil end
    end)

    if genvRef then genvRef.__XUANTAM_HEADLESS_DONE = true end

    -- Maintenance Loop (1 coroutine, 2-tier mobile RAM relief, deadlock-free GPU GC pulse, 0 broken GC step)
    local canManualGc = (type(collectgarbage) == "function") and pcall(collectgarbage, "collect") or false
    local lastManualGc, lastGpuPulse, lastTier1, lastTier2 = 0, 0, 0, 0

    local function pulseGpuSafe(nowC, coreMb)
        if not DISABLE_3D_RENDER or Runtime.windowBackgrounded or S.gpuPulseRunning then return end
        if (nowC - Runtime.bootClock) < 120 or (nowC - lastGpuPulse) < 360 or coreMb < 165 then return end
        lastGpuPulse = nowC; S.gpuPulseRunning = true
        task.spawn(function()
            local done, fr, rc = false, 0, nil
            pcall(RunService.Set3dRenderingEnabled, RunService, true)
            local okC, c = pcall(RunService.RenderStepped.Connect, RunService.RenderStepped, function()
                fr += 1; if fr >= 3 then done = true end
            end)
            if okC then rc = c end
            local tEnd = os.clock() + 0.45
            while not done and runAlive and os.clock() < tEnd do task.wait(0.08) end
            if rc then pcall(_disconnectConn, rc) end
            if runAlive and DISABLE_3D_RENDER then pcall(RunService.Set3dRenderingEnabled, RunService, false) end
            S.gpuPulseRunning = false
        end)
    end

    local tabJitter = ((tonumber(lp.UserId) or 0) % 11) * 0.7
    task.wait(10 + tabJitter)
    if syncRunAlive() then
        Ops.disableVisualLocalScripts(); Ops.pruneVisualRenderLoops(false)
        Ops.muteVisualRemoteListeners(); Ops.muteVisualWorldFxModules()
    end

    local tickCount = 0
    while syncRunAlive() do
        task.wait(12)
        if not syncRunAlive() then break end
        tickCount += 1
        local nowC = os.clock()
        enforceFpsGovernor(false)
        if DISABLE_3D_RENDER and not S.gpuPulseRunning then
            pcall(RunService.Set3dRenderingEnabled, RunService, false)
        end

        if (tickCount % 2) == 0 then
            for _, dn in ipairs({ "__DEBRIS", "Debris" }) do Ops.cleanTopDebris(Workspace:FindFirstChild(dn)) end
        end

        if (tickCount % 3) == 0 and lp.GameplayPaused ~= true then
            local totMb, coreMb = 0, 0
            pcall(function() totMb = math.floor(Stats:GetTotalMemoryUsageMb() + 0.5) end)
            pcall(function()
                local ps = Stats:FindFirstChild("PerformanceStats")
                local mn = ps and ps:FindFirstChild("Memory")
                local cm = mn and mn:FindFirstChild("CoreMemory")
                if cm then coreMb = cm:GetValue() end
            end)
            if totMb >= RAM_TIER2_MB or coreMb >= 190 then
                Runtime.ramTier = 2; setStreamingRadiusSmart(16, 48); pulseGpuSafe(nowC, coreMb)
                if (nowC - lastTier2) >= 90 then
                    lastTier2 = nowC
                    Ops.purgeEntitiesAndDecor(); task.wait()
                    if runAlive then
                        Ops.clearTerrainVoxels(); Ops.setupGuis(true)
                        if canManualGc and (nowC - lastManualGc) >= 60 then
                            local okK, kb = pcall(collectgarbage, "count")
                            if okK and type(kb) == "number" and kb >= 30000 then lastManualGc = nowC; pcall(collectgarbage, "collect") end
                        end
                    end
                end
            elseif totMb >= RAM_TIER1_MB or coreMb >= 150 then
                Runtime.ramTier = 1
                local shrunk = setStreamingRadiusSmart(24, 64); pulseGpuSafe(nowC, coreMb)
                if (nowC - lastTier1) >= 60 then
                    lastTier1 = nowC
                    if not shrunk then Ops.clearTerrainVoxels() end
                end
            elseif Runtime.ramTier > 0 and totMb > 0 and totMb < (RAM_TIER1_MB - 80) then
                Runtime.ramTier = 0; setStreamingRadiusSmart(32, 96)
            end
        end

        if (tickCount % 10) == 0 then
            Ops.pruneVisualRenderLoops(true)
            applySafeFastFlags(true)
        end
    end
end)
"""

LUA_CONSOLE_BRIDGE = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.0 SVIP: Ultra-Light Staggered Local Heartbeat Bridge (v16)
local BRIDGE_VER = 16
local genv = getgenv and getgenv() or nil
if genv and genv.__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER then return end
if genv then
    genv.__XUANTAM_CONSOLE_BRIDGE = true
    genv.__XUANTAM_CONSOLE_BRIDGE_VER = BRIDGE_VER
end

task.spawn(function()
    local Players = game:GetService("Players")
    local HttpService = game:GetService("HttpService")
    local RunService = game:GetService("RunService")
    local GuiService = game:GetService("GuiService")
    local CoreGui = nil; pcall(function() CoreGui = game:GetService("CoreGui") end)
    local ReplicatedStorage = nil; pcall(function() ReplicatedStorage = game:GetService("ReplicatedStorage") end)

    local lp = Players.LocalPlayer
    while not lp do Players.PlayerAdded:Wait(); lp = Players.LocalPlayer end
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
    if genv and genv.__XUANTAM_BRIDGE_HB_CONN then
        pcall(function() genv.__XUANTAM_BRIDGE_HB_CONN:Disconnect() end)
    end
    local hbConn = RunService.Heartbeat:Connect(function() frames += 1 end)
    if genv then genv.__XUANTAM_BRIDGE_HB_CONN = hbConn end

    -- Cache CoreGui prompt overlay ref to avoid repeated FindFirstChild traversals
    local cachedOverlay = nil
    local function detectDisconnect()
        local errCode = 0
        pcall(function()
            local ec = GuiService:GetErrorCode()
            if ec and ec.Value and ec.Value > 0 then errCode = ec.Value end
        end)
        if errCode > 0 then return tostring(errCode), true end

        if not CoreGui then return "", false end
        local hasPrompt, promptCode = false, ""
        pcall(function()
            local ov = cachedOverlay
            if not ov or not ov.Parent then
                local rpq = CoreGui:FindFirstChild("RobloxPromptGui")
                ov = rpq and rpq:FindFirstChild("promptOverlay")
                cachedOverlay = ov
            end
            local ep = ov and ov:FindFirstChild("ErrorPrompt")
            if ep and (not ep:IsA("GuiObject") or ep.Visible) then
                hasPrompt = true
                for _, d in ipairs(ep:GetDescendants()) do
                    if d.ClassName == "TextLabel" and type(d.Text) == "string" and d.Text ~= "" then
                        local hit = string.match(d.Text, "Error Code:%s*(%d+)") or string.match(d.Text, "%((%d%d%d)%)")
                        if hit then promptCode = hit; break end
                    end
                end
            end
        end)
        if hasPrompt then return (promptCode ~= "" and promptCode or "PROMPT"), true end
        return "", false
    end

    local isPs99 = (tonumber(game.GameId) == 3317771874)
    local libRef = nil
    local function writeHb()
        local now = os.clock()
        local dt = math.max(now - lastWin, 0.5)
        local fps = math.floor((frames / dt) + 0.5)
        frames = 0; lastWin = now

        local pingMs = 0
        pcall(function()
            if lp.GetNetworkPing then pingMs = math.floor(lp:GetNetworkPing() * 1000 + 0.5) end
        end)

        local gameLoaded = (game:IsLoaded() == true)
        local worldReady = gameLoaded
        if gameLoaded and isPs99 and ReplicatedStorage then
            pcall(function()
                if not libRef or not libRef.Parent then libRef = ReplicatedStorage:FindFirstChild("Library") end
                worldReady = (libRef ~= nil and libRef:GetAttribute("IsLoaded") == true and lp:GetAttribute("__LOADED") == true)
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
            headless = (genv and genv.__XUANTAM_HEADLESS_DONE == true) or false,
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

    -- Stagger multi-tab disk writes so 10 tabs don't write on the exact same millisecond
    local phase = (tonumber(uid) or 0) % 5
    pcall(writeHb)
    if phase > 0 then task.wait(phase) end
    while (not genv) or genv.__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER do
        task.wait(10.0)
        if genv and genv.__XUANTAM_CONSOLE_BRIDGE_VER ~= BRIDGE_VER then break end
        pcall(writeHb)
    end
    pcall(function() hbConn:Disconnect() end)
end)
"""

LUA_TABNAME = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.0 SVIP: Zero-Loop Static Account Name Overlay
if getgenv and getgenv().__XUANTAM_TAB_OVERLAY then return end
if getgenv then getgenv().__XUANTAM_TAB_OVERLAY = true end

task.spawn(function()
    local Players = game:GetService("Players")
    local CoreGui = game:GetService("CoreGui")
    local lp = Players.LocalPlayer
    while not lp do Players.PlayerAdded:Wait(); lp = Players.LocalPlayer end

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

# Rewritten Leaderboard HUD: NO RunService.Heartbeat spam, NO 0.8s 50-board scanning, NO 1s RichText redraw!
# Polls ONLY the single active latest PS99 board every 10s, rescans full board catalog every 5 min (-98% CPU on 10 tabs!)
LUA_LEADERBOARD_HUD = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.0 SVIP: Ultra-Light PS99 Auto Leaderboard HUD (Zero Heartbeat Spam)
local LB_HUD_VER = 5
local env = (type(getgenv) == "function" and getgenv()) or _G
if env.__XUANTAM_LB_HUD_VER == LB_HUD_VER then return end
env.__XUANTAM_LB_HUD_VER = LB_HUD_VER

task.spawn(function()
    if not game:IsLoaded() then pcall(function() game.Loaded:Wait() end) end

    local Players = game:GetService("Players")
    local ReplicatedStorage = game:GetService("ReplicatedStorage")
    local UserInputService = game:GetService("UserInputService")
    local CoreGui = game:GetService("CoreGui")

    local function ParseStringList(val)
        local list = {}
        if type(val) == "string" then
            for part in val:gmatch("[^,]+") do
                local t = part:match("^%s*(.-)%s*$")
                if t ~= "" then list[#list + 1] = t end
            end
        elseif type(val) == "table" then
            for _, v in ipairs(val) do
                if type(v) == "string" then
                    local t = v:match("^%s*(.-)%s*$")
                    if t ~= "" then list[#list + 1] = t end
                end
            end
        end
        return list
    end

    local userCfg = type(env.LeaderboardConfig) == "table" and env.LeaderboardConfig or {}
    local PREFERRED_KW = ParseStringList(userCfg.PreferredKeyword or userCfg.PREFERRED_KEYWORDS)
    local EXCLUDED_BOARDS = {
        RAP = true, Power = true, Clans = true, BestPet = true,
        Achievements = true, Quests = true, MysteryStoreSales = true,
    }
    for _, ex in ipairs(ParseStringList(userCfg.ExcludeBoards)) do EXCLUDED_BOARDS[ex] = true end

    local COLOR_UP_HEX, COLOR_DOWN_HEX = "#3CE87A", "#FF4D4F"
    local MAX_DISPLAY_ORDER = 2147483647
    local GUI_NAME = "Auto_Leaderboard_HUD"

    local lp = Players.LocalPlayer
    while not lp do Players.PlayerAdded:Wait(); lp = Players.LocalPlayer end

    local function GetSafeGuiParent()
        if type(gethui) == "function" then
            local ok, hui = pcall(gethui)
            if ok and hui then return hui end
        end
        if pcall(function() return CoreGui.Name end) then return CoreGui end
        return lp:FindFirstChild("PlayerGui") or lp:WaitForChild("PlayerGui", 10)
    end

    local function ForceHudAboveOverlays(sg)
        if not sg or not sg.Parent then return end
        sg.Enabled = true
        sg.DisplayOrder = MAX_DISPLAY_ORDER
        local parent = sg.Parent
        pcall(function()
            for _, child in ipairs(parent:GetChildren()) do
                if child.ClassName == "ScreenGui" and child ~= sg and child.Name ~= GUI_NAME and child.DisplayOrder >= MAX_DISPLAY_ORDER then
                    child.DisplayOrder = MAX_DISPLAY_ORDER - 5
                end
            end
        end)
    end

    local function EscapeRichText(str)
        return tostring(str or ""):gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;")
    end

    local function FormatCommas(val, fb)
        if type(val) ~= "number" or val ~= val or val == math.huge or val == -math.huge then return fb or "0" end
        local d = string.format("%.0f", math.floor(math.abs(val)))
        local f = (d:reverse():gsub("(%d%d%d)", "%1,"):reverse():gsub("^,", ""))
        return (val < 0) and ("-" .. f) or f
    end

    local function FormatDeltaBadge(delta)
        if type(delta) ~= "number" or delta == 0 then return "" end
        if delta > 0 then
            return string.format(' | <font color="%s"><b>↑ %s</b></font>', COLOR_UP_HEX, FormatCommas(delta))
        end
        return string.format(' | <font color="%s"><b>↓ %s</b></font>', COLOR_DOWN_HEX, FormatCommas(math.abs(delta)))
    end

    local function SafeRequire(parent, ...)
        local cur = parent
        for i = 1, select("#", ...) do
            if not cur then return nil end
            cur = cur:FindFirstChild(select(i, ...))
        end
        if not cur or cur.ClassName ~= "ModuleScript" then return nil end
        local ok, mod = pcall(require, cur)
        return ok and mod or nil
    end

    local LeaderboardCmds = nil
    local boardMetaCache, boardContestFlag, boardSourceHint = {}, {}, {}

    local function GetLeaderboardCmds()
        if LeaderboardCmds then return LeaderboardCmds end
        local lib = ReplicatedStorage:FindFirstChild("Library")
        if lib then LeaderboardCmds = SafeRequire(lib, "Client", "LeaderboardCmds") end
        return LeaderboardCmds
    end

    local function CollectCandidateBoardIds()
        local ids, seen = {}, {}
        local function AddId(id, meta, isContest, hint)
            if type(id) == "string" and id ~= "" and not seen[id] then
                seen[id] = true; ids[#ids + 1] = id
            end
            if type(id) == "string" then
                if type(meta) == "table" and not boardMetaCache[id] then boardMetaCache[id] = meta end
                if isContest then boardContestFlag[id] = true end
                if type(hint) == "string" and hint ~= "" then boardSourceHint[id] = hint end
            end
        end
        local dirNames = { "LeaderboardContests", "LeaderboardsV2", "Leaderboards" }
        local lib = ReplicatedStorage:FindFirstChild("Library")
        local dir = lib and lib:FindFirstChild("Directory")
        if dir then
            for _, dName in ipairs(dirNames) do
                local mod = SafeRequire(dir, dName)
                if type(mod) == "table" then
                    for k, v in pairs(mod) do AddId(k, v, dName == "LeaderboardContests", dName) end
                end
            end
        end
        local rawDir = ReplicatedStorage:FindFirstChild("__DIRECTORY")
        if rawDir then
            for _, dName in ipairs(dirNames) do
                local isC = (dName == "LeaderboardContests")
                local folder = rawDir:FindFirstChild(dName)
                if folder then
                    if folder.ClassName == "ModuleScript" then
                        local ok, mod = pcall(require, folder)
                        if ok and type(mod) == "table" then for k, v in pairs(mod) do AddId(k, v, isC, dName) end end
                    else
                        for _, child in ipairs(folder:GetChildren()) do
                            if child.ClassName == "ModuleScript" then
                                local ok, mod = pcall(require, child)
                                AddId(child.Name, ok and mod or nil, isC, child.Name)
                            end
                        end
                    end
                end
            end
        end
        local cmds = GetLeaderboardCmds()
        if cmds and type(cmds.GetAll) == "function" then
            local okAll, allB = pcall(cmds.GetAll)
            if okAll and type(allB) == "table" then
                for k, v in pairs(allB) do
                    if type(k) == "string" then AddId(k, v, false, nil)
                    elseif type(v) == "string" then AddId(v, nil, false, nil) end
                end
            end
        end
        return ids
    end

    local function ExtractRankAndScore(st)
        if type(st) ~= "table" then return nil, 0 end
        local d = type(st.LocalPlayer) == "table" and st.LocalPlayer or st
        local rank, score = nil, 0
        local r = tonumber(d.GlobalRank or d.Rank or d.Position or d.Placement)
        if r and r >= 1 and r == r and r < math.huge then rank = math.floor(r) end
        local s = tonumber(d.Score or d.Points or d.Value)
        if s and s >= 0 and s == s and s < math.huge then score = math.floor(s) end
        return rank, score
    end

    local function QueryBoard(boardId)
        local cmds = GetLeaderboardCmds()
        if not cmds then return nil, 0, nil end
        local rank, score, rawState = nil, 0, nil
        if type(cmds.Get) == "function" then
            local ok, st = pcall(cmds.Get, boardId)
            if ok and type(st) == "table" then rawState = st; rank, score = ExtractRankAndScore(st) end
        end
        if not rank and score == 0 and type(cmds.GetData) == "function" then
            local ok, st = pcall(cmds.GetData, boardId)
            if ok and type(st) == "table" then rawState = rawState or st; rank, score = ExtractRankAndScore(st) end
        end
        return rank, score, rawState
    end

    local function GetTimestamps(meta, st)
        local sTs, eTs = 0, 0
        local function scan(t)
            if type(t) ~= "table" then return end
            local s = tonumber(t.StartTime or t.StartTimestamp or t.StartsAt)
            if s and s > 1000000000 and s > sTs then sTs = s end
            local e = tonumber(t.EndTime or t.EndTimestamp or t.ExpireTime or t.EndsAt or t.FinishTime)
            if e and e > 1000000000 and e > eTs then eTs = e end
        end
        scan(meta); scan(st)
        if type(st) == "table" then scan(st.Config); scan(st.Metadata) end
        return sTs, eTs
    end

    local function IsInactive(boardId, meta, st)
        if EXCLUDED_BOARDS[boardId] then return true end
        local idL = string.lower(tostring(boardId or ""))
        if idL:find("psx", 1, true) or idL:find("petsimx", 1, true) then return true end
        local hL = string.lower(tostring(boardSourceHint[boardId] or ""))
        if hL ~= "" and hL:find("psx", 1, true) then return true end
        local function chk(t)
            if type(t) ~= "table" then return false end
            if t.IsPSX == true or t.PSX == true or t.Ended == true or t.Expired == true or t.Archived == true or t.Disabled == true or t.Hidden == true then return true end
            if t.Active == false or t.Enabled == false then return true end
            return false
        end
        if chk(meta) or chk(st) then return true end
        if type(st) == "table" and (chk(st.Config) or chk(st.Metadata)) then return true end
        local nowU = os.time()
        local sTs, eTs = GetTimestamps(meta, st)
        if eTs > 0 and eTs <= nowU then return true end
        if sTs > 0 and sTs > (nowU + 60) then return true end
        return false
    end

    local activeBoardId = nil
    local lastFullScan = 0

    local function SelectLatestBoard()
        local ids = CollectCandidateBoardIds()
        local nowU = os.time()
        local best = nil
        for idx = 1, #ids do
            local bid = ids[idx]
            local meta = boardMetaCache[bid]
            local rank, score, raw = QueryBoard(bid)
            if not IsInactive(bid, meta, raw) then
                local sTs, eTs = GetTimestamps(meta, raw)
                local prio = 1
                if eTs > nowU then prio += 8
                elseif boardContestFlag[bid] or (type(meta) == "table" and meta.Rewards ~= nil) then prio += 5 end
                if rank ~= nil or score > 0 then prio += 2 end
                local idL = string.lower(bid)
                for i = 1, #PREFERRED_KW do
                    if idL:find(string.lower(PREFERRED_KW[i]), 1, true) then prio += 20; break end
                end
                local mOrd = (type(meta) == "table" and tonumber(meta.Order or meta.Index)) or 0
                local cand = { boardId = bid, rank = rank, score = score, prio = prio, sTs = sTs, eTs = eTs, mOrd = mOrd, ord = idx }
                if not best or (cand.prio > best.prio)
                    or (cand.prio == best.prio and cand.sTs > best.sTs)
                    or (cand.prio == best.prio and cand.sTs == best.sTs and cand.eTs > best.eTs)
                    or (cand.prio == best.prio and cand.sTs == best.sTs and cand.eTs == best.eTs and cand.mOrd > best.mOrd)
                    or (cand.prio == best.prio and cand.sTs == best.sTs and cand.eTs == best.eTs and cand.mOrd == best.mOrd and cand.ord > best.ord) then
                    best = cand
                end
            end
        end
        activeBoardId = best and best.boardId or nil
        return best or { boardId = "None", rank = nil, score = 0 }
    end

    local function FetchCurrentBoard()
        local now = os.clock()
        -- Full catalog rescan only every 5 minutes (300s) or if no active board yet!
        if not activeBoardId or (now - lastFullScan) >= 300 then
            lastFullScan = now
            return SelectLatestBoard()
        end
        local meta = boardMetaCache[activeBoardId]
        local rank, score, raw = QueryBoard(activeBoardId)
        if IsInactive(activeBoardId, meta, raw) then
            lastFullScan = now
            return SelectLatestBoard()
        end
        return { boardId = activeBoardId, rank = rank, score = score }
    end

    local guiParent = GetSafeGuiParent()
    if not guiParent then return end
    local old = guiParent:FindFirstChild(GUI_NAME)
    if old then pcall(old.Destroy, old) end

    local W, H = 275, 110
    local sg = Instance.new("ScreenGui")
    sg.Name = GUI_NAME; sg.ResetOnSpawn = false; sg.DisplayOrder = MAX_DISPLAY_ORDER
    sg.ZIndexBehavior = Enum.ZIndexBehavior.Sibling; sg.IgnoreGuiInset = true; sg.Parent = guiParent
    ForceHudAboveOverlays(sg)

    local frame = Instance.new("Frame")
    frame.Name = "LeaderboardBox"; frame.Size = UDim2.new(0, W, 0, H)
    frame.Position = UDim2.new(1, -(W + 12), 0, 56); frame.BackgroundColor3 = Color3.fromRGB(16, 18, 22)
    frame.BackgroundTransparency = 0.15; frame.BorderSizePixel = 0; frame.Active = true; frame.ZIndex = 100; frame.Parent = sg
    local corner = Instance.new("UICorner"); corner.CornerRadius = UDim.new(0, 10); corner.Parent = frame
    local stroke = Instance.new("UIStroke"); stroke.Color = Color3.fromRGB(36, 196, 255); stroke.Thickness = 1.4; stroke.Transparency = 0.1; stroke.Parent = frame

    local title = Instance.new("TextLabel")
    title.Size = UDim2.new(1, -18, 0, 20); title.Position = UDim2.new(0, 10, 0, 5); title.BackgroundTransparency = 1
    title.Text = "AUTO LB PS99 (SVIP)"; title.Font = Enum.Font.GothamBold; title.TextSize = 12
    title.TextColor3 = Color3.fromRGB(48, 208, 255); title.TextXAlignment = Enum.TextXAlignment.Left; title.ZIndex = 101; title.Parent = frame

    local body = Instance.new("TextLabel")
    body.Size = UDim2.new(1, -18, 1, -26); body.Position = UDim2.new(0, 10, 0, 25); body.BackgroundTransparency = 1
    body.RichText = true; body.Text = "Đang quét BXH PS99..."; body.Font = Enum.Font.GothamMedium; body.TextSize = 11
    body.LineHeight = 1.18; body.TextColor3 = Color3.fromRGB(242, 246, 250); body.TextXAlignment = Enum.TextXAlignment.Left
    body.TextYAlignment = Enum.TextYAlignment.Top; body.TextWrapped = true; body.ZIndex = 101; body.Parent = frame

    -- Lightweight drag support (tracked for zero-leak cleanup)
    local dragConns = {}
    do
        local dragging, activeIn, dragStart, startPos = false, nil, Vector2.zero, frame.Position
        dragConns[1] = frame.InputBegan:Connect(function(inp)
            if inp.UserInputType == Enum.UserInputType.MouseButton1 or inp.UserInputType == Enum.UserInputType.Touch then
                dragging = true; activeIn = inp; dragStart = Vector2.new(inp.Position.X, inp.Position.Y); startPos = frame.Position
            end
        end)
        dragConns[2] = UserInputService.InputChanged:Connect(function(inp)
            if not dragging or inp ~= activeIn then return end
            if inp.UserInputType == Enum.UserInputType.MouseMovement or inp.UserInputType == Enum.UserInputType.Touch then
                local d = Vector2.new(inp.Position.X, inp.Position.Y) - dragStart
                frame.Position = UDim2.new(startPos.X.Scale, startPos.X.Offset + d.X, startPos.Y.Scale, startPos.Y.Offset + d.Y)
            end
        end)
        dragConns[3] = UserInputService.InputEnded:Connect(function(inp)
            if inp == activeIn then dragging = false; activeIn = nil end
        end)
    end

    local accName = EscapeRichText(lp.Name or "Unknown")
    local hudTracker, lastText, tickIdx = {}, "", 0

    local function UpdateAndRender()
        local b = FetchCurrentBoard()
        local id = b.boardId
        if id and id ~= "None" then
            local st = hudTracker[id]
            if not st then
                hudTracker[id] = { lastRank = b.rank, rankDelta = 0, lastScore = (b.score and b.score > 0) and b.score or nil, scoreDelta = 0 }
            else
                if type(b.rank) == "number" then
                    if type(st.lastRank) == "number" and b.rank ~= st.lastRank then st.rankDelta = st.lastRank - b.rank end
                    st.lastRank = b.rank
                end
                if type(b.score) == "number" and b.score > 0 then
                    if type(st.lastScore) == "number" and b.score ~= st.lastScore then st.scoreDelta = b.score - st.lastScore end
                    st.lastScore = b.score
                end
            end
        end
        local st = hudTracker[id]
        local vnMin = os.date("!%H:%M", os.time() + 7 * 3600)
        local rankStr = b.rank and ("#" .. FormatCommas(b.rank)) or "Unranked"
        local nextText = "Tên: " .. accName .. " | " .. vnMin .. "\nBoard: " .. EscapeRichText(id)
            .. "\nRank: " .. rankStr .. (st and FormatDeltaBadge(st.rankDelta) or "")
            .. "\nScore: " .. FormatCommas(b.score) .. (st and FormatDeltaBadge(st.scoreDelta) or "")
        if nextText ~= lastText then
            lastText = nextText
            body.Text = nextText
        end
    end

    local phase = (tonumber(lp.UserId) or 0) % 7
    pcall(UpdateAndRender)
    if phase > 0 then task.wait(phase) end
    while sg.Parent and env.__XUANTAM_LB_HUD_VER == LB_HUD_VER do
        task.wait(10.0)
        if not sg.Parent or env.__XUANTAM_LB_HUD_VER ~= LB_HUD_VER then break end
        tickIdx += 1
        pcall(UpdateAndRender)
        if (tickIdx % 6) == 0 then ForceHudAboveOverlays(sg) end
    end
    for i = 1, #dragConns do pcall(function() dragConns[i]:Disconnect() end) end
end)
"""

LUA_SCRIPTS_MAP = {
    "xuantam_headless_ram.lua": LUA_HEADLESS_RAM,
    "xuantam_console_bridge.lua": LUA_CONSOLE_BRIDGE,
    "xuantam_tabname.lua": LUA_TABNAME,
    "xuantam_leaderboard_hud.lua": LUA_LEADERBOARD_HUD,
}
_LUA_BYTE_LENS = {k: len(v.encode("utf-8")) for k, v in LUA_SCRIPTS_MAP.items()}


def get_active_lua_map(cfg=None):
    """Returns only enabled Lua scripts based on config (allows disabling HUD overlays for max RAM)."""
    if not cfg:
        return LUA_SCRIPTS_MAP
    out = {
        "xuantam_headless_ram.lua": LUA_HEADLESS_RAM,
        "xuantam_console_bridge.lua": LUA_CONSOLE_BRIDGE,
    }
    if cfg.get("deploy_tab_overlay", True):
        out["xuantam_tabname.lua"] = LUA_TABNAME
    if cfg.get("deploy_leaderboard_hud", True):
        out["xuantam_leaderboard_hud.lua"] = LUA_LEADERBOARD_HUD
    return out


# ==============================================================================
# DISCORD LUARMOR AUTO RESET HWID ENGINE (OPTION 15 — ZERO IDLE CPU)
# ==============================================================================
DISCORD_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _build_super_properties():
    props = {
        "os": "Windows", "browser": "Chrome", "device": "", "system_locale": "en-US",
        "browser_user_agent": DISCORD_USER_AGENT, "browser_version": "131.0.0.0",
        "os_version": "10", "referrer": "", "referring_domain": "",
        "referrer_current": "", "referring_domain_current": "",
        "release_channel": "stable", "client_build_number": 346892, "client_event_source": None,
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
    m = _RE_DISCORD_URL.search((url or "").strip())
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


def _discord_http_json(method, url, token, payload=None, referer_url="https://discord.com/channels/@me", timeout=12):
    ureq, uerr, has_ssl = _get_urllib()
    headers = _discord_headers(token, referer_url=referer_url)
    body_str = json.dumps(payload, separators=(",", ":")) if payload is not None else None
    if not has_ssl:
        return _curl_http_json(method, url, headers, body_str=body_str, timeout=timeout)
    body = body_str.encode("utf-8") if body_str is not None else None
    req = ureq.Request(url, data=body, headers=headers, method=method)
    try:
        with ureq.urlopen(req, timeout=timeout) as resp:
            status = resp.getcode()
            raw = resp.read().decode("utf-8", errors="ignore")
            data = json.loads(raw) if raw.strip() else {}
            return status, data, ""
    except uerr.HTTPError as e:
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
        return True, f"{data.get('username', 'unknown')} (ID: {data.get('id', '')})"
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
    app_id = str(target_msg.get("application_id") or (target_msg.get("author") or {}).get("id") or "")
    if not app_id:
        return False, "Could not resolve application_id from target message."
    custom_id, btn_label = find_reset_hwid_button(target_msg)
    if not custom_id:
        return False, f"No 'Reset HWID' button found on message {message_id}."
    nonce = str(((int(time.time() * 1000) - 1420070400000) << 22) | random.randint(0, 0x3FFFFF))
    payload = {
        "type": 3, "nonce": nonce,
        "guild_id": None if guild_id == "@me" else str(guild_id),
        "channel_id": str(channel_id), "message_flags": int(target_msg.get("flags", 0)),
        "message_id": str(message_id), "application_id": app_id,
        "session_id": uuid.uuid4().hex,
        "data": {"component_type": 2, "custom_id": custom_id},
    }
    post_code, post_data, post_err = _discord_http_json(
        "POST", "https://discord.com/api/v9/interactions", tok, payload=payload, referer_url=referer
    )
    if post_code in (200, 204):
        return True, f"Clicked '{btn_label}' OK (HTTP {post_code})"
    if post_code == 429 and isinstance(post_data, dict):
        return False, f"Discord rate-limited (429), retry after {post_data.get('retry_after', '?')}s"
    detail = post_data.get("message", post_err) if isinstance(post_data, dict) else post_err
    return False, f"Interaction failed (HTTP {post_code}: {detail})"


class HwidResetWorker:
    """Event-driven background worker: 0.00% CPU when idle, <1ms instant shutdown."""

    def __init__(self, cfg, log_cb):
        self.cfg = cfg
        self.log_cb = log_cb
        self._lock = threading.Lock()
        self._wake = threading.Event()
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
        with self._lock:
            self._pending_reason = reason
        self._wake.set()

    def stop(self):
        self._running = False
        self._wake.set()

    def _loop(self):
        while self._running:
            wait_sec = None
            reason = ""
            now = time.time()
            cooldown = max(15, int(self.cfg.get("hwid_reset_cooldown_sec", 60)))
            with self._lock:
                if self._pending_reason:
                    rem = cooldown - (now - self._last_attempt_at)
                    if rem <= 0:
                        reason = self._pending_reason
                        self._pending_reason = ""
                        self._last_attempt_at = now
                    else:
                        wait_sec = rem
            if reason:
                ok, msg = trigger_discord_hwid_reset(
                    self.cfg.get("discord_token", ""),
                    self.cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL),
                )
                prefix = "[HWID ✓]" if ok else "[HWID !]"
                self.log_cb(f"{prefix} ({reason}) {msg}")
                continue
            self._wake.clear()
            if not self._running:
                break
            self._wake.wait(timeout=wait_sec)


# ==============================================================================
# ULTRA-LIGHTWEIGHT SYSTEM MONITOR (/proc DIRECT READ -> ~0.02% CPU)
# ==============================================================================
class SystemMonitor:
    def __init__(self):
        self._prev_proc_ticks = None
        self._prev_sys_ticks = None
        self._ncpu = max(1, os.cpu_count() or 1)
        try:
            self._page_kb = max(1, os.sysconf("SC_PAGE_SIZE") // 1024)
        except Exception:
            self._page_kb = 4
        self._last_cpu = 0.05
        self._last_ram = 0.5
        self.sys_ram_pct = 50.0
        self.mem_total_mb = 0
        self.mem_avail_mb = 0
        self._mem_total_kb = 0.0

    def get_cpu_ram(self):
        vm_rss_kb = 0.0
        try:
            with open("/proc/self/stat", "r") as f:
                s_line = f.read(256)
            after_comm = s_line.rsplit(")", 1)[1].split()
            proc_ticks = float(after_comm[11]) + float(after_comm[12])
            if len(after_comm) > 21:
                vm_rss_kb = float(after_comm[21]) * self._page_kb

            with open("/proc/stat", "r") as f:
                c_line = f.readline()
            if c_line.startswith("cpu "):
                parts = c_line.split()
                sys_ticks = (
                    float(parts[1]) + float(parts[2]) + float(parts[3])
                    + float(parts[4]) + float(parts[5]) + float(parts[6]) + float(parts[7])
                )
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
            mem_total = self._mem_total_kb
            mem_avail = 0.0
            with open("/proc/meminfo", "r") as f:
                head = f.read(256)
            for line in head.splitlines():
                if mem_total <= 0 and line.startswith("MemTotal:"):
                    mem_total = float(line.split()[1])
                    self._mem_total_kb = mem_total
                elif line.startswith("MemAvailable:"):
                    mem_avail = float(line.split()[1])
                    if mem_total > 0:
                        break
            if mem_total > 0:
                self.mem_total_mb = int(mem_total // 1024)
                if mem_avail > 0:
                    self.mem_avail_mb = int(mem_avail // 1024)
                    self.sys_ram_pct = round(max(1.0, min(100.0, ((mem_total - mem_avail) / mem_total) * 100.0)), 1)
                if vm_rss_kb > 0:
                    self._last_ram = round(max(0.1, min(100.0, (vm_rss_kb / mem_total) * 100.0)), 1)
        except Exception:
            pass

        return self._last_cpu, self._last_ram


# ==============================================================================
# ATOMIC FILE, REDFINGER SVIP ROOT OS OPTIMIZER & SYSTEM HELPERS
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
        return max(44, shutil.get_terminal_size((default, 24)).columns)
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


_TERMUX_PROTECTED = False
_SVIP_WHITELISTED_PKGS = set()


def protect_termux_from_oom(force=False):
    """Protects Termux from Android LMKD/Phantom Killer + sets low CPU nice so Roblox gets priority."""
    global _TERMUX_PROTECTED
    if _TERMUX_PROTECTED and not force:
        return
    if not is_root():
        return
    _TERMUX_PROTECTED = True
    try:
        os.nice(5)  # Watchdog yields CPU cycles to booting/farming Roblox tabs
    except Exception:
        pass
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
                        if b"com.termux" in f.read(128):
                            with open(f"/proc/{entry.name}/oom_score_adj", "w") as of:
                                of.write("-1000")
                except Exception:
                    continue
    except Exception:
        pass

    # Disable Phantom Process Killer & Android Cached Apps Freezer in 1 batched shell call (avoids 4 forks)
    run_cmd(
        "settings put global settings_enable_monitor_phantom_procs false >/dev/null 2>&1; "
        "device_config put activity_manager max_phantom_processes 2147483647 >/dev/null 2>&1; "
        "device_config put activity_manager_native_boot use_freezer false >/dev/null 2>&1; "
        "settings put global cached_apps_freezer disabled >/dev/null 2>&1",
        timeout=6,
    )
    try:
        with open("/sys/power/wake_lock", "w") as f:
            f.write("xuantam_rejoin_guard")
    except Exception:
        pass


_SAFE_PKG_RE = re.compile(r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$")


def optimize_redfinger_svip_packages(pkgs):
    """Whitelists Roblox clones in Android Doze & AppOps in ONE batched shell call (cuts 30 forks -> 1)."""
    if not is_root() or not pkgs:
        return
    new_pkgs = [p for p in pkgs if p not in _SVIP_WHITELISTED_PKGS and _SAFE_PKG_RE.match(p)]
    if not new_pkgs:
        return
    cmds = []
    for p in new_pkgs:
        _SVIP_WHITELISTED_PKGS.add(p)
        cmds.append(
            f"dumpsys deviceidle whitelist +{p} >/dev/null 2>&1; "
            f"cmd appops set {p} RUN_IN_BACKGROUND allow >/dev/null 2>&1; "
            f"cmd appops set {p} RUN_ANY_IN_BACKGROUND allow >/dev/null 2>&1"
        )
    run_cmd("; ".join(cmds), timeout=max(6, len(new_pkgs) * 2))


_SHIELDED_PID_TS = {}
_CACHED_AM_BIN = None


def shield_running_roblox_pids(pids_dict, force=False):
    """Writes oom_score_adj=-300 immediately for new PIDs and refreshes every 60s (zero allocations)."""
    if not is_root() or not pids_dict:
        return
    now = time.time()
    if len(_SHIELDED_PID_TS) > len(pids_dict):
        live_pids = set(pids_dict.values())
        for old_pid in list(_SHIELDED_PID_TS.keys()):
            if old_pid not in live_pids:
                del _SHIELDED_PID_TS[old_pid]
    for pid in pids_dict.values():
        if not force and (now - _SHIELDED_PID_TS.get(pid, 0.0)) < 60.0:
            continue
        try:
            with open(f"/proc/{pid}/oom_score_adj", "w") as f:
                f.write("-300")
            _SHIELDED_PID_TS[pid] = now
        except Exception:
            pass


def trim_settled_roblox_tabs(pkgs, max_tabs=3):
    """
    Sends gentle Android `am send-trim-memory <pkg> RUNNING_LOW` to already-joined background tabs
    under high RAM pressure so HWUI/Skia/ART releases cached textures & heap WITHOUT killing tabs.
    """
    global _CACHED_AM_BIN
    if not is_root() or not pkgs:
        return 0
    if _CACHED_AM_BIN is None:
        _CACHED_AM_BIN = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    trimmed = 0
    for p in pkgs[:max_tabs]:
        if not _SAFE_PKG_RE.match(p):
            continue
        rc, _, _ = run_cmd([_CACHED_AM_BIN, "send-trim-memory", p, "RUNNING_LOW"], timeout=4)
        if rc == 0:
            trimmed += 1
    return trimmed


def relieve_system_memory(deep=False):
    """Drops Linux page/dentry caches safely without blocking all 10 tabs with heavy syncs."""
    if not is_root():
        return
    try:
        if deep:
            os.sync()
        with open("/proc/sys/vm/drop_caches", "w") as f:
            f.write("3" if deep else "1")
    except Exception:
        pass


def clear_package_transient_cache(pkg):
    """Clears volatile shader/GPU/WebView caches & bloated Roblox logs on crashed packages."""
    data_dir = get_pkg_data_dir(pkg)
    for sub in (
        "cache",
        "code_cache",
        "files/logs",
        "files/Roblox/logs",
        "app_webview/Default/Cache",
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


# ==============================================================================
# O(1) STAT-CACHED AUTOEXECUTE AUDITOR & MTIME-CACHED HEARTBEAT READER
# ==============================================================================
STORAGE_ROOTS = ("/storage/emulated/0", "/sdcard", "/data/media/0")

EXECUTOR_NAMES = (
    "Delta", "delta", "Noka", "noka", "NokaDelta", "Noka Delta", "NokaPremium",
    "Codex", "codex", "Fluxus", "fluxus",
    "Arceus X", "ArceusX", "Hydrogen", "Krnl", "VegaX", "Ronix", "Cryptic",
)

AUTOEXEC_SUBNAMES = ("Autoexecute", "autoexec", "AutoExec")

_CACHED_AUTOEXEC_CACHE = {}  # pkg_tuple -> (ts, dirs_list)
_AUTOEXEC_FILE_SIG = {}      # fpath -> (mtime_ns, size, expected_len)

_CACHED_BRIDGE_ROOTS = []
_CACHED_BRIDGE_KEY = None
_CACHED_BRIDGE_TS = 0.0
_BRIDGE_DIR_LIST_CACHE = {}  # root -> (dir_mtime_ns, ts, [hb_file_paths])
_HB_FILE_CACHE = {}          # hb_file -> (mtime_ns, size, parsed_obj)


def _dir_inode_key(path):
    try:
        st = os.stat(path)
        return (st.st_dev, st.st_ino)
    except OSError:
        return None


def _discover_autoexecute_dirs(known_pkgs=None, force=False):
    """Inode-deduplicated cached discovery of executor Autoexecute folders (0 globs)."""
    now = time.time()
    key = tuple(sorted(known_pkgs)) if known_pkgs else ()
    if not force:
        hit = _CACHED_AUTOEXEC_CACHE.get(key)
        if hit and (now - hit[0]) < 180.0:
            return hit[1]

    found = []
    seen_paths = set()
    seen_inodes = set()

    def _add(path):
        if not path or path in seen_paths:
            return
        ino = _dir_inode_key(path)
        if ino is not None:
            if ino in seen_inodes:
                return
            seen_inodes.add(ino)
        seen_paths.add(path)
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
        try:
            with os.scandir(sroot) as it:
                for ent in it:
                    if not ent.is_dir(follow_symlinks=False):
                        continue
                    low_n = ent.name.lower()
                    if any(k in low_n for k in ("delta", "noka", "codex", "fluxus", "arceus")):
                        for sub in AUTOEXEC_SUBNAMES:
                            cand = os.path.join(ent.path, sub)
                            if os.path.isdir(cand):
                                _add(cand)
        except Exception:
            pass

    for default_delta in ("/storage/emulated/0/Delta/Autoexecute", "/data/media/0/Delta/Autoexecute"):
        if os.path.isdir(os.path.dirname(os.path.dirname(default_delta))):
            _add(default_delta)

    if known_pkgs:
        for p in known_pkgs:
            ddir = get_pkg_data_dir(p)
            files_dir = f"{ddir}/files"
            if os.path.isdir(files_dir):
                for ex_sub in ("Delta", "Noka"):
                    ex_p = f"{files_dir}/{ex_sub}"
                    if os.path.isdir(ex_p):
                        _add(f"{ex_p}/Autoexecute")
                try:
                    with os.scandir(files_dir) as it:
                        for ent in it:
                            if ent.is_dir(follow_symlinks=False):
                                for sub in AUTOEXEC_SUBNAMES:
                                    cand = os.path.join(ent.path, sub)
                                    if os.path.isdir(cand):
                                        _add(cand)
                except Exception:
                    pass
            app_delta = f"{ddir}/app_delta/Autoexecute"
            if os.path.isdir(app_delta):
                _add(app_delta)
            for sroot in STORAGE_ROOTS:
                ext_pkg = f"{sroot}/Android/data/{p}/files"
                if os.path.isdir(ext_pkg):
                    for ex_sub in ("Delta", "Noka"):
                        if os.path.isdir(f"{ext_pkg}/{ex_sub}"):
                            _add(f"{ext_pkg}/{ex_sub}/Autoexecute")

    if len(_CACHED_AUTOEXEC_CACHE) >= 16:
        _CACHED_AUTOEXEC_CACHE.clear()
    _CACHED_AUTOEXEC_CACHE[key] = (now, found)
    return found


def verify_and_repair_autoexecute(known_pkgs=None, force_rewrite=False, cfg=None):
    """O(1) stat-based Autoexecute auditor: 0 file reads, 0 UTF-8 re-encodes, 0 chown/chmod when intact."""
    target_dirs = _discover_autoexecute_dirs(known_pkgs, force=force_rewrite)
    lua_map = get_active_lua_map(cfg)
    dirs_checked = 0
    files_repaired = 0
    files_ok = 0

    media_uid, media_gid = None, None
    need_media_ids = force_rewrite

    def _ensure_media_ids():
        nonlocal media_uid, media_gid, need_media_ids
        if media_uid is not None or not need_media_ids:
            return
        need_media_ids = False
        for mp in ("/data/media/0", "/storage/emulated/0"):
            try:
                st = os.stat(mp)
                media_uid, media_gid = st.st_uid, st.st_gid
                return
            except Exception:
                continue

    for d in target_dirs:
        if not os.path.isdir(d):
            try:
                os.makedirs(d, exist_ok=True)
            except Exception:
                continue
            need_media_ids = True
            _ensure_media_ids()
            if media_uid is not None:
                for dp in (os.path.dirname(d), d):
                    try:
                        os.chown(dp, media_uid, media_gid)
                        os.chmod(dp, 0o777)
                    except Exception:
                        pass
            if not os.path.isdir(d):
                continue
        dirs_checked += 1

        # Remove disabled optional overlays if user toggled them OFF
        if cfg is not None:
            for opt_fname in ("xuantam_leaderboard_hud.lua", "xuantam_tabname.lua"):
                if opt_fname not in lua_map:
                    opt_p = os.path.join(d, opt_fname)
                    if os.path.isfile(opt_p):
                        try:
                            os.remove(opt_p)
                            _AUTOEXEC_FILE_SIG.pop(opt_p, None)
                        except Exception:
                            pass

        for fname, content in lua_map.items():
            fpath = f"{d}/{fname}"
            expected_bytes = _LUA_BYTE_LENS.get(fname)
            if expected_bytes is None:
                expected_bytes = len(content.encode("utf-8"))
            need_write = force_rewrite

            if not need_write:
                try:
                    st = os.stat(fpath)
                    sig = _AUTOEXEC_FILE_SIG.get(fpath)
                    if sig and sig[0] == st.st_mtime_ns and sig[1] == st.st_size and sig[2] == expected_bytes:
                        files_ok += 1
                        continue
                    if st.st_size != expected_bytes:
                        need_write = True
                    else:
                        with open(fpath, "r", encoding="utf-8", errors="ignore") as rf:
                            if rf.read() != content:
                                need_write = True
                            else:
                                _AUTOEXEC_FILE_SIG[fpath] = (st.st_mtime_ns, st.st_size, expected_bytes)
                except OSError:
                    need_write = True

            if need_write:
                need_media_ids = True
                _ensure_media_ids()
                wrote = False
                try:
                    tmp_f = fpath + ".tmp"
                    with open(tmp_f, "w", encoding="utf-8") as wf:
                        wf.write(content)
                    os.replace(tmp_f, fpath)
                    wrote = True
                except Exception:
                    try:
                        with open(fpath, "w", encoding="utf-8") as wf:
                            wf.write(content)
                        wrote = True
                    except Exception:
                        pass
                if wrote:
                    if media_uid is not None:
                        try:
                            os.chown(fpath, media_uid, media_gid)
                            os.chmod(fpath, 0o666)
                        except Exception:
                            pass
                    try:
                        st2 = os.stat(fpath)
                        _AUTOEXEC_FILE_SIG[fpath] = (st2.st_mtime_ns, st2.st_size, expected_bytes)
                    except OSError:
                        pass
                    files_repaired += 1
            else:
                files_ok += 1

    return dirs_checked, files_repaired, files_ok


def deploy_lua_scripts(known_pkgs=None, cfg=None):
    _, repaired, ok = verify_and_repair_autoexecute(known_pkgs=known_pkgs, force_rewrite=True, cfg=cfg)
    return repaired + ok


def read_all_heartbeats(known_pkgs=None):
    """
    Ultra-fast inode-dedup + dir-mtime + file-mtime cached heartbeat reader:
    - Polls only EXISTING unique oc_bridge folders (zero /sdcard vs /storage duplicates).
    - Skips os.scandir() when oc_bridge directory mtime hasn't changed (refreshes every 30s).
    - Skips open()/json.load() when heartbeat.json (mtime_ns, size) hasn't changed.
    """
    global _CACHED_BRIDGE_ROOTS, _CACHED_BRIDGE_KEY, _CACHED_BRIDGE_TS
    now = time.time()
    key = tuple(sorted(known_pkgs)) if known_pkgs else ()

    if not _CACHED_BRIDGE_ROOTS or _CACHED_BRIDGE_KEY != key or (now - _CACHED_BRIDGE_TS) > 120.0:
        existing_roots = []
        seen_paths = set()
        seen_inodes = set()

        def _add_if_dir(path):
            if not path or path in seen_paths or not os.path.isdir(path):
                return
            ino = _dir_inode_key(path)
            if ino is not None:
                if ino in seen_inodes:
                    return
                seen_inodes.add(ino)
            seen_paths.add(path)
            existing_roots.append(path)

        for sroot in STORAGE_ROOTS:
            if not os.path.isdir(sroot):
                continue
            for ex in EXECUTOR_NAMES:
                _add_if_dir(os.path.join(sroot, ex, "Workspace", "oc_bridge"))
            try:
                with os.scandir(sroot) as it:
                    for ent in it:
                        if ent.is_dir(follow_symlinks=False):
                            _add_if_dir(os.path.join(ent.path, "Workspace", "oc_bridge"))
                            _add_if_dir(os.path.join(ent.path, "workspace", "oc_bridge"))
            except Exception:
                pass
        if known_pkgs:
            for p in known_pkgs:
                ddir = get_pkg_data_dir(p)
                fdir = f"{ddir}/files"
                if os.path.isdir(fdir):
                    try:
                        with os.scandir(fdir) as it:
                            for ent in it:
                                if ent.is_dir(follow_symlinks=False):
                                    _add_if_dir(os.path.join(ent.path, "Workspace", "oc_bridge"))
                                    _add_if_dir(os.path.join(ent.path, "workspace", "oc_bridge"))
                    except Exception:
                        pass
                for sroot in STORAGE_ROOTS:
                    ef = f"{sroot}/Android/data/{p}/files"
                    if os.path.isdir(ef):
                        try:
                            with os.scandir(ef) as it:
                                for ent in it:
                                    if ent.is_dir(follow_symlinks=False):
                                        _add_if_dir(os.path.join(ent.path, "Workspace", "oc_bridge"))
                        except Exception:
                            pass
        _CACHED_BRIDGE_ROOTS = existing_roots
        _CACHED_BRIDGE_KEY = key
        _CACHED_BRIDGE_TS = now
        _BRIDGE_DIR_LIST_CACHE.clear()

    hb_by_uid = {}
    hb_by_user = {}
    live_hb_files = None

    for root in _CACHED_BRIDGE_ROOTS:
        try:
            dir_st = os.stat(root)
            dir_mtime = dir_st.st_mtime_ns
        except OSError:
            continue

        cached_dir = _BRIDGE_DIR_LIST_CACHE.get(root)
        if cached_dir and cached_dir[0] == dir_mtime and (now - cached_dir[1]) < 30.0:
            hb_paths = cached_dir[2]
        else:
            hb_paths = []
            try:
                with os.scandir(root) as it:
                    for ent in it:
                        if ent.is_dir(follow_symlinks=False):
                            hb_paths.append(f"{ent.path}/heartbeat.json")
            except Exception:
                continue
            _BRIDGE_DIR_LIST_CACHE[root] = (dir_mtime, now, hb_paths)

        for hb_file in hb_paths:
            try:
                st = os.stat(hb_file)
            except OSError:
                continue
            if live_hb_files is not None:
                live_hb_files.add(hb_file)
            cached = _HB_FILE_CACHE.get(hb_file)
            if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
                obj = cached[2]
            else:
                try:
                    with open(hb_file, "r", encoding="utf-8") as f:
                        obj = json.load(f)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                _HB_FILE_CACHE[hb_file] = (st.st_mtime_ns, st.st_size, obj)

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

    if len(_HB_FILE_CACHE) > 64:
        active_set = {p for _, _, plist in _BRIDGE_DIR_LIST_CACHE.values() for p in plist}
        for k in list(_HB_FILE_CACHE.keys()):
            if k not in active_set:
                del _HB_FILE_CACHE[k]

    return hb_by_uid, hb_by_user


# ==============================================================================
# O(1) STAT-FINGERPRINTED PACKAGE, PROCESS, COOKIE & ACCOUNT HELPERS (NOKA + VNG)
# ==============================================================================
KNOWN_EXECUTOR_CLONE_HINTS = (
    "roblox", "rblx", "robiox", "vnggames", "delta", "codex", "fluxus", "arceus",
    "krnl", "hydrogen", "vegax", "trigon", "evon", "cryptic", "ronix", "alysse", "appleware",
)

SYSTEM_PKG_PREFIXES = (
    "com.android.", "com.google.", "android", "com.redfinger.",
    "com.termux", "com.qualcomm.", "com.sec.", "com.miui.",
    "com.huawei.", "com.oppo.", "com.vivo.", "org.lineageos.",
    "com.mediatek.", "com.samsung.", "com.osp.", "com.wssyncmldm",
    "com.facebook.", "com.whatsapp", "com.instagram.", "org.chromium.",
    "com.opera.", "com.UCMobile", "com.zing.", "com.garena.",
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
    "libroblox.so", "libdelta", "libcodex", "libfluxus", "libarceus",
    "libhydrogen", "libronix", "libcryptic",
)

_PATH_INITIALIZED = False
_PKG_DIR_CACHE = {}
_PKG_UID_CACHE = {}
_VNG_PKG_CACHE = {}
_APK_ENGINE_CACHE = {}
_CLONE_VERDICT_CACHE = {}  # (pkg, apk_or_dir) -> bool
_PKG_SCAN_SIG = None
_PKG_SCAN_RESULT = None
_LAUNCHER_COMP_CACHE = {}


def ensure_system_path():
    global _PATH_INITIALIZED
    if _PATH_INITIALIZED:
        return
    _PATH_INITIALIZED = True
    cur_path = os.environ.get("PATH", "")
    parts = [p for p in cur_path.split(":") if p]
    for b in ("/system/bin", "/system/xbin", "/vendor/bin", "/sbin", "/su/bin", "/magisk/.core/bin"):
        if b not in parts and os.path.isdir(b):
            parts.append(b)
    os.environ["PATH"] = ":".join(parts)


def get_pkg_data_dir(pkg):
    cached = _PKG_DIR_CACHE.get(pkg)
    if cached and os.path.isdir(cached):
        return cached
    p0 = f"/data/data/{pkg}"
    if os.path.isdir(p0):
        _PKG_DIR_CACHE[pkg] = p0
        return p0
    if os.path.isdir("/data/user"):
        try:
            for u in sorted(os.listdir("/data/user")):
                cand = f"/data/user/{u}/{pkg}"
                if os.path.isdir(cand):
                    _PKG_DIR_CACHE[pkg] = cand
                    return cand
        except Exception:
            pass
    return p0


def get_pkg_user_id(pkg):
    cached = _PKG_UID_CACHE.get(pkg)
    if cached is not None:
        return cached
    if os.path.isdir(f"/data/data/{pkg}"):
        _PKG_UID_CACHE[pkg] = "0"
        return "0"
    if os.path.isdir("/data/user"):
        try:
            for u in sorted(os.listdir("/data/user")):
                if u.isdigit() and os.path.isdir(f"/data/user/{u}/{pkg}"):
                    _PKG_UID_CACHE[pkg] = u
                    return u
        except Exception:
            pass
    return "0"


def is_vng_package(pkg):
    if not pkg:
        return False
    if "vng" in pkg.lower():
        return True
    cached = _VNG_PKG_CACHE.get(pkg)
    if cached is not None:
        return cached
    ddir = get_pkg_data_dir(pkg)
    detected = False
    sp_dir = f"{ddir}/shared_prefs"
    if os.path.isfile(f"{sp_dir}/com.roblox.client.vnggames_preferences.xml"):
        detected = True
    elif os.path.isdir(sp_dir):
        try:
            cnt = 0
            with os.scandir(sp_dir) as it:
                for ent in it:
                    if not ent.name.endswith(".xml"):
                        continue
                    cnt += 1
                    if cnt > 6:
                        break
                    if "vng" in ent.name.lower():
                        detected = True
                        break
                    try:
                        with open(ent.path, "r", encoding="utf-8", errors="ignore") as f:
                            chunk = f.read(16384).lower()
                        if "vnggames" in chunk or "roblox.vn" in chunk:
                            detected = True
                            break
                    except Exception:
                        continue
        except Exception:
            pass
    _VNG_PKG_CACHE[pkg] = detected
    return detected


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
        for m in _RE_PKG_TAG.finditer(txt):
            attrs = m.group(1)
            mn = _RE_PKG_NAME.search(attrs)
            mc = _RE_PKG_CODEPATH.search(attrs)
            if mn and mc:
                mapping[mn.group(1)] = mc.group(1)
    except Exception:
        pass
    return mapping


def _index_data_app_dirs():
    """Fast 2-level scandir of /data/app/ (replaces slow glob.glob)."""
    idx = {}
    if not os.path.isdir("/data/app"):
        return idx

    def _register(ent):
        bname = ent.name
        if bname.startswith("~~") or bname.startswith("vmdl"):
            return
        pkg_part = bname.split("-", 1)[0].strip()
        if "." in pkg_part and pkg_part not in idx:
            idx[pkg_part] = ent.path

    try:
        with os.scandir("/data/app") as it:
            for ent in it:
                if not ent.is_dir(follow_symlinks=False):
                    continue
                if ent.name.startswith("~~"):
                    try:
                        with os.scandir(ent.path) as sub_it:
                            for sub in sub_it:
                                if sub.is_dir(follow_symlinks=False):
                                    _register(sub)
                    except Exception:
                        pass
                else:
                    _register(ent)
    except Exception:
        pass
    return idx


def _dir_has_engine_so(root_dir):
    lib_root = os.path.join(root_dir, "lib")
    if not os.path.isdir(lib_root):
        return False
    try:
        with os.scandir(lib_root) as it:
            for abi in it:
                if not abi.is_dir(follow_symlinks=False):
                    continue
                try:
                    with os.scandir(abi.path) as sit:
                        for so in sit:
                            low_so = so.name.lower()
                            if low_so.endswith(".so") and any(h in low_so for h in _ENGINE_SO_HINTS):
                                return True
                except Exception:
                    continue
    except Exception:
        pass
    return False


def _apk_has_roblox_engine(apk_or_dir):
    if not apk_or_dir:
        return False
    apk_files = []
    check_dir = None
    if os.path.isfile(apk_or_dir):
        apk_files.append(apk_or_dir)
        check_dir = os.path.dirname(apk_or_dir)
    elif os.path.isdir(apk_or_dir):
        check_dir = apk_or_dir

    if check_dir:
        if _dir_has_engine_so(check_dir):
            return True
        try:
            with os.scandir(check_dir) as it:
                for ent in it:
                    if ent.name.endswith(".apk") and ent.path not in apk_files:
                        apk_files.append(ent.path)
        except Exception:
            pass

    zf_mod = None
    for zpath in sorted(apk_files)[:4]:
        try:
            st_m = os.stat(zpath).st_mtime_ns
            cached = _APK_ENGINE_CACHE.get(zpath)
            if cached and cached[0] == st_m:
                if cached[1]:
                    return True
                continue
        except OSError:
            st_m = None
        matched_zip = False
        try:
            if zf_mod is None:
                zf_mod = _get_zipfile()
            with zf_mod.ZipFile(zpath, "r") as zf:
                names = zf.namelist()
                for entry in names:
                    low_e = entry.lower()
                    if any(h in low_e for h in _ENGINE_SO_HINTS) or (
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

    target_loc = apk_path or (app_dir_index.get(pkg, "") if app_dir_index else "")
    cache_key = (pkg, target_loc)
    cached = _CLONE_VERDICT_CACHE.get(cache_key)
    if cached is not None:
        return cached

    verdict = False
    data_dir = get_pkg_data_dir(pkg)
    if _dir_has_engine_so(data_dir):
        verdict = True
    elif (
        os.path.isfile(f"{data_dir}/shared_prefs/com.roblox.client_preferences.xml")
        or os.path.isfile(f"{data_dir}/shared_prefs/com.roblox.client.vnggames_preferences.xml")
        or os.path.isdir(f"{data_dir}/files/rbx")
    ):
        verdict = True
    elif target_loc and _apk_has_roblox_engine(target_loc):
        verdict = True

    if len(_CLONE_VERDICT_CACHE) > 512:
        _CLONE_VERDICT_CACHE.clear()
    _CLONE_VERDICT_CACHE[cache_key] = verdict
    return verdict


def is_package_actually_installed(pkg, live_installed_set=None):
    if live_installed_set is not None:
        return pkg in live_installed_set
    pkg_list_file = "/data/system/packages.list"
    if os.path.isfile(pkg_list_file):
        try:
            with open(pkg_list_file, "r", encoding="utf-8", errors="ignore") as f:
                prefix = pkg + " "
                for line in f:
                    if line.startswith(prefix):
                        return True
            return False
        except Exception:
            pass
    for cmd in (["/system/bin/pm", "path", pkg], ["su", "2000", "-c", f"pm path {pkg}"]):
        rc, out, _ = run_cmd(cmd, timeout=5)
        if rc == 0 and "package:" in out:
            return True
    return False


def _packages_list_sig():
    try:
        st = os.stat("/data/system/packages.list")
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def get_installed_roblox_packages(force=False):
    """
    O(1) Stat-Fingerprinted Roblox/Noka/VNG package scanner.
    When /data/system/packages.list hasn't changed, returns cached list in ~0.005ms
    (0 XML parsing, 0 /data/app scans, 0 zip opens).
    """
    global _PKG_SCAN_SIG, _PKG_SCAN_RESULT
    ensure_system_path()

    sig = _packages_list_sig()
    if not force and sig is not None and sig == _PKG_SCAN_SIG and _PKG_SCAN_RESULT is not None:
        return list(_PKG_SCAN_RESULT)

    # Package list changed -> invalidate dir/uid/launcher caches cleanly
    if sig != _PKG_SCAN_SIG:
        _PKG_DIR_CACHE.clear()
        _PKG_UID_CACHE.clear()
        _LAUNCHER_COMP_CACHE.clear()

    pkgs = set()
    pkg_apk_map = _read_packages_xml_codepaths()
    app_dir_index = _index_data_app_dirs()
    for k, v in app_dir_index.items():
        pkg_apk_map.setdefault(k, v)

    registered_pkgs = set()
    checked_pkgs = set()
    pkg_list_file = "/data/system/packages.list"
    has_pkg_list = os.path.isfile(pkg_list_file)

    if has_pkg_list:
        try:
            with open(pkg_list_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) < 4:
                        continue
                    p_name = parts[0]
                    d_path = parts[3]
                    registered_pkgs.add(p_name)
                    apk_guess = pkg_apk_map.get(p_name, "")
                    for tok in parts[4:]:
                        if tok.startswith("/data/app/") or tok.endswith(".apk"):
                            apk_guess = tok
                            break
                    if apk_guess:
                        pkg_apk_map[p_name] = apk_guess
                    if d_path and os.path.isdir(d_path):
                        _PKG_DIR_CACHE[p_name] = d_path
                        checked_pkgs.add(p_name)
                        if _is_roblox_clone_pkg(p_name, apk_guess, app_dir_index):
                            pkgs.add(p_name)
        except Exception:
            has_pkg_list = False

    # Only inspect /data/data & /data/user for entries NOT already checked above
    data_roots = ["/data/data"]
    if os.path.isdir("/data/user"):
        try:
            for u in os.listdir("/data/user"):
                up = os.path.join("/data/user", u)
                if os.path.isdir(up):
                    data_roots.append(up)
        except Exception:
            pass

    for root in data_roots:
        if not os.path.isdir(root):
            continue
        try:
            for entry in os.listdir(root):
                if entry in checked_pkgs:
                    continue
                if has_pkg_list and entry not in registered_pkgs:
                    continue
                checked_pkgs.add(entry)
                if _is_roblox_clone_pkg(entry, pkg_apk_map.get(entry, ""), app_dir_index):
                    pkgs.add(entry)
        except Exception:
            pass

    if not pkgs:
        for cmd in (
            ["/system/bin/pm", "list", "packages", "-f"],
            ["su", "2000", "-c", "pm list packages -f"],
            ["pm", "list", "packages", "-f"],
            ["/system/bin/cmd", "package", "list", "packages", "-f"],
            ["/system/bin/pm", "list", "packages", "--user", "all", "-f"],
        ):
            rc, out, _ = run_cmd(cmd, timeout=10)
            if rc == 0 and out:
                for line in out.splitlines():
                    line = line.strip()
                    if not line.startswith("package:"):
                        continue
                    body = line[8:]
                    apk_path, pkg_name = body.rsplit("=", 1) if "=" in body else ("", body)
                    pkg_name = pkg_name.strip()
                    if pkg_name and pkg_name not in pkgs and _is_roblox_clone_pkg(pkg_name, apk_path, app_dir_index):
                        pkgs.add(pkg_name)
                if pkgs:
                    break

    result = sorted(pkgs)
    if sig is not None:
        _PKG_SCAN_SIG = sig
        _PKG_SCAN_RESULT = result
    return result


def sync_package_map(cfg, pkg_map, allow_auto_add=True, force_scan=False):
    live_pkgs = get_installed_roblox_packages(force=force_scan)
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
                    "label": vng_label if vng else qt_label,
                }
                added.append(p)
                changed = True

    if changed:
        atomic_write_json(PACKAGES_PATH, pkg_map)
    return pkg_map, removed, added


# Fast PID cache: verifies known ~10 PIDs directly in bytes; full /proc scan only when a tab changes or every 90s
_PID_FAST_CACHE = {}     # pkg -> pid
_PKG_BYTES_CACHE = {}    # pkg -> bytes
_LAST_FULL_PROC_TS = 0.0
_ROBLOX_BYTES_HINTS = (b"roblox", b"rblx", b"robiox", b"vnggames")


def get_running_pids(known_pkgs=None, force_full=False):
    """Ultra-low-syscall Roblox process detector (cuts /proc reads by ~95%)."""
    global _LAST_FULL_PROC_TS
    now = time.time()
    known_list = list(known_pkgs) if known_pkgs else []
    running = {}

    # 1. Fast path: verify previously seen PIDs directly in raw bytes (0 UTF-8 decodes)
    if not force_full and known_list and _PID_FAST_CACHE:
        all_found = True
        for pkg in known_list:
            pid = _PID_FAST_CACHE.get(pkg)
            if not pid:
                all_found = False
                continue
            pkg_b = _PKG_BYTES_CACHE.get(pkg)
            if pkg_b is None:
                pkg_b = pkg.encode("utf-8")
                _PKG_BYTES_CACHE[pkg] = pkg_b
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    raw = f.read(160)
                if raw:
                    b0 = raw.split(b"\x00", 1)[0].split(b":", 1)[0].strip()
                    if b0 == pkg_b:
                        running[pkg] = pid
                        continue
            except OSError:
                pass
            _PID_FAST_CACHE.pop(pkg, None)
            all_found = False

        if all_found and (now - _LAST_FULL_PROC_TS) < 180.0:
            return running

    # 2. Full /proc scandir with raw bytes pre-filtering
    running = {}
    known_bytes = set()
    for p in known_list:
        pb = _PKG_BYTES_CACHE.get(p)
        if pb is None:
            pb = p.encode("utf-8")
            _PKG_BYTES_CACHE[p] = pb
        known_bytes.add(pb)
    try:
        with os.scandir("/proc") as it:
            for entry in it:
                name = entry.name
                if not name.isdigit():
                    continue
                try:
                    with open(f"/proc/{name}/cmdline", "rb") as f:
                        raw = f.read(160)
                    if not raw:
                        continue
                    head = raw.split(b"\x00", 1)[0]
                    base_b = head.split(b":", 1)[0]
                    low_b = base_b.lower()
                    if base_b in known_bytes or any(h in low_b for h in _ROBLOX_BYTES_HINTS):
                        base_pkg = base_b.decode("utf-8", errors="ignore").strip()
                        pid_int = int(name)
                        if b":" not in head:
                            running[base_pkg] = pid_int
                        elif base_pkg not in running:
                            running[base_pkg] = pid_int
                except OSError:
                    continue
    except Exception:
        pass

    _LAST_FULL_PROC_TS = now
    _PID_FAST_CACHE.clear()
    _PID_FAST_CACHE.update(running)
    return running


def _wait_for_pkg_pid(pkg, timeout_sec=8.0):
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if pkg in get_running_pids([pkg], force_full=True):
            return True
        time.sleep(0.5)
    return pkg in get_running_pids([pkg], force_full=True)


def extract_account_info(pkg):
    username = "Unknown"
    user_id = ""
    base = get_pkg_data_dir(pkg)
    if not os.path.isdir(base):
        return username, user_id
    candidates = []
    for sub, ext in (("shared_prefs", ".xml"), ("files", ".json")):
        d = f"{base}/{sub}"
        if os.path.isdir(d):
            try:
                with os.scandir(d) as it:
                    for ent in it:
                        if ent.name.endswith(ext) and ent.is_file(follow_symlinks=False):
                            candidates.append(ent.path)
            except Exception:
                pass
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


def fix_pkg_permissions(pkg, target_path):
    uid, gid = get_pkg_uid_gid(pkg)
    if uid is not None and gid is not None:
        try:
            os.chown(target_path, uid, gid)
            os.chmod(target_path, 0o660)
        except Exception:
            pass
    run_cmd(["restorecon", "-R", target_path], timeout=5)


def convert_share_link_to_protocol(raw_text):
    text = (raw_text or "").strip().strip('"').strip("'")
    if not text:
        return ""
    if "\r" in text or "\n" in text or "\x00" in text:
        text = text.replace("\r", "").replace("\n", "").replace("\x00", "")
    low = text.lower()
    if low.startswith("roblox-player://"):
        text = "roblox://" + text[16:]
        low = text.lower()
    elif low.startswith("roblox-player:"):
        text = "roblox:" + text[14:]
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
    tag = "[VNG] " if is_vng else ""
    s = (raw_input or "").strip().strip('"').strip("'")
    if not s:
        return default_place_id, f"roblox://placeId={default_place_id}", f"{tag}Pet Sim 99 ({default_place_id})"
    if s.isdigit():
        return s, f"roblox://placeId={s}", f"{tag}PlaceID ({s})"
    m_place = _RE_PLACE_GAMES.search(s) or _RE_PLACE_QUERY.search(s)
    place_id = m_place.group(1) if m_place else default_place_id
    share_proto = convert_share_link_to_protocol(s)
    if share_proto and "share_links" in share_proto:
        m_sc = _RE_SHARE_QUERY.search(share_proto)
        short_c = m_sc.group(1)[:8] if m_sc else "share"
        return place_id, share_proto, f"{tag}VIP Share ({short_c}..)"
    m_code = _RE_LINK_CODE.search(s)
    if m_code:
        return place_id, f"roblox://placeId={place_id}&linkCode={m_code.group(1)}", f"{tag}VIP ({place_id})"
    if share_proto.startswith("roblox:"):
        return place_id, share_proto, f"{tag}{share_proto[:26]}"
    return default_place_id, f"roblox://placeId={default_place_id}", f"{tag}Pet Sim 99 ({default_place_id})"


_CACHED_HW_MODEL = None
_CACHED_AID_VAL = None
_CACHED_AID_SIG = None  # (path, mtime_ns)


def _invalidate_aid_cache():
    global _CACHED_AID_VAL, _CACHED_AID_SIG
    _CACHED_AID_VAL = None
    _CACHED_AID_SIG = None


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
                    if not model and (line.startswith("ro.product.model=") or line.startswith("ro.product.vendor.model=")):
                        model = line.split("=", 1)[1].strip()
                    elif not brand and (line.startswith("ro.product.manufacturer=") or line.startswith("ro.product.vendor.manufacturer=")):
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


def get_device_hw_info(force=False):
    """Mtime-cached HWID reader: 0 file reads/regex per render tick once cached."""
    global _CACHED_AID_VAL, _CACHED_AID_SIG
    dev_name = _read_build_prop_model()

    xml_path = "/data/system/users/0/settings_secure.xml"
    if not os.path.isfile(xml_path):
        hits = sorted(glob.glob("/data/system/users/*/settings_secure.xml"))
        xml_path = hits[0] if hits else ""

    if xml_path:
        try:
            st_m = os.stat(xml_path).st_mtime_ns
            if not force and _CACHED_AID_VAL and _CACHED_AID_SIG == (xml_path, st_m):
                return dev_name, _CACHED_AID_VAL
            with open(xml_path, "rb") as f:
                txt = f.read(131072).decode("utf-8", errors="ignore")
            m = _RE_AID_XML.search(txt) or _RE_AID_RAW.search(txt)
            if m:
                _CACHED_AID_VAL = m.group(1).strip()
                _CACHED_AID_SIG = (xml_path, st_m)
                return dev_name, _CACHED_AID_VAL
        except Exception:
            pass

    if not force and _CACHED_AID_VAL:
        return dev_name, _CACHED_AID_VAL
    _, out_aid, _ = run_cmd(["settings", "get", "secure", "android_id"], timeout=2)
    aid = out_aid.strip() if (out_aid and out_aid != "null") else "Unknown"
    _CACHED_AID_VAL = aid
    return dev_name, aid


def _resolve_launcher_component(pkg, user_id="0"):
    key = (pkg, user_id)
    cached = _LAUNCHER_COMP_CACHE.get(key)
    if cached is not None:
        return cached
    cmd_bin = "/system/bin/cmd" if os.path.exists("/system/bin/cmd") else "cmd"
    rc, out, _ = run_cmd([cmd_bin, "package", "resolve-activity", "--brief", "--user", user_id, pkg], timeout=6)
    comp = ""
    if rc == 0 and out:
        for line in reversed(out.splitlines()):
            line = line.strip()
            if "/" in line and not line.startswith("priority"):
                comp = line
                break
    _LAUNCHER_COMP_CACHE[key] = comp
    return comp


def launch_roblox_package(pkg, launch_uri, bypass=False, change_face_id=False, noka_auth_wait=4.0):
    ensure_system_path()
    if not is_package_actually_installed(pkg):
        return False
    if pkg in get_running_pids([pkg]):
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
        _invalidate_aid_cache()

    if bypass:
        clear_package_transient_cache(pkg)

    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    deeplink_cmd = [
        am_bin, "start", "--user", user_id, "-p", pkg,
        "-a", "android.intent.action.VIEW", "-d", launch_uri, "-f", "0x20000000",
    ]

    comp = _resolve_launcher_component(pkg, user_id)
    launched_main = False
    if comp:
        rc_m, out_m, err_m = run_cmd(
            [am_bin, "start", "--user", user_id, "-n", comp, "-a", "android.intent.action.MAIN",
             "-c", "android.intent.category.LAUNCHER", "-f", "0x10000000"],
            timeout=10,
        )
        comb_m = (out_m + " " + err_m).lower()
        if rc_m == 0 and "error:" not in comb_m and "does not exist" not in comb_m:
            launched_main = _wait_for_pkg_pid(pkg, timeout_sec=8.0)

    if not launched_main and pkg not in get_running_pids([pkg], force_full=True):
        monkey_bin = "/system/bin/monkey" if os.path.exists("/system/bin/monkey") else "monkey"
        run_cmd([monkey_bin, "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], timeout=8)
        launched_main = _wait_for_pkg_pid(pkg, timeout_sec=6.0)

    if launched_main or pkg in get_running_pids([pkg]):
        wait_s = max(4.5, float(noka_auth_wait)) if vng_pkg else max(1.5, float(noka_auth_wait))
        time.sleep(wait_s)
        run_cmd(deeplink_cmd, timeout=10)
        if vng_pkg and is_vip_uri:
            time.sleep(2.5)
            run_cmd(deeplink_cmd, timeout=10)
        return True

    cmd1 = [
        am_bin, "start", "--user", user_id, "-p", pkg,
        "-a", "android.intent.action.VIEW", "-d", launch_uri, "-f", "0x10000000",
    ]
    rc, out, err = run_cmd(cmd1, timeout=10)
    combined = (out + " " + err).lower()
    if rc == 0 and "error:" not in combined and "unable to resolve" not in combined:
        if _wait_for_pkg_pid(pkg, timeout_sec=8.0):
            if vng_pkg and is_vip_uri:
                time.sleep(3.0)
                run_cmd(deeplink_cmd, timeout=10)
            return True

    return pkg in get_running_pids([pkg], force_full=True)


def force_stop_package(pkg):
    """Single `am force-stop` call (only runs fallback if PID still alive)."""
    ensure_system_path()
    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    user_id = get_pkg_user_id(pkg)
    run_cmd([am_bin, "force-stop", "--user", user_id, pkg], timeout=8)
    _PID_FAST_CACHE.pop(pkg, None)
    if pkg in get_running_pids([pkg], force_full=True):
        run_cmd([am_bin, "force-stop", pkg], timeout=8)
        _PID_FAST_CACHE.pop(pkg, None)


# ==============================================================================
# COOKIE INJECTION / EXPORT / FIX (LAZY SQLITE3)
# ==============================================================================
def inject_cookie_to_package(pkg, cookie_val):
    cookie_val = cookie_val.strip()
    if not cookie_val:
        return False, "Empty cookie"
    force_stop_package(pkg)
    time.sleep(0.4)

    db_dir = f"{get_pkg_data_dir(pkg)}/app_webview/Default"
    db_path = os.path.join(db_dir, "Cookies")
    sqlite3 = _get_sqlite3()
    try:
        os.makedirs(db_dir, exist_ok=True)
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cookies'")
        if not cur.fetchone():
            cur.execute("""
                CREATE TABLE cookies(
                    creation_utc INTEGER NOT NULL, host_key TEXT NOT NULL, top_frame_site_key TEXT NOT NULL,
                    name TEXT NOT NULL, value TEXT NOT NULL, encrypted_value BLOB NOT NULL,
                    path TEXT NOT NULL, expires_utc INTEGER NOT NULL, is_secure INTEGER NOT NULL,
                    is_httponly INTEGER NOT NULL, last_access_utc INTEGER NOT NULL, has_expires INTEGER NOT NULL,
                    is_persistent INTEGER NOT NULL, priority INTEGER NOT NULL, samesite INTEGER NOT NULL,
                    source_scheme INTEGER NOT NULL, source_port INTEGER NOT NULL, last_update_utc INTEGER NOT NULL
                )
            """)
        cur.execute("DELETE FROM cookies WHERE name='.ROBLOSECURITY' AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%')")
        now_webkit = int((time.time() + 11644473600) * 1000000)
        exp_webkit = now_webkit + (365 * 24 * 3600 * 1000000)
        cur.execute("PRAGMA table_info(cookies)")
        cols = [row[1] for row in cur.fetchall()]
        row_data = {
            "creation_utc": now_webkit, "host_key": ".roblox.com", "top_frame_site_key": "",
            "name": ".ROBLOSECURITY", "value": cookie_val, "encrypted_value": b"",
            "path": "/", "expires_utc": exp_webkit, "is_secure": 1, "is_httponly": 1,
            "last_access_utc": now_webkit, "has_expires": 1, "is_persistent": 1, "priority": 1,
            "samesite": 0, "source_scheme": 2, "source_port": 443, "last_update_utc": now_webkit,
            "source_type": 0, "has_cross_site_ancestor": 0,
        }
        use_cols = [c for c in cols if c in row_data]
        placeholders = ",".join(["?"] * len(use_cols))
        cur.execute(f"INSERT INTO cookies ({','.join(use_cols)}) VALUES ({placeholders})", [row_data[c] for c in use_cols])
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
    ensure_dirs()
    tmp_db = os.path.join(BASE_DIR, f"tmp_{pkg}.db")
    sqlite3 = _get_sqlite3()
    try:
        shutil.copy2(db_path, tmp_db)
        conn = sqlite3.connect(tmp_db)
        cur = conn.cursor()
        cur.execute("SELECT value FROM cookies WHERE name='.ROBLOSECURITY' AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%') LIMIT 1")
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
# BUFFERED ZERO-FLICKER TERMINAL UI RENDERING
# ==============================================================================
def build_header_lines(cfg, cpu_pct=None, ram_pct=None, sys_ram_pct=None, mem_avail_mb=0):
    cols = get_term_cols()
    out = []
    if cols >= 68:
        out.append(ASCII_BANNER)
    else:
        w_box = max(36, cols - 2)
        title = f"⚡ XUANTAM REJOIN {APP_VERSION} ⚡"
        out.append(f"{C_BOLD}{C_BLUE}╔{'═'*w_box}╗{C_RESET}")
        out.append(f"{C_BOLD}{C_BLUE}║{C_CYAN}{title:^{w_box}}{C_BLUE}║{C_RESET}")
        out.append(f"{C_BOLD}{C_BLUE}╚{'═'*w_box}╝{C_RESET}")
    out.append(f"{C_GREEN}Check executor method{C_RESET}")
    out.append(f"{C_GREEN}Change accounts: {C_YELLOW if cfg.get('change_accounts') else C_RED}{'Enable' if cfg.get('change_accounts') else 'Disable'}{C_RESET}")
    out.append(f"{C_GREEN}Change accounts custom: {C_YELLOW if cfg.get('change_accounts_custom') else C_RED}{'Enable' if cfg.get('change_accounts_custom') else 'Disable'}{C_RESET}")
    out.append(f"{C_GREEN}Change acc face id: {C_YELLOW if cfg.get('change_acc_face_id') else C_RED}{'Enable' if cfg.get('change_acc_face_id') else 'Disable'}{C_RESET}")
    out.append(f"{C_GREEN}Change acc captcha lock: {C_YELLOW if cfg.get('change_acc_captcha_lock') else C_RED}{'Enable' if cfg.get('change_acc_captcha_lock') else 'Disable'}{C_RESET}")
    out.append(f"{C_GREEN}Check UI time: {C_WHITE}{cfg.get('check_ui_time', 180)}{C_RESET}")
    out.append(f"{C_GREEN}Auto block: {C_YELLOW if cfg.get('auto_block') else C_RED}{'Enable' if cfg.get('auto_block') else 'Disable'}{C_RESET}")
    hwid_on = bool(cfg.get("auto_reset_hwid") and clean_discord_token(cfg.get("discord_token", "")))
    out.append(f"{C_GREEN}Auto Reset HWID: {C_YELLOW if hwid_on else C_RED}{'Enable' if hwid_on else 'Disable'}{C_RESET}")
    dev_model, dev_aid = get_device_hw_info()
    hw_line = f"Device HWID: {dev_model} | ID: {dev_aid}"
    if len(hw_line) > cols - 1:
        out.append(f"{C_DIM}Device: {C_WHITE}{dev_model}{C_RESET}")
        out.append(f"{C_DIM}Android ID: {C_WHITE}{dev_aid}{C_RESET}")
    else:
        out.append(f"{C_DIM}Device HWID: {C_WHITE}{dev_model} | ID: {dev_aid}{C_RESET}")
    if cpu_pct is not None and ram_pct is not None:
        sys_str = f" | SysRAM: {C_WHITE}{sys_ram_pct:.1f}%{C_DIM} (Free {mem_avail_mb}MB)" if sys_ram_pct is not None else ""
        out.append(f"{C_DIM}Tool CPU: {C_WHITE}{cpu_pct:.2f}%{C_DIM} | Tool RAM: {C_WHITE}{ram_pct:.1f}%{C_DIM}{sys_str}{C_RESET}")
    return out


def print_header(cfg, cpu_pct=None, ram_pct=None):
    sys.stdout.write("\n".join(build_header_lines(cfg, cpu_pct, ram_pct)) + "\n")
    sys.stdout.flush()


def print_menu(cfg):
    clear_screen()
    lines = build_header_lines(cfg)
    cols = get_term_cols()
    W1 = 4
    W2 = max(36, min(48, cols - W1 - 3))
    lines.append(f"{C_YELLOW}⚡ Xuantam Rejoin Menu ({APP_VERSION}){C_RESET}")
    top = f"┌{'─'*W1}┬{'─'*W2}┐"
    mid = f"├{'─'*W1}┼{'─'*W2}┤"
    bot = f"└{'─'*W1}┴{'─'*W2}┘"

    def _fit(txt, width):
        return (txt[:width - 2] + "..") if len(txt) > width else txt

    def sec(title):
        lines.append(f"│{'':^{W1}}│ {C_DIM}{_fit(title, W2 - 1):<{W2-1}}{C_RESET}│")

    def row(num, text, color=C_GREEN):
        lines.append(f"│ {C_PURPLE}{str(num):<{W1-1}}{C_RESET}│ {color}{_fit(text, W2 - 1):<{W2-1}}{C_RESET}│")

    lines.append(top)
    sec("— Auto Rejoin (SVIP Ultra) —")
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
    row(13, "⚙ Configuration (SVIP RAM/CPU)", C_YELLOW)
    row(14, "Exit", C_RED)
    row(15, "🔑 Auto Reset HWID (Discord + Token)", C_CYAN)
    lines.append(bot)
    footer = f"Game: PS99 ({cfg.get('default_place_id', PS99_PLACE_ID)}) | SVIP Multi-Tab Ultra"
    lines.append(f"{C_DIM}{_fit(footer, cols - 1)}{C_RESET}")
    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()


# ==============================================================================
# AUTO REJOIN ENGINE (SVIP ULTRA LOW-CPU + EVENT-DRIVEN + TRIM-MEMORY GUARD)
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

    pkg_map, removed_init, added_init = sync_package_map(cfg, pkg_map, allow_auto_add=True, force_scan=True)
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
    if cfg.get("svip_os_tuning", True):
        optimize_redfinger_svip_packages(pkg_list)

    dirs_ok, rep_init, ok_init = 0, 0, 0
    if cfg.get("auto_deploy_lua", True):
        dirs_ok, rep_init, ok_init = verify_and_repair_autoexecute(pkg_list, force_rewrite=True, cfg=cfg)

    gc.collect()
    print(f"{C_WHITE}Starting XUANTAM {APP_VERSION} Monitor ({len(pkg_list)} tabs)...{C_RESET}")
    time.sleep(0.3)

    mon = SystemMonitor()
    mon.get_cpu_ram()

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
        f"SVIP Engine Ready | Anti-Freezer={'ON' if cfg.get('svip_os_tuning', True) else 'OFF'} | Hold Delta: {cfg.get('hold_delta_mode', 'auto')}",
    ]
    if cfg.get("auto_deploy_lua", True):
        logs.append(f"[Autoexec] Verified {dirs_ok} dir(s) ({rep_init + ok_init} Lua files ready).")
    if removed_init:
        logs.append(f"[Sync] Removed uninstalled: {', '.join(removed_init)}")
    if added_init:
        logs.append(f"[Sync] Auto-detected: {', '.join(added_init)}")

    log_lock = threading.Lock()

    def add_log(msg):
        with log_lock:
            logs.append(msg)
            if len(logs) > 10:
                logs.pop(0)

    hwid_worker = HwidResetWorker(cfg, add_log)
    if cfg.get("auto_reset_hwid") and clean_discord_token(cfg.get("discord_token", "")):
        hwid_worker.request_reset("Initial Rejoin Start")

    stop_event = threading.Event()

    def _sig_handler(sig, frame):
        stop_event.set()

    old_sigint = signal.signal(signal.SIGINT, _sig_handler)
    old_sigterm = signal.signal(signal.SIGTERM, _sig_handler)

    check_ui_time = max(90, int(cfg.get("check_ui_time", 180)))
    boot_grace_sec = max(60, int(cfg.get("boot_grace_sec", 130)))
    boot_settle_sec = max(25, int(cfg.get("boot_settle_sec", 50)))
    crash_cooldown_sec = max(10, int(cfg.get("crash_cooldown_sec", 18)))
    hb_timeout = max(55, int(cfg.get("heartbeat_timeout_sec", 105)))
    loop_sleep = max(3, int(cfg.get("loop_interval_sec", 6)))
    sync_interval = max(15, int(cfg.get("sync_interval_sec", 45)))
    autoexec_audit_sec = max(15, int(cfg.get("autoexec_audit_sec", 45)))
    ram_trim = float(cfg.get("ram_trim_threshold", 80.0))
    ram_pause = float(cfg.get("ram_pause_threshold", 88.0))
    ram_kill = float(cfg.get("ram_kill_threshold", 94.0))
    blocked_set = set(cfg.get("blocked_accounts", []))

    last_sync_at = now
    last_autoexec_audit_at = now
    last_cache_drop_at = 0.0
    last_trim_at = 0.0
    trim_rr_idx = 0
    first_draw = True

    try:
        while not stop_event.is_set():
            now = time.time()

            if cfg.get("auto_deploy_lua", True) and (now - last_autoexec_audit_at) >= autoexec_audit_sec:
                last_autoexec_audit_at = now
                d_cnt, rep_cnt, _ = verify_and_repair_autoexecute(pkg_list, force_rewrite=False, cfg=cfg)
                if rep_cnt > 0:
                    add_log(f"[Autoexec] Auto-repaired {rep_cnt} Lua file(s) in {d_cnt} dir(s).")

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
                    if cfg.get("svip_os_tuning", True):
                        optimize_redfinger_svip_packages([ap])
                    if cfg.get("auto_deploy_lua", True):
                        verify_and_repair_autoexecute([ap], force_rewrite=True, cfg=cfg)
                    add_log(f"[Sync] Auto-added new Roblox app: {ap}")
                if rem_pkgs or add_pkgs:
                    pkg_list = sorted(pkg_map.keys())
                if not pkg_list:
                    add_log("[Sync] Waiting for Roblox packages to be installed...")

            cpu_pct, ram_pct = mon.get_cpu_ram()
            pids = get_running_pids(pkg_list)
            shield_running_roblox_pids(pids)
            hb_by_uid, hb_by_user = read_all_heartbeats(pkg_list)

            # Tiered Redfinger SVIP System RAM relief
            if mon.sys_ram_pct >= ram_kill and (now - last_cache_drop_at) > 45:
                relieve_system_memory(deep=True)
                last_cache_drop_at = now
            elif mon.sys_ram_pct >= ram_trim and (now - last_trim_at) > 90:
                settled = [p for p in pkg_list if p in pids and state[p]["session_world_ready"]]
                if settled:
                    # Rotate 3 settled tabs per trim window so CPU never spikes
                    rot = settled[trim_rr_idx % len(settled):] + settled[:trim_rr_idx % len(settled)]
                    trimmed = trim_settled_roblox_tabs(rot, max_tabs=3)
                    trim_rr_idx += 3
                    last_trim_at = now
                    if trimmed > 0:
                        add_log(f"[SVIP RAM] SysRAM {mon.sys_ram_pct:.1f}% -> trimmed {trimmed} idle tab(s).")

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
                            add_log(f"[Recover] {p} exited -> cooldown {cooldown}s before clean rejoin.")
                        hwid_worker.request_reset(f"Crash recovery: {p}")
                        continue

                    if now < st["next_launch_at"]:
                        rem = int(st["next_launch_at"] - now)
                        if st["launch_fail_count"] > 0:
                            st["status"] = f"Launch failed - Retry ({rem}s)..."
                        elif st["crash_timestamps"]:
                            st["status"] = f"Crashed - Cooldown ({rem}s)..."
                        else:
                            st["status"] = f"Waiting turn ({rem}s)..."
                        st["color"] = C_YELLOW
                    else:
                        if launched_this_tick or any_tab_booting:
                            st["status"] = "Queue holding (settling tab)..."
                            st["color"] = C_YELLOW
                        elif mon.sys_ram_pct >= ram_pause:
                            if (now - last_cache_drop_at) > 30:
                                relieve_system_memory(deep=False)
                                last_cache_drop_at = now
                            st["status"] = f"SysRAM {mon.sys_ram_pct:.1f}% - Waiting..."
                            st["color"] = C_YELLOW
                        else:
                            if not is_package_actually_installed(p):
                                last_sync_at = 0.0
                                st["status"] = "Uninstalled - Removing..."
                                st["color"] = C_RED
                                continue

                            if mon.sys_ram_pct >= 78.0 and (now - last_cache_drop_at) > 30:
                                relieve_system_memory(deep=False)
                                last_cache_drop_at = now

                            if cfg.get("auto_deploy_lua", True):
                                verify_and_repair_autoexecute([p], force_rewrite=False, cfg=cfg)

                            is_crash_rejoin = len(st["crash_timestamps"]) > 0
                            st["status"] = "Initializing"
                            st["color"] = C_YELLOW
                            launched_this_tick = True
                            launched_ok = launch_roblox_package(
                                p,
                                info.get("launch_uri", f"roblox://placeId={PS99_PLACE_ID}"),
                                bypass=bypass,
                                change_face_id=cfg.get("change_acc_face_id", False),
                                noka_auth_wait=float(cfg.get("noka_auth_wait_sec", 4)),
                            )
                            now_after = time.time()
                            if launched_ok:
                                any_tab_booting = True
                                st["was_running"] = True
                                st["preexisting_running"] = False
                                st["session_hb_seen"] = False
                                st["session_world_ready"] = False
                                st["last_seen_hb_ts"] = 0
                                st["launched_at"] = now_after
                                st["last_force_kill"] = now_after
                                st["launch_fail_count"] = 0
                                st["no_hb_warned"] = False
                                shield_running_roblox_pids(get_running_pids(pkg_list, force_full=True), force=False)
                                hwid_worker.request_reset(
                                    f"Post-crash rejoin: {p}" if is_crash_rejoin else f"Rejoin launch: {p}"
                                )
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
                                add_log(f"[Warn] {p} failed to open (retry in {backoff}s).")
                    continue

                if not st["was_running"] and st["launched_at"] == 0.0:
                    st["preexisting_running"] = True
                st["was_running"] = True
                if st["launched_at"] == 0.0:
                    st["launched_at"] = now

                uptime = now - st["launched_at"]
                hb_ts = int(hb.get("ts", 0)) if hb else 0
                if st.get("preexisting_running"):
                    is_fresh_session_hb = bool(hb and hb_ts > 0 and (now - hb_ts) <= hb_timeout)
                else:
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
                        st["preexisting_running"] = False
                        st["session_hb_seen"] = False
                        st["session_world_ready"] = False
                        st["last_seen_hb_ts"] = 0
                        st["launched_at"] = 0.0
                        st["next_launch_at"] = now + crash_cooldown_sec
                        st["status"] = f"Disconnected ({ecode}) - Cooldown..."
                        st["color"] = C_YELLOW
                        any_tab_booting = True
                        hwid_worker.request_reset(f"Disconnect {ecode}: {p}")
                        continue

                    if hb.get("world_ready") or hb.get("game_loaded"):
                        st["session_world_ready"] = True
                        fps_v = hb.get("fps", "?")
                        ping_v = hb.get("ping_ms", "?")
                        st["status"] = f"Joined ({fps_v}fps/{ping_v}ms)"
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
                        st["preexisting_running"] = False
                        st["session_hb_seen"] = False
                        st["session_world_ready"] = False
                        st["last_seen_hb_ts"] = 0
                        st["launched_at"] = 0.0
                        st["next_launch_at"] = now + crash_cooldown_sec
                        st["status"] = f"Frozen - Cooldown ({crash_cooldown_sec}s)..."
                        st["color"] = C_YELLOW
                        any_tab_booting = True
                        hwid_worker.request_reset(f"Frozen restart: {p}")
                    elif uptime <= max(boot_grace_sec, check_ui_time):
                        st["status"] = f"Initializing ({int(uptime)}s)..."
                        st["color"] = C_YELLOW
                    else:
                        st["timeout_strikes"] += 1
                        if st["timeout_strikes"] == 1 and not any_tab_booting:
                            if cfg.get("auto_deploy_lua", True):
                                verify_and_repair_autoexecute([p], force_rewrite=True, cfg=cfg)
                            ident = uid if uid else p
                            add_log(f"Executor timeout ({check_ui_time}s) for {ident} -> re-imported Lua & restarting once.")
                            force_stop_package(p)
                            st["was_running"] = False
                            st["preexisting_running"] = False
                            st["session_hb_seen"] = False
                            st["session_world_ready"] = False
                            st["last_seen_hb_ts"] = 0
                            st["launched_at"] = 0.0
                            st["next_launch_at"] = now + crash_cooldown_sec
                            st["status"] = f"Re-importing Lua ({crash_cooldown_sec}s)..."
                            st["color"] = C_YELLOW
                            any_tab_booting = True
                            hwid_worker.request_reset(f"Executor timeout rejoin: {p}")
                        else:
                            if not st["no_hb_warned"]:
                                st["no_hb_warned"] = True
                                add_log(f"[Guard] {p} running without bridge HB (keeping alive).")
                            st["status"] = "Running (No Bridge HB)"
                            st["color"] = C_CYAN

            # Single-write buffered ANSI dashboard (zero flicker, ~10x less Termux PTY CPU)
            buf = build_header_lines(cfg, cpu_pct, ram_pct, mon.sys_ram_pct, mon.mem_avail_mb)
            t_cols = get_term_cols()
            if t_cols >= 71:
                c1, c2, c3 = 18, 15, 34
            else:
                avail = max(38, t_cols - 4)
                c1 = max(11, int(avail * 0.28))
                c2 = max(10, int(avail * 0.24))
                c3 = max(15, avail - c1 - c2)
            buf.append(f"┌{'─'*c1}┬{'─'*c2}┬{'─'*c3}┐")
            buf.append(f"│ {C_PURPLE}{'Package':<{c1-1}}{C_RESET}│ {C_PURPLE}{'Username':<{c2-1}}{C_RESET}│ {C_PURPLE}{'Status':<{c3-1}}{C_RESET}│")
            buf.append(f"├{'─'*c1}┼{'─'*c2}┼{'─'*c3}┤")
            mask_u = cfg.get("mask_usernames", True)
            for p in pkg_list:
                info = pkg_map[p]
                st = state[p]
                p_disp = (p[:10] + "...") if len(p) > 13 else p
                u_disp = mask_name(info.get("username", "Unknown"), mask_u)
                u_disp = (u_disp[:c2 - 3] + "..") if len(u_disp) > c2 - 2 else u_disp
                s_disp = (st["status"][:c3 - 3] + "..") if len(st["status"]) > c3 - 2 else st["status"]
                buf.append(f"│ {C_CYAN}{p_disp:<{c1-1}}{C_RESET}│ {C_GREEN}{u_disp:<{c2-1}}{C_RESET}│ {st['color']}{s_disp:<{c3-1}}{C_RESET}│")
            buf.append(f"└{'─'*c1}┴{'─'*c2}┴{'─'*c3}┘")

            with log_lock:
                recent_logs = list(logs[-8:])
            for line in recent_logs:
                color = C_YELLOW if ("timeout" in line or "[Warn]" in line or "[HWID !]" in line) else C_CYAN
                buf.append(f"{color}{line}{C_RESET}")

            prefix = "\033[2J\033[H" if first_draw else "\033[H"
            first_draw = False
            sys.stdout.write(prefix + "\033[K\n".join(buf) + "\033[K\033[J\n")
            sys.stdout.flush()

            # Single event-driven sleep (0 wasted wakeups, <1ms Ctrl+C reaction!)
            stop_event.wait(loop_sleep)

    finally:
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
    pkgs = get_installed_roblox_packages(force=True)
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return pkg_map

    print(f"\n{C_CYAN}Installed Roblox Packages (QT & VNG):{C_RESET}")
    for i, p in enumerate(pkgs, 1):
        uname, _ = extract_account_info(p)
        ed_tag = f"{C_YELLOW}[VNG]{C_RESET}" if is_vng_package(p) else f"{C_CYAN}[QT]{C_RESET}"
        print(f"  {C_PURPLE}[{i}]{C_RESET} {ed_tag} {C_WHITE}{p}{C_RESET} ({C_GREEN}{uname}{C_RESET})")

    sel = input(f"\n{C_WHITE}Select package numbers (e.g. 1,2,3 or 'qt', 'vng', 'all'): {C_RESET}").strip().lower()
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
            "package": p, "edition": "VNG" if vng else "QT", "username": uname, "user_id": uid,
            "place_id": p_place, "launch_uri": p_uri, "label": p_label,
        }
    atomic_write_json(PACKAGES_PATH, new_map)
    sample_lbl = parse_server_target(raw_link, default_pid, is_vng=(has_vng and not has_qt))[2]
    print(f"{C_GREEN}[✓] Saved {len(chosen)} package(s) -> {sample_lbl}{C_RESET}")
    input("Press Enter to return...")
    return new_map


def option_list_selected(cfg, pkg_map):
    clear_screen()
    print_header(cfg)
    pkg_map, removed, _ = sync_package_map(cfg, pkg_map, allow_auto_add=False, force_scan=True)
    if removed:
        print(f"{C_YELLOW}[Sync] Auto-cleaned uninstalled package(s): {', '.join(removed)}{C_RESET}")
    print(f"\n{C_YELLOW}Selected Packages ({len(pkg_map)}):{C_RESET}")
    if not pkg_map:
        print(f"{C_DIM}  (None configured yet. Use Option 3 or 5){C_RESET}")
    else:
        for i, (p, info) in enumerate(sorted(pkg_map.items()), 1):
            ck = read_cookie_from_package(p)
            ck_stat = f"{C_GREEN}Cookie OK{C_RESET}" if ck else f"{C_RED}No Cookie{C_RESET}"
            ed = info.get("edition") or ("VNG" if is_vng_package(p) else "QT")
            ed_tag = f"{C_YELLOW}[VNG]{C_RESET}" if ed == "VNG" else f"{C_CYAN}[QT]{C_RESET}"
            print(f"  {C_PURPLE}[{i}]{C_RESET} {ed_tag} {C_CYAN}{p}{C_RESET} | User: {C_GREEN}{info.get('username','Unknown')}{C_RESET} | {C_WHITE}{info.get('label','Pet Sim 99')}{C_RESET} | {ck_stat}")
    input("\nPress Enter to return...")


def option_auto_select_all(cfg):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages(force=True)
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return {}

    qt_pkgs = [p for p in pkgs if not is_vng_package(p)]
    vng_pkgs = [p for p in pkgs if is_vng_package(p)]
    default_pid = cfg.get("default_place_id", PS99_PLACE_ID)

    print(f"\n{C_CYAN}Detected: {len(qt_pkgs)} QT (Global) tab(s) | {len(vng_pkgs)} VNG tab(s){C_RESET}")
    raw_qt = input(f"{C_WHITE}Enter VIP/Server Link or Place ID for QT/ALL [Enter = Pet Sim 99 ({default_pid})]: {C_RESET}").strip()

    raw_vng = raw_qt
    if vng_pkgs:
        vng_in = input(f"{C_WHITE}Enter separate VIP/Server Link for VNG ({len(vng_pkgs)} tab) [Enter = use same link above]: {C_RESET}").strip()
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
            "package": p, "edition": "VNG" if vng else "QT", "username": uname, "user_id": uid,
            "place_id": vng_place if vng else qt_place,
            "launch_uri": vng_uri if vng else qt_uri,
            "label": vng_label if vng else qt_label,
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
    pkg_map, _, _ = sync_package_map(cfg, pkg_map, allow_auto_add=True, force_scan=True)
    pkgs = sorted(pkg_map.keys()) if pkg_map else get_installed_roblox_packages(force=True)
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return

    if cfg.get("svip_os_tuning", True):
        optimize_redfinger_svip_packages(pkgs)
    if cfg.get("auto_deploy_lua", True):
        d_cnt, rep, ok = verify_and_repair_autoexecute(pkgs, force_rewrite=True, cfg=cfg)
        print(f"{C_CYAN}[Autoexec] Imported {rep + ok} Lua file(s) into {d_cnt} folder(s).{C_RESET}")

    delay = max(5, int(cfg.get("stagger_delay_sec", 35)))
    default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
    print(f"\n{C_CYAN}Opening {len(pkgs)} tab(s) with {delay}s stagger delay...{C_RESET}")
    for i, p in enumerate(pkgs, 1):
        relieve_system_memory(deep=False)
        uri = pkg_map.get(p, {}).get("launch_uri", f"roblox://placeId={default_pid}")
        print(f"  [{i}/{len(pkgs)}] Opening {C_GREEN}{p}{C_RESET} -> {uri}")
        ok = launch_roblox_package(p, uri, bypass=False, change_face_id=cfg.get("change_acc_face_id", False), noka_auth_wait=float(cfg.get("noka_auth_wait_sec", 4)))
        if not ok:
            print(f"  {C_RED}[!] {p} failed to open - skipping without delay.{C_RESET}")
            continue
        shield_running_roblox_pids(get_running_pids(pkgs), force=True)
        if i < len(pkgs):
            time.sleep(delay)
    print(f"{C_GREEN}[✓] All Roblox tabs opened.{C_RESET}")
    input("Press Enter to return...")


def option_login_cookie(cfg):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages(force=True)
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
    pkgs = get_installed_roblox_packages(force=True)
    for i, p in enumerate(pkgs, 1):
        print(f"  {C_PURPLE}[{i}]{C_RESET} {p}")
    sel = input(f"\n{C_WHITE}Select package numbers to logout (e.g. 1,2 or 'all'): {C_RESET}").strip().lower()
    targets = pkgs if sel == "all" else [
        pkgs[int(x) - 1] for x in sel.split(",") if x.strip().isdigit() and 1 <= int(x.strip()) <= len(pkgs)
    ]
    for p in targets:
        force_stop_package(p)
        for rel in ("app_webview/Default/Cookies", "app_webview/Default/Cookies-journal", "app_webview/Default/Local Storage"):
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
    pkgs = get_installed_roblox_packages(force=True)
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
        if x.strip().isdigit() and 1 <= int(x.strip()) <= len(pkgs) and pkgs[int(x) - 1] != src_pkg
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
    pkgs = get_installed_roblox_packages(force=True)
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
    _, cur_id = get_device_hw_info(force=True)
    print(f"\n{C_CYAN}Current Android ID: {C_WHITE}{cur_id}{C_RESET}")
    val = input(f"{C_WHITE}Enter new 16-char hex Android ID [Enter = Generate Random]: {C_RESET}").strip()
    if not val:
        val = "".join(random.choices("0123456789abcdef", k=16))
    rc, _, err = run_cmd(["settings", "put", "secure", "android_id", val], timeout=5)
    _invalidate_aid_cache()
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
            ureq, _, has_ssl = _get_urllib()
            if has_ssl:
                ureq.urlretrieve(choice, dest)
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
        print(f"\n{C_YELLOW}⚙ Configuration ({APP_VERSION}){C_RESET}")
        items = [
            ("default_place_id", "Default Place ID (Pet Sim 99)", str),
            ("svip_os_tuning", "SVIP OS Anti-Freezer & Doze Whitelist", bool),
            ("deploy_leaderboard_hud", "Deploy PS99 Leaderboard HUD (OFF=save RAM)", bool),
            ("deploy_tab_overlay", "Deploy Tab Name Overlay (OFF=save RAM)", bool),
            ("ram_trim_threshold", "RAM gentle trim-memory threshold (%)", float),
            ("ram_pause_threshold", "RAM pause NEW launch threshold (%)", float),
            ("ram_kill_threshold", "RAM deep cache-relief threshold (%)", float),
            ("loop_interval_sec", "Monitor loop interval (sec)", int),
            ("sync_interval_sec", "Auto-rescan packages interval (sec)", int),
            ("autoexec_audit_sec", "Autoexec verify interval (sec)", int),
            ("stagger_delay_sec", "Stagger delay between tabs (sec)", int),
            ("boot_settle_sec", "10-Tab boot settle wait per tab (sec)", int),
            ("boot_grace_sec", "Boot grace before freeze check (sec)", int),
            ("check_ui_time", "Check UI time (sec)", int),
            ("noka_auth_wait_sec", "Noka HWID auth wait before deep-link (sec)", int),
            ("crash_cooldown_sec", "Post-crash cooldown (sec)", int),
            ("auto_clear_cache_on_crash", "Clear shader/WebView/logs on crash", bool),
            ("auto_sync_packages", "Auto-sync installed/deleted packages", bool),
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
        for idx, (k, label, _) in enumerate(items, 1):
            print(f"  {C_PURPLE}[{idx:2d}]{C_RESET} {label:<44}: {C_CYAN}{cfg.get(k)}{C_RESET}")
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
            new_url = input(f"{C_WHITE}Dan link tin nhan Discord [Enter = {DEFAULT_DISCORD_HWID_URL}]: {C_RESET}").strip()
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
            if cfg.get("svip_os_tuning", True) and initial_pkgs:
                optimize_redfinger_svip_packages(initial_pkgs)
        if cfg.get("auto_deploy_lua", True):
            verify_and_repair_autoexecute(initial_pkgs, force_rewrite=False, cfg=cfg)
        gc.collect()
    except Exception:
        pass


def main():
    install_tty_guard()
    ensure_system_path()
    ensure_dirs()
    sys.stdout.write(f"{C_CYAN}[*] Loading XUANTAM REJOIN {APP_VERSION}...{C_RESET}\n")
    sys.stdout.flush()

    if not is_root():
        print(f"{C_YELLOW}[!] Warning: Running without root (su). Please launch with 'su -c' for full SVIP optimization.{C_RESET}")
        time.sleep(0.6)

    cfg = load_json(CONFIG_PATH, DEFAULT_CONFIG)
    atomic_write_json(CONFIG_PATH, cfg)
    pkg_map = load_json(PACKAGES_PATH, {})

    threading.Thread(
        target=_background_boot_tasks,
        args=(cfg, list(pkg_map.keys())),
        daemon=True,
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
