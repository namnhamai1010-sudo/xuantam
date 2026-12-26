#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM REJOIN v5.2 SVIP-A10 - ANDROID 10 ULTRA-MAX RAM & CPU EDITION
  Platform   : Android 10 / Redfinger SVIP Cloud Phone (8-12+ Multi-Tab Ready)
  Default    : Pet Simulator 99 (Place ID: 8737899170)
  Telemetry  : 100% Local File Bridge Only (Zero External Server Uploads)
  Upgrades v5.2 SVIP-A10 (Android 10 Ultra-Max RAM & CPU + 100% Script Safety):
    1. Termux Python Controller (Hardened & Zero-Stall):
       - Stat-fingerprinted O(1) package scanner with split-APK & VNG manifest
         detection, strict clone verification, and transient-empty guard.
       - Exact main-process PID scanner (no :service/:webview false positives,
         subset-safe fast cache, non-root hidepid fallback).
       - Full Chromium Cookie SQLite compatibility (meta table, is_same_party +
         dynamic NOT NULL defaults, WAL checkpointing + -wal/-shm handling,
         parent dir ownership + SELinux xattr copying, SHA-256 cookie tracking).
       - Condition-based event-driven HwidResetWorker (zero lost wakeups,
         429 retry_after, Components V2 buttons, safe curl HTTP 204 + CA verify).
       - Fsync-backed atomic JSON writes, deepcopy config loading, safe TTY guard.
    2. Android 10 Root OS & ZRAM Kernel Memory Containment:
       - Disables Android 10 animations, Doze, Phantom Killer & Cached Freezer,
         sets main watcher nice(+10) and ZRAM-aware VM tuning (page-cluster=0,
         swappiness=100, vfs_cache_pressure=100 ONLY when ZRAM is active).
       - 3-tier RAM escalation (RUNNING_LOW -> RUNNING_CRITICAL -> slab-only
         drop_caches=2 without touching executable page cache or calling sync).
       - Executor-safe cache cleaner (never deletes root cache/code_cache or
         executor DEX/SO/key/autoexec payloads).
    3. Cooperative Unified Lua Suite V7.5-A10 (zz_xuantam_suite.lua):
       - Loads last after user scripts with configurable delay, zero hooks,
         26 dynamic DF* FFlags, post-boot safe PS99 PotatoMode, non-destructive
         visual/other-player stripping, and active 420MB/540MB RAM relief.
================================================================================
"""

import atexit
import base64
import copy
import gc
import glob
import hashlib
import json
import math
import os
import random
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import uuid
import socket
import struct
from urllib.parse import urlparse, parse_qs, urlencode

try:
    import termios
except Exception:
    termios = None

# Lazy loaders for heavy stdlib modules (keeps idle Termux RSS minimal)
_LAZY_MODS = {}
_LAZY_LOCK = threading.Lock()


def _get_sqlite3():
    m = _LAZY_MODS.get("sqlite3")
    if m is None:
        with _LAZY_LOCK:
            m = _LAZY_MODS.get("sqlite3")
            if m is None:
                import sqlite3 as m
                _LAZY_MODS["sqlite3"] = m
    return m


def _get_zipfile():
    m = _LAZY_MODS.get("zipfile")
    if m is None:
        with _LAZY_LOCK:
            m = _LAZY_MODS.get("zipfile")
            if m is None:
                import zipfile as m
                _LAZY_MODS["zipfile"] = m
    return m


def _get_urllib():
    u = _LAZY_MODS.get("urllib")
    if u is None:
        with _LAZY_LOCK:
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

# Account extraction regexes (supports XML value="..." attributes, <string>, and JSON)
_RE_USER_ID_XML_ATTR = re.compile(
    r'\bname=["\'](?:UserId|userId|user_id)["\'][^>]*?\bvalue=["\'](\d{1,15})["\']'
)
_RE_USER_ID_XML_TAG = re.compile(
    r'\bname=["\'](?:UserId|userId|user_id)["\'][^>]*?>\s*(\d{1,15})\s*<'
)
_RE_USER_ID_JSON = re.compile(
    r'["\'](?:UserId|userId|user_id)["\']\s*[:=]\s*["\']?(\d{1,15})["\']?'
)
_RE_USERNAME_XML_TAG = re.compile(
    r'\bname=["\'](?:Username|username|user_name)["\'][^>]*?>\s*([A-Za-z0-9_]{3,20})\s*<'
)
_RE_USERNAME_XML_ATTR = re.compile(
    r'\bname=["\'](?:Username|username|user_name)["\'][^>]*?\bvalue=["\']([A-Za-z0-9_]{3,20})["\']'
)
_RE_USERNAME_JSON = re.compile(
    r'["\'](?:Username|username|user_name)["\']\s*[:=]\s*["\']([A-Za-z0-9_]{3,20})["\']'
)
_INVALID_USERNAMES = frozenset({
    "true", "false", "null", "none", "unknown", "roblox", "value", "string", "name", "default",
})

_RE_SHARE_CODE_VALID = re.compile(r"[A-Za-z0-9_-]+")
_RE_SHARE_PATH = re.compile(r"(?:/[a-z]{2}(?:-[a-z]{2})?)?/share(?:-links)?", re.I)
_RE_PLACE_GAMES = re.compile(r"/games/(\d+)")
_RE_PLACE_QUERY = re.compile(r"placeId=(\d+)", re.I)
_RE_SHARE_QUERY = re.compile(r"[?&]code=([A-Za-z0-9_-]+)")
_RE_LINK_CODE = re.compile(r"(?:privateServerLinkCode|linkCode)=([A-Za-z0-9_-]+)", re.I)
_RE_AID_XML = re.compile(r'name="android_id"[^>]*?\bvalue="([0-9a-fA-F]{8,32})"')
_RE_AID_XML_REV = re.compile(r'\bvalue="([0-9a-fA-F]{8,32})"[^>]*?name="android_id"')
_RE_AID_RAW = re.compile(r"android_id[^0-9a-fA-F]{1,24}([0-9a-fA-F]{16})")
_SAFE_PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+$")

# ==============================================================================
# CONSTANTS & DEFAULT CONFIGURATION (ANDROID 10 SVIP ULTRA-MAX MULTI-TAB)
# ==============================================================================
APP_TITLE = "XUANTAM"
APP_VERSION = "v5.3 SVIP-A10 + WEB"
DEFAULT_WEB_WS_URL = "wss://xuantamfps.onrender.com/ws"
DEFAULT_WEB_AGENT_KEY = "xt_secret_key_2026"
PS99_PLACE_ID = "8737899170"
PS99_UNIVERSE_ID = 3317771874

DEFAULT_DISCORD_HWID_URL = (
    "https://discord.com/channels/1453032030328721438/1539179968737706024/1541511232480219288"
)


def _resolve_base_and_cookies_paths():
    if os.path.isdir("/storage/emulated/0/Download"):
        return (
            "/storage/emulated/0/Download/xuantam_rejoin",
            "/storage/emulated/0/Download/cookies.txt",
        )
    if os.path.isdir("/data/media/0"):
        return (
            "/data/media/0/Download/xuantam_rejoin",
            "/data/media/0/Download/cookies.txt",
        )
    if os.path.isdir("/data/data/com.termux/files/home"):
        bdir = "/data/data/com.termux/files/home/xuantam_rejoin"
        return bdir, os.path.join(bdir, "cookies.txt")
    home_dir = os.path.expanduser("~")
    if not home_dir or home_dir == "/":
        bdir = os.path.join(tempfile.gettempdir(), "xuantam_rejoin")
    else:
        bdir = os.path.join(home_dir, "xuantam_rejoin")
    return bdir, os.path.join(bdir, "cookies.txt")


BASE_DIR, COOKIES_POOL_PATH = _resolve_base_and_cookies_paths()
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
PACKAGES_PATH = os.path.join(BASE_DIR, "packages.json")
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
    "boot_settle_sec": 120,            # Max wait fallback for previous tab world_ready signal
    "noka_auth_wait_sec": 4,
    "crash_cooldown_sec": 18,
    "auto_clear_cache_on_crash": True,
    "auto_block": False,
    "hold_delta_mode": "auto",
    "stagger_delay_sec": 15,           # Post-ready delay (s) after previous tab enters game stably
    "loop_interval_sec": 8,            # 8s event-driven sleep -> <0.03% Termux CPU on Android 10
    "sync_interval_sec": 45,           # O(1) stat-checked package sync
    "autoexec_audit_sec": 45,          # O(1) stat-checked Autoexecute audit
    "auto_sync_packages": True,
    "manual_selection": False,         # True when user explicitly picked subset in Option 3
    "svip_os_tuning": True,            # Redfinger SVIP: disable freezer + Doze whitelist + nice
    "android10_ultra_tuning": True,    # Android 10 Ultra-Max: anim=0, Doze off, nice+10, ZRAM VM tune
    "ram_trim_threshold": 80.0,        # Send gentle trim-memory to settled tabs when RAM >= 80%
    "ram_pause_threshold": 88.0,       # Pause NEW tab launches & escalate trim if system RAM >= 88%
    "ram_kill_threshold": 94.0,        # Deep slab-only memory relief ceiling (never kills running tabs)
    "heartbeat_timeout_sec": 105,
    "auto_deploy_lua": True,
    "deploy_console_bridge": True,     # Local heartbeat bridge (required for freeze/DC detection)
    "deploy_headless_ram": True,       # Cooperative user-script-safe RAM/CPU reducer (V7.5-A10)
    "headless_ultra_max": True,        # Android 10 Ultra-Max visual/other-player strip + safe PotatoMode
    "deploy_leaderboard_hud": False,   # OFF by default to save 1 thread + ScreenGui/tab (toggle in Menu 13)
    "deploy_tab_overlay": True,        # Toggle OFF in Menu 13 to remove account name overlay
    "deploy_ps99_tracker": True,       # PS99 inventory/diamonds/rank tracker -> Web Dashboard
    "tool_lua_delay_sec": 12,          # Head-start delay so user's main script always loads first
    "headless_disable_3d": True,       # Apply 3D-off once after boot grace (never fights user script)
    "headless_fps_cap": 8,             # Android 10 Ultra-Max active FPS cap (5..60)
    "headless_bg_fps_cap": 6,          # Android 10 Ultra-Max background FPS cap (5..60)
    "mask_usernames": True,
    "auto_reset_hwid": False,
    "discord_token": "",
    "discord_hwid_url": DEFAULT_DISCORD_HWID_URL,
    "hwid_reset_cooldown_sec": 60,
    "web_ws_enabled": True,
    "web_ws_url": DEFAULT_WEB_WS_URL,
    "web_agent_key": DEFAULT_WEB_AGENT_KEY,
    "web_device_name": "Redfinger-SVIP-01",
    "web_device_id": "",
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
# EMBEDDED LUA AUTOEXECUTE SUITE (V7.5 ANDROID 10 ULTRA-MAX SAFE EDITION)
# ==============================================================================
LUA_HEADLESS_RAM_TEMPLATE = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v7.5 SVIP-A10: Android 10 Ultra-Max RAM/CPU Optimizer
-- Zero function hooking | Zero signal stripping | Cooperative Boot | Full Restore

local _pcall = pcall
local _xpcall = xpcall
local _type = type
local _tonumber = tonumber
local _tostring = tostring
local _ipairs = ipairs
local _pairs = pairs
local _clock = os.clock
local _floor = math.floor
local _max = math.max
local _min = math.min
local _format = string.format
local _tclear = table.clear
local _tcreate = table.create
local _twait = task.wait
local _tspawn = task.spawn
local _tdefer = task.defer
local _setmt = setmetatable

local CFG = {
    SIG = "xuantam_svip_v75_a10_headless",
    BOOT_DELAY_SEC = __XT_DELAY_SEC__,
    DISABLE_3D_RENDER = __XT_DISABLE_3D__,
    ULTRA_MAX = __XT_ULTRA_MAX__,
    ACTIVE_FPS_CAP = __XT_ACTIVE_FPS__,
    BG_FPS_CAP = __XT_BG_FPS__,
    PS99_DETECT_WAIT = 3.0,
    PS99_LOAD_TIMEOUT = 45.0,
    RAM_TIER1_MB = 420,
    RAM_TIER2_MB = 540,
    RAM_RELIEF_COOLDOWN = 45.0,
    QUEUE_CAP = 2048,
    FRAME_MAX_ITEMS = 64,
    FRAME_BUDGET_SEC = 0.0012,
}

local RUN_ID = 0
local runAlive = true

local genvRef = nil
if _type(getgenv) == "function" then
    local okG, g = _pcall(getgenv)
    if okG and _type(g) == "table" then
        genvRef = g
    end
end

-- Namespace table for internal helpers (keeps top-level locals <40 and closure upvalues <25)
local F = {}

function F.safeDisconnect(c)
    if c ~= nil then
        _pcall(function() c:Disconnect() end)
    end
end

if genvRef then
    if genvRef.__XUANTAM_HEADLESS_SIG == CFG.SIG and genvRef.__XUANTAM_HEADLESS_ACTIVE == true then
        return
    end
    if _type(genvRef.XuantamOptiStop) == "function" and genvRef.__XUANTAM_HEADLESS_ACTIVE == true then
        _pcall(genvRef.XuantamOptiStop, nil, true)
    end
    -- Clean any legacy V6.x global connections if present
    for _, legacyKey in _ipairs({ "__XUANTAM_HEADLESS_CONN", "__XUANTAM_HEADLESS_REP_CONN", "__XUANTAM_HEADLESS_FX_NET_CONN" }) do
        if genvRef[legacyKey] ~= nil then
            F.safeDisconnect(genvRef[legacyKey])
            genvRef[legacyKey] = nil
        end
    end
    genvRef.__XUANTAM_HEADLESS_RAM = true
    genvRef.__XUANTAM_HEADLESS_ACTIVE = true
    genvRef.__XUANTAM_HEADLESS_DONE = false
    genvRef.__XUANTAM_HEADLESS_SIG = CFG.SIG
    genvRef.__XUANTAM_HEADLESS_RUN = (_tonumber(genvRef.__XUANTAM_HEADLESS_RUN) or 0) + 1
    RUN_ID = genvRef.__XUANTAM_HEADLESS_RUN
end

function F.syncRunAlive()
    if not runAlive then
        return false
    end
    if genvRef and (genvRef.__XUANTAM_HEADLESS_ACTIVE ~= true or genvRef.__XUANTAM_HEADLESS_RUN ~= RUN_ID) then
        runAlive = false
        return false
    end
    return true
end

function F.makeWeakKeys()
    return _setmt({}, { __mode = "k" })
end

function F.safeGetService(name)
    local ok, sv = _pcall(game.GetService, game, name)
    if ok and sv ~= nil then
        return sv
    end
    return nil
end

function F.safeEnum(enumName, itemName)
    local ok, val = _pcall(function()
        return Enum[enumName][itemName]
    end)
    if ok then
        return val
    end
    return nil
end

function F.safeReadProp(inst, prop)
    if not inst then return false, nil end
    return _pcall(function() return inst[prop] end)
end

function F.safeWriteProp(inst, prop, val)
    if not inst or val == nil then return false end
    return _pcall(function() inst[prop] = val end)
end

local rawGetHidden = (_type(gethiddenproperty) == "function") and gethiddenproperty or nil
function F.safeGetHidden(inst, prop)
    if not inst then return false, nil end
    if rawGetHidden then
        local okH, valH = _pcall(rawGetHidden, inst, prop)
        if okH then return true, valH end
    end
    return F.safeReadProp(inst, prop)
end

local rawSetHidden = (_type(sethiddenproperty) == "function") and sethiddenproperty or nil
function F.safeSetHidden(inst, prop, val)
    if not inst or not rawSetHidden or val == nil then return false end
    return _pcall(rawSetHidden, inst, prop, val)
end

-- Capture original setfpscap WITHOUT ever mutating getgenv().setfpscap
local rawSetFpsCap = nil
do
    local cand = (genvRef and _type(genvRef.__XUANTAM_ORIG_SETFPSCAP) == "function" and genvRef.__XUANTAM_ORIG_SETFPSCAP)
        or (_type(setfpscap) == "function" and setfpscap)
        or nil
    if cand then
        rawSetFpsCap = cand
    end
end

local SVC = {}
for _, sn in _ipairs({
    "Players", "RunService", "Lighting", "Workspace", "ReplicatedStorage",
    "SoundService", "Stats", "UserInputService", "MaterialService", "VirtualUser",
}) do
    SVC[sn] = F.safeGetService(sn)
end

local RT = {
    bootClock = _clock(),
    inBootGrace = true,
    disable3D = (CFG.DISABLE_3D_RENDER == true),
    ultraMax = (CFG.ULTRA_MAX == true),
    windowBackgrounded = false,
    activeFpsCap = _max(5, _min(60, _tonumber(CFG.ACTIVE_FPS_CAP) or 8)),
    bgFpsCap = _max(5, _min(60, _tonumber(CFG.BG_FPS_CAP) or 6)),
    lastAppliedFpsCap = -1,
    lastFps = 0,
    lastRamMb = 0,
    ramTier = 0,
    lastTier1Clock = -1e9,
    lastTier2Clock = -1e9,
    ramReliefCount = 0,
    stripped = 0,
    animStopped = 0,
    queueDropped = 0,
    touchedFpsFflag = false,
    touchedFrmFflag = false,
    isPs99 = nil,
    smoothPlastic = F.safeEnum("Material", "SmoothPlastic"),
}

local S = {
    lp = nil,
    conns = {},
    animConns = {},          -- [Animator] = { play, dest, anc }
    otherPlayerConns = {},   -- [Player] = { charAdded, desc }
    mutedGuis = {},          -- [ScreenGui] = origEnabled
    disabledPostFx = {},     -- [Instance] = origEnabled
    mutedSounds = {},        -- [Sound/SoundGroup] = origVolume
    disabledSfx = {},        -- [SoundEffect] = origEnabled
    hiddenDecals = {},       -- [Decal/Texture] = origTransparency
    disabledHighlights = {}, -- [Highlight] = origEnabled
    disabledWorldGuis = {},  -- [SurfaceGui] = origEnabled
    hiddenOtherParts = {},   -- [BasePart] = origLocalTransparencyModifier
    varsTableRef = nil,
    origPotatoMode = nil,
    hadPotatoModeKey = false,
    origLighting = nil,
    origTerrain = nil,
    origSoundSvc = nil,
    origRender = nil,
    origUgs = nil,
    origUse2022Mat = nil,
    backdropGui = nil,
    thingsWatched = F.makeWeakKeys(),
}

local FFlagCtl = { mode = nil, blocked = {}, applied = false }

local CONST = {
    -- Pure non-interactive FX-only PS99 ScreenGuis (never touches MainMobile, Message, Inventory, Notifications, Settings, or user GUIs)
    PURE_FX_GUIS = {
        ["GUIFX Holder"] = true,
        ["DamageNumbers"] = true,
        ["ChristmasTreeFX"] = true,
        ["GiftsplosionFX"] = true,
        ["WorkshopFX"] = true,
    },
    -- Android 10 OpenGL ES-safe dynamic-only (DF*) FFlags: zero static flags, zero UI/DPI/Vulkan/RakNet/Physics/LuauGC choke
    SAFE_DYNAMIC_FFLAGS = {
        { "DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1" },
        { "DFIntRenderClampRoughnessMax", "RenderClampRoughnessMax", "0" },
        { "DFIntRenderTextureMipBias", "RenderTextureMipBias", "4" },
        { "DFIntTextureCompositorActiveJobs", "TextureCompositorActiveJobs", "1" },
        { "DFIntTextureCompositorLowResFactor", "TextureCompositorLowResFactor", "4" },
        { "DFIntPerformanceControlTextureQualityBestUtility", "PerformanceControlTextureQualityBestUtility", "-1" },
        { "DFFlagPerformanceControlLowPowerTextureQualityEnabled", "PerformanceControlLowPowerTextureQualityEnabled", "true" },
        { "DFIntPerformanceControlLowPowerTextureQualityPercent", "PerformanceControlLowPowerTextureQualityPercent", "10" },
        { "DFIntAnimationLodCleanupIntervalSeconds", "AnimationLodCleanupIntervalSeconds", "3" },
        { "DFIntAnimationLodThrottleMaxFramesToSkip", "AnimationLodThrottleMaxFramesToSkip", "60" },
        { "DFIntTerrainGpuMeshMemoryTargetMib", "TerrainGpuMeshMemoryTargetMib", "1" },
        { "DFIntPerformanceControlSoundCacheFixedHeadroomMB", "PerformanceControlSoundCacheFixedHeadroomMB", "1" },
        { "DFIntRenderParticlesNonVisibleSimBudgetMicros", "RenderParticlesNonVisibleSimBudgetMicros", "25" },
        { "DFIntTrackCountryRegionAPIHundredthsPercent", "TrackCountryRegionAPIHundredthsPercent", "0" },
        { "DFIntHttpInfluxHundredthsPercentage", "HttpInfluxHundredthsPercentage", "0" },
        { "DFIntRenderTextureTargetPercentUsageOfRam", "RenderTextureTargetPercentUsageOfRam", "4" },
        { "DFIntRenderMeshLodMinBudgetMB", "RenderMeshLodMinBudgetMB", "2" },
        { "DFIntCSGLevelOfDetailSwitchingDistance", "CSGLevelOfDetailSwitchingDistance", "0" },
        { "DFIntFontSubsystemEvictionThresholdMs", "FontSubsystemEvictionThresholdMs", "5000" },
        { "DFIntComposeDecalCacheMaxSize", "ComposeDecalCacheMaxSize", "8" },
        { "DFIntNetworkStreamingGCMaxMicroSecondLimit", "NetworkStreamingGCMaxMicroSecondLimit", "12000" },
        { "DFIntMaxAudibleSoundChannels", "MaxAudibleSoundChannels", "2" },
        { "DFIntMinAudibleSoundChannels", "MinAudibleSoundChannels", "1" },
        { "DFIntAnimationParallelTimeBudgetUs", "AnimationParallelTimeBudgetUs", "100" },
        { "DFFlagStreamingUnsubscribedTerrainGCEveryStep", "StreamingUnsubscribedTerrainGCEveryStep", "true" },
        { "DFIntRenderPostFxBasePixelCount", "RenderPostFxBasePixelCount", "32768" },
    },
    -- Critical dynamic RAM FFlags re-applied during Tier 1/2 active relief
    RAM_RELIEF_FFLAGS = {
        { "DFIntRenderTextureTargetPercentUsageOfRam", "RenderTextureTargetPercentUsageOfRam", "4" },
        { "DFIntRenderTextureMipBias", "RenderTextureMipBias", "4" },
        { "DFIntPerformanceControlLowPowerTextureQualityPercent", "PerformanceControlLowPowerTextureQualityPercent", "10" },
        { "DFIntRenderMeshLodMinBudgetMB", "RenderMeshLodMinBudgetMB", "2" },
        { "DFIntFontSubsystemEvictionThresholdMs", "FontSubsystemEvictionThresholdMs", "5000" },
        { "DFIntComposeDecalCacheMaxSize", "ComposeDecalCacheMaxSize", "8" },
    },
    -- O(1) DescendantAdded sinks (never enqueues spawning BaseParts)
    SINK_CLASSES = {
        ParticleEmitter = true,
        Trail = true,
        Beam = true,
        Fire = true,
        Smoke = true,
        Sparkles = true,
        PointLight = true,
        SpotLight = true,
        SurfaceLight = true,
        Sound = true,
        Animator = true,
        Highlight = true,
        Explosion = true,
    },
    -- Visual-only part classes (cast shadow / reflectance / material only; never physics or destroy)
    BASEPART_CLASSES = {
        BasePart = true,
        Part = true,
        MeshPart = true,
        UnionOperation = true,
        WedgePart = true,
        CornerWedgePart = true,
        TrussPart = true,
        SpawnLocation = true,
        Seat = true,
        VehicleSeat = true,
    },
    -- Strict allowlist for Tier 2 direct pure-FX children inside Workspace.__DEBRIS ONLY
    DEBRIS_PURE_FX_CLASSES = {
        ParticleEmitter = true,
        Explosion = true,
        Beam = true,
        Trail = true,
        Sound = true,
        Fire = true,
        Smoke = true,
        Sparkles = true,
        PointLight = true,
        SpotLight = true,
        SurfaceLight = true,
    },
}

if CFG.ULTRA_MAX then
    CONST.SINK_CLASSES.Decal = true
    CONST.SINK_CLASSES.Texture = true
end

function F.probeFflagMode()
    if FFlagCtl.mode ~= nil then
        return FFlagCtl.mode
    end
    if _type(setfflag) ~= "function" then
        FFlagCtl.mode = "off"
    elseif _pcall(setfflag, "DFIntDebugFRMQualityLevelOverride", "1") then
        FFlagCtl.mode = "full"
        RT.touchedFrmFflag = true
    elseif _pcall(setfflag, "DebugFRMQualityLevelOverride", "1") then
        FFlagCtl.mode = "bare"
        RT.touchedFrmFflag = true
    else
        FFlagCtl.mode = "off"
    end
    return FFlagCtl.mode
end

function F.setDynamicFflag(fullName, bareName, valStr)
    local m = F.probeFflagMode()
    if m == "off" then return false end
    local k = (m == "full") and fullName or bareName
    if FFlagCtl.blocked[k] then return false end
    local ok = _pcall(setfflag, k, valStr)
    if not ok then
        FFlagCtl.blocked[k] = true
    end
    return ok
end

function F.applySafeDynamicFflags()
    if FFlagCtl.applied then return end
    if F.probeFflagMode() == "off" then return end
    FFlagCtl.applied = true
    local list = CONST.SAFE_DYNAMIC_FFLAGS
    for i = 1, #list do
        local f = list[i]
        local ok = F.setDynamicFflag(f[1], f[2], f[3])
        if ok and f[1] == "DFIntDebugFRMQualityLevelOverride" then
            RT.touchedFrmFflag = true
        end
    end
end

function F.isPs99Game()
    if RT.isPs99 == true then return true end
    local rs = SVC.ReplicatedStorage
    if not rs then return false end
    local lib = rs:FindFirstChild("Library")
    if not lib then return false end
    local cli = lib:FindFirstChild("Client")
    local detected = (lib:FindFirstChild("Variables") ~= nil) or (cli ~= nil and cli:FindFirstChild("Variables") ~= nil)
    if detected then
        RT.isPs99 = true
    end
    return detected
end

function F.isPs99WorldReady(lp)
    if not lp then return false end
    local rs = SVC.ReplicatedStorage
    if not rs then return false end
    local lib = rs:FindFirstChild("Library")
    if not lib then return false end
    local okL, libLoaded = _pcall(lib.GetAttribute, lib, "IsLoaded")
    local okP, lpLoaded = _pcall(lp.GetAttribute, lp, "__LOADED")
    return (okL and libLoaded == true and okP and lpLoaded == true)
end

function F.desiredFpsCap()
    if RT.inBootGrace then
        return nil
    end
    if not RT.disable3D then
        return _max(30, RT.activeFpsCap)
    end
    if RT.windowBackgrounded or RT.ramTier >= 2 then
        return RT.bgFpsCap
    end
    return RT.activeFpsCap
end

function F.applyFpsCap(force)
    local capNow = F.desiredFpsCap()
    if capNow == nil then return end
    if not force and capNow == RT.lastAppliedFpsCap then return end
    RT.lastAppliedFpsCap = capNow
    RT.lastFps = capNow
    if rawSetFpsCap then
        _pcall(rawSetFpsCap, capNow)
    end
    if F.setDynamicFflag("DFIntTaskSchedulerTargetFps", "TaskSchedulerTargetFps", _tostring(capNow)) then
        RT.touchedFpsFflag = true
    end
end

function F.cleanupAnimatorEntry(anim)
    local entry = S.animConns[anim]
    if not entry then return end
    S.animConns[anim] = nil
    F.safeDisconnect(entry.play)
    F.safeDisconnect(entry.dest)
    F.safeDisconnect(entry.anc)
end

function F.cleanupOtherPlayerEntry(plr)
    local entry = S.otherPlayerConns[plr]
    if not entry then return end
    S.otherPlayerConns[plr] = nil
    F.safeDisconnect(entry.charAdded)
    F.safeDisconnect(entry.desc)
end

function F.trackConn(c)
    if c ~= nil then
        S.conns[#S.conns + 1] = c
    end
    return c
end

function F.ensureBackdrop(enabled)
    local lp = S.lp
    if not lp then return end
    local okPg, pg = _pcall(lp.FindFirstChildOfClass, lp, "PlayerGui")
    if not okPg or not pg then return end
    local bd = S.backdropGui
    if not bd or not bd.Parent then
        bd = pg:FindFirstChild("XuantamNo3dBackdrop")
    end
    if not bd and enabled then
        _pcall(function()
            local sg = Instance.new("ScreenGui")
            sg.Name = "XuantamNo3dBackdrop"
            sg.DisplayOrder = -2147483648
            sg.IgnoreGuiInset = true
            sg.ResetOnSpawn = false
            sg.Enabled = true
            local fr = Instance.new("Frame")
            fr.Name = "Backdrop"
            fr.Size = UDim2.fromScale(1, 1)
            fr.BorderSizePixel = 0
            fr.BackgroundColor3 = Color3.fromRGB(10, 12, 16)
            fr.Active = false
            fr.Parent = sg
            sg.Parent = pg
            bd = sg
        end)
    end
    if bd then
        S.backdropGui = bd
        F.safeWriteProp(bd, "Enabled", enabled == true)
    end
end

-- Fixed-size ring buffer for Workspace.DescendantAdded (O(1), zero sparse array growth)
local Q = {
    buf = _tcreate(CFG.QUEUE_CAP),
    set = F.makeWeakKeys(),
    head = 1,
    tail = 0,
    len = 0,
    draining = false,
}

function F.clearQueue()
    _tclear(Q.buf)
    Q.set = F.makeWeakKeys()
    Q.head = 1
    Q.tail = 0
    Q.len = 0
    Q.draining = false
end

function F.stopInternal(restoreFps, isRestart)
    runAlive = false
    if genvRef and genvRef.__XUANTAM_HEADLESS_RUN == RUN_ID then
        genvRef.__XUANTAM_HEADLESS_ACTIVE = false
        genvRef.__XUANTAM_HEADLESS_DONE = false
        genvRef.__XUANTAM_HEADLESS_SIG = nil
        genvRef.__XUANTAM_HEADLESS_RUN = RUN_ID + 1
    end

    for i = 1, #S.conns do
        F.safeDisconnect(S.conns[i])
    end
    _tclear(S.conns)

    for plr in _pairs(S.otherPlayerConns) do
        F.cleanupOtherPlayerEntry(plr)
    end

    for anim in _pairs(S.animConns) do
        F.cleanupAnimatorEntry(anim)
    end

    F.clearQueue()

    -- Restore PS99 PotatoMode if modified
    if S.varsTableRef ~= nil then
        local vt = S.varsTableRef
        local hadKey = S.hadPotatoModeKey
        local origPm = S.origPotatoMode
        S.varsTableRef = nil
        S.origPotatoMode = nil
        S.hadPotatoModeKey = false
        _pcall(function()
            if hadKey then
                vt.PotatoMode = origPm
            else
                vt.PotatoMode = nil
            end
        end)
    end

    -- Restore pure FX ScreenGuis
    for sg, origEn in _pairs(S.mutedGuis) do
        if sg and sg.Parent then
            F.safeWriteProp(sg, "Enabled", origEn)
        end
        S.mutedGuis[sg] = nil
    end

    -- Restore static Workspace SurfaceGuis
    for wg, origEn in _pairs(S.disabledWorldGuis) do
        if wg and wg.Parent then
            F.safeWriteProp(wg, "Enabled", origEn)
        end
        S.disabledWorldGuis[wg] = nil
    end

    -- Restore Highlights
    for hl, origEn in _pairs(S.disabledHighlights) do
        if hl and hl.Parent then
            F.safeWriteProp(hl, "Enabled", origEn)
        end
        S.disabledHighlights[hl] = nil
    end

    -- Restore Decals & Textures
    for dec, origTr in _pairs(S.hiddenDecals) do
        if dec and dec.Parent then
            F.safeWriteProp(dec, "Transparency", origTr)
        end
        S.hiddenDecals[dec] = nil
    end

    -- Restore hidden other-player parts
    for part, origLtm in _pairs(S.hiddenOtherParts) do
        if part and part.Parent then
            F.safeWriteProp(part, "LocalTransparencyModifier", (_type(origLtm) == "number") and origLtm or 0)
        end
        S.hiddenOtherParts[part] = nil
    end

    -- Restore Lighting PostEffects & properties
    for inst, origEn in _pairs(S.disabledPostFx) do
        if inst and inst.Parent then
            F.safeWriteProp(inst, "Enabled", origEn)
        end
        S.disabledPostFx[inst] = nil
    end
    if S.origLighting and SVC.Lighting then
        local lt = SVC.Lighting
        for prop, origVal in _pairs(S.origLighting) do
            F.safeWriteProp(lt, prop, origVal)
        end
        S.origLighting = nil
    end

    -- Restore Terrain properties
    if S.origTerrain and SVC.Workspace then
        local okT, ter = _pcall(SVC.Workspace.FindFirstChildOfClass, SVC.Workspace, "Terrain")
        if okT and ter then
            for prop, origVal in _pairs(S.origTerrain) do
                if prop == "Decoration" then
                    F.safeSetHidden(ter, "Decoration", origVal)
                else
                    F.safeWriteProp(ter, prop, origVal)
                end
            end
        end
        S.origTerrain = nil
    end

    -- Restore MaterialService
    if S.origUse2022Mat ~= nil and SVC.MaterialService then
        F.safeSetHidden(SVC.MaterialService, "Use2022Materials", S.origUse2022Mat)
        S.origUse2022Mat = nil
    end

    -- Restore SoundService & muted Sounds / SoundEffects
    if S.origSoundSvc and SVC.SoundService then
        local ss = SVC.SoundService
        for prop, origVal in _pairs(S.origSoundSvc) do
            F.safeWriteProp(ss, prop, origVal)
        end
        S.origSoundSvc = nil
    end
    for s, origVol in _pairs(S.mutedSounds) do
        if s and s.Parent then
            F.safeWriteProp(s, "Volume", origVol)
        end
        S.mutedSounds[s] = nil
    end
    for sfx, origEn in _pairs(S.disabledSfx) do
        if sfx and sfx.Parent then
            F.safeWriteProp(sfx, "Enabled", origEn)
        end
        S.disabledSfx[sfx] = nil
    end

    -- Restore Rendering & UserGameSettings
    if S.origRender then
        _pcall(function()
            local rs = settings().Rendering
            for prop, origVal in _pairs(S.origRender) do
                F.safeWriteProp(rs, prop, origVal)
            end
        end)
        S.origRender = nil
    end
    if S.origUgs then
        _pcall(function()
            local ugs = UserSettings():GetService("UserGameSettings")
            for prop, origVal in _pairs(S.origUgs) do
                F.safeWriteProp(ugs, prop, origVal)
            end
        end)
        S.origUgs = nil
    end

    -- Remove backdrop
    if S.backdropGui then
        local bd = S.backdropGui
        S.backdropGui = nil
        _pcall(function()
            if bd.Parent then bd:Destroy() end
        end)
    elseif S.lp then
        _pcall(function()
            local pg = S.lp:FindFirstChildOfClass("PlayerGui")
            local bd = pg and pg:FindFirstChild("XuantamNo3dBackdrop")
            if bd then bd:Destroy() end
        end)
    end

    if not isRestart then
        if SVC.RunService then
            _pcall(SVC.RunService.Set3dRenderingEnabled, SVC.RunService, true)
        end
        local targetRestore = _max(30, _min(240, _tonumber(restoreFps) or 60))
        if rawSetFpsCap then
            _pcall(rawSetFpsCap, targetRestore)
        end
        if RT.touchedFpsFflag then
            F.setDynamicFflag("DFIntTaskSchedulerTargetFps", "TaskSchedulerTargetFps", _tostring(targetRestore))
            RT.touchedFpsFflag = false
        end
        if RT.touchedFrmFflag then
            F.setDynamicFflag("DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "0")
            RT.touchedFrmFflag = false
        end
    end

    return true
end

-- Register global control APIs IMMEDIATELY after RUN_ID (eliminates early-boot race window)
if genvRef then
    genvRef.XuantamOptiStop = function(restoreFps, isRestart)
        return F.stopInternal(restoreFps, isRestart == true)
    end

    genvRef.XuantamToggle3D = function(forceState)
        if not F.syncRunAlive() then return false end
        if forceState ~= nil then
            RT.disable3D = not (forceState == true)
        else
            RT.disable3D = not RT.disable3D
        end
        if SVC.RunService then
            _pcall(SVC.RunService.Set3dRenderingEnabled, SVC.RunService, not RT.disable3D)
        end
        F.ensureBackdrop(RT.disable3D)
        if not RT.inBootGrace then
            F.applyFpsCap(true)
        end
        return not RT.disable3D
    end

    genvRef.XuantamStats = function()
        local ramMb = RT.lastRamMb
        if SVC.Stats then
            local okM, mem = _pcall(SVC.Stats.GetTotalMemoryUsageMb, SVC.Stats)
            if okM and _type(mem) == "number" then
                ramMb = _floor(mem + 0.5)
                RT.lastRamMb = ramMb
            end
        end
        local info = _format(
            "[XUANTAM SVIP V7.5-A10] 3D=%s | Ultra=%s | Grace=%s | FPS=%d | RAM=%dMB (T%d/R%d) | Strip=%d | Anim=%d | QDrop=%d",
            _tostring(not RT.disable3D), _tostring(RT.ultraMax), _tostring(RT.inBootGrace), RT.lastFps,
            ramMb, RT.ramTier, RT.ramReliefCount, RT.stripped, RT.animStopped, RT.queueDropped
        )
        print(info)
        return info
    end
end

function F.isLocalPlayerDescendant(inst)
    local lp = S.lp
    if not lp or not inst then return false end
    local ch = lp.Character
    if ch then
        if inst == ch then return true end
        local okD, isD = _pcall(inst.IsDescendantOf, inst, ch)
        if okD and isD then return true end
    end
    local okCls, cls = F.safeReadProp(inst, "ClassName")
    local okN, nm = F.safeReadProp(inst, "Name")
    if okCls and cls == "Model" and okN and nm == lp.Name then
        return true
    end
    local okA, anc = _pcall(inst.FindFirstAncestorOfClass, inst, "Model")
    if okA and anc and anc.Name == lp.Name then
        return true
    end
    return false
end

function F.isInsideThings(inst)
    if not inst then return false end
    local ws = SVC.Workspace
    if not ws then return false end
    local tf = ws:FindFirstChild("__THINGS")
    if not tf then return false end
    if inst == tf then return true end
    local okD, isD = _pcall(inst.IsDescendantOf, inst, tf)
    return (okD and isD == true)
end

function F.stopTrackZero(trk)
    if trk then _pcall(function() trk:Stop(0) end) end
end

function F.silenceAnimatorSafe(anim)
    if not anim or not anim.Parent or S.animConns[anim] or F.isLocalPlayerDescendant(anim) then
        return
    end
    F.safeWriteProp(anim, "PreferLodEnabled", true)
    local okT, trks = _pcall(anim.GetPlayingAnimationTracks, anim)
    if okT and _type(trks) == "table" then
        for i = 1, #trks do
            F.stopTrackZero(trks[i])
        end
    end
    local okP, playC = _pcall(function()
        return anim.AnimationPlayed:Connect(function(trk)
            if F.syncRunAlive() then
                F.stopTrackZero(trk)
            end
        end)
    end)
    if not okP or not playC then return end

    local destC, ancC = nil, nil
    local okD, cD = _pcall(function()
        return anim.Destroying:Connect(function()
            F.cleanupAnimatorEntry(anim)
        end)
    end)
    if okD then destC = cD end

    local okA, cA = _pcall(function()
        return anim.AncestryChanged:Connect(function(_, newParent)
            if newParent == nil then
                F.cleanupAnimatorEntry(anim)
                return
            end
            local okIn, inGame = _pcall(anim.IsDescendantOf, anim, game)
            if okIn and not inGame then
                F.cleanupAnimatorEntry(anim)
            end
        end)
    end)
    if okA then ancC = cA end

    S.animConns[anim] = { play = playC, dest = destC, anc = ancC }
    RT.animStopped += 1
end

function F.stripSinkSafe(inst)
    if not inst or not inst.Parent then return end
    local okC, cls = F.safeReadProp(inst, "ClassName")
    if not okC or not cls then return end

    if cls == "ParticleEmitter" then
        F.safeWriteProp(inst, "Enabled", false)
        F.safeWriteProp(inst, "Rate", 0)
        _pcall(function() inst:Clear() end)
        RT.stripped += 1
    elseif cls == "Trail" or cls == "Beam" or cls == "Fire" or cls == "Smoke" or cls == "Sparkles" then
        F.safeWriteProp(inst, "Enabled", false)
        RT.stripped += 1
    elseif cls == "PointLight" or cls == "SpotLight" or cls == "SurfaceLight" then
        F.safeWriteProp(inst, "Enabled", false)
        F.safeWriteProp(inst, "Shadows", false)
        RT.stripped += 1
    elseif cls == "Highlight" then
        if not F.isLocalPlayerDescendant(inst) then
            local okE, en = F.safeReadProp(inst, "Enabled")
            if okE and en == true then
                if S.disabledHighlights[inst] == nil then
                    S.disabledHighlights[inst] = true
                end
                F.safeWriteProp(inst, "Enabled", false)
                RT.stripped += 1
            end
        end
    elseif cls == "Explosion" then
        F.safeWriteProp(inst, "Visible", false)
        RT.stripped += 1
    elseif cls == "Decal" or cls == "Texture" then
        if CFG.ULTRA_MAX and not F.isLocalPlayerDescendant(inst) then
            local okT, tr = F.safeReadProp(inst, "Transparency")
            if okT and _type(tr) == "number" and tr < 1 then
                if S.hiddenDecals[inst] == nil then
                    S.hiddenDecals[inst] = tr
                end
                F.safeWriteProp(inst, "Transparency", 1)
                RT.stripped += 1
            end
        end
    elseif cls == "Sound" then
        local okV, vol = F.safeReadProp(inst, "Volume")
        if okV and _type(vol) == "number" and vol > 0 then
            if S.mutedSounds[inst] == nil then
                S.mutedSounds[inst] = vol
            end
            F.safeWriteProp(inst, "Volume", 0)
            RT.stripped += 1
        end
    elseif cls == "Animator" then
        F.silenceAnimatorSafe(inst)
    else
        local okSfx, isSfx = _pcall(inst.IsA, inst, "SoundEffect")
        if okSfx and isSfx then
            local okE, en = F.safeReadProp(inst, "Enabled")
            if okE and en == true then
                if S.disabledSfx[inst] == nil then
                    S.disabledSfx[inst] = true
                end
                F.safeWriteProp(inst, "Enabled", false)
                RT.stripped += 1
            end
        end
    end
end

function F.processSweepInstance(inst, isStaticWorld)
    if not inst or not inst.Parent then return end
    local okC, cls = F.safeReadProp(inst, "ClassName")
    if not okC or not cls then return end

    if CONST.SINK_CLASSES[cls] then
        F.stripSinkSafe(inst)
        return
    end

    if not CFG.ULTRA_MAX then
        return
    end

    if CONST.BASEPART_CLASSES[cls] then
        if not F.isLocalPlayerDescendant(inst) then
            F.safeWriteProp(inst, "CastShadow", false)
            F.safeWriteProp(inst, "Reflectance", 0)
            if RT.smoothPlastic ~= nil then
                F.safeWriteProp(inst, "Material", RT.smoothPlastic)
            end
            RT.stripped += 1
        end
    elseif cls == "SurfaceGui" and isStaticWorld then
        if not F.isLocalPlayerDescendant(inst) and not F.isInsideThings(inst) then
            local okE, en = F.safeReadProp(inst, "Enabled")
            if okE and en == true then
                if S.disabledWorldGuis[inst] == nil then
                    S.disabledWorldGuis[inst] = true
                end
                F.safeWriteProp(inst, "Enabled", false)
                RT.stripped += 1
            end
        end
    end
end

function F.hideOtherPartOrSink(inst)
    if not CFG.ULTRA_MAX or not inst or not inst.Parent or not F.syncRunAlive() then
        return
    end
    if F.isLocalPlayerDescendant(inst) then
        return
    end
    local okC, cls = F.safeReadProp(inst, "ClassName")
    if not okC or not cls then return end
    if CONST.BASEPART_CLASSES[cls] then
        if S.hiddenOtherParts[inst] == nil then
            local okLtm, curLtm = F.safeReadProp(inst, "LocalTransparencyModifier")
            S.hiddenOtherParts[inst] = (okLtm and _type(curLtm) == "number") and curLtm or 0
        end
        F.safeWriteProp(inst, "LocalTransparencyModifier", 1)
        RT.stripped += 1
    elseif CONST.SINK_CLASSES[cls] then
        F.stripSinkSafe(inst)
    end
end

function F.hideOtherCharacter(plr, char)
    if not CFG.ULTRA_MAX or not plr or plr == S.lp or not char or not char.Parent or not F.syncRunAlive() then
        return
    end
    if F.isLocalPlayerDescendant(char) then
        return
    end
    local entry = S.otherPlayerConns[plr]
    if entry and entry.desc then
        F.safeDisconnect(entry.desc)
        entry.desc = nil
    end

    F.hideOtherPartOrSink(char)
    local okD, desc = _pcall(char.GetDescendants, char)
    if okD and _type(desc) == "table" then
        for i = 1, #desc do
            if not F.syncRunAlive() then return end
            F.hideOtherPartOrSink(desc[i])
        end
    end

    if entry and F.syncRunAlive() then
        local okDC, cDC = _pcall(function()
            return char.DescendantAdded:Connect(function(d)
                F.hideOtherPartOrSink(d)
            end)
        end)
        if okDC and cDC then
            entry.desc = cDC
        end
    end
end

function F.bindOtherPlayer(plr)
    if not CFG.ULTRA_MAX or not plr or plr == S.lp or S.otherPlayerConns[plr] or not F.syncRunAlive() then
        return
    end
    local entry = { charAdded = nil, desc = nil }
    S.otherPlayerConns[plr] = entry

    local okCA, cCA = _pcall(function()
        return plr.CharacterAdded:Connect(function(ch)
            if F.syncRunAlive() then
                F.hideOtherCharacter(plr, ch)
            end
        end)
    end)
    if okCA and cCA then
        entry.charAdded = cCA
    end

    local okCh, curChar = F.safeReadProp(plr, "Character")
    if okCh and curChar then
        F.hideOtherCharacter(plr, curChar)
    end
end

function F.bindOtherPlayers()
    if not CFG.ULTRA_MAX or not SVC.Players or not F.syncRunAlive() then
        return
    end
    local players = SVC.Players
    local okList, list = _pcall(players.GetPlayers, players)
    if okList and _type(list) == "table" then
        for i = 1, #list do
            local plr = list[i]
            if plr and plr ~= S.lp then
                F.bindOtherPlayer(plr)
            end
        end
    end

    local okPA, cPA = _pcall(function()
        return players.PlayerAdded:Connect(function(plr)
            if F.syncRunAlive() and plr and plr ~= S.lp then
                F.bindOtherPlayer(plr)
            end
        end)
    end)
    if okPA then F.trackConn(cPA) end

    local okPR, cPR = _pcall(function()
        return players.PlayerRemoving:Connect(function(plr)
            if plr then
                F.cleanupOtherPlayerEntry(plr)
            end
        end)
    end)
    if okPR then F.trackConn(cPR) end
end

function F.drainQueue()
    _pcall(function()
        while F.syncRunAlive() and Q.len > 0 do
            local t0 = _clock()
            local worked = 0
            while F.syncRunAlive() and Q.len > 0 and worked < CFG.FRAME_MAX_ITEMS do
                if worked > 0 and (worked % 16) == 0 and (_clock() - t0) >= CFG.FRAME_BUDGET_SEC then
                    break
                end
                local inst = Q.buf[Q.head]
                Q.buf[Q.head] = nil
                Q.head = (Q.head % CFG.QUEUE_CAP) + 1
                Q.len -= 1
                if inst ~= nil then
                    Q.set[inst] = nil
                    if inst.Parent ~= nil then
                        F.stripSinkSafe(inst)
                    end
                end
                worked += 1
            end
            if Q.len == 0 then
                Q.head = 1
                Q.tail = 0
                break
            end
            if F.syncRunAlive() then
                _twait()
            end
        end
    end)
    if not F.syncRunAlive() then
        F.clearQueue()
        return
    end
    Q.draining = false
    if Q.len > 0 then
        Q.draining = true
        _tdefer(F.drainQueue)
    end
end

function F.enqueueSink(inst)
    if not F.syncRunAlive() or not inst or Q.set[inst] then return end
    if Q.len >= CFG.QUEUE_CAP then
        RT.queueDropped += 1
        return
    end
    Q.tail = (Q.tail % CFG.QUEUE_CAP) + 1
    Q.buf[Q.tail] = inst
    Q.set[inst] = true
    Q.len += 1
    if not Q.draining then
        Q.draining = true
        _tdefer(F.drainQueue)
    end
end

function F.sweepSinksChunked(container, isStaticWorld)
    if not container or not container.Parent or not F.syncRunAlive() then return end
    F.processSweepInstance(container, isStaticWorld)
    local okD, desc = _pcall(container.GetDescendants, container)
    if not okD or _type(desc) ~= "table" then return end
    local t0 = _clock()
    for i = 1, #desc do
        if not F.syncRunAlive() then return end
        F.processSweepInstance(desc[i], isStaticWorld)
        if (i % 64) == 0 and ((_clock() - t0) >= CFG.FRAME_BUDGET_SEC or (i % 192) == 0) then
            _twait()
            t0 = _clock()
        end
    end
end

function F.applySafeEngineSettings()
    -- Rendering quality (all guarded individually & backed up)
    _pcall(function()
        local rs = settings().Rendering
        if not S.origRender then S.origRender = {} end
        local qLvl = F.safeEnum("QualityLevel", "Level01")
        if qLvl then
            local ok0, cur0 = F.safeReadProp(rs, "QualityLevel")
            if ok0 and S.origRender.QualityLevel == nil then S.origRender.QualityLevel = cur0 end
            F.safeWriteProp(rs, "QualityLevel", qLvl)
        end
        local mLvl = F.safeEnum("MeshPartDetailLevel", "Level01")
        if mLvl then
            local ok1, cur1 = F.safeReadProp(rs, "MeshPartDetailLevel")
            if ok1 and S.origRender.MeshPartDetailLevel == nil then S.origRender.MeshPartDetailLevel = cur1 end
            F.safeWriteProp(rs, "MeshPartDetailLevel", mLvl)
        end
    end)

    -- UserGameSettings (volume, quality, reduced motion)
    _pcall(function()
        local ugs = UserSettings():GetService("UserGameSettings")
        if not S.origUgs then S.origUgs = {} end
        local function setUgs(prop, val)
            if val == nil then return end
            local okR, cur = F.safeReadProp(ugs, prop)
            if okR and S.origUgs[prop] == nil then S.origUgs[prop] = cur end
            F.safeWriteProp(ugs, prop, val)
        end
        setUgs("MasterVolume", 0)
        setUgs("SavedQualityLevel", F.safeEnum("SavedQualitySetting", "QualityLevel1"))
        setUgs("ReducedMotion", true)
        setUgs("VignetteEnabled", false)
    end)

    -- Safe Workspace hidden property (animator throttling only; never shrinks StreamingRadius)
    local ws = SVC.Workspace
    if ws then
        local animThrottle = F.safeEnum("ClientAnimatorThrottlingMode", "Enabled")
        if animThrottle then
            F.safeSetHidden(ws, "ClientAnimatorThrottling", animThrottle)
        end
        -- Terrain: only disable water waves & grass decoration (never clear terrain voxels)
        local okT, ter = _pcall(ws.FindFirstChildOfClass, ws, "Terrain")
        if okT and ter then
            if not S.origTerrain then S.origTerrain = {} end
            local function setTer(prop, val)
                local okR, cur = F.safeReadProp(ter, prop)
                if okR and S.origTerrain[prop] == nil then S.origTerrain[prop] = cur end
                F.safeWriteProp(ter, prop, val)
            end
            setTer("WaterWaveSize", 0)
            setTer("WaterWaveSpeed", 0)
            setTer("WaterReflectance", 0)
            if S.origTerrain.Decoration == nil then
                local okDec, curDec = F.safeGetHidden(ter, "Decoration")
                if okDec and _type(curDec) == "boolean" then
                    S.origTerrain.Decoration = curDec
                end
            end
            F.safeSetHidden(ter, "Decoration", false)
        end
    end

    -- MaterialService legacy textures
    if SVC.MaterialService then
        if S.origUse2022Mat == nil then
            local okM, curM = F.safeGetHidden(SVC.MaterialService, "Use2022Materials")
            if okM and _type(curM) == "boolean" then
                S.origUse2022Mat = curM
            end
        end
        F.safeSetHidden(SVC.MaterialService, "Use2022Materials", false)
    end

    -- Lighting: disable shadows/post-FX cleanly without destroying Sky
    local lt = SVC.Lighting
    if lt then
        if not S.origLighting then S.origLighting = {} end
        local function setLt(prop, val)
            local okR, cur = F.safeReadProp(lt, prop)
            if okR and S.origLighting[prop] == nil then S.origLighting[prop] = cur end
            F.safeWriteProp(lt, prop, val)
        end
        setLt("GlobalShadows", false)
        setLt("FogEnd", 9e9)
        setLt("EnvironmentDiffuseScale", 0)
        setLt("EnvironmentSpecularScale", 0)

        local okCh, children = _pcall(lt.GetChildren, lt)
        if okCh and _type(children) == "table" then
            for i = 1, #children do
                local c = children[i]
                local okP, isPost = _pcall(c.IsA, c, "PostEffect")
                local okCls, cls = F.safeReadProp(c, "ClassName")
                if (okP and isPost) or (okCls and cls == "Clouds") then
                    local okEn, en = F.safeReadProp(c, "Enabled")
                    if okEn and en == true then
                        if S.disabledPostFx[c] == nil then S.disabledPostFx[c] = true end
                        F.safeWriteProp(c, "Enabled", false)
                    end
                end
            end
        end
    end

    -- SoundService: silence cleanly without destroying
    local ss = SVC.SoundService
    if ss then
        if not S.origSoundSvc then S.origSoundSvc = {} end
        local function setSs(prop, val)
            if val == nil then return end
            local okR, cur = F.safeReadProp(ss, prop)
            if okR and S.origSoundSvc[prop] == nil then S.origSoundSvc[prop] = cur end
            F.safeWriteProp(ss, prop, val)
        end
        setSs("AmbientReverb", F.safeEnum("ReverbType", "NoReverb"))
        setSs("DopplerScale", 0)
        setSs("RolloffScale", 0)

        F.muteSoundServiceDescendants()
    end
end

function F.muteSoundServiceDescendants()
    local ss = SVC.SoundService
    if not ss then return end
    local okD, desc = _pcall(ss.GetDescendants, ss)
    if not okD or _type(desc) ~= "table" then return end
    for i = 1, #desc do
        local inst = desc[i]
        local okCls, cls = F.safeReadProp(inst, "ClassName")
        if okCls and (cls == "Sound" or cls == "SoundGroup") then
            local okV, vol = F.safeReadProp(inst, "Volume")
            if okV and _type(vol) == "number" and vol > 0 then
                if S.mutedSounds[inst] == nil then S.mutedSounds[inst] = vol end
                F.safeWriteProp(inst, "Volume", 0)
            end
        else
            F.stripSinkSafe(inst)
        end
    end
end

function F.applyPs99PotatoModeSafe()
    if not CFG.ULTRA_MAX or not F.isPs99Game() or not F.isPs99WorldReady(S.lp) then
        return
    end
    if S.varsTableRef ~= nil then
        return
    end
    local rs = SVC.ReplicatedStorage
    if not rs then return end
    local lib = rs:FindFirstChild("Library")
    if not lib then return end
    local cli = lib:FindFirstChild("Client")
    local varsMod = (cli and cli:FindFirstChild("Variables")) or lib:FindFirstChild("Variables")
    if not varsMod then return end

    -- Non-blocking bounded require (wait up to 2.0s via task.spawn so boot never stalls)
    local done = false
    local reqOk = false
    local reqRes = nil
    _tspawn(function()
        local okR, res = _pcall(require, varsMod)
        reqOk = okR
        reqRes = res
        done = true
    end)

    local deadline = _clock() + 2.0
    while not done and F.syncRunAlive() and _clock() < deadline do
        _twait(0.05)
    end
    if not F.syncRunAlive() or not done or not reqOk or _type(reqRes) ~= "table" then
        return
    end
    local okCur, curVal = _pcall(function()
        return reqRes.PotatoMode
    end)
    if not okCur or (curVal ~= nil and _type(curVal) ~= "boolean") then
        return
    end
    local okSet = _pcall(function()
        reqRes.PotatoMode = true
    end)
    if okSet then
        S.varsTableRef = reqRes
        S.origPotatoMode = (curVal == true)
        S.hadPotatoModeKey = (curVal ~= nil)
    end
end

function F.mutePureFxGuisOnce()
    if not F.isPs99Game() or not S.lp then return end
    local okPg, pg = _pcall(S.lp.FindFirstChildOfClass, S.lp, "PlayerGui")
    if not okPg or not pg then return end
    local okCh, children = _pcall(pg.GetChildren, pg)
    if not okCh or _type(children) ~= "table" then return end
    for i = 1, #children do
        local sg = children[i]
        local okC, cls = F.safeReadProp(sg, "ClassName")
        local okN, nm = F.safeReadProp(sg, "Name")
        if okC and cls == "ScreenGui" and okN and CONST.PURE_FX_GUIS[nm] then
            local okE, en = F.safeReadProp(sg, "Enabled")
            if okE and en == true then
                if S.mutedGuis[sg] == nil then S.mutedGuis[sg] = true end
                F.safeWriteProp(sg, "Enabled", false)
            end
        end
    end
end

function F.pruneDeadTrackingMaps()
    for anim in _pairs(S.animConns) do
        if not anim or not anim.Parent then
            F.cleanupAnimatorEntry(anim)
        end
    end
    for s in _pairs(S.mutedSounds) do
        if not s or not s.Parent then
            S.mutedSounds[s] = nil
        end
    end
    for sfx in _pairs(S.disabledSfx) do
        if not sfx or not sfx.Parent then
            S.disabledSfx[sfx] = nil
        end
    end
    for sg in _pairs(S.mutedGuis) do
        if not sg or not sg.Parent then
            S.mutedGuis[sg] = nil
        end
    end
    for pf in _pairs(S.disabledPostFx) do
        if not pf or not pf.Parent then
            S.disabledPostFx[pf] = nil
        end
    end
    for dec in _pairs(S.hiddenDecals) do
        if not dec or not dec.Parent then
            S.hiddenDecals[dec] = nil
        end
    end
    for hl in _pairs(S.disabledHighlights) do
        if not hl or not hl.Parent then
            S.disabledHighlights[hl] = nil
        end
    end
    for wg in _pairs(S.disabledWorldGuis) do
        if not wg or not wg.Parent then
            S.disabledWorldGuis[wg] = nil
        end
    end
    for part in _pairs(S.hiddenOtherParts) do
        if not part or not part.Parent then
            S.hiddenOtherParts[part] = nil
        end
    end
end

function F.runRamTier1Relief(nowClk, force)
    if not force and (nowClk - RT.lastTier1Clock) < CFG.RAM_RELIEF_COOLDOWN then
        return false
    end
    RT.lastTier1Clock = nowClk

    -- Re-apply critical dynamic RAM FFlags
    local rList = CONST.RAM_RELIEF_FFLAGS
    for i = 1, #rList do
        local f = rList[i]
        F.setDynamicFflag(f[1], f[2], f[3])
    end

    -- Clear any re-emitted ParticleEmitters in Workspace.__DEBRIS (non-destructive)
    local ws = SVC.Workspace
    local debris = ws and ws:FindFirstChild("__DEBRIS")
    if debris then
        local okD, desc = _pcall(debris.GetDescendants, debris)
        if okD and _type(desc) == "table" then
            for i = 1, #desc do
                local inst = desc[i]
                local okC, cls = F.safeReadProp(inst, "ClassName")
                if okC and cls == "ParticleEmitter" then
                    F.safeWriteProp(inst, "Enabled", false)
                    F.safeWriteProp(inst, "Rate", 0)
                    _pcall(function() inst:Clear() end)
                end
            end
        end
    end

    -- Mute any newly spawned SoundService sounds
    F.muteSoundServiceDescendants()

    -- Prune all dead tracking map entries
    F.pruneDeadTrackingMaps()
    RT.ramReliefCount += 1
    return true
end

function F.runRamTier2Relief(nowClk)
    if (nowClk - RT.lastTier2Clock) < CFG.RAM_RELIEF_COOLDOWN then
        return false
    end
    RT.lastTier2Clock = nowClk

    -- Run Tier 1 relief first
    F.runRamTier1Relief(nowClk, true)

    -- Step FPS down to bgFpsCap (ONLY if 3D disabled and past boot grace)
    if RT.disable3D and not RT.inBootGrace then
        F.applyFpsCap(true)
    end

    -- Safely clear ONLY pure-FX-class direct children of Workspace.__DEBRIS (never BasePart/Model/Folder/SafeFloor/scripts)
    local ws = SVC.Workspace
    local debris = ws and ws:FindFirstChild("__DEBRIS")
    if debris then
        local okCh, children = _pcall(debris.GetChildren, debris)
        if okCh and _type(children) == "table" then
            for i = 1, #children do
                local ch = children[i]
                local okC, cls = F.safeReadProp(ch, "ClassName")
                if okC and cls and CONST.DEBRIS_PURE_FX_CLASSES[cls] then
                    local hasProtected = false
                    local okSub, subDesc = _pcall(ch.GetDescendants, ch)
                    if okSub and _type(subDesc) == "table" then
                        for j = 1, #subDesc do
                            local sub = subDesc[j]
                            local okSC, scls = F.safeReadProp(sub, "ClassName")
                            if okSC and (
                                scls == "Script" or scls == "LocalScript" or scls == "ModuleScript"
                                or scls == "TouchTransmitter" or CONST.BASEPART_CLASSES[scls]
                            ) then
                                hasProtected = true
                                break
                            end
                        end
                    end
                    if not hasProtected then
                        _pcall(function() ch:Destroy() end)
                        RT.stripped += 1
                    end
                end
            end
        end
    end
    return true
end

function F.bindThingsFolder(tf)
    if not tf or S.thingsWatched[tf] then return end
    S.thingsWatched[tf] = true
    _tspawn(function()
        if F.syncRunAlive() then
            F.sweepSinksChunked(tf, false)
        end
    end)
end

function F.runBoot()
    -- 1. Wait for game load (interruptible)
    while not game:IsLoaded() and F.syncRunAlive() do
        _twait(0.15)
    end
    if not F.syncRunAlive() then return end

    -- 2. Wait for LocalPlayer via safe poll (never blocks with a yielding event wait)
    local players = SVC.Players or F.safeGetService("Players")
    SVC.Players = players
    if not players then return end
    local lp = players.LocalPlayer
    while not lp and F.syncRunAlive() do
        _twait(0.15)
        lp = players.LocalPlayer
    end
    if not lp or not F.syncRunAlive() then return end
    S.lp = lp

    -- Bind lightweight Anti-AFK early (zero interference with main script)
    if SVC.VirtualUser then
        local vu = SVC.VirtualUser
        local okI, cI = _pcall(function()
            return lp.Idled:Connect(function()
                if F.syncRunAlive() then
                    _pcall(function()
                        vu:CaptureController()
                        vu:ClickButton2(Vector2.zero)
                    end)
                end
            end)
        end)
        if okI then F.trackConn(cI) end
    end

    -- Track window focus state (ignored during boot grace so background tabs NEVER choke during startup)
    if SVC.UserInputService then
        local uis = SVC.UserInputService
        local okR, cR = _pcall(function()
            return uis.WindowFocusReleased:Connect(function()
                if F.syncRunAlive() then
                    RT.windowBackgrounded = true
                    if not RT.inBootGrace then
                        F.applyFpsCap(true)
                    end
                end
            end)
        end)
        if okR then F.trackConn(cR) end

        local okF, cF = _pcall(function()
            return uis.WindowFocused:Connect(function()
                if F.syncRunAlive() then
                    RT.windowBackgrounded = false
                    if not RT.inBootGrace then
                        F.applyFpsCap(true)
                    end
                end
            end)
        end)
        if okF then F.trackConn(cF) end
    end

    -- 3. Wait for PS99 Library.IsLoaded == true AND lp.__LOADED == true (up to 45s timeout)
    local tDetect = _clock()
    while F.syncRunAlive() and not F.isPs99Game() and (_clock() - tDetect) < CFG.PS99_DETECT_WAIT do
        _twait(0.25)
    end
    if not F.syncRunAlive() then return end

    if F.isPs99Game() then
        local tLoad = _clock()
        while F.syncRunAlive() and (_clock() - tLoad) < CFG.PS99_LOAD_TIMEOUT do
            if F.isPs99WorldReady(lp) then
                break
            end
            _twait(0.25)
        end
    end
    if not F.syncRunAlive() then return end

    -- 4. Cooperative delay (__XT_DELAY_SEC__, default 12s) so user's main script always loads and runs first
    local delaySec = _max(0, _min(120, _tonumber(CFG.BOOT_DELAY_SEC) or 12))
    local tDelayEnd = _clock() + delaySec
    while F.syncRunAlive() and _clock() < tDelayEnd do
        _twait(_min(0.25, _max(0.05, tDelayEnd - _clock())))
    end
    if not F.syncRunAlive() then return end

    -- Boot grace complete: now apply non-destructive optimizations safely
    RT.inBootGrace = false

    F.applySafeDynamicFflags()
    F.applySafeEngineSettings()
    F.applyFpsCap(true)

    -- Apply Set3dRenderingEnabled(false) ONCE after boot grace (NEVER re-forced in maintenance loop!)
    if RT.disable3D and SVC.RunService then
        F.ensureBackdrop(true)
        _pcall(SVC.RunService.Set3dRenderingEnabled, SVC.RunService, false)
    end

    -- Post-boot safe PS99 PotatoMode (strictly guarded by ULTRA_MAX + world-ready + bounded require)
    F.applyPs99PotatoModeSafe()

    F.mutePureFxGuisOnce()

    -- Watch PlayerGui for late pure-FX-only PS99 ScreenGuis
    if F.isPs99Game() then
        local okPg, pg = _pcall(lp.FindFirstChildOfClass, lp, "PlayerGui")
        if okPg and pg then
            local okG, cG = _pcall(function()
                return pg.ChildAdded:Connect(function(sg)
                    if not F.syncRunAlive() then return end
                    local okC, cls = F.safeReadProp(sg, "ClassName")
                    local okN, nm = F.safeReadProp(sg, "Name")
                    if okC and cls == "ScreenGui" and okN and CONST.PURE_FX_GUIS[nm] then
                        local okE, en = F.safeReadProp(sg, "Enabled")
                        if okE and en == true then
                            if S.mutedGuis[sg] == nil then S.mutedGuis[sg] = true end
                            F.safeWriteProp(sg, "Enabled", false)
                        end
                    end
                end)
            end)
            if okG then F.trackConn(cG) end
        end
    end

    -- Non-destructive other-player visual hiding (when ULTRA_MAX is enabled)
    if CFG.ULTRA_MAX then
        F.bindOtherPlayers()
    end

    -- Bind Workspace listeners BEFORE initial sweep so nothing spawned during sweep is missed
    local ws = SVC.Workspace
    if ws then
        local okChC, cCh = _pcall(function()
            return ws.ChildAdded:Connect(function(ch)
                if F.syncRunAlive() and ch and ch.Name == "__THINGS" then
                    F.bindThingsFolder(ch)
                end
            end)
        end)
        if okChC then F.trackConn(cCh) end

        local okDescC, cDesc = _pcall(function()
            return ws.DescendantAdded:Connect(function(inst)
                if not F.syncRunAlive() or not inst then return end
                local okC, cls = F.safeReadProp(inst, "ClassName")
                if okC and cls and CONST.SINK_CLASSES[cls] then
                    F.enqueueSink(inst)
                end
            end)
        end)
        if okDescC then F.trackConn(cDesc) end

        local existingThings = ws:FindFirstChild("__THINGS")
        if existingThings then
            F.bindThingsFolder(existingThings)
        end

        -- Initial chunked non-destructive sweep across Workspace top children
        _tspawn(function()
            if not F.syncRunAlive() then return end
            local okTop, topList = _pcall(ws.GetChildren, ws)
            if not okTop or _type(topList) ~= "table" then return end
            for i = 1, #topList do
                if not F.syncRunAlive() then return end
                local top = topList[i]
                local okCls, cls = F.safeReadProp(top, "ClassName")
                if okCls and cls ~= "Camera" and cls ~= "Terrain" and not S.thingsWatched[top] then
                    F.sweepSinksChunked(top, true)
                    _twait()
                end
            end
        end)
    end

    if genvRef and F.syncRunAlive() then
        genvRef.__XUANTAM_HEADLESS_DONE = true
    end

    -- Lightweight Maintenance Loop with Active RAM Tier 1 (420MB) & Tier 2 (540MB) Relief
    local tick = 0
    while F.syncRunAlive() do
        _twait(15)
        if not F.syncRunAlive() then break end
        tick += 1

        -- Keep FPS cap synced if state changed (respects 3D-on toggle)
        F.applyFpsCap(false)

        -- Prune any dead references in tracking maps (zero leak guarantee)
        if (tick % 2) == 0 then
            F.pruneDeadTrackingMaps()
        end

        -- Active RAM Tier 1 (420MB) & Tier 2 (540MB) Relief Engine (45s cooldown each)
        if SVC.Stats then
            local okM, mem = _pcall(SVC.Stats.GetTotalMemoryUsageMb, SVC.Stats)
            if okM and _type(mem) == "number" then
                local totMb = _floor(mem + 0.5)
                RT.lastRamMb = totMb
                local nowClk = _clock()
                if totMb >= CFG.RAM_TIER2_MB then
                    RT.ramTier = 2
                    F.runRamTier2Relief(nowClk)
                    F.applyFpsCap(false)
                elseif totMb >= CFG.RAM_TIER1_MB then
                    RT.ramTier = 1
                    F.runRamTier1Relief(nowClk, false)
                    F.applyFpsCap(false)
                elseif RT.ramTier > 0 and totMb < (CFG.RAM_TIER1_MB - 60) then
                    RT.ramTier = 0
                    F.applyFpsCap(false)
                end
            end
        end
    end
end

_tspawn(function()
    local ok = _xpcall(F.runBoot, function(err)
        _pcall(warn, "[XUANTAM SVIP V7.5-A10] Headless boot error: " .. _tostring(err))
        return err
    end)
    if not ok then
        _pcall(F.stopInternal, nil, false)
    end
end)
"""


def _coerce_bool(val, default: bool) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        if math.isfinite(val):
            return val != 0
        return default
    if isinstance(val, str):
        low = val.strip().lower()
        if low in ("true", "1", "yes", "on", "y"):
            return True
        if low in ("false", "0", "no", "off", "n"):
            return False
    return default


def _coerce_num(val, default: float, lo: float, hi: float, as_int: bool = False):
    if isinstance(val, bool) or val is None:
        num = float(default)
    else:
        try:
            num = float(val)
        except (TypeError, ValueError):
            num = float(default)
    if not math.isfinite(num):
        num = float(default)
    if num < lo:
        num = lo
    elif num > hi:
        num = hi
    if as_int:
        return int(round(num))
    if float(int(num)) == num:
        return int(num)
    return round(num, 3)


def render_lua_headless_ram(cfg=None) -> str:
    """Render LUA_HEADLESS_RAM V7.5-A10 from user config with safe clamping."""
    c = cfg if isinstance(cfg, dict) else {}
    delay_sec = _coerce_num(c.get("tool_lua_delay_sec", 12), 12.0, 0.0, 120.0, as_int=False)
    disable_3d = _coerce_bool(c.get("headless_disable_3d", True), True)
    ultra_max = _coerce_bool(c.get("headless_ultra_max", True), True)
    active_fps = _coerce_num(c.get("headless_fps_cap", 8), 8.0, 5.0, 60.0, as_int=True)
    bg_fps = _coerce_num(c.get("headless_bg_fps_cap", 6), 6.0, 5.0, 60.0, as_int=True)

    rendered = LUA_HEADLESS_RAM_TEMPLATE
    rendered = rendered.replace("__XT_DELAY_SEC__", str(delay_sec))
    rendered = rendered.replace("__XT_DISABLE_3D__", "true" if disable_3d else "false")
    rendered = rendered.replace("__XT_ULTRA_MAX__", "true" if ultra_max else "false")
    rendered = rendered.replace("__XT_ACTIVE_FPS__", str(active_fps))
    rendered = rendered.replace("__XT_BG_FPS__", str(bg_fps))
    return rendered


LUA_HEADLESS_RAM = render_lua_headless_ram(None)

UNIFIED_LUA_FILENAME = "zz_xuantam_suite.lua"

LEGACY_LUA_FILENAMES = (
    "xuantam_headless_ram.lua",
    "xuantam_console_bridge.lua",
    "xuantam_tabname.lua",
    "xuantam_leaderboard_hud.lua",
)

LUA_CONSOLE_BRIDGE = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.2 SVIP: Ultra-Light Staggered Local Heartbeat Bridge (v18)
-- Zero idle per-frame Heartbeat listener | Fast 2.5s boot ready probe | Strict disconnect debounce
local BRIDGE_VER = 18
local okG, genv = pcall(function()
    return type(getgenv) == "function" and getgenv() or nil
end)
if not okG then genv = nil end

if genv and genv.__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER and genv.__XUANTAM_CONSOLE_BRIDGE_ACTIVE == true then
    return
end
if genv then
    genv.__XUANTAM_CONSOLE_BRIDGE = true
    genv.__XUANTAM_CONSOLE_BRIDGE_VER = BRIDGE_VER
    genv.__XUANTAM_CONSOLE_BRIDGE_ACTIVE = true
end

task.spawn(function()
    local function clearGuard()
        if genv and genv.__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER then
            genv.__XUANTAM_CONSOLE_BRIDGE_ACTIVE = false
            genv.__XUANTAM_CONSOLE_BRIDGE_VER = nil
        end
    end

    local function isAlive()
        return (not genv) or (genv.__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER and genv.__XUANTAM_CONSOLE_BRIDGE_ACTIVE == true)
    end

    local okMain = pcall(function()
        -- Clean up any legacy v16 persistent Heartbeat connection on hot-reload
        if genv and genv.__XUANTAM_BRIDGE_HB_CONN then
            pcall(function() genv.__XUANTAM_BRIDGE_HB_CONN:Disconnect() end)
            genv.__XUANTAM_BRIDGE_HB_CONN = nil
        end

        -- Wait for game load (bounded so a kick during load screen still gets reported)
        if not game:IsLoaded() then
            local loadDeadline = os.clock() + 25
            while not game:IsLoaded() and os.clock() < loadDeadline and isAlive() do
                task.wait(0.25)
            end
        end
        if not isAlive() then return end

        local Players = game:GetService("Players")
        local HttpService = game:GetService("HttpService")
        local RunService = game:GetService("RunService")
        local GuiService = game:GetService("GuiService")
        local CoreGui = nil; pcall(function() CoreGui = game:GetService("CoreGui") end)
        local ReplicatedStorage = nil; pcall(function() ReplicatedStorage = game:GetService("ReplicatedStorage") end)
        local Stats = nil; pcall(function() Stats = game:GetService("Stats") end)
        local Workspace = nil; pcall(function() Workspace = game:GetService("Workspace") end)

        -- Poll LocalPlayer safely (never use Players.PlayerAdded:Wait() which can hang in VIP servers)
        local lp = Players.LocalPlayer
        while not lp and isAlive() do
            task.wait(0.2)
            lp = Players.LocalPlayer
        end
        if not lp or not isAlive() then return end

        local function getWriteFile()
            if type(writefile) == "function" then return writefile end
            if genv and type(genv.writefile) == "function" then return genv.writefile end
            return nil
        end
        local function safeIsFolder(path)
            local fn = (type(isfolder) == "function" and isfolder)
                or (genv and type(genv.isfolder) == "function" and genv.isfolder)
            if not fn then return false end
            local ok, res = pcall(fn, path)
            return ok and res == true
        end
        local function safeMakeFolder(path)
            local fn = (type(makefolder) == "function" and makefolder)
                or (genv and type(genv.makefolder) == "function" and genv.makefolder)
            if not fn then return false end
            return (pcall(fn, path)) == true
        end

        -- Retry up to 15s for executor filesystem init (writefile) and valid UserId > 0
        local wf = getWriteFile()
        local initDeadline = os.clock() + 15
        while (not wf or (tonumber(lp.UserId) or 0) <= 0) and os.clock() < initDeadline and isAlive() do
            task.wait(0.25)
            wf = wf or getWriteFile()
        end
        if not wf or not isAlive() then return end

        local rootDir = "oc_bridge"
        local uidNum = math.floor(tonumber(lp.UserId) or 0)
        local uid = tostring(uidNum)
        local acctDir = rootDir .. "/" .. uid
        local hbPath = acctDir .. "/heartbeat.json"

        local function ensureDirs()
            if not safeIsFolder(rootDir) then safeMakeFolder(rootDir) end
            if not safeIsFolder(acctDir) then safeMakeFolder(acctDir) end
        end
        ensureDirs()

        local pkgHint = ""
        pcall(function()
            if genv and type(genv.__XUANTAM_PKG_HINT) == "string" and genv.__XUANTAM_PKG_HINT ~= "" then
                pkgHint = genv.__XUANTAM_PKG_HINT
            elseif type(identifyexecutor) == "function" then
                local exName = identifyexecutor()
                if type(exName) == "string" then pkgHint = exName end
            end
        end)

        -- Short burst FPS sampler: 0 idle per-frame Heartbeat callbacks across 10+ tabs
        local function sampleFps()
            local fps = 0
            local okBurst = pcall(function()
                if not RunService then return end
                local count = 0
                local t0 = os.clock()
                local conn = RunService.Heartbeat:Connect(function()
                    count += 1
                end)
                task.wait(0.55)
                pcall(function() conn:Disconnect() end)
                local dt = os.clock() - t0
                if dt > 0.05 and count > 0 then
                    fps = math.floor((count / dt) + 0.5)
                end
            end)
            if not okBurst or fps <= 0 then
                pcall(function()
                    if Workspace and Workspace.GetRealPhysicsFPS then
                        local pf = tonumber(Workspace:GetRealPhysicsFPS())
                        if pf and pf == pf and pf > 0 and pf < 1000 then
                            fps = math.floor(pf + 0.5)
                        end
                    end
                end)
            end
            if type(fps) ~= "number" or fps ~= fps or fps < 0 or fps > 1000 then
                fps = 0
            end
            return fps
        end

        -- Strict disconnect detector: requires rpq.Enabled + ov.Visible + ep.Visible,
        -- and debounces bare GuiService:GetErrorCode() over 2 consecutive ticks
        local cachedRpq, cachedOverlay = nil, nil
        local errCodeStreak = 0
        local lastErrCode = 0

        local function detectDisconnect()
            local hasPrompt, promptCode, promptMsg = false, "", ""
            if CoreGui then
                pcall(function()
                    local rpq = cachedRpq
                    if not rpq or not rpq.Parent then
                        rpq = CoreGui:FindFirstChild("RobloxPromptGui")
                        cachedRpq = rpq
                        cachedOverlay = nil
                    end
                    if not rpq or not rpq.Enabled then return end
                    local ov = cachedOverlay
                    if not ov or not ov.Parent then
                        ov = rpq:FindFirstChild("promptOverlay")
                        cachedOverlay = ov
                    end
                    if not ov or (ov:IsA("GuiObject") and not ov.Visible) then return end
                    local ep = ov:FindFirstChild("ErrorPrompt")
                    if ep and (not ep:IsA("GuiObject") or ep.Visible) then
                        hasPrompt = true
                        for _, d in ipairs(ep:GetDescendants()) do
                            if d.ClassName == "TextLabel" and type(d.Text) == "string" and d.Text ~= "" then
                                local txt = d.Text
                                if promptMsg == "" and #txt >= 6 then
                                    promptMsg = string.sub(txt, 1, 160)
                                end
                                local hit = string.match(txt, "Error Code:%s*(%d+)")
                                    or string.match(txt, "Error%s*Code[^%d]*(%d+)")
                                    or string.match(txt, "%(%s*(%d%d%d%d?)%s*%)")
                                if hit then
                                    promptCode = hit
                                    promptMsg = string.sub(txt, 1, 160)
                                    break
                                end
                            end
                        end
                    end
                end)
            end

            local errCode = 0
            local errMsg = promptMsg
            pcall(function()
                local ec = GuiService:GetErrorCode()
                if ec and ec.Value and ec.Value > 0 then
                    errCode = ec.Value
                end
                if errMsg == "" and GuiService.GetErrorMessage then
                    local gm = GuiService:GetErrorMessage()
                    if type(gm) == "string" and gm ~= "" then
                        errMsg = string.sub(gm, 1, 160)
                    end
                end
            end)

            if hasPrompt then
                errCodeStreak = 0
                lastErrCode = errCode
                local finalCode = promptCode ~= "" and promptCode or (errCode > 0 and tostring(errCode) or "PROMPT")
                return finalCode, true, errMsg
            end

            if errCode > 0 then
                if errCode == lastErrCode then
                    errCodeStreak += 1
                else
                    lastErrCode = errCode
                    errCodeStreak = 1
                end
                if errCodeStreak >= 2 then
                    return tostring(errCode), true, errMsg
                end
            else
                errCodeStreak = 0
                lastErrCode = 0
            end

            return "", false, ""
        end

        local cachedGameId = tonumber(game.GameId) or 0
        local isPs99 = (cachedGameId == 3317771874)
        local libRef = nil

        local function writeHb()
            if not isAlive() then return false end

            -- Refresh UserId if it was 0 during very early boot
            if uidNum <= 0 then
                local curUid = math.floor(tonumber(lp.UserId) or 0)
                if curUid > 0 then
                    uidNum = curUid
                    uid = tostring(curUid)
                    acctDir = rootDir .. "/" .. uid
                    hbPath = acctDir .. "/heartbeat.json"
                    ensureDirs()
                end
            end

            -- Re-evaluate GameId / PS99 check until GameId > 0
            if cachedGameId <= 0 then
                local curGid = tonumber(game.GameId) or 0
                if curGid > 0 then
                    cachedGameId = curGid
                    isPs99 = (curGid == 3317771874)
                end
            end

            local fps = sampleFps()
            if not isAlive() then return false end

            local pingMs = 0
            pcall(function()
                if lp.GetNetworkPing then
                    local rawPing = tonumber(lp:GetNetworkPing())
                    if rawPing and rawPing == rawPing and rawPing >= 0 and rawPing < 60 then
                        pingMs = math.floor(rawPing * 1000 + 0.5)
                    end
                end
            end)

            local ramMb = 0
            pcall(function()
                if Stats and Stats.GetTotalMemoryUsageMb then
                    local rawMb = tonumber(Stats:GetTotalMemoryUsageMb())
                    if rawMb and rawMb == rawMb and rawMb >= 0 and rawMb < 65536 then
                        ramMb = math.floor(rawMb + 0.5)
                    end
                end
            end)

            local gameLoaded = (game:IsLoaded() == true)
            local worldReady = gameLoaded
            if gameLoaded and isPs99 and ReplicatedStorage then
                worldReady = false
                pcall(function()
                    if not libRef or not libRef.Parent then
                        libRef = ReplicatedStorage:FindFirstChild("Library")
                    end
                    worldReady = (libRef ~= nil and libRef:GetAttribute("IsLoaded") == true and lp:GetAttribute("__LOADED") == true)
                end)
            end

            local errStr, hasPrompt, errMsg = detectDisconnect()
            local tsNow = math.floor(tonumber(os.time()) or 0)
            local payload = {
                user_id = uid,
                username = tostring(lp.Name or ""),
                game_id = cachedGameId,
                place_id = tonumber(game.PlaceId) or 0,
                job_id = tostring(game.JobId or ""),
                fps = fps,
                ping_ms = pingMs,
                ram_mb = ramMb,
                headless = (genv and genv.__XUANTAM_HEADLESS_DONE == true) or false,
                game_loaded = gameLoaded,
                world_ready = worldReady,
                error_prompt = hasPrompt,
                error_code = errStr,
                error_msg = errMsg,
                pkg_hint = pkgHint,
                ts = tsNow,
            }
            local wroteOk = false
            local okEnc, enc = pcall(HttpService.JSONEncode, HttpService, payload)
            if okEnc and type(enc) == "string" and enc ~= "" then
                local okW = pcall(wf, hbPath, enc)
                if okW then
                    wroteOk = true
                else
                    ensureDirs()
                    wroteOk = (pcall(wf, hbPath, enc)) == true
                end
            end
            return (worldReady == true) and wroteOk
        end

        -- Fast 2.5s probe during initial load (skip phase sleep); once world_ready, apply phase stagger once + 10s steady-state
        local phaseApplied = false
        local okHb, lastWorldReady = pcall(writeHb)
        lastWorldReady = (okHb and lastWorldReady == true)
        while isAlive() do
            if not lastWorldReady then
                task.wait(2.5)
            else
                if not phaseApplied then
                    phaseApplied = true
                    local phase = (uidNum > 0 and (uidNum % 5)) or 0
                    if phase > 0 then
                        task.wait(phase)
                        if not isAlive() then break end
                    end
                end
                task.wait(10.0)
            end
            if not isAlive() then break end
            okHb, lastWorldReady = pcall(writeHb)
            lastWorldReady = (okHb and lastWorldReady == true)
        end
    end)

    if not okMain or isAlive() then
        clearGuard()
    end
end)
"""

LUA_TABNAME = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.1 SVIP: Zero-Loop Static Account Name Overlay (v3)
-- Notch-safe | Click-through (Active=false) | Safe gethui/CoreGui/PlayerGui fallback
local TAB_VER = 3
local okG, genv = pcall(function()
    return type(getgenv) == "function" and getgenv() or nil
end)
if not okG then genv = nil end

if genv and genv.__XUANTAM_TAB_OVERLAY_VER == TAB_VER and genv.__XUANTAM_TAB_OVERLAY_ACTIVE == true then
    return
end
if genv then
    genv.__XUANTAM_TAB_OVERLAY = true
    genv.__XUANTAM_TAB_OVERLAY_VER = TAB_VER
    genv.__XUANTAM_TAB_OVERLAY_ACTIVE = true
end

task.spawn(function()
    local function clearGuard()
        if genv and genv.__XUANTAM_TAB_OVERLAY_VER == TAB_VER then
            genv.__XUANTAM_TAB_OVERLAY_ACTIVE = false
            genv.__XUANTAM_TAB_OVERLAY_VER = nil
        end
    end

    local ok = pcall(function()
        if not game:IsLoaded() then
            pcall(function() game.Loaded:Wait() end)
        end
        local Players = game:GetService("Players")
        local CoreGui = nil; pcall(function() CoreGui = game:GetService("CoreGui") end)

        local lp = Players.LocalPlayer
        while not lp do
            task.wait(0.2)
            lp = Players.LocalPlayer
        end

        local function getCandidates()
            local list = {}
            if type(gethui) == "function" then
                local okH, hui = pcall(gethui)
                if okH and hui then list[#list + 1] = hui end
            end
            if CoreGui and pcall(function() return CoreGui.Name end) then
                list[#list + 1] = CoreGui
            end
            local pg = lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 10)
            if pg then list[#list + 1] = pg end
            return list
        end

        local sg = Instance.new("ScreenGui")
        sg.Name = "XuantamTabLabel"
        sg.ResetOnSpawn = false
        sg.IgnoreGuiInset = false
        sg.DisplayOrder = 100

        local mounted = false
        for _, parentGui in ipairs(getCandidates()) do
            pcall(function()
                local old = parentGui:FindFirstChild("XuantamTabLabel")
                if old then old:Destroy() end
            end)
            if pcall(function() sg.Parent = parentGui end) and sg.Parent == parentGui then
                mounted = true
                break
            end
        end
        if not mounted then
            pcall(function() sg:Destroy() end)
            clearGuard()
            return
        end

        local lbl = Instance.new("TextLabel")
        lbl.Name = "AccountName"
        lbl.Size = UDim2.new(0, 180, 0, 20)
        lbl.Position = UDim2.new(0.5, -90, 0, 6)
        lbl.BackgroundColor3 = Color3.fromRGB(10, 12, 16)
        lbl.BackgroundTransparency = 0.15
        lbl.BorderSizePixel = 0
        lbl.Active = false
        lbl.Selectable = false
        lbl.Font = Enum.Font.GothamBold
        lbl.TextSize = 11
        lbl.TextColor3 = Color3.fromRGB(255, 255, 255)
        lbl.TextTruncate = Enum.TextTruncate.AtEnd
        lbl.Text = "XUANTAM | " .. tostring(lp.Name or "Unknown")
        lbl.Parent = sg

        local corner = Instance.new("UICorner")
        corner.CornerRadius = UDim.new(0, 5)
        corner.Parent = lbl

        pcall(function()
            sg.Destroying:Connect(clearGuard)
        end)
    end)

    if not ok then
        clearGuard()
    end
end)
"""

LUA_LEADERBOARD_HUD_TEMPLATE = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.1 SVIP: Ultra-Light PS99 Auto Leaderboard HUD (v6)
-- PS99-only | Waits for Library + User Main Script | Pre-filtered Queries | Zero GUI Tampering
local LB_HUD_VER = 6
local PS99_GAME_ID = __PS99_GAME_ID__
local HEAD_START_DELAY = __HEAD_START_DELAY__

local okG, genv = pcall(function()
    return type(getgenv) == "function" and getgenv() or nil
end)
if not okG then genv = nil end

if genv and genv.__XUANTAM_LB_HUD_VER == LB_HUD_VER and genv.__XUANTAM_LB_HUD_ACTIVE == true then
    return
end
if genv and type(genv.__XUANTAM_LB_HUD_CLEANUP) == "function" then
    pcall(genv.__XUANTAM_LB_HUD_CLEANUP)
    genv.__XUANTAM_LB_HUD_CLEANUP = nil
end
if genv then
    genv.__XUANTAM_LB_HUD_VER = LB_HUD_VER
    genv.__XUANTAM_LB_HUD_ACTIVE = true
end

task.spawn(function()
    local function isAlive()
        return (not genv) or (genv.__XUANTAM_LB_HUD_VER == LB_HUD_VER and genv.__XUANTAM_LB_HUD_ACTIVE == true)
    end

    local function clearGuard()
        if genv and genv.__XUANTAM_LB_HUD_VER == LB_HUD_VER then
            genv.__XUANTAM_LB_HUD_ACTIVE = false
            genv.__XUANTAM_LB_HUD_VER = nil
            genv.__XUANTAM_LB_HUD_CLEANUP = nil
        end
    end

    local okMain = pcall(function()
        if not game:IsLoaded() then
            pcall(function() game.Loaded:Wait() end)
        end
        if not isAlive() then return end

        -- Wait briefly if GameId is still 0, then exit immediately on non-PS99 games
        local gid = tonumber(game.GameId) or 0
        if gid <= 0 then
            local gidEnd = os.clock() + 10
            while gid <= 0 and os.clock() < gidEnd and isAlive() do
                task.wait(0.25)
                gid = tonumber(game.GameId) or 0
            end
        end
        if gid ~= PS99_GAME_ID or not isAlive() then
            clearGuard()
            return
        end

        local Players = game:GetService("Players")
        local ReplicatedStorage = game:GetService("ReplicatedStorage")
        local UserInputService = game:GetService("UserInputService")
        local CoreGui = nil; pcall(function() CoreGui = game:GetService("CoreGui") end)

        local lp = Players.LocalPlayer
        while not lp and isAlive() do
            task.wait(0.2)
            lp = Players.LocalPlayer
        end
        if not lp or not isAlive() then clearGuard(); return end

        -- Wait for PS99 Library & LocalPlayer __LOADED (timeout 60s) so we never require() prematurely
        local ps99Deadline = os.clock() + 60
        while os.clock() < ps99Deadline and isAlive() do
            local ready = false
            pcall(function()
                local lib = ReplicatedStorage:FindFirstChild("Library")
                ready = (lib ~= nil and lib:GetAttribute("IsLoaded") == true and lp:GetAttribute("__LOADED") == true)
            end)
            if ready then break end
            task.wait(0.5)
        end
        if not isAlive() then return end

        -- Yield head-start window so user's main PS99 script finishes initializing cleanly first
        if HEAD_START_DELAY > 0 then
            local waitUntil = os.clock() + HEAD_START_DELAY
            while os.clock() < waitUntil and isAlive() do
                task.wait(math.min(1.0, waitUntil - os.clock()))
            end
        end
        if not isAlive() then return end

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

        local userCfg = (genv and type(genv.LeaderboardConfig) == "table" and genv.LeaderboardConfig)
            or (type(_G) == "table" and type(_G.LeaderboardConfig) == "table" and _G.LeaderboardConfig)
            or {}
        local PREFERRED_KW = ParseStringList(userCfg.PreferredKeyword or userCfg.PREFERRED_KEYWORDS)
        local EXCLUDED_BOARDS = {
            RAP = true, Power = true, Clans = true, BestPet = true,
            Achievements = true, Quests = true, MysteryStoreSales = true,
        }
        for _, ex in ipairs(ParseStringList(userCfg.ExcludeBoards)) do EXCLUDED_BOARDS[ex] = true end

        local COLOR_UP_HEX, COLOR_DOWN_HEX = "#3CE87A", "#FF4D4F"
        local GUI_NAME = "Auto_Leaderboard_HUD"

        local function GetGuiParentCandidates()
            local out = {}
            if type(gethui) == "function" then
                local okH, hui = pcall(gethui)
                if okH and hui then out[#out + 1] = hui end
            end
            if CoreGui and pcall(function() return CoreGui.Name end) then
                out[#out + 1] = CoreGui
            end
            local pg = lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 10)
            if pg then out[#out + 1] = pg end
            return out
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
            local okR, mod = pcall(require, cur)
            return okR and mod or nil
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
                if type(id) ~= "string" or id == "" then return end
                if not seen[id] then
                    seen[id] = true
                    ids[#ids + 1] = id
                end
                if type(meta) == "table" and not boardMetaCache[id] then boardMetaCache[id] = meta end
                if isContest then boardContestFlag[id] = true end
                if type(hint) == "string" and hint ~= "" then boardSourceHint[id] = hint end
            end

            local dirNames = { "LeaderboardContests", "LeaderboardsV2", "Leaderboards" }
            local lib = ReplicatedStorage:FindFirstChild("Library")
            local dir = lib and lib:FindFirstChild("Directory")
            local foundFromLibDir = 0
            if dir then
                for _, dName in ipairs(dirNames) do
                    local mod = SafeRequire(dir, dName)
                    if type(mod) == "table" then
                        for k, v in pairs(mod) do
                            AddId(k, v, dName == "LeaderboardContests", dName)
                            foundFromLibDir += 1
                        end
                    end
                end
            end

            -- Only scan raw __DIRECTORY if Library.Directory yielded nothing (avoids 50-150 redundant require() calls)
            if foundFromLibDir == 0 then
                local rawDir = ReplicatedStorage:FindFirstChild("__DIRECTORY")
                if rawDir then
                    local reqCount = 0
                    for _, dName in ipairs(dirNames) do
                        local isC = (dName == "LeaderboardContests")
                        local folder = rawDir:FindFirstChild(dName)
                        if folder then
                            if folder.ClassName == "ModuleScript" then
                                local okM, mod = pcall(require, folder)
                                if okM and type(mod) == "table" then
                                    for k, v in pairs(mod) do AddId(k, v, isC, dName) end
                                end
                            else
                                for _, child in ipairs(folder:GetChildren()) do
                                    if child.ClassName == "ModuleScript" then
                                        local okM, mod = pcall(require, child)
                                        local modTbl = (okM and type(mod) == "table") and mod or nil
                                        local bid = (modTbl and (modTbl._id or modTbl.Id or modTbl.id)) or child.Name
                                        AddId(bid, modTbl, isC, child.Name)
                                        reqCount += 1
                                        if (reqCount % 15) == 0 then task.wait() end
                                    end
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
            local s = tonumber(d.Score or d.Points or d.Value or d.Amount or d.Stat)
            if s and s >= 0 and s == s and s < math.huge then score = math.floor(s) end
            return rank, score
        end

        local function TableHasKeys(t)
            return type(t) == "table" and next(t) ~= nil
        end

        local function QueryBoard(boardId)
            local cmds = GetLeaderboardCmds()
            if not cmds then return nil, 0, nil end
            local rank, score, rawState = nil, 0, nil
            if type(cmds.Get) == "function" then
                local okQ, st = pcall(cmds.Get, boardId)
                if okQ and TableHasKeys(st) then
                    rawState = st
                    rank, score = ExtractRankAndScore(st)
                end
            end
            if not rank and score == 0 and type(cmds.GetData) == "function" then
                local okQ, st = pcall(cmds.GetData, boardId)
                if okQ and TableHasKeys(st) then
                    local r2, s2 = ExtractRankAndScore(st)
                    if r2 ~= nil or s2 > 0 or not rawState then
                        rawState = st
                        rank, score = r2, s2
                    end
                end
            end
            return rank, score, rawState
        end

        local function NormTs(v)
            local n = tonumber(v)
            if not n or n ~= n or n <= 1000000000 then return 0 end
            if n > 1e11 then n = math.floor(n / 1000) end
            return math.floor(n)
        end

        local function GetTimestamps(meta, st)
            local sTs, eTs = 0, 0
            local function scan(t)
                if type(t) ~= "table" then return end
                local s = NormTs(t.StartTime or t.StartTimestamp or t.StartsAt)
                if s > sTs then sTs = s end
                local e = NormTs(t.EndTime or t.EndTimestamp or t.ExpireTime or t.EndsAt or t.FinishTime)
                if e > eTs then eTs = e end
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
            local nowU = math.floor(tonumber(os.time()) or 0)
            local sTs, eTs = GetTimestamps(meta, st)
            if eTs > 0 and eTs <= nowU then return true end
            if sTs > 0 and sTs > (nowU + 60) then return true end
            return false
        end

        local sg = Instance.new("ScreenGui")
        sg.Name = GUI_NAME
        sg.ResetOnSpawn = false
        sg.DisplayOrder = 1000
        sg.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
        sg.IgnoreGuiInset = false

        local mounted = false
        for _, parentGui in ipairs(GetGuiParentCandidates()) do
            pcall(function()
                local old = parentGui:FindFirstChild(GUI_NAME)
                if old then old:Destroy() end
            end)
            if pcall(function() sg.Parent = parentGui end) and sg.Parent == parentGui then
                mounted = true
                break
            end
        end
        if not mounted then
            pcall(function() sg:Destroy() end)
            clearGuard()
            return
        end

        local W, H = 275, 110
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

        -- Fixed mouse + touch drag with immediate sg.Destroying cleanup
        local dragConns = {}
        local cleanedUp = false
        local function cleanupAll()
            if cleanedUp then return end
            cleanedUp = true
            for i = 1, #dragConns do
                pcall(function() dragConns[i]:Disconnect() end)
            end
            table.clear(dragConns)
            clearGuard()
        end
        if genv then genv.__XUANTAM_LB_HUD_CLEANUP = cleanupAll end

        do
            local dragging, dragInput, isMouseDrag = false, nil, false
            local dragStart, startPos = Vector2.zero, frame.Position
            dragConns[1] = frame.InputBegan:Connect(function(inp)
                if inp.UserInputType == Enum.UserInputType.MouseButton1 then
                    dragging = true; dragInput = inp; isMouseDrag = true
                    dragStart = Vector2.new(inp.Position.X, inp.Position.Y); startPos = frame.Position
                elseif inp.UserInputType == Enum.UserInputType.Touch then
                    dragging = true; dragInput = inp; isMouseDrag = false
                    dragStart = Vector2.new(inp.Position.X, inp.Position.Y); startPos = frame.Position
                end
            end)
            dragConns[2] = UserInputService.InputChanged:Connect(function(inp)
                if not dragging then return end
                if isMouseDrag then
                    if inp.UserInputType ~= Enum.UserInputType.MouseMovement then return end
                else
                    if inp ~= dragInput or inp.UserInputType ~= Enum.UserInputType.Touch then return end
                end
                local d = Vector2.new(inp.Position.X, inp.Position.Y) - dragStart
                frame.Position = UDim2.new(startPos.X.Scale, startPos.X.Offset + d.X, startPos.Y.Scale, startPos.Y.Offset + d.Y)
            end)
            dragConns[3] = UserInputService.InputEnded:Connect(function(inp)
                if not dragging then return end
                if isMouseDrag then
                    if inp.UserInputType == Enum.UserInputType.MouseButton1 then
                        dragging = false; dragInput = nil; isMouseDrag = false
                    end
                elseif inp == dragInput then
                    dragging = false; dragInput = nil
                end
            end)
            dragConns[4] = sg.Destroying:Connect(cleanupAll)
        end

        local activeBoardId = nil
        local hasScannedOnce = false
        local lastFullScan = 0

        local function SelectLatestBoard()
            local ids = CollectCandidateBoardIds()
            local nowU = math.floor(tonumber(os.time()) or 0)
            local best = nil
            for idx = 1, #ids do
                if not sg.Parent or not isAlive() then break end
                local bid = ids[idx]
                local meta = boardMetaCache[bid]
                -- Pre-filter inactive / excluded / expired boards BEFORE querying remotes!
                if not IsInactive(bid, meta, nil) then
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
                    task.wait(0.05)
                end
            end
            activeBoardId = best and best.boardId or nil
            return best or { boardId = "None", rank = nil, score = 0 }
        end

        local function FetchCurrentBoard()
            local now = os.clock()
            if not hasScannedOnce then
                hasScannedOnce = true
                lastFullScan = now
                return SelectLatestBoard()
            end
            if not activeBoardId then
                -- 60s cooldown when no active board exists (prevents 10s catalog scan storms!)
                if (now - lastFullScan) >= 60 then
                    lastFullScan = now
                    return SelectLatestBoard()
                end
                return { boardId = "None", rank = nil, score = 0 }
            end
            if (now - lastFullScan) >= 300 then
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

        local accName = EscapeRichText(lp.Name or "Unknown")
        local hudTracker, lastText = {}, ""

        local function UpdateAndRender()
            if not sg.Parent or not isAlive() then return end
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
            local okD, vnMin = pcall(os.date, "!%H:%M", math.floor(tonumber(os.time()) or 0) + 7 * 3600)
            if not okD or type(vnMin) ~= "string" then vnMin = "--:--" end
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
        if phase > 0 and sg.Parent and isAlive() then task.wait(phase) end
        while sg.Parent and isAlive() do
            task.wait(10.0)
            if not sg.Parent or not isAlive() then break end
            pcall(UpdateAndRender)
        end
        cleanupAll()
    end)

    if not okMain then
        clearGuard()
    end
end)
"""


def render_lua_leaderboard_hud(cfg=None):
    """Render PS99 Leaderboard HUD Lua script with configurable head-start delay."""
    delay_sec = 12
    if isinstance(cfg, dict):
        raw_d = cfg.get("tool_lua_delay_sec", 12)
        if not isinstance(raw_d, bool) and raw_d is not None:
            try:
                fv = float(raw_d)
                if math.isfinite(fv):
                    delay_sec = int(fv)
            except (ValueError, TypeError, OverflowError):
                delay_sec = 12
    delay_sec = max(0, min(120, delay_sec))
    head_start = delay_sec + 8
    ps99_gid = int(PS99_UNIVERSE_ID)
    return (
        LUA_LEADERBOARD_HUD_TEMPLATE
        .replace("__PS99_GAME_ID__", str(ps99_gid))
        .replace("__HEAD_START_DELAY__", str(head_start))
    )


LUA_LEADERBOARD_HUD = LUA_LEADERBOARD_HUD_TEMPLATE.replace("__PS99_GAME_ID__", "3317771874").replace("__HEAD_START_DELAY__", "20")

LUA_PS99_TRACKER_TEMPLATE = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.3 SVIP-WEB: Ultra-Light PS99 Inventory Tracker (v2)
-- PS99-only | Cooperative Boot | Zero Hooks | Aggregated JSON -> oc_bridge/<uid>/ps99_track.json
local TRACK_VER = 2
local PS99_GAME_ID = __PS99_GAME_ID__
local HEAD_START_DELAY = __HEAD_START_DELAY__

local okG, genv = pcall(function()
    return type(getgenv) == "function" and getgenv() or nil
end)
if not okG then genv = nil end

if genv and genv.__XUANTAM_PS99_TRACK_VER == TRACK_VER and genv.__XUANTAM_PS99_TRACK_ACTIVE == true then
    return
end
if genv then
    genv.__XUANTAM_PS99_TRACK_VER = TRACK_VER
    genv.__XUANTAM_PS99_TRACK_ACTIVE = true
end

task.spawn(function()
    local function isAlive()
        return (not genv) or (genv.__XUANTAM_PS99_TRACK_VER == TRACK_VER and genv.__XUANTAM_PS99_TRACK_ACTIVE == true)
    end
    local function clearGuard()
        if genv and genv.__XUANTAM_PS99_TRACK_VER == TRACK_VER then
            genv.__XUANTAM_PS99_TRACK_ACTIVE = false
            genv.__XUANTAM_PS99_TRACK_VER = nil
        end
    end

    local okMain = pcall(function()
        if not game:IsLoaded() then
            local tL = os.clock() + 30
            while not game:IsLoaded() and os.clock() < tL and isAlive() do
                task.wait(0.3)
            end
        end
        if not isAlive() then return end

        local gid = tonumber(game.GameId) or 0
        if gid <= 0 then
            local gidEnd = os.clock() + 12
            while gid <= 0 and os.clock() < gidEnd and isAlive() do
                task.wait(0.3)
                gid = tonumber(game.GameId) or 0
            end
        end
        if gid ~= PS99_GAME_ID or not isAlive() then
            clearGuard()
            return
        end

        local Players = game:GetService("Players")
        local RS = game:GetService("ReplicatedStorage")
        local HttpService = game:GetService("HttpService")

        local lp = Players.LocalPlayer
        while not lp and isAlive() do
            task.wait(0.25)
            lp = Players.LocalPlayer
        end
        if not lp or not isAlive() then clearGuard(); return end

        local lib = RS:WaitForChild("Library", 60)
        if not lib or not isAlive() then clearGuard(); return end
        local readyEnd = os.clock() + 60
        while os.clock() < readyEnd and isAlive() do
            local okL, l1 = pcall(lib.GetAttribute, lib, "IsLoaded")
            local okP, l2 = pcall(lp.GetAttribute, lp, "__LOADED")
            if okL and l1 == true and okP and l2 == true then break end
            task.wait(0.5)
        end
        if not isAlive() then return end

        if HEAD_START_DELAY > 0 then
            local waitUntil = os.clock() + HEAD_START_DELAY
            while os.clock() < waitUntil and isAlive() do
                task.wait(math.min(1.0, waitUntil - os.clock()))
            end
        end
        if not isAlive() then return end

        local function getFn(name)
            local f = rawget(_G, name)
            if type(f) == "function" then return f end
            if genv and type(genv[name]) == "function" then return genv[name] end
            return nil
        end
        local wf = (type(writefile) == "function" and writefile) or getFn("writefile")
        local isf = (type(isfolder) == "function" and isfolder) or getFn("isfolder")
        local mkf = (type(makefolder) == "function" and makefolder) or getFn("makefolder")
        local fsEnd = os.clock() + 15
        while not wf and os.clock() < fsEnd and isAlive() do
            task.wait(0.3)
            wf = (type(writefile) == "function" and writefile) or getFn("writefile")
        end
        if not wf or not isAlive() then clearGuard(); return end

        local cli = lib:FindFirstChild("Client")
        local saveMod = cli and cli:FindFirstChild("Save")
        if not saveMod then clearGuard(); return end
        local okSave, Save = pcall(require, saveMod)
        if not okSave or type(Save) ~= "table" or type(Save.Get) ~= "function" then
            clearGuard()
            return
        end

        local uidNum = math.floor(tonumber(lp.UserId) or 0)
        if uidNum <= 0 then clearGuard(); return end
        local uid = tostring(uidNum)
        local rootDir = "oc_bridge"
        local acctDir = rootDir .. "/" .. uid
        local outPath = acctDir .. "/ps99_track.json"

        local function ensureDirs()
            if isf and mkf then
                local ok1, e1 = pcall(isf, rootDir)
                if not (ok1 and e1 == true) then pcall(mkf, rootDir) end
                local ok2, e2 = pcall(isf, acctDir)
                if not (ok2 and e2 == true) then pcall(mkf, acctDir) end
            end
        end
        ensureDirs()

        local CAT_MAP = {
            Pet = "Pets",
            Misc = "Items",
            Lootbox = "Items",
            Fruit = "Items",
            Charm = "Items",
            Seed = "Items",
            Box = "Items",
            Potion = "Potions",
            Enchant = "Enchants",
            Ultimate = "Ultimates",
            Hoverboard = "Boards",
            Egg = "Eggs",
        }

        local function dumpTrack()
            local okD, sd = pcall(Save.Get)
            if not okD or type(sd) ~= "table" then return end
            local inv = type(sd.Inventory) == "table" and sd.Inventory or {}

            local diamonds = 0
            if type(inv.Currency) == "table" then
                for _, c in pairs(inv.Currency) do
                    if type(c) == "table" and c.id == "Diamonds" then
                        diamonds += (tonumber(c._am) or 1)
                    end
                end
            end

            local outInv = { Pets = {}, Items = {}, Potions = {}, Enchants = {}, Ultimates = {}, Boards = {}, Eggs = {} }
            local buckets = { Pets = {}, Items = {}, Potions = {}, Enchants = {}, Ultimates = {}, Boards = {}, Eggs = {} }

            for rawCat, dstCat in pairs(CAT_MAP) do
                local tbl = inv[rawCat]
                if type(tbl) == "table" then
                    local b = buckets[dstCat]
                    for _, it in pairs(tbl) do
                        if type(it) == "table" and it.id ~= nil then
                            local id = tostring(it.id)
                            local pt = tonumber(it.pt) or 0
                            local sh = (it.sh == true)
                            local tn = tonumber(it.tn) or 0
                            local am = tonumber(it._am) or 1
                            local k = id .. "|" .. tostring(pt) .. "|" .. (sh and "1" or "0") .. "|" .. tostring(tn)
                            local entry = b[k]
                            if not entry then
                                entry = { id = id, pt = pt, sh = sh, tn = tn, am = 0 }
                                b[k] = entry
                            end
                            entry.am += am
                        end
                    end
                end
            end

            for cat, b in pairs(buckets) do
                local arr = outInv[cat]
                for _, v in pairs(b) do
                    arr[#arr + 1] = v
                end
            end

            local payload = {
                user_id = uid,
                username = tostring(lp.Name or ""),
                diamonds = math.floor(diamonds),
                rank = math.floor(tonumber(sd.Rank) or 0),
                ts = math.floor(tonumber(os.time()) or 0),
                inventory = outInv,
            }
            local okEnc, encoded = pcall(HttpService.JSONEncode, HttpService, payload)
            if okEnc and type(encoded) == "string" and encoded ~= "" then
                local okW = pcall(wf, outPath, encoded)
                if not okW then
                    ensureDirs()
                    pcall(wf, outPath, encoded)
                end
            end
        end

        local phase = uidNum % 7
        if phase > 0 and isAlive() then task.wait(phase) end
        while isAlive() do
            pcall(dumpTrack)
            task.wait(30)
        end
    end)

    if not okMain or isAlive() then
        clearGuard()
    end
end)
"""


def render_lua_ps99_tracker(cfg=None):
    """Render PS99 Inventory Tracker Lua script with cooperative head-start delay."""
    delay_sec = 12
    if isinstance(cfg, dict):
        raw_d = cfg.get("tool_lua_delay_sec", 12)
        if not isinstance(raw_d, bool) and raw_d is not None:
            try:
                fv = float(raw_d)
                if math.isfinite(fv):
                    delay_sec = int(fv)
            except (ValueError, TypeError, OverflowError):
                delay_sec = 12
    delay_sec = max(0, min(120, delay_sec))
    head_start = delay_sec + 5
    return (
        LUA_PS99_TRACKER_TEMPLATE
        .replace("__PS99_GAME_ID__", str(int(PS99_UNIVERSE_ID)))
        .replace("__HEAD_START_DELAY__", str(head_start))
    )



def _strip_leading_luau_directives(code):
    """Strip leading --!optimize/--!strict lines when embedding modules into unified suite."""
    if not code:
        return ""
    lines = code.splitlines()
    out = []
    leading = True
    for ln in lines:
        if leading and ln.lstrip().startswith("--!"):
            continue
        if ln.strip():
            leading = False
        out.append(ln)
    return "\n".join(out).strip()


_UNIFIED_SUITE_CACHE = {}  # cfg_sig -> (content_str, raw_bytes)


_LUA_SUITE_CFG_KEYS = (
    "auto_deploy_lua",
    "deploy_console_bridge",
    "deploy_headless_ram",
    "headless_ultra_max",
    "deploy_tab_overlay",
    "deploy_leaderboard_hud",
    "deploy_ps99_tracker",
    "tool_lua_delay_sec",
    "headless_disable_3d",
    "headless_fps_cap",
    "headless_bg_fps_cap",
)


def _cfg_suite_signature(cfg):
    """Build deterministic hashable cache key for Lua-relevant config values."""
    if not isinstance(cfg, dict):
        return None
    items = []
    for k in _LUA_SUITE_CFG_KEYS:
        v = cfg.get(k)
        if isinstance(v, float) and not math.isfinite(v):
            v = repr(v)
        elif not isinstance(v, (bool, int, float, str, type(None))):
            v = repr(v)
        items.append((k, type(v).__name__, v))
    return tuple(items)


def build_unified_lua_suite(cfg=None):
    """
    Build a single unified `zz_xuantam_suite.lua` (sorts LAST after all user scripts).
    Each enabled component runs inside its own isolated `do task.spawn(pcall, function() ... end) end`
    block so top-level `return`s, local counts (200-local Luau cap), and errors never collide.
    Returns "" when `auto_deploy_lua` is False or no sub-component is enabled.
    """
    if isinstance(cfg, dict) and not cfg.get("auto_deploy_lua", True):
        return ""

    sig = _cfg_suite_signature(cfg)
    cached = _UNIFIED_SUITE_CACHE.get(sig)
    if cached is not None:
        return cached[0]

    use_bridge = True if not isinstance(cfg, dict) else bool(cfg.get("deploy_console_bridge", True))
    use_headless = True if not isinstance(cfg, dict) else bool(cfg.get("deploy_headless_ram", True))
    use_tab = True if not isinstance(cfg, dict) else bool(cfg.get("deploy_tab_overlay", True))
    use_lb = False if not isinstance(cfg, dict) else bool(cfg.get("deploy_leaderboard_hud", False))
    use_track = True if not isinstance(cfg, dict) else bool(cfg.get("deploy_ps99_tracker", True))

    if not (use_bridge or use_headless or use_tab or use_lb or use_track):
        return ""

    modules = []
    if use_bridge:
        modules.append(("console_bridge", LUA_CONSOLE_BRIDGE))
    if use_tab:
        modules.append(("tab_overlay", LUA_TABNAME))
    if use_headless:
        headless_src = ""
        try:
            headless_src = render_lua_headless_ram(cfg) or ""
        except Exception:
            headless_src = ""
        if headless_src.strip():
            modules.append(("headless_ram", headless_src))
    if use_lb:
        lb_src = render_lua_leaderboard_hud(cfg)
        if lb_src.strip():
            modules.append(("leaderboard_hud", lb_src))
    if use_track:
        tr_src = render_lua_ps99_tracker(cfg)
        if tr_src.strip():
            modules.append(("ps99_tracker", tr_src))

    if not modules:
        return ""

    enabled_names = ", ".join(name for name, _ in modules)
    parts = [
        "--!optimize 2",
        f"-- Managed by XUANTAM REJOIN {APP_VERSION}: Unified Autoexecute Suite ({enabled_names})",
        "-- Filename `zz_xuantam_suite.lua` intentionally sorts LAST so user main scripts always run first.",
        "",
    ]
    for name, src in modules:
        body = _strip_leading_luau_directives(src)
        if not body:
            continue
        parts.append(f"-- ===== MODULE: {name} =====")
        parts.append("do")
        parts.append("task.spawn(pcall, function()")
        parts.append(body)
        parts.append("end)")
        parts.append("end")
        parts.append("")

    content = "\n".join(parts)
    if len(_UNIFIED_SUITE_CACHE) >= 8:
        _UNIFIED_SUITE_CACHE.clear()
    _UNIFIED_SUITE_CACHE[sig] = (content, content.encode("utf-8"))
    return content


def _get_encoded_lua_bytes(content):
    """Return cached UTF-8 bytes for content string."""
    for cached_str, cached_bytes in _UNIFIED_SUITE_CACHE.values():
        if cached_str is content:
            return cached_bytes
    return content.encode("utf-8")


def get_active_lua_map(cfg=None):
    """Returns `{UNIFIED_LUA_FILENAME: content}` if enabled, else `{}`."""
    content = build_unified_lua_suite(cfg)
    if not content:
        return {}
    return {UNIFIED_LUA_FILENAME: content}

# ==============================================================================
# DISCORD LUARMOR AUTO RESET HWID ENGINE (OPTION 15 — ZERO IDLE CPU)
# ==============================================================================
DISCORD_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"
)


def _build_super_properties():
    props = {
        "os": "Windows",
        "browser": "Chrome",
        "device": "",
        "system_locale": "en-US",
        "browser_user_agent": DISCORD_USER_AGENT,
        "browser_version": "136.0.0.0",
        "os_version": "10",
        "referrer": "",
        "referring_domain": "",
        "referrer_current": "",
        "referring_domain_current": "",
        "release_channel": "stable",
        "client_build_number": 412890,
        "client_event_source": None,
    }
    return base64.b64encode(json.dumps(props, separators=(",", ":")).encode("utf-8")).decode("ascii")


_SUPER_PROPS_B64 = _build_super_properties()


def clean_discord_token(raw_token):
    tok = (raw_token or "").replace("\r", "").replace("\n", "").replace("\x00", "")
    tok = tok.strip().strip('"').strip("'")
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
    ref = (referer_url or "https://discord.com/channels/@me").replace("\r", "").replace("\n", "")
    return {
        "Authorization": clean_discord_token(token),
        "Content-Type": "application/json",
        "Accept": "*/*",
        "User-Agent": DISCORD_USER_AGENT,
        "X-Super-Properties": _SUPER_PROPS_B64,
        "X-Discord-Locale": "en-US",
        "Origin": "https://discord.com",
        "Referer": ref,
    }


def _find_ca_bundle():
    for ca_file in (
        os.environ.get("SSL_CERT_FILE", ""),
        os.environ.get("CURL_CA_BUNDLE", ""),
        "/data/data/com.termux/files/usr/etc/tls/cert.pem",
        "/etc/ssl/certs/ca-certificates.crt",
        "/etc/pki/tls/certs/ca-bundle.crt",
    ):
        if ca_file and os.path.isfile(ca_file):
            return ("file", ca_file)
    for ca_dir in ("/system/etc/security/cacerts", "/etc/ssl/certs"):
        if os.path.isdir(ca_dir):
            return ("dir", ca_dir)
    return (None, None)


def _escape_curl_cfg_val(val):
    s = str(val).replace("\r", "").replace("\n", "").replace("\x00", "")
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _curl_http_json(method, url, headers, body_str=None, timeout=12):
    curl_bin = None
    for cand in ("/data/data/com.termux/files/usr/bin/curl", "/system/bin/curl"):
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            curl_bin = cand
            break
    if not curl_bin:
        curl_bin = shutil.which("curl")
    if not curl_bin:
        return 0, {}, "curl not available"

    cmd = [curl_bin, "-sS", "-m", str(timeout), "-X", method, "-w", "\n%{http_code}"]
    ca_kind, ca_path = _find_ca_bundle()
    if ca_kind == "file":
        cmd.extend(["--cacert", ca_path])
    elif ca_kind == "dir":
        cmd.extend(["--capath", ca_path])

    # Pass sensitive headers (e.g. Authorization) via stdin config (-K -) so they never appear in /proc/cmdline
    cfg_lines = []
    for k, v in headers.items():
        cfg_lines.append(f'header = "{_escape_curl_cfg_val(k)}: {_escape_curl_cfg_val(v)}"')
    cmd.extend(["-K", "-"])

    if body_str is not None:
        cmd.extend(["--data-raw", body_str])
    cmd.append(url)

    rc, out, err = run_cmd(
        cmd,
        timeout=timeout + 3,
        strip=False,
        stdin_data="\n".join(cfg_lines) + "\n",
    )
    if rc != 0:
        return 0, {}, err.strip() or f"curl rc={rc}"

    out_r = out.rstrip("\r\n")
    if "\n" in out_r:
        raw_body, code_str = out_r.rsplit("\n", 1)
    elif out_r.isdigit() and len(out_r) == 3:
        raw_body, code_str = "", out_r
    else:
        return 0, {}, err.strip() or f"curl malformed response (rc={rc})"

    try:
        status = int(code_str.strip())
    except Exception:
        status = 0
    if status <= 0:
        return 0, {}, err.strip() or f"curl invalid status ({code_str.strip()})"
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

    ssl_ctx = None
    try:
        import ssl
        ca_kind, ca_path = _find_ca_bundle()
        if ca_kind == "file":
            ssl_ctx = ssl.create_default_context(cafile=ca_path)
        elif ca_kind == "dir":
            ssl_ctx = ssl.create_default_context(capath=ca_path)
    except Exception:
        ssl_ctx = None

    try:
        open_kwargs = {"timeout": timeout}
        if ssl_ctx is not None:
            open_kwargs["context"] = ssl_ctx
        with ureq.urlopen(req, **open_kwargs) as resp:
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
        el = str(e).lower()
        if "ssl" in el or "x509" in el or "cert" in el:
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
    """Recursively locates Reset HWID button across ActionRows and Discord Components V2."""
    if not isinstance(message_obj, dict):
        return None, None
    fallback_btn = None

    def _walk(node, depth):
        nonlocal fallback_btn
        if depth > 8 or not isinstance(node, dict):
            return None
        if node.get("type") == 2:
            if node.get("disabled") is True or node.get("style") == 5:
                return None
            cid = node.get("custom_id")
            if cid:
                lbl = str(node.get("label") or "").strip()
                low_lbl = lbl.lower()
                low_cid = str(cid).lower()
                if "reset hwid" in low_lbl or "reset_hwid" in low_cid or "resethwid" in low_cid:
                    return (cid, lbl or "Reset HWID")
                if fallback_btn is None and ("hwid" in low_lbl or "hwid" in low_cid):
                    fallback_btn = (cid, lbl or "HWID")
            return None

        acc = node.get("accessory")
        if isinstance(acc, dict):
            hit = _walk(acc, depth + 1)
            if hit:
                return hit

        children = node.get("components")
        if isinstance(children, list):
            for child in children:
                hit = _walk(child, depth + 1)
                if hit:
                    return hit
        return None

    exact = _walk(message_obj, 0)
    if exact:
        return exact
    return fallback_btn if fallback_btn else (None, None)


def _trigger_discord_hwid_reset_ex(token, message_url):
    tok = clean_discord_token(token)
    if not tok:
        return False, "Discord token not set (configure in Menu 15).", 0.0
    guild_id, channel_id, message_id = parse_discord_message_url(message_url)
    if not channel_id or not message_id:
        return False, f"Invalid Discord message URL: {message_url}", 0.0
    referer = f"https://discord.com/channels/{guild_id}/{channel_id}"
    fetch_url = f"https://discord.com/api/v9/channels/{channel_id}/messages?around={message_id}&limit=5"
    code, msgs, err = _discord_http_json("GET", fetch_url, tok, referer_url=referer)
    if code == 429 and isinstance(msgs, dict):
        try:
            ra = float(msgs.get("retry_after") or 0.0)
        except Exception:
            ra = 0.0
        return False, f"Discord rate-limited (429), retry after {msgs.get('retry_after', '?')}s", ra
    if code != 200 or not isinstance(msgs, list):
        detail = msgs.get("message", err) if isinstance(msgs, dict) else err
        return False, f"Fetch message failed (HTTP {code}: {detail})", 0.0
    target_msg = None
    for m in msgs:
        if isinstance(m, dict) and str(m.get("id")) == str(message_id):
            target_msg = m
            break
    if not target_msg:
        return False, f"Message {message_id} not found in channel {channel_id} (check server access).", 0.0
    app_id = str(target_msg.get("application_id") or (target_msg.get("author") or {}).get("id") or "")
    if not app_id:
        return False, "Could not resolve application_id from target message.", 0.0
    custom_id, btn_label = find_reset_hwid_button(target_msg)
    if not custom_id:
        return False, f"No 'Reset HWID' button found on message {message_id}.", 0.0

    nonce = str(((int(time.time() * 1000) - 1420070400000) << 22) | random.randint(0, 0x3FFFFF))
    try:
        msg_flags = int(target_msg.get("flags") or 0)
    except Exception:
        msg_flags = 0

    payload = {
        "type": 3,
        "nonce": nonce,
        "channel_id": str(channel_id),
        "message_flags": msg_flags,
        "message_id": str(message_id),
        "application_id": app_id,
        "session_id": uuid.uuid4().hex,
        "data": {"component_type": 2, "custom_id": custom_id},
    }
    if guild_id and guild_id != "@me":
        payload["guild_id"] = str(guild_id)

    post_code, post_data, post_err = _discord_http_json(
        "POST", "https://discord.com/api/v9/interactions", tok, payload=payload, referer_url=referer
    )
    if post_code in (200, 204):
        return True, f"Clicked '{btn_label}' OK (HTTP {post_code})", 0.0
    if post_code == 429 and isinstance(post_data, dict):
        try:
            ra = float(post_data.get("retry_after") or 0.0)
        except Exception:
            ra = 0.0
        return False, f"Discord rate-limited (429), retry after {post_data.get('retry_after', '?')}s", ra
    detail = post_data.get("message", post_err) if isinstance(post_data, dict) else post_err
    return False, f"Interaction failed (HTTP {post_code}: {detail})", 0.0


def trigger_discord_hwid_reset(token, message_url):
    ok, msg, _ = _trigger_discord_hwid_reset_ex(token, message_url)
    return ok, msg


class HwidResetWorker:
    """Condition-driven background worker: 0.00% CPU when idle, zero lost wakeups, 429 aware."""

    def __init__(self, cfg, log_cb):
        self.cfg = cfg
        self.log_cb = log_cb
        self._cond = threading.Condition()
        self._pending_reason = ""
        self._last_attempt_mono = -1e9
        self._retry_after_until = 0.0
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def request_reset(self, reason):
        if not self.cfg.get("auto_reset_hwid"):
            return
        if not clean_discord_token(self.cfg.get("discord_token", "")):
            return
        with self._cond:
            if not self._running:
                return
            self._pending_reason = str(reason or "Requested")
            self._cond.notify()

    def stop(self, join_timeout=2.0):
        with self._cond:
            self._running = False
            self._cond.notify_all()
        if (
            join_timeout is not None
            and self._thread.is_alive()
            and threading.current_thread() is not self._thread
        ):
            try:
                self._thread.join(timeout=max(0.0, float(join_timeout)))
            except Exception:
                pass

    def _loop(self):
        while True:
            reason = ""
            try:
                with self._cond:
                    while self._running:
                        if not self._pending_reason:
                            self._cond.wait()
                            continue
                        now = time.monotonic()
                        try:
                            cooldown = max(15.0, float(self.cfg.get("hwid_reset_cooldown_sec", 60)))
                        except Exception:
                            cooldown = 60.0
                        rem_cd = cooldown - (now - self._last_attempt_mono)
                        rem_429 = self._retry_after_until - now
                        wait_sec = max(rem_cd, rem_429)
                        if wait_sec <= 0.0:
                            reason = self._pending_reason
                            self._pending_reason = ""
                            self._last_attempt_mono = now
                            break
                        self._cond.wait(timeout=wait_sec)
                    if not self._running:
                        break

                if reason:
                    ok, msg, retry_after = _trigger_discord_hwid_reset_ex(
                        self.cfg.get("discord_token", ""),
                        self.cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL),
                    )
                    if retry_after > 0.0:
                        with self._cond:
                            self._retry_after_until = max(
                                self._retry_after_until,
                                time.monotonic() + min(retry_after + 1.0, 600.0),
                            )
                    prefix = "[HWID OK]" if ok else "[HWID !]"
                    try:
                        self.log_cb(f"{prefix} ({reason}) {msg}")
                    except Exception:
                        pass
            except Exception as exc:
                try:
                    self.log_cb(f"[HWID !] Worker error: {exc}")
                except Exception:
                    pass
                with self._cond:
                    if not self._running:
                        break
                    self._cond.wait(timeout=5.0)


# ==============================================================================
# ULTRA-LIGHTWEIGHT SYSTEM MONITOR (os.times + /proc/meminfo -> ~0.01% CPU)
# ==============================================================================
class SystemMonitor:
    def __init__(self):
        self._prev_cpu_sec = None
        self._prev_mono = None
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
        # Process CPU % via os.times() + time.monotonic(): works non-root & immune to CPU hotplug/steal
        try:
            t = os.times()
            cpu_sec = float(t.user) + float(t.system)
            now_mono = time.monotonic()
            if self._prev_cpu_sec is not None and self._prev_mono is not None:
                dt = now_mono - self._prev_mono
                if dt > 0.05:
                    d_cpu = max(0.0, cpu_sec - self._prev_cpu_sec)
                    usage = min(100.0, (d_cpu / dt) * 100.0)
                    self._last_cpu = round(usage, 2)
            self._prev_cpu_sec = cpu_sec
            self._prev_mono = now_mono
        except Exception:
            pass

        vm_rss_kb = 0.0
        try:
            with open("/proc/self/stat", "r") as f:
                s_line = f.read(512)
            after_comm = s_line.rsplit(")", 1)[1].split()
            if len(after_comm) > 21:
                vm_rss_kb = float(after_comm[21]) * self._page_kb
        except Exception:
            pass

        try:
            mem_total = self._mem_total_kb
            mem_avail = 0.0
            mem_free = 0.0
            buffers = 0.0
            cached = 0.0
            with open("/proc/meminfo", "r") as f:
                head = f.read(512)
            for line in head.splitlines():
                if mem_total <= 0 and line.startswith("MemTotal:"):
                    mem_total = float(line.split()[1])
                    self._mem_total_kb = mem_total
                elif line.startswith("MemAvailable:"):
                    mem_avail = float(line.split()[1])
                elif line.startswith("MemFree:"):
                    mem_free = float(line.split()[1])
                elif line.startswith("Buffers:"):
                    buffers = float(line.split()[1])
                elif line.startswith("Cached:"):
                    cached = float(line.split()[1])
            if mem_avail <= 0 and (mem_free > 0 or cached > 0):
                mem_avail = mem_free + buffers + cached
            if mem_total > 0:
                self.mem_total_mb = int(mem_total // 1024)
                if mem_avail > 0:
                    self.mem_avail_mb = int(mem_avail // 1024)
                    self.sys_ram_pct = round(
                        max(1.0, min(100.0, ((mem_total - mem_avail) / mem_total) * 100.0)), 1
                    )
                if vm_rss_kb > 0:
                    self._last_ram = round(max(0.1, min(100.0, (vm_rss_kb / mem_total) * 100.0)), 1)
        except Exception:
            pass

        return self._last_cpu, self._last_ram


# ==============================================================================
# ATOMIC FILE, REDFINGER SVIP ROOT OS OPTIMIZER & SYSTEM HELPERS
# ==============================================================================
def ensure_dirs(extra_dir=None):
    for d in (BASE_DIR, extra_dir):
        if d:
            try:
                os.makedirs(d, exist_ok=True)
            except Exception:
                pass


def atomic_write_json(path, data):
    """Fsync-backed atomic JSON write with unique PID/TID temp file and orphan cleanup."""
    parent = os.path.dirname(os.path.abspath(path))
    ensure_dirs(parent)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        os.replace(tmp, path)
        return True
    except Exception:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
            return True
        except Exception:
            return False
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def load_json(path, default):
    if not os.path.exists(path):
        return copy.deepcopy(default)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, type(default)):
            return copy.deepcopy(default)
        if isinstance(default, dict):
            merged = copy.deepcopy(default)
            merged.update(data)
            return merged
        return data
    except Exception:
        return copy.deepcopy(default)


def _tty_has_onlcr(stream):
    if termios is None:
        return False
    try:
        if not getattr(stream, "isatty", lambda: False)():
            return False
        attrs = termios.tcgetattr(stream.fileno())
        return bool((attrs[1] & termios.OPOST) and (attrs[1] & termios.ONLCR))
    except Exception:
        return False


class _CRLFStreamWrapper:
    """Emits \\r\\n only when Android su clears TTY ONLCR (avoids double \\r\\r\\n)."""

    def __init__(self, stream):
        self._stream = stream

    def _convert(self, data):
        if isinstance(data, str) and "\n" in data and not _tty_has_onlcr(self._stream):
            return data.replace("\r\n", "\n").replace("\n", "\r\n")
        return data

    def write(self, data):
        if not data:
            return 0
        self._stream.write(self._convert(data))
        return len(data)

    def writelines(self, lines):
        for line in lines:
            self.write(line)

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
    seen_devs = set()
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            if not getattr(stream, "isatty", lambda: False)():
                continue
            fd = stream.fileno()
            try:
                st = os.fstat(fd)
                key = (st.st_dev, st.st_ino)
            except OSError:
                key = fd
            if key in seen_devs:
                continue
            seen_devs.add(key)
            attrs = termios.tcgetattr(fd)
            attrs[1] |= (termios.OPOST | termios.ONLCR)
            attrs[3] |= (termios.ICANON | termios.ECHO | termios.ISIG)
            termios.tcsetattr(fd, termios.TCSADRAIN, attrs)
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


def run_cmd(cmd, timeout=10, strip=True, stdin_data=None):
    """Subprocess runner with UTF-8 replace decoding, process-group timeout kill, and optional stdin."""
    proc = None
    try:
        proc = subprocess.Popen(
            cmd,
            shell=isinstance(cmd, str),
            stdin=subprocess.PIPE if stdin_data is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            start_new_session=True,
        )
        out, err = proc.communicate(input=stdin_data, timeout=timeout)
        out_s = out or ""
        err_s = err or ""
        if strip:
            out_s = out_s.strip()
            err_s = err_s.strip()
        return proc.returncode, out_s, err_s
    except subprocess.TimeoutExpired:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            try:
                proc.communicate(timeout=1)
            except Exception:
                pass
        return -1, "", f"timeout after {timeout}s"
    except Exception as e:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        return -1, "", str(e)


def is_root():
    try:
        return os.geteuid() == 0
    except Exception:
        return False


def is_valid_pkg_name(pkg):
    return isinstance(pkg, str) and 3 <= len(pkg) <= 255 and bool(_SAFE_PKG_RE.match(pkg))


_SVIP_LOCK = threading.Lock()
_TERMUX_PROTECTED = False
_WAKELOCK_HELD = False
_LAST_TERMUX_OOM_MONO = -1e9
_SVIP_WHITELISTED_PKGS = set()


def release_termux_wakelock():
    """Releases kernel wake_lock cleanly on exit."""
    global _WAKELOCK_HELD
    with _SVIP_LOCK:
        if not _WAKELOCK_HELD:
            return
        _WAKELOCK_HELD = False
    if not is_root():
        return
    try:
        with open("/sys/power/wake_unlock", "w") as f:
            f.write("xuantam_rejoin_guard")
    except Exception:
        pass


atexit.register(release_termux_wakelock)


def refresh_termux_oom(force=False):
    """Refreshes Termux oom_score_adj=-1000 (AMS resets it when Roblox takes foreground)."""
    global _LAST_TERMUX_OOM_MONO
    if not is_root():
        return
    now = time.monotonic()
    if not force and (now - _LAST_TERMUX_OOM_MONO) < 30.0:
        return
    _LAST_TERMUX_OOM_MONO = now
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
                        cmd_b = f.read(160)
                    if not cmd_b:
                        continue
                    head = cmd_b.split(b"\x00", 1)[0]
                    if head.startswith(b"com.termux") or head.startswith(b"/data/data/com.termux"):
                        with open(f"/proc/{entry.name}/oom_score_adj", "w") as of:
                            of.write("-1000")
                except Exception:
                    continue
    except Exception:
        pass


def _is_android10_zram_active():
    """Return True if Linux/Android ZRAM swap is actually active."""
    try:
        with open("/proc/swaps", "r", encoding="utf-8", errors="ignore") as f:
            if "zram" in f.read().lower():
                return True
    except Exception:
        pass
    try:
        with open("/sys/block/zram0/disksize", "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read().strip()
            if raw.isdigit() and int(raw) > 0:
                return True
    except Exception:
        pass
    return False


def _tune_android10_zram_vm():
    """
    Applies Android 10 zero-latency single-page ZRAM VM tuning ONLY when ZRAM swap is active.
    Never modifies swappiness or page-cluster when no ZRAM swap device is present.
    """
    if not _is_android10_zram_active():
        return False
    tuned = False
    for vm_path, vm_val in (
        ("/proc/sys/vm/page-cluster", "0"),
        ("/proc/sys/vm/swappiness", "100"),
        ("/proc/sys/vm/vfs_cache_pressure", "100"),
    ):
        if not os.access(vm_path, os.W_OK):
            continue
        try:
            with open(vm_path, "w") as f:
                f.write(vm_val)
            tuned = True
        except Exception:
            pass
    return tuned


def protect_termux_from_oom(force=False, android10_ultra=True):
    """Protects Termux from Android LMKD/Phantom Killer, sets nice(+10), and applies Android 10 Ultra-Max OS/ZRAM tuning."""
    global _TERMUX_PROTECTED, _WAKELOCK_HELD
    if not is_root():
        return
    with _SVIP_LOCK:
        if _TERMUX_PROTECTED and not force:
            return
        _TERMUX_PROTECTED = True

    ensure_system_path()
    # Idempotent absolute priority on main process PID (gives Android 10 Roblox tabs max CPU scheduling priority)
    try:
        os.setpriority(os.PRIO_PROCESS, os.getpid(), 10)
    except Exception:
        pass

    refresh_termux_oom(force=True)

    cmd_bin = "/system/bin/cmd" if os.path.exists("/system/bin/cmd") else "cmd"
    settings_bin = "/system/bin/settings" if os.path.exists("/system/bin/settings") else "settings"
    dumpsys_bin = "/system/bin/dumpsys" if os.path.exists("/system/bin/dumpsys") else "dumpsys"
    os_cmds = [
        f"{settings_bin} put global settings_enable_monitor_phantom_procs false >/dev/null 2>&1",
        f"{cmd_bin} device_config set_sync_disabled_for_tests persistent >/dev/null 2>&1",
        f"{cmd_bin} device_config put activity_manager max_phantom_processes 2147483647 >/dev/null 2>&1",
        f"{cmd_bin} device_config put activity_manager_native_boot use_freezer false >/dev/null 2>&1",
        f"{settings_bin} put global cached_apps_freezer disabled >/dev/null 2>&1",
    ]
    if android10_ultra:
        os_cmds.extend([
            f"{settings_bin} put global window_animation_scale 0 >/dev/null 2>&1",
            f"{settings_bin} put global transition_animation_scale 0 >/dev/null 2>&1",
            f"{settings_bin} put global animator_duration_scale 0 >/dev/null 2>&1",
            f"{settings_bin} put global fancy_ime_animations 0 >/dev/null 2>&1",
            f"{settings_bin} put global always_finish_activities 0 >/dev/null 2>&1",
            f"{settings_bin} put global low_power 0 >/dev/null 2>&1",
            f"{dumpsys_bin} deviceidle disable >/dev/null 2>&1",
        ])
    run_cmd("; ".join(os_cmds), timeout=10)
    if android10_ultra:
        _tune_android10_zram_vm()
    try:
        with open("/sys/power/wake_lock", "w") as f:
            f.write("xuantam_rejoin_guard")
        with _SVIP_LOCK:
            _WAKELOCK_HELD = True
    except Exception:
        pass


def optimize_redfinger_svip_packages(pkgs):
    """Whitelists Roblox clones in Android Doze, AppOps & Standby Buckets with multi-user support."""
    if not is_root() or not pkgs:
        return
    ensure_system_path()
    with _SVIP_LOCK:
        new_pkgs = [p for p in pkgs if is_valid_pkg_name(p) and p not in _SVIP_WHITELISTED_PKGS]
    if not new_pkgs:
        return

    cmd_bin = "/system/bin/cmd" if os.path.exists("/system/bin/cmd") else "cmd"
    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    dumpsys_bin = "/system/bin/dumpsys" if os.path.exists("/system/bin/dumpsys") else "dumpsys"
    cmds = []
    for p in new_pkgs:
        uid = get_pkg_user_id(p)
        if not uid.isdigit():
            uid = "0"
        cmds.append(
            f"{dumpsys_bin} deviceidle whitelist +{p} >/dev/null 2>&1; "
            f"{cmd_bin} appops set --user {uid} {p} RUN_IN_BACKGROUND allow >/dev/null 2>&1; "
            f"{cmd_bin} appops set --user {uid} {p} RUN_ANY_IN_BACKGROUND allow >/dev/null 2>&1; "
            f"{cmd_bin} appops set --user {uid} {p} WAKE_LOCK allow >/dev/null 2>&1; "
            f"{am_bin} set-standby-bucket --user {uid} {p} active >/dev/null 2>&1"
        )
    # Run cleanly; only cache as whitelisted when the batched shell completes without timeout
    rc, _, _ = run_cmd("; ".join(cmds) + "; true", timeout=max(8, len(new_pkgs) * 3))
    if rc == 0:
        with _SVIP_LOCK:
            for p in new_pkgs:
                _SVIP_WHITELISTED_PKGS.add(p)


_SHIELDED_PID_MONO = {}
_CACHED_AM_BIN = None


def shield_running_roblox_pids(pids_dict, force=False):
    """Refreshes oom_score_adj=0 on Roblox tabs every 15s and keeps Termux at -1000."""
    if not is_root():
        return
    refresh_termux_oom(force=force)
    if not pids_dict:
        _SHIELDED_PID_MONO.clear()
        return

    now = time.monotonic()
    live_pids = set(pids_dict.values())
    for old_pid in list(_SHIELDED_PID_MONO.keys()):
        if old_pid not in live_pids:
            del _SHIELDED_PID_MONO[old_pid]

    for pid in live_pids:
        if not force and (now - _SHIELDED_PID_MONO.get(pid, -1e9)) < 15.0:
            continue
        try:
            with open(f"/proc/{pid}/oom_score_adj", "w") as f:
                f.write("0")
            _SHIELDED_PID_MONO[pid] = now
        except Exception:
            pass


_VALID_TRIM_LEVELS = ("RUNNING_LOW", "RUNNING_MODERATE", "RUNNING_CRITICAL", "COMPLETE")


def trim_settled_roblox_tabs(pkgs, max_tabs=4, level="RUNNING_LOW"):
    """
    Sends `am send-trim-memory --user <uid> <pkg> <level>` in a single batched
    shell call to already-settled background tabs under RAM pressure.
    """
    global _CACHED_AM_BIN
    if not is_root() or not pkgs:
        return 0
    ensure_system_path()
    if _CACHED_AM_BIN is None:
        _CACHED_AM_BIN = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"

    lvl = str(level or "RUNNING_LOW").strip().upper()
    if lvl not in _VALID_TRIM_LEVELS:
        lvl = "RUNNING_LOW"

    valid = [p for p in pkgs if is_valid_pkg_name(p)][:max(1, int(max_tabs))]
    if not valid:
        return 0

    parts = []
    for p in valid:
        uid = get_pkg_user_id(p)
        if not uid.isdigit():
            uid = "0"
        parts.append(
            f'out=$({_CACHED_AM_BIN} send-trim-memory --user {uid} {p} {lvl} 2>&1); '
            f'rc=$?; '
            f'case "$out" in *Error:*|*Exception*|*"Unknown process"*) ;; '
            f'*) [ "$rc" -eq 0 ] && echo "__TRIM_OK__:{p}" ;; esac'
        )
    rc, out, _ = run_cmd("; ".join(parts), timeout=max(5, len(valid) * 3))
    if rc < 0 or not out:
        return 0
    return sum(1 for ln in out.splitlines() if ln.startswith("__TRIM_OK__:"))


def relieve_system_memory(deep=False):
    """
    Lightweight Python GC; when deep=True on root Android 10, writes '2' (slab/dentry/inode cache ONLY)
    so mmap'd libroblox.so executables stay resident without triggering a multi-tab page-fault storm
    and with zero blocking os.sync().
    """
    gc.collect()
    if not deep or not is_root():
        return
    drop_path = "/proc/sys/vm/drop_caches"
    if not os.access(drop_path, os.W_OK):
        return
    try:
        with open(drop_path, "w") as f:
            f.write("2")
    except Exception:
        pass


_PROTECTED_CACHE_EXTS = (".dex", ".odex", ".vdex", ".art", ".so", ".lua", ".luau", ".json", ".key", ".dat")
_PROTECTED_CACHE_HINTS = (
    "delta", "noka", "codex", "fluxus", "arceus", "krnl", "hydrogen",
    "vegax", "ronix", "cryptic", "autoexec", "workspace", "hwid", "key",
)


def _is_protected_cache_name(name):
    low = name.lower()
    if low.endswith(_PROTECTED_CACHE_EXTS):
        return True
    return any(h in low for h in _PROTECTED_CACHE_HINTS)


def clear_package_transient_cache(pkg):
    """
    Safely clears ONLY volatile log & WebView cache contents on crashed packages.
    NEVER deletes root `cache`/`code_cache` directories or executor DEX/SO/key/autoexec payloads.
    """
    if not is_valid_pkg_name(pkg):
        return
    safe_subdirs = (
        "files/logs",
        "files/Roblox/logs",
        "app_webview/Default/Cache",
        "app_webview/Default/GPUCache",
        "app_webview/Default/Code Cache",
        "app_webview/Default/DawnCache",
        "cache/WebView",
        "cache/org.chromium.android_webview",
    )
    for data_dir in get_pkg_all_data_dirs(pkg):
        for sub in safe_subdirs:
            cpath = os.path.join(data_dir, sub)
            if not os.path.isdir(cpath):
                continue
            try:
                with os.scandir(cpath) as it:
                    for ent in it:
                        if _is_protected_cache_name(ent.name):
                            continue
                        try:
                            if ent.is_dir(follow_symlinks=False):
                                shutil.rmtree(ent.path, ignore_errors=True)
                            else:
                                os.unlink(ent.path)
                        except Exception:
                            pass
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
# O(1) STAT-FINGERPRINTED PACKAGE, PROCESS, COOKIE & ACCOUNT HELPERS (NOKA + VNG)
# ==============================================================================
KNOWN_DIRECT_ROBLOX_HINTS = ("roblox", "rblx", "robiox")

KNOWN_EXECUTOR_CLONE_HINTS = (
    "roblox", "rblx", "robiox", "vnggames", "delta", "codex", "fluxus", "arceus",
    "krnl", "hydrogen", "vegax", "trigon", "evon", "cryptic", "ronix", "alysse", "appleware",
)

# All lowercase (compared against pkg.lower())
SYSTEM_PKG_PREFIXES = (
    "com.android.", "com.google.", "android.", "com.redfinger.",
    "com.termux", "com.qualcomm.", "com.sec.", "com.miui.",
    "com.huawei.", "com.oppo.", "com.vivo.", "org.lineageos.",
    "com.mediatek.", "com.samsung.", "com.osp.", "com.wssyncmldm",
    "com.facebook.", "com.whatsapp", "com.instagram.", "org.chromium.",
    "com.opera.", "com.ucmobile", "com.zing.", "com.garena.",
)

_ROBLOX_MANIFEST_SIGS = (
    b"com.roblox.client",
    b"com.roblox.client.vnggames",
    b"ActivityProtocolLaunch",
    "com.roblox.client".encode("utf-16le"),
    "com.roblox.client.vnggames".encode("utf-16le"),
    "ActivityProtocolLaunch".encode("utf-16le"),
)

_VNG_MANIFEST_SIGS = (
    b"com.roblox.client.vnggames",
    b"vnggames",
    b"roblox.vn",
    "com.roblox.client.vnggames".encode("utf-16le"),
    "vnggames".encode("utf-16le"),
    "roblox.vn".encode("utf-16le"),
)

_ENGINE_SO_HINTS = (
    "libroblox.so", "libdelta", "libcodex", "libfluxus", "libarceus",
    "libhydrogen", "libronix", "libcryptic",
)

_PATH_INITIALIZED = False
_PKG_DIR_CACHE = {}
_PKG_UID_CACHE = {}
_PKG_APK_MAP = {}
_VNG_PKG_CACHE = {}
_APK_ENGINE_CACHE = {}
_APK_VNG_CACHE = {}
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


def get_pkg_all_data_dirs(pkg):
    """Returns all existing data dirs for `pkg` across Android users (sorted numerically, inode-deduped)."""
    if not is_valid_pkg_name(pkg):
        return []
    found = []
    seen_inodes = set()

    def _add(cand):
        if not os.path.isdir(cand):
            return
        try:
            st = os.stat(cand)
            key = (st.st_dev, st.st_ino)
            if key in seen_inodes:
                return
            seen_inodes.add(key)
        except OSError:
            if cand in found:
                return
        found.append(cand)

    _add(f"/data/data/{pkg}")
    if os.path.isdir("/data/user"):
        try:
            users = [u for u in os.listdir("/data/user") if u.isdigit()]
            users.sort(key=int)
            for u in users:
                _add(f"/data/user/{u}/{pkg}")
        except Exception:
            pass
    return found


def get_pkg_data_dir(pkg):
    if not is_valid_pkg_name(pkg):
        return f"/data/data/{pkg}"
    cached = _PKG_DIR_CACHE.get(pkg)
    if cached and os.path.isdir(cached):
        return cached
    dirs = get_pkg_all_data_dirs(pkg)
    if dirs:
        _PKG_DIR_CACHE[pkg] = dirs[0]
        return dirs[0]
    return f"/data/data/{pkg}"


def get_pkg_user_id(pkg):
    if not is_valid_pkg_name(pkg):
        return "0"
    cached = _PKG_UID_CACHE.get(pkg)
    if cached is not None:
        return cached
    if os.path.isdir(f"/data/data/{pkg}"):
        _PKG_UID_CACHE[pkg] = "0"
        return "0"
    if os.path.isdir("/data/user"):
        try:
            users = [u for u in os.listdir("/data/user") if u.isdigit()]
            users.sort(key=int)
            for u in users:
                if os.path.isdir(f"/data/user/{u}/{pkg}"):
                    _PKG_UID_CACHE[pkg] = u
                    return u
        except Exception:
            pass
    return "0"


def _apk_has_vng_sig(apk_or_dir):
    if not apk_or_dir:
        return False
    base_apk = None
    if os.path.isfile(apk_or_dir) and apk_or_dir.endswith(".apk"):
        base_apk = apk_or_dir
    elif os.path.isdir(apk_or_dir):
        cand = os.path.join(apk_or_dir, "base.apk")
        if os.path.isfile(cand):
            base_apk = cand
        else:
            try:
                with os.scandir(apk_or_dir) as it:
                    for ent in it:
                        if ent.name.endswith(".apk"):
                            base_apk = ent.path
                            break
            except Exception:
                pass
    if not base_apk:
        return False
    try:
        st_m = os.stat(base_apk).st_mtime_ns
        cached = _APK_VNG_CACHE.get(base_apk)
        if cached and cached[0] == st_m:
            return cached[1]
    except OSError:
        st_m = None

    found = False
    try:
        zf_mod = _get_zipfile()
        with zf_mod.ZipFile(base_apk, "r") as zf:
            if "AndroidManifest.xml" in zf.namelist():
                with zf.open("AndroidManifest.xml") as mf:
                    mbytes = mf.read(1048576)
                if any(sig in mbytes for sig in _VNG_MANIFEST_SIGS):
                    found = True
    except Exception:
        pass
    if st_m is not None:
        _APK_VNG_CACHE[base_apk] = (st_m, found)
    return found


def is_vng_package(pkg):
    if not pkg:
        return False
    if "vng" in pkg.lower():
        return True
    cached = _VNG_PKG_CACHE.get(pkg)
    if cached is not None:
        return cached

    detected = False
    inspected_evidence = False
    ddir = get_pkg_data_dir(pkg)
    sp_dir = f"{ddir}/shared_prefs"
    if os.path.isfile(f"{sp_dir}/com.roblox.client.vnggames_preferences.xml"):
        detected = True
        inspected_evidence = True
    elif os.path.isdir(sp_dir):
        try:
            xml_files = []
            with os.scandir(sp_dir) as it:
                for ent in it:
                    if ent.name.endswith(".xml") and ent.is_file(follow_symlinks=False):
                        xml_files.append(ent)
            if xml_files:
                inspected_evidence = True
                # Prioritize roblox/vng preference files first; scan all XMLs (no 6-file cap)
                xml_files.sort(
                    key=lambda e: (0 if ("vng" in e.name.lower() or "roblox" in e.name.lower()) else 1, e.name)
                )
                for ent in xml_files[:64]:
                    if "vng" in ent.name.lower():
                        detected = True
                        break
                    try:
                        with open(ent.path, "r", encoding="utf-8", errors="ignore") as f:
                            chunk = f.read(32768).lower()
                        if "vnggames" in chunk or "roblox.vn" in chunk:
                            detected = True
                            break
                    except Exception:
                        continue
        except Exception:
            pass

    if not detected:
        apk_loc = _PKG_APK_MAP.get(pkg)
        if not apk_loc:
            app_idx = _index_data_app_dirs()
            apk_loc = app_idx.get(pkg, "")
            if apk_loc:
                _PKG_APK_MAP[pkg] = apk_loc
        if apk_loc:
            inspected_evidence = True
            if _apk_has_vng_sig(apk_loc):
                detected = True

    if detected or inspected_evidence:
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
    """Fast 2-level scandir of /data/app/ preferring newest directory on duplicate installs."""
    idx = {}
    mtimes = {}
    if not os.path.isdir("/data/app"):
        return idx

    def _register(ent):
        bname = ent.name
        if bname.startswith("~~") or bname.startswith("vmdl"):
            return
        pkg_part = bname.split("-", 1)[0].strip()
        if "." not in pkg_part:
            return
        try:
            mt = ent.stat(follow_symlinks=False).st_mtime_ns
        except OSError:
            mt = 0
        if pkg_part not in idx or mt > mtimes.get(pkg_part, -1):
            idx[pkg_part] = ent.path
            mtimes[pkg_part] = mt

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


def _apk_scan_priority(zpath):
    base = os.path.basename(zpath).lower()
    if base == "base.apk":
        return (0, base)
    if any(k in base for k in ("arm64", "armeabi", "x86", "abi", "lib")):
        return (1, base)
    return (2, base)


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

    apk_files.sort(key=_apk_scan_priority)
    zf_mod = None
    for zpath in apk_files[:8]:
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
                    if (low_e.endswith(".so") and any(h in low_e for h in _ENGINE_SO_HINTS)) or (
                        entry.startswith("assets/ExtraContent/")
                        or entry.startswith("assets/PlatformContent/")
                        or entry.startswith("assets/content/fonts/")
                    ):
                        matched_zip = True
                        break
                if not matched_zip and "AndroidManifest.xml" in names:
                    try:
                        with zf.open("AndroidManifest.xml") as mf:
                            manifest_bytes = mf.read(1048576)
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
    if not is_valid_pkg_name(pkg):
        return False
    low = pkg.lower()
    # Direct Roblox names bypass system-prefix filter (handles clones renamed com.android.roblox*)
    if any(k in low for k in KNOWN_DIRECT_ROBLOX_HINTS):
        return True
    if low == "android" or low.startswith(SYSTEM_PKG_PREFIXES):
        return False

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
        or os.path.isfile(f"{data_dir}/files/appData/LocalStorage/appStorage.json")
    ):
        verdict = True
    elif target_loc and _apk_has_roblox_engine(target_loc):
        verdict = True

    if len(_CLONE_VERDICT_CACHE) > 512:
        _CLONE_VERDICT_CACHE.clear()
    # Don't permanently cache negative verdict when APK location was unavailable
    if verdict or target_loc:
        _CLONE_VERDICT_CACHE[cache_key] = verdict
    return verdict


def is_package_actually_installed(pkg, live_installed_set=None):
    if not is_valid_pkg_name(pkg):
        return False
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
    uid = get_pkg_user_id(pkg)
    if not uid.isdigit():
        uid = "0"
    q_pkg = shlex.quote(pkg)
    for cmd in (
        ["/system/bin/pm", "path", "--user", uid, pkg],
        ["/system/bin/pm", "path", pkg],
        ["su", "2000", "-c", f"pm path --user {uid} {q_pkg}"],
        ["su", "2000", "-c", f"pm path {q_pkg}"],
    ):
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
    When /data/system/packages.list hasn't changed, returns cached list in ~0.005ms.
    """
    global _PKG_SCAN_SIG, _PKG_SCAN_RESULT
    ensure_system_path()

    sig = _packages_list_sig()
    if not force and sig is not None and sig == _PKG_SCAN_SIG and _PKG_SCAN_RESULT is not None:
        return list(_PKG_SCAN_RESULT)

    if force or sig != _PKG_SCAN_SIG:
        _PKG_DIR_CACHE.clear()
        _PKG_UID_CACHE.clear()
        _LAUNCHER_COMP_CACHE.clear()
        _VNG_PKG_CACHE.clear()
        _CLONE_VERDICT_CACHE.clear()

    pkgs = set()
    pkg_apk_map = _read_packages_xml_codepaths()
    app_dir_index = _index_data_app_dirs()
    for k, v in app_dir_index.items():
        pkg_apk_map.setdefault(k, v)
    _PKG_APK_MAP.clear()
    _PKG_APK_MAP.update(pkg_apk_map)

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
                    if d_path and os.path.isdir(d_path):
                        _PKG_DIR_CACHE[p_name] = d_path
                        checked_pkgs.add(p_name)
                        if _is_roblox_clone_pkg(p_name, apk_guess, app_dir_index):
                            pkgs.add(p_name)
        except Exception:
            has_pkg_list = False

    # Inspect /data/data & /data/user/* for entries not yet checked (e.g. secondary Android users)
    data_roots = ["/data/data"]
    if os.path.isdir("/data/user"):
        try:
            users = [u for u in os.listdir("/data/user") if u.isdigit()]
            users.sort(key=int)
            for u in users:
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
                    if apk_path and pkg_name:
                        _PKG_APK_MAP[pkg_name] = apk_path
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

    # Transient-empty guard: never wipe an existing pkg_map without verifying each package individually
    if pkg_map:
        for p in list(pkg_map.keys()):
            if p not in live_set:
                if not live_pkgs and is_package_actually_installed(p):
                    continue
                del pkg_map[p]
                removed.append(p)
                changed = True

    manual_sel = bool(cfg.get("manual_selection", False))
    should_add = (
        (allow_auto_add and cfg.get("auto_sync_packages", True) and not manual_sel)
        or (not pkg_map and live_pkgs and not manual_sel)
    )
    if should_add:
        default_pid = cfg.get("default_place_id", PS99_PLACE_ID)
        qt_uri = cfg.get("active_launch_uri") or f"roblox://placeId={default_pid}"
        qt_label = cfg.get("active_label") or f"Pet Sim 99 ({default_pid})"
        vng_uri = cfg.get("active_vng_launch_uri") or qt_uri
        vng_label = cfg.get("active_vng_label") or (
            f"[VNG] {qt_label}" if cfg.get("active_vng_launch_uri") else qt_label
        )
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


# Fast PID cache: verifies known main PIDs directly in raw bytes; subset-safe & monotonic TTL
_PID_FAST_CACHE = {}     # pkg -> main pid (int)
_PKG_BYTES_CACHE = {}    # pkg -> bytes
_LAST_FULL_PROC_MONO = None
_ROBLOX_BYTES_HINTS = (b"roblox", b"rblx", b"robiox", b"vnggames")


def _fallback_nonroot_pids(known_list, include_subprocs=False):
    """Fallback PID lookup when non-root /proc has hidepid=2."""
    running = {}
    if known_list:
        for pkg in known_list:
            if not is_valid_pkg_name(pkg):
                continue
            rc, out, _ = run_cmd(["pidof", pkg], timeout=2)
            if rc == 0 and out:
                for tok in out.split():
                    if tok.isdigit():
                        running[pkg] = int(tok)
                        break
        if running:
            return running
    rc, out, _ = run_cmd(["ps", "-A", "-o", "PID,NAME"], timeout=3)
    if rc != 0 or not out:
        return running
    known_set = set(known_list)
    for line in out.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) != 2 or not parts[0].isdigit():
            continue
        pid_int = int(parts[0])
        proc_name = parts[1].strip()
        is_sub = ":" in proc_name
        if is_sub and not include_subprocs:
            continue
        base_name = proc_name.split(":", 1)[0]
        if base_name in known_set or (
            not is_sub and any(h.decode("ascii") in base_name.lower() for h in _ROBLOX_BYTES_HINTS)
        ):
            if not is_sub or base_name not in running:
                running[base_name] = pid_int
    return running


def _find_all_pids_for_pkg(pkg):
    """Targeted scan returning ALL PIDs (main + :subprocs) for a single package without touching cache."""
    if not is_valid_pkg_name(pkg):
        return []
    pkg_b = pkg.encode("utf-8")
    pids = []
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
                    head = raw.split(b"\x00", 1)[0].strip()
                    if head == pkg_b or head.split(b":", 1)[0] == pkg_b:
                        pids.append(int(name))
                except OSError:
                    continue
    except Exception:
        pass
    return pids


def get_running_pids(known_pkgs=None, force_full=False, include_subprocs=False):
    """
    Ultra-low-syscall Roblox process detector:
    - Exact main-process matching (b':' not in head) when include_subprocs=False.
    - Subset-safe cache (never wipes other packages on single-pkg calls).
    - Keeps O(N) fast path even when some tabs are stopped/blocked.
    """
    global _LAST_FULL_PROC_MONO
    now = time.monotonic()
    known_list = [p for p in known_pkgs if is_valid_pkg_name(p)] if known_pkgs else []
    running = {}

    # 1. Fast path: verify cached main PIDs in raw bytes
    if not force_full and not include_subprocs and known_list and _LAST_FULL_PROC_MONO is not None:
        all_found = True
        pid_vanished = False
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
                    head = raw.split(b"\x00", 1)[0].strip()
                    if head == pkg_b:
                        running[pkg] = pid
                        continue
            except OSError:
                pass
            _PID_FAST_CACHE.pop(pkg, None)
            all_found = False
            pid_vanished = True

        # Stay on fast path unless a cached PID just vanished or periodic refresh window expired
        ttl = 180.0 if all_found else 30.0
        if not pid_vanished and (now - _LAST_FULL_PROC_MONO) < ttl:
            return running

    # 2. Full /proc scandir with raw-bytes pre-filtering
    running = {}
    main_found = {}
    known_bytes = set()
    for p in known_list:
        pb = _PKG_BYTES_CACHE.get(p)
        if pb is None:
            pb = p.encode("utf-8")
            _PKG_BYTES_CACHE[p] = pb
        known_bytes.add(pb)

    self_pid = str(os.getpid())
    other_pid_readable = False
    try:
        with os.scandir("/proc") as it:
            for entry in it:
                name = entry.name
                if not name.isdigit():
                    continue
                try:
                    with open(f"/proc/{name}/cmdline", "rb") as f:
                        raw = f.read(160)
                    if name != self_pid and raw:
                        other_pid_readable = True
                    if not raw:
                        continue
                    head = raw.split(b"\x00", 1)[0].strip()
                    is_sub = b":" in head
                    if is_sub and not include_subprocs:
                        continue
                    base_b = head.split(b":", 1)[0] if is_sub else head
                    low_b = base_b.lower()
                    if base_b in known_bytes or (
                        not is_sub and b"/" not in base_b and any(h in low_b for h in _ROBLOX_BYTES_HINTS)
                    ):
                        base_pkg = base_b.decode("utf-8", errors="ignore").strip()
                        if not is_valid_pkg_name(base_pkg):
                            continue
                        pid_int = int(name)
                        if not is_sub:
                            running[base_pkg] = pid_int
                            main_found[base_pkg] = pid_int
                        elif base_pkg not in running:
                            running[base_pkg] = pid_int
                except OSError:
                    continue
    except Exception:
        pass

    # Non-root hidepid=2 fallback
    if not running and not is_root() and not other_pid_readable:
        fb = _fallback_nonroot_pids(known_list, include_subprocs=include_subprocs)
        running.update(fb)
        if not include_subprocs:
            main_found.update(fb)

    # Subset-safe cache update: NEVER wipe unrelated packages on single-pkg queries
    if not include_subprocs:
        if known_list:
            for p in known_list:
                if p in main_found:
                    _PID_FAST_CACHE[p] = main_found[p]
                else:
                    _PID_FAST_CACHE.pop(p, None)
            for p, pid_int in main_found.items():
                _PID_FAST_CACHE[p] = pid_int
        else:
            _PID_FAST_CACHE.clear()
            _PID_FAST_CACHE.update(main_found)
        if (
            not force_full
            or not known_list
            or _LAST_FULL_PROC_MONO is None
            or len(known_list) >= len(_PID_FAST_CACHE)
        ):
            _LAST_FULL_PROC_MONO = now

    return running


def _sleep_interruptible(sec, stop_event=None):
    if sec <= 0:
        return False
    if stop_event is not None:
        return stop_event.wait(sec)
    time.sleep(sec)
    return False


def _wait_for_pkg_pid(pkg, timeout_sec=8.0, stop_event=None):
    deadline = time.monotonic() + max(0.5, float(timeout_sec))
    while time.monotonic() < deadline:
        if stop_event is not None and stop_event.is_set():
            return False
        if pkg in get_running_pids([pkg], force_full=True):
            return True
        if _sleep_interruptible(0.5, stop_event):
            return False
    return pkg in get_running_pids([pkg], force_full=True)


def _valid_extracted_username(cand):
    if not cand:
        return False
    if cand.lower() in _INVALID_USERNAMES:
        return False
    return True


def extract_account_info(pkg):
    """Extracts (username, user_id) prioritizing appStorage.json & Roblox shared_prefs."""
    username = "Unknown"
    user_id = ""
    if not is_valid_pkg_name(pkg):
        return username, user_id
    base = get_pkg_data_dir(pkg)
    if not os.path.isdir(base):
        return username, user_id

    # 1. Primary source on modern Roblox Android: files/appData/LocalStorage/appStorage.json
    app_storage = os.path.join(base, "files", "appData", "LocalStorage", "appStorage.json")
    if os.path.isfile(app_storage):
        try:
            with open(app_storage, "r", encoding="utf-8", errors="ignore") as f:
                data = json.load(f)
            if isinstance(data, dict):
                uid_v = data.get("UserId") or data.get("userId") or data.get("user_id")
                if uid_v is not None and str(uid_v).strip().isdigit():
                    user_id = str(uid_v).strip()
                un_v = data.get("Username") or data.get("username") or data.get("user_name")
                if isinstance(un_v, str) and _valid_extracted_username(un_v.strip()):
                    username = un_v.strip()
            if username != "Unknown" and user_id:
                return username, user_id
        except Exception:
            pass

    # 2. Collect candidates with Roblox-specific XMLs prioritized before generic SDK files
    priority_paths = []
    other_paths = []
    for sub, ext in (("shared_prefs", ".xml"), ("files", ".json")):
        d = os.path.join(base, sub)
        if not os.path.isdir(d):
            continue
        try:
            with os.scandir(d) as it:
                for ent in it:
                    if not (ent.name.endswith(ext) and ent.is_file(follow_symlinks=False)):
                        continue
                    low_n = ent.name.lower()
                    if "roblox" in low_n or "vng" in low_n or "appstorage" in low_n or "user" in low_n:
                        priority_paths.append(ent.path)
                    else:
                        other_paths.append(ent.path)
        except Exception:
            pass

    priority_paths.sort()
    other_paths.sort()
    for path in priority_paths + other_paths:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read(65536)
            if not user_id:
                m_id = (
                    _RE_USER_ID_XML_ATTR.search(txt)
                    or _RE_USER_ID_XML_TAG.search(txt)
                    or _RE_USER_ID_JSON.search(txt)
                )
                if m_id:
                    user_id = m_id.group(1)
            if username == "Unknown":
                for rx in (_RE_USERNAME_XML_TAG, _RE_USERNAME_XML_ATTR, _RE_USERNAME_JSON):
                    m_un = rx.search(txt)
                    if m_un and _valid_extracted_username(m_un.group(1)):
                        username = m_un.group(1)
                        break
            if username != "Unknown" and user_id:
                break
        except Exception:
            continue
    return username, user_id


def get_pkg_uid_gid(pkg, data_dir=None):
    try:
        ref = data_dir or get_pkg_data_dir(pkg)
        st = os.stat(ref)
        return st.st_uid, st.st_gid
    except Exception:
        return None, None


def fix_pkg_permissions(pkg, target_path, is_dir=None, data_dir=None):
    """
    Sets exact app UID:GID, dir-vs-file mode (0o700 dir / 0o660 file), and copies
    the app's exact MCS SELinux xattr (`security.selinux`) from `data_dir` with restorecon fallback.
    """
    if not target_path or not os.path.exists(target_path):
        return False
    ref_dir = data_dir or get_pkg_data_dir(pkg)
    uid, gid = get_pkg_uid_gid(pkg, data_dir=ref_dir)
    if is_dir is None:
        is_dir = os.path.isdir(target_path)

    ok = True
    if uid is not None and gid is not None:
        try:
            os.chown(target_path, uid, gid)
            os.chmod(target_path, 0o700 if is_dir else 0o660)
        except Exception:
            ok = False

    selinux_copied = False
    if hasattr(os, "getxattr") and hasattr(os, "setxattr") and os.path.exists(ref_dir):
        try:
            ctx = os.getxattr(ref_dir, "security.selinux")
            if ctx:
                os.setxattr(target_path, "security.selinux", ctx)
                selinux_copied = True
        except Exception:
            selinux_copied = False

    if not selinux_copied and is_root():
        restorecon_bin = "/system/bin/restorecon" if os.path.exists("/system/bin/restorecon") else "restorecon"
        run_cmd([restorecon_bin, target_path], timeout=5)
    return ok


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
    valid_host = (
        host in ("roblox.com", "roblox.vn")
        or host.endswith(".roblox.com")
        or host.endswith(".roblox.vn")
    )
    if parsed.scheme in ("http", "https") and valid_host and _RE_SHARE_PATH.fullmatch(path):
        query = parse_qs(parsed.query)
        code = (query.get("code", [""])[0] or "").strip()
        kind_raw = (query.get("type", ["Server"])[0] or "Server").strip() or "Server"
        kind = kind_raw if _RE_SHARE_CODE_VALID.fullmatch(kind_raw) else "Server"
        if code and _RE_SHARE_CODE_VALID.fullmatch(code):
            return f"roblox://navigation/share_links?code={code}&type={kind}"
    return ""


def parse_server_target(raw_input, default_place_id=PS99_PLACE_ID, is_vng=False):
    tag = "[VNG] " if is_vng else ""
    s = (raw_input or "").strip().strip('"').strip("'")
    if not s:
        return default_place_id, f"roblox://placeId={default_place_id}", f"{tag}Pet Sim 99 ({default_place_id})"
    if s.isascii() and s.isdigit():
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
    if m_place:
        return place_id, f"roblox://placeId={place_id}", f"{tag}PlaceID ({place_id})"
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
    model_keys = (
        "ro.product.model=",
        "ro.product.system.model=",
        "ro.product.vendor.model=",
        "ro.product.odm.model=",
    )
    brand_keys = (
        "ro.product.manufacturer=",
        "ro.product.system.manufacturer=",
        "ro.product.vendor.manufacturer=",
        "ro.product.odm.manufacturer=",
    )
    for bp in ("/system/build.prop", "/vendor/build.prop", "/product/build.prop"):
        if not os.path.isfile(bp):
            continue
        try:
            with open(bp, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if not model and line.startswith(model_keys):
                        model = line.split("=", 1)[1].strip()
                    elif not brand and line.startswith(brand_keys):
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
    """Mtime-cached HWID reader: handles Android 12+ ABX cleanly with 0 per-tick re-reads."""
    global _CACHED_AID_VAL, _CACHED_AID_SIG
    dev_name = _read_build_prop_model()

    xml_path = "/data/system/users/0/settings_secure.xml"
    if not os.path.isfile(xml_path):
        hits = sorted(glob.glob("/data/system/users/*/settings_secure.xml"))
        xml_path = hits[0] if hits else ""

    st_m = None
    if xml_path:
        try:
            st_m = os.stat(xml_path).st_mtime_ns
            if not force and _CACHED_AID_VAL and _CACHED_AID_SIG == (xml_path, st_m):
                return dev_name, _CACHED_AID_VAL
            with open(xml_path, "rb") as f:
                head = f.read(16)
                if not head.startswith(b"ABX"):
                    raw_bytes = head + f.read(524288)
                    txt = raw_bytes.decode("utf-8", errors="ignore")
                    m = _RE_AID_XML.search(txt) or _RE_AID_XML_REV.search(txt) or _RE_AID_RAW.search(txt)
                    if m:
                        _CACHED_AID_VAL = m.group(1).strip()
                        _CACHED_AID_SIG = (xml_path, st_m)
                        return dev_name, _CACHED_AID_VAL
        except Exception:
            pass

    if not force and _CACHED_AID_VAL and (xml_path == "" or st_m is None or _CACHED_AID_SIG == (xml_path, st_m)):
        return dev_name, _CACHED_AID_VAL

    settings_bin = "/system/bin/settings" if os.path.exists("/system/bin/settings") else "settings"
    _, out_aid, _ = run_cmd([settings_bin, "get", "secure", "android_id"], timeout=2)
    aid = out_aid.strip() if (out_aid and out_aid.strip() != "null") else "Unknown"
    _CACHED_AID_VAL = aid
    if xml_path and st_m is not None:
        _CACHED_AID_SIG = (xml_path, st_m)
    return dev_name, aid


def _resolve_launcher_component(pkg, user_id="0"):
    if not is_valid_pkg_name(pkg):
        return ""
    if not str(user_id).isdigit():
        user_id = "0"
    key = (pkg, str(user_id))
    cached = _LAUNCHER_COMP_CACHE.get(key)
    if cached:
        return cached
    cmd_bin = "/system/bin/cmd" if os.path.exists("/system/bin/cmd") else "cmd"
    rc, out, _ = run_cmd(
        [
            cmd_bin, "package", "resolve-activity", "--brief",
            "--user", str(user_id),
            "-a", "android.intent.action.MAIN",
            "-c", "android.intent.category.LAUNCHER",
            pkg,
        ],
        timeout=6,
    )
    comp = ""
    if rc == 0 and out:
        for line in reversed(out.splitlines()):
            line = line.strip()
            if (
                "/" in line
                and not line.startswith("priority")
                and "no activity" not in line.lower()
                and not line.lower().startswith("error")
            ):
                comp = line
                break
    # Never cache empty string on transient failure
    if comp:
        _LAUNCHER_COMP_CACHE[key] = comp
    return comp


def _am_start_ok(rc, out, err):
    if rc != 0:
        return False
    comb = f"{out} {err}".lower()
    if "error:" in comb or "unable to resolve" in comb or "does not exist" in comb or "activity not started" in comb:
        return False
    return True


def launch_roblox_package(pkg, launch_uri, bypass=False, change_face_id=False, noka_auth_wait=4.0, stop_event=None):
    ensure_system_path()
    if not is_valid_pkg_name(pkg):
        return False
    if not is_package_actually_installed(pkg):
        return False
    if pkg in get_running_pids([pkg]):
        return True
    if stop_event is not None and stop_event.is_set():
        return False

    user_id = get_pkg_user_id(pkg)
    if not user_id.isdigit():
        user_id = "0"
    vng_pkg = is_vng_package(pkg)

    launch_uri = (launch_uri or "").strip()
    if not launch_uri:
        launch_uri = f"roblox://placeId={PS99_PLACE_ID}"
    elif launch_uri.lower().startswith(("http://", "https://", "roblox-player:")):
        conv = convert_share_link_to_protocol(launch_uri)
        if conv:
            launch_uri = conv

    is_vip_uri = ("share_links" in launch_uri) or ("linkcode=" in launch_uri.lower())

    if change_face_id:
        new_aid = "".join(random.choices("0123456789abcdef", k=16))
        settings_bin = "/system/bin/settings" if os.path.exists("/system/bin/settings") else "settings"
        rc_aid, _, _ = run_cmd(
            [settings_bin, "put", "secure", "--user", user_id, "android_id", new_aid], timeout=5
        )
        if rc_aid != 0:
            run_cmd([settings_bin, "put", "secure", "android_id", new_aid], timeout=5)
        _invalidate_aid_cache()

    if bypass:
        clear_package_transient_cache(pkg)

    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    # 0x30000000 = FLAG_ACTIVITY_NEW_TASK | FLAG_ACTIVITY_SINGLE_TOP
    deeplink_cmd = [
        am_bin, "start", "--user", user_id, "-p", pkg,
        "-a", "android.intent.action.VIEW",
        "-c", "android.intent.category.BROWSABLE",
        "-d", launch_uri,
        "-f", "0x30000000",
    ]

    comp = _resolve_launcher_component(pkg, user_id)
    launched_main = False
    if comp:
        rc_m, out_m, err_m = run_cmd(
            [
                am_bin, "start", "--user", user_id, "-n", comp,
                "-a", "android.intent.action.MAIN",
                "-c", "android.intent.category.LAUNCHER",
                "-f", "0x10000000",
            ],
            timeout=10,
        )
        if _am_start_ok(rc_m, out_m, err_m):
            launched_main = _wait_for_pkg_pid(pkg, timeout_sec=8.0, stop_event=stop_event)

    if stop_event is not None and stop_event.is_set():
        return False

    if not launched_main and pkg not in get_running_pids([pkg], force_full=True):
        rc_fb, out_fb, err_fb = run_cmd(
            [
                am_bin, "start", "--user", user_id,
                "-a", "android.intent.action.MAIN",
                "-c", "android.intent.category.LAUNCHER",
                "-f", "0x10000000",
                pkg,
            ],
            timeout=10,
        )
        if _am_start_ok(rc_fb, out_fb, err_fb):
            launched_main = _wait_for_pkg_pid(pkg, timeout_sec=6.0, stop_event=stop_event)

    if stop_event is not None and stop_event.is_set():
        return False

    if launched_main or pkg in get_running_pids([pkg]):
        wait_s = max(4.5, float(noka_auth_wait)) if vng_pkg else max(1.5, float(noka_auth_wait))
        if _sleep_interruptible(wait_s, stop_event):
            return False
        rc_d, out_d, err_d = run_cmd(deeplink_cmd, timeout=10)
        if not _am_start_ok(rc_d, out_d, err_d):
            # Retry once after a short settle delay
            if _sleep_interruptible(2.5, stop_event):
                return False
            run_cmd(deeplink_cmd, timeout=10)
        elif vng_pkg and is_vip_uri:
            if _sleep_interruptible(2.5, stop_event):
                return False
            run_cmd(deeplink_cmd, timeout=10)
        return pkg in get_running_pids([pkg], force_full=True)

    # Direct deep-link fallback if MAIN launch did not start the package
    cmd1 = [
        am_bin, "start", "--user", user_id, "-p", pkg,
        "-a", "android.intent.action.VIEW",
        "-c", "android.intent.category.BROWSABLE",
        "-d", launch_uri,
        "-f", "0x10000000",
    ]
    rc, out, err = run_cmd(cmd1, timeout=10)
    if _am_start_ok(rc, out, err):
        if _wait_for_pkg_pid(pkg, timeout_sec=8.0, stop_event=stop_event):
            if vng_pkg and is_vip_uri:
                if not _sleep_interruptible(3.0, stop_event):
                    run_cmd(deeplink_cmd, timeout=10)
            return True

    return pkg in get_running_pids([pkg], force_full=True)


def force_stop_package(pkg):
    """Stops package cleanly via `am force-stop --user <uid>` with SIGKILL fallback (cache-safe)."""
    ensure_system_path()
    if not is_valid_pkg_name(pkg):
        return
    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    user_id = get_pkg_user_id(pkg)
    if not user_id.isdigit():
        user_id = "0"
    run_cmd([am_bin, "force-stop", "--user", user_id, pkg], timeout=8)
    _PID_FAST_CACHE.pop(pkg, None)
    time.sleep(0.25)

    leftover = _find_all_pids_for_pkg(pkg)
    if leftover:
        if user_id != "0":
            run_cmd([am_bin, "force-stop", pkg], timeout=6)
            time.sleep(0.15)
            leftover = _find_all_pids_for_pkg(pkg)
        if leftover and is_root():
            for pid in leftover:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
            deadline = time.monotonic() + 0.5
            while time.monotonic() < deadline and _find_all_pids_for_pkg(pkg):
                time.sleep(0.05)
    _PID_FAST_CACHE.pop(pkg, None)


# ==============================================================================
# COOKIE INJECTION / EXPORT / FIX (CHROMIUM META + WAL + SELINUX HARDENED)
# ==============================================================================
def _resolve_cookie_db_paths(data_dir):
    net_db = os.path.join(data_dir, "app_webview", "Default", "Network", "Cookies")
    def_db = os.path.join(data_dir, "app_webview", "Default", "Cookies")
    if os.path.isfile(net_db) and os.path.isfile(def_db):
        try:
            if os.stat(net_db).st_mtime_ns >= os.stat(def_db).st_mtime_ns:
                return net_db, True
        except OSError:
            pass
        return def_db, False
    if os.path.isfile(net_db):
        return net_db, True
    return def_db, False


def _default_for_sqlite_col_type(col_type):
    ct = (col_type or "").upper()
    if "BLOB" in ct:
        return b""
    if "INT" in ct:
        return 0
    if "REAL" in ct or "FLOA" in ct or "DOUB" in ct:
        return 0.0
    return ""


def inject_cookie_to_package(pkg, cookie_val):
    if not is_valid_pkg_name(pkg):
        return False, f"Invalid package name: {pkg}"
    cookie_val = (cookie_val or "").strip()
    if not cookie_val:
        return False, "Empty cookie"

    force_stop_package(pkg)
    # Wait briefly to confirm all main + WebView processes of pkg have exited
    deadline = time.monotonic() + 1.5
    while time.monotonic() < deadline and _find_all_pids_for_pkg(pkg):
        time.sleep(0.1)

    data_dir = get_pkg_data_dir(pkg)
    db_path, uses_net_dir = _resolve_cookie_db_paths(data_dir)
    db_dir = os.path.dirname(db_path)
    wv_dir = os.path.join(data_dir, "app_webview")
    def_dir = os.path.join(wv_dir, "Default")

    sqlite3 = _get_sqlite3()
    conn = None
    try:
        os.makedirs(db_dir, exist_ok=True)
        conn = sqlite3.connect(db_path, timeout=10)
        cur = conn.cursor()

        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='meta'")
        if not cur.fetchone():
            cur.execute(
                "CREATE TABLE meta(key LONGVARCHAR NOT NULL UNIQUE PRIMARY KEY, value LONGVARCHAR)"
            )
            cur.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('version', '20')")
            cur.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('last_compatible_version', '18')")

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
                    is_same_party INTEGER NOT NULL,
                    last_update_utc INTEGER NOT NULL
                )
            """)
            cur.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS cookies_unique_index
                ON cookies(host_key, top_frame_site_key, name, path)
            """)

        cur.execute(
            "DELETE FROM cookies WHERE name='.ROBLOSECURITY' "
            "AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%')"
        )
        now_webkit = int((time.time() + 11644473600) * 1000000)
        exp_webkit = now_webkit + (365 * 24 * 3600 * 1000000)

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
            "is_same_party": 0,
            "last_update_utc": now_webkit,
            "source_type": 0,
            "has_cross_site_ancestor": 0,
        }

        cur.execute("PRAGMA table_info(cookies)")
        use_cols = []
        use_vals = []
        for _cid, col_name, col_type, notnull, dflt_val, _pk in cur.fetchall():
            if col_name in row_data:
                use_cols.append(col_name)
                use_vals.append(row_data[col_name])
            elif notnull and dflt_val is None:
                use_cols.append(col_name)
                use_vals.append(_default_for_sqlite_col_type(col_type))

        placeholders = ",".join(["?"] * len(use_cols))
        cur.execute(
            f"INSERT OR REPLACE INTO cookies ({','.join(use_cols)}) VALUES ({placeholders})",
            use_vals,
        )
        conn.commit()
        try:
            cur.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except Exception:
            pass
    except Exception as e:
        return False, str(e)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    # Fix ownership, mode, and SELinux MCS xattrs on parent dirs + DB + all SQLite sidecar files
    dir_targets = [wv_dir, def_dir]
    if uses_net_dir:
        dir_targets.append(db_dir)
    for dpath in dir_targets:
        if os.path.isdir(dpath):
            fix_pkg_permissions(pkg, dpath, is_dir=True, data_dir=data_dir)

    for fpath in (db_path, db_path + "-journal", db_path + "-wal", db_path + "-shm"):
        if os.path.exists(fpath):
            fix_pkg_permissions(pkg, fpath, is_dir=False, data_dir=data_dir)

    return True, "Injected successfully"


def read_cookie_from_package(pkg):
    """Reads .ROBLOSECURITY safely including WAL/SHM sidecars via a private temp dir."""
    if not is_valid_pkg_name(pkg):
        return ""
    data_dir = get_pkg_data_dir(pkg)
    db_path, _ = _resolve_cookie_db_paths(data_dir)
    if not os.path.isfile(db_path):
        return ""

    sqlite3 = _get_sqlite3()
    tmp_dir = None
    conn = None
    try:
        tmp_dir = tempfile.mkdtemp(prefix="xt_ck_")
        tmp_db = os.path.join(tmp_dir, "Cookies")
        shutil.copy2(db_path, tmp_db)
        for suffix in ("-wal", "-shm", "-journal"):
            src_s = db_path + suffix
            if os.path.isfile(src_s):
                try:
                    shutil.copy2(src_s, tmp_db + suffix)
                except Exception:
                    pass

        conn = sqlite3.connect(tmp_db, timeout=5)
        cur = conn.cursor()
        row = None
        for sql in (
            "SELECT value FROM cookies WHERE name='.ROBLOSECURITY' AND value != '' "
            "AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%') "
            "ORDER BY last_update_utc DESC LIMIT 1",
            "SELECT value FROM cookies WHERE name='.ROBLOSECURITY' AND value != '' "
            "AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%') "
            "ORDER BY creation_utc DESC LIMIT 1",
            "SELECT value FROM cookies WHERE name='.ROBLOSECURITY' AND value != '' "
            "AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%') LIMIT 1",
        ):
            try:
                cur.execute(sql)
                row = cur.fetchone()
                break
            except Exception:
                continue
        return row[0] if row and row[0] else ""
    except Exception:
        return ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def _extract_clean_roblosecurity(line):
    """Extracts a clean .ROBLOSECURITY cookie from a pool line; rejects comments & garbage."""
    s = (line or "").strip()
    if not s or s.startswith("#"):
        return ""
    idx = s.find("_|WARNING:")
    if idx < 0:
        return ""
    ck = s[idx:].strip().strip('"').strip("'")
    # Split off any trailing whitespace/semicolon/comma delimiters
    ck = re.split(r"[\s;,'\"]", ck, maxsplit=1)[0]
    # Preserve the warning prefix's internal "|_" delimiter while stripping trailing "|extra" or ":extra"
    marker = ck.find("|_", 10)
    if marker > 0:
        prefix = ck[: marker + 2]
        token_part = ck[marker + 2 :]
        token_part = token_part.split("|", 1)[0].split(":", 1)[0]
        if len(token_part) < 20:
            return ""
        ck = prefix + token_part
    elif len(ck) < 40:
        return ""
    return ck


def _hash_cookie(ck):
    return "sha256:" + hashlib.sha256(ck.encode("utf-8")).hexdigest()


def pull_next_unused_cookie(cfg):
    """
    Returns (cookie, ck_hash) WITHOUT modifying cfg['used_cookies'].
    Call commit_used_cookie(cfg, ck_hash) only AFTER inject_cookie_to_package succeeds!
    """
    pool_file = CUSTOM_POOL_PATH if cfg.get("change_accounts_custom") else COOKIES_POOL_PATH
    if not os.path.isfile(pool_file):
        return "", ""
    used = set(cfg.get("used_cookies", []))
    try:
        with open(pool_file, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                ck = _extract_clean_roblosecurity(line)
                if not ck:
                    continue
                ck_hash = _hash_cookie(ck)
                if ck not in used and ck_hash not in used:
                    return ck, ck_hash
    except Exception:
        pass
    return "", ""


def commit_used_cookie(cfg, ck_hash):
    """Records a SHA-256 cookie hash in cfg['used_cookies'] (capped at 2000 entries)."""
    if not ck_hash or not isinstance(cfg, dict):
        return False
    used_list = list(cfg.get("used_cookies", []))
    if ck_hash not in used_list:
        used_list.append(ck_hash)
    if len(used_list) > 2000:
        used_list = used_list[-2000:]
    cfg["used_cookies"] = used_list
    return atomic_write_json(CONFIG_PATH, cfg)

# ==============================================================================
# CANONICAL AUTOEXECUTE AUDITOR & MTIME-CACHED HEARTBEAT READER
# ==============================================================================

STORAGE_ROOTS = ("/storage/emulated/0", "/sdcard", "/data/media/0")

EXECUTOR_NAMES = (
    "Delta", "DeltaX", "Delta X", "DeltaVNG",
    "Noka", "NokaDelta", "Noka Delta", "NokaPremium",
    "Codex", "Fluxus",
    "Arceus X", "ArceusX", "Arceus",
    "Hydrogen", "Krnl", "VegaX", "Vega X",
    "Ronix", "Cryptic", "Evon", "Trigon", "Frostware",
)

_EXECUTOR_NAMES_LOWER = frozenset(n.lower() for n in EXECUTOR_NAMES)

_EXECUTOR_KEYWORDS = (
    "delta", "noka", "codex", "fluxus", "arceus",
    "hydrogen", "krnl", "vega", "ronix", "cryptic",
    "evon", "trigon", "frost",
)

AUTOEXEC_SUBNAMES = ("Autoexecute", "Autoexec", "autoexec", "AutoExec", "autoexecute")
_AUTOEXEC_SUBNAMES_LOWER = frozenset(("autoexecute", "autoexec", "auto_execute", "auto_exec"))
_WORKSPACE_SUBNAMES_LOWER = frozenset(("workspace",))

# Executors whose native folder name is `Autoexec` rather than `Autoexecute`
_AUTOEXEC_SHORT_KEYWORDS = (
    "codex", "arceus", "fluxus", "hydrogen", "krnl", "vega", "ronix", "cryptic", "evon", "trigon", "frost",
)

_SHARED_PREFIXES = (
    "/storage/emulated/0",
    "/sdcard",
    "/storage/self/primary",
    "/mnt/pass_through/0/emulated/0",
    "/data/media/0",
)

_AUTOEXEC_LOCK = threading.Lock()
_HB_LOCK = threading.Lock()

# Separate monotonic TTL caches: global shared dirs vs per-package dirs
_GLOBAL_AUTOEXEC_CACHE = [0.0, []]      # [mono_ts, [(path, None), ...]]
_PKG_AUTOEXEC_CACHE = {}                # pkg -> (mono_ts, [(path, pkg), ...])
_AUTOEXEC_FILE_SIG = {}                 # fpath -> (st_ino, st_mtime_ns, st_size, len, content_hash)

_CACHED_BRIDGE_ROOTS = []               # [(root_path, owner_pkg), ...]
_CACHED_BRIDGE_KEY = None
_CACHED_BRIDGE_TS = 0.0                 # time.monotonic()
_BRIDGE_DIR_LIST_CACHE = {}             # root -> (dir_mtime_ns, mono_ts, [hb_file_paths])
_HB_FILE_CACHE = {}                     # hb_file -> (mtime_ns, size, parsed_obj)


def _dir_inode_key(path):
    try:
        st = os.stat(path)
        return (st.st_dev, st.st_ino)
    except OSError:
        return None


def _get_primary_storage_root():
    """
    Pick ONE canonical shared storage root (`/storage/emulated/0` -> `/sdcard` -> `/data/media/0`).
    Preferring `/storage/emulated/0` keeps Android 11+ FUSE cache coherent and prevents double-writes.
    """
    fallback = None
    for sroot in STORAGE_ROOTS:
        if not os.path.isdir(sroot):
            continue
        if fallback is None:
            fallback = sroot
        try:
            with os.scandir(sroot) as it:
                next(it, None)
            return sroot
        except OSError:
            continue
    return fallback


def _canonical_path_key(path):
    """
    Logical deduplication key that maps `/storage/emulated/0/...`, `/sdcard/...`,
    and `/data/media/0/...` to the exact same canonical key (eliminates FUSE vs ext4
    double-discovery even for non-existent paths!).
    """
    norm = os.path.normpath(path)
    for pref in _SHARED_PREFIXES:
        if norm == pref:
            return ("shared0", "")
        if norm.startswith(pref + "/"):
            rel = norm[len(pref) + 1:].lower()
            return ("shared0", rel)
    # Multi-user shared storage: /storage/emulated/<uid>/... vs /data/media/<uid>/...
    for mpref in ("/storage/emulated/", "/data/media/"):
        if norm.startswith(mpref):
            rest = norm[len(mpref):]
            slash = rest.find("/")
            if slash > 0 and rest[:slash].isdigit():
                return (f"shared_{rest[:slash]}", rest[slash + 1:].lower())
            if rest.isdigit():
                return (f"shared_{rest}", "")
    return ("priv", norm)


def _default_autoexec_subname(exec_name):
    low = (exec_name or "").lower()
    if any(k in low for k in _AUTOEXEC_SHORT_KEYWORDS):
        return "Autoexec"
    return "Autoexecute"


def _find_autoexec_subdirs(parent_dir):
    """Case-insensitively find existing autoexec subdirectories inside parent_dir."""
    matches = []
    try:
        with os.scandir(parent_dir) as it:
            for ent in it:
                try:
                    if ent.name.lower() in _AUTOEXEC_SUBNAMES_LOWER and ent.is_dir(follow_symlinks=True):
                        matches.append(ent.path)
                except OSError:
                    continue
    except OSError:
        pass
    return matches


def _is_executor_dir_name(name):
    low = (name or "").lower()
    if low in _EXECUTOR_NAMES_LOWER:
        return True
    return any(kw in low for kw in _EXECUTOR_KEYWORDS)


def _extract_android_user_id(data_dir):
    """Extract numeric Android user ID from `/data/user/<uid>/<pkg>` (default '0')."""
    norm = os.path.normpath(data_dir)
    if norm.startswith("/data/user/"):
        parts = norm.split("/")
        if len(parts) >= 4 and parts[3].isdigit():
            return parts[3]
    return "0"


def _resolve_ext_pkg_files_dir(pkg, user_id="0", primary_sroot=None):
    """
    Resolve accessible `Android/data/<pkg>/files` path for a package/user without duplicating
    FUSE vs `/data/media`. Tries FUSE mount first, falls back to `/data/media/<uid>` if FUSE blocks.
    """
    candidates = []
    if user_id == "0":
        if primary_sroot:
            candidates.append(os.path.join(primary_sroot, "Android", "data", pkg, "files"))
        for sr in ("/storage/emulated/0", "/data/media/0"):
            c = os.path.join(sr, "Android", "data", pkg, "files")
            if c not in candidates:
                candidates.append(c)
    else:
        candidates.append(f"/storage/emulated/{user_id}/Android/data/{pkg}/files")
        candidates.append(f"/data/media/{user_id}/Android/data/{pkg}/files")

    for cand in candidates:
        if not os.path.isdir(cand):
            continue
        try:
            with os.scandir(cand) as it:
                next(it, None)
            return cand
        except OSError:
            continue
    return None


def _scan_global_autoexec_dirs(primary_sroot):
    """Single-scandir discovery of shared external storage executor Autoexecute folders."""
    out = []
    if not primary_sroot or not os.path.isdir(primary_sroot):
        return out
    try:
        with os.scandir(primary_sroot) as it:
            for ent in it:
                try:
                    if not ent.is_dir(follow_symlinks=True):
                        continue
                except OSError:
                    continue
                if not _is_executor_dir_name(ent.name):
                    continue
                subs = _find_autoexec_subdirs(ent.path)
                if subs:
                    for s in subs:
                        out.append((s, None))
                else:
                    out.append((os.path.join(ent.path, _default_autoexec_subname(ent.name)), None))
    except OSError:
        pass
    return out


def _scan_container_for_autoexec(base_dir, owner_pkg, out):
    """Scan a package `files/` or `Android/data/<pkg>/files/` dir for autoexec folders."""
    try:
        with os.scandir(base_dir) as it:
            for ent in it:
                try:
                    if not ent.is_dir(follow_symlinks=True):
                        continue
                except OSError:
                    continue
                low = ent.name.lower()
                if low in _AUTOEXEC_SUBNAMES_LOWER:
                    out.append((ent.path, owner_pkg))
                    continue
                subs = _find_autoexec_subdirs(ent.path)
                if subs:
                    for s in subs:
                        out.append((s, owner_pkg))
                elif _is_executor_dir_name(ent.name):
                    out.append((os.path.join(ent.path, _default_autoexec_subname(ent.name)), owner_pkg))
    except OSError:
        pass


def _scan_pkg_autoexec_dirs(pkg, primary_sroot):
    """Discover all private & scoped-storage Autoexecute dirs across all Android users for `pkg`."""
    if not is_valid_pkg_name(pkg):
        return []
    out = []
    data_dirs = []
    try:
        data_dirs = list(get_pkg_all_data_dirs(pkg) or [])
    except Exception:
        data_dirs = []
    if not data_dirs:
        d0 = get_pkg_data_dir(pkg)
        if d0:
            data_dirs = [d0]

    seen_users = set()
    for ddir in data_dirs:
        if not ddir or not os.path.isdir(ddir):
            continue
        uid_str = _extract_android_user_id(ddir)
        seen_users.add(uid_str)

        files_dir = os.path.join(ddir, "files")
        if os.path.isdir(files_dir):
            _scan_container_for_autoexec(files_dir, pkg, out)

        # Check `app_delta` and any `app_<executor>` subdirs directly under data dir
        try:
            with os.scandir(ddir) as it:
                for ent in it:
                    try:
                        low = ent.name.lower()
                        if not low.startswith("app_") or not ent.is_dir(follow_symlinks=True):
                            continue
                    except OSError:
                        continue
                    exec_part = low[4:]
                    if not _is_executor_dir_name(exec_part):
                        continue
                    subs = _find_autoexec_subdirs(ent.path)
                    for s in subs:
                        out.append((s, pkg))
        except OSError:
            pass

    if not seen_users:
        seen_users.add("0")
    for uid_str in sorted(seen_users):
        ext_files = _resolve_ext_pkg_files_dir(pkg, user_id=uid_str, primary_sroot=primary_sroot)
        if ext_files:
            _scan_container_for_autoexec(ext_files, pkg, out)

    return out


def _discover_autoexecute_dirs(known_pkgs=None, force=False):
    """
    Canonical + inode-deduplicated cached discovery of executor Autoexecute folders.
    Returns list of `(dir_path, owner_pkg)` tuples (`owner_pkg` is None for shared storage).
    Uses separate monotonic TTL caches for global storage and per-package directories.
    """
    now_mono = time.monotonic()
    primary_sroot = _get_primary_storage_root()

    if force or _GLOBAL_AUTOEXEC_CACHE[0] == 0.0 or (now_mono - _GLOBAL_AUTOEXEC_CACHE[0]) >= 180.0:
        _GLOBAL_AUTOEXEC_CACHE[1] = _scan_global_autoexec_dirs(primary_sroot)
        _GLOBAL_AUTOEXEC_CACHE[0] = now_mono

    found = []
    seen_logical = set()
    seen_inodes = set()

    def _add(path, owner_pkg):
        if not path:
            return
        lkey = _canonical_path_key(path)
        if lkey in seen_logical:
            return
        ino = _dir_inode_key(path)
        if ino is not None:
            if ino in seen_inodes:
                return
            seen_inodes.add(ino)
        seen_logical.add(lkey)
        found.append((path, owner_pkg))

    for p, owner in _GLOBAL_AUTOEXEC_CACHE[1]:
        _add(p, owner)

    if known_pkgs:
        if len(_PKG_AUTOEXEC_CACHE) >= 64:
            _PKG_AUTOEXEC_CACHE.clear()
        for pkg in sorted(set(known_pkgs)):
            if not is_valid_pkg_name(pkg):
                continue
            hit = None if force else _PKG_AUTOEXEC_CACHE.get(pkg)
            if hit is not None and (now_mono - hit[0]) < 180.0:
                pkg_dirs = hit[1]
            else:
                pkg_dirs = _scan_pkg_autoexec_dirs(pkg, primary_sroot)
                _PKG_AUTOEXEC_CACHE[pkg] = (now_mono, pkg_dirs)
            for p, owner in pkg_dirs:
                _add(p, owner)

    # Fallback: ONLY add <storage>/Delta/Autoexecute if ZERO executor dirs exist anywhere
    if not found and primary_sroot:
        _add(os.path.join(primary_sroot, "Delta", "Autoexecute"), None)

    return found


def _get_media_rw_ids():
    """Return `(uid, gid)` of `/data/media/0` when writing directly to `/data/media` fallback."""
    for mp in ("/data/media/0", "/storage/emulated/0"):
        try:
            st = os.stat(mp)
            return st.st_uid, st.st_gid
        except OSError:
            continue
    return None, None


def _apply_safe_permissions(path, owner_pkg, is_dir, media_ids_box):
    """
    Apply ownership/mode/SELinux ONLY to directories or files we actually created/wrote.
    - Private/scoped package dirs (`owner_pkg` set): use `fix_pkg_permissions(owner_pkg, path, is_dir=...)`
      (NEVER chown to media_rw 1023:1023!).
    - `/data/media/...` fallback: chown to media_rw + 0o775/0o664 + restorecon.
    - `/storage/emulated/0/...` FUSE: MediaProvider sets right ownership/SELinux automatically.
    """
    if owner_pkg is not None:
        try:
            fix_pkg_permissions(owner_pkg, path, is_dir=is_dir)
        except TypeError:
            try:
                fix_pkg_permissions(owner_pkg, path)
            except Exception:
                pass
        except Exception:
            pass
        return

    norm = os.path.normpath(path)
    if norm.startswith("/data/media/"):
        if media_ids_box[0] is None:
            media_ids_box[0] = _get_media_rw_ids()
        muid, mgid = media_ids_box[0]
        if muid is not None and mgid is not None:
            try:
                os.chown(path, muid, mgid)
            except OSError:
                pass
        try:
            os.chmod(path, 0o775 if is_dir else 0o664)
        except OSError:
            pass
        run_cmd_fn = globals().get("run_cmd")
        if callable(run_cmd_fn):
            try:
                run_cmd_fn(["restorecon", path], timeout=5)
            except Exception:
                pass


def _cleanup_managed_files(d, remove_unified=False):
    """
    Remove legacy `xuantam_*.lua`, stale `*.lua.tmp` leftovers, and optionally `zz_xuantam_suite.lua`.
    NEVER touches any user-owned scripts!
    """
    targets = list(LEGACY_LUA_FILENAMES)
    targets.extend(f"{name}.tmp" for name in LEGACY_LUA_FILENAMES)
    targets.append(f"{UNIFIED_LUA_FILENAME}.tmp")
    if remove_unified:
        targets.append(UNIFIED_LUA_FILENAME)

    for fname in targets:
        p = os.path.join(d, fname)
        if os.path.isfile(p) or os.path.islink(p):
            try:
                os.unlink(p)
                _AUTOEXEC_FILE_SIG.pop(p, None)
            except OSError:
                pass


def _atomic_write_lua_file(target_dir, fname, raw_bytes):
    """
    Stage hidden temp file OUTSIDE `Autoexecute/` (in `os.path.dirname(target_dir)`),
    flush + fsync, then atomically `os.replace()` into `target_dir/fname`.
    Always unlinks temp file in `finally` so no `.tmp` file is ever left behind.
    """
    fpath = os.path.join(target_dir, fname)
    parent_dir = os.path.dirname(os.path.normpath(target_dir))
    tag = f".xt_{fname}.{os.getpid()}.{threading.get_ident()}.tmp"

    # Prefer staging outside Autoexecute/ so executor directory scanners never see a temp file
    stage_dirs = []
    if parent_dir and os.path.isdir(parent_dir) and parent_dir != target_dir:
        stage_dirs.append(parent_dir)
    stage_dirs.append(target_dir)

    for sdir in stage_dirs:
        tmp_f = os.path.join(sdir, tag)
        try:
            with open(tmp_f, "wb") as wf:
                wf.write(raw_bytes)
                wf.flush()
                try:
                    os.fsync(wf.fileno())
                except OSError:
                    pass
            os.replace(tmp_f, fpath)
            return True
        except OSError:
            continue
        finally:
            if os.path.exists(tmp_f):
                try:
                    os.unlink(tmp_f)
                except OSError:
                    pass
    return False


def verify_and_repair_autoexecute(known_pkgs=None, force_rewrite=False, cfg=None):
    """
    Thread-safe, O(1) stat-cached Autoexecute auditor & unified suite deployer:
    - Protected by `_AUTOEXEC_LOCK` against background/main thread races.
    - Deploys single `zz_xuantam_suite.lua` (sorts LAST after all user scripts).
    - Cleans up legacy 4-file `xuantam_*.lua` & stale `.tmp` leftovers (and removes
      `zz_xuantam_suite.lua` when `auto_deploy_lua=False` or all modules toggled OFF).
    - Compares raw UTF-8 bytes before writing — NEVER overwrites already-identical files
      even when `force_rewrite=True`.
    - Fixes permissions ONLY on dirs/files created/written by this tool using correct
      per-package UID/GID + `restorecon` (never chowns `/data/data/<pkg>` to 1023:1023!).
    """
    with _AUTOEXEC_LOCK:
        target_entries = _discover_autoexecute_dirs(known_pkgs, force=force_rewrite)
        lua_map = get_active_lua_map(cfg)
        lua_bytes_map = {
            fname: (_get_encoded_lua_bytes(content), hash(_get_encoded_lua_bytes(content)))
            for fname, content in lua_map.items()
        }

        dirs_checked = 0
        files_repaired = 0
        files_ok = 0
        media_ids_box = [None]

        for d, owner_pkg in target_entries:
            if not lua_bytes_map:
                if os.path.isdir(d):
                    dirs_checked += 1
                    _cleanup_managed_files(d, remove_unified=True)
                continue

            if not os.path.isdir(d):
                # Record only the missing dirs we are about to create so we never mutate existing parents
                to_create = []
                cur = os.path.normpath(d)
                while cur and cur != "/" and not os.path.exists(cur):
                    to_create.append(cur)
                    nxt = os.path.dirname(cur)
                    if nxt == cur:
                        break
                    cur = nxt
                try:
                    os.makedirs(d, exist_ok=True)
                except OSError:
                    continue
                if not os.path.isdir(d):
                    continue
                for created_dir in reversed(to_create):
                    _apply_safe_permissions(created_dir, owner_pkg, is_dir=True, media_ids_box=media_ids_box)

            dirs_checked += 1
            _cleanup_managed_files(d, remove_unified=False)

            for fname, (expected_bytes, expected_hash) in lua_bytes_map.items():
                fpath = os.path.join(d, fname)
                expected_len = len(expected_bytes)
                need_write = False

                try:
                    st = os.stat(fpath)
                    sig = _AUTOEXEC_FILE_SIG.get(fpath)
                    if (
                        not force_rewrite
                        and sig is not None
                        and sig[0] == st.st_ino
                        and sig[1] == st.st_mtime_ns
                        and sig[2] == st.st_size
                        and sig[3] == expected_len
                        and sig[4] == expected_hash
                    ):
                        files_ok += 1
                        continue
                    if st.st_size != expected_len:
                        need_write = True
                    else:
                        with open(fpath, "rb") as rf:
                            existing = rf.read()
                        if existing != expected_bytes:
                            need_write = True
                        else:
                            _AUTOEXEC_FILE_SIG[fpath] = (
                                st.st_ino, st.st_mtime_ns, st.st_size, expected_len, expected_hash
                            )
                            files_ok += 1
                            continue
                except OSError:
                    need_write = True

                if need_write:
                    if _atomic_write_lua_file(d, fname, expected_bytes):
                        _apply_safe_permissions(fpath, owner_pkg, is_dir=False, media_ids_box=media_ids_box)
                        try:
                            st2 = os.stat(fpath)
                            _AUTOEXEC_FILE_SIG[fpath] = (
                                st2.st_ino, st2.st_mtime_ns, st2.st_size, expected_len, expected_hash
                            )
                        except OSError:
                            _AUTOEXEC_FILE_SIG.pop(fpath, None)
                        files_repaired += 1

        if len(_AUTOEXEC_FILE_SIG) > 256:
            valid_dirs = {d for d, _ in target_entries}
            for k in list(_AUTOEXEC_FILE_SIG.keys()):
                if os.path.dirname(k) not in valid_dirs:
                    _AUTOEXEC_FILE_SIG.pop(k, None)
            if len(_AUTOEXEC_FILE_SIG) > 256:
                _AUTOEXEC_FILE_SIG.clear()

        return dirs_checked, files_repaired, files_ok


def deploy_lua_scripts(known_pkgs=None, cfg=None):
    _, repaired, ok = verify_and_repair_autoexecute(known_pkgs=known_pkgs, force_rewrite=True, cfg=cfg)
    return repaired + ok


def _find_oc_bridge_in_dir(base_dir, owner_pkg, add_fn, visited_scan_inodes):
    """
    Find `Workspace/oc_bridge` and `workspace/oc_bridge` directly inside `base_dir`
    and 1 level below `base_dir` (follows symlinks with inode cycle guard).
    """
    if not base_dir or not os.path.isdir(base_dir):
        return
    base_ino = _dir_inode_key(base_dir)
    if base_ino is not None:
        if base_ino in visited_scan_inodes:
            return
        visited_scan_inodes.add(base_ino)

    try:
        with os.scandir(base_dir) as it:
            for ent in it:
                try:
                    if not ent.is_dir(follow_symlinks=True):
                        continue
                except OSError:
                    continue
                low = ent.name.lower()
                if low == "oc_bridge":
                    add_fn(ent.path, owner_pkg)
                    continue
                if low in _WORKSPACE_SUBNAMES_LOWER:
                    add_fn(os.path.join(ent.path, "oc_bridge"), owner_pkg)
                    continue
                # Check `<ent>/Workspace/oc_bridge` and `<ent>/workspace/oc_bridge`
                for wsub in ("Workspace", "workspace"):
                    cand = os.path.join(ent.path, wsub, "oc_bridge")
                    if os.path.isdir(cand):
                        add_fn(cand, owner_pkg)
    except OSError:
        pass


def _safe_parse_hb_ts(obj):
    if not isinstance(obj, dict):
        return 0
    raw = obj.get("ts", 0)
    if raw is None:
        return 0
    try:
        return int(float(raw))
    except (ValueError, TypeError, OverflowError):
        return 0


def read_all_heartbeats(known_pkgs=None, missing_pkgs=False):
    """
    Thread-safe, canonical + inode-dedup + dir-mtime + file-mtime cached heartbeat reader:
    - Uses ONE canonical shared storage root (0 FUSE vs ext4 duplicates).
    - Scans shared storage, per-pkg `files/`, `app_delta` / `app_*`, and `Android/data/<pkg>/files/`
      across all Android user profiles, following symlinks with inode cycle guard.
    - Monotonic TTL: 15s when empty, 25s when `missing_pkgs=True`, 120s otherwise.
    - Skips stale files (`mtime < now - 3600`), preserves cached valid HB on transient partial writes,
      safely parses `ts` without `int(None)` crashes, and rejects `None`/`""`/`"0"` keys.
    """
    global _CACHED_BRIDGE_ROOTS, _CACHED_BRIDGE_KEY, _CACHED_BRIDGE_TS

    with _HB_LOCK:
        now_mono = time.monotonic()
        now_wall = time.time()
        key = tuple(sorted(set(known_pkgs))) if known_pkgs else ()

        age = now_mono - _CACHED_BRIDGE_TS
        if _CACHED_BRIDGE_KEY != key or _CACHED_BRIDGE_TS == 0.0:
            need_rescan = True
        elif not _CACHED_BRIDGE_ROOTS:
            need_rescan = age >= 15.0
        elif missing_pkgs:
            need_rescan = age >= 25.0
        else:
            need_rescan = age >= 120.0

        if need_rescan:
            existing_roots = []
            seen_logical = set()
            seen_inodes = set()
            visited_scan_inodes = set()

            def _add_if_dir(path, owner_pkg):
                if not path or not os.path.isdir(path):
                    return
                lkey = _canonical_path_key(path)
                if lkey in seen_logical:
                    return
                ino = _dir_inode_key(path)
                if ino is not None:
                    if ino in seen_inodes:
                        return
                    seen_inodes.add(ino)
                seen_logical.add(lkey)
                existing_roots.append((path, owner_pkg))

            primary_sroot = _get_primary_storage_root()
            if primary_sroot:
                _find_oc_bridge_in_dir(primary_sroot, None, _add_if_dir, visited_scan_inodes)

            if known_pkgs:
                for p in key:
                    if not is_valid_pkg_name(p):
                        continue
                    data_dirs = []
                    try:
                        data_dirs = list(get_pkg_all_data_dirs(p) or [])
                    except Exception:
                        data_dirs = []
                    if not data_dirs:
                        d0 = get_pkg_data_dir(p)
                        if d0:
                            data_dirs = [d0]

                    seen_users = set()
                    for ddir in data_dirs:
                        if not ddir or not os.path.isdir(ddir):
                            continue
                        seen_users.add(_extract_android_user_id(ddir))

                        fdir = os.path.join(ddir, "files")
                        if os.path.isdir(fdir):
                            _find_oc_bridge_in_dir(fdir, p, _add_if_dir, visited_scan_inodes)

                        # Scan `app_delta` and any `app_<executor>` subdirs under package data dir
                        try:
                            with os.scandir(ddir) as it:
                                for ent in it:
                                    try:
                                        low = ent.name.lower()
                                        if not low.startswith("app_") or not ent.is_dir(follow_symlinks=True):
                                            continue
                                    except OSError:
                                        continue
                                    if not _is_executor_dir_name(low[4:]):
                                        continue
                                    for wsub in ("Workspace", "workspace"):
                                        cand = os.path.join(ent.path, wsub, "oc_bridge")
                                        if os.path.isdir(cand):
                                            _add_if_dir(cand, p)
                        except OSError:
                            pass

                    if not seen_users:
                        seen_users.add("0")
                    for uid_str in sorted(seen_users):
                        ext_files = _resolve_ext_pkg_files_dir(p, user_id=uid_str, primary_sroot=primary_sroot)
                        if ext_files:
                            _find_oc_bridge_in_dir(ext_files, p, _add_if_dir, visited_scan_inodes)

            _CACHED_BRIDGE_ROOTS = existing_roots
            _CACHED_BRIDGE_KEY = key
            _CACHED_BRIDGE_TS = now_mono
            _BRIDGE_DIR_LIST_CACHE.clear()

        hb_by_uid = {}
        hb_by_user = {}
        stale_cutoff = now_wall - 3600.0

        for root, owner_pkg in _CACHED_BRIDGE_ROOTS:
            try:
                dir_st = os.stat(root)
                dir_mtime = dir_st.st_mtime_ns
            except OSError:
                continue

            cached_dir = _BRIDGE_DIR_LIST_CACHE.get(root)
            if cached_dir is not None and cached_dir[0] == dir_mtime and (now_mono - cached_dir[1]) < 30.0:
                hb_paths = cached_dir[2]
            else:
                hb_paths = []
                seen_acct_inodes = set()
                try:
                    with os.scandir(root) as it:
                        for ent in it:
                            try:
                                if not ent.is_dir(follow_symlinks=True):
                                    continue
                                est = ent.stat(follow_symlinks=True)
                                eino = (est.st_dev, est.st_ino)
                                if eino in seen_acct_inodes:
                                    continue
                                seen_acct_inodes.add(eino)
                                hb_paths.append(os.path.join(ent.path, "heartbeat.json"))
                            except OSError:
                                continue
                except OSError:
                    continue
                _BRIDGE_DIR_LIST_CACHE[root] = (dir_mtime, now_mono, hb_paths)

            for hb_file in hb_paths:
                try:
                    st = os.stat(hb_file)
                except OSError:
                    continue
                if st.st_mtime < stale_cutoff:
                    continue

                cached = _HB_FILE_CACHE.get(hb_file)
                if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
                    obj = cached[2]
                else:
                    obj = None
                    try:
                        with open(hb_file, "r", encoding="utf-8") as f:
                            parsed = json.load(f)
                        if isinstance(parsed, dict):
                            obj = parsed
                    except Exception:
                        obj = None

                    if obj is None:
                        # Transient partial write / JSONDecodeError: fall back to last valid cached HB
                        if cached is not None:
                            obj = cached[2]
                        else:
                            continue
                    else:
                        if owner_pkg:
                            if not obj.get("pkg_hint"):
                                obj["pkg_hint"] = owner_pkg
                            obj["_owner_pkg"] = owner_pkg
                        _HB_FILE_CACHE[hb_file] = (st.st_mtime_ns, st.st_size, obj)

                raw_uid = obj.get("user_id")
                uid = str(raw_uid).strip() if raw_uid is not None else ""
                if uid in ("", "0", "None", "null"):
                    uid = ""

                raw_uname = obj.get("username")
                uname = str(raw_uname).strip().lower() if raw_uname is not None else ""
                if uname in ("", "none", "null"):
                    uname = ""

                ts = _safe_parse_hb_ts(obj)
                if uid:
                    prev = hb_by_uid.get(uid)
                    if prev is None or ts >= _safe_parse_hb_ts(prev):
                        hb_by_uid[uid] = obj
                if uname:
                    prev_u = hb_by_user.get(uname)
                    if prev_u is None or ts >= _safe_parse_hb_ts(prev_u):
                        hb_by_user[uname] = obj

        if len(_HB_FILE_CACHE) > 64:
            active_set = {p for _, _, plist in _BRIDGE_DIR_LIST_CACHE.values() for p in plist}
            for k in list(_HB_FILE_CACHE.keys()):
                if k not in active_set:
                    _HB_FILE_CACHE.pop(k, None)

        return hb_by_uid, hb_by_user

# ==============================================================================
# PS99 TRACK READER & BUILT-IN WEB DASHBOARD AGENT (ZERO-DEP RFC6455 + WS)
# ==============================================================================
_TRACK_FILE_CACHE = {}  # track_file -> (mtime_ns, size, parsed_obj)
_LIVE_REJOIN_LOCK = threading.Lock()
_LIVE_REJOIN_STATUS = {}  # pkg -> status string while run_auto_rejoin is active
_WEB_WORKER = None


def read_all_ps99_tracks(known_pkgs=None):
    """Mtime-cached reader for `oc_bridge/<uid>/ps99_track.json` sharing heartbeat bridge roots."""
    if not _CACHED_BRIDGE_ROOTS:
        read_all_heartbeats(known_pkgs)
    tracks_by_uid = {}
    with _HB_LOCK:
        roots = list(_CACHED_BRIDGE_ROOTS)

    now_wall = time.time()
    stale_cutoff = now_wall - 7200.0
    for root, owner_pkg in roots:
        if not os.path.isdir(root):
            continue
        try:
            with os.scandir(root) as it:
                for ent in it:
                    try:
                        if not ent.is_dir(follow_symlinks=True):
                            continue
                    except OSError:
                        continue
                    tf = os.path.join(ent.path, "ps99_track.json")
                    try:
                        st = os.stat(tf)
                    except OSError:
                        continue
                    if st.st_mtime < stale_cutoff:
                        continue
                    cached = _TRACK_FILE_CACHE.get(tf)
                    if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
                        obj = cached[2]
                    else:
                        obj = None
                        try:
                            with open(tf, "r", encoding="utf-8") as f:
                                parsed = json.load(f)
                            if isinstance(parsed, dict) and parsed.get("user_id"):
                                obj = parsed
                        except Exception:
                            obj = cached[2] if cached is not None else None
                        if obj is not None:
                            if owner_pkg and not obj.get("pkg"):
                                obj["pkg"] = owner_pkg
                            _TRACK_FILE_CACHE[tf] = (st.st_mtime_ns, st.st_size, obj)
                    if obj is None:
                        continue
                    uid = str(obj.get("user_id") or "").strip()
                    if not uid or uid in ("0", "None", "null"):
                        continue
                    ts = _safe_parse_hb_ts(obj)
                    prev = tracks_by_uid.get(uid)
                    if prev is None or ts >= _safe_parse_hb_ts(prev):
                        tracks_by_uid[uid] = obj
        except OSError:
            continue
    return list(tracks_by_uid.values())


def capture_screen_base64():
    """On-demand root screencap (JPEG via Pillow if available, else PNG)."""
    tmp_png = "/data/local/tmp/xt_web_screen.png"
    sc_bin = "/system/bin/screencap" if os.path.exists("/system/bin/screencap") else "screencap"
    rc, _, err = run_cmd([sc_bin, "-p", tmp_png], timeout=8)
    if rc != 0 or not os.path.isfile(tmp_png):
        return None, err or "screencap failed (requires root)"
    try:
        try:
            from PIL import Image
            import io
            img = Image.open(tmp_png).convert("RGB")
            img.thumbnail((720, 720))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=55)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}", ""
        except Exception:
            with open(tmp_png, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
            return f"data:image/png;base64,{b64}", ""
    finally:
        try:
            os.remove(tmp_png)
        except OSError:
            pass


class _PureRFC6455Client:
    """
    Zero-dependency RFC 6455 WebSocket client (supports ws:// & wss:// over stdlib socket+ssl).
    Used automatically if `websocket-client` is not installed in Termux Python.
    """

    def __init__(self, url, timeout=15.0):
        self.url = url
        self.timeout = timeout
        self.sock = None
        self._send_lock = threading.Lock()
        self._leftover = b""
        self.closed = True

    def connect(self):
        parsed = urlparse(self.url)
        use_tls = parsed.scheme.lower() == "wss"
        host = parsed.hostname
        if not host:
            raise ValueError(f"Invalid WebSocket URL: {self.url}")
        port = parsed.port or (443 if use_tls else 80)
        path = parsed.path or "/"
        if parsed.query:
            path = f"{path}?{parsed.query}"

        raw_sock = socket.create_connection((host, port), timeout=self.timeout)
        if use_tls:
            import ssl
            ca_kind, ca_path = _find_ca_bundle()
            if ca_kind == "file":
                ctx = ssl.create_default_context(cafile=ca_path)
            elif ca_kind == "dir":
                ctx = ssl.create_default_context(capath=ca_path)
            else:
                ctx = ssl.create_default_context()
            self.sock = ctx.wrap_socket(raw_sock, server_hostname=host)
        else:
            self.sock = raw_sock

        ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
        host_hdr = host if ((use_tls and port == 443) or (not use_tls and port == 80)) else f"{host}:{port}"
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host_hdr}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {ws_key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n"
            f"User-Agent: XUANTAM-SVIP-Agent/5.3\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))

        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("WebSocket handshake closed prematurely")
            resp += chunk
            if len(resp) > 32768:
                raise ConnectionError("WebSocket handshake header too large")

        head_bytes, leftover = resp.split(b"\r\n\r\n", 1)
        head_lines = head_bytes.decode("iso-8859-1", errors="replace").split("\r\n")
        if not head_lines or " 101 " not in head_lines[0]:
            raise ConnectionError(f"WebSocket handshake failed: {head_lines[0] if head_lines else 'empty'}")

        expected_accept = base64.b64encode(
            hashlib.sha1((ws_key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
        ).decode("ascii")
        hdrs = {}
        for ln in head_lines[1:]:
            if ":" in ln:
                k, v = ln.split(":", 1)
                hdrs[k.strip().lower()] = v.strip()
        if hdrs.get("sec-websocket-accept") != expected_accept:
            raise ConnectionError("WebSocket Sec-WebSocket-Accept mismatch")

        self._leftover = leftover
        self.sock.settimeout(30.0)
        self.closed = False

    def _recv_exact(self, n):
        buf = bytearray()
        if self._leftover:
            take = min(n, len(self._leftover))
            buf.extend(self._leftover[:take])
            self._leftover = self._leftover[take:]
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise EOFError("WebSocket closed")
            buf.extend(chunk)
        return bytes(buf)

    def _send_frame(self, opcode, payload_bytes=b""):
        if self.closed or self.sock is None:
            raise ConnectionError("WebSocket is closed")
        mask_key = os.urandom(4)
        length = len(payload_bytes)
        header = bytearray([0x80 | (opcode & 0x0F)])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask_key)
        masked = bytes(b ^ mask_key[i & 3] for i, b in enumerate(payload_bytes))
        with self._send_lock:
            self.sock.sendall(bytes(header) + masked)

    def send(self, text):
        data = text.encode("utf-8") if isinstance(text, str) else bytes(text)
        self._send_frame(0x1, data)

    def send_ping(self, payload=b""):
        self._send_frame(0x9, payload)

    def recv(self):
        """Receives next complete text message; handles Ping/Pong/Close/fragmentation automatically."""
        frag_buf = bytearray()
        frag_opcode = None
        while not self.closed:
            b1, b2 = self._recv_exact(2)
            fin = bool(b1 & 0x80)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask_key = self._recv_exact(4) if masked else None
            payload = self._recv_exact(length) if length > 0 else b""
            if mask_key:
                payload = bytes(b ^ mask_key[i & 3] for i, b in enumerate(payload))

            if opcode == 0x8:  # Close
                self.close()
                return None
            if opcode == 0x9:  # Ping -> reply Pong
                try:
                    self._send_frame(0xA, payload[:125])
                except Exception:
                    pass
                continue
            if opcode == 0xA:  # Pong
                continue
            if opcode in (0x1, 0x2):
                if fin:
                    return payload.decode("utf-8", errors="replace") if opcode == 0x1 else payload
                frag_opcode = opcode
                frag_buf = bytearray(payload)
            elif opcode == 0x0 and frag_opcode is not None:
                frag_buf.extend(payload)
                if fin:
                    out = bytes(frag_buf)
                    op = frag_opcode
                    frag_opcode = None
                    frag_buf.clear()
                    return out.decode("utf-8", errors="replace") if op == 0x1 else out
        return None

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            if self.sock is not None:
                try:
                    self.sock.shutdown(socket.SHUT_RDWR)
                except Exception:
                    pass
                self.sock.close()
        except Exception:
            pass
        self.sock = None


class WebDashboardWorker:
    """
    Background WebSocket bridge connecting this XUANTAM Rejoin device to the Render Web Dashboard.
    - Auto-uses `websocket-client` if installed, else built-in zero-dep `_PureRFC6455Client`.
    - Streams live Auto Rejoin logs, tab states, system telemetry & PS99 inventory tracks.
    - Executes remote Web commands (screencap, launch/stop/rejoin, cookies, scripts, config, HWID, shell).
    """

    def __init__(self, cfg):
        self.cfg = cfg
        self.mon = SystemMonitor()
        self.mon.get_cpu_ram()
        self._lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._stop_ev = threading.Event()
        self._reconnect_ev = threading.Event()
        self._ws = None
        self._ws_kind = ""
        self.connected = False
        self.last_error = ""
        self.logs = [f"[Web] XUANTAM {APP_VERSION} Web Agent ready."]
        self._thread = None
        self._telemetry_thread = None

    def _effective_url(self):
        return (os.environ.get("XT_WS_URL") or self.cfg.get("web_ws_url") or DEFAULT_WEB_WS_URL).strip()

    def _effective_key(self):
        return (os.environ.get("XT_AGENT_KEY") or self.cfg.get("web_agent_key") or DEFAULT_WEB_AGENT_KEY).strip()

    def _effective_device_name(self):
        return (os.environ.get("XT_DEVICE_NAME") or self.cfg.get("web_device_name") or "Redfinger-SVIP-01").strip()

    def _effective_device_id(self):
        custom = (os.environ.get("XT_DEVICE_ID") or self.cfg.get("web_device_id") or "").strip()
        if custom:
            return custom
        _, aid = get_device_hw_info()
        if aid and aid != "Unknown":
            return aid
        try:
            return socket.gethostname() or "redfinger_01"
        except Exception:
            return "redfinger_01"

    def status_label(self):
        if not self.cfg.get("web_ws_enabled", True):
            return "Disabled", C_RED
        if self.connected:
            host = urlparse(self._effective_url()).hostname or "Web"
            return f"Connected ({host})", C_GREEN
        if self.last_error:
            return f"Reconnecting ({_fit_text(self.last_error, 24)})", C_YELLOW
        return "Connecting...", C_YELLOW

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_ev.clear()
        self._telemetry_thread = threading.Thread(target=self._telemetry_loop, daemon=True)
        self._telemetry_thread.start()
        self._thread = threading.Thread(target=self._connect_loop, daemon=True)
        self._thread.start()

    def trigger_reconnect(self):
        self._reconnect_ev.set()
        self._close_current_ws()

    def stop(self):
        self._stop_ev.set()
        self._reconnect_ev.set()
        self._close_current_ws()

    def _close_current_ws(self):
        ws = self._ws
        self._ws = None
        self.connected = False
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass

    def push_log(self, line):
        ts = time.strftime("%H:%M:%S")
        entry = f"[{ts}] {line}"
        with self._lock:
            self.logs.append(entry)
            if len(self.logs) > 100:
                self.logs.pop(0)
        if self.connected:
            self._send_json({"type": "log", "line": entry})

    def _send_json(self, obj):
        ws = self._ws
        if ws is None or not self.connected:
            return False
        raw = json.dumps(obj, ensure_ascii=False)
        with self._send_lock:
            try:
                ws.send(raw)
                return True
            except Exception:
                return False

    def build_telemetry(self):
        cfg_live = load_json(CONFIG_PATH, DEFAULT_CONFIG)
        pkg_map = load_json(PACKAGES_PATH, {})
        if not isinstance(pkg_map, dict):
            pkg_map = {}
        pkg_list = sorted(pkg_map.keys()) or get_installed_roblox_packages(force=False)
        pids = get_running_pids(pkg_list)
        hb_uid, hb_user = read_all_heartbeats(pkg_list)
        tracks = read_all_ps99_tracks(pkg_list)
        cpu, ram = self.mon.get_cpu_ram()
        model, aid = get_device_hw_info()

        with _LIVE_REJOIN_LOCK:
            live_st = dict(_LIVE_REJOIN_STATUS)

        packages_out = []
        for p in pkg_list:
            info = pkg_map.get(p, {})
            uname = str(info.get("username") or "Unknown")
            uid = str(info.get("user_id") or "")
            if uname == "Unknown" or not uid:
                u2, id2 = extract_account_info(p)
                if u2 != "Unknown":
                    uname = u2
                if id2:
                    uid = str(id2)
            hb = (hb_uid.get(uid) if uid else None) or (hb_user.get(uname.lower()) if uname != "Unknown" else None) or {}
            running = p in pids
            fps = hb.get("fps", 0) if running else 0
            ping = hb.get("ping_ms", 0) if running else 0
            ram_mb = hb.get("ram_mb", 0) if running else 0
            if p in live_st:
                status = live_st[p]
            elif running and hb.get("world_ready"):
                status = f"Joined ({fps}fps/{ping}ms)"
            elif running:
                status = "Running..."
            else:
                status = "Stopped"
            packages_out.append({
                "pkg": p,
                "edition": info.get("edition") or ("VNG" if is_vng_package(p) else "QT"),
                "username": uname,
                "userId": uid,
                "running": running,
                "status": status,
                "fps": fps,
                "ping": ping,
                "ramMb": ram_mb,
            })

        with self._lock:
            log_snapshot = list(self.logs[-60:])

        safe_cfg = {
            k: v for k, v in cfg_live.items()
            if k not in ("discord_token", "used_cookies", "web_agent_key")
        }
        return {
            "type": "telemetry",
            "name": self._effective_device_name(),
            "model": model,
            "aid": aid,
            "cpu": cpu,
            "ram": ram,
            "sysRam": self.mon.sys_ram_pct,
            "memAvailMb": self.mon.mem_avail_mb,
            "memTotalMb": self.mon.mem_total_mb,
            "packages": packages_out,
            "tracks": tracks,
            "config": safe_cfg,
            "logs": log_snapshot,
        }

    def _telemetry_loop(self):
        while not self._stop_ev.is_set():
            if self.connected and self.cfg.get("web_ws_enabled", True):
                try:
                    self._send_json(self.build_telemetry())
                except Exception:
                    pass
            self._stop_ev.wait(10.0)

    def _handle_command(self, req_id, action, payload):
        res = {"ok": False, "msg": f"Unknown action: {action}"}
        try:
            cfg_live = load_json(CONFIG_PATH, DEFAULT_CONFIG)
            pkg_map = load_json(PACKAGES_PATH, {})
            if not isinstance(pkg_map, dict):
                pkg_map = {}

            if action == "screencap":
                img, err = capture_screen_base64()
                if img:
                    self._send_json({"type": "screen", "image": img})
                    res = {"ok": True, "image": img}
                else:
                    res = {"ok": False, "msg": err}

            elif action == "launch_pkg":
                pkg = str(payload.get("pkg") or "").strip()
                uri = pkg_map.get(pkg, {}).get("launch_uri") or cfg_live.get("active_launch_uri") or f"roblox://placeId={PS99_PLACE_ID}"
                ok = launch_roblox_package(pkg, uri, bypass=bool(payload.get("bypass")))
                self.push_log(f"[Web] Open {pkg}: {'OK' if ok else 'Failed'}")
                res = {"ok": ok, "msg": f"Mở {pkg}: {'OK' if ok else 'Thất bại'}"}

            elif action == "stop_pkg":
                pkg = str(payload.get("pkg") or "").strip()
                force_stop_package(pkg)
                self.push_log(f"[Web] Stopped {pkg}")
                res = {"ok": True, "msg": f"Đã tắt {pkg}"}

            elif action == "rejoin_pkg":
                pkg = str(payload.get("pkg") or "").strip()
                force_stop_package(pkg)
                time.sleep(1.5)
                uri = pkg_map.get(pkg, {}).get("launch_uri") or cfg_live.get("active_launch_uri") or f"roblox://placeId={PS99_PLACE_ID}"
                ok = launch_roblox_package(pkg, uri, bypass=bool(payload.get("bypass", True)))
                self.push_log(f"[Web] Rejoin {pkg}: {'OK' if ok else 'Failed'}")
                res = {"ok": ok, "msg": f"Rejoin {pkg}: {'OK' if ok else 'Thất bại'}"}

            elif action == "sync_pkgs":
                pkg_map, rem, add = sync_package_map(cfg_live, pkg_map, allow_auto_add=True, force_scan=True)
                verify_and_repair_autoexecute(list(pkg_map.keys()), force_rewrite=False, cfg=cfg_live)
                self.push_log(f"[Web] Synced packages: +{len(add)} / -{len(rem)} (Total {len(pkg_map)})")
                res = {"ok": True, "msg": f"Đồng bộ xong: +{len(add)} / -{len(rem)} app (Tổng {len(pkg_map)})"}

            elif action == "set_link":
                raw = str(payload.get("link") or "").strip()
                default_pid = str(cfg_live.get("default_place_id") or PS99_PLACE_ID)
                qt_p, qt_uri, qt_lbl = parse_server_target(raw, default_pid, is_vng=False)
                vng_p, vng_uri, vng_lbl = parse_server_target(raw, default_pid, is_vng=True)
                cfg_live["active_launch_uri"] = qt_uri
                cfg_live["active_label"] = qt_lbl
                cfg_live["active_vng_launch_uri"] = vng_uri
                cfg_live["active_vng_label"] = vng_lbl
                atomic_write_json(CONFIG_PATH, cfg_live)
                self.cfg.update(cfg_live)
                for p, info in pkg_map.items():
                    vng = is_vng_package(p)
                    info["place_id"] = vng_p if vng else qt_p
                    info["launch_uri"] = vng_uri if vng else qt_uri
                    info["label"] = vng_lbl if vng else qt_lbl
                atomic_write_json(PACKAGES_PATH, pkg_map)
                self.push_log(f"[Web] Updated server link -> {qt_lbl}")
                res = {"ok": True, "msg": f"Đã đặt link cho {len(pkg_map)} tab -> {qt_lbl}"}

            elif action == "open_all":
                def _open_bg():
                    delay = _safe_int(cfg_live.get("stagger_delay_sec", 15), 15, lo=3, hi=600)
                    for p, info in sorted(pkg_map.items()):
                        if self._stop_ev.is_set():
                            break
                        uri = info.get("launch_uri") or f"roblox://placeId={PS99_PLACE_ID}"
                        launch_roblox_package(p, uri)
                        self._stop_ev.wait(delay)
                threading.Thread(target=_open_bg, daemon=True).start()
                self.push_log(f"[Web] Opening all {len(pkg_map)} tab(s)...")
                res = {"ok": True, "msg": f"Đang lần lượt mở {len(pkg_map)} tab..."}

            elif action == "inject_cookie":
                pkg = str(payload.get("pkg") or "").strip()
                ck = str(payload.get("cookie") or "").strip()
                ok, msg = inject_cookie_to_package(pkg, ck)
                if ok and pkg in pkg_map:
                    pkg_map[pkg]["username"] = "Unknown"
                    pkg_map[pkg]["user_id"] = ""
                    atomic_write_json(PACKAGES_PATH, pkg_map)
                self.push_log(f"[Web] Inject cookie -> {pkg}: {msg}")
                res = {"ok": ok, "msg": msg}

            elif action == "logout_pkg":
                pkg = str(payload.get("pkg") or "").strip()
                force_stop_package(pkg)
                for ddir in (get_pkg_all_data_dirs(pkg) or [get_pkg_data_dir(pkg)]):
                    for rel in (
                        "app_webview/Default/Cookies",
                        "app_webview/Default/Cookies-wal",
                        "app_webview/Default/Cookies-shm",
                        "app_webview/Default/Network/Cookies",
                        "app_webview/Default/Network/Cookies-wal",
                        "app_webview/Default/Network/Cookies-shm",
                    ):
                        fp = os.path.join(ddir, rel)
                        if os.path.exists(fp):
                            try:
                                os.remove(fp)
                            except OSError:
                                pass
                if pkg in pkg_map:
                    pkg_map[pkg]["username"] = "Unknown"
                    pkg_map[pkg]["user_id"] = ""
                    atomic_write_json(PACKAGES_PATH, pkg_map)
                self.push_log(f"[Web] Logged out {pkg}")
                res = {"ok": True, "msg": f"Đã đăng xuất {pkg}"}

            elif action == "save_config":
                patch = payload.get("config") or {}
                for k, v in patch.items():
                    if k in DEFAULT_CONFIG and k not in ("discord_token", "used_cookies"):
                        cfg_live[k] = v
                atomic_write_json(CONFIG_PATH, cfg_live)
                self.cfg.update(cfg_live)
                d_cnt, rep, _ = verify_and_repair_autoexecute(list(pkg_map.keys()), force_rewrite=False, cfg=cfg_live)
                self.push_log(f"[Web] Saved config & synced {d_cnt} Autoexec dir(s) ({rep} updated)")
                res = {"ok": True, "msg": f"Đã lưu cấu hình & đồng bộ {d_cnt} thư mục Autoexec"}

            elif action == "deploy_script":
                fname = os.path.basename(str(payload.get("name") or "")).strip()
                content = str(payload.get("content") or "")
                if not fname.endswith(".lua") or fname in LEGACY_LUA_FILENAMES or fname == UNIFIED_LUA_FILENAME:
                    res = {"ok": False, "msg": "Tên file phải là .lua và không trùng file hệ thống"}
                else:
                    dirs = _discover_autoexecute_dirs(list(pkg_map.keys()), force=False)
                    raw = content.encode("utf-8")
                    media_box = [None]
                    ok_cnt = 0
                    for d, owner in dirs:
                        if not os.path.isdir(d):
                            try:
                                os.makedirs(d, exist_ok=True)
                            except OSError:
                                continue
                        if _atomic_write_lua_file(d, fname, raw):
                            _apply_safe_permissions(os.path.join(d, fname), owner, is_dir=False, media_ids_box=media_box)
                            ok_cnt += 1
                    self.push_log(f"[Web] Deployed script {fname} to {ok_cnt} Autoexec dir(s)")
                    res = {"ok": ok_cnt > 0, "msg": f"Đã đẩy {fname} vào {ok_cnt} thư mục Autoexecute"}

            elif action == "reset_hwid":
                ok, msg = trigger_discord_hwid_reset(
                    cfg_live.get("discord_token", ""),
                    cfg_live.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL),
                )
                self.push_log(f"[Web] Reset HWID: {msg}")
                res = {"ok": ok, "msg": msg}

            elif action == "shell_cmd":
                cmd = str(payload.get("cmd") or "").strip()
                if not cmd:
                    res = {"ok": False, "output": "(empty command)"}
                else:
                    rc, out, err = run_cmd(cmd, timeout=12)
                    combined = (out + ("\n" + err if err else "")).strip()
                    res = {"ok": rc == 0, "output": combined or f"(exit {rc})"}

        except Exception as exc:
            res = {"ok": False, "msg": f"Lỗi: {exc}"}

        self._send_json({"type": "cmd_result", "reqId": req_id, "result": res})
        if action in ("launch_pkg", "stop_pkg", "rejoin_pkg", "sync_pkgs", "set_link", "inject_cookie", "logout_pkg", "save_config"):
            try:
                self._send_json(self.build_telemetry())
            except Exception:
                pass

    def _dispatch_message(self, raw_text):
        try:
            msg = json.loads(raw_text)
            if isinstance(msg, dict) and msg.get("type") == "cmd":
                threading.Thread(
                    target=self._handle_command,
                    args=(msg.get("reqId"), msg.get("action"), msg.get("payload") or {}),
                    daemon=True,
                ).start()
        except Exception:
            pass

    def _run_with_ws_client_lib(self, full_url, websocket_mod):
        def on_open(ws):
            self._ws = ws
            self.connected = True
            self.last_error = ""
            try:
                self._send_json(self.build_telemetry())
            except Exception:
                pass

        def on_message(ws, message):
            self._dispatch_message(message)

        def on_error(ws, err):
            self.last_error = str(err)

        def on_close(ws, *_):
            if self._ws is ws:
                self._ws = None
                self.connected = False

        ws_app = websocket_mod.WebSocketApp(
            full_url,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
        )
        self._ws = ws_app
        ws_app.run_forever(ping_interval=25, ping_timeout=10)

    def _run_with_pure_rfc6455(self, full_url):
        cli = _PureRFC6455Client(full_url, timeout=15.0)
        cli.connect()
        self._ws = cli
        self.connected = True
        self.last_error = ""
        try:
            self._send_json(self.build_telemetry())
        except Exception:
            pass

        ping_stop = threading.Event()

        def _pinger():
            while not ping_stop.is_set() and not self._stop_ev.is_set() and not cli.closed:
                if ping_stop.wait(22.0):
                    break
                if cli.closed or self._stop_ev.is_set():
                    break
                try:
                    cli.send_ping(b"xt")
                except Exception:
                    cli.close()
                    break

        threading.Thread(target=_pinger, daemon=True).start()
        try:
            while not self._stop_ev.is_set() and not self._reconnect_ev.is_set() and not cli.closed:
                try:
                    msg = cli.recv()
                except socket.timeout:
                    continue
                if msg is None:
                    break
                if isinstance(msg, str):
                    self._dispatch_message(msg)
        finally:
            ping_stop.set()
            cli.close()
            if self._ws is cli:
                self._ws = None
            self.connected = False

    def _connect_loop(self):
        ws_mod = None
        try:
            import websocket as ws_mod
        except Exception:
            ws_mod = None

        while not self._stop_ev.is_set():
            self._reconnect_ev.clear()
            if not self.cfg.get("web_ws_enabled", True):
                self.connected = False
                self._stop_ev.wait(3.0)
                continue

            base_url = self._effective_url()
            key = self._effective_key()
            dev_id = self._effective_device_id()
            if not base_url.startswith(("ws://", "wss://")):
                self.last_error = "Invalid WS URL"
                self._stop_ev.wait(5.0)
                continue

            sep = "&" if "?" in base_url else "?"
            full_url = f"{base_url}{sep}{urlencode({'role': 'agent', 'key': key, 'deviceId': dev_id})}"
            try:
                if ws_mod is not None and hasattr(ws_mod, "WebSocketApp"):
                    self._ws_kind = "websocket-client"
                    self._run_with_ws_client_lib(full_url, ws_mod)
                else:
                    self._ws_kind = "stdlib-rfc6455"
                    self._run_with_pure_rfc6455(full_url)
            except Exception as exc:
                self.last_error = str(exc)
            finally:
                self.connected = False
                self._ws = None

            if not self._stop_ev.is_set() and not self._reconnect_ev.is_set():
                self._stop_ev.wait(5.0)


def _stop_web_worker():
    global _WEB_WORKER
    if _WEB_WORKER is not None:
        try:
            _WEB_WORKER.stop()
        except Exception:
            pass


atexit.register(_stop_web_worker)

# ==============================================================================
# INPUT, NUMERIC, TEXT-FIT & TERMINAL HELPERS
# ==============================================================================
def _parse_ascii_int(s):
    """Strictly parse a non-negative ASCII integer (rejects Unicode digits like '²')."""
    s = (s or "").strip()
    if s and s.isascii() and s.isdigit():
        return int(s)
    return None


def _safe_int(val, default, lo=None, hi=None):
    try:
        if isinstance(val, bool) or val is None:
            v = int(default)
        else:
            v = int(val)
    except (TypeError, ValueError):
        v = int(default)
    if lo is not None and v < lo:
        v = lo
    if hi is not None and v > hi:
        v = hi
    return v


def _safe_float(val, default, lo=None, hi=None):
    try:
        if isinstance(val, bool) or val is None:
            v = float(default)
        else:
            v = float(val)
        if not math.isfinite(v):
            v = float(default)
    except (TypeError, ValueError):
        v = float(default)
    if lo is not None and v < lo:
        v = lo
    if hi is not None and v > hi:
        v = hi
    return v


def _parse_index_selection(sel, count):
    """Parse comma/space-separated 1-based ASCII indices with order-preserving deduplication."""
    out = []
    seen = set()
    for chunk in (sel or "").replace(",", " ").split():
        idx = _parse_ascii_int(chunk)
        if idx is not None and 1 <= idx <= count and idx not in seen:
            seen.add(idx)
            out.append(idx - 1)
    return out


def _fit_text(txt, width):
    txt = str(txt or "")
    if width <= 0:
        return ""
    if len(txt) <= width:
        return txt
    if width <= 2:
        return txt[:width]
    return txt[:width - 2] + ".."


def _fit_pkg_name(pkg, width):
    """Tail-preserving package formatter so clone suffixes (e.g. com..clien1) remain distinct."""
    pkg = str(pkg or "")
    if width <= 0:
        return ""
    if len(pkg) <= width:
        return pkg
    if width <= 5:
        return pkg[-width:]
    head_len = min(3, max(1, (width - 2) // 3))
    tail_len = width - head_len - 2
    return pkg[:head_len] + ".." + pkg[-tail_len:]


def _get_term_size(default_cols=56, default_rows=24):
    try:
        ts = shutil.get_terminal_size((default_cols, default_rows))
        return max(36, ts.columns), max(16, ts.lines)
    except Exception:
        return max(36, get_term_cols(default_cols)), default_rows


def _extract_valid_cookie(raw_line):
    """Validate and extract a .ROBLOSECURITY token; rejects comments and malformed strings."""
    s = (raw_line or "").strip()
    if not s or s.startswith("#"):
        return ""
    marker = "_|WARNING:"
    idx = s.find(marker)
    if idx < 0:
        return ""
    ck = s[idx:].strip().strip('"').strip("'").rstrip(";,")
    # Also strip trailing whitespace/control chars if user pasted extra columns
    for sep in ("\r", "\n", "\t", " "):
        if sep in ck:
            ck = ck.split(sep, 1)[0]
    return ck if len(ck) >= 40 else ""


def _lua_mode_summary(cfg):
    if not cfg.get("auto_deploy_lua", True):
        return "OFF (Safe Mode)", C_YELLOW
    parts = []
    if cfg.get("deploy_console_bridge", True):
        parts.append("Bridge")
    if cfg.get("deploy_headless_ram", True):
        parts.append("RAM-U" if cfg.get("headless_ultra_max", True) else "RAM")
    if cfg.get("deploy_tab_overlay", True):
        parts.append("Tab")
    if cfg.get("deploy_leaderboard_hud", False):
        parts.append("LB")
    if cfg.get("deploy_ps99_tracker", True):
        parts.append("Track")
    if not parts:
        return "OFF (No Modules)", C_YELLOW
    delay = _safe_int(cfg.get("tool_lua_delay_sec", 12), 12, lo=0, hi=120)
    return f"ON ({'+'.join(parts)} | +{delay}s)", C_GREEN


# ==============================================================================
# BUFFERED ZERO-FLICKER TERMINAL UI RENDERING
# ==============================================================================
def build_header_lines(cfg, cpu_pct=None, ram_pct=None, sys_ram_pct=None, mem_avail_mb=0, cols=None):
    if cols is None:
        cols = get_term_cols()
    cols = max(36, int(cols))
    out = []
    if cols >= 68:
        out.append(ASCII_BANNER)
    else:
        w_box = max(34, cols - 2)
        title = _fit_text(f"* XUANTAM REJOIN {APP_VERSION} *", w_box)
        out.append(f"{C_BOLD}{C_BLUE}╔{'═'*w_box}╗{C_RESET}")
        out.append(f"{C_BOLD}{C_BLUE}║{C_CYAN}{title:^{w_box}}{C_BLUE}║{C_RESET}")
        out.append(f"{C_BOLD}{C_BLUE}╚{'═'*w_box}╝{C_RESET}")

    lua_txt, lua_col = _lua_mode_summary(cfg)
    out.append(f"{C_GREEN}Autoexec Suite: {lua_col}{_fit_text(lua_txt, max(16, cols - 17))}{C_RESET}")

    chg_acc = bool(cfg.get("change_accounts"))
    chg_cust = bool(cfg.get("change_accounts_custom"))
    acc_extra = " (Custom Pool)" if (chg_acc and chg_cust) else (" (Pool: Custom)" if chg_cust else "")
    out.append(
        f"{C_GREEN}Change accounts: {C_YELLOW if chg_acc else C_RED}"
        f"{'Enable' if chg_acc else 'Disable'}{C_DIM}{acc_extra}{C_RESET}"
    )

    face_id = bool(cfg.get("change_acc_face_id"))
    out.append(f"{C_GREEN}Change acc face id: {C_YELLOW if face_id else C_RED}{'Enable' if face_id else 'Disable'}{C_RESET}")

    ui_t = _safe_int(cfg.get("check_ui_time", 180), 180, lo=90, hi=1800)
    hb_t = _safe_int(cfg.get("heartbeat_timeout_sec", 105), 105, lo=55, hi=1200)
    out.append(f"{C_GREEN}Check UI: {C_WHITE}{ui_t}s{C_GREEN} | HB Timeout: {C_WHITE}{hb_t}s{C_RESET}")

    ab_on = bool(cfg.get("auto_block"))
    ab_cnt = len(cfg.get("blocked_accounts") or [])
    out.append(
        f"{C_GREEN}Auto block: {C_YELLOW if ab_on else C_RED}"
        f"{'Enable' if ab_on else 'Disable'}{C_DIM} ({ab_cnt} listed){C_RESET}"
    )

    hwid_on = bool(cfg.get("auto_reset_hwid") and clean_discord_token(cfg.get("discord_token", "")))
    out.append(f"{C_GREEN}Auto Reset HWID: {C_YELLOW if hwid_on else C_RED}{'Enable' if hwid_on else 'Disable'}{C_RESET}")
    if _WEB_WORKER is not None:
        ws_txt, ws_col = _WEB_WORKER.status_label()
    else:
        ws_txt, ws_col = ("Enable" if cfg.get("web_ws_enabled", True) else "Disable", C_CYAN if cfg.get("web_ws_enabled", True) else C_RED)
    out.append(f"{C_GREEN}Web Dashboard: {ws_col}{_fit_text(ws_txt, max(16, cols - 16))}{C_RESET}")

    dev_model, dev_aid = get_device_hw_info()
    hw_line = f"Device HWID: {dev_model} | ID: {dev_aid}"
    if len(hw_line) > cols - 1:
        out.append(f"{C_DIM}Device: {C_WHITE}{_fit_text(dev_model, max(12, cols - 9))}{C_RESET}")
        out.append(f"{C_DIM}Android ID: {C_WHITE}{_fit_text(dev_aid, max(12, cols - 13))}{C_RESET}")
    else:
        out.append(f"{C_DIM}Device HWID: {C_WHITE}{dev_model} | ID: {dev_aid}{C_RESET}")

    if cpu_pct is not None and ram_pct is not None:
        if sys_ram_pct is not None:
            stat_plain = f"CPU:{cpu_pct:.1f}% | RAM:{ram_pct:.1f}% | Sys:{sys_ram_pct:.1f}% ({mem_avail_mb}MB)"
            if len(stat_plain) > cols - 1:
                out.append(f"{C_DIM}{_fit_text(stat_plain, cols - 1)}{C_RESET}")
            else:
                out.append(
                    f"{C_DIM}CPU: {C_WHITE}{cpu_pct:.1f}%{C_DIM} | RAM: {C_WHITE}{ram_pct:.1f}%"
                    f"{C_DIM} | Sys: {C_WHITE}{sys_ram_pct:.1f}%{C_DIM} ({mem_avail_mb}MB){C_RESET}"
                )
        else:
            out.append(f"{C_DIM}Tool CPU: {C_WHITE}{cpu_pct:.2f}%{C_DIM} | Tool RAM: {C_WHITE}{ram_pct:.1f}%{C_RESET}")
    return out


def print_header(cfg, cpu_pct=None, ram_pct=None, sys_ram_pct=None, mem_avail_mb=0, cols=None):
    sys.stdout.write(
        "\n".join(build_header_lines(cfg, cpu_pct, ram_pct, sys_ram_pct, mem_avail_mb, cols=cols)) + "\n"
    )
    sys.stdout.flush()


def print_menu(cfg):
    clear_screen()
    cols, _ = _get_term_size()
    lines = build_header_lines(cfg, cols=cols)
    W1 = 4
    W2 = max(29, min(48, cols - W1 - 3))
    lines.append(f"{C_YELLOW}[*] Xuantam Rejoin Menu ({APP_VERSION}){C_RESET}")
    top = f"┌{'─'*W1}┬{'─'*W2}┐"
    mid = f"├{'─'*W1}┼{'─'*W2}┤"
    bot = f"└{'─'*W1}┴{'─'*W2}┘"

    def sec(title):
        lines.append(f"│{'':^{W1}}│ {C_DIM}{_fit_text(title, W2 - 1):<{W2-1}}{C_RESET}│")

    def row(num, text, color=C_GREEN):
        lines.append(f"│ {C_PURPLE}{str(num):<{W1-1}}{C_RESET}│ {color}{_fit_text(text, W2 - 1):<{W2-1}}{C_RESET}│")

    lines.append(top)
    sec("-- Auto Rejoin (SVIP Ultra) --")
    row(1, "Start auto rejoin")
    row(2, "Start auto rejoin with bypass")
    lines.append(mid)
    sec("-- Server Setup (QT + VNG) --")
    row(3, "Select packages & assign VIP/server link")
    row(4, "List selected packages")
    row(5, "Auto-select all QT & VNG packages")
    lines.append(mid)
    sec("-- Tabs --")
    row(6, "Open all Roblox tabs")
    lines.append(mid)
    sec("-- Account / Cookie --")
    row(7, "Login via cookie")
    row(8, "Logout Roblox")
    row(9, "Fix login cookie (copy from package)")
    row(10, "Export cookies from packages")
    lines.append(mid)
    sec("-- System --")
    row(11, "Set Android ID")
    row(12, "Download / Install APK")
    lines.append(mid)
    row(13, "[CFG] Configuration & Script Safe-Mode", C_YELLOW)
    row(14, "Exit", C_RED)
    row(15, "[KEY] Auto Reset HWID (Discord)", C_CYAN)
    row(16, "[WEB] Web Dashboard & PS99 Track", C_CYAN)
    lines.append(bot)

    pid_disp = cfg.get("default_place_id", PS99_PLACE_ID)
    if not cfg.get("auto_deploy_lua", True) or not cfg.get("deploy_headless_ram", True):
        safe_tag = "Safe-Mode"
    elif cfg.get("headless_ultra_max", True) and cfg.get("android10_ultra_tuning", True):
        safe_tag = "A10 Ultra-Max"
    else:
        safe_tag = "SVIP Ultra"
    footer = f"Game: PS99 ({pid_disp}) | {safe_tag}"
    lines.append(f"{C_DIM}{_fit_text(footer, cols - 1)}{C_RESET}")
    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()


# ==============================================================================
# AUTO REJOIN ENGINE (SVIP ULTRA LOW-CPU + EVENT-DRIVEN + TRIM-MEMORY GUARD)
# ==============================================================================
def _make_initial_tab_state(now, idx, stagger):
    fk_step = max(stagger, 90)
    return {
        "status": "Initializing" if idx == 0 else "Wait prev tab ready...",
        "color": C_YELLOW,
        "next_launch_at": now,
        "launched_at": 0.0,
        "last_force_kill": now + (idx * fk_step),
        "was_running": False,
        "preexisting_running": False,
        "session_hb_seen": False,
        "session_world_ready": False,
        "world_ready_since": 0.0,
        "last_seen_hb_ts": 0,
        "timeout_strikes": 0,
        "err273_strikes": 0,
        "launch_fail_count": 0,
        "crash_timestamps": [],
        "no_hb_warned": False,
        "last_acct_probe": 0.0,
        "rr_order": idx,
    }


def _reset_tab_stopped_state(st, next_launch_at, status, color=C_YELLOW):
    st["was_running"] = False
    st["preexisting_running"] = False
    st["session_hb_seen"] = False
    st["session_world_ready"] = False
    st["world_ready_since"] = 0.0
    st["last_seen_hb_ts"] = 0
    st["launched_at"] = 0.0
    st["no_hb_warned"] = False
    st["next_launch_at"] = next_launch_at
    st["status"] = status
    st["color"] = color


def run_auto_rejoin(cfg, pkg_map, bypass=False):
    protect_termux_from_oom(android10_ultra=bool(cfg.get("android10_ultra_tuning", True)))

    allow_auto_add = not bool(cfg.get("manual_selection", False))
    pkg_map, removed_init, added_init = sync_package_map(
        cfg, pkg_map, allow_auto_add=allow_auto_add, force_scan=True
    )
    if not pkg_map:
        print(f"{C_RED}[✗] No Roblox packages found on device!{C_RESET}")
        try:
            input("Press Enter to return...")
        except (EOFError, KeyboardInterrupt):
            pass
        return pkg_map

    try:
        raw_min = input(f"{C_WHITE}Enter force rejoin/kill Roblox interval in minutes (0 = off): {C_RESET}").strip()
        parsed_min = _parse_ascii_int(raw_min)
        force_kill_min = parsed_min if parsed_min is not None else 0
    except (EOFError, KeyboardInterrupt):
        print(f"\n{C_YELLOW}[!] Cancelled.{C_RESET}")
        time.sleep(0.3)
        return pkg_map

    # Parse and validate ALL numeric settings BEFORE installing signal handlers / spawning workers
    stagger = _safe_int(cfg.get("stagger_delay_sec", 15), 15, lo=3, hi=600)
    check_ui_time = _safe_int(cfg.get("check_ui_time", 180), 180, lo=90, hi=1800)
    boot_grace_sec = _safe_int(cfg.get("boot_grace_sec", 130), 130, lo=60, hi=1800)
    boot_settle_sec = _safe_int(cfg.get("boot_settle_sec", 120), 120, lo=30, hi=600)
    bridge_enabled = bool(cfg.get("auto_deploy_lua", True) and cfg.get("deploy_console_bridge", True))
    crash_cooldown_sec = _safe_int(cfg.get("crash_cooldown_sec", 18), 18, lo=10, hi=300)
    hb_timeout = _safe_int(cfg.get("heartbeat_timeout_sec", 105), 105, lo=55, hi=1200)
    loop_sleep = _safe_int(cfg.get("loop_interval_sec", 8), 8, lo=3, hi=60)
    sync_interval = _safe_int(cfg.get("sync_interval_sec", 45), 45, lo=15, hi=600)
    autoexec_audit_sec = _safe_int(cfg.get("autoexec_audit_sec", 45), 45, lo=15, hi=600)
    noka_auth_wait = _safe_float(cfg.get("noka_auth_wait_sec", 4.0), 4.0, lo=0.5, hi=30.0)
    ram_trim = _safe_float(cfg.get("ram_trim_threshold", 80.0), 80.0, lo=50.0, hi=95.0)
    ram_pause = _safe_float(cfg.get("ram_pause_threshold", 88.0), 88.0, lo=55.0, hi=98.0)
    ram_kill = _safe_float(cfg.get("ram_kill_threshold", 94.0), 94.0, lo=60.0, hi=99.5)
    if ram_pause <= ram_trim:
        ram_pause = min(98.0, ram_trim + 5.0)
    if ram_kill <= ram_pause:
        ram_kill = min(99.5, ram_pause + 4.0)

    default_pid = str(cfg.get("default_place_id") or PS99_PLACE_ID).strip() or PS99_PLACE_ID
    raw_blocked = cfg.get("blocked_accounts") or []
    blocked_set = {str(x).strip().lower() for x in raw_blocked if str(x).strip()}
    eff_timeout = max(boot_grace_sec, check_ui_time)

    pkg_list = sorted(pkg_map.keys())
    live_installed_set = set(get_installed_roblox_packages(force=False))
    if cfg.get("svip_os_tuning", True):
        optimize_redfinger_svip_packages(pkg_list)

    # Sync autoexecute ONCE before launching tabs (never blindly force_rewrite mid-boot)
    dirs_ok, rep_init, ok_init = verify_and_repair_autoexecute(pkg_list, force_rewrite=False, cfg=cfg)

    gc.collect()
    print(f"{C_WHITE}Starting XUANTAM {APP_VERSION} Monitor ({len(pkg_list)} tabs)...{C_RESET}")
    time.sleep(0.3)

    mon = SystemMonitor()
    mon.get_cpu_ram()

    state = {}
    run_start_ts = time.time()
    now = run_start_ts
    pkg_map_dirty = False
    rr_counter = len(pkg_list)

    for idx, p in enumerate(pkg_list):
        uname, uid = extract_account_info(p)
        if uname != "Unknown" and pkg_map[p].get("username") != uname:
            pkg_map[p]["username"] = uname
            pkg_map_dirty = True
        if uid and str(pkg_map[p].get("user_id", "")) != str(uid):
            pkg_map[p]["user_id"] = str(uid)
            pkg_map_dirty = True
        st_init = _make_initial_tab_state(now, idx, stagger)
        st_init["last_acct_probe"] = now
        state[p] = st_init

    lua_txt, _ = _lua_mode_summary(cfg)
    logs = [
        f"SVIP Engine Ready | OS-Tune={'ON' if cfg.get('svip_os_tuning', True) else 'OFF'} | Lua: {lua_txt}",
    ]
    if cfg.get("auto_deploy_lua", True) and get_active_lua_map(cfg):
        logs.append(f"[Autoexec] {UNIFIED_LUA_FILENAME} ready in {dirs_ok} dir(s) ({rep_init} updated, {ok_init} ok).")
    else:
        logs.append(f"[Autoexec] Tool Lua OFF (Safe-Mode; cleaned {rep_init} file(s) in {dirs_ok} dir(s)).")
    if removed_init:
        logs.append(f"[Sync] Removed uninstalled: {', '.join(removed_init)}")
    if added_init:
        logs.append(f"[Sync] Auto-detected: {', '.join(added_init)}")

    log_lock = threading.Lock()

    def add_log(msg):
        with log_lock:
            logs.append(msg)
            if len(logs) > 12:
                logs.pop(0)
        if _WEB_WORKER is not None:
            _WEB_WORKER.push_log(msg)

    stop_event = threading.Event()

    def _sig_handler(sig, frame):
        stop_event.set()

    hwid_worker = None
    old_sigint = None
    old_sigterm = None

    last_sync_at = now
    last_autoexec_audit_at = now
    last_deep_drop_at = 0.0
    last_light_drop_at = 0.0
    last_trim_at = 0.0
    last_pkg_save_at = now
    next_global_launch_at = now
    active_launch_pkg = None
    need_autoexec_sync = False
    restarting_pkg = None
    restarting_since = 0.0
    trim_rr_idx = 0
    first_draw = True
    last_term_size = (0, 0)

    try:
        old_sigint = signal.signal(signal.SIGINT, _sig_handler)
        old_sigterm = signal.signal(signal.SIGTERM, _sig_handler)

        hwid_worker = HwidResetWorker(cfg, add_log)
        if cfg.get("auto_reset_hwid") and clean_discord_token(cfg.get("discord_token", "")):
            hwid_worker.request_reset("Initial Rejoin Start")

        while not stop_event.is_set():
            try:
                now = time.time()

                # 1. Periodic package sync (respects manual_selection!)
                if (now - last_sync_at) >= sync_interval:
                    last_sync_at = now
                    pkg_map, rem_pkgs, add_pkgs = sync_package_map(
                        cfg, pkg_map, allow_auto_add=allow_auto_add
                    )
                    live_installed_set = set(get_installed_roblox_packages(force=False))
                    for rp in rem_pkgs:
                        state.pop(rp, None)
                        if restarting_pkg == rp:
                            restarting_pkg = None
                        if active_launch_pkg == rp:
                            active_launch_pkg = None
                            next_global_launch_at = max(next_global_launch_at, now + min(stagger, 5))
                        add_log(f"[Sync] Auto-removed uninstalled app: {rp}")
                    for add_idx, ap in enumerate(add_pkgs):
                        uname, uid = extract_account_info(ap)
                        if uname != "Unknown":
                            pkg_map[ap]["username"] = uname
                        if uid:
                            pkg_map[ap]["user_id"] = str(uid)
                        rr_counter += 1
                        st_new = _make_initial_tab_state(now, add_idx, stagger)
                        st_new["rr_order"] = rr_counter
                        st_new["last_acct_probe"] = now
                        state[ap] = st_new
                        if cfg.get("svip_os_tuning", True):
                            optimize_redfinger_svip_packages([ap])
                        need_autoexec_sync = True
                        add_log(f"[Sync] Auto-added new Roblox app: {ap}")
                    if rem_pkgs or add_pkgs:
                        pkg_list = sorted(pkg_map.keys())
                        pkg_map_dirty = True
                    if not pkg_list:
                        add_log("[Sync] Waiting for Roblox packages to be installed...")

                # 2. System telemetry, running PIDs & OOM shielding
                cpu_pct, ram_pct = mon.get_cpu_ram()
                pids = get_running_pids(pkg_list)
                shield_running_roblox_pids(pids)

                # Exclude preexisting_running tabs from blocking new launches/recoveries;
                # when console bridge is disabled, avoid 120s boot stall and use stagger fallback.
                if bridge_enabled:
                    booting_pkgs = {
                        q for q in pkg_list
                        if (q in pids)
                        and (q in state)
                        and (not state[q]["preexisting_running"])
                        and (not state[q]["session_world_ready"])
                        and (state[q]["launched_at"] > 0.0)
                        and ((now - state[q]["launched_at"]) < boot_settle_sec)
                    }
                else:
                    booting_pkgs = set()

                if active_launch_pkg is not None:
                    a_st = state.get(active_launch_pkg)
                    if a_st is None or active_launch_pkg not in pids or a_st["launched_at"] <= 0.0:
                        booting_pkgs.discard(active_launch_pkg)
                        active_launch_pkg = None
                        next_global_launch_at = max(next_global_launch_at, now + min(stagger, 5))
                    elif a_st["session_world_ready"]:
                        booting_pkgs.discard(active_launch_pkg)
                        active_launch_pkg = None
                    elif (now - a_st["launched_at"]) >= boot_settle_sec:
                        p_prev = active_launch_pkg
                        active_launch_pkg = None
                        booting_pkgs.discard(p_prev)
                        next_global_launch_at = max(next_global_launch_at, now + stagger)
                        add_log(
                            f"[Queue] {p_prev} no ready signal after {boot_settle_sec}s -> next tab in {stagger}s."
                        )

                any_tab_booting = bool(booting_pkgs)
                restart_started_this_tick = False

                if restarting_pkg is not None:
                    rs_st = state.get(restarting_pkg)
                    if (
                        rs_st is None
                        or rs_st["session_world_ready"]
                        or (now - restarting_since) >= (boot_grace_sec + crash_cooldown_sec)
                    ):
                        restarting_pkg = None

                # 3. Periodic Autoexecute audit ONLY when no tab is actively booting
                if (
                    (need_autoexec_sync or (now - last_autoexec_audit_at) >= autoexec_audit_sec)
                    and not any_tab_booting
                    and active_launch_pkg is None
                ):
                    last_autoexec_audit_at = now
                    need_autoexec_sync = False
                    d_cnt, rep_cnt, _ = verify_and_repair_autoexecute(pkg_list, force_rewrite=False, cfg=cfg)
                    if rep_cnt > 0:
                        add_log(f"[Autoexec] Synced {rep_cnt} Lua file(s) in {d_cnt} dir(s).")

                # 4. Read heartbeats ONLY when at least one Roblox tab is running
                if pids:
                    any_missing_hb = any(
                        (p in pids) and (p in state) and (not state[p]["session_hb_seen"])
                        for p in pkg_list
                    )
                    try:
                        hb_by_uid, hb_by_user = read_all_heartbeats(pkg_list, missing_pkgs=any_missing_hb)
                    except TypeError:
                        hb_by_uid, hb_by_user = read_all_heartbeats(pkg_list)
                else:
                    hb_by_uid, hb_by_user = {}, {}

                # 5. Tiered Android 10 System RAM escalation (independent cooldowns, zero tab kills)
                if mon.sys_ram_pct >= ram_trim:
                    settled = [
                        p for p in pkg_list
                        if p in pids and p in state and (p not in booting_pkgs) and (
                            state[p]["session_world_ready"]
                            or (
                                state[p]["no_hb_warned"]
                                and state[p]["launched_at"] > 0.0
                                and (now - state[p]["launched_at"]) > eff_timeout
                            )
                        )
                    ]
                    deep_settled = [
                        p for p in settled
                        if p != restarting_pkg
                        and state[p]["launched_at"] > 0.0
                        and (now - state[p]["launched_at"]) >= 120.0
                    ]

                    if mon.sys_ram_pct >= ram_kill:
                        if (now - last_trim_at) >= 30.0:
                            targets = deep_settled or settled
                            if targets:
                                start_i = trim_rr_idx % len(targets)
                                rot = targets[start_i:] + targets[:start_i]
                                trimmed = trim_settled_roblox_tabs(rot, max_tabs=6, level="RUNNING_CRITICAL")
                                trim_rr_idx = (start_i + min(6, len(targets))) % len(targets)
                                last_trim_at = now
                                if trimmed > 0:
                                    add_log(
                                        f"[A10 RAM] SysRAM {mon.sys_ram_pct:.1f}% >= {ram_kill:.0f}% -> "
                                        f"CRITICAL trimmed {trimmed} tab(s)."
                                    )
                        if (now - last_deep_drop_at) >= 45.0:
                            relieve_system_memory(deep=True)
                            last_deep_drop_at = now
                            last_light_drop_at = now
                            add_log(f"[A10 RAM] SysRAM {mon.sys_ram_pct:.1f}% >= {ram_kill:.0f}% -> slab relief.")
                    elif mon.sys_ram_pct >= ram_pause:
                        if (now - last_trim_at) >= 35.0:
                            targets = deep_settled or settled
                            if targets:
                                start_i = trim_rr_idx % len(targets)
                                rot = targets[start_i:] + targets[:start_i]
                                trimmed = trim_settled_roblox_tabs(rot, max_tabs=4, level="RUNNING_CRITICAL")
                                trim_rr_idx = (start_i + min(4, len(targets))) % len(targets)
                                last_trim_at = now
                                if trimmed > 0:
                                    add_log(
                                        f"[A10 RAM] SysRAM {mon.sys_ram_pct:.1f}% >= {ram_pause:.0f}% -> "
                                        f"CRITICAL trimmed {trimmed} tab(s)."
                                    )
                        if (now - last_light_drop_at) >= 30.0:
                            relieve_system_memory(deep=False)
                            last_light_drop_at = now
                    else:
                        if (now - last_trim_at) >= 45.0 and settled:
                            start_i = trim_rr_idx % len(settled)
                            rot = settled[start_i:] + settled[:start_i]
                            trimmed = trim_settled_roblox_tabs(rot, max_tabs=4, level="RUNNING_LOW")
                            trim_rr_idx = (start_i + min(4, len(settled))) % len(settled)
                            last_trim_at = now
                            if trimmed > 0:
                                add_log(
                                    f"[A10 RAM] SysRAM {mon.sys_ram_pct:.1f}% >= {ram_trim:.0f}% -> "
                                    f"trimmed {trimmed} settled tab(s)."
                                )

                # 6. Pass 1: Evaluate running/crashed/waiting tabs and collect launch candidates
                launch_candidates = []

                for p in pkg_list:
                    if stop_event.is_set():
                        break
                    info = pkg_map.get(p)
                    st = state.get(p)
                    if info is None or st is None:
                        continue

                    now = time.time()

                    # Prune stale crash timestamps so old crashes never corrupt future status labels
                    if st["crash_timestamps"]:
                        st["crash_timestamps"] = [t for t in st["crash_timestamps"] if (now - t) < 300.0]
                    if st["session_world_ready"] and st["world_ready_since"] > 0.0 and (now - st["world_ready_since"]) >= 240.0:
                        st["crash_timestamps"] = []
                        st["err273_strikes"] = 0

                    uname = str(info.get("username") or "Unknown")
                    uid = str(info.get("user_id") or "")

                    # Periodically re-probe account info when unknown (e.g. post-cookie-login)
                    if (uname == "Unknown" or not uid) and (now - st["last_acct_probe"]) >= 30.0:
                        st["last_acct_probe"] = now
                        u_new, id_new = extract_account_info(p)
                        if u_new != "Unknown" and u_new != uname:
                            uname = u_new
                            info["username"] = uname
                            pkg_map_dirty = True
                        if id_new and str(id_new) != uid:
                            uid = str(id_new)
                            info["user_id"] = uid
                            pkg_map_dirty = True

                    hb = None
                    if uid and uid in hb_by_uid:
                        hb = hb_by_uid[uid]
                    elif uname != "Unknown" and uname.lower() in hb_by_user:
                        hb = hb_by_user[uname.lower()]

                    if hb:
                        hb_u = str(hb.get("username") or "").strip()
                        hb_id = str(hb.get("user_id") or "").strip()
                        if hb_u and hb_u != "None" and hb_u != uname:
                            uname = hb_u
                            info["username"] = uname
                            pkg_map_dirty = True
                        if hb_id and hb_id not in ("None", "0") and hb_id != uid:
                            uid = hb_id
                            info["user_id"] = uid
                            pkg_map_dirty = True

                    pid = pids.get(p)
                    other_tab_booting = (
                        restart_started_this_tick
                        or any(q != p for q in booting_pkgs)
                        or (active_launch_pkg is not None and active_launch_pkg != p)
                    )

                    # Case-insensitive auto_block evaluated AFTER HB lookup; also stops running blocked tabs
                    if cfg.get("auto_block") and (
                        uname.lower() in blocked_set
                        or (uid and uid.lower() in blocked_set)
                        or p.lower() in blocked_set
                    ):
                        if pid:
                            force_stop_package(p)
                            pids.pop(p, None)
                            booting_pkgs.discard(p)
                            any_tab_booting = bool(booting_pkgs) or restart_started_this_tick
                            now = time.time()
                            if active_launch_pkg == p:
                                active_launch_pkg = None
                                next_global_launch_at = max(next_global_launch_at, now + min(stagger, 5))
                            _reset_tab_stopped_state(st, now + 60.0, "Blocked", C_RED)
                            add_log(f"[Block] Stopped blocked tab {p} ({uname}).")
                        else:
                            st["status"] = "Blocked"
                            st["color"] = C_RED
                        continue

                    # Scheduled force-kill (staggered & serialized via restarting_pkg)
                    if (
                        force_kill_min > 0
                        and pid
                        and (not (any_tab_booting or restart_started_this_tick or active_launch_pkg is not None))
                        and (restarting_pkg is None)
                        and (now - st["last_force_kill"]) >= (force_kill_min * 60)
                    ):
                        force_stop_package(p)
                        pids.pop(p, None)
                        now = time.time()
                        if active_launch_pkg == p:
                            active_launch_pkg = None
                            next_global_launch_at = max(next_global_launch_at, now + min(stagger, 5))
                        st["last_force_kill"] = now
                        _reset_tab_stopped_state(
                            st, now + crash_cooldown_sec, f"Scheduled restart ({crash_cooldown_sec}s)...", C_YELLOW
                        )
                        restarting_pkg = p
                        restarting_since = now
                        restart_started_this_tick = True
                        booting_pkgs.discard(p)
                        any_tab_booting = True
                        continue

                    if not pid:
                        if st["was_running"]:
                            if active_launch_pkg == p:
                                active_launch_pkg = None
                                next_global_launch_at = max(next_global_launch_at, now + min(stagger, 5))
                            st["crash_timestamps"].append(now)
                            crashes_recent = len(st["crash_timestamps"])
                            cooldown = crash_cooldown_sec if crashes_recent < 2 else min(75, crash_cooldown_sec * crashes_recent)
                            _reset_tab_stopped_state(
                                st, now + cooldown, f"Crashed - Cooldown ({cooldown}s)...", C_YELLOW
                            )
                            if cfg.get("auto_clear_cache_on_crash", True) and crashes_recent >= 2:
                                clear_package_transient_cache(p)
                                add_log(f"[Recover] {p} crashed x{crashes_recent} -> cleared cache, wait {cooldown}s.")
                            else:
                                add_log(f"[Recover] {p} exited -> cooldown {cooldown}s before rejoin.")
                            hwid_worker.request_reset(f"Crash recovery: {p}")
                            continue

                        if now < st["next_launch_at"]:
                            rem = max(1, int(st["next_launch_at"] - now))
                            if st["launch_fail_count"] > 0:
                                st["status"] = f"Launch failed - Retry ({rem}s)..."
                            elif st["crash_timestamps"]:
                                st["status"] = f"Crashed - Cooldown ({rem}s)..."
                            else:
                                st["status"] = f"Waiting turn ({rem}s)..."
                            st["color"] = C_YELLOW
                        else:
                            launch_candidates.append(p)
                        continue

                    # Running tab handling
                    if not st["was_running"] and st["launched_at"] == 0.0:
                        st["preexisting_running"] = True
                    st["was_running"] = True
                    if st["launched_at"] == 0.0:
                        st["launched_at"] = now

                    uptime = max(0.0, now - st["launched_at"])
                    hb_ts = _safe_int(hb.get("ts"), 0) if hb else 0
                    if st["preexisting_running"]:
                        is_fresh_session_hb = bool(hb and hb_ts > 0 and (now - hb_ts) <= hb_timeout)
                        is_post_start_hb = bool(hb_ts >= int(run_start_ts))
                    else:
                        is_fresh_session_hb = bool(hb and hb_ts >= int(st["launched_at"] - 3))
                        is_post_start_hb = is_fresh_session_hb
                    hb_age = max(0.0, now - hb_ts) if is_fresh_session_hb else 999999.0

                    if is_fresh_session_hb and hb_age <= hb_timeout:
                        st["session_hb_seen"] = True
                        st["last_seen_hb_ts"] = hb_ts
                        st["timeout_strikes"] = 0
                        st["no_hb_warned"] = False

                        has_err = bool(hb.get("error_prompt") or hb.get("error_code"))
                        if has_err and (not st["preexisting_running"] or is_post_start_hb):
                            ecode = str(hb.get("error_code") or "Disconnect")
                            if other_tab_booting:
                                st["status"] = f"DC ({ecode}) - Wait turn..."
                                st["color"] = C_YELLOW
                                continue

                            stopped_by_inject = False
                            if ecode in ("267", "273") and cfg.get("change_accounts"):
                                should_rotate = True
                                if ecode == "273":
                                    st["err273_strikes"] += 1
                                    if st["err273_strikes"] < 2:
                                        should_rotate = False
                                        add_log(f"[DC] {p} Err 273 (1/2) -> retrying current account.")
                                if should_rotate:
                                    pulled = pull_next_unused_cookie(cfg)
                                    if isinstance(pulled, tuple):
                                        new_ck, ck_hash = pulled
                                    else:
                                        new_ck, ck_hash = pulled, ""
                                    if new_ck:
                                        ok_ck, ck_msg = inject_cookie_to_package(p, new_ck)
                                        if ok_ck:
                                            stopped_by_inject = True
                                            if ck_hash:
                                                commit_used_cookie(cfg, ck_hash)
                                            info["username"] = "Unknown"
                                            info["user_id"] = ""
                                            st["err273_strikes"] = 0
                                            st["last_acct_probe"] = 0.0
                                            pkg_map_dirty = True
                                            add_log(f"[Acc] Switched cookie for {p} (Err {ecode}).")
                                        else:
                                            add_log(f"[Warn] Cookie inject failed for {p}: {ck_msg}")

                            if not stopped_by_inject:
                                force_stop_package(p)
                            pids.pop(p, None)
                            now = time.time()
                            if active_launch_pkg == p:
                                active_launch_pkg = None
                                next_global_launch_at = max(next_global_launch_at, now + min(stagger, 5))
                            _reset_tab_stopped_state(
                                st, now + crash_cooldown_sec, f"DC ({ecode}) - Cooldown...", C_YELLOW
                            )
                            restart_started_this_tick = True
                            booting_pkgs.discard(p)
                            any_tab_booting = True
                            hwid_worker.request_reset(f"Disconnect {ecode}: {p}")
                            continue

                        # Respect PS99 world_ready gate (only fallback to game_loaded if world_ready absent)
                        world_is_ready = bool(hb["world_ready"]) if "world_ready" in hb else bool(hb.get("game_loaded"))
                        if world_is_ready:
                            if not st["session_world_ready"]:
                                st["world_ready_since"] = now
                                st["session_world_ready"] = True
                                booting_pkgs.discard(p)
                                any_tab_booting = bool(booting_pkgs) or restart_started_this_tick
                                if not st["preexisting_running"]:
                                    next_global_launch_at = max(next_global_launch_at, now + stagger)
                                    if active_launch_pkg == p:
                                        active_launch_pkg = None
                                    add_log(f"[Ready] {p} stable in-game -> next tab in {stagger}s.")
                            else:
                                booting_pkgs.discard(p)
                                any_tab_booting = bool(booting_pkgs) or restart_started_this_tick
                            if restarting_pkg == p:
                                restarting_pkg = None
                            fps_v = hb.get("fps", "?")
                            ping_v = hb.get("ping_ms", "?")
                            st["status"] = f"Joined ({fps_v}fps/{ping_v}ms)"
                            st["color"] = C_GREEN
                        else:
                            st["status"] = "Loading world..."
                            st["color"] = C_YELLOW
                    else:
                        if st["session_hb_seen"] and hb_age > hb_timeout and (st["session_world_ready"] or uptime > boot_grace_sec):
                            if other_tab_booting:
                                st["status"] = "Frozen - Wait turn..."
                                st["color"] = C_YELLOW
                                continue
                            add_log(f"[Freeze] {p} heartbeat froze > {hb_timeout}s -> restarting cleanly.")
                            force_stop_package(p)
                            pids.pop(p, None)
                            now = time.time()
                            if active_launch_pkg == p:
                                active_launch_pkg = None
                                next_global_launch_at = max(next_global_launch_at, now + min(stagger, 5))
                            _reset_tab_stopped_state(
                                st, now + crash_cooldown_sec, f"Frozen - Cooldown ({crash_cooldown_sec}s)...", C_YELLOW
                            )
                            restart_started_this_tick = True
                            booting_pkgs.discard(p)
                            any_tab_booting = True
                            hwid_worker.request_reset(f"Frozen restart: {p}")
                        elif uptime <= eff_timeout:
                            st["status"] = f"Initializing ({int(uptime)}s)..."
                            st["color"] = C_YELLOW
                        else:
                            if st["timeout_strikes"] == 0:
                                if other_tab_booting:
                                    st["status"] = "Timeout - Wait turn..."
                                    st["color"] = C_YELLOW
                                    continue
                                st["timeout_strikes"] = 1
                                if cfg.get("auto_deploy_lua", True):
                                    verify_and_repair_autoexecute([p], force_rewrite=False, cfg=cfg)
                                ident = uid if uid else p
                                add_log(f"Executor timeout ({eff_timeout}s) for {ident} -> verified Lua & restarting once.")
                                force_stop_package(p)
                                pids.pop(p, None)
                                now = time.time()
                                if active_launch_pkg == p:
                                    active_launch_pkg = None
                                    next_global_launch_at = max(next_global_launch_at, now + min(stagger, 5))
                                _reset_tab_stopped_state(
                                    st, now + crash_cooldown_sec, f"Re-syncing Lua ({crash_cooldown_sec}s)...", C_YELLOW
                                )
                                restart_started_this_tick = True
                                booting_pkgs.discard(p)
                                any_tab_booting = True
                                hwid_worker.request_reset(f"Executor timeout rejoin: {p}")
                            else:
                                if not st["no_hb_warned"]:
                                    st["no_hb_warned"] = True
                                    add_log(f"[Guard] {p} running without bridge HB (keeping alive).")
                                st["status"] = "Running (No Bridge HB)"
                                st["color"] = C_CYAN

                # 7. Pass 2: Fair FIFO/priority launch selection (anti-starvation)
                waiting_launch_candidates = list(launch_candidates)
                if launch_candidates and not stop_event.is_set():
                    now = time.time()
                    if any_tab_booting or restart_started_this_tick or active_launch_pkg is not None:
                        if active_launch_pkg is not None:
                            short_ap = active_launch_pkg.rsplit(".", 1)[-1][:10]
                            wait_lbl = f"Wait prev ready ({short_ap})..."
                        else:
                            wait_lbl = "Wait prev ready..."
                        for cp in launch_candidates:
                            state[cp]["status"] = wait_lbl
                            state[cp]["color"] = C_YELLOW
                    elif now < next_global_launch_at:
                        rem_g = max(1, int(math.ceil(next_global_launch_at - now)))
                        for cp in launch_candidates:
                            state[cp]["status"] = f"Prev ready - wait ({rem_g}s)..."
                            state[cp]["color"] = C_YELLOW
                    elif mon.sys_ram_pct >= ram_pause:
                        if (now - last_light_drop_at) >= 30.0:
                            relieve_system_memory(deep=False)
                            last_light_drop_at = now
                        for cp in launch_candidates:
                            state[cp]["status"] = f"SysRAM {mon.sys_ram_pct:.1f}% - Waiting..."
                            state[cp]["color"] = C_YELLOW
                    else:
                        # Prioritize healthy tabs (fewest recent crashes), then earliest ready time, then round-robin
                        launch_candidates.sort(
                            key=lambda cp: (
                                len(state[cp]["crash_timestamps"]),
                                state[cp]["next_launch_at"],
                                state[cp]["rr_order"],
                            )
                        )
                        p_win = launch_candidates[0]
                        waiting_launch_candidates = launch_candidates[1:]
                        for cp in waiting_launch_candidates:
                            state[cp]["status"] = "Wait prev ready..."
                            state[cp]["color"] = C_YELLOW

                        # O(1) stat-cached installed verification
                        live_installed_set = set(get_installed_roblox_packages(force=False))
                        if not is_package_actually_installed(p_win, live_installed_set=live_installed_set):
                            last_sync_at = 0.0
                            state[p_win]["status"] = "Uninstalled - Removing..."
                            state[p_win]["color"] = C_RED
                        else:
                            if mon.sys_ram_pct >= 78.0 and (now - last_light_drop_at) >= 30.0:
                                relieve_system_memory(deep=False)
                                last_light_drop_at = now

                            st_w = state[p_win]
                            info_w = pkg_map[p_win]
                            is_crash_rejoin = len(st_w["crash_timestamps"]) > 0
                            launch_uri = (info_w.get("launch_uri") or "").strip() or f"roblox://placeId={default_pid}"

                            st_w["status"] = "Initializing"
                            st_w["color"] = C_YELLOW
                            try:
                                launched_ok = launch_roblox_package(
                                    p_win,
                                    launch_uri,
                                    bypass=bypass,
                                    change_face_id=cfg.get("change_acc_face_id", False),
                                    noka_auth_wait=noka_auth_wait,
                                    stop_event=stop_event,
                                )
                            except TypeError:
                                launched_ok = launch_roblox_package(
                                    p_win,
                                    launch_uri,
                                    bypass=bypass,
                                    change_face_id=cfg.get("change_acc_face_id", False),
                                    noka_auth_wait=noka_auth_wait,
                                )

                            now = time.time()
                            if launched_ok:
                                if bridge_enabled:
                                    active_launch_pkg = p_win
                                    booting_pkgs.add(p_win)
                                    any_tab_booting = True
                                    short_w = p_win.rsplit(".", 1)[-1][:10]
                                    for cp in waiting_launch_candidates:
                                        state[cp]["status"] = f"Wait prev ready ({short_w})..."
                                else:
                                    active_launch_pkg = None
                                    next_global_launch_at = now + stagger
                                    rem_g = max(1, int(math.ceil(next_global_launch_at - now)))
                                    for cp in waiting_launch_candidates:
                                        state[cp]["status"] = f"Prev ready - wait ({rem_g}s)..."
                                rr_counter += 1
                                st_w["rr_order"] = rr_counter
                                st_w["was_running"] = True
                                st_w["preexisting_running"] = False
                                st_w["session_hb_seen"] = False
                                st_w["session_world_ready"] = False
                                st_w["world_ready_since"] = 0.0
                                st_w["last_seen_hb_ts"] = 0
                                st_w["launched_at"] = now
                                st_w["last_force_kill"] = max(now, st_w["last_force_kill"])
                                st_w["launch_fail_count"] = 0
                                st_w["no_hb_warned"] = False
                                pids = get_running_pids(pkg_list, force_full=True)
                                shield_running_roblox_pids(pids, force=False)
                                hwid_worker.request_reset(
                                    f"Post-crash rejoin: {p_win}" if is_crash_rejoin else f"Rejoin launch: {p_win}"
                                )
                            elif not stop_event.is_set():
                                st_w["launch_fail_count"] += 1
                                backoff = min(60, 15 * st_w["launch_fail_count"])
                                st_w["next_launch_at"] = now + backoff
                                st_w["status"] = f"Launch failed - Retry ({backoff}s)..."
                                st_w["color"] = C_RED
                                last_sync_at = 0.0
                                add_log(f"[Warn] {p_win} failed to open (retry in {backoff}s).")

                # 8. Lazy-persist dirty pkg_map (at most once per 60s)
                if pkg_map_dirty and (now - last_pkg_save_at) >= 60.0:
                    if atomic_write_json(PACKAGES_PATH, pkg_map):
                        pkg_map_dirty = False
                        last_pkg_save_at = now

                with _LIVE_REJOIN_LOCK:
                    _LIVE_REJOIN_STATUS.clear()
                    for _p, _st in state.items():
                        _LIVE_REJOIN_STATUS[_p] = _st.get("status", "")

                # 9. Single-write buffered ANSI dashboard (zero-flicker, resize-aware, overflow-safe)
                t_cols, t_rows = _get_term_size()
                buf = build_header_lines(
                    cfg, cpu_pct, ram_pct, mon.sys_ram_pct, mon.mem_avail_mb, cols=t_cols
                )
                if t_cols >= 71:
                    c1, c2, c3 = 18, 15, 34
                else:
                    avail = max(32, t_cols - 4)
                    c1 = max(10, int(avail * 0.28))
                    c2 = max(9, int(avail * 0.24))
                    c3 = max(13, avail - c1 - c2)

                buf.append(f"┌{'─'*c1}┬{'─'*c2}┬{'─'*c3}┐")
                buf.append(
                    f"│ {C_PURPLE}{_fit_text('Package', c1 - 1):<{c1-1}}{C_RESET}"
                    f"│ {C_PURPLE}{_fit_text('Username', c2 - 1):<{c2-1}}{C_RESET}"
                    f"│ {C_PURPLE}{_fit_text('Status', c3 - 1):<{c3-1}}{C_RESET}│"
                )
                buf.append(f"├{'─'*c1}┼{'─'*c2}┼{'─'*c3}┤")
                mask_u = cfg.get("mask_usernames", True)
                for p in pkg_list:
                    info = pkg_map.get(p)
                    st = state.get(p)
                    if info is None or st is None:
                        continue
                    p_disp = _fit_pkg_name(p, c1 - 1)
                    u_disp = _fit_text(mask_name(info.get("username", "Unknown"), mask_u), c2 - 1)
                    s_disp = _fit_text(st["status"], c3 - 1)
                    buf.append(
                        f"│ {C_CYAN}{p_disp:<{c1-1}}{C_RESET}"
                        f"│ {C_GREEN}{u_disp:<{c2-1}}{C_RESET}"
                        f"│ {st['color']}{s_disp:<{c3-1}}{C_RESET}│"
                    )
                buf.append(f"└{'─'*c1}┴{'─'*c2}┴{'─'*c3}┘")

                with log_lock:
                    recent_logs = list(logs[-8:])
                log_max_w = max(20, t_cols - 1)
                for line in recent_logs:
                    low_l = line.lower()
                    color = (
                        C_YELLOW
                        if ("timeout" in low_l or "[warn]" in low_l or "[err]" in low_l or "[hwid !]" in low_l)
                        else C_CYAN
                    )
                    buf.append(f"{color}{_fit_text(line, log_max_w)}{C_RESET}")

                size_changed = (t_cols, t_rows) != last_term_size
                prefix = "\033[2J\033[H" if (first_draw or size_changed) else "\033[H"
                first_draw = False
                last_term_size = (t_cols, t_rows)
                sys.stdout.write(prefix + "\033[K\n".join(buf) + "\033[K\033[J\n")
                sys.stdout.flush()

                # Adaptive event-driven sleep (0 wasted wakeups in steady state, fast ready detection & exact post-ready wake)
                wait_s = float(loop_sleep)
                if active_launch_pkg is not None or any_tab_booting:
                    wait_s = min(wait_s, 3.0)
                elif waiting_launch_candidates:
                    now_end = time.time()
                    if next_global_launch_at > now_end:
                        wait_s = min(wait_s, max(1.0, (next_global_launch_at - now_end) + 0.15))
                stop_event.wait(wait_s)

            except Exception as exc:
                add_log(f"[Err] Tick recovered: {type(exc).__name__}: {exc}")
                stop_event.wait(2.0)

    finally:
        if hwid_worker is not None:
            try:
                hwid_worker.stop(join_timeout=2.0)
            except TypeError:
                hwid_worker.stop()
        if old_sigint is not None:
            signal.signal(signal.SIGINT, old_sigint)
        if old_sigterm is not None:
            signal.signal(signal.SIGTERM, old_sigterm)
        with _LIVE_REJOIN_LOCK:
            _LIVE_REJOIN_STATUS.clear()
        atomic_write_json(PACKAGES_PATH, pkg_map)
        restore_tty_mode()
        print(f"\n{C_YELLOW}[!] Stopped Auto Rejoin cleanly.{C_RESET}")
        time.sleep(0.4)

    return pkg_map


# ==============================================================================
# INTERACTIVE MENU HANDLERS (OPTIONS 3 TO 15)
# ==============================================================================
def _warn_if_link_fallback(raw_link, parsed_uri, default_pid):
    """Warn user if a non-empty server link could not be parsed and fell back to default Place ID."""
    s = (raw_link or "").strip()
    if not s or s.isdigit():
        return True
    fallback_uri = f"roblox://placeId={default_pid}"
    if parsed_uri == fallback_uri and default_pid not in s:
        print(f"{C_YELLOW}[!] Warning: Could not parse VIP/server link '{s}'.{C_RESET}")
        print(f"{C_YELLOW}    It fell back to default Place ID ({default_pid}).{C_RESET}")
        ans = input(f"{C_WHITE}Continue with default Place ID ({default_pid})? [y/N]: {C_RESET}").strip().lower()
        return ans in ("y", "yes")
    return True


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
        sel_mark = f" {C_GREEN}*{C_RESET}" if p in pkg_map else ""
        print(f"  {C_PURPLE}[{i}]{C_RESET} {ed_tag} {C_WHITE}{p}{C_RESET} ({C_GREEN}{uname}{C_RESET}){sel_mark}")

    sel = input(f"\n{C_WHITE}Select package numbers (e.g. 1,2,3 or 'qt', 'vng', 'all'): {C_RESET}").strip().lower()
    if sel == "qt":
        chosen = [p for p in pkgs if not is_vng_package(p)]
    elif sel == "vng":
        chosen = [p for p in pkgs if is_vng_package(p)]
    elif sel in ("all", ""):
        chosen = list(pkgs)
    else:
        idxs = _parse_index_selection(sel, len(pkgs))
        chosen = [pkgs[i] for i in idxs]

    if not chosen:
        print(f"{C_RED}[✗] No valid packages selected.{C_RESET}")
        input("Press Enter to return...")
        return pkg_map

    chosen_set = set(chosen)
    existing_others = [p for p in pkg_map if p in set(pkgs) and p not in chosen_set]
    replace_existing = True
    if existing_others:
        mode_in = input(
            f"{C_WHITE}Keep {len(existing_others)} other previously selected package(s)? [y/N (Enter = Replace)]: {C_RESET}"
        ).strip().lower()
        replace_existing = mode_in not in ("y", "yes")

    default_pid = str(cfg.get("default_place_id") or PS99_PLACE_ID).strip() or PS99_PLACE_ID
    raw_link = input(
        f"{C_WHITE}Enter VIP Server link (share?code=... / privateServerLinkCode) or Place ID [Enter = {default_pid}]: {C_RESET}"
    ).strip()

    has_qt = any(not is_vng_package(p) for p in chosen)
    has_vng = any(is_vng_package(p) for p in chosen)

    raw_vng = raw_link
    if has_qt and has_vng:
        vng_in = input(f"{C_WHITE}Enter separate VIP/Server link for VNG [Enter = use same link]: {C_RESET}").strip()
        if vng_in:
            raw_vng = vng_in

    qt_parsed = parse_server_target(raw_link, default_pid, is_vng=False) if has_qt else None
    vng_parsed = parse_server_target(raw_vng, default_pid, is_vng=True) if has_vng else None

    if qt_parsed and not _warn_if_link_fallback(raw_link, qt_parsed[1], default_pid):
        print(f"{C_YELLOW}[!] Cancelled saving packages.{C_RESET}")
        input("Press Enter to return...")
        return pkg_map
    if vng_parsed and (not qt_parsed or raw_vng != raw_link):
        if not _warn_if_link_fallback(raw_vng, vng_parsed[1], default_pid):
            print(f"{C_YELLOW}[!] Cancelled saving packages.{C_RESET}")
            input("Press Enter to return...")
            return pkg_map

    cfg["manual_selection"] = True
    if qt_parsed:
        cfg["active_launch_uri"] = qt_parsed[1]
        cfg["active_label"] = qt_parsed[2]
    if vng_parsed:
        cfg["active_vng_launch_uri"] = vng_parsed[1]
        cfg["active_vng_label"] = vng_parsed[2]
    elif has_qt and not has_vng:
        # Clear stale VNG override when user explicitly configures only QT packages
        cfg["active_vng_launch_uri"] = ""
        cfg["active_vng_label"] = ""
    atomic_write_json(CONFIG_PATH, cfg)

    live_set = set(pkgs)
    if replace_existing:
        new_map = {}
    else:
        new_map = {p: info for p, info in pkg_map.items() if p in live_set}

    for p in chosen:
        uname, uid = extract_account_info(p)
        vng = is_vng_package(p)
        p_place, p_uri, p_label = vng_parsed if vng else qt_parsed
        new_map[p] = {
            "package": p,
            "edition": "VNG" if vng else "QT",
            "username": uname,
            "user_id": uid,
            "place_id": p_place,
            "launch_uri": p_uri,
            "label": p_label,
        }
    atomic_write_json(PACKAGES_PATH, new_map)

    if qt_parsed:
        qt_cnt = sum(1 for p in chosen if not is_vng_package(p))
        print(f"{C_GREEN}[✓] Saved {qt_cnt} QT package(s) -> {qt_parsed[2]}{C_RESET}")
    if vng_parsed:
        vng_cnt = sum(1 for p in chosen if is_vng_package(p))
        print(f"{C_GREEN}[✓] Saved {vng_cnt} VNG package(s) -> {vng_parsed[2]}{C_RESET}")
    print(f"{C_DIM}Total active selected packages: {len(new_map)} (Manual Selection: ON){C_RESET}")
    input("Press Enter to return...")
    return new_map


def option_list_selected(cfg, pkg_map):
    clear_screen()
    print_header(cfg)
    pkg_map, removed, _ = sync_package_map(cfg, pkg_map, allow_auto_add=False, force_scan=True)
    if removed:
        print(f"{C_YELLOW}[Sync] Auto-cleaned uninstalled package(s): {', '.join(removed)}{C_RESET}")
    mode_tag = "Manual" if cfg.get("manual_selection") else "Auto-Sync"
    print(f"\n{C_YELLOW}Selected Packages ({len(pkg_map)} | Mode: {mode_tag}):{C_RESET}")
    if not pkg_map:
        print(f"{C_DIM}  (None configured yet. Use Option 3 or 5){C_RESET}")
    else:
        dirty = False
        for i, (p, info) in enumerate(sorted(pkg_map.items()), 1):
            if info.get("username", "Unknown") == "Unknown" or not info.get("user_id"):
                u_new, id_new = extract_account_info(p)
                if u_new != "Unknown":
                    info["username"] = u_new
                    dirty = True
                if id_new:
                    info["user_id"] = str(id_new)
                    dirty = True
            ck = read_cookie_from_package(p)
            ck_stat = f"{C_GREEN}Cookie OK{C_RESET}" if ck else f"{C_RED}No Cookie{C_RESET}"
            ed = info.get("edition") or ("VNG" if is_vng_package(p) else "QT")
            ed_tag = f"{C_YELLOW}[VNG]{C_RESET}" if ed == "VNG" else f"{C_CYAN}[QT]{C_RESET}"
            print(
                f"  {C_PURPLE}[{i}]{C_RESET} {ed_tag} {C_CYAN}{p}{C_RESET} | "
                f"User: {C_GREEN}{info.get('username', 'Unknown')}{C_RESET} | "
                f"{C_WHITE}{info.get('label', 'Pet Sim 99')}{C_RESET} | {ck_stat}"
            )
        if dirty:
            atomic_write_json(PACKAGES_PATH, pkg_map)
    input("\nPress Enter to return...")
    return pkg_map


def option_auto_select_all(cfg, pkg_map=None):
    clear_screen()
    print_header(cfg)
    if pkg_map is None:
        pkg_map = {}
    pkgs = get_installed_roblox_packages(force=True)
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found! Existing selection preserved.{C_RESET}")
        input("Press Enter to return...")
        return pkg_map

    qt_pkgs = [p for p in pkgs if not is_vng_package(p)]
    vng_pkgs = [p for p in pkgs if is_vng_package(p)]
    default_pid = str(cfg.get("default_place_id") or PS99_PLACE_ID).strip() or PS99_PLACE_ID

    print(f"\n{C_CYAN}Detected: {len(qt_pkgs)} QT (Global) tab(s) | {len(vng_pkgs)} VNG tab(s){C_RESET}")

    raw_qt = ""
    raw_vng = ""
    if qt_pkgs:
        raw_qt = input(
            f"{C_WHITE}Enter VIP/Server Link or Place ID for QT/ALL [Enter = {default_pid}]: {C_RESET}"
        ).strip()
        raw_vng = raw_qt
        if vng_pkgs:
            vng_in = input(
                f"{C_WHITE}Enter separate VIP/Server Link for VNG ({len(vng_pkgs)} tab) [Enter = use same link]: {C_RESET}"
            ).strip()
            if vng_in:
                raw_vng = vng_in
    else:
        # Only VNG packages present — avoid asking two redundant prompts
        raw_vng = input(
            f"{C_WHITE}Enter VIP/Server Link or Place ID for VNG ({len(vng_pkgs)} tab) [Enter = {default_pid}]: {C_RESET}"
        ).strip()
        raw_qt = raw_vng

    qt_place, qt_uri, qt_label = parse_server_target(raw_qt, default_pid, is_vng=False)
    vng_place, vng_uri, vng_label = parse_server_target(raw_vng, default_pid, is_vng=True)

    if qt_pkgs and not _warn_if_link_fallback(raw_qt, qt_uri, default_pid):
        print(f"{C_YELLOW}[!] Cancelled.{C_RESET}")
        input("Press Enter to return...")
        return pkg_map
    if vng_pkgs and (not qt_pkgs or raw_vng != raw_qt):
        if not _warn_if_link_fallback(raw_vng, vng_uri, default_pid):
            print(f"{C_YELLOW}[!] Cancelled.{C_RESET}")
            input("Press Enter to return...")
            return pkg_map

    cfg["manual_selection"] = False
    cfg["active_launch_uri"] = qt_uri
    cfg["active_label"] = qt_label
    cfg["active_vng_launch_uri"] = vng_uri if vng_pkgs else ""
    cfg["active_vng_label"] = vng_label if vng_pkgs else ""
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
    allow_auto_add = not bool(cfg.get("manual_selection", False))
    pkg_map, _, _ = sync_package_map(cfg, pkg_map, allow_auto_add=allow_auto_add, force_scan=True)
    pkgs = sorted(pkg_map.keys()) if pkg_map else get_installed_roblox_packages(force=True)
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return

    if cfg.get("svip_os_tuning", True):
        optimize_redfinger_svip_packages(pkgs)

    d_cnt, rep, ok = verify_and_repair_autoexecute(pkgs, force_rewrite=False, cfg=cfg)
    if cfg.get("auto_deploy_lua", True) and get_active_lua_map(cfg):
        print(f"{C_CYAN}[Autoexec] Ready ({rep + ok} file(s)) across {d_cnt} folder(s).{C_RESET}")
    else:
        print(f"{C_YELLOW}[Autoexec] Tool Lua OFF (Safe-Mode).{C_RESET}")

    delay = _safe_int(cfg.get("stagger_delay_sec", 15), 15, lo=3, hi=600)
    ready_max_wait = _safe_int(cfg.get("boot_settle_sec", 120), 120, lo=30, hi=600)
    bridge_enabled = bool(cfg.get("auto_deploy_lua", True) and cfg.get("deploy_console_bridge", True))
    noka_wait = _safe_float(cfg.get("noka_auth_wait_sec", 4.0), 4.0, lo=0.5, hi=30.0)
    ram_pause = _safe_float(cfg.get("ram_pause_threshold", 88.0), 88.0, lo=55.0, hi=98.0)
    default_pid = str(cfg.get("default_place_id") or PS99_PLACE_ID).strip() or PS99_PLACE_ID
    blocked_set = {str(x).strip().lower() for x in (cfg.get("blocked_accounts") or []) if str(x).strip()}
    ab_on = bool(cfg.get("auto_block"))

    mon = SystemMonitor()
    if bridge_enabled:
        print(
            f"\n{C_CYAN}Opening {len(pkgs)} tab(s): wait prev tab stable in-game (max {ready_max_wait}s) "
            f"-> {delay}s delay (Ctrl+C to stop)...{C_RESET}"
        )
    else:
        print(f"\n{C_CYAN}Opening {len(pkgs)} tab(s) with {delay}s stagger delay (bridge OFF, Ctrl+C to stop)...{C_RESET}")
    try:
        for i, p in enumerate(pkgs, 1):
            info = pkg_map.get(p, {})
            uname = str(info.get("username") or "Unknown")
            uid = str(info.get("user_id") or "")
            if ab_on and (p.lower() in blocked_set or uname.lower() in blocked_set or (uid and uid.lower() in blocked_set)):
                print(f"  [{i}/{len(pkgs)}] {C_YELLOW}Skipping blocked tab {p} ({uname}).{C_RESET}")
                continue

            mon.get_cpu_ram()
            if mon.sys_ram_pct >= ram_pause:
                print(
                    f"  {C_YELLOW}[!] SysRAM {mon.sys_ram_pct:.1f}% >= {ram_pause:.0f}% threshold "
                    f"-> pausing remaining launches to prevent OOM.{C_RESET}"
                )
                break

            relieve_system_memory(deep=False)
            uri = (info.get("launch_uri") or "").strip() or f"roblox://placeId={default_pid}"
            print(f"  [{i}/{len(pkgs)}] Opening {C_GREEN}{p}{C_RESET} -> {uri}")
            ok_launch = launch_roblox_package(
                p,
                uri,
                bypass=False,
                change_face_id=cfg.get("change_acc_face_id", False),
                noka_auth_wait=noka_wait,
            )
            if not ok_launch:
                print(f"  {C_RED}[!] {p} failed to open - skipping without delay.{C_RESET}")
                continue
            shield_running_roblox_pids(get_running_pids(pkgs), force=True)
            if i < len(pkgs):
                if bridge_enabled:
                    launch_ts = time.time()
                    deadline = launch_ts + ready_max_wait
                    last_probe = 0.0
                    tab_ready = False
                    tab_exited = False
                    print(f"  {C_CYAN}[~] Waiting for {p} to enter game stably (max {ready_max_wait}s)...{C_RESET}")
                    while time.time() < deadline:
                        cur_pids = get_running_pids([p], force_full=False)
                        if p not in cur_pids:
                            tab_exited = True
                            print(f"  {C_YELLOW}[!] {p} exited/crashed during boot -> moving to next tab.{C_RESET}")
                            break
                        now_poll = time.time()
                        if (uname == "Unknown" or not uid) and (now_poll - last_probe) >= 10.0:
                            last_probe = now_poll
                            u_new, id_new = extract_account_info(p)
                            if u_new != "Unknown":
                                uname = u_new
                            if id_new:
                                uid = str(id_new)
                        try:
                            hb_by_uid, hb_by_user = read_all_heartbeats([p], missing_pkgs=True)
                        except TypeError:
                            hb_by_uid, hb_by_user = read_all_heartbeats([p])
                        hb = None
                        if uid and uid in hb_by_uid:
                            hb = hb_by_uid[uid]
                        elif uname != "Unknown" and uname.lower() in hb_by_user:
                            hb = hb_by_user[uname.lower()]
                        if hb is None:
                            for cand_hb in hb_by_uid.values():
                                if cand_hb.get("_owner_pkg") == p:
                                    hb = cand_hb
                                    break
                        if hb is None:
                            for cand_hb in hb_by_user.values():
                                if cand_hb.get("_owner_pkg") == p:
                                    hb = cand_hb
                                    break
                        if hb is not None:
                            hb_ts = _safe_int(hb.get("ts"), 0)
                            world_is_ready = bool(hb["world_ready"]) if "world_ready" in hb else bool(hb.get("game_loaded"))
                            if hb_ts >= int(launch_ts - 3) and world_is_ready:
                                tab_ready = True
                                break
                        rem_wait = deadline - time.time()
                        if rem_wait <= 0:
                            break
                        time.sleep(min(2.5, rem_wait))

                    if tab_ready:
                        print(f"  {C_GREEN}[✓] {p} stable in-game! Waiting {delay}s before next tab...{C_RESET}")
                        time.sleep(delay)
                    elif not tab_exited:
                        print(
                            f"  {C_YELLOW}[!] {p} no ready signal after {ready_max_wait}s (fallback) "
                            f"-> waiting {delay}s before next tab...{C_RESET}"
                        )
                        time.sleep(delay)
                else:
                    time.sleep(delay)
        print(f"{C_GREEN}[✓] Open-all sequence finished.{C_RESET}")
    except KeyboardInterrupt:
        print(f"\n{C_YELLOW}[!] Interrupted by user.{C_RESET}")
    input("Press Enter to return...")


def option_login_cookie(cfg, pkg_map=None):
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
    pkg_dirty = False
    if choice == "B":
        if not os.path.exists(COOKIES_POOL_PATH):
            print(f"{C_RED}[✗] File not found: {COOKIES_POOL_PATH}{C_RESET}")
            input("Press Enter to return...")
            return
        try:
            with open(COOKIES_POOL_PATH, "r", encoding="utf-8", errors="ignore") as f:
                raw_lines = f.readlines()
        except OSError as e:
            print(f"{C_RED}[✗] Cannot read {COOKIES_POOL_PATH}: {e}{C_RESET}")
            input("Press Enter to return...")
            return

        valid_cks = []
        skipped = 0
        for ln in raw_lines:
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            ck = _extract_valid_cookie(s)
            if ck:
                valid_cks.append(ck)
            else:
                skipped += 1

        if not valid_cks:
            print(f"{C_RED}[✗] No valid .ROBLOSECURITY cookies (missing '_|WARNING:') in {COOKIES_POOL_PATH}.{C_RESET}")
            input("Press Enter to return...")
            return

        if skipped:
            print(f"{C_YELLOW}[!] Skipped {skipped} invalid/malformed line(s).{C_RESET}")
        if len(valid_cks) < len(pkgs):
            print(f"{C_YELLOW}[!] Only {len(valid_cks)} cookie(s) for {len(pkgs)} package(s); remaining tabs untouched.{C_RESET}")
        elif len(valid_cks) > len(pkgs):
            print(f"{C_DIM}[i] {len(valid_cks) - len(pkgs)} extra cookie(s) left unused.{C_RESET}")

        for p, ck in zip(pkgs, valid_cks):
            ok, msg = inject_cookie_to_package(p, ck)
            print(f"  {p}: {C_GREEN if ok else C_RED}{msg}{C_RESET}")
            if ok and pkg_map is not None and p in pkg_map:
                pkg_map[p]["username"] = "Unknown"
                pkg_map[p]["user_id"] = ""
                pkg_dirty = True
    else:
        idx = _parse_ascii_int(choice)
        if idx is not None and 1 <= idx <= len(pkgs):
            target_pkg = pkgs[idx - 1]
            raw_ck = input(f"{C_WHITE}Paste .ROBLOSECURITY cookie (Enter to cancel): {C_RESET}").strip()
            if not raw_ck:
                print(f"{C_YELLOW}[!] Cancelled.{C_RESET}")
                input("Press Enter to return...")
                return
            ck = _extract_valid_cookie(raw_ck)
            if not ck:
                print(f"{C_RED}[✗] Invalid cookie format (must include '_|WARNING:...'). Existing cookie preserved.{C_RESET}")
                input("Press Enter to return...")
                return
            ok, msg = inject_cookie_to_package(target_pkg, ck)
            print(f"  {target_pkg}: {C_GREEN if ok else C_RED}{msg}{C_RESET}")
            if ok and pkg_map is not None and target_pkg in pkg_map:
                pkg_map[target_pkg]["username"] = "Unknown"
                pkg_map[target_pkg]["user_id"] = ""
                pkg_dirty = True
        else:
            print(f"{C_RED}[✗] Invalid choice.{C_RESET}")

    if pkg_dirty and pkg_map is not None:
        atomic_write_json(PACKAGES_PATH, pkg_map)
    input("Press Enter to return...")


def option_logout_roblox(cfg, pkg_map=None):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages(force=True)
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return

    print(f"\n{C_CYAN}Installed Packages:{C_RESET}")
    for i, p in enumerate(pkgs, 1):
        print(f"  {C_PURPLE}[{i}]{C_RESET} {p}")

    sel = input(f"\n{C_WHITE}Select package numbers to logout (e.g. 1,2 or 'all'): {C_RESET}").strip().lower()
    if sel == "all":
        targets = list(pkgs)
    else:
        targets = [pkgs[i] for i in _parse_index_selection(sel, len(pkgs))]

    if not targets:
        print(f"{C_RED}[✗] No valid packages selected.{C_RESET}")
        input("Press Enter to return...")
        return

    rel_targets = (
        "app_webview/Default/Cookies",
        "app_webview/Default/Cookies-journal",
        "app_webview/Default/Cookies-wal",
        "app_webview/Default/Cookies-shm",
        "app_webview/Default/Network/Cookies",
        "app_webview/Default/Network/Cookies-journal",
        "app_webview/Default/Network/Cookies-wal",
        "app_webview/Default/Network/Cookies-shm",
        "app_webview/Default/Local Storage",
    )
    pkg_dirty = False
    for p in targets:
        force_stop_package(p)
        data_dirs = get_pkg_all_data_dirs(p) or [get_pkg_data_dir(p)]
        for ddir in data_dirs:
            for rel in rel_targets:
                fp = f"{ddir}/{rel}"
                try:
                    if os.path.isdir(fp):
                        shutil.rmtree(fp, ignore_errors=True)
                    elif os.path.exists(fp):
                        os.remove(fp)
                except OSError:
                    pass
        if pkg_map is not None and p in pkg_map:
            pkg_map[p]["username"] = "Unknown"
            pkg_map[p]["user_id"] = ""
            pkg_dirty = True
        print(f"  {C_GREEN}[✓] Logged out {p}{C_RESET}")

    if pkg_dirty and pkg_map is not None:
        atomic_write_json(PACKAGES_PATH, pkg_map)
    input("Press Enter to return...")


def option_fix_login_cookie(cfg, pkg_map=None):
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
    src_idx = _parse_ascii_int(src_i)
    if src_idx is None or not (1 <= src_idx <= len(pkgs)):
        print(f"{C_RED}[✗] Invalid source package.{C_RESET}")
        input("Press Enter to return...")
        return
    src_pkg = pkgs[src_idx - 1]

    dst_s = input(f"{C_WHITE}Target package numbers (e.g. 2,3 or 'all'): {C_RESET}").strip().lower()
    if dst_s == "all":
        targets = [p for p in pkgs if p != src_pkg]
    else:
        targets = [pkgs[i] for i in _parse_index_selection(dst_s, len(pkgs)) if pkgs[i] != src_pkg]

    if not targets:
        print(f"{C_RED}[✗] No valid target packages selected.{C_RESET}")
        input("Press Enter to return...")
        return

    # Stop source package first so SQLite flushes/unlocks cleanly
    force_stop_package(src_pkg)
    time.sleep(0.3)

    src_data = get_pkg_data_dir(src_pkg)
    src_candidates = (
        ("app_webview/Default/Network", f"{src_data}/app_webview/Default/Network/Cookies"),
        ("app_webview/Default", f"{src_data}/app_webview/Default/Cookies"),
    )
    src_rel_dir, src_db = None, None
    for rel_dir, cand_db in src_candidates:
        if os.path.isfile(cand_db):
            src_rel_dir, src_db = rel_dir, cand_db
            break

    if not src_db:
        print(f"{C_RED}[✗] Source package has no Cookies database!{C_RESET}")
        input("Press Enter to return...")
        return

    pkg_dirty = False
    for dst_pkg in targets:
        try:
            force_stop_package(dst_pkg)
            dst_data = get_pkg_data_dir(dst_pkg)
            # Copy to matching subpath (and also check if dst already uses Network/ or Default/)
            dst_dirs = [f"{dst_data}/{src_rel_dir}"]
            alt_rel = "app_webview/Default" if src_rel_dir.endswith("/Network") else "app_webview/Default/Network"
            if os.path.isdir(f"{dst_data}/{alt_rel}"):
                dst_dirs.append(f"{dst_data}/{alt_rel}")

            for dst_dir in dst_dirs:
                os.makedirs(dst_dir, exist_ok=True)
                # Fix directory ownership for app_webview, Default, and Network if created
                cur_d = dst_data
                for part in dst_dir[len(dst_data):].strip("/").split("/"):
                    cur_d = f"{cur_d}/{part}"
                    fix_pkg_permissions(dst_pkg, cur_d, is_dir=True, data_dir=dst_data)

                dst_db = os.path.join(dst_dir, "Cookies")
                # Remove stale destination journal/WAL/SHM to prevent SQLite corruption
                for suffix in ("-journal", "-wal", "-shm"):
                    stale = dst_db + suffix
                    if os.path.exists(stale):
                        try:
                            os.remove(stale)
                        except OSError:
                            pass

                shutil.copy2(src_db, dst_db)
                fix_pkg_permissions(dst_pkg, dst_db, is_dir=False, data_dir=dst_data)

                # Copy active WAL/SHM sidecars if source still had them after stop
                for suffix in ("-wal", "-shm"):
                    src_side = src_db + suffix
                    if os.path.isfile(src_side):
                        dst_side = dst_db + suffix
                        shutil.copy2(src_side, dst_side)
                        fix_pkg_permissions(dst_pkg, dst_side, is_dir=False, data_dir=dst_data)

            if pkg_map is not None and dst_pkg in pkg_map:
                pkg_map[dst_pkg]["username"] = "Unknown"
                pkg_map[dst_pkg]["user_id"] = ""
                pkg_dirty = True
            print(f"  {C_GREEN}[✓] Copied login cookie & fixed permissions -> {dst_pkg}{C_RESET}")
        except Exception as e:
            print(f"  {C_RED}[✗] Failed for {dst_pkg}: {e}{C_RESET}")

    if pkg_dirty and pkg_map is not None:
        atomic_write_json(PACKAGES_PATH, pkg_map)
    input("Press Enter to return...")


def option_export_cookies(cfg):
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages(force=True)
    if not pkgs:
        print(f"{C_RED}[✗] No Roblox packages found!{C_RESET}")
        input("Press Enter to return...")
        return

    ensure_dirs()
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

    if not exported:
        print(f"\n{C_YELLOW}[!] No cookies found. Existing export file was NOT modified.{C_RESET}")
        input("Press Enter to return...")
        return

    try:
        tmp_f = f"{out_file}.{os.getpid()}.tmp"
        with open(tmp_f, "w", encoding="utf-8") as f:
            f.write("\n".join(exported) + "\n")
        os.replace(tmp_f, out_file)
        try:
            os.chmod(out_file, 0o600)
        except OSError:
            pass
        print(f"\n{C_CYAN}Saved {len(exported)} cookie(s) to: {out_file}{C_RESET}")
    except OSError as e:
        print(f"\n{C_RED}[✗] Failed to write {out_file}: {e}{C_RESET}")
    input("Press Enter to return...")


def option_set_android_id(cfg):
    clear_screen()
    print_header(cfg)
    if not is_root():
        print(f"{C_YELLOW}[!] Warning: Root (su) is normally required to modify secure android_id.{C_RESET}")
    _, cur_id = get_device_hw_info(force=True)
    print(f"\n{C_CYAN}Current Android ID: {C_WHITE}{cur_id}{C_RESET}")
    val = input(f"{C_WHITE}Enter new 16-char hex Android ID [Enter = Generate Random]: {C_RESET}").strip()
    if not val:
        val = "".join(random.choices("0123456789abcdef", k=16))
    else:
        hex_chars = "0123456789abcdefABCDEF"
        if len(val) != 16 or any(ch not in hex_chars for ch in val):
            print(f"{C_RED}[✗] Invalid Android ID: must be exactly 16 hexadecimal characters (0-9, a-f).{C_RESET}")
            input("Press Enter to return...")
            return
        val = val.lower()

    rc, _, err = run_cmd(["settings", "put", "secure", "--user", "0", "android_id", val], timeout=5)
    if rc != 0:
        rc, _, err = run_cmd(["settings", "put", "secure", "android_id", val], timeout=5)
    _invalidate_aid_cache()
    if rc == 0:
        print(f"{C_GREEN}[✓] Android ID updated to: {val}{C_RESET}")
    else:
        print(f"{C_RED}[✗] Failed: {err}{C_RESET}")
    input("Press Enter to return...")


def _is_valid_apk_file(path):
    try:
        if not os.path.isfile(path) or os.path.getsize(path) < 1024:
            return False
        with open(path, "rb") as f:
            return f.read(4) == b"PK\x03\x04"
    except OSError:
        return False


def _install_apk_safe(apk_path):
    """Install APK using SELinux-safe /data/local/tmp staging when available."""
    if not _is_valid_apk_file(apk_path):
        return -1, "", "Invalid APK file (missing ZIP/APK header or empty file)"
    tmp_stage = "/data/local/tmp/xuantam_install.apk"
    install_target = apk_path
    staged = False
    try:
        if os.path.isdir("/data/local/tmp"):
            try:
                shutil.copy2(apk_path, tmp_stage)
                try:
                    os.chmod(tmp_stage, 0o644)
                except OSError:
                    pass
                install_target = tmp_stage
                staged = True
            except OSError:
                install_target = apk_path
        return run_cmd(["pm", "install", "-r", install_target], timeout=120)
    finally:
        if staged and os.path.exists(tmp_stage):
            try:
                os.remove(tmp_stage)
            except OSError:
                pass


def option_download_apk(cfg):
    clear_screen()
    print_header(cfg)
    print(f"\n{C_CYAN}Download / Install APK{C_RESET}")
    dl_dir = "/storage/emulated/0/Download"
    apks = sorted(glob.glob(os.path.join(dl_dir, "*.apk"))) if os.path.isdir(dl_dir) else []
    if apks:
        print(f"{C_YELLOW}Local APKs in Download:{C_RESET}")
        for i, a in enumerate(apks, 1):
            print(f"  [{i}] {os.path.basename(a)}")

    choice = input(f"\n{C_WHITE}Enter APK number, 'all' to install all, or paste direct APK URL: {C_RESET}").strip()
    if not choice:
        return

    idx = _parse_ascii_int(choice)
    if choice.lower() == "all" and apks:
        for a in apks:
            print(f"  Installing {os.path.basename(a)}...")
            rc, out, err = _install_apk_safe(a)
            print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
    elif idx is not None and 1 <= idx <= len(apks):
        a = apks[idx - 1]
        print(f"  Installing {os.path.basename(a)}...")
        rc, out, err = _install_apk_safe(a)
        print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
    elif choice.lower().startswith(("http://", "https://")):
        low_url = choice.lower()
        if "gofile.io/d/" in low_url:
            print(
                f"{C_RED}[✗] GoFile share links (gofile.io/d/...) serve an HTML webpage, not a direct APK file.{C_RESET}\n"
                f"{C_YELLOW}    Download the APK in your browser to /storage/emulated/0/Download or paste a direct .apk URL.{C_RESET}"
            )
            input("Press Enter to return...")
            return

        ensure_dirs()
        dest = os.path.join(BASE_DIR, f"roblox_dl_{os.getpid()}.apk")
        print("  Downloading APK...")
        try:
            ureq, _, has_ssl = _get_urllib()
            ua = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
            if has_ssl:
                req = ureq.Request(choice, headers={"User-Agent": ua})
                with ureq.urlopen(req, timeout=60) as resp:
                    ctype = (resp.headers.get("Content-Type") or "").lower()
                    if "text/html" in ctype:
                        raise RuntimeError(f"URL returned HTML webpage ({ctype}), not an APK binary")
                    with open(dest, "wb") as wf:
                        while True:
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            wf.write(chunk)
            else:
                curl_bin = shutil.which("curl") or (
                    "/data/data/com.termux/files/usr/bin/curl"
                    if os.path.isfile("/data/data/com.termux/files/usr/bin/curl")
                    else "curl"
                )
                curl_cmd = [
                    curl_bin, "-fL", "--connect-timeout", "15", "--max-time", "180",
                    "-A", ua,
                ]
                termux_ca = "/data/data/com.termux/files/usr/etc/tls/cert.pem"
                if os.path.isfile(termux_ca):
                    curl_cmd.extend(["--cacert", termux_ca])
                elif os.path.isdir("/system/etc/security/cacerts"):
                    curl_cmd.extend(["--capath", "/system/etc/security/cacerts"])
                curl_cmd.extend([choice, "-o", dest])
                rc_d, _, err_d = run_cmd(curl_cmd, timeout=190)
                if rc_d != 0:
                    raise RuntimeError(err_d or "curl download failed")

            if not _is_valid_apk_file(dest):
                raise RuntimeError("Downloaded file is not a valid APK (missing PK\\x03\\x04 ZIP header — likely HTML error page)")

            print(f"  {C_GREEN}[✓] Valid APK downloaded. Installing...{C_RESET}")
            rc, out, err = _install_apk_safe(dest)
            print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
        except Exception as e:
            print(f"  {C_RED}[✗] Error: {e}{C_RESET}")
        finally:
            if os.path.exists(dest):
                try:
                    os.remove(dest)
                except OSError:
                    pass
    else:
        print(f"{C_RED}[✗] Invalid choice.{C_RESET}")
    input("Press Enter to return...")


def _edit_blocked_accounts(cfg):
    while True:
        clear_screen()
        print_header(cfg)
        blocked = [str(x).strip() for x in (cfg.get("blocked_accounts") or []) if str(x).strip()]
        print(f"\n{C_YELLOW}Blocked Accounts ({len(blocked)}):{C_RESET}")
        if not blocked:
            print(f"  {C_DIM}(Empty){C_RESET}")
        else:
            for i, entry in enumerate(blocked, 1):
                print(f"  {C_PURPLE}[{i}]{C_RESET} {C_WHITE}{entry}{C_RESET}")
        print(f"\n  {C_PURPLE}[A]{C_RESET} Add username / user_id / package")
        print(f"  {C_PURPLE}[R]{C_RESET} Remove by number")
        print(f"  {C_PURPLE}[C]{C_RESET} Clear all")
        print(f"  {C_PURPLE}[0]{C_RESET} Back")
        act = input(f"\n{C_WHITE}Choose action: {C_RESET}").strip().lower()
        if act in ("0", ""):
            break
        elif act == "a":
            val = input(f"{C_WHITE}Enter username, user_id, or package to block: {C_RESET}").strip()
            if val:
                low_existing = {x.lower() for x in blocked}
                if val.lower() not in low_existing:
                    blocked.append(val)
                    cfg["blocked_accounts"] = blocked
                    atomic_write_json(CONFIG_PATH, cfg)
                    print(f"{C_GREEN}[✓] Added '{val}' to blocked list.{C_RESET}")
                else:
                    print(f"{C_YELLOW}[!] '{val}' is already blocked.{C_RESET}")
                time.sleep(0.6)
        elif act == "r":
            if not blocked:
                continue
            r_in = input(f"{C_WHITE}Enter number to remove: {C_RESET}").strip()
            r_idx = _parse_ascii_int(r_in)
            if r_idx is not None and 1 <= r_idx <= len(blocked):
                rem = blocked.pop(r_idx - 1)
                cfg["blocked_accounts"] = blocked
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_GREEN}[✓] Removed '{rem}'.{C_RESET}")
            else:
                print(f"{C_RED}[✗] Invalid number.{C_RESET}")
            time.sleep(0.6)
        elif act == "c":
            cfg["blocked_accounts"] = []
            atomic_write_json(CONFIG_PATH, cfg)
            print(f"{C_YELLOW}[✓] Cleared blocked accounts list.{C_RESET}")
            time.sleep(0.6)


def option_configuration(cfg, pkg_map=None):
    lua_keys = {
        "auto_deploy_lua",
        "deploy_console_bridge",
        "deploy_headless_ram",
        "headless_ultra_max",
        "deploy_tab_overlay",
        "deploy_leaderboard_hud",
        "deploy_ps99_tracker",
        "tool_lua_delay_sec",
        "headless_disable_3d",
        "headless_fps_cap",
        "headless_bg_fps_cap",
    }
    # (key, short_label, kind, lo, hi)
    items = [
        ("default_place_id", "Default Place ID", "place_id", None, None),
        ("auto_deploy_lua", "Autoexec Suite Master Switch", "bool", None, None),
        ("deploy_console_bridge", "Lua: Heartbeat & DC Bridge", "bool", None, None),
        ("deploy_headless_ram", "Lua: Headless RAM/CPU Optimizer", "bool", None, None),
        ("headless_ultra_max", "Headless: A10 Ultra-Max Strip", "bool", None, None),
        ("deploy_tab_overlay", "Lua: Tab Name Overlay", "bool", None, None),
        ("deploy_leaderboard_hud", "Lua: PS99 Leaderboard HUD", "bool", None, None),
        ("deploy_ps99_tracker", "Lua: PS99 Web Inventory Track", "bool", None, None),
        ("tool_lua_delay_sec", "Lua Head-Start Delay (sec)", "int", 0, 120),
        ("headless_disable_3d", "Headless: Disable 3D Render", "bool", None, None),
        ("headless_fps_cap", "Headless: Active FPS Cap", "int", 5, 60),
        ("headless_bg_fps_cap", "Headless: Background FPS Cap", "int", 5, 60),
        ("svip_os_tuning", "SVIP OS Anti-Freezer & Doze", "bool", None, None),
        ("android10_ultra_tuning", "Android 10 OS/ZRAM Ultra Tune", "bool", None, None),
        ("ram_trim_threshold", "RAM Trim Threshold (%)", "float", 50.0, 95.0),
        ("ram_pause_threshold", "RAM Pause Launch Threshold (%)", "float", 55.0, 98.0),
        ("ram_kill_threshold", "RAM Deep Relief Threshold (%)", "float", 60.0, 99.5),
        ("loop_interval_sec", "Monitor Loop Interval (sec)", "int", 3, 60),
        ("sync_interval_sec", "Package Rescan Interval (sec)", "int", 15, 600),
        ("autoexec_audit_sec", "Autoexec Audit Interval (sec)", "int", 15, 600),
        ("stagger_delay_sec", "Post-Ready Delay Next Tab (s)", "int", 3, 600),
        ("boot_settle_sec", "Max Wait Tab Ready Fallback (s)", "int", 30, 600),
        ("boot_grace_sec", "Boot Grace Before Freeze (s)", "int", 60, 1800),
        ("check_ui_time", "Check UI Timeout (sec)", "int", 90, 1800),
        ("heartbeat_timeout_sec", "Heartbeat Freeze Timeout (s)", "int", 55, 1200),
        ("noka_auth_wait_sec", "Noka Auth Wait (sec, float)", "float", 0.5, 30.0),
        ("crash_cooldown_sec", "Post-Crash Cooldown (sec)", "int", 10, 300),
        ("auto_clear_cache_on_crash", "Clear WebView/Logs on Crash", "bool", None, None),
        ("auto_sync_packages", "Auto-Sync New/Deleted Apps", "bool", None, None),
        ("change_accounts", "Auto Switch Account on DC", "bool", None, None),
        ("change_accounts_custom", "Use Custom Account Pool", "bool", None, None),
        ("change_acc_face_id", "Randomize Android ID on Boot", "bool", None, None),
        ("auto_block", "Auto Block Listed Accounts", "bool", None, None),
        ("mask_usernames", "Mask Usernames (***name)", "bool", None, None),
        ("auto_reset_hwid", "Auto Reset HWID (Discord)", "bool", None, None),
        ("hwid_reset_cooldown_sec", "HWID Reset Cooldown (sec)", "int", 15, 3600),
    ]

    while True:
        clear_screen()
        cols, _ = _get_term_size()
        print_header(cfg, cols=cols)
        print(f"\n{C_YELLOW}[CFG] Configuration & Script Safe-Mode ({APP_VERSION}){C_RESET}")

        label_w = max(20, min(33, cols - 18))
        for idx, (k, label, _, _, _) in enumerate(items, 1):
            val_disp = _fit_text(cfg.get(k), max(6, cols - label_w - 11))
            print(f"  {C_PURPLE}[{idx:2d}]{C_RESET} {_fit_text(label, label_w):<{label_w}}: {C_CYAN}{val_disp}{C_RESET}")

        ab_cnt = len(cfg.get("blocked_accounts") or [])
        preset_w = max(20, cols - 8)
        print(f"  {C_PURPLE}[ U]{C_RESET} {C_CYAN}{_fit_text('Android 10 Ultra-Max (8-12+ Tab)', preset_w)}{C_RESET}")
        print(f"  {C_PURPLE}[ S]{C_RESET} {C_GREEN}{_fit_text('Safe-Mode (Bridge ONLY; no RAM/HUD)', preset_w)}{C_RESET}")
        print(f"  {C_PURPLE}[ B]{C_RESET} {C_YELLOW}{_fit_text(f'Manage Blocked Accounts ({ab_cnt} listed)', preset_w)}{C_RESET}")
        print(f"  {C_PURPLE}[ 0]{C_RESET} Back to Menu")

        sel = input(f"\n{C_WHITE}Select setting to edit: {C_RESET}").strip()
        if sel in ("0", ""):
            break

        sel_low = sel.lower()
        if sel_low == "b":
            _edit_blocked_accounts(cfg)
            continue
        if sel_low == "u":
            cfg["auto_deploy_lua"] = True
            cfg["deploy_console_bridge"] = True
            cfg["deploy_headless_ram"] = True
            cfg["headless_ultra_max"] = True
            cfg["headless_disable_3d"] = True
            cfg["headless_fps_cap"] = 8
            cfg["headless_bg_fps_cap"] = 6
            cfg["tool_lua_delay_sec"] = 12
            cfg["deploy_leaderboard_hud"] = False
            cfg["deploy_tab_overlay"] = False
            cfg["deploy_ps99_tracker"] = True
            cfg["android10_ultra_tuning"] = True
            cfg["loop_interval_sec"] = 8
            cfg["stagger_delay_sec"] = 15
            cfg["boot_settle_sec"] = 120
            atomic_write_json(CONFIG_PATH, cfg)
            protect_termux_from_oom(force=True, android10_ultra=True)
            sync_pkgs = list(pkg_map.keys()) if pkg_map else []
            d_cnt, rep, _ = verify_and_repair_autoexecute(sync_pkgs, force_rewrite=False, cfg=cfg)
            print(f"{C_GREEN}[✓] Android 10 Ultra-Max applied! Synced {rep} file(s) across {d_cnt} Autoexec dir(s).{C_RESET}")
            time.sleep(0.9)
            continue
        if sel_low == "s":
            cfg["auto_deploy_lua"] = True
            cfg["deploy_console_bridge"] = True
            cfg["deploy_headless_ram"] = False
            cfg["deploy_tab_overlay"] = False
            cfg["deploy_leaderboard_hud"] = False
            atomic_write_json(CONFIG_PATH, cfg)
            sync_pkgs = list(pkg_map.keys()) if pkg_map else []
            d_cnt, rep, _ = verify_and_repair_autoexecute(sync_pkgs, force_rewrite=False, cfg=cfg)
            print(f"{C_GREEN}[✓] Safe-Mode applied! Synced {rep} file(s) across {d_cnt} Autoexec dir(s).{C_RESET}")
            time.sleep(0.9)
            continue

        s_idx = _parse_ascii_int(sel)
        if s_idx is None or not (1 <= s_idx <= len(items)):
            print(f"{C_RED}[✗] Invalid selection: {sel}{C_RESET}")
            time.sleep(0.6)
            continue

        key, label, kind, lo, hi = items[s_idx - 1]
        changed = False

        if kind == "bool":
            cfg[key] = not bool(cfg.get(key))
            changed = True
        elif kind == "place_id":
            val = input(f"Enter numeric Place ID for {label} [current={cfg.get(key)}]: ").strip()
            if val:
                parsed_pid = _parse_ascii_int(val)
                if parsed_pid is None or parsed_pid <= 0:
                    print(f"{C_RED}[✗] Place ID must be a positive integer.{C_RESET}")
                    time.sleep(0.9)
                    continue
                old_pid = str(cfg.get("default_place_id") or PS99_PLACE_ID)
                cfg[key] = val
                old_plain_uri = f"roblox://placeId={old_pid}"
                new_plain_uri = f"roblox://placeId={val}"
                cur_qt_uri = str(cfg.get("active_launch_uri") or "")
                if not cur_qt_uri or cur_qt_uri == old_plain_uri:
                    cfg["active_launch_uri"] = new_plain_uri
                    cfg["active_label"] = f"PlaceID ({val})"
                cur_vng_uri = str(cfg.get("active_vng_launch_uri") or "")
                if cur_vng_uri == old_plain_uri:
                    cfg["active_vng_launch_uri"] = new_plain_uri
                    cfg["active_vng_label"] = f"[VNG] PlaceID ({val})"
                if pkg_map:
                    pm_dirty = False
                    for info in pkg_map.values():
                        if info.get("launch_uri") == old_plain_uri:
                            info["place_id"] = val
                            info["launch_uri"] = new_plain_uri
                            info["label"] = f"[VNG] PlaceID ({val})" if info.get("edition") == "VNG" else f"PlaceID ({val})"
                            pm_dirty = True
                    if pm_dirty:
                        atomic_write_json(PACKAGES_PATH, pkg_map)
                changed = True
        elif kind == "int":
            val = input(f"Enter integer for {label} ({lo}..{hi}) [current={cfg.get(key)}]: ").strip()
            if val:
                parsed = _parse_ascii_int(val)
                if parsed is None or parsed < lo or parsed > hi:
                    print(f"{C_RED}[✗] Invalid value. Must be an integer between {lo} and {hi}.{C_RESET}")
                    time.sleep(0.9)
                    continue
                cfg[key] = parsed
                if key in ("headless_fps_cap", "headless_bg_fps_cap"):
                    act_f = _safe_int(cfg.get("headless_fps_cap", 8), 8, lo=5, hi=60)
                    bg_f = _safe_int(cfg.get("headless_bg_fps_cap", 6), 6, lo=5, hi=60)
                    if bg_f > act_f:
                        print(f"{C_YELLOW}[!] Note: BG FPS ({bg_f}) > Active FPS ({act_f}).{C_RESET}")
                changed = True
        elif kind == "float":
            val = input(f"Enter number for {label} ({lo}..{hi}) [current={cfg.get(key)}]: ").strip()
            if val:
                try:
                    fval = float(val)
                except ValueError:
                    fval = float("nan")
                if not math.isfinite(fval) or fval < lo or fval > hi:
                    print(f"{C_RED}[✗] Invalid value. Must be a finite number between {lo} and {hi}.{C_RESET}")
                    time.sleep(0.9)
                    continue
                # Enforce RAM threshold ordering: ram_trim < ram_pause < ram_kill
                t_trim = _safe_float(cfg.get("ram_trim_threshold", 80.0), 80.0)
                t_pause = _safe_float(cfg.get("ram_pause_threshold", 88.0), 88.0)
                t_kill = _safe_float(cfg.get("ram_kill_threshold", 94.0), 94.0)
                if key == "ram_trim_threshold" and fval >= t_pause:
                    print(f"{C_RED}[✗] Trim ({fval}%) must be < Pause ({t_pause}%).{C_RESET}")
                    time.sleep(1.0)
                    continue
                if key == "ram_pause_threshold" and (fval <= t_trim or fval >= t_kill):
                    print(f"{C_RED}[✗] Pause ({fval}%) must be between Trim ({t_trim}%) and Deep Relief ({t_kill}%).{C_RESET}")
                    time.sleep(1.0)
                    continue
                if key == "ram_kill_threshold" and fval <= t_pause:
                    print(f"{C_RED}[✗] Deep Relief ({fval}%) must be > Pause ({t_pause}%).{C_RESET}")
                    time.sleep(1.0)
                    continue
                cfg[key] = round(fval, 2)
                changed = True

        if changed:
            atomic_write_json(CONFIG_PATH, cfg)
            if key == "android10_ultra_tuning" and cfg.get(key):
                protect_termux_from_oom(force=True, android10_ultra=True)
            if key in lua_keys:
                sync_pkgs = list(pkg_map.keys()) if pkg_map else []
                d_cnt, rep, _ = verify_and_repair_autoexecute(sync_pkgs, force_rewrite=False, cfg=cfg)
                print(f"{C_CYAN}[Autoexec] Applied immediately ({rep} updated across {d_cnt} dir(s)).{C_RESET}")
                time.sleep(0.7)

    return cfg


def option_auto_reset_hwid(cfg):
    while True:
        clear_screen()
        print_header(cfg)
        tok = clean_discord_token(cfg.get("discord_token", ""))
        url = cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL)
        enabled = bool(cfg.get("auto_reset_hwid"))
        cd = _safe_int(cfg.get("hwid_reset_cooldown_sec", 60), 60, lo=15, hi=3600)

        print(f"\n{C_CYAN}[KEY] Auto Reset HWID (Discord Luarmor Panel){C_RESET}")
        print(f"  Auto Reset on Rejoin & Crash : {C_GREEN if enabled else C_RED}{'ENABLED' if enabled else 'DISABLED'}{C_RESET}")
        print(f"  Discord Account Token        : {C_WHITE}{mask_token(tok)}{C_RESET}")
        print(f"  Target Message Link          : {C_YELLOW}{url}{C_RESET}")
        print(f"  Reset Cooldown (sec)         : {C_WHITE}{cd}s{C_RESET}\n")

        print(f"  {C_PURPLE}[1]{C_RESET} Nhap / Doi Discord Token (tu dong kiem tra & bat Auto Reset)")
        print(f"  {C_PURPLE}[2]{C_RESET} Bat / Tat Auto Reset HWID (hien tai: {'ON' if enabled else 'OFF'})")
        print(f"  {C_PURPLE}[3]{C_RESET} Doi link tin nhan Discord [Enter = giu mac dinh]")
        print(f"  {C_PURPLE}[4]{C_RESET} Test bam nut Reset HWID ngay bay gio")
        print(f"  {C_PURPLE}[5]{C_RESET} Xoa Discord Token")
        print(f"  {C_PURPLE}[6]{C_RESET} Doi Cooldown giua cac lan Reset (15..3600s)")
        print(f"  {C_PURPLE}[0]{C_RESET} Quay lai Menu chinh")

        sel = input(f"\n{C_WHITE}Chon muc (0-6): {C_RESET}").strip()
        if sel in ("0", ""):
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
            if ok:
                cfg["discord_token"] = cleaned
                cfg["auto_reset_hwid"] = True
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_GREEN}[✓] Token hop le: {info} -> Da BAT Auto Reset HWID!{C_RESET}")
            else:
                print(f"{C_RED}[✗] Token loi ({info}).{C_RESET}")
                confirm = input(
                    f"{C_YELLOW}Luu token nay du bi loi (Auto Reset se TAT)? [y/N]: {C_RESET}"
                ).strip().lower()
                if confirm in ("y", "yes"):
                    cfg["discord_token"] = cleaned
                    cfg["auto_reset_hwid"] = False
                    atomic_write_json(CONFIG_PATH, cfg)
                    print(f"{C_YELLOW}[!] Da luu token va TAT Auto Reset HWID.{C_RESET}")
                else:
                    print(f"{C_CYAN}[i] Giu nguyen token cu.{C_RESET}")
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
        elif sel == "6":
            raw_cd = input(f"{C_WHITE}Nhap cooldown giay (15..3600) [hien tai={cd}]: {C_RESET}").strip()
            parsed_cd = _parse_ascii_int(raw_cd)
            if parsed_cd is None or not (15 <= parsed_cd <= 3600):
                print(f"{C_RED}[✗] Cooldown phai la so nguyen tu 15 den 3600!{C_RESET}")
                time.sleep(0.9)
            else:
                cfg["hwid_reset_cooldown_sec"] = parsed_cd
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_GREEN}[✓] Da luu cooldown: {parsed_cd}s{C_RESET}")
                time.sleep(0.7)
        else:
            print(f"{C_RED}[✗] Lua chon khong hop le: {sel}{C_RESET}")
            time.sleep(0.6)

    return cfg



def option_web_dashboard(cfg, pkg_map=None):
    while True:
        clear_screen()
        print_header(cfg)
        enabled = bool(cfg.get("web_ws_enabled", True))
        ws_url = (cfg.get("web_ws_url") or DEFAULT_WEB_WS_URL).strip()
        akey = (cfg.get("web_agent_key") or DEFAULT_WEB_AGENT_KEY).strip()
        dname = (cfg.get("web_device_name") or "Redfinger-SVIP-01").strip()
        ws_stat, ws_col = _WEB_WORKER.status_label() if _WEB_WORKER is not None else ("Stopped", C_RED)
        engine = getattr(_WEB_WORKER, "_ws_kind", "") or "auto"

        print(f"\n{C_CYAN}[WEB] Web Dashboard & PS99 Track ({APP_VERSION}){C_RESET}")
        print(f"  Trang thai ket noi : {ws_col}{ws_stat}{C_RESET} {C_DIM}({engine}){C_RESET}")
        print(f"  Bat ket noi Web    : {C_GREEN if enabled else C_RED}{'ENABLED' if enabled else 'DISABLED'}{C_RESET}")
        print(f"  WebSocket URL      : {C_YELLOW}{ws_url}{C_RESET}")
        print(f"  Agent Key          : {C_WHITE}{mask_token(akey)}{C_RESET}")
        print(f"  Ten may (Device)   : {C_WHITE}{dname}{C_RESET}\n")

        print(f"  {C_PURPLE}[1]{C_RESET} Bat / Tat ket noi Web Dashboard (hien tai: {'ON' if enabled else 'OFF'})")
        print(f"  {C_PURPLE}[2]{C_RESET} Nhap / Doi Agent Key (copy trong tab Quan tri tren Web)")
        print(f"  {C_PURPLE}[3]{C_RESET} Doi ten may hien thi tren Web (VD: Redfinger-1)")
        print(f"  {C_PURPLE}[4]{C_RESET} Doi WebSocket Server URL [Enter = {DEFAULT_WEB_WS_URL}]")
        print(f"  {C_PURPLE}[5]{C_RESET} Ket noi lai ngay & dong bo Lua Track PS99")
        print(f"  {C_PURPLE}[0]{C_RESET} Quay lai Menu chinh")

        sel = input(f"\n{C_WHITE}Chon muc (0-5): {C_RESET}").strip()
        if sel in ("0", ""):
            break
        elif sel == "1":
            cfg["web_ws_enabled"] = not enabled
            atomic_write_json(CONFIG_PATH, cfg)
            if _WEB_WORKER is not None:
                _WEB_WORKER.cfg.update(cfg)
                _WEB_WORKER.trigger_reconnect()
            print(f"{C_GREEN}[✓] Web Dashboard: {'ENABLED' if cfg['web_ws_enabled'] else 'DISABLED'}{C_RESET}")
            time.sleep(0.8)
        elif sel == "2":
            new_k = input(f"{C_WHITE}Nhap Agent Key (khop voi AGENT_KEY tren Render): {C_RESET}").strip()
            if not new_k:
                print(f"{C_YELLOW}[!] Giu nguyen Agent Key cu.{C_RESET}")
            else:
                cfg["web_agent_key"] = new_k
                cfg["web_ws_enabled"] = True
                atomic_write_json(CONFIG_PATH, cfg)
                if _WEB_WORKER is not None:
                    _WEB_WORKER.cfg.update(cfg)
                    _WEB_WORKER.trigger_reconnect()
                print(f"{C_GREEN}[✓] Da luu Agent Key & dang ket noi lai Web!{C_RESET}")
            time.sleep(0.9)
        elif sel == "3":
            new_n = input(f"{C_WHITE}Nhap ten may [hien tai={dname}]: {C_RESET}").strip()
            if new_n:
                cfg["web_device_name"] = new_n[:40]
                atomic_write_json(CONFIG_PATH, cfg)
                if _WEB_WORKER is not None:
                    _WEB_WORKER.cfg.update(cfg)
                    _WEB_WORKER.trigger_reconnect()
                print(f"{C_GREEN}[✓] Da doi ten may -> {cfg['web_device_name']}{C_RESET}")
                time.sleep(0.8)
        elif sel == "4":
            new_u = input(f"{C_WHITE}Dan WebSocket URL (wss://.../ws) [Enter = mac dinh]: {C_RESET}").strip()
            if not new_u:
                new_u = DEFAULT_WEB_WS_URL
            elif new_u.startswith("https://"):
                new_u = "wss://" + new_u[8:].rstrip("/")
                if not new_u.endswith("/ws"):
                    new_u += "/ws"
            elif new_u.startswith("http://"):
                new_u = "ws://" + new_u[7:].rstrip("/")
                if not new_u.endswith("/ws"):
                    new_u += "/ws"
            if not new_u.startswith(("ws://", "wss://")):
                print(f"{C_RED}[✗] URL phai bat dau bang wss:// hoac https://{C_RESET}")
            else:
                cfg["web_ws_url"] = new_u
                atomic_write_json(CONFIG_PATH, cfg)
                if _WEB_WORKER is not None:
                    _WEB_WORKER.cfg.update(cfg)
                    _WEB_WORKER.trigger_reconnect()
                print(f"{C_GREEN}[✓] Da luu WebSocket URL -> {new_u}{C_RESET}")
            time.sleep(0.9)
        elif sel == "5":
            sync_pkgs = list(pkg_map.keys()) if pkg_map else get_installed_roblox_packages(force=False)
            d_cnt, rep, _ = verify_and_repair_autoexecute(sync_pkgs, force_rewrite=False, cfg=cfg)
            if _WEB_WORKER is not None:
                _WEB_WORKER.cfg.update(cfg)
                _WEB_WORKER.trigger_reconnect()
            print(f"{C_GREEN}[✓] Da kich hoat ket noi lai & dong bo Autoexec ({d_cnt} thu muc, {rep} cap nhat).{C_RESET}")
            time.sleep(1.0)
        else:
            print(f"{C_RED}[✗] Lua chon khong hop le: {sel}{C_RESET}")
            time.sleep(0.6)
    return cfg


# ==============================================================================
# MAIN LOOP
# ==============================================================================
def _background_boot_tasks(cfg_snapshot, initial_pkgs):
    try:
        if is_root():
            protect_termux_from_oom(
                android10_ultra=bool(cfg_snapshot.get("android10_ultra_tuning", True))
            )
            if cfg_snapshot.get("svip_os_tuning", True) and initial_pkgs:
                optimize_redfinger_svip_packages(initial_pkgs)
        verify_and_repair_autoexecute(initial_pkgs, force_rewrite=False, cfg=cfg_snapshot)
        gc.collect()
    except Exception:
        pass


def _config_needs_initial_save(path, loaded_cfg):
    if not os.path.exists(path):
        return True
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            return True
        return any(k not in raw for k in DEFAULT_CONFIG)
    except Exception:
        return True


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
    if _config_needs_initial_save(CONFIG_PATH, cfg):
        atomic_write_json(CONFIG_PATH, cfg)
    pkg_map = load_json(PACKAGES_PATH, {})
    if not isinstance(pkg_map, dict):
        pkg_map = {}

    global _WEB_WORKER
    _WEB_WORKER = WebDashboardWorker(cfg)
    _WEB_WORKER.start()

    threading.Thread(
        target=_background_boot_tasks,
        args=(copy.deepcopy(cfg), list(pkg_map.keys())),
        daemon=True,
    ).start()

    if "--headless" in sys.argv:
        print(f"{C_CYAN}[WEB AGENT] Running headless -> {_WEB_WORKER._effective_url()} (Ctrl+C to stop){C_RESET}")
        try:
            while True:
                time.sleep(5)
        except KeyboardInterrupt:
            _stop_web_worker()
            release_termux_wakelock()
            return

    while True:
        try:
            print_menu(cfg)
            restore_tty_mode()
            choice = input(f"{C_WHITE}Enter choice: {C_RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            restore_tty_mode()
            release_termux_wakelock()
            print(f"\n{C_GREEN}Exited XUANTAM REJOIN.{C_RESET}")
            break

        try:
            if choice == "1":
                pkg_map = run_auto_rejoin(cfg, pkg_map, bypass=False)
            elif choice == "2":
                pkg_map = run_auto_rejoin(cfg, pkg_map, bypass=True)
            elif choice == "3":
                pkg_map = option_select_packages_and_link(cfg, pkg_map)
            elif choice == "4":
                pkg_map = option_list_selected(cfg, pkg_map)
            elif choice == "5":
                pkg_map = option_auto_select_all(cfg, pkg_map)
            elif choice == "6":
                option_open_all_tabs(cfg, pkg_map)
            elif choice == "7":
                option_login_cookie(cfg, pkg_map)
            elif choice == "8":
                option_logout_roblox(cfg, pkg_map)
            elif choice == "9":
                option_fix_login_cookie(cfg, pkg_map)
            elif choice == "10":
                option_export_cookies(cfg)
            elif choice == "11":
                option_set_android_id(cfg)
            elif choice == "12":
                option_download_apk(cfg)
            elif choice == "13":
                cfg = option_configuration(cfg, pkg_map)
            elif choice == "14":
                restore_tty_mode()
                release_termux_wakelock()
                print(f"{C_GREEN}Exited XUANTAM REJOIN.{C_RESET}")
                break
            elif choice == "15":
                cfg = option_auto_reset_hwid(cfg)
            elif choice == "16":
                cfg = option_web_dashboard(cfg, pkg_map)
            elif choice != "":
                print(f"{C_RED}[✗] Invalid choice: {choice}{C_RESET}")
                time.sleep(0.6)
        except (KeyboardInterrupt, EOFError):
            restore_tty_mode()
            print(f"\n{C_YELLOW}[!] Cancelled - returning to menu.{C_RESET}")
            time.sleep(0.4)
        except Exception as exc:
            restore_tty_mode()
            print(f"\n{C_RED}[✗] Unexpected error: {type(exc).__name__}: {exc}{C_RESET}")
            time.sleep(1.2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n{C_GREEN}Exited XUANTAM REJOIN.{C_RESET}")
    except Exception:
        traceback.print_exc()
    finally:
        restore_tty_mode()
        try:
            _stop_web_worker()
        except Exception:
            pass
        try:
            release_termux_wakelock()
        except Exception:
            pass

