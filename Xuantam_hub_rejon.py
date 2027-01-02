#!/usr/bin/env python3
"""
================================================================================
  XUANTAM REJOIN v5.5 - Ultra-Low Footprint PS99 Auto-Rejoin Engine & TUI
  Platform   : Android / Cloud Phone (Termux + Root) | Linux CLI compatible
  Default    : Pet Simulator 99 (Place ID: 8737899170, Universe ID: 3317771874)
  Telemetry  : 100% Local File Bridge + Optional Discord Alerts
  Upgrades v5.0:
    1. Independent 10-state PS99 State Machine per tab + confirm_strikes debounce.
    2. Full Roblox/PS99 error classification (277/279/260/272/769/772/773/278/
       267/268/273/264/524/529/403/Auth/Logout/Ban/Captcha) + Universe-aware
       sub-place transition guard (World <-> Event World / Trading Plaza).
    3. Staggered Rejoin Queue (max_concurrent_launches=1), per-tab launch mutex,
       min_free_ram_mb RAM-aware stagger, exponential backoff + jitter,
       stable_uptime_reset_seconds, and Global Network/529 Circuit Breaker.
    4. Ultra-Low Footprint: 5-tier short-circuit evaluation, O(tabs) direct PID
       check, persistent reusable shell with hard timeouts & reaping, stat-gated
       bridge & incremental log tailer, bounded ring buffers, adaptive sleep,
       atomic fsync+replace writes, rotating file logs, and daemon heartbeat.
    5. Decoupled responsive Dark-Slate ANSI TUI (Termux 44-col cards + wide PC
       table, non-blocking hotkeys, dirty+hash dedup) & true zero-render
       --headless / --quiet mode.
    6. Removed legacy leaderboard HUD (xuantam_leaderboard_hud.lua) + auto-cleanup
       from Autoexecute dirs & fixed connection lifecycle leaks in Lua suite.
    7. 100% backward-compatible with all 34 v4.4 config keys, packages.json,
       Noka/Delta detection, QT+VNG VIP share links, cookies, and Option 15.
================================================================================
"""

from __future__ import annotations

import argparse
import base64
import collections
import dataclasses
import enum
import glob
import json
import logging
import logging.handlers
import math
import os
import random
import re
import select
import shutil
import signal
import socket
import sqlite3
import stat
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import urllib.error
import urllib.request
import uuid
import zipfile
from urllib.parse import parse_qs, urlparse

try:
    import fcntl
except ImportError:
    fcntl = None  # type: ignore[assignment]

try:
    import ssl as _ssl_mod  # noqa: F401
    HAS_WORKING_SSL = True
except ImportError:
    HAS_WORKING_SSL = False

try:
    import termios
    import tty
except ImportError:
    termios = None
    tty = None

# ==============================================================================
# CONSTANTS, VERSION & PRE-COMPILED REGEXES
# ==============================================================================
APP_TITLE = "XUANTAM"
APP_VERSION = "5.5"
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
LOGS_DIR = os.path.join(BASE_DIR, "logs")
TOOL_LOG_PATH = os.path.join(LOGS_DIR, "xuantam_rejoin.log")
TOOL_HEARTBEAT_PATH = os.path.join(BASE_DIR, "tool_heartbeat.json")

# Pre-compiled regexes (compiled once at import time -> O(1) reuse per tick)
_RE_USER_ID = re.compile(r'(?:UserId|userId|user_id)["\'>:=\s]+(\d{5,15})')
_RE_USERNAME = re.compile(r'(?:Username|username|user_name)["\'>:=\s]+([A-Za-z0-9_]{3,20})')
_RE_PLACE_GAME = re.compile(r"/games/(\d+)")
_RE_PLACE_ID = re.compile(r"placeId=(\d+)", re.IGNORECASE)
_RE_LINK_CODE = re.compile(r"(?:privateServerLinkCode|linkCode)=([A-Za-z0-9_-]+)", re.IGNORECASE)
_RE_SHARE_CODE = re.compile(r"[?&]code=([A-Za-z0-9_-]+)")
_RE_SHARE_VALID = re.compile(r"^[A-Za-z0-9_-]+$")
_RE_ANDROID_ID_ATTR = re.compile(r'name="android_id"[^>]*value="([0-9a-fA-F]{8,32})"')
_RE_ANDROID_ID_LOOSE = re.compile(r"android_id[^0-9a-fA-F]{1,24}([0-9a-fA-F]{16})")
_RE_PKG_TAG = re.compile(r"<package\b([^>]+)>")
_RE_PKG_NAME_ATTR = re.compile(r'\bname="([^"]+)"')
_RE_PKG_CODEPATH_ATTR = re.compile(r'\bcodePath="([^"]+)"')
_RE_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_RE_DISCORD_MSG_URL = re.compile(
    r"(?:discord(?:app)?\.com)/channels/(@me|\d{15,22})/(\d{15,22})/(\d{15,22})",
    re.IGNORECASE,
)
_RE_LOG_ERR_CODE = re.compile(
    r"(?:Error\s*Code\s*[:=]\s*|ErrorPrompt[^\n]{0,60}?(?:Code|M[ãa]\s*[Ll][ỗo]i)?\s*[:=(]\s*"
    r"|M[ãa]\s*[Ll][ỗo]i\s*[:=]\s*"
    r"|disconnect(?:ed)?(?:\s+from\s+game|\s+with)?\s+(?:error\s+)?code\s*[:=]?\s*"
    r"|Kick(?:ed)?(?:\s+from\s+experience|\s+with\s+code)?\s*[:(]\s*)"
    r"(260|264|267|268|272|273|277|278|279|403|524|529|769|772|773)\b"
    r"|\bID\s*=\s*(17)\b",
    re.IGNORECASE,
)
_RE_LOG_AUTH = re.compile(
    r"(?:account\s+(?:has\s+been\s+)?(?:banned|deleted|terminated|moderated|suspended|locked)"
    r"|you\s+have\s+been\s+(?:logged\s+out|banned|terminated)"
    r"|(?:account|user)\s+(?:has\s+been\s+)?logged\s+out"
    r"|invalid\s+(?:credentials|auth(?:entication)?\s*token|roblosecurity|account\s+cookie)"
    r"|(?:account|user|login|roblox)\s+auth(?:entication)?\s+failed"
    r"|authentication\s+failed[^\n]{0,40}log\s*in"
    r"|captcha\s+(?:challenge|required)\s+(?:to\s+)?(?:continue|log\s*in|verify))",
    re.IGNORECASE,
)
_RE_LOG_TELEPORT = re.compile(
    r"(?:TeleportService|StartTeleport|Teleporting\s+to\s+place(?:\s+(\d+))?"
    r"|(?:!\s*)?Joining\s+game\s+['\"]?[0-9a-f-]+['\"]?\s+place\s+(\d+)|!\s*Joining\s+game|placeid[:=](\d+))",
    re.IGNORECASE,
)
_RE_LOG_PLACE_UNIVERSE = re.compile(
    r"(?:placeid|place_id)\s*[:=]\s*(\d+)|universeid\s*[:=]\s*(\d+)",
    re.IGNORECASE,
)
_RE_LOG_HOME_EJECT = re.compile(
    r"(?:MainActivity|HomeActivity|LandingActivity|LoginActivity|LuaApp|AppShell|Return\s+to\s+Home)",
    re.IGNORECASE,
)
_RE_DUMPSYS_FOCUS = re.compile(
    r"(?:mCurrentFocus|mFocusedApp|topResumedActivity|mResumedActivity)[^\n]*?([A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+)/([A-Za-z0-9_.$]+)"
)
_RE_HOME_ACTIVITY_HINT = re.compile(
    r"(?:launcher|home|nexus|trebuchet|quickstep|redfinger|ugphone|ldcloud)",
    re.IGNORECASE,
)
_RE_ROBLOX_APP_HOME = re.compile(
    r"(?:LoginActivity|MainActivity|AppShell|SplashActivity|WebViewActivity|ProtocolLaunch)",
    re.IGNORECASE,
)
_RE_ROBLOX_GAME_ACTIVITY = re.compile(r"(?:ActivityNativeMain|GameActivity)", re.IGNORECASE)
_RE_HTTP_ERR_CODE = re.compile(r"\b(403|524|529|260|264|267|268|272|273|277|278|279|769|772|773)\b")

# Original 34 keys preserved 100% + additive v5.0 keys with safe defaults
LEGACY_DEFAULT_CONFIG: dict[str, object] = {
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
    "loop_interval_sec": 5,
    "sync_interval_sec": 15,
    "autoexec_audit_sec": 12,
    "auto_sync_packages": True,
    "ram_pause_threshold": 90.0,
    "ram_kill_threshold": 96.0,
    "heartbeat_timeout_sec": 105,
    "auto_deploy_lua": True,
    "mask_usernames": True,
    "auto_reset_hwid": False,
    "discord_token": "",
    "discord_hwid_url": DEFAULT_DISCORD_HWID_URL,
    "hwid_reset_cooldown_sec": 60,
    "blocked_accounts": [],
    "used_cookies": [],
}

ADDITIVE_DEFAULT_CONFIG: dict[str, object] = {
    # Queue & Timers
    "max_concurrent_launches": 1,
    "launch_stagger_seconds": 35,
    "post_launch_grace_period": 130,
    "loading_timeout_sec": 180,
    "teleport_timeout_sec": 75,
    "confirm_strikes": 3,
    "strike_debounce_sec": 10,
    "base_backoff_sec": 20,
    "max_backoff_sec": 600,
    "backoff_jitter_ratio": 0.2,
    "stable_uptime_reset_seconds": 420,
    "max_consecutive_failures": 6,
    # Error-specific cooldowns & policies
    "cooldown_267_sec": 45,
    "cooldown_268_sec": 180,
    "cooldown_273_264_sec": 300,
    "cooldown_524_sec": 180,
    "fallback_public_on_524": False,
    "ps99_universe_id": PS99_UNIVERSE_ID,
    # RAM & Circuit Breaker
    "min_free_ram_mb": 450,
    "ram_stagger_multiplier": 1.8,
    "circuit_breaker_ratio": 0.5,
    "circuit_breaker_window_sec": 60,
    "circuit_breaker_probe_sec": 20,
    # Ultra-Low Footprint / Adaptive Polling
    "idle_loop_interval_sec": 8,
    "active_loop_interval_sec": 3,
    "enable_native_log_tail": True,
    "enable_dumpsys_verify": True,
    "nice_priority": 0,
    "tool_heartbeat_enabled": True,
    # Optional Companion Farm Heartbeat
    "farm_heartbeat_enabled": False,
    "farm_heartbeat_filename": "farm_heartbeat.json",
    "farm_heartbeat_timeout_sec": 150,
    # UI & Logging
    "ui_enabled": True,
    "ui_refresh_seconds": 3,
    "log_level": "INFO",
    "log_max_bytes": 2097152,
    "log_backup_count": 3,
    # Smart Discord Webhook & Machine Identity
    "discord_webhook_url": "",
    "discord_report_interval_sec": 3600,
    "machine_name": "",
    # v5.1 Sequential Boot, Not-In-Game Recovery, 3-Layer Freeze & Smart RAM Rotation
    "sequential_boot_wait_ready": True,
    "post_ready_settle_sec": 15,
    "sequential_boot_max_wait_sec": 160,
    "deeplink_retry_after_sec": 45,
    "not_in_game_timeout_sec": 115,
    "freeze_dgt_timeout_sec": 120,
    "proc_freeze_timeout_sec": 90,
    "ram_rotate_enabled": True,
    "ram_rotate_free_mb": 550,
    "ram_tab_max_rss_mb": 0,
    "ram_rotate_cooldown_sec": 600,
    "ram_rotate_min_uptime_sec": 900,
    "ram_rotate_sustain_sec": 30,
    "force_kill_min": 0,
    # v5.2 Configurable Headless Idle FPS & Safe Android OS Auto-Tune
    "headless_idle_fps": 5,
    "auto_tune_android_os": True,
    # v5.3 Config schema migration marker
    "config_schema_ver": 53,
    # v5.4 Pre-Boot FFlags, Soft RAM Trim, Disk Junk Cleanup & Fast Attach Deeplink
    "auto_deploy_client_fflags": True,
    "ram_soft_trim_enabled": True,
    "ram_soft_trim_wait_sec": 20,
    "ram_soft_trim_cooldown_sec": 180,
    "auto_clean_logs_crashpad": True,
    "attach_deeplink_retry_sec": 10,
    # v5.5 Android Package Unthrottle, HTTP Cache Cap & Zero-Gems Stall Guard
    "auto_unthrottle_packages": True,
    "http_cache_max_mb": 180,
    "gems_stall_timeout_min": 0,
    "gems_stall_action": "rejoin",
}

DEFAULT_CONFIG: dict[str, object] = {**LEGACY_DEFAULT_CONFIG, **ADDITIVE_DEFAULT_CONFIG}

# Dark Slate ANSI Palette (high contrast, eye-friendly on Termux & desktop)
C_RESET = "\033[0m"
C_BOLD = "\033[1m"
C_DIM = "\033[2m"
C_CYAN = "\033[96m"
C_BLUE = "\033[94m"
C_GREEN = "\033[92m"
C_YELLOW = "\033[93m"
C_RED = "\033[91m"
C_WHITE = "\033[97m"
C_PURPLE = "\033[95m"
C_SLATE = "\033[38;5;245m"
C_TEAL = "\033[38;5;44m"
C_AMBER = "\033[38;5;214m"
C_ROSE = "\033[38;5;203m"
C_MINT = "\033[38;5;78m"
C_SKY = "\033[38;5;75m"

ASCII_BANNER = f"""{C_BOLD}{C_SKY}
 ██╗  ██╗██╗   ██╗ █████╗ ███╗   ██╗████████╗ █████╗ ███╗   ███╗
 ╚██╗██╔╝██║   ██║██╔══██╗████╗  ██║╚══██╔══╝██╔══██╗████╗ ████║
  ╚███╔╝ ██║   ██║███████║██╔██╗ ██║   ██║   ███████║██╔████╔██║
  ██╔██╗ ██║   ██║██╔══██║██║╚██╗██║   ██║   ██╔══██║██║╚██╔╝██║
 ██╔╝ ██╗╚██████╔╝██║  ██║██║ ╚████║   ██║   ██║  ██║██║ ╚═╝ ██║
 ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝   ╚═╝  ╚═╝╚═╝     ╚═╝{C_RESET}"""

# ==============================================================================
# EMBEDDED LUA AUTOEXECUTE SUITE (OPTIMIZED & ZERO-LEAK v5.4)
# ==============================================================================
_LUA_HEADLESS_RAM_TEMPLATE = r"""--!optimize 2
-- Managed by XUANTAM REJOIN v5.4: MaxOpt Multi-Tab Headless (Zero-Leak + __IDLE_FPS_CAP__ FPS Idle)
local HEADLESS_CFG_SIG = "__HEADLESS_CFG_SIG__"
local gEnv = (type(getgenv) == "function" and getgenv()) or nil
if gEnv and gEnv.__XUANTAM_HEADLESS_SIG == HEADLESS_CFG_SIG and gEnv.__XUANTAM_HEADLESS_ACTIVE then return end

local function disconnectHeadlessConns(g)
    if not g then return end
    for _, k in ipairs({
        "__XUANTAM_HEADLESS_CONN",
        "__XUANTAM_HEADLESS_IDLED_CONN",
        "__XUANTAM_HEADLESS_PG_CONN",
        "__XUANTAM_HEADLESS_REP_CONN",
        "__XUANTAM_HEADLESS_FX_NET_CONN",
    }) do
        local c = g[k]
        if c then pcall(function() c:Disconnect() end) end
        g[k] = nil
    end
    for _, k in ipairs({
        "__XUANTAM_HEADLESS_EXTRA_CONNS",
        "__XUANTAM_HEADLESS_PLAYER_CONNS",
        "__XUANTAM_HEADLESS_ANIM_CONNS",
        "__XUANTAM_HEADLESS_FX_STUBS",
    }) do
        local t = g[k]
        if type(t) == "table" then
            for _, c in pairs(t) do
                pcall(function() c:Disconnect() end)
            end
        end
        g[k] = nil
    end
end

local HEADLESS_RUN_ID = 0
if gEnv then
    disconnectHeadlessConns(gEnv)
    gEnv.__XUANTAM_DISABLED_RCONNS = {}
    gEnv.__XUANTAM_HEADLESS_RAM = true
    gEnv.__XUANTAM_HEADLESS_ACTIVE = true
    gEnv.__XUANTAM_HEADLESS_SIG = HEADLESS_CFG_SIG
    gEnv.__XUANTAM_HEADLESS_RUN = (tonumber(gEnv.__XUANTAM_HEADLESS_RUN) or 0) + 1
    HEADLESS_RUN_ID = gEnv.__XUANTAM_HEADLESS_RUN

    gEnv.XuantamOptiStop = function(restoreFps)
        local g = getgenv()
        g.__XUANTAM_HEADLESS_ACTIVE = false
        g.__XUANTAM_HEADLESS_DONE = false
        g.__XUANTAM_HEADLESS_SIG = nil
        g.__XUANTAM_HEADLESS_RUN = (tonumber(g.__XUANTAM_HEADLESS_RUN) or 0) + 1
        disconnectHeadlessConns(g)
        if type(g.__XUANTAM_DISABLED_SCRIPTS) == "table" then
            for _, s in ipairs(g.__XUANTAM_DISABLED_SCRIPTS) do
                pcall(function() if s and s.Parent then s.Disabled = false end end)
            end
            g.__XUANTAM_DISABLED_SCRIPTS = {}
        end
        g.__XUANTAM_MUTED_WORLDFX = {}
        if type(g.__XUANTAM_DISABLED_GUIS) == "table" then
            for sg in pairs(g.__XUANTAM_DISABLED_GUIS) do
                pcall(function() if sg and sg.Parent then sg.Enabled = true end end)
            end
            g.__XUANTAM_DISABLED_GUIS = {}
        end
        if type(g.__XUANTAM_DISABLED_CGUIS) == "table" then
            for cg in pairs(g.__XUANTAM_DISABLED_CGUIS) do
                pcall(function() if cg and cg.Parent then cg.Enabled = true end end)
            end
            g.__XUANTAM_DISABLED_CGUIS = {}
        end
        if type(g.__XUANTAM_HIDDEN_RGUI_FRAMES) == "table" then
            for rf in pairs(g.__XUANTAM_HIDDEN_RGUI_FRAMES) do
                pcall(function() if rf and rf.Parent then rf.Visible = true end end)
            end
            g.__XUANTAM_HIDDEN_RGUI_FRAMES = {}
        end
        if g.__XUANTAM_ORIG_CAM_TYPE ~= nil then
            pcall(function()
                local cam = game:GetService("Workspace").CurrentCamera
                if cam then cam.CameraType = g.__XUANTAM_ORIG_CAM_TYPE end
            end)
            g.__XUANTAM_ORIG_CAM_TYPE = nil
        end
        pcall(function() game:GetService("RunService"):Set3dRenderingEnabled(true) end)
        pcall(function()
            local pl = game:GetService("Players").LocalPlayer
            local pg = pl and pl:FindFirstChildOfClass("PlayerGui")
            local bd = pg and pg:FindFirstChild("XuantamNo3dBackdrop")
            if bd then bd:Destroy() end
        end)
        pcall(function()
            local gs = game:GetService("GuiService")
            gs.TouchControlsEnabled = true
            gs.AutoSelectGuiEnabled = true
            pcall(function() gs.GuiNavigationEnabled = true end)
        end)
        pcall(function() game:GetService("Chat").BubbleChatEnabled = true end)
        pcall(function()
            local ss = game:GetService("SoundService")
            pcall(function() ss.DefaultListenerLocation = Enum.ListenerLocation.Default end)
            pcall(function() ss.DopplerScale = 1 end)
            pcall(function() ss.RolloffScale = 1 end)
        end)
        pcall(function()
            local stg = game:GetService("StarterGui")
            pcall(function() stg:SetCoreGuiEnabled(Enum.CoreGuiType.All, true) end)
            pcall(function() stg:SetCore("BadgesNotificationsActive", true) end)
            pcall(function() stg:SetCore("PointsNotificationsActive", true) end)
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
    if not gEnv then return true end
    return gEnv.__XUANTAM_HEADLESS_ACTIVE == true and gEnv.__XUANTAM_HEADLESS_RUN == HEADLESS_RUN_ID
end

-- Cache core services & functions once
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")
local Workspace = game:GetService("Workspace")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SoundService = game:GetService("SoundService")
local StarterGui = game:GetService("StarterGui")
local GuiService = game:GetService("GuiService")
local Stats = game:GetService("Stats")
local VirtualUser = game:GetService("VirtualUser")
local CoreGuiSvc = nil
pcall(function() CoreGuiSvc = game:GetService("CoreGui") end)
local taskWait = task.wait
local taskSpawn = task.spawn
local taskDelay = task.delay
local taskDefer = task.defer
local osClock = os.clock
local stringLower = string.lower

local DISABLE_3D_RENDER = true
local TARGET_FPS_CAP = __TARGET_FPS_CAP__
local IDLE_FPS_CAP = __IDLE_FPS_CAP__
local GOVERNOR_BOOT_CLOCK = osClock()
local fpsBoostUntil = GOVERNOR_BOOT_CLOCK + 140

local function currentFpsCap()
    local nowC = osClock()
    if IDLE_FPS_CAP >= TARGET_FPS_CAP or nowC < fpsBoostUntil or (nowC - GOVERNOR_BOOT_CLOCK) < 90 then
        return TARGET_FPS_CAP
    end
    local okWait, holdBoot = pcall(function()
        local lib = ReplicatedStorage:FindFirstChild("Library")
        if lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables"))) then
            local pl = Players.LocalPlayer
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

-- Safe Android FastFlags only (FFlag/DFFlag/FInt/DFInt strictly; avoids swapchain/surface resize crashes)
local FAST_FLAGS = {
    {"DFFlagDebugPauseVoxelizer", "DebugPauseVoxelizer", "true"},
    {"DFIntTextureCompositorActiveJobs", "TextureCompositorActiveJobs", "1"},
    {"DFIntPerformanceControlTextureQualityBestUtility", "PerformanceControlTextureQualityBestUtility", "-1"},
    {"DFIntCSGLevelOfDetailSwitchingDistance", "CSGLevelOfDetailSwitchingDistance", "0"},
    {"FFlagDebugSkyGray", "DebugSkyGray", "true"},
    {"DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1"},
    {"FIntFRMMinGrassDistance", "FRMMinGrassDistance", "0"},
    {"FIntFRMMaxGrassDistance", "FRMMaxGrassDistance", "0"},
    {"FIntTaskSchedulerAutoThreadLimit", "TaskSchedulerAutoThreadLimit", "2"},
    {"DFIntTaskSchedulerTargetFps", "TaskSchedulerTargetFps", tostring(math.max(8, tonumber(TARGET_FPS_CAP) or 10))},
    {"FIntTaskSchedulerThreadMin", "TaskSchedulerThreadMin", "1"},
    {"DFIntDebugDynamicRenderKiloPixels", "DebugDynamicRenderKiloPixels", "16"},
    {"DFIntMaxFrameBufferSize", "MaxFrameBufferSize", "1"},
    {"FIntRenderLocalLightUpdatesMax", "RenderLocalLightUpdatesMax", "0"},
    {"FIntRenderLocalLightUpdatesMin", "RenderLocalLightUpdatesMin", "0"},
    {"DFIntHttpCacheCleanMinFilesRequired", "HttpCacheCleanMinFilesRequired", "1"},
    {"DFIntHttpCacheCleanMaxFilesToKeep", "HttpCacheCleanMaxFilesToKeep", "1"},
    {"DFIntHttpCacheCleanScheduleAfterMs", "HttpCacheCleanScheduleAfterMs", "20000"},
    {"DFIntHttpCacheCleanCheckAfterKB", "HttpCacheCleanCheckAfterKB", "16384"},
    {"DFIntHttpCacheEntryUseMmapSizeThresholdBytes", "HttpCacheEntryUseMmapSizeThresholdBytes", "262144"},
    {"FIntTaskSchedulerMaxTempArenaSizeBytes", "TaskSchedulerMaxTempArenaSizeBytes", "131072"},
    {"FIntCoreGlyphAtlasSize", "CoreGlyphAtlasSize", "512"},
    {"DFIntFontSubsystemEvictionMaxFrameDeltaMs", "FontSubsystemEvictionMaxFrameDeltaMs", "1000"},
    {"DFIntFontSubsystemEvictionThresholdMs", "FontSubsystemEvictionThresholdMs", "10000"},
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
    {"FIntGraphicsVulkanARMVaryingBufferMb", "GraphicsVulkanARMVaryingBufferMb", "32"},
    {"FFlagVulkanCompressedTextureAliasing", "VulkanCompressedTextureAliasing", "true"},
    {"FFlagGpuGeometryManagerSizeBucketing", "GpuGeometryManagerSizeBucketing", "true"},
    {"FFlagRenderAllocateShadowMapResourcesOnDemand2", "RenderAllocateShadowMapResourcesOnDemand2", "true"},
    {"FIntRenderShadowMapDepthCacheMemLimit", "RenderShadowMapDepthCacheMemLimit", "524288"},
    {"FIntLuauGcGoal", "LuauGcGoal", "105"},
    {"FIntLuauGcGoalCore", "LuauGcGoalCore", "105"},
    {"FIntLuauGcGoalNormal", "LuauGcGoalNormal", "105"},
    {"FIntLuauGcGoalStartup", "LuauGcGoalStartup", "130"},
    {"FIntLuauGcStartupWorkingSetMb", "LuauGcStartupWorkingSetMb", "24"},
    {"DFIntLuauGcStepMul", "LuauGcStepMul", "300"},
    {"DFIntLuauGcStepSizeKb", "LuauGcStepSizeKb", "16"},
    {"FIntDefaultMeshCacheSizeMB", "DefaultMeshCacheSizeMB", "2"},
    {"DFIntNetworkStreamingGCMaxMicroSecondLimit", "NetworkStreamingGCMaxMicroSecondLimit", "8000"},
    {"DFIntNetworkStreamingGCUrgentMaxMicroSecondLimit", "NetworkStreamingGCUrgentMaxMicroSecondLimit", "12000"},
    {"DFIntNetworkStreamingGCMaxMicroSecondLimitPartsModels", "NetworkStreamingGCMaxMicroSecondLimitPartsModels", "12000"},
    {"DFIntNetworkStreamingGCUrgentMaxMicroSecondLimitPartsModels", "NetworkStreamingGCUrgentMaxMicroSecondLimitPartsModels", "20000"},
    {"DFIntStreamJobNOUVolumeCap", "StreamJobNOUVolumeCap", "1000"},
    {"DFIntMaxClientSimulationRadius", "MaxClientSimulationRadius", "120"},
    {"FFlagAdServiceEnabled", "AdServiceEnabled", "false"},
    {"FFlagAnimationClipMemCacheEnabled", "AnimationClipMemCacheEnabled", "false"},
    {"DFIntAnimationLodThrottleMaxFramesToSkip", "AnimationLodThrottleMaxFramesToSkip", "60"},
    {"DFIntAnimationParallelTimeBudgetUs", "AnimationParallelTimeBudgetUs", "250"},
    {"DFIntAnimationLodCleanupIntervalSeconds", "AnimationLodCleanupIntervalSeconds", "5"},
    {"FFlagRenderNoLowFrmBloom", "RenderNoLowFrmBloom", "true"},
    {"FFlagRenderReleaseDeviceCacheOnGarbageCollect", "RenderReleaseDeviceCacheOnGarbageCollect", "true"},
    {"DFIntUITextureHighMaxTotalTextureMemoryMB", "UITextureHighMaxTotalTextureMemoryMB", "8"},
    {"DFIntUITextureLowMaxTotalTextureMemoryMB", "UITextureLowMaxTotalTextureMemoryMB", "4"},
    {"DFIntUITextureHighMaxFrameJobCount", "UITextureHighMaxFrameJobCount", "2"},
    {"DFIntUITextureLowMaxFrameJobCount", "UITextureLowMaxFrameJobCount", "1"},
    {"DFIntUITextureMediumMaxSingleTextureMemoryMB", "UITextureMediumMaxSingleTextureMemoryMB", "2"},
    {"DFIntDynamicTextureManagerPrepareBudgetMicroSeconds", "DynamicTextureManagerPrepareBudgetMicroSeconds", "250"},
    {"DFIntSseClientMaxFrameBufferKB", "SseClientMaxFrameBufferKB", "64"},
    {"DFIntRenderTextureTargetPercentUsageOfRam", "RenderTextureTargetPercentUsageOfRam", "8"},
    {"DFIntRenderTextureMipBias", "RenderTextureMipBias", "4"},
    {"FFlagRenderParticlesCapNonVisibleEmission", "RenderParticlesCapNonVisibleEmission", "true"},
    {"FFlagRenderParticlesNonVisibleSimBudget", "RenderParticlesNonVisibleSimBudget", "true"},
    {"DFIntRenderParticlesNonVisibleSimBudgetMicros", "RenderParticlesNonVisibleSimBudgetMicros", "50"},
    {"DFIntMaxAudibleSoundChannels", "MaxAudibleSoundChannels", "2"},
    {"DFIntMaxLoadableAudioChannelCount", "MaxLoadableAudioChannelCount", "2"},
    {"FIntDefaultAudioDecodeBufferSizeMs", "DefaultAudioDecodeBufferSizeMs", "100"},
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
        local ok = pcall(setfflag, item[2], item[3])
        if not ok then
            pcall(setfflag, item[1], item[3])
        end
    end
end

local function reapplyDynamicFastFlags()
    if not setfflag then return end
    for _, item in ipairs(FAST_FLAGS) do
        if item[1]:sub(1, 1) == "D" then
            local ok = pcall(setfflag, item[2], item[3])
            if not ok then
                pcall(setfflag, item[1], item[3])
            end
        end
    end
end

local function enforceFpsGovernor()
    local capNow = currentFpsCap()
    local rawCap = (gEnv and gEnv.__XUANTAM_ORIG_SETFPSCAP) or setfpscap
    if gEnv and type(rawCap) == "function" then
        gEnv.__XUANTAM_ORIG_SETFPSCAP = rawCap
        gEnv.__XUANTAM_FPS_CAP = capNow
        if not gEnv.__XUANTAM_FPS_WRAPPED or gEnv.setfpscap ~= gEnv.__XUANTAM_FPS_WRAPPER then
            local wrapper = function(n)
                local cap = tonumber(gEnv.__XUANTAM_FPS_CAP) or 0
                local v = tonumber(n) or cap
                if gEnv.__XUANTAM_HEADLESS_ACTIVE and cap > 0 and (v <= 0 or v > cap) then
                    v = cap
                end
                return rawCap(v)
            end
            local fnWrap = wrapper
            if newcclosure then
                local okW, cw = pcall(newcclosure, wrapper)
                if okW and type(cw) == "function" then fnWrap = cw end
            end
            gEnv.__XUANTAM_FPS_WRAPPER = fnWrap
            gEnv.__XUANTAM_FPS_WRAPPED = true
            pcall(function() gEnv.setfpscap = fnWrap end)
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
            RunService:Set3dRenderingEnabled(not DISABLE_3D_RENDER)
        end)
    end
    pcall(function()
        if sethiddenproperty then
            pcall(sethiddenproperty, Lighting, "Technology", Enum.Technology.Compatibility)
            pcall(sethiddenproperty, Lighting, "PrioritizeLightingQuality", false)
            pcall(sethiddenproperty, Workspace, "PhysicsSteppingMethod", Enum.PhysicsSteppingMethod.Adaptive)
            pcall(sethiddenproperty, Workspace, "InterpolationThrottling", Enum.InterpolationThrottlingMode.Enabled)
            pcall(sethiddenproperty, Workspace, "MeshPartHeadsAndAccessories", Enum.MeshPartHeadsAndAccessories.Disabled)
            pcall(sethiddenproperty, Workspace, "ClientAnimatorThrottling", Enum.ClientAnimatorThrottlingMode.Enabled)
            pcall(sethiddenproperty, Workspace, "Retargeting", Enum.AnimatorRetargetingMode.Disabled)
            pcall(sethiddenproperty, Workspace, "FluidForces", Enum.FluidForces.Default)
            pcall(sethiddenproperty, Workspace, "RenderingCacheOptimizations", Enum.RenderingCacheOptimizationMode.Enabled)
            pcall(sethiddenproperty, Workspace, "PlayerCharacterDestroyBehavior", Enum.PlayerCharacterDestroyBehavior.Enabled)
        end
        Lighting.GlobalShadows = false
        Lighting.FogEnd = 9e9
        Lighting.Brightness = 0
        pcall(function() Lighting.ShadowSoftness = 0 end)
        pcall(function() Lighting.EnvironmentDiffuseScale = 0; Lighting.EnvironmentSpecularScale = 0 end)
        pcall(function() Workspace.GlobalWind = Vector3.zero end)
        pcall(function() Workspace.AirDensity = 0 end)
        if Workspace.StreamingEnabled then
            pcall(function() Workspace.StreamingMinRadius = 64; Workspace.StreamingTargetRadius = 128 end)
        end
    end)
    pcall(function()
        StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.All, false)
        pcall(function() StarterGui:SetCore("BadgesNotificationsActive", false) end)
        pcall(function() StarterGui:SetCore("PointsNotificationsActive", false) end)
        pcall(function() StarterGui:SetCore("ChatActive", false) end)
    end)
    pcall(function()
        local tcs = game:GetService("TextChatService")
        if tcs then
            local cwc = tcs:FindFirstChildOfClass("ChatWindowConfiguration")
            if cwc then cwc.Enabled = false end
            local cic = tcs:FindFirstChildOfClass("ChatInputBarConfiguration")
            if cic then cic.Enabled = false end
            local bcc = tcs:FindFirstChildOfClass("BubbleChatConfiguration")
            if bcc then bcc.Enabled = false end
        end
    end)
    pcall(function()
        if GuiService then
            GuiService.AutoSelectGuiEnabled = false
            pcall(function() GuiService.GuiNavigationEnabled = false end)
            GuiService.TouchControlsEnabled = not DISABLE_3D_RENDER
        end
    end)
    pcall(function()
        local chatSvc = game:GetService("Chat")
        if chatSvc then chatSvc.BubbleChatEnabled = false end
    end)
    pcall(function()
        if SoundService then
            pcall(function() SoundService.AmbientReverb = Enum.ReverbType.NoReverb end)
            pcall(function() SoundService.RespectFilteringEnabled = true end)
            pcall(function() SoundService.DopplerScale = 0 end)
            pcall(function() SoundService.RolloffScale = 0 end)
            if sethiddenproperty then
                pcall(sethiddenproperty, SoundService, "VolumetricAudio", Enum.VolumetricAudio.Disabled)
                pcall(sethiddenproperty, SoundService, "AcousticSimulationEnabled", false)
                pcall(sethiddenproperty, SoundService, "DefaultListenerLocation", Enum.ListenerLocation.None)
            end
            pcall(function() SoundService.VolumetricAudio = Enum.VolumetricAudio.Disabled end)
            pcall(function() SoundService.AcousticSimulationEnabled = false end)
            pcall(function() SoundService.DefaultListenerLocation = Enum.ListenerLocation.None end)
        end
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
    ["Changelog"] = true, ["RaidSummary"] = true, ["GrinchRaidSummary"] = true,
    ["Keybinds"] = true, ["FarmingGoalsSide"] = true, ["Goal"] = true, ["FarmMessage"] = true,
    ["WelcomeBack"] = true, ["WelcomeBackIntro"] = true, ["HatchSettings"] = true,
    ["RebirthDetails"] = true, ["MainMobile"] = true, ["WelcomeBackReveal"] = true,
}

taskSpawn(function()
    if not game:IsLoaded() then game.Loaded:Wait() end
    taskWait(2.5)
    if not isCurrentRun() then return end

    applyFastFlags()
    applyEngineCaps(false)

    local lp = Players.LocalPlayer
    while isCurrentRun() and not lp do
        taskWait(0.5)
        lp = Players.LocalPlayer
    end
    if not isCurrentRun() then return end

    taskWait(3.0)
    if not isCurrentRun() then return end
    applyEngineCaps(true)

    local extraConns = {}
    local playerConns = {}
    local animConns = {}
    local fxStubs = {}
    if gEnv then
        gEnv.__XUANTAM_HEADLESS_EXTRA_CONNS = extraConns
        gEnv.__XUANTAM_HEADLESS_PLAYER_CONNS = playerConns
        gEnv.__XUANTAM_HEADLESS_ANIM_CONNS = animConns
        gEnv.__XUANTAM_HEADLESS_FX_STUBS = fxStubs
    end

    local SWEEP_FRAME_BUDGET = 0.002

    local function pruneDeadInstanceKeys(tbl)
        for inst in pairs(tbl) do
            if not inst or not inst.Parent then
                tbl[inst] = nil
            end
        end
    end

    local function safeRequire(mod, timeoutSec)
        local box = nil
        taskSpawn(function() box = { pcall(require, mod) } end)
        local t0 = osClock()
        while box == nil and (osClock() - t0) < (timeoutSec or 3) do
            taskWait(0.1)
        end
        if box == nil then return false, "require timeout" end
        return box[1], box[2]
    end

    local function isPs99Game()
        local lib = ReplicatedStorage:FindFirstChild("Library")
        return lib ~= nil and (lib:FindFirstChild("Variables") ~= nil or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables") ~= nil))
    end

    local function matchesAny(str, list)
        local low = stringLower(tostring(str or ""))
        for _, pat in ipairs(list) do
            if low:find(pat, 1, true) then return true end
        end
        return false
    end

    local LP_PATH_PREFIXES = { "Players." .. lp.Name .. ".", "Workspace." .. lp.Name .. "." }
    local SVC_PATH_PREFIXES = { "ReplicatedStorage.", "ReplicatedFirst.", "StarterPlayer." }
    local function relPath(str)
        local sp = tostring(str or "")
        for _, pre in ipairs(LP_PATH_PREFIXES) do
            if sp:sub(1, #pre) == pre then return sp:sub(#pre + 1) end
        end
        for _, pre in ipairs(SVC_PATH_PREFIXES) do
            if sp:sub(1, #pre) == pre then return sp:sub(#pre + 1) end
        end
        return sp
    end

    local VISUAL_PATTERNS = {
        "eggopeningfrontend", "egg opening", "guifx", "worldfx", "machine animations",
        "vfx", "turkeyfx", "particle", "sound", "music", "ambient", "footstep",
        "minimap", "balloon", "rainbow trail", "guifx.rainbow", "arrow3d", "arrowpointer",
        "camerashake", "screenshake", "screen shake", "firework", "confetti", "wings hud",
        "ultimates hud", "leveling xp bar", "bottom buttons", "hide important ui",
        "achievements", "weather", "popup", "toast", "banner", "lighting manager",
        "card flashing", "player statues", "mini leaderboards", "spawn leaderboards",
        "league leaderboards", "trials monday", "join event sidebar", "adminshows",
        "misc.water", "tilevisibility", "pumpkintycooncmds.shore", "clientboat",
        "cameramodule", "dynamicthumbstick", "touchjump", "blunder", "statue",
        "emotes", "emotewheel", "emote wheel", "splash", "ripple", "bobbing",
        "notificationinstance", "coinsounds", "breakprofiler",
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
        "rank", "mining", "digsite", "fishing", "trade notification", "tycoon",
        "event", "boss", "hunt", "sighting", "mail", "cannon", "arena",
        "island", "turkey", "pedestal", "pass", "craft", "fusion",
        "contest", "gift", "wild", "cocoa", "tradingcmds",
        "mysterystorecmds", "buffcmds", "flexibleflagcmds", "foreverpacks", "hoverboard",
    }

    local HARD_PROTECT = {
        "handshake", "anticheat", "anti-cheat", "antiafk", "anti afk", "antiidle", "idled",
        "kick", "ping", "replicat", "loader", "remote", "network", "teleport", "heartbeatcheck",
        "library.functions.adddebris", "adddebris",
        "mysterystorecmds.swap", "mysterystorecmds.pad", "mysterystorecmds.boxdropfx",
    }

    local RENDER_STEP_KEEP = {
        "controlmodule", "playerpet", "custompet", "breakablefrontend",
        "hoverboard", "autofarm", "auto farm", "auto tapper", "auto hatch", "autobreak",
        "orbcmds", "lootbag", "tradingcmds", "trade", "combat", "weapon", "tool", "aim",
        "movement", "character", "controller", "mysterystorecmds", "adddebris",
    }

    local RENDER_ONLY_PATTERNS = {
        "frontend", "gui", "ui.", ".ui", "hud", "hotbar", "scaling",
        "cameramodule", "camerashake", "tween", "vfx", "guifx", "worldfx", "tilefx",
        "animate", "animation", "wings", "flying", "xpball", "portal", "customcard",
        "forever pack", "foreverpacks", "ultimates.", "devicetier", "performance",
        "consolecmds", "balloon", "gifting", "lootui", "ranks",
        "dynamicthumbstick", "touchthumbstick",
    }
    local RENDER_3D_ON_PATTERNS = { "cameramodule", "camerashake", "vfx", "guifx", "worldfx" }

    local function isProtectedCore(str)
        local low = stringLower(relPath(str))
        for _, hp in ipairs(HARD_PROTECT) do
            if low:find(hp, 1, true) then return true end
        end
        if low:find("eggopening", 1, true) or low:find("egg opening", 1, true) then return false end
        if low:find("worldfx", 1, true) or low:find("guifx", 1, true) or low:find("ultimates hud", 1, true) then return false end
        if low:find("notificationcmds.notificationinstance", 1, true)
            or low:find("coinsounds", 1, true) or low:find("breakprofiler", 1, true) then
            return false
        end
        if low:find("turkeyfx", 1, true) or low:find("pumpkintycooncmds.shore", 1, true)
            or low:find("join event sidebar", 1, true) then
            return false
        end
        if low:find("dynamicthumbstick", 1, true) or low:find("touchjump", 1, true)
            or low:find("cameramodule", 1, true) or low:find("player statues", 1, true) then
            return false
        end
        if low:find("controlmodule", 1, true) then return true end
        return matchesAny(low, CORE_WHITELIST)
    end

    local function isProtectedRenderLoop(str)
        local low = stringLower(relPath(str))
        if low:find("scripts.guis.teleport map", 1, true)
            or low:find("scripts.guis.trade notification", 1, true) then
            return false
        end
        for _, hp in ipairs(HARD_PROTECT) do
            if low:find(hp, 1, true) then return true end
        end
        if low:find("eggopening", 1, true) or low:find("egg opening", 1, true) then return false end
        if low:find("dynamicthumbstick", 1, true) or low:find("touchthumbstick", 1, true) then return false end
        if low:find("worldfx", 1, true) or low:find("guifx", 1, true) or low:find("ultimates hud", 1, true) then return false end
        if low:find("notificationcmds.notificationinstance", 1, true)
            or low:find("coinsounds", 1, true) or low:find("breakprofiler", 1, true) then
            return false
        end
        return matchesAny(low, RENDER_STEP_KEEP)
    end

    -- 2. Mute verified pure-VFX PS99 RemoteEvent listeners (with single SHARED_FX_NOOP stub)
    local PS99_EXACT_FX_REMOTES = {
        ["TNT_Animate"] = true,
        ["Pets_ReplicateChanges"] = true,
        ["Breakables_UpdatePets"] = true,
        ["Breakables_Bonus"] = true,
        ["Breakables_DestroyEffect"] = true,
        ["Enchant_Equip_Animation"] = true,
        ["Random Events: Coin Jar Data"] = true,
        ["Fruits: Activated"] = true,
        ["Potions: Activated"] = true,
        ["Potions: Particles"] = true,
        ["XPPotions: Particles"] = true,
        ["New Machine VFX"] = true,
        ["Magic Orbs: Fire"] = true,
        ["Lootbags_Effect"] = true,
        ["Gold Machine: Activate"] = true,
        ["Rainbow Machine: Activate"] = true,
        ["Eggs_PlayOpenAnimation"] = true,
    }
    local function SHARED_FX_NOOP() end
    local fxRemoteCache, fxNetWatched, fxNetDirty = nil, nil, true

    local function muteVisualRemoteListeners()
        if not getconnections then return end
        pcall(function()
            if not isPs99Game() then return end
            local netFolder = ReplicatedStorage:FindFirstChild("Network")
            if netFolder and fxNetWatched ~= netFolder then
                fxNetWatched = netFolder
                fxNetDirty = true
                if gEnv and gEnv.__XUANTAM_HEADLESS_FX_NET_CONN then
                    pcall(function() gEnv.__XUANTAM_HEADLESS_FX_NET_CONN:Disconnect() end)
                    gEnv.__XUANTAM_HEADLESS_FX_NET_CONN = nil
                end
                local watchConn = netFolder.ChildAdded:Connect(function(ch)
                    if not isCurrentRun() then return end
                    if ch and (ch:IsA("Folder") or ((ch:IsA("RemoteEvent") or ch:IsA("UnreliableRemoteEvent")) and PS99_EXACT_FX_REMOTES[ch.Name])) then
                        fxNetDirty = true
                    end
                end)
                if gEnv then gEnv.__XUANTAM_HEADLESS_FX_NET_CONN = watchConn end
            elseif not netFolder and fxNetWatched ~= false then
                fxNetWatched = false
                fxNetDirty = true
            end
            if fxRemoteCache == nil or fxNetDirty then
                local target = netFolder or ReplicatedStorage
                local okD, desc = pcall(function() return target:GetDescendants() end)
                if not okD or not desc then return end
                local found = {}
                for i, inst in ipairs(desc) do
                    if not netFolder and (i % 1500) == 0 then taskWait() end
                    if (inst:IsA("RemoteEvent") or inst:IsA("UnreliableRemoteEvent")) and PS99_EXACT_FX_REMOTES[inst.Name] == true then
                        found[#found + 1] = inst
                    end
                end
                fxRemoteCache = found
                fxNetDirty = false
            end
            for oldInst, oldStub in pairs(fxStubs) do
                if not oldInst or not oldInst.Parent then
                    pcall(function() oldStub:Disconnect() end)
                    fxStubs[oldInst] = nil
                end
            end
            for _, inst in ipairs(fxRemoteCache) do
                if inst and inst.Parent then
                    local okC, conns = pcall(getconnections, inst.OnClientEvent)
                    if okC and conns then
                        local ownStub = fxStubs[inst]
                        local disabledAny = false
                        local hasActiveOther = false
                        for _, c in ipairs(conns) do
                            if c ~= ownStub then
                                pcall(function()
                                    if not c or not c.Enabled then return end
                                    local fn = c.Function
                                    if not fn or (iscclosure and iscclosure(fn)) or fn == SHARED_FX_NOOP then
                                        hasActiveOther = true
                                        return
                                    end
                                    local okS, src = pcall(function() return debug and debug.info and debug.info(fn, "s") end)
                                    if okS and type(src) == "string" and (src:find("^ReplicatedStorage%.") or src:find("^Players%.") or src:find("^StarterPlayer%.")) then
                                        c:Disable()
                                        disabledAny = true
                                        return
                                    end
                                    hasActiveOther = true
                                end)
                            end
                        end
                        if disabledAny and not ownStub and not hasActiveOther then
                            local okStub, stub = pcall(function() return inst.OnClientEvent:Connect(SHARED_FX_NOOP) end)
                            if okStub and stub then
                                fxStubs[inst] = stub
                            end
                        end
                    end
                end
            end
        end)
    end

    -- 3. Unbind hidden BindToRenderStep + prune visual render loops + sync StreamingFocus
    local VISUAL_RENDER_STEP_NAMES = {
        "ItemUI_TileAnimations",
        "ItemUI_VariantTileFX",
        "SpawnDoorLockShake",
        "ClickToMoveResizeTrail",
        "UpgradeFruitsSelectorMachine",
    }
    local CAMERA_RENDER_STEP_NAMES = {
        "cameraRenderUpdate",
        "RbxCameraRenderStep",
        "CameraController",
        "ControlScriptRenderstep",
        "Freecam",
        "RbxCharacterSounds",
    }

    local function unbindVisualRenderSteps()
        for _, bName in ipairs(VISUAL_RENDER_STEP_NAMES) do
            pcall(function() RunService:UnbindFromRenderStep(bName) end)
        end
        if DISABLE_3D_RENDER then
            for _, cName in ipairs(CAMERA_RENDER_STEP_NAMES) do
                pcall(function() RunService:UnbindFromRenderStep(cName) end)
            end
            pcall(function()
                local cam = Workspace.CurrentCamera
                if cam and cam.CameraType ~= Enum.CameraType.Scriptable then
                    if gEnv and gEnv.__XUANTAM_ORIG_CAM_TYPE == nil then
                        gEnv.__XUANTAM_ORIG_CAM_TYPE = cam.CameraType
                    end
                    cam.CameraType = Enum.CameraType.Scriptable
                end
            end)
        end
    end

    local lastStreamFocusPos = nil
    local function syncStreamingFocus()
        if not DISABLE_3D_RENDER or not Workspace.StreamingEnabled then return end
        pcall(function()
            if lp.ReplicationFocus ~= nil then return end
            local ch = lp.Character
            local hrp = ch and (ch:FindFirstChild("HumanoidRootPart") or ch.PrimaryPart)
            if not hrp or not hrp:IsA("BasePart") then return end
            local cam = Workspace.CurrentCamera
            if not cam then return end
            local pos = hrp.Position
            if lastStreamFocusPos and (pos - lastStreamFocusPos).Magnitude <= 24 and (pos - cam.Focus.Position).Magnitude <= 24 then
                return
            end
            lastStreamFocusPos = pos
            local cf = CFrame.new(pos)
            cam.Focus = cf
            if cam.CameraType == Enum.CameraType.Scriptable then
                cam.CFrame = cf
            end
        end)
    end

    local function pruneVisualRenderLoops()
        if not getconnections then return end
        local isPs99 = isPs99Game()
        local function scanSignal(sig, mode)
            if not sig then return end
            local okC, conns = pcall(getconnections, sig)
            if not okC or not conns then return end
            for _, c in ipairs(conns) do
                pcall(function()
                    if not c then return end
                    local fn = c.Function
                    if not fn or (iscclosure and iscclosure(fn)) then return end
                    local okS, src = pcall(function() return debug and debug.info and debug.info(fn, "s") end)
                    if not okS or type(src) ~= "string" or src == "" or src == "[C]" then return end
                    local isGameClient = (
                        src:find("^ReplicatedStorage%.")
                        or src:find("^ReplicatedFirst%.")
                        or src:find("^Players%.")
                        or src:find("^StarterPlayer%.")
                        or src:find("^Workspace%.")
                    )
                    if not isGameClient then return end
                    local rel = relPath(src)
                    local isRenderSig = (mode == "render")
                    local keepLoop
                    if isRenderSig and DISABLE_3D_RENDER then
                        keepLoop = isProtectedRenderLoop(rel)
                    else
                        keepLoop = isProtectedCore(rel)
                    end
                    if keepLoop then return end
                    if not c.Enabled then return end
                    if isRenderSig then
                        if not isPs99 then
                            if not DISABLE_3D_RENDER or not matchesAny(rel, RENDER_3D_ON_PATTERNS) then return end
                        else
                            local rPats = DISABLE_3D_RENDER and RENDER_ONLY_PATTERNS or RENDER_3D_ON_PATTERNS
                            if not (matchesAny(rel, VISUAL_PATTERNS) or matchesAny(rel, rPats)) then return end
                        end
                    else
                        if not isPs99 or not matchesAny(rel, VISUAL_PATTERNS) then return end
                    end
                    c:Disable()
                end)
            end
        end
        scanSignal(RunService.RenderStepped, "render")
        pcall(function() if RunService.PreRender then scanSignal(RunService.PreRender, "render") end end)
        pcall(function() if RunService.PreAnimation then scanSignal(RunService.PreAnimation, "render") end end)
        scanSignal(RunService.Heartbeat, true)
        scanSignal(RunService.Stepped, true)
        pcall(function() if RunService.PreSimulation then scanSignal(RunService.PreSimulation, true) end end)
        pcall(function() if RunService.PostSimulation then scanSignal(RunService.PostSimulation, true) end end)
    end

    local scriptVerdictCache = {}
    local function disableVisualLocalScripts()
        pruneDeadInstanceKeys(scriptVerdictCache)
        local disabledScripts = (gEnv and gEnv.__XUANTAM_DISABLED_SCRIPTS) or {}
        if type(disabledScripts) ~= "table" then disabledScripts = {} end
        if gEnv then gEnv.__XUANTAM_DISABLED_SCRIPTS = disabledScripts end
        local kept = {}
        local seen = {}
        for _, s in ipairs(disabledScripts) do
            pcall(function()
                if s and s.Parent then
                    local full = relPath(s:GetFullName())
                    if isProtectedCore(full) or not matchesAny(full, VISUAL_PATTERNS) then
                        scriptVerdictCache[s] = "keep"
                        s.Disabled = false
                    else
                        scriptVerdictCache[s] = "disable"
                        seen[s] = true
                        table.insert(kept, s)
                    end
                end
            end)
        end
        if gEnv then gEnv.__XUANTAM_DISABLED_SCRIPTS = kept end
        disabledScripts = kept
        if not isPs99Game() then return end
        pcall(function()
            local ps = lp:FindFirstChildOfClass("PlayerScripts")
            if not ps then return end
            for _, inst in ipairs(ps:GetDescendants()) do
                if inst:IsA("LocalScript") and not inst.Disabled then
                    local verdict = scriptVerdictCache[inst]
                    if verdict == nil then
                        local full = relPath(inst:GetFullName())
                        verdict = (not isProtectedCore(full) and matchesAny(full, VISUAL_PATTERNS)) and "disable" or "keep"
                        scriptVerdictCache[inst] = verdict
                    end
                    if verdict == "disable" then
                        pcall(function()
                            inst.Disabled = true
                            if not seen[inst] then
                                seen[inst] = true
                                table.insert(disabledScripts, inst)
                            end
                        end)
                    end
                end
            end
        end)
    end

    local function muteVisualWorldFxModules()
        local mutedWfx = (gEnv and gEnv.__XUANTAM_MUTED_WORLDFX) or {}
        if type(mutedWfx) ~= "table" then mutedWfx = {} else pruneDeadInstanceKeys(mutedWfx) end
        if gEnv then gEnv.__XUANTAM_MUTED_WORLDFX = mutedWfx end
        local libF = ReplicatedStorage:FindFirstChild("Library")
        local cliF = libF and libF:FindFirstChild("Client")
        local wfxF = cliF and cliF:FindFirstChild("WorldFX")
        local apMod = wfxF and wfxF:FindFirstChild("ArrowPointer3D")
        if not apMod or not apMod:IsA("ModuleScript") or mutedWfx[apMod] then
            return
        end
        mutedWfx[apMod] = true
        pcall(function()
            local okM, mod = safeRequire(apMod, 3)
            if not okM or type(mod) ~= "table" then return end
            local NOOP_OBJ = {}
            local NOOP_FN = function(...) return NOOP_OBJ end
            setmetatable(NOOP_OBJ, {
                __index = function() return NOOP_FN end,
                __newindex = function() end,
                __call = function() return NOOP_OBJ end,
            })
            for k, v in pairs(mod) do
                if type(v) == "function" then
                    local kl = stringLower(tostring(k))
                    local isPred = (kl:sub(1, 2) == "is" or kl:sub(1, 3) == "has" or kl:sub(1, 3) == "get")
                    if not isPred then
                        -- Pure module table swap (zero closure tampering)
                        pcall(function() mod[k] = NOOP_FN end)
                    end
                end
            end
        end)
    end

    -- 4. Deep-strip GUI/CoreGui/Chat/Audio/Sky/MaterialService + O(1) 3D/Prefab Stripper
    local PROTECTED_GUI_KEYWORDS = {
        "xuantam", "eblans", "luarmor", "delta", "fluent", "rayfield",
        "orion", "windui", "linoria", "maclib", "kaitun", "dashboard",
        "hub", "redz", "hoho", "banana", "speedhub",
    }
    local function isProtectedGui(sg)
        if not sg then return true end
        local n = sg.Name
        if n == "XuantamTabLabel" or n == "XuantamNo3dBackdrop" or n == "Main" or n == "Kaitun_Dashboard_UI" then
            return true
        end
        local low = stringLower(n)
        for _, kw in ipairs(PROTECTED_GUI_KEYWORDS) do
            if low:find(kw, 1, true) ~= nil then return true end
        end
        local okDyn, isDyn = pcall(function()
            if n == "_FullscreenTestGui" or n == "_DeviceTestGui" then
                return false
            end
            local isPs99 = isPs99Game()
            if isPs99 and PS99_RUNTIME_MUTE_GUIS[n] then
                return false
            end
            if StarterGui and StarterGui:FindFirstChild(n) ~= nil then
                if n ~= "ScreenGui" or sg:FindFirstChildWhichIsA("LocalScript", true) ~= nil then
                    return false
                end
            end
            local rsA = ReplicatedStorage:FindFirstChild("Assets")
            local rsUi = rsA and rsA:FindFirstChild("UI")
            if rsUi and rsUi:FindFirstChild(n) ~= nil then
                return false
            end
            if not isPs99 then
                return true
            end
            return sg:FindFirstChildWhichIsA("LocalScript", true) == nil
        end)
        return okDyn and isDyn == true
    end

    local function isLocalAnimator(anim)
        local ch = lp and lp.Character
        if ch and anim:IsDescendantOf(ch) then return true end
        local okM, m = pcall(function() return anim:FindFirstAncestorOfClass("Model") end)
        return okM and m ~= nil and lp ~= nil and m.Name == lp.Name
    end

    local function silenceAnimator(anim)
        if not anim or not anim:IsA("Animator") then return end
        if isLocalAnimator(anim) then return end
        pcall(function() anim.PreferLodEnabled = true end)
        pcall(function()
            for _, trk in ipairs(anim:GetPlayingAnimationTracks()) do
                pcall(function() trk:Stop(0) end)
            end
        end)
        if not animConns[anim] then
            local okC, connA = pcall(function()
                return anim.AnimationPlayed:Connect(function(trk)
                    if not isCurrentRun() then return end
                    pcall(function() trk:Stop(0) end)
                end)
            end)
            if okC and connA then
                animConns[anim] = connA
            end
        end
    end

    -- Scoped O(1) ClassName stripper & GUI deep-stripper (keeps outer closure well under Luau 200-local cap)
    local STRIP_INITIAL_CLASSES = {
        ParticleEmitter = true, Trail = true, Beam = true, Fire = true, Smoke = true, Sparkles = true,
        Decal = true, Texture = true, Sound = true, AudioPlayer = true, AudioFader = true, AudioDeviceInput = true,
        BillboardGui = true, SurfaceGui = true,
        PointLight = true, SpotLight = true, SurfaceLight = true, Explosion = true, Highlight = true,
        ForceField = true, SelectionBox = true, SelectionSphere = true,
        BoxHandleAdornment = true, SphereHandleAdornment = true, CylinderHandleAdornment = true,
        ConeHandleAdornment = true, LineHandleAdornment = true, ImageHandleAdornment = true,
        WireframeHandleAdornment = true, Path2D = true,
        SpecialMesh = true, MeshPart = true, Part = true, WedgePart = true, CornerWedgePart = true,
        TrussPart = true, UnionOperation = true, SpawnLocation = true, Seat = true, VehicleSeat = true,
        Model = true, Shirt = true, Pants = true, ShirtGraphic = true, CharacterMesh = true,
        ViewportFrame = true, VideoFrame = true, Animator = true, Humanoid = true, IKControl = true,
        ProximityPrompt = true, SurfaceAppearance = true, WrapLayer = true, WrapTarget = true,
        ImageLabel = true, ImageButton = true, UIGradient = true, UIStroke = true,
        AudioReverb = true, AudioEcho = true, AudioChorus = true, AudioEqualizer = true,
        AudioDistortion = true, AudioFlanger = true, AudioPitchShifter = true,
        AudioCompressor = true, AudioLimiter = true, AudioFilter = true,
        AudioEmitter = true, AudioListener = true,
    }
    -- Pre-strip visual prefabs in ReplicatedStorage (strictly omits ImageLabel/ImageButton to keep icon/item readers intact)
    local STRIP_REP_CLASSES = {
        Sound = true, AudioPlayer = true, AudioFader = true, AudioDeviceInput = true,
        ParticleEmitter = true, Trail = true, Beam = true, Fire = true, Smoke = true, Sparkles = true,
        PointLight = true, SpotLight = true, SurfaceLight = true, Highlight = true, Explosion = true,
        ForceField = true, SelectionBox = true, SelectionSphere = true,
        BoxHandleAdornment = true, SphereHandleAdornment = true, CylinderHandleAdornment = true,
        ConeHandleAdornment = true, LineHandleAdornment = true, ImageHandleAdornment = true,
        WireframeHandleAdornment = true, Path2D = true,
        Decal = true, Texture = true, SurfaceAppearance = true, VideoFrame = true,
        MeshPart = true, SpecialMesh = true, Model = true,
        BillboardGui = true, SurfaceGui = true, ViewportFrame = true,
        UIGradient = true, UIStroke = true,
        Shirt = true, Pants = true, ShirtGraphic = true, CharacterMesh = true,
    }

    local expStrip
    do
        local function _setTextureIdProp(inst) inst.TextureID = "" end
        local function _setTextureIdLower(inst) inst.TextureId = "" end
        local function _setImageProp(inst) inst.Image = "" end
        local function _setTextureProp(inst) inst.Texture = "" end
        local function _setSoundIdProp(inst) inst.SoundId = "" end
        local function _stopSound(inst) inst:Stop() end
        local function _disableEnabled(inst) inst.Enabled = false end
        local function _disableBillboard(inst) inst.Enabled = false; inst.MaxDistance = 1 end
        local ZERO_LIFETIME = NumberRange.new(0)
        local ZERO_SIZE = NumberSequence.new(0)
        local ONE_TRANSP = NumberSequence.new(1)
        local function _clearParticle(inst)
            inst.Enabled = false
            inst.Rate = 0
            inst.Lifetime = ZERO_LIFETIME
            inst.Size = ZERO_SIZE
            inst.Transparency = ONE_TRANSP
            inst.Texture = ""
            inst:Clear()
        end
        local function _clearBeam(inst)
            inst.Enabled = false
            inst.Texture = ""
            inst.Segments = 1
            inst.Transparency = ONE_TRANSP
            inst.Width0 = 0
            inst.Width1 = 0
        end
        local function _clearTrail(inst)
            inst.Enabled = false
            inst.Texture = ""
            inst.Lifetime = 0
            inst.MinLength = 9999
            inst.Transparency = ONE_TRANSP
        end
        local function _clearFire(inst)
            inst.Enabled = false
            inst.Size = 0
            inst.Heat = 0
        end
        local function _clearSmoke(inst)
            inst.Enabled = false
            inst.Opacity = 0
            inst.Size = 0
            inst.RiseVelocity = 0
        end
        local function _disableLight(inst) inst.Enabled = false; inst.Brightness = 0 end
        local function _disableHighlight(inst) inst.Enabled = false; inst.FillTransparency = 1; inst.OutlineTransparency = 1 end
        local function _clearShirt(inst) inst.ShirtTemplate = "" end
        local function _clearPants(inst) inst.PantsTemplate = "" end
        local function _clearGraphic(inst) inst.Graphic = "" end
        local function _clearCharMesh(inst) inst.BaseTextureId = 0; inst.OverlayTextureId = 0 end
        local function _setMeshSingleSided(inst) inst.DoubleSided = false end
        local function _setModelLodDis(inst) inst.LevelOfDetail = Enum.ModelLevelOfDetail.Disabled end
        local function _setAudioCollideOff(inst) inst.AudioCanCollide = false end
        local function _setFluidForcesOff(inst) inst.EnableFluidForces = false end
        local function _setMeshFluidGeo(inst) inst.FluidFidelity = Enum.FluidFidelity.UseCollisionGeometry end

        local meshTexMode = nil
        local meshDblMode = nil
        local meshFluidMode = nil
        local modelLodMode = nil
        local audioCollideMode = nil
        local fluidForcesMode = nil

        local function probeMeshFluid(sample)
            if meshFluidMode ~= nil then return end
            if pcall(_setMeshFluidGeo, sample) then
                meshFluidMode = "direct"
            elseif sethiddenproperty and pcall(sethiddenproperty, sample, "FluidFidelity", Enum.FluidFidelity.UseCollisionGeometry) then
                meshFluidMode = "hidden"
            else
                meshFluidMode = "none"
            end
        end
        local function probeAudioCollide(sample)
            if audioCollideMode ~= nil then return end
            if pcall(_setAudioCollideOff, sample) then
                audioCollideMode = "direct"
            elseif sethiddenproperty and pcall(sethiddenproperty, sample, "AudioCanCollide", false) then
                audioCollideMode = "hidden"
            else
                audioCollideMode = "none"
            end
        end
        local function probeFluidForces(sample)
            if fluidForcesMode ~= nil then return end
            if pcall(_setFluidForcesOff, sample) then
                fluidForcesMode = "direct"
            elseif sethiddenproperty and pcall(sethiddenproperty, sample, "EnableFluidForces", false) then
                fluidForcesMode = "hidden"
            else
                fluidForcesMode = "none"
            end
        end
        local function probeMeshTex(sample)
            if meshTexMode ~= nil then return end
            if pcall(_setTextureIdProp, sample) then
                meshTexMode = "direct"
            elseif sethiddenproperty and pcall(sethiddenproperty, sample, "TextureID", "") then
                meshTexMode = "hidden"
            else
                meshTexMode = "none"
            end
        end
        local function probeMeshDbl(sample)
            if meshDblMode ~= nil then return end
            if pcall(_setMeshSingleSided, sample) then
                meshDblMode = "direct"
            elseif sethiddenproperty and pcall(sethiddenproperty, sample, "DoubleSided", false) then
                meshDblMode = "hidden"
            else
                meshDblMode = "none"
            end
        end
        local function probeModelLod(sample)
            if modelLodMode ~= nil then return end
            if pcall(_setModelLodDis, sample) then
                modelLodMode = "direct"
            elseif sethiddenproperty and pcall(sethiddenproperty, sample, "LevelOfDetail", Enum.ModelLevelOfDetail.Disabled) then
                modelLodMode = "hidden"
            else
                modelLodMode = "none"
            end
        end

        local function stripBasePart(inst)
            inst.Material = Enum.Material.SmoothPlastic
            inst.Reflectance = 0
            inst.CastShadow = false
            if audioCollideMode == nil then
                probeAudioCollide(inst)
            elseif audioCollideMode == "direct" then
                pcall(_setAudioCollideOff, inst)
            elseif audioCollideMode == "hidden" and sethiddenproperty then
                pcall(sethiddenproperty, inst, "AudioCanCollide", false)
            end
            if fluidForcesMode == nil then
                probeFluidForces(inst)
            elseif fluidForcesMode == "direct" then
                pcall(_setFluidForcesOff, inst)
            elseif fluidForcesMode == "hidden" and sethiddenproperty then
                pcall(sethiddenproperty, inst, "EnableFluidForces", false)
            end
            if not inst.CanCollide and not inst:IsA("Seat") and not inst:IsA("VehicleSeat") and inst:IsDescendantOf(Workspace) then
                local okQ, quiet = pcall(function()
                    local cur = inst.Parent
                    while cur and cur ~= Workspace do
                        local cn = cur.Name
                        if cn == "INTERACT" or cn == "Breakables" or cn == "Lootbags" or cn == "Orbs" or cur:FindFirstChildOfClass("Humanoid") ~= nil then
                            return false
                        end
                        cur = cur.Parent
                    end
                    for _, ch in ipairs(inst:GetChildren()) do
                        if ch:IsA("TouchTransmitter") or ch:IsA("ClickDetector") or ch:IsA("ProximityPrompt") then
                            return false
                        end
                    end
                    return true
                end)
                if okQ and quiet then
                    pcall(function()
                        inst.CanTouch = false
                        inst.CanQuery = false
                    end)
                end
            end
        end
        local function stripMeshPart(inst)
            stripBasePart(inst)
            if meshTexMode == nil then
                probeMeshTex(inst)
            elseif meshTexMode == "direct" then
                pcall(_setTextureIdProp, inst)
            elseif meshTexMode == "hidden" and sethiddenproperty then
                pcall(sethiddenproperty, inst, "TextureID", "")
            end
            if inst.DoubleSided then
                if meshDblMode == nil then
                    probeMeshDbl(inst)
                elseif meshDblMode == "direct" then
                    pcall(_setMeshSingleSided, inst)
                elseif meshDblMode == "hidden" and sethiddenproperty then
                    pcall(sethiddenproperty, inst, "DoubleSided", false)
                end
            end
            if meshFluidMode == nil then
                probeMeshFluid(inst)
            elseif meshFluidMode == "direct" then
                pcall(_setMeshFluidGeo, inst)
            elseif meshFluidMode == "hidden" and sethiddenproperty then
                pcall(sethiddenproperty, inst, "FluidFidelity", Enum.FluidFidelity.UseCollisionGeometry)
            end
        end
        local function stripSurfaceAppearance(inst)
            for _, prop in ipairs({"ColorMap", "MetalnessMap", "NormalMap", "RoughnessMap"}) do
                if not pcall(function() inst[prop] = "" end) and sethiddenproperty then
                    pcall(sethiddenproperty, inst, prop, "")
                end
            end
        end
        local function stripHumanoid(hum)
            if not hum or not hum:IsA("Humanoid") then return end
            if isLocalAnimator(hum) then return end
            pcall(function() hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None end)
            pcall(function() hum.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff end)
        end
        local function stripModelLod(inst)
            if not DISABLE_3D_RENDER then return end
            if inst.LevelOfDetail ~= Enum.ModelLevelOfDetail.Disabled then
                if modelLodMode == nil then
                    probeModelLod(inst)
                elseif modelLodMode == "direct" then
                    pcall(_setModelLodDis, inst)
                elseif modelLodMode == "hidden" and sethiddenproperty then
                    pcall(sethiddenproperty, inst, "LevelOfDetail", Enum.ModelLevelOfDetail.Disabled)
                end
            end
        end
        local function stripBillboardGui(inst) pcall(_disableBillboard, inst) end
        local function stripSurfaceGui(inst)
            pcall(function()
                inst.Enabled = false
                inst.PixelsPerStud = 1
                inst.LightInfluence = 0
            end)
        end
        local function stripProximityPrompt(inst)
            if not DISABLE_3D_RENDER then return end
            pcall(function() inst.Style = Enum.ProximityPromptStyle.Custom end)
        end
        local function stripIkControl(inst)
            if not inst or isLocalAnimator(inst) then return end
            pcall(function() inst.Enabled = false end)
        end
        local function stripAudioDsp(inst) pcall(function() inst.Bypass = true end) end
        local function stripAudioSpatial(inst) pcall(function() inst.AcousticSimulationEnabled = false end) end
        local function stripEnabledFalse(inst) pcall(_disableEnabled, inst) end
        local function stripDecalOrTexture(inst)
            inst.Transparency = 1
            pcall(_setTextureProp, inst)
        end
        local function stripParticleEmitter(inst) pcall(_clearParticle, inst) end
        local function stripBeam(inst) pcall(_clearBeam, inst) end
        local function stripTrail(inst) pcall(_clearTrail, inst) end
        local function stripFire(inst) pcall(_clearFire, inst) end
        local function stripSmoke(inst) pcall(_clearSmoke, inst) end
        local function stripLight(inst) pcall(_disableLight, inst) end
        local function stripExplosion(inst)
            inst.BlastPressure = 1
            inst.BlastRadius = 1
            inst.Visible = false
        end
        local function stripHighlight(inst) pcall(_disableHighlight, inst) end
        local function stripSpecialMesh(inst) pcall(_setTextureIdLower, inst) end
        local function stripSound(inst)
            inst.Volume = 0
            if inst.Looped then
                inst.Looped = false
                pcall(_stopSound, inst)
                pcall(_setSoundIdProp, inst)
            end
        end
        local function stripAudioPlayer(inst)
            pcall(function()
                inst.Volume = 0
                if inst.Looping then
                    inst.Looping = false
                    inst:Stop()
                    inst.Asset = ""
                end
            end)
        end
        local function stripAudioFader(inst) pcall(function() inst.Volume = 0 end) end
        local function stripAudioDeviceInput(inst) pcall(function() inst.Muted = true end) end
        local function stripVideoFrame(inst)
            inst.Visible = false
            pcall(function()
                inst.Playing = false
                inst.Volume = 0
            end)
        end
        local function stripVisibleFalse(inst) inst.Visible = false end
        local function stripImage(inst) pcall(_setImageProp, inst) end
        local function _clearBtnImages(inst)
            inst.Image = ""
            inst.HoverImage = ""
            inst.PressedImage = ""
        end
        local function stripImageButton(inst) pcall(_clearBtnImages, inst) end
        local function _clearScrollImages(inst)
            inst.TopImage = ""
            inst.MidImage = ""
            inst.BottomImage = ""
        end
        local function stripScrollingFrame(inst) pcall(_clearScrollImages, inst) end

        local STRIP_HANDLERS = {
            MeshPart = stripMeshPart,
            Part = stripBasePart,
            WedgePart = stripBasePart,
            CornerWedgePart = stripBasePart,
            TrussPart = stripBasePart,
            UnionOperation = stripBasePart,
            SpawnLocation = stripBasePart,
            Seat = stripBasePart,
            VehicleSeat = stripBasePart,
            SurfaceAppearance = stripSurfaceAppearance,
            WrapLayer = stripEnabledFalse,
            BillboardGui = stripBillboardGui,
            SurfaceGui = stripSurfaceGui,
            ProximityPrompt = stripProximityPrompt,
            IKControl = stripIkControl,
            AudioReverb = stripAudioDsp,
            AudioEcho = stripAudioDsp,
            AudioChorus = stripAudioDsp,
            AudioEqualizer = stripAudioDsp,
            AudioDistortion = stripAudioDsp,
            AudioFlanger = stripAudioDsp,
            AudioPitchShifter = stripAudioDsp,
            AudioCompressor = stripAudioDsp,
            AudioLimiter = stripAudioDsp,
            AudioFilter = stripAudioDsp,
            AudioEmitter = stripAudioSpatial,
            AudioListener = stripAudioSpatial,
            Decal = stripDecalOrTexture,
            Texture = stripDecalOrTexture,
            ParticleEmitter = stripParticleEmitter,
            Trail = stripTrail,
            Beam = stripBeam,
            Fire = stripFire,
            Smoke = stripSmoke,
            Sparkles = stripEnabledFalse,
            PointLight = stripLight,
            SpotLight = stripLight,
            SurfaceLight = stripLight,
            Explosion = stripExplosion,
            Highlight = stripHighlight,
            ForceField = stripVisibleFalse,
            SelectionBox = stripVisibleFalse,
            SelectionSphere = stripVisibleFalse,
            BoxHandleAdornment = stripVisibleFalse,
            SphereHandleAdornment = stripVisibleFalse,
            CylinderHandleAdornment = stripVisibleFalse,
            ConeHandleAdornment = stripVisibleFalse,
            LineHandleAdornment = stripVisibleFalse,
            ImageHandleAdornment = stripVisibleFalse,
            WireframeHandleAdornment = stripVisibleFalse,
            Path2D = stripVisibleFalse,
            SpecialMesh = stripSpecialMesh,
            Sound = stripSound,
            AudioPlayer = stripAudioPlayer,
            AudioFader = stripAudioFader,
            AudioDeviceInput = stripAudioDeviceInput,
            Shirt = function(inst) pcall(_clearShirt, inst) end,
            Pants = function(inst) pcall(_clearPants, inst) end,
            ShirtGraphic = function(inst) pcall(_clearGraphic, inst) end,
            CharacterMesh = function(inst) pcall(_clearCharMesh, inst) end,
            ViewportFrame = stripVisibleFalse,
            VideoFrame = stripVideoFrame,
            ImageLabel = stripImage,
            ImageButton = stripImageButton,
            ScrollingFrame = stripScrollingFrame,
            UIGradient = stripEnabledFalse,
            UIStroke = stripEnabledFalse,
            Animator = silenceAnimator,
            Humanoid = stripHumanoid,
            Model = stripModelLod,
        }

        local function stripInstance(inst, _unused)
            if not inst then return end
            local iName = inst.Name
            if iName:find("SafeFloor", 1, true) then return end
            if iName == "Highlight" and inst.Parent and inst.Parent.Name == "RenderedEggs" then return end
            local handler = STRIP_HANDLERS[inst.ClassName]
            if handler then
                handler(inst)
            elseif inst:IsA("SoundEffect") then
                pcall(_disableEnabled, inst)
            elseif inst:IsA("BasePart") then
                stripBasePart(inst)
            end
        end

        local GUI_STRIP_HANDLERS = {
            ViewportFrame = stripVisibleFalse,
            VideoFrame = stripVideoFrame,
            Path2D = stripVisibleFalse,
            BillboardGui = stripEnabledFalse,
            SurfaceGui = stripEnabledFalse,
            ImageLabel = stripImage,
            ImageButton = stripImageButton,
            ScrollingFrame = stripScrollingFrame,
            UIGradient = stripEnabledFalse,
            UIStroke = stripEnabledFalse,
            Sound = stripSound,
            AudioPlayer = stripAudioPlayer,
            AudioFader = stripAudioFader,
        }
        local GUI_3D_STRIP_CLASSES = {
            MeshPart = true, SpecialMesh = true, Part = true,
            Decal = true, Texture = true, SurfaceAppearance = true,
            ParticleEmitter = true, Trail = true, Beam = true,
            PointLight = true, SpotLight = true, SurfaceLight = true, Highlight = true,
        }
        local OFF_SHOP_TEXT_GUIS = {
            ExclusiveShop = true,
            EventPass = true,
            FeastPass = true,
            PaidPowerup = true,
            ExclusiveRaffle = true,
            WagerWindow = true,
        }
        local function stripGuiSubtreeVisuals(root, keepUi)
            local hideCanvas = DISABLE_3D_RENDER and not keepUi
            local clearOffShopText = hideCanvas and root:IsA("ScreenGui") and (not root.Enabled) and OFF_SHOP_TEXT_GUIS[root.Name] == true
            local t0 = osClock()
            local okD, desc = pcall(function() return root:GetDescendants() end)
            if not okD or not desc then return end
            for gi, inst in ipairs(desc) do
                if not isCurrentRun() then break end
                local cls = inst.ClassName
                local fn = GUI_STRIP_HANDLERS[cls]
                if fn then
                    pcall(fn, inst)
                elseif (not keepUi) and GUI_3D_STRIP_CLASSES[cls] then
                    local h3d = STRIP_HANDLERS[cls]
                    if h3d then
                        pcall(h3d, inst)
                    elseif inst:IsA("BasePart") then
                        pcall(stripBasePart, inst)
                    end
                elseif hideCanvas and cls == "CanvasGroup" then
                    pcall(stripVisibleFalse, inst)
                elseif clearOffShopText and cls == "TextLabel" then
                    pcall(function()
                        if inst.Text ~= "" then inst.Text = "" end
                    end)
                end
                if (gi % 64) == 0 and (osClock() - t0) >= SWEEP_FRAME_BUDGET then
                    taskWait()
                    t0 = osClock()
                end
            end
        end

        expStrip = { _disableEnabled, stripHumanoid, stripInstance, stripGuiSubtreeVisuals }
    end
    local disableEnabled, stripHumanoid, stripInstance, stripGuiSubtreeVisuals =
        expStrip[1], expStrip[2], expStrip[3], expStrip[4]

    local strippedGuiRoots = {}
    local starterGuiStripped = false
    local repFirstStripped = false

    local NON_CRITICAL_COREGUIS = {
        "ExperienceChat",
        "CaptureManager",
        "CaptureOverlay",
        "ScreenshotsCarousel",
        "MomentsCreationFlow",
        "ImmersiveBrandedAds",
        "RewardedVideoAdPlayer",
        "ShortcutBar",
        "PurchasePromptApp",
        "InExperienceInterventionApp",
        "SystemScrim",
        "SelfView",
        "FaceAnimatorGui",
        "PlayerList",
        "EmotesMenu",
        "_FullscreenTestGui",
        "_DeviceTestGui",
    }
    local ROBLOXGUI_HIDE_FRAMES = { "ControlFrame", "AvatarContextMenu", "ScreenshotHudFrame", "VehicleHudFrame" }

    local function muteNonCriticalCoreGuis()
        if not DISABLE_3D_RENDER or not CoreGuiSvc then return end
        local disabledCG = (gEnv and gEnv.__XUANTAM_DISABLED_CGUIS) or {}
        if type(disabledCG) ~= "table" then disabledCG = {} else pruneDeadInstanceKeys(disabledCG) end
        if gEnv then gEnv.__XUANTAM_DISABLED_CGUIS = disabledCG end
        local hiddenRF = (gEnv and gEnv.__XUANTAM_HIDDEN_RGUI_FRAMES) or {}
        if type(hiddenRF) ~= "table" then hiddenRF = {} else pruneDeadInstanceKeys(hiddenRF) end
        if gEnv then gEnv.__XUANTAM_HIDDEN_RGUI_FRAMES = hiddenRF end
        pcall(function()
            for _, cgName in ipairs(NON_CRITICAL_COREGUIS) do
                local cg = CoreGuiSvc:FindFirstChild(cgName)
                if cg and cg:IsA("ScreenGui") then
                    if cg.Enabled then
                        pcall(function()
                            cg.Enabled = false
                            disabledCG[cg] = true
                        end)
                    end
                    if not strippedGuiRoots[cg] then
                        strippedGuiRoots[cg] = true
                        pcall(stripGuiSubtreeVisuals, cg, false)
                    end
                end
            end
            local rg = CoreGuiSvc:FindFirstChild("RobloxGui")
            if rg then
                for _, fName in ipairs(ROBLOXGUI_HIDE_FRAMES) do
                    local fr = rg:FindFirstChild(fName)
                    if fr and fr:IsA("GuiObject") then
                        if fr.Visible then
                            pcall(function()
                                fr.Visible = false
                                hiddenRF[fr] = true
                            end)
                        end
                        if not strippedGuiRoots[fr] then
                            strippedGuiRoots[fr] = true
                            pcall(stripGuiSubtreeVisuals, fr, false)
                        end
                    end
                end
            end
        end)
    end

    local function syncNo3dBackdrop()
        pcall(function()
            local pg = lp and (lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 2))
            if not pg then return end
            local existing = pg:FindFirstChild("XuantamNo3dBackdrop")
            if not DISABLE_3D_RENDER then
                if existing then pcall(function() existing:Destroy() end) end
                return
            end
            if existing and existing:IsA("ScreenGui") then
                if existing.DisplayOrder ~= -2147483648 then existing.DisplayOrder = -2147483648 end
                if not existing.IgnoreGuiInset then existing.IgnoreGuiInset = true end
                if existing.ResetOnSpawn then existing.ResetOnSpawn = false end
                if not existing.Enabled then existing.Enabled = true end
                if existing:FindFirstChild("Backdrop") then return end
                pcall(function() existing:Destroy() end)
            elseif existing then
                pcall(function() existing:Destroy() end)
            end
            local sg = Instance.new("ScreenGui")
            sg.Name = "XuantamNo3dBackdrop"
            sg.DisplayOrder = -2147483648
            sg.IgnoreGuiInset = true
            sg.ResetOnSpawn = false
            sg.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
            sg.Enabled = true
            local fr = Instance.new("Frame")
            fr.Name = "Backdrop"
            fr.Size = UDim2.fromScale(1, 1)
            fr.Position = UDim2.fromOffset(0, 0)
            fr.BorderSizePixel = 0
            fr.BackgroundColor3 = Color3.fromRGB(10, 12, 16)
            fr.BackgroundTransparency = 0
            fr.Active = false
            fr.Selectable = false
            fr.Parent = sg
            sg.Parent = pg
        end)
    end

    local function mutePlayerGuiViewports(topOnly, forceResweep)
        local disabledGuis = (gEnv and gEnv.__XUANTAM_DISABLED_GUIS) or nil
        if type(disabledGuis) ~= "table" then
            disabledGuis = {}
        else
            pruneDeadInstanceKeys(disabledGuis)
        end
        pruneDeadInstanceKeys(strippedGuiRoots)
        if gEnv then gEnv.__XUANTAM_DISABLED_GUIS = disabledGuis end
        pcall(function()
            local pg = lp:FindFirstChildOfClass("PlayerGui")
            if pg then
                for _, sg in ipairs(pg:GetChildren()) do
                    if sg:IsA("ScreenGui") then
                        local keepUi = isProtectedGui(sg)
                        if DISABLE_3D_RENDER and sg.Enabled and not keepUi then
                            pcall(function()
                                sg.Enabled = false
                                disabledGuis[sg] = true
                            end)
                        end
                        if not topOnly and (forceResweep or not strippedGuiRoots[sg]) and (sg.Name == "Main" or not keepUi) then
                            strippedGuiRoots[sg] = true
                            stripGuiSubtreeVisuals(sg, keepUi)
                        end
                    elseif sg:IsA("BillboardGui") or sg:IsA("SurfaceGui") then
                        pcall(function() sg.Enabled = false end)
                    elseif sg:IsA("Folder") and not isProtectedGui(sg) then
                        if not topOnly and (forceResweep or not strippedGuiRoots[sg]) then
                            strippedGuiRoots[sg] = true
                            stripGuiSubtreeVisuals(sg, false)
                        end
                    end
                end
            end
            if not topOnly and not starterGuiStripped then
                starterGuiStripped = true
                if StarterGui then
                    stripGuiSubtreeVisuals(StarterGui, true)
                end
            end
            if not topOnly and not repFirstStripped then
                repFirstStripped = true
                local rf = game:GetService("ReplicatedFirst")
                if rf then
                    stripGuiSubtreeVisuals(rf, true)
                end
            end
        end)
    end

    local function stripLightingChild(c)
        if not c then return end
        if c:IsA("PostEffect") then
            pcall(function() c.Enabled = false end)
        elseif c:IsA("Atmosphere") then
            pcall(function() c.Density = 0; c.Offset = 0; c.Glare = 0; c.Haze = 0 end)
        elseif c:IsA("Clouds") then
            pcall(function() c.Enabled = false; c.Cover = 0 end)
        elseif c:IsA("Sky") then
            pcall(function()
                c.SkyboxBk = ""
                c.SkyboxDn = ""
                c.SkyboxFt = ""
                c.SkyboxLf = ""
                c.SkyboxRt = ""
                c.SkyboxUp = ""
                c.SunTextureId = ""
                c.MoonTextureId = ""
                c.StarCount = 0
                c.CelestialBodiesShown = false
            end)
        end
    end

    local function stripMaterialVariant(mv)
        if not mv or not mv:IsA("MaterialVariant") then return end
        for _, prop in ipairs({"ColorMap", "MetalnessMap", "NormalMap", "RoughnessMap"}) do
            if not pcall(function() mv[prop] = "" end) and sethiddenproperty then
                pcall(sethiddenproperty, mv, prop, "")
            end
        end
    end

    local function stripLightingAndTerrain()
        pcall(function()
            local lib = ReplicatedStorage:FindFirstChild("Library")
            local varsInst = lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables")))
            if varsInst and varsInst:IsA("ModuleScript") then
                local okV, vars = safeRequire(varsInst, 3)
                if okV and type(vars) == "table" then vars.PotatoMode = true end
            end
        end)
        pcall(function()
            for _, c in ipairs(Lighting:GetChildren()) do
                stripLightingChild(c)
            end
        end)
        pcall(function()
            local ms = game:GetService("MaterialService")
            if ms then
                if not pcall(function() ms.Use2022Materials = false end) and sethiddenproperty then
                    pcall(sethiddenproperty, ms, "Use2022Materials", false)
                end
                local tMs = osClock()
                for mi, mv in ipairs(ms:GetDescendants()) do
                    if not isCurrentRun() then break end
                    if mv:IsA("MaterialVariant") then
                        stripMaterialVariant(mv)
                    end
                    if (mi % 128) == 0 and (osClock() - tMs) >= SWEEP_FRAME_BUDGET then
                        taskWait()
                        tMs = osClock()
                    end
                end
            end
        end)
        pcall(function()
            local ter = Workspace:FindFirstChildOfClass("Terrain")
            if ter then
                ter.WaterWaveSize = 0
                ter.WaterWaveSpeed = 0
                ter.WaterReflectance = 0
                ter.WaterTransparency = 1
                if sethiddenproperty then
                    pcall(sethiddenproperty, ter, "Decoration", false)
                end
                pcall(function() ter.Decoration = false end)
                for _, tc in ipairs(ter:GetChildren()) do
                    if tc:IsA("Clouds") then stripLightingChild(tc) end
                end
            end
        end)
        pcall(function()
            for _, s in ipairs(SoundService:GetDescendants()) do
                if s:IsA("Sound") then
                    pcall(function()
                        s.Volume = 0
                        if s.Looped then
                            s.Looped = false
                            s:Stop()
                            s.SoundId = ""
                        end
                    end)
                elseif s:IsA("SoundGroup") then
                    pcall(function() s.Volume = 0 end)
                elseif s.ClassName == "AudioPlayer" then
                    pcall(function()
                        s.Volume = 0
                        if s.Looping then
                            s.Looping = false
                            s:Stop()
                            s.Asset = ""
                        end
                    end)
                elseif s.ClassName == "AudioFader" then
                    pcall(function() s.Volume = 0 end)
                elseif s.ClassName == "AudioDeviceInput" then
                    pcall(function() s.Muted = true end)
                elseif s:IsA("SoundEffect") then
                    pcall(function() s.Enabled = false end)
                elseif s.ClassName:sub(1, 5) == "Audio" then
                    pcall(function() s.Bypass = true end)
                end
            end
        end)
    end

    local function sweepSubtree(container, classSet, isRep)
        if not container or not container.Parent then return end
        local okD, desc = pcall(function()
            if container == Workspace then
                return Workspace:GetDescendants()
            end
            return container:GetDescendants()
        end)
        if not okD or not desc then return end
        local t0 = osClock()
        for i, inst in ipairs(desc) do
            if not isCurrentRun() then break end
            if classSet[inst.ClassName] then
                pcall(stripInstance, inst, isRep)
            end
            if (i % 48) == 0 and (osClock() - t0) >= SWEEP_FRAME_BUDGET then
                taskWait()
                t0 = osClock()
            end
        end
    end

    -- 5. Freeze other players & NPCs (preserves LocalPlayer items & PlatformStanding)
    local DISABLED_HUM_STATES = {
        Enum.HumanoidStateType.Ragdoll,
        Enum.HumanoidStateType.FallingDown,
        Enum.HumanoidStateType.GettingUp,
        Enum.HumanoidStateType.PlatformStanding,
    }

    local function freezeCharacterAnimations(char, isOtherPlayer)
        if not char then return end
        pcall(function()
            local animScript = char:FindFirstChild("Animate")
            if animScript and animScript:IsA("LocalScript") then
                animScript.Disabled = true
            end
            local hum = char:FindFirstChildOfClass("Humanoid")
            if hum then
                if isOtherPlayer then
                    pcall(function() hum.EvaluateStateMachine = false end)
                    stripHumanoid(hum)
                else
                    pcall(function() hum:SetStateEnabled(Enum.HumanoidStateType.Climbing, true) end)
                    pcall(function() hum:SetStateEnabled(Enum.HumanoidStateType.Swimming, true) end)
                end
                for _, st in ipairs(DISABLED_HUM_STATES) do
                    if isOtherPlayer or st ~= Enum.HumanoidStateType.PlatformStanding then
                        pcall(function() hum:SetStateEnabled(st, false) end)
                    end
                end
                local animator = hum:FindFirstChildOfClass("Animator")
                if animator then
                    if isOtherPlayer then
                        silenceAnimator(animator)
                    else
                        pcall(function()
                            for _, trk in ipairs(animator:GetPlayingAnimationTracks()) do
                                pcall(function() trk:Stop(0) end)
                            end
                        end)
                    end
                end
            end
            for _, inst in ipairs(char:GetDescendants()) do
                if isOtherPlayer and (
                    inst:IsA("Accessory") or inst:IsA("Hat") or inst:IsA("Shirt") or inst:IsA("Pants")
                    or inst:IsA("ShirtGraphic") or inst:IsA("CharacterMesh") or inst:IsA("SurfaceAppearance")
                    or inst:IsA("WrapLayer") or inst:IsA("WrapTarget") or inst:IsA("FaceControls") or inst:IsA("IKControl")
                ) then
                    pcall(function() inst:Destroy() end)
                elseif isOtherPlayer and (
                    inst:IsA("AnimationConstraint") or inst:IsA("BallSocketConstraint")
                    or inst:IsA("NoCollisionConstraint") or inst:IsA("AlignPosition")
                    or inst:IsA("AlignOrientation") or inst:IsA("RopeConstraint") or inst:IsA("SpringConstraint")
                ) then
                    pcall(disableEnabled, inst)
                else
                    pcall(stripInstance, inst, not isOtherPlayer)
                    if isOtherPlayer and inst:IsA("BasePart") then
                        pcall(function()
                            inst.Transparency = 1
                            inst.CastShadow = false
                            inst.CanTouch = false
                            inst.CanQuery = false
                            inst.CanCollide = false
                            inst.Massless = true
                        end)
                    end
                end
            end
        end)
    end

    local function muteOtherPlayers()
        pcall(function()
            for _, plr in ipairs(Players:GetPlayers()) do
                if plr ~= lp and plr.Character then
                    freezeCharacterAnimations(plr.Character, true)
                end
            end
        end)
    end

    local frozenNpcModels = {}
    local function freezeOneNpcCustomer(npc)
        if not npc or not npc.Parent or frozenNpcModels[npc] then return end
        frozenNpcModels[npc] = true
        freezeCharacterAnimations(npc, true)
    end

    local function pruneNpcCustomers()
        pcall(function()
            pruneDeadInstanceKeys(frozenNpcModels)
            local cust = Workspace:FindFirstChild("__MysteryStoreCustomers")
            if not cust then return end
            for idx, npc in ipairs(cust:GetChildren()) do
                if not isCurrentRun() then break end
                freezeOneNpcCustomer(npc)
                if (idx % 10) == 0 then taskWait() end
            end
        end)
    end

    -- 6. Scenery cull, __THINGS / WORLD_CLUTTER / __DEBRIS cleanup, other-player plots & Map decor
    local function _destroyInst(inst)
        inst:Destroy()
    end

    local function hasCollideOrInteractive(node)
        if not node then return true end
        if node:IsA("BasePart") and node.CanCollide then return true end
        if node:IsA("ClickDetector") or node:IsA("ProximityPrompt") or node:IsA("TouchTransmitter")
            or node:IsA("RemoteEvent") or node:IsA("RemoteFunction") or node:IsA("BaseScript")
            or node:IsA("Humanoid") or node:IsA("Seat") or node:IsA("VehicleSeat") then
            return true
        end
        local okD, desc = pcall(function() return node:GetDescendants() end)
        if not okD or not desc then return true end
        for _, d in ipairs(desc) do
            if (d:IsA("BasePart") and d.CanCollide)
                or d:IsA("ClickDetector") or d:IsA("ProximityPrompt") or d:IsA("TouchTransmitter")
                or d:IsA("RemoteEvent") or d:IsA("RemoteFunction") or d:IsA("BaseScript")
                or d:IsA("Humanoid") or d:IsA("Seat") or d:IsA("VehicleSeat") then
                return true
            end
        end
        return false
    end

    local DEBRIS_PRESERVE = {
        PERSISTENT = true,
        TravelingMerchant = true,
        Currency = true,
        GREYBOX_WIP = true,
        Ragdolls = true,
        ASSETS = true,
        TurkeyTag = true,
        MysteryStoreSwap = true,
        Medium = true,
        Small = true,
        Large = true,
        Arrow = true,
        ArrowPointer = true,
        ArrowPointer3D = true,
    }
    local PURE_FX_DEBRIS_CLASSES = {
        ParticleEmitter = true, Explosion = true, Beam = true, Trail = true,
        Sound = true, BillboardGui = true, Decal = true, Texture = true,
        PointLight = true, SpotLight = true, SurfaceLight = true, Fire = true,
        Smoke = true, Sparkles = true,
    }
    local WORLD_CLUTTER = {
        ["PSX Portal"] = true, ["Border"] = true, ["PSX Hall"] = true,
        ["FlyBorder"] = true, ["GREYBOX_WIP"] = true, ["Tiles"] = true,
        ["__INSTANCE_SCENERY"] = true,
    }
    local WORLD_CLUTTER_DECOR = {
        ["PSX Portal"] = true, ["PSX Hall"] = true,
        ["GREYBOX_WIP"] = true, ["__INSTANCE_SCENERY"] = true,
    }
    local CLUTTER_DESTROY_CLASSES = {
        Decal = true, Texture = true, ParticleEmitter = true, Trail = true, Beam = true,
        Fire = true, Smoke = true, Sparkles = true, PointLight = true, SpotLight = true,
        SurfaceLight = true, SurfaceAppearance = true, Sound = true, Highlight = true,
        BillboardGui = true, SurfaceGui = true,
    }
    local INSTANCE_FX_CLASSES = {
        ParticleEmitter = true, BillboardGui = true, SurfaceGui = true,
        Trail = true, Beam = true, PointLight = true, SpotLight = true, SurfaceLight = true,
    }

    local clutterHidden = {}
    local function hideWorldClutter(wc)
        if clutterHidden[wc] then return end
        clutterHidden[wc] = true
        local isDecor = WORLD_CLUTTER_DECOR[wc.Name] == true
        local n = 0
        local t0 = osClock()
        local function processNode(d, allowDestroy)
            if allowDestroy and CLUTTER_DESTROY_CLASSES[d.ClassName] then
                pcall(_destroyInst, d)
            else
                pcall(stripInstance, d, true)
                if d:IsA("BasePart") then
                    pcall(function()
                        d.Transparency = 1
                        d.CastShadow = false
                        if isDecor then
                            d.CanTouch = false
                            d.CanQuery = false
                            d.CanCollide = false
                        end
                    end)
                end
            end
            n = n + 1
            if (n % 48) == 0 and (osClock() - t0) >= SWEEP_FRAME_BUDGET then
                taskWait()
                t0 = osClock()
            end
        end
        processNode(wc, false)
        local okD, desc = pcall(function() return wc:GetDescendants() end)
        if okD and desc then
            for _, d in ipairs(desc) do
                if not isCurrentRun() then break end
                if d and d.Parent then
                    processNode(d, isDecor)
                end
            end
        end
    end

    local function sweepStreamedInstanceFx()
        pcall(function()
            local things = Workspace:FindFirstChild("__THINGS")
            local instF = things and things:FindFirstChild("Instances")
            if not instF then return end
            local n = 0
            local tInst = osClock()
            for _, d in ipairs(instF:GetDescendants()) do
                if not isCurrentRun() then break end
                if INSTANCE_FX_CLASSES[d.ClassName] then
                    pcall(stripInstance, d, true)
                end
                n = n + 1
                if (n % 64) == 0 and (osClock() - tInst) >= SWEEP_FRAME_BUDGET then
                    taskWait()
                    tInst = osClock()
                end
            end
        end)
    end

    local function hidePooledDebris(inst)
        pcall(stripInstance, inst, true)
        if inst:IsA("BasePart") then
            pcall(function()
                inst.Transparency = 1
                inst.CastShadow = false
                inst.CanCollide = false
                inst.CanTouch = false
                inst.CanQuery = false
            end)
        end
        local okD, desc = pcall(function() return inst:GetDescendants() end)
        if okD and desc then
            for _, d in ipairs(desc) do
                pcall(stripInstance, d, true)
                if d:IsA("BasePart") then
                    pcall(function()
                        d.Transparency = 1
                        d.CastShadow = false
                        d.CanCollide = false
                        d.CanTouch = false
                        d.CanQuery = false
                    end)
                end
            end
        end
    end

    local function cleanTopDebrisFolder(folder)
        if not folder then return end
        local genericDebris = (folder.Name == "Debris" and not isPs99Game())
        local t0 = osClock()
        for idx, c in ipairs(folder:GetChildren()) do
            if not isCurrentRun() then break end
            local cn = c.Name
            local isArrowPool = (cn == "Medium" or cn == "Small" or cn == "Large" or cn:find("Arrow", 1, true) ~= nil)
            if isArrowPool then
                pcall(hidePooledDebris, c)
            elseif genericDebris then
                if PURE_FX_DEBRIS_CLASSES[c.ClassName] and not hasCollideOrInteractive(c) then
                    pcall(_destroyInst, c)
                end
            else
                local keepDebris = c:IsA("Folder")
                    or DEBRIS_PRESERVE[cn]
                    or cn:sub(-3) == "Tag"
                    or cn:sub(1, 1) == "_"
                    or cn:find("SafeFloor", 1, true) ~= nil
                if not keepDebris and not hasCollideOrInteractive(c) then
                    pcall(_destroyInst, c)
                end
            end
            if (idx % 48) == 0 and (osClock() - t0) >= SWEEP_FRAME_BUDGET then
                taskWait()
                t0 = osClock()
            end
        end
    end

    local sceneryCleaned = {}
    local function purgePureScenery()
        if not DISABLE_3D_RENDER then return end
        local things = Workspace:FindFirstChild("__THINGS")
        if not things then return end
        pruneDeadInstanceKeys(sceneryCleaned)
        local t0 = osClock()
        local steps = 0
        local function maybeYield()
            steps = steps + 1
            if (steps % 48) == 0 and (osClock() - t0) >= SWEEP_FRAME_BUDGET then
                taskWait()
                t0 = osClock()
            end
        end
        local function stripNonDestructive(node)
            pcall(stripInstance, node, true)
            if node:IsA("BasePart") then
                pcall(function() node.Transparency = 1; node.CastShadow = false end)
            end
            local okD, desc = pcall(function() return node:GetDescendants() end)
            if okD and desc then
                for _, d in ipairs(desc) do
                    if not isCurrentRun() then break end
                    pcall(stripInstance, d, true)
                    if d:IsA("BasePart") then
                        pcall(function() d.Transparency = 1; d.CastShadow = false end)
                    end
                    maybeYield()
                end
            end
        end
        local function cullPartsLodContainer(lod)
            for _, lc in ipairs(lod:GetChildren()) do
                if not isCurrentRun() then break end
                if not hasCollideOrInteractive(lc) then
                    pcall(_destroyInst, lc)
                elseif lc:IsA("Model") or lc:IsA("Folder") then
                    for _, sub in ipairs(lc:GetChildren()) do
                        if not isCurrentRun() then break end
                        if not hasCollideOrInteractive(sub) then
                            pcall(_destroyInst, sub)
                        else
                            stripNonDestructive(sub)
                        end
                        maybeYield()
                    end
                else
                    stripNonDestructive(lc)
                end
                maybeYield()
            end
        end
        local hasMap = false
        for _, ch in ipairs(Workspace:GetChildren()) do
            if not isCurrentRun() then break end
            local cname = ch.Name
            if cname == "Map" or cname:match("^Map%d+$") then
                for _, zone in ipairs(ch:GetChildren()) do
                    if not isCurrentRun() then break end
                    local lod = zone:FindFirstChild("PARTS_LOD")
                    if lod then
                        hasMap = true
                        if not sceneryCleaned[lod] then
                            sceneryCleaned[lod] = true
                            cullPartsLodContainer(lod)
                        end
                    end
                end
            end
        end
        if hasMap then
            local ph = things:FindFirstChild("PetsHidden")
            if ph and not sceneryCleaned[ph] then
                sceneryCleaned[ph] = true
                stripNonDestructive(ph)
            end
            for _, ch in ipairs(Workspace:GetChildren()) do
                if not isCurrentRun() then break end
                if ch.Name:sub(1, 16) == "ALWAYS_RENDERING" and not sceneryCleaned[ch] then
                    sceneryCleaned[ch] = true
                    for _, ac in ipairs(ch:GetChildren()) do
                        if not isCurrentRun() then break end
                        local an = ac.Name
                        local keepAr = (an == "Ground" or an == "SAFETY" or an == "CENTER"
                            or an:find("Spawn", 1, true) ~= nil or an:find("Floor", 1, true) ~= nil or an:find("Border", 1, true) ~= nil)
                        if not keepAr then
                            if not hasCollideOrInteractive(ac) then
                                pcall(_destroyInst, ac)
                            else
                                stripNonDestructive(ac)
                            end
                        end
                        maybeYield()
                    end
                end
            end
        end
        local plots = things:FindFirstChild("Plots")
        if plots then
            local hrp = lp and lp.Character and lp.Character:FindFirstChild("HumanoidRootPart")
            local myPos = hrp and hrp.Position or nil
            for _, pl in ipairs(plots:GetChildren()) do
                if not isCurrentRun() then break end
                local okD, desc = pcall(function() return pl:GetDescendants() end)
                local dCnt = (okD and desc) and #desc or 0
                if dCnt > 0 and sceneryCleaned[pl] ~= dCnt then
                    local isFar = true
                    if myPos then
                        local bp = pl:FindFirstChildWhichIsA("BasePart", true)
                        if bp and (bp.Position - myPos).Magnitude <= 250 then
                            isFar = false
                        end
                    end
                    if isFar then
                        sceneryCleaned[pl] = dCnt
                        for _, d in ipairs(desc) do
                            if not isCurrentRun() then break end
                            pcall(stripInstance, d, true)
                            if d:IsA("BasePart") then
                                pcall(function()
                                    d.CastShadow = false
                                    d.CanTouch = false
                                    d.CanQuery = false
                                end)
                            end
                            maybeYield()
                        end
                    end
                end
            end
        end
    end

    local function purgeGameDebris()
        pcall(function()
            pruneDeadInstanceKeys(clutterHidden)
            pcall(purgePureScenery)
            for _, plr in ipairs(Players:GetPlayers()) do
                local ch = plr and plr.Character
                local hrp = ch and ch:FindFirstChild("HumanoidRootPart")
                if hrp then
                    for _, s in ipairs(hrp:GetChildren()) do
                        if s:IsA("Sound") and s.Name == "Sound" and s.SoundId == "" and s.Volume == 0 and not s.IsPlaying then
                            pcall(_destroyInst, s)
                        end
                    end
                end
            end
            local things = Workspace:FindFirstChild("__THINGS")
            local ic = things and things:FindFirstChild("__INSTANCE_CONTAINER")
            local activeEvt = ic and ic:FindFirstChild("Active")
            local inActiveEvt = (activeEvt and #activeEvt:GetChildren() > 0) == true
            for _, wc in ipairs(Workspace:GetChildren()) do
                if WORLD_CLUTTER_DECOR[wc.Name] or (inActiveEvt and WORLD_CLUTTER[wc.Name]) then
                    hideWorldClutter(wc)
                end
            end
            for _, dName in ipairs({"__DEBRIS", "Debris", "__THINGS"}) do
                local folder = Workspace:FindFirstChild(dName)
                if folder then
                    if dName == "__THINGS" then
                        for _, subName in ipairs({"Pets", "Orbs", "Lootbags", "Ornaments", "Ski Chairs"}) do
                            local sub = folder:FindFirstChild(subName)
                            if sub then
                                local isPickup = (subName == "Orbs" or subName == "Lootbags")
                                local tSub = osClock()
                                for pi, item in ipairs(sub:GetDescendants()) do
                                    if not isCurrentRun() then break end
                                    pcall(stripInstance, item, true)
                                    if item:IsA("BasePart") then
                                        pcall(function()
                                            item.Transparency = 1
                                            item.CastShadow = false
                                            item.CanCollide = false
                                            if not isPickup then
                                                item.CanTouch = false
                                                item.CanQuery = false
                                            end
                                        end)
                                    end
                                    if (pi % 64) == 0 and (osClock() - tSub) >= SWEEP_FRAME_BUDGET then
                                        taskWait()
                                        tSub = osClock()
                                    end
                                end
                            end
                        end
                    else
                        cleanTopDebrisFolder(folder)
                    end
                end
            end
        end)
    end

    local OTHER_PLOT_VISUAL_SUBS = {
        Sections = true, Booth = true, Plinths = true, ShopSign = true,
        Decorations = true, DECORATIONS = true, Props = true,
    }
    local MAP_DECOR_FOLDERS = {
        DECORATIONS = true, Decorations = true, Props = true,
        Trees = true, Foliage = true, Clouds = true,
    }
    local MAP_SKIP_FOLDERS = {
        INTERACT = true, PERSISTENT = true, SPAWNS = true,
    }
    local prunedPlotShells = {}
    local prunedDecorFolders = {}
    local clientPlotModRef = nil

    local function resolveLocalPlotModel()
        if not isPs99Game() then return nil end
        local okR, cp = pcall(function()
            if not clientPlotModRef or not clientPlotModRef.Parent then
                local lib = ReplicatedStorage:FindFirstChild("Library")
                local cli = lib and lib:FindFirstChild("Client")
                local pc = cli and cli:FindFirstChild("PlotCmds")
                local cpInst = (pc and pc:FindFirstChild("ClientPlot")) or (cli and cli:FindFirstChild("ClientPlot"))
                if cpInst and cpInst:IsA("ModuleScript") then
                    clientPlotModRef = cpInst
                end
            end
            if not clientPlotModRef then return nil end
            local okM, mod = safeRequire(clientPlotModRef, 3)
            return okM and mod or nil
        end)
        if not okR or type(cp) ~= "table" then return nil end
        local myModel = nil
        if type(cp.GetLocal) == "function" then
            for idx = 1, 2 do
                local plotType = (idx == 1) and "MysteryStore" or nil
                local okP, pObj = pcall(cp.GetLocal, plotType)
                if okP and type(pObj) == "table" and type(pObj.GetModel) == "function" then
                    local okM, mdl = pcall(pObj.GetModel, pObj)
                    if okM and typeof(mdl) == "Instance" and mdl.Parent then
                        myModel = mdl
                        break
                    end
                end
            end
        end
        if not myModel and type(cp.GetAll) == "function" then
            local okA, allPlots = pcall(cp.GetAll)
            if okA and type(allPlots) == "table" then
                for _, pObj in pairs(allPlots) do
                    if type(pObj) == "table" then
                        local own = pObj.Owner
                        if not own and type(pObj.GetOwner) == "function" then
                            local okO, ov = pcall(pObj.GetOwner, pObj)
                            if okO then own = ov end
                        end
                        if own == lp and type(pObj.GetModel) == "function" then
                            local okM, mdl = pcall(pObj.GetModel, pObj)
                            if okM and typeof(mdl) == "Instance" and mdl.Parent then
                                myModel = mdl
                                break
                            end
                        end
                    end
                end
            end
        end
        return myModel
    end

    local function pruneOneOtherPlot(plotModel, myPlot)
        if not plotModel or not plotModel.Parent or not myPlot or plotModel == myPlot then return end
        if prunedPlotShells[plotModel] then return end
        prunedPlotShells[plotModel] = true
        local destroyed = 0
        local t0 = osClock()
        for _, sub in ipairs(plotModel:GetChildren()) do
            if not isCurrentRun() then break end
            if OTHER_PLOT_VISUAL_SUBS[sub.Name] then
                for _, item in ipairs(sub:GetChildren()) do
                    if not isCurrentRun() then break end
                    pcall(_destroyInst, item)
                    destroyed = destroyed + 1
                    if (destroyed % 64) == 0 and (osClock() - t0) >= SWEEP_FRAME_BUDGET then
                        taskWait()
                        t0 = osClock()
                    end
                end
            end
        end
    end

    local function pruneOtherPlayerPlots()
        if not isPs99Game() then return end
        pcall(function()
            pruneDeadInstanceKeys(prunedPlotShells)
            local things = Workspace:FindFirstChild("__THINGS")
            local plots = things and things:FindFirstChild("Plots")
            if not plots then return end
            local myPlot = resolveLocalPlotModel()
            if not myPlot then return end
            for _, pModel in ipairs(plots:GetChildren()) do
                if not isCurrentRun() then break end
                if pModel ~= myPlot then
                    pruneOneOtherPlot(pModel, myPlot)
                end
            end
        end)
    end

    local function stripMapDecorFolders()
        if not isPs99Game() then return end
        pcall(function()
            pruneDeadInstanceKeys(prunedDecorFolders)
            local mapF = Workspace:FindFirstChild("Map")
            if not mapF then return end
            local destroyed = 0
            local t0 = osClock()
            local function walkDecor(node, depth)
                if not node or not node.Parent or depth > 3 or not isCurrentRun() then return end
                if node:IsA("Folder") then
                    if MAP_SKIP_FOLDERS[node.Name] then return end
                    if MAP_DECOR_FOLDERS[node.Name] then
                        if prunedDecorFolders[node] then return end
                        prunedDecorFolders[node] = true
                        for _, item in ipairs(node:GetChildren()) do
                            if not isCurrentRun() then break end
                            pcall(_destroyInst, item)
                            destroyed = destroyed + 1
                            if (destroyed % 64) == 0 and (osClock() - t0) >= SWEEP_FRAME_BUDGET then
                                taskWait()
                                t0 = osClock()
                            end
                        end
                        return
                    end
                end
                for _, ch in ipairs(node:GetChildren()) do
                    if ch:IsA("Folder") or ch:IsA("Model") then
                        walkDecor(ch, depth + 1)
                    end
                end
            end
            walkDecor(mapF, 0)
        end)
    end

    -- Anti-AFK (zero-idle-CPU)
    pcall(function()
        local idledConn = lp.Idled:Connect(function()
            if not isCurrentRun() then return end
            pcall(function()
                VirtualUser:CaptureController()
                VirtualUser:ClickButton2(Vector2.zero)
            end)
        end)
        if gEnv then gEnv.__XUANTAM_HEADLESS_IDLED_CONN = idledConn end
    end)

    -- Event-driven hooks (strictly ChildAdded and property signals)
    pcall(function()
        table.insert(extraConns, lp.OnTeleport:Connect(function(tpState)
            if not isCurrentRun() then return end
            if tpState == Enum.TeleportState.Started or tpState == Enum.TeleportState.InProgress then
                local boostTo = osClock() + 45
                if fpsBoostUntil < boostTo then fpsBoostUntil = boostTo end
                enforceFpsGovernor()
                if DISABLE_3D_RENDER then
                    pcall(function() RunService:Set3dRenderingEnabled(false) end)
                end
            end
        end))
    end)

    pcall(function()
        table.insert(extraConns, lp:GetPropertyChangedSignal("GameplayPaused"):Connect(function()
            if not isCurrentRun() then return end
            if lp.GameplayPaused then
                local boostTo = osClock() + 30
                if fpsBoostUntil < boostTo then fpsBoostUntil = boostTo end
                enforceFpsGovernor()
                reapplyDynamicFastFlags()
            end
        end))
    end)

    pcall(function()
        if DISABLE_3D_RENDER then
            table.insert(extraConns, Workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(function()
                if not isCurrentRun() then return end
                lastStreamFocusPos = nil
                taskDefer(function()
                    if not isCurrentRun() then return end
                    local cam = Workspace.CurrentCamera
                    if cam and cam.CameraType ~= Enum.CameraType.Scriptable then
                        pcall(function() cam.CameraType = Enum.CameraType.Scriptable end)
                    end
                    syncStreamingFocus()
                end)
            end))
        end
    end)

    pcall(function()
        table.insert(extraConns, Lighting.ChildAdded:Connect(function(ch)
            if not isCurrentRun() then return end
            taskDefer(function()
                if isCurrentRun() and ch and ch.Parent then stripLightingChild(ch) end
            end)
        end))
        local ter = Workspace:FindFirstChildOfClass("Terrain")
        if ter then
            table.insert(extraConns, ter.ChildAdded:Connect(function(ch)
                if not isCurrentRun() then return end
                if ch and ch:IsA("Clouds") then
                    taskDefer(function()
                        if isCurrentRun() and ch.Parent then stripLightingChild(ch) end
                    end)
                end
            end))
        end
    end)

    pcall(function()
        table.insert(extraConns, SoundService.DescendantAdded:Connect(function(ch)
            if not isCurrentRun() or not ch then return end
            if ch:IsA("Sound") or ch.ClassName == "AudioPlayer" or ch.ClassName == "AudioFader" or ch.ClassName == "AudioDeviceInput" then
                pcall(stripInstance, ch, true)
            elseif ch:IsA("SoundGroup") then
                pcall(function() ch.Volume = 0 end)
            elseif ch:IsA("SoundEffect") then
                pcall(disableEnabled, ch)
            elseif ch.ClassName:sub(1, 5) == "Audio" then
                pcall(function() ch.Bypass = true end)
            end
        end))
    end)

    pcall(function()
        local MaterialService = game:GetService("MaterialService")
        if MaterialService then
            table.insert(extraConns, MaterialService.DescendantAdded:Connect(function(ch)
                if not isCurrentRun() then return end
                if ch and ch:IsA("MaterialVariant") then
                    taskDefer(function()
                        if isCurrentRun() and ch.Parent then
                            stripMaterialVariant(ch)
                        end
                    end)
                end
            end))
        end
    end)

    local function hookPlayer(plr)
        if not plr or playerConns[plr] then return end
        local cCh = plr.CharacterAdded:Connect(function(ch)
            taskDefer(function()
                taskWait(0.25)
                if isCurrentRun() and ch and ch.Parent then
                    freezeCharacterAnimations(ch, plr ~= lp)
                    if plr == lp then
                        lastStreamFocusPos = nil
                        syncStreamingFocus()
                    end
                end
                if plr ~= lp then
                    taskWait(3.5)
                    if isCurrentRun() and ch and ch.Parent then
                        freezeCharacterAnimations(ch, true)
                    end
                end
            end)
        end)
        playerConns[plr] = cCh
    end
    for _, plr in ipairs(Players:GetPlayers()) do
        hookPlayer(plr)
    end
    table.insert(extraConns, Players.PlayerAdded:Connect(hookPlayer))
    table.insert(extraConns, Players.PlayerRemoving:Connect(function(plr)
        local pc = playerConns[plr]
        if pc then
            pcall(function() pc:Disconnect() end)
            playerConns[plr] = nil
        end
        for anim, ac in pairs(animConns) do
            if not anim or not anim.Parent or not anim:IsDescendantOf(game) then
                pcall(function() ac:Disconnect() end)
                animConns[anim] = nil
            end
        end
    end))

    pcall(function()
        local pg = lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 5)
        if pg and DISABLE_3D_RENDER then
            local pgConn = pg.ChildAdded:Connect(function(sg)
                if isCurrentRun() and sg:IsA("ScreenGui") and not isProtectedGui(sg) then
                    pcall(function()
                        if sg.Enabled then
                            sg.Enabled = false
                            if gEnv and type(gEnv.__XUANTAM_DISABLED_GUIS) == "table" then
                                gEnv.__XUANTAM_DISABLED_GUIS[sg] = true
                            end
                        end
                    end)
                    if not strippedGuiRoots[sg] then
                        strippedGuiRoots[sg] = true
                        taskDefer(function()
                            if isCurrentRun() and sg.Parent then
                                pcall(stripGuiSubtreeVisuals, sg, false)
                            end
                        end)
                    end
                end
            end)
            if gEnv then gEnv.__XUANTAM_HEADLESS_PG_CONN = pgConn end
        end
    end)

    -- Watchers for Plots, MysteryStoreCustomers, and Active Event/Zone transitions (all tracked in extraConns)
    pcall(function()
        local watchedPlotsF, watchedCustF, watchedThingsF, watchedActF = nil, nil, nil, nil
        local lastZonePrune = 0
        local function attachPlotsWatcher(plotsF)
            if not plotsF or watchedPlotsF == plotsF then return end
            watchedPlotsF = plotsF
            table.insert(extraConns, plotsF.ChildAdded:Connect(function(pModel)
                if not isCurrentRun() then return end
                taskDelay(1.5, function()
                    if not isCurrentRun() or not pModel or not pModel.Parent then return end
                    local myPlot = resolveLocalPlotModel()
                    if myPlot and pModel ~= myPlot then
                        pruneOneOtherPlot(pModel, myPlot)
                    end
                end)
            end))
            taskDefer(pruneOtherPlayerPlots)
        end
        local function attachCustWatcher(custF)
            if not custF or watchedCustF == custF then return end
            watchedCustF = custF
            table.insert(extraConns, custF.ChildAdded:Connect(function(npc)
                if not isCurrentRun() then return end
                taskDefer(function()
                    taskWait(0.2)
                    if isCurrentRun() and npc and npc.Parent then
                        freezeOneNpcCustomer(npc)
                    end
                end)
            end))
            taskDefer(pruneNpcCustomers)
        end
        local function attachActiveZoneWatcher(actF)
            if not actF or watchedActF == actF then return end
            watchedActF = actF
            table.insert(extraConns, actF.ChildAdded:Connect(function(zone)
                if not isCurrentRun() then return end
                local nowZ = osClock()
                if (nowZ - lastZonePrune) < 5 then return end
                lastZonePrune = nowZ
                taskDelay(1.5, function()
                    if not isCurrentRun() then return end
                    pcall(purgeGameDebris)
                    pcall(pruneOtherPlayerPlots)
                    pcall(pruneNpcCustomers)
                    pcall(stripMapDecorFolders)
                    pcall(sweepStreamedInstanceFx)
                    pcall(sweepSubtree, zone, STRIP_INITIAL_CLASSES, false)
                    pcall(mutePlayerGuiViewports, false)
                    pcall(syncNo3dBackdrop)
                    pcall(syncStreamingFocus)
                    pcall(muteNonCriticalCoreGuis)
                    pcall(unbindVisualRenderSteps)
                    pcall(pruneVisualRenderLoops)
                    pcall(disableVisualLocalScripts)
                    pcall(muteVisualRemoteListeners)
                end)
            end))
        end
        local function attachThingsWatcher(thingsF)
            if not thingsF or watchedThingsF == thingsF then return end
            watchedThingsF = thingsF
            attachPlotsWatcher(thingsF:FindFirstChild("Plots"))
            local icF = thingsF:FindFirstChild("__INSTANCE_CONTAINER")
            if icF then attachActiveZoneWatcher(icF:FindFirstChild("Active")) end
            table.insert(extraConns, thingsF.ChildAdded:Connect(function(ch)
                if not isCurrentRun() or not ch then return end
                if ch.Name == "Plots" then
                    attachPlotsWatcher(ch)
                elseif ch.Name == "__INSTANCE_CONTAINER" then
                    attachActiveZoneWatcher(ch:FindFirstChild("Active"))
                    table.insert(extraConns, ch.ChildAdded:Connect(function(sub)
                        if isCurrentRun() and sub and sub.Name == "Active" then
                            attachActiveZoneWatcher(sub)
                        end
                    end))
                end
            end))
        end
        attachThingsWatcher(Workspace:FindFirstChild("__THINGS"))
        attachCustWatcher(Workspace:FindFirstChild("__MysteryStoreCustomers"))
        table.insert(extraConns, Workspace.ChildAdded:Connect(function(ch)
            if not isCurrentRun() or not ch then return end
            if ch.Name == "__MysteryStoreCustomers" then
                attachCustWatcher(ch)
            elseif ch.Name == "__THINGS" then
                attachThingsWatcher(ch)
            end
        end))
    end)

    -- Initial optimization pass
    stripLightingAndTerrain()
    syncNo3dBackdrop()
    mutePlayerGuiViewports(false)
    muteNonCriticalCoreGuis()
    unbindVisualRenderSteps()
    syncStreamingFocus()
    pruneVisualRenderLoops()
    disableVisualLocalScripts()
    muteVisualWorldFxModules()
    muteVisualRemoteListeners()
    muteOtherPlayers()
    if lp.Character then
        freezeCharacterAnimations(lp.Character, false)
    end
    taskSpawn(function()
        if not isCurrentRun() then return end
        pcall(purgeGameDebris)
        pcall(pruneOtherPlayerPlots)
        pcall(pruneNpcCustomers)
        pcall(stripMapDecorFolders)
        pcall(sweepStreamedInstanceFx)
    end)

    -- One-shot initial budgeted deep-strip sweep on Workspace & ReplicatedStorage prefabs
    taskSpawn(function()
        sweepSubtree(Workspace, STRIP_INITIAL_CLASSES, false)
        if not isCurrentRun() then return end
        sweepSubtree(ReplicatedStorage, STRIP_REP_CLASSES, true)
    end)

    if gEnv then
        gEnv.__XUANTAM_HEADLESS_DONE = true
    end

    -- 7. Prune dead refs, GPU Geom GC pulse, High-Mem guard + dynamic LuauGcGoal, anti-277 boost & phase-jittered keepalive
    local function pruneAllDeadRefs()
        pruneDeadInstanceKeys(strippedGuiRoots)
        pruneDeadInstanceKeys(clutterHidden)
        pruneDeadInstanceKeys(prunedPlotShells)
        pruneDeadInstanceKeys(prunedDecorFolders)
        pruneDeadInstanceKeys(sceneryCleaned)
        pruneDeadInstanceKeys(frozenNpcModels)
        pruneDeadInstanceKeys(scriptVerdictCache)
        for anim, ac in pairs(animConns) do
            if not anim or not anim.Parent or not anim:IsDescendantOf(game) then
                pcall(function() ac:Disconnect() end)
                animConns[anim] = nil
            end
        end
        if type(fxRemoteCache) == "table" and #fxRemoteCache > 0 then
            local keptFx = {}
            for _, inst in ipairs(fxRemoteCache) do
                if inst and inst.Parent then
                    keptFx[#keptFx + 1] = inst
                end
            end
            fxRemoteCache = keptFx
        end
        for oldInst, oldStub in pairs(fxStubs) do
            if not oldInst or not oldInst.Parent then
                pcall(function() oldStub:Disconnect() end)
                fxStubs[oldInst] = nil
            end
        end
        if gEnv then
            for _, tk in ipairs({ "__XUANTAM_DISABLED_GUIS", "__XUANTAM_DISABLED_CGUIS", "__XUANTAM_HIDDEN_RGUI_FRAMES", "__XUANTAM_MUTED_WORLDFX" }) do
                if type(gEnv[tk]) == "table" then
                    pruneDeadInstanceKeys(gEnv[tk])
                end
            end
        end
    end

    local bootClock = osClock()
    local lastGpuGcPulse = 0
    local lastHighMemFlush = 0

    local function tuneDynamicLuauGcGoal()
        if not setfflag then return end
        local luaMb = 0
        pcall(function()
            local v = Stats:GetMemoryUsageMbForTag(Enum.DeveloperMemoryTag.LuaHeap)
            if type(v) == "number" and v > 0 then luaMb = v end
        end)
        if luaMb <= 0 then
            local pscrMb = 0
            pcall(function()
                local ps = Stats:FindFirstChild("PerformanceStats")
                local mn = ps and ps:FindFirstChild("Memory")
                local nd = mn and mn:FindFirstChild("PlaceScriptMemory")
                if nd then
                    local v = nd:GetValue()
                    if type(v) == "number" and v > 0 then pscrMb = v end
                end
            end)
            local gcMb = 0
            pcall(function()
                local kb = collectgarbage("count")
                if type(kb) == "number" and kb > 0 then gcMb = kb / 1024 end
            end)
            luaMb = math.max(pscrMb, gcMb)
        end
        if luaMb >= 65 then
            pcall(setfflag, "LuauGcGoal", "118")
        elseif luaMb > 0 and luaMb < 45 then
            pcall(setfflag, "LuauGcGoal", "105")
        end
    end

    local function maybePulseGpuGeomGc(nowC)
        if not DISABLE_3D_RENDER or (nowC - bootClock) < 180 or (nowC - lastGpuGcPulse) < 600 then return end
        local coreMb = 0
        pcall(function()
            local ps = Stats:FindFirstChild("PerformanceStats")
            local mn = ps and ps:FindFirstChild("Memory")
            local cm = mn and mn:FindFirstChild("CoreMemory")
            if cm then coreMb = cm:GetValue() end
        end)
        if coreMb < 260 then return end
        lastGpuGcPulse = nowC
        pcall(function()
            syncNo3dBackdrop()
            RunService:Set3dRenderingEnabled(true)
            local tEnd = osClock() + 0.8
            for _ = 1, 5 do
                if not isCurrentRun() or osClock() >= tEnd then break end
                RunService.RenderStepped:Wait()
            end
        end)
        pcall(function() RunService:Set3dRenderingEnabled(false) end)
    end

    local function checkHighMemGuard()
        if not DISABLE_3D_RENDER then return end
        local nowC = osClock()
        if (nowC - bootClock) < 120 or (nowC - lastHighMemFlush) < 180 then return end
        local gp = false
        pcall(function() gp = (lp and lp.GameplayPaused == true) end)
        if gp then return end
        pcall(maybePulseGpuGeomGc, nowC)
        pcall(tuneDynamicLuauGcGoal)
        local totMb = 0
        pcall(function() totMb = Stats:GetTotalMemoryUsageMb() end)
        if totMb >= 1100 then
            lastHighMemFlush = nowC
            pcall(purgeGameDebris)
            pcall(sweepStreamedInstanceFx)
            pcall(mutePlayerGuiViewports, false, true)
            pcall(pruneAllDeadRefs)
        end
    end

    local lastPingBoostAt = 0
    local pingSpikeStreak = 0
    local function checkPingBurstBoost()
        if IDLE_FPS_CAP >= TARGET_FPS_CAP then return end
        local nowC = osClock()
        if nowC < fpsBoostUntil or (nowC - lastPingBoostAt) < 60 then
            pingSpikeStreak = 0
            return
        end
        local okP, pSec = pcall(function() return lp and lp.GetNetworkPing and lp:GetNetworkPing() end)
        local pingSpike = (okP and type(pSec) == "number" and pSec >= 0.45 and pSec < 60)
        local severeSpike = (pingSpike and pSec >= 1.2)
        local frameSpike = false
        if not pingSpike then
            local okF, hbMs = pcall(function() return Stats.HeartbeatTimeMs end)
            if okF and type(hbMs) == "number" and hbMs >= 220 and hbMs < 30000 then
                frameSpike = true
                if hbMs >= 600 then severeSpike = true end
            end
        end
        if pingSpike or frameSpike then
            pingSpikeStreak = pingSpikeStreak + 1
            if severeSpike or pingSpikeStreak >= 2 then
                pingSpikeStreak = 0
                lastPingBoostAt = nowC
                fpsBoostUntil = nowC + 20
                reapplyDynamicFastFlags()
            end
        else
            pingSpikeStreak = 0
        end
    end

    -- Delayed 25s pass: catches late-loaded VFX remotes, BindToRenderStep, CoreGuis, plots, decor & late GUIs
    taskDelay(25, function()
        if not isCurrentRun() then return end
        pcall(pruneOtherPlayerPlots)
        pcall(pruneNpcCustomers)
        pcall(stripMapDecorFolders)
        pcall(sweepStreamedInstanceFx)
        pcall(mutePlayerGuiViewports, false)
        pcall(syncNo3dBackdrop)
        pcall(syncStreamingFocus)
        pcall(muteNonCriticalCoreGuis)
        pcall(unbindVisualRenderSteps)
        pcall(pruneVisualRenderLoops)
        pcall(disableVisualLocalScripts)
        pcall(muteVisualWorldFxModules)
        pcall(muteVisualRemoteListeners)
        pcall(muteOtherPlayers)
        pcall(purgePureScenery)
        for _, dName in ipairs({"__DEBRIS", "Debris"}) do
            local df = Workspace:FindFirstChild(dName)
            if df then pcall(cleanTopDebrisFolder, df) end
        end
        reapplyDynamicFastFlags()
        pcall(tuneDynamicLuauGcGoal)
        if lp and lp.Character and (not isPs99Game() or lp:GetAttribute("__LOADED") == true) then
            local settleAt = osClock() + 15
            local minBootFloor = GOVERNOR_BOOT_CLOCK + 90
            if settleAt < minBootFloor then settleAt = minBootFloor end
            if fpsBoostUntil > settleAt then fpsBoostUntil = settleAt end
        end
    end)

    if DISABLE_3D_RENDER then
        taskSpawn(function()
            while isCurrentRun() do
                taskWait(2.5)
                if not isCurrentRun() then break end
                syncStreamingFocus()
            end
        end)
    end

    -- Deterministic per-tab phase jitter spreads multi-tab sweeps across the clock
    local tabPhaseJitter = ((lp and tonumber(lp.UserId) or 0) % 13) * 0.8
    local firstTick = true
    local tickCount = 0
    while isCurrentRun() do
        taskWait(firstTick and (15.0 + tabPhaseJitter) or 15.0)
        firstTick = false
        if not isCurrentRun() then break end
        tickCount = tickCount + 1
        checkPingBurstBoost()
        enforceFpsGovernor()
        if DISABLE_3D_RENDER then
            pcall(function() RunService:Set3dRenderingEnabled(false) end)
            syncNo3dBackdrop()
            syncStreamingFocus()
        end
        pcall(function()
            for _, dName in ipairs({"__DEBRIS", "Debris"}) do
                local df = Workspace:FindFirstChild(dName)
                if df then cleanTopDebrisFolder(df) end
            end
        end)
        if (tickCount % 4) == 0 then
            pcall(function()
                if DISABLE_3D_RENDER then
                    mutePlayerGuiViewports(true)
                    muteNonCriticalCoreGuis()
                end
                unbindVisualRenderSteps()
                pruneVisualRenderLoops()
                pruneAllDeadRefs()
                if (tickCount % 12) == 0 then
                    sweepStreamedInstanceFx()
                    pcall(purgePureScenery)
                end
                if DISABLE_3D_RENDER and (tickCount % 48) == 0 then
                    local gpNow = false
                    pcall(function() gpNow = (lp and lp.GameplayPaused == true) end)
                    if not gpNow then
                        mutePlayerGuiViewports(false, true)
                        purgeGameDebris()
                    end
                end
                checkHighMemGuard()
            end)
        end
        if (tickCount % 120) == 0 then
            reapplyDynamicFastFlags()
        end
    end
end)
"""


def build_lua_headless_ram(idle_fps: int = 5) -> str:
    """Generates xuantam_headless_ram.lua with clamped idle_fps (3..15) and versioned signature."""
    try:
        fps = max(3, min(15, int(idle_fps)))
    except (TypeError, ValueError):
        fps = 5
    target_fps = max(10, fps)
    sig = f"xuantam_v97_maxopt_{fps}fps"
    return (
        _LUA_HEADLESS_RAM_TEMPLATE
        .replace("__HEADLESS_CFG_SIG__", sig)
        .replace("__TARGET_FPS_CAP__", str(target_fps))
        .replace("__IDLE_FPS_CAP__", str(fps))
    )


LUA_HEADLESS_RAM = build_lua_headless_ram(5)

LUA_CONSOLE_BRIDGE = r"""-- Managed by XUANTAM REJOIN v5.3: Local File-System Heartbeat Bridge (Zero Network Upload)
local BRIDGE_VER = 21
local gEnv = (type(getgenv) == "function" and getgenv()) or nil
if gEnv and gEnv.__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER then return end
if gEnv then
    for _, k in ipairs({ "__XUANTAM_BRIDGE_HB_CONN", "__XUANTAM_BRIDGE_TP_CONN" }) do
        local c = gEnv[k]
        if c then pcall(function() c:Disconnect() end) end
        gEnv[k] = nil
    end
    if type(gEnv.__XUANTAM_BRIDGE_CONNS) == "table" then
        for _, c in ipairs(gEnv.__XUANTAM_BRIDGE_CONNS) do
            if c then pcall(function() c:Disconnect() end) end
        end
    end
    gEnv.__XUANTAM_BRIDGE_CONNS = {}
    gEnv.__XUANTAM_CONSOLE_BRIDGE = true
    gEnv.__XUANTAM_CONSOLE_BRIDGE_VER = BRIDGE_VER
    gEnv.__XUANTAM_CONSOLE_BRIDGE_RUN = (tonumber(gEnv.__XUANTAM_CONSOLE_BRIDGE_RUN) or 0) + 1
end
local BRIDGE_RUN_ID = gEnv and gEnv.__XUANTAM_CONSOLE_BRIDGE_RUN or 0

local function isCurrentBridge()
    if not gEnv then return true end
    return gEnv.__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER and gEnv.__XUANTAM_CONSOLE_BRIDGE_RUN == BRIDGE_RUN_ID
end

local Players = game:GetService("Players")
local HttpService = game:GetService("HttpService")
local GuiService = game:GetService("GuiService")
local Workspace = nil
pcall(function() Workspace = game:GetService("Workspace") end)
local CoreGui = nil
pcall(function() CoreGui = game:GetService("CoreGui") end)
local ReplicatedStorage = nil
pcall(function() ReplicatedStorage = game:GetService("ReplicatedStorage") end)
local taskWait = task.wait
local taskSpawn = task.spawn
local osClock = os.clock
local osTime = os.time
local mathFloor = math.floor
local mathHuge = math.huge
local stringSub = string.sub
local stringMatch = string.match

taskSpawn(function()
    local lp = Players.LocalPlayer
    while isCurrentBridge() and not lp do
        taskWait(0.5)
        lp = Players.LocalPlayer
    end
    if not isCurrentBridge() or not writefile then return end

    local bridgeConns = (gEnv and type(gEnv.__XUANTAM_BRIDGE_CONNS) == "table" and gEnv.__XUANTAM_BRIDGE_CONNS) or {}
    if gEnv then gEnv.__XUANTAM_BRIDGE_CONNS = bridgeConns end
    local function trackBridgeConn(c)
        if c then
            bridgeConns[#bridgeConns + 1] = c
        end
    end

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

    local teleportState = ""
    local teleportTs = 0
    local lastWriteClock = -1e9
    local prevWorldReady = nil
    local prevTeleportState = nil
    local prevGameplayPaused = nil

    local hugeCount = -1
    local titanicCount = -1
    local gemsCount = -1
    local lastAssetScan = -1e9
    local assetScannedOnce = false
    local cachedSaveMod = nil
    local cachedPetsDir = nil
    local cachedCurrencyCmds = nil

    pcall(function()
        local tpConn = lp.OnTeleport:Connect(function(tpState)
            if not isCurrentBridge() then return end
            local stName = tostring(tpState and tpState.Name or tpState or "")
            if stName == "Started" or stName == "InProgress" then
                teleportState = stName
                teleportTs = osTime()
            elseif stName == "Failed" then
                teleportState = "Failed"
                teleportTs = osTime()
            else
                teleportState = ""
            end
        end)
        if gEnv then gEnv.__XUANTAM_BRIDGE_TP_CONN = tpConn end
        trackBridgeConn(tpConn)
    end)

    local function scanPs99Assets(nowClock)
        local saveData = nil
        pcall(function()
            if not cachedSaveMod and ReplicatedStorage then
                local lib = ReplicatedStorage:FindFirstChild("Library")
                local cli = lib and lib:FindFirstChild("Client")
                local saveInst = cli and cli:FindFirstChild("Save")
                if saveInst then
                    local okReq, mod = pcall(require, saveInst)
                    if okReq and type(mod) == "table" then
                        cachedSaveMod = mod
                    end
                end
            end
            if cachedSaveMod and type(cachedSaveMod.Get) == "function" then
                local okGet, sd = pcall(cachedSaveMod.Get)
                if okGet and type(sd) == "table" then
                    saveData = sd
                end
            end
        end)

        if not cachedPetsDir then
            pcall(function()
                if not ReplicatedStorage then return end
                local lib = ReplicatedStorage:FindFirstChild("Library")
                local dir = lib and lib:FindFirstChild("Directory")
                local petsInst = dir and dir:FindFirstChild("Pets")
                if petsInst then
                    local okReq, mod = pcall(require, petsInst)
                    if okReq and type(mod) == "table" then
                        cachedPetsDir = mod
                    end
                end
            end)
        end

        -- 1. Scan Huge & Titanic pets from Save.Get().Inventory.Pet
        pcall(function()
            local inv = saveData and saveData.Inventory
            local petInv = type(inv) == "table" and inv.Pet or nil
            if type(petInv) ~= "table" then return end
            local h = 0
            local t = 0
            for _, petData in pairs(petInv) do
                if type(petData) == "table" then
                    local id = petData.id
                    if type(id) == "string" and id ~= "" then
                        local rawAm = tonumber(petData._am)
                        local amt = 1
                        if rawAm ~= nil then
                            if rawAm == rawAm and rawAm > 0 and rawAm < mathHuge then
                                amt = mathFloor(rawAm)
                            else
                                amt = 0
                            end
                        end
                        if amt > 0 then
                            local dirEntry = cachedPetsDir and cachedPetsDir[id]
                            local isTitanic = (type(dirEntry) == "table" and dirEntry.titanic == true)
                                or stringSub(id, 1, 8) == "Titanic "
                            if isTitanic then
                                t = t + amt
                            elseif (type(dirEntry) == "table" and dirEntry.huge == true)
                                or stringSub(id, 1, 5) == "Huge " then
                                h = h + amt
                            end
                        end
                    end
                end
            end
            hugeCount = h
            titanicCount = t
        end)

        -- 2. Scan Gems (Diamonds): Inventory.Currency -> CurrencyCmds.Get -> leaderstats
        local g = -1
        pcall(function()
            local inv = saveData and saveData.Inventory
            local currInv = type(inv) == "table" and inv.Currency or nil
            if type(currInv) ~= "table" then return end
            local total = 0
            local found = false
            for _, item in pairs(currInv) do
                if type(item) == "table" and item.id == "Diamonds" then
                    found = true
                    local n = tonumber(item._am) or 0
                    if n == n and n > 0 and n < mathHuge then
                        total = total + mathFloor(n)
                    end
                end
            end
            if found then
                g = total
            end
        end)

        if g < 0 then
            pcall(function()
                if not cachedCurrencyCmds and ReplicatedStorage then
                    local lib = ReplicatedStorage:FindFirstChild("Library")
                    local cli = lib and lib:FindFirstChild("Client")
                    local cmdInst = cli and cli:FindFirstChild("CurrencyCmds")
                    if cmdInst then
                        local okReq, mod = pcall(require, cmdInst)
                        if okReq and type(mod) == "table" then
                            cachedCurrencyCmds = mod
                        end
                    end
                end
                if cachedCurrencyCmds and type(cachedCurrencyCmds.Get) == "function" then
                    local okGet, val = pcall(cachedCurrencyCmds.Get, "Diamonds")
                    local n = okGet and tonumber(val) or nil
                    if n and n == n and n >= 0 and n < mathHuge then
                        g = mathFloor(n)
                    end
                end
            end)
        end

        if g < 0 then
            pcall(function()
                local ls = lp:FindFirstChild("leaderstats")
                local dm = ls and ls:FindFirstChild("Diamonds")
                if dm then
                    local n = tonumber(dm.Value)
                    if n and n == n and n >= 0 and n < mathHuge then
                        g = mathFloor(n)
                    end
                end
            end)
        end

        if g >= 0 then
            gemsCount = g
        end
        if hugeCount >= 0 and gemsCount >= 0 then
            assetScannedOnce = true
            lastAssetScan = nowClock
        elseif assetScannedOnce then
            lastAssetScan = nowClock
        end
    end

    local function detectDisconnect()
        local errCode = 0
        local errMsg = ""
        pcall(function()
            local ec = GuiService:GetErrorCode()
            if ec and ec.Value and ec.Value > 0 then errCode = ec.Value end
        end)
        pcall(function()
            if type(GuiService.GetErrorMessage) == "function" then
                local m = GuiService:GetErrorMessage()
                if type(m) == "string" and m ~= "" then
                    errMsg = stringSub(m, 1, 160)
                end
            end
        end)
        if errCode > 0 then return tostring(errCode), errMsg, true end

        local hasPrompt = false
        local promptCode = ""
        local promptMsg = errMsg
        pcall(function()
            if not CoreGui then return end
            local rpq = CoreGui:FindFirstChild("RobloxPromptGui")
            local ov = rpq and rpq:FindFirstChild("promptOverlay")
            local ep = ov and ov:FindFirstChild("ErrorPrompt")
            if ep and (not ep:IsA("GuiObject") or ep.Visible) then
                hasPrompt = true
                for _, d in ipairs(ep:GetDescendants()) do
                    if d:IsA("TextLabel") and type(d.Text) == "string" and d.Text ~= "" then
                        local txt = d.Text
                        if promptMsg == "" and #txt > 4 then
                            promptMsg = stringSub(txt, 1, 160)
                        end
                        local hit = stringMatch(txt, "Error Code:%s*(%d+)")
                            or stringMatch(txt, "M[ãa]%s*[Ll][ỗo]i:%s*(%d+)")
                            or stringMatch(txt, "M[ãÃaA]+%s*[Ll][ỗỖoO]+[iI]%s*:%s*(%d+)")
                            or stringMatch(txt, "%((%d%d%d)%)")
                        if hit then promptCode = hit break end
                    end
                end
            end
        end)
        if hasPrompt then
            return (promptCode ~= "" and promptCode or "PROMPT"), promptMsg, true
        end
        return "", "", false
    end

    local function writeHb(forceWrite)
        local now = osClock()
        local gameLoaded = false
        pcall(function() gameLoaded = (game:IsLoaded() == true) end)
        local worldReady = gameLoaded
        local isPs99 = (tonumber(game.GameId) == 3317771874)
        if gameLoaded and isPs99 then
            pcall(function()
                local lib = ReplicatedStorage and ReplicatedStorage:FindFirstChild("Library")
                if lib and lib:GetAttribute("IsLoaded") == true and lp:GetAttribute("__LOADED") == true then
                    worldReady = true
                else
                    worldReady = false
                end
            end)
        end

        if teleportState ~= "" and (osTime() - teleportTs) > 90 then
            teleportState = ""
        end

        local gameplayPaused = false
        pcall(function()
            gameplayPaused = (lp and lp.GameplayPaused == true) or false
        end)

        local errStr, errMsg, hasPrompt = detectDisconnect()
        local stateChanged = (prevWorldReady ~= worldReady)
            or (prevTeleportState ~= teleportState)
            or (prevGameplayPaused ~= gameplayPaused)
        if not forceWrite and not hasPrompt and not stateChanged and (now - lastWriteClock) < 15.0 then
            return
        end

        lastWriteClock = now
        prevWorldReady = worldReady
        prevTeleportState = teleportState
        prevGameplayPaused = gameplayPaused

        if isPs99 and worldReady == true and (not assetScannedOnce or (now - lastAssetScan) >= 60) then
            pcall(scanPs99Assets, now)
        end

        local dgt = -1
        pcall(function()
            if Workspace and Workspace.DistributedGameTime ~= nil then
                local v = tonumber(Workspace.DistributedGameTime)
                if v and v == v and v >= 0 and v < mathHuge then
                    dgt = mathFloor(v)
                end
            end
        end)

        local payload = {
            user_id = uid,
            username = lp.Name,
            game_id = game.GameId,
            place_id = game.PlaceId,
            job_id = game.JobId,
            headless = (gEnv and gEnv.__XUANTAM_HEADLESS_DONE == true) or false,
            game_loaded = gameLoaded,
            world_ready = worldReady,
            gameplay_paused = gameplayPaused,
            teleport_state = teleportState,
            teleport_ts = teleportTs,
            error_prompt = hasPrompt,
            error_code = errStr,
            error_message = errMsg,
            huge_count = hugeCount,
            titanic_count = titanicCount,
            gems = gemsCount,
            dgt = dgt,
            ts = osTime(),
        }
        local ok, enc = pcall(HttpService.JSONEncode, HttpService, payload)
        if ok and enc then
            if not pcall(writefile, hbPath, enc) then
                ensureDirs()
                pcall(writefile, hbPath, enc)
            end
        end
    end

    -- Instant event-driven disconnect notification (zero Heartbeat polling overhead)
    pcall(function()
        if GuiService and GuiService.ErrorMessageChanged then
            trackBridgeConn(GuiService.ErrorMessageChanged:Connect(function()
                if not isCurrentBridge() then return end
                taskSpawn(function() pcall(writeHb, true) end)
            end))
        end
    end)

    pcall(function()
        local overlayWatched = nil
        local function bindPromptOverlay(ov)
            if not ov or overlayWatched == ov then return end
            overlayWatched = ov
            trackBridgeConn(ov.ChildAdded:Connect(function(ch)
                if not isCurrentBridge() then return end
                if ch and ch.Name == "ErrorPrompt" then
                    taskSpawn(function() pcall(writeHb, true) end)
                end
            end))
        end
        local function tryBindPromptGui()
            if not CoreGui then return false end
            local rpq = CoreGui:FindFirstChild("RobloxPromptGui")
            local ov = rpq and rpq:FindFirstChild("promptOverlay")
            if ov then
                bindPromptOverlay(ov)
                return true
            end
            return false
        end
        if not tryBindPromptGui() and CoreGui then
            trackBridgeConn(CoreGui.ChildAdded:Connect(function(ch)
                if not isCurrentBridge() then return end
                if ch and ch.Name == "RobloxPromptGui" then
                    taskSpawn(function()
                        local ov = ch:FindFirstChild("promptOverlay") or ch:WaitForChild("promptOverlay", 5)
                        if isCurrentBridge() and ov then
                            bindPromptOverlay(ov)
                        end
                    end)
                end
            end))
        end
    end)

    pcall(writeHb, true)
    while isCurrentBridge() do
        taskWait(5.0)
        if not isCurrentBridge() then break end
        pcall(writeHb, false)
    end
end)
"""

LUA_TABNAME = r"""-- Managed by XUANTAM REJOIN v5.0: High-Contrast Account Name Overlay
local gEnv = (type(getgenv) == "function" and getgenv()) or nil
if gEnv and gEnv.__XUANTAM_TAB_OVERLAY then return end
if gEnv then gEnv.__XUANTAM_TAB_OVERLAY = true end

local Players = game:GetService("Players")
local CoreGui = game:GetService("CoreGui")
local taskWait = task.wait

task.spawn(function()
    local lp = Players.LocalPlayer
    while not lp do
        taskWait(0.5)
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
    "xuantam_headless_ram.lua": LUA_HEADLESS_RAM,
    "xuantam_console_bridge.lua": LUA_CONSOLE_BRIDGE,
    "xuantam_tabname.lua": LUA_TABNAME,
}

DEPRECATED_LUA_SCRIPTS = ("xuantam_leaderboard_hud.lua",)

# ==============================================================================
# ATOMIC I/O, ROTATING LOGGER & BACKWARD-COMPATIBLE CONFIG
# ==============================================================================
_LOGGER = logging.getLogger("xuantam_rejoin")
_LOGGER.addHandler(logging.NullHandler())


def ensure_dirs(path: str = BASE_DIR) -> None:
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass


def setup_rotating_logger(
    log_dir: str = LOGS_DIR,
    level: str = "INFO",
    max_bytes: int = 2097152,
    backup_count: int = 3,
) -> logging.Logger:
    """Configures bounded RotatingFileHandler with zero stdout interference for TUI."""
    ensure_dirs(log_dir)
    logger = logging.getLogger("xuantam_rejoin")
    lvl = getattr(logging, str(level or "INFO").upper(), logging.INFO)
    logger.setLevel(lvl)
    for h in list(logger.handlers):
        try:
            h.close()
        except OSError:
            pass
        logger.removeHandler(h)
    try:
        log_path = os.path.join(log_dir, "xuantam_rejoin.log")
        handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=max(65536, int(max_bytes)),
            backupCount=max(1, int(backup_count)),
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
        )
        logger.addHandler(handler)
    except OSError:
        logger.addHandler(logging.NullHandler())
    logger.propagate = False
    return logger


def atomic_write_text(path: str, text: str) -> bool:
    """Atomic write: unique tmp -> flush -> fsync -> os.replace. Never corrupts target."""
    parent = os.path.dirname(path)
    if parent:
        ensure_dirs(parent)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        return True
    except OSError as exc:
        _LOGGER.warning("atomic_write_text failed for %s: %s", path, exc)
        try:
            if os.path.exists(tmp):
                os.unlink(tmp)
        except OSError:
            pass
        return False


def atomic_write_json(path: str, data: object) -> bool:
    """Atomic JSON writer (compact enough for fast writes, readable for user edits)."""
    try:
        payload = json.dumps(data, indent=2, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        _LOGGER.warning("JSON serialize failed for %s: %s", path, exc)
        return False
    return atomic_write_text(path, payload)


def load_json(path: str, default: object) -> object:
    if not os.path.exists(path):
        return dict(default) if isinstance(default, dict) else default
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(default, dict) and isinstance(data, dict):
            merged = dict(default)
            merged.update(data)
            return merged
        return data
    except (OSError, ValueError) as exc:
        _LOGGER.warning("load_json fallback for %s: %s", path, exc)
        return dict(default) if isinstance(default, dict) else default


def load_config_with_status(
    path: str,
    fallback: dict[str, object] | None = None,
) -> tuple[dict[str, object], str]:
    """Loads v4.4/v5.0 config safely. Returns (cfg, status) where status in {'missing','error','upgraded','ok'}."""
    base = dict(fallback) if isinstance(fallback, dict) else dict(DEFAULT_CONFIG)
    if not os.path.exists(path):
        return base, "missing"
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            _LOGGER.warning("Config %s is not a JSON object; keeping file untouched and using fallback.", path)
            return base, "error"
    except (OSError, ValueError) as exc:
        _LOGGER.warning("Corrupt/unreadable config %s (%s); keeping file untouched and using fallback.", path, exc)
        return base, "error"

    merged = dict(DEFAULT_CONFIG)
    merged.update(base)
    merged.update(raw)

    # Mirror legacy v4.4 timing keys into new v5.0 keys only if new keys weren't explicitly set
    if "launch_stagger_seconds" not in raw and "stagger_delay_sec" in raw:
        merged["launch_stagger_seconds"] = raw["stagger_delay_sec"]
    if "post_launch_grace_period" not in raw and "boot_grace_sec" in raw:
        merged["post_launch_grace_period"] = raw["boot_grace_sec"]
    if "loading_timeout_sec" not in raw and "check_ui_time" in raw:
        merged["loading_timeout_sec"] = raw["check_ui_time"]

    # Auto-migrate v5.1/v5.2 overly sensitive RAM rotation defaults to v5.3 safe values
    try:
        raw_schema_ver = int(raw.get("config_schema_ver", 0) or 0)
    except (TypeError, ValueError):
        raw_schema_ver = 0
    migrated = False
    if raw_schema_ver < 53:
        if raw.get("ram_tab_max_rss_mb") == 1400:
            merged["ram_tab_max_rss_mb"] = 0
            migrated = True
        if raw.get("ram_rotate_free_mb") == 850:
            merged["ram_rotate_free_mb"] = 550
            migrated = True
        if raw.get("ram_rotate_cooldown_sec") == 180:
            merged["ram_rotate_cooldown_sec"] = 600
            migrated = True
        merged["config_schema_ver"] = 53
        migrated = True

    missing_keys = any(k not in raw for k in DEFAULT_CONFIG)
    return merged, ("upgraded" if (missing_keys or migrated) else "ok")


def load_config_compat(path: str, fallback: dict[str, object] | None = None) -> dict[str, object]:
    """Loads v4.4/v5.0 config safely, mirroring legacy keys when new keys are absent."""
    cfg, _ = load_config_with_status(path, fallback=fallback)
    return cfg


def write_daemon_heartbeat(path: str, payload: dict[str, object]) -> bool:
    return atomic_write_json(path, payload)


# ==============================================================================
# DISCORD LUARMOR AUTO RESET HWID ENGINE (OPTION 15) + SMART WEBHOOK NOTIFIER
# ==============================================================================
DISCORD_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _build_super_properties() -> str:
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


def clean_discord_token(raw_token: str) -> str:
    tok = (raw_token or "").strip().strip('"').strip("'")
    if tok.lower().startswith("bearer "):
        tok = tok[7:].strip()
    return tok


def mask_token(tok: str) -> str:
    t = clean_discord_token(tok)
    if not t:
        return "Not Set"
    if len(t) <= 12:
        return "***" + t[-3:]
    return t[:6] + "..." + t[-4:]


def parse_discord_message_url(url: str) -> tuple[str | None, str | None, str | None]:
    m = _RE_DISCORD_MSG_URL.search((url or "").strip())
    if not m:
        return None, None, None
    return m.group(1), m.group(2), m.group(3)


def _discord_headers(token: str, referer_url: str = "https://discord.com/channels/@me") -> dict[str, str]:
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


def _curl_http_json(
    method: str,
    url: str,
    headers: dict[str, str],
    body_str: str | None = None,
    timeout: int = 12,
) -> tuple[int, dict[str, object] | list[object], str, dict[str, str]]:
    curl_bin = None
    for cand in ("/data/data/com.termux/files/usr/bin/curl", "/system/bin/curl", "curl"):
        if cand == "curl" or os.path.isfile(cand):
            curl_bin = cand
            break
    if not curl_bin:
        return 0, {}, "curl not available", {}
    cmd = [curl_bin, "-sS", "-m", str(timeout), "-X", method, "-w", "\n%{http_code}"]
    for k, v in headers.items():
        cmd.extend(["-H", f"{k}: {v}"])
    if body_str is not None:
        cmd.extend(["--data-raw", body_str])
    cmd.append(url)
    rc, out, err = run_cmd(cmd, timeout=timeout + 3)
    if rc != 0 or "\n" not in out:
        return 0, {}, err or f"curl rc={rc}", {}
    raw_body, code_str = out.rsplit("\n", 1)
    try:
        status = int(code_str.strip())
    except ValueError:
        status = 0
    try:
        data = json.loads(raw_body) if raw_body.strip() else {}
    except ValueError:
        data = {"raw": raw_body[:200]}
    return status, data, "", {}


def _http_json(
    method: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, object] | None = None,
    timeout: int = 10,
) -> tuple[int, dict[str, object] | list[object], str, dict[str, str]]:
    body_str = json.dumps(payload, separators=(",", ":")) if payload is not None else None
    if not HAS_WORKING_SSL:
        return _curl_http_json(method, url, headers, body_str=body_str, timeout=timeout)
    body = body_str.encode("utf-8") if body_str is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.getcode() or 0
            resp_hdrs = {k.lower(): v for k, v in resp.headers.items()}
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw) if raw.strip() else {}
            return status, data, "", resp_hdrs
    except urllib.error.HTTPError as e:
        resp_hdrs = {k.lower(): v for k, v in (e.headers.items() if e.headers else [])}
        raw = ""
        try:
            raw = e.read().decode("utf-8", errors="replace")
        except OSError:
            pass
        try:
            data = json.loads(raw) if raw.strip() else {}
        except ValueError:
            data = {"raw": raw[:200]}
        return e.code, data, str(e), resp_hdrs
    except (urllib.error.URLError, OSError, ValueError) as e:
        low_err = str(e).lower()
        if "ssl" in low_err or "x509" in low_err:
            return _curl_http_json(method, url, headers, body_str=body_str, timeout=timeout)
        return 0, {}, str(e), {}


def _discord_http_json(
    method: str,
    url: str,
    token: str,
    payload: dict[str, object] | None = None,
    referer_url: str = "https://discord.com/channels/@me",
    timeout: int = 12,
) -> tuple[int, dict[str, object] | list[object], str]:
    status, data, err, _ = _http_json(
        method,
        url,
        _discord_headers(token, referer_url=referer_url),
        payload=payload,
        timeout=timeout,
    )
    return status, data, err


def validate_discord_token(token: str) -> tuple[bool, str]:
    tok = clean_discord_token(token)
    if not tok:
        return False, "Empty token"
    code, data, err = _discord_http_json("GET", "https://discord.com/api/v9/users/@me", tok)
    if code == 200 and isinstance(data, dict) and data.get("id"):
        return True, f"{data.get('username', 'unknown')} (ID: {data.get('id', '')})"
    msg = data.get("message", err) if isinstance(data, dict) else err
    return False, f"HTTP {code}: {msg}"


def find_reset_hwid_button(message_obj: object) -> tuple[str | None, str | None]:
    if not isinstance(message_obj, dict):
        return None, None
    fallback_btn = None
    for row in message_obj.get("components", []) or []:
        if not isinstance(row, dict):
            continue
        for comp in row.get("components", []) or []:
            if not isinstance(comp, dict) or comp.get("type") != 2:
                continue
            cid = comp.get("custom_id")
            if not cid:
                continue
            lbl = str(comp.get("label") or "").strip()
            low_lbl = lbl.lower()
            low_cid = str(cid).lower()
            if "reset hwid" in low_lbl or "reset_hwid" in low_cid or "resethwid" in low_cid:
                return str(cid), lbl or "Reset HWID"
            if fallback_btn is None and ("hwid" in low_lbl or "hwid" in low_cid):
                fallback_btn = (str(cid), lbl or "HWID")
    return fallback_btn if fallback_btn else (None, None)


def trigger_discord_hwid_reset(token: str, message_url: str) -> tuple[bool, str]:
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
    """Event-driven background worker (0% idle CPU) for Option 15 HWID resets."""

    __slots__ = ("_cfg", "_last_attempt_mono", "_lock", "_log_cb", "_pending_reason", "_running", "_thread", "_wake")

    def __init__(self, cfg: dict[str, object], log_cb):
        self._cfg = cfg
        self._log_cb = log_cb
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._pending_reason = ""
        self._last_attempt_mono = -1e9
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="xt-hwid", daemon=True)
        self._thread.start()

    def request_reset(self, reason: str) -> None:
        if not self._cfg.get("auto_reset_hwid"):
            return
        if not clean_discord_token(str(self._cfg.get("discord_token", ""))):
            return
        with self._lock:
            self._pending_reason = reason
        self._wake.set()

    def stop(self) -> None:
        self._running = False
        self._wake.set()
        self._thread.join(timeout=1.5)

    def _loop(self) -> None:
        while self._running:
            self._wake.wait()
            self._wake.clear()
            if not self._running:
                break
            wait_s = 0.0
            reason = ""
            cooldown = max(15.0, float(self._cfg.get("hwid_reset_cooldown_sec", 60)))
            now_m = time.monotonic()
            with self._lock:
                if self._pending_reason:
                    elapsed = now_m - self._last_attempt_mono
                    if elapsed >= cooldown:
                        reason = self._pending_reason
                        self._pending_reason = ""
                        self._last_attempt_mono = now_m
                    else:
                        wait_s = cooldown - elapsed
            if wait_s > 0.0:
                self._wake.wait(timeout=wait_s)
                if not self._running:
                    break
                with self._lock:
                    if self._pending_reason and (time.monotonic() - self._last_attempt_mono) >= cooldown:
                        reason = self._pending_reason
                        self._pending_reason = ""
                        self._last_attempt_mono = time.monotonic()
            if reason:
                ok, msg = trigger_discord_hwid_reset(
                    str(self._cfg.get("discord_token", "")),
                    str(self._cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL)),
                )
                self._log_cb(f"{'[HWID OK]' if ok else '[HWID !]'} ({reason}) {msg}")


_RE_NON_TAG_CHARS = re.compile(r"[^A-Za-z0-9._-]+")
_RE_NON_ALNUM = re.compile(r"[^A-Za-z0-9]+")


def get_machine_tag(cfg: dict[str, object] | None = None) -> str:
    """Returns configured machine_name or compact '<model>-<last4_android_id>' from cached HW info."""
    if cfg is not None:
        custom = str(cfg.get("machine_name", "") or "").strip()
        if custom:
            return custom[:40]
    dev_model, dev_aid = get_device_hw_info()
    raw_model = (dev_model or "Device").strip()
    compact_model = _RE_NON_TAG_CHARS.sub("-", raw_model).strip("-")[:18] or "Device"
    clean_aid = _RE_NON_ALNUM.sub("", (dev_aid or ""))
    aid_tail = clean_aid[-4:].lower() if len(clean_aid) >= 4 else (clean_aid.lower() or "0000")
    return f"{compact_model}-{aid_tail}"


class DiscordWebhookNotifier:
    """Async bounded Discord webhook queue honoring HTTP 429 Retry-After & dedup."""

    __slots__ = (
        "_cfg",
        "_dedup_ts",
        "_lock",
        "_log_cb",
        "_next_send_mono",
        "_post_fn",
        "_queue",
        "_running",
        "_thread",
        "_wake",
    )

    def __init__(self, cfg: dict[str, object], log_cb=None, post_fn=None):
        self._cfg = cfg
        self._log_cb = log_cb
        self._post_fn = post_fn
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._queue: collections.deque[tuple[str, dict[str, object], float]] = collections.deque(maxlen=64)
        self._dedup_ts: dict[str, float] = {}
        self._next_send_mono = 0.0
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="xt-webhook", daemon=True)
        self._thread.start()

    @property
    def enabled(self) -> bool:
        return bool(str(self._cfg.get("discord_webhook_url", "") or "").strip())

    def enqueue(
        self,
        dedup_key: str,
        title: str,
        description: str,
        color: int = 0x38BDF8,
        fields: list[dict[str, object]] | None = None,
        cooldown_sec: float = 120.0,
    ) -> bool:
        url = str(self._cfg.get("discord_webhook_url", "") or "").strip()
        if not url:
            return False
        now_m = time.monotonic()
        with self._lock:
            last = self._dedup_ts.get(dedup_key, -1e9)
            if (now_m - last) < cooldown_sec:
                return False
            self._dedup_ts[dedup_key] = now_m
            if len(self._dedup_ts) > 128:
                oldest = sorted(self._dedup_ts.items(), key=lambda kv: kv[1])[:32]
                for k, _ in oldest:
                    self._dedup_ts.pop(k, None)
            mtag = get_machine_tag(self._cfg)
            tag_prefix = f"[{mtag}]"
            full_title = title if title.startswith(tag_prefix) else f"{tag_prefix} {title}"
            embed: dict[str, object] = {
                "title": full_title[:250],
                "description": description[:1800],
                "color": color,
                "footer": {"text": f"{tag_prefix} XUANTAM REJOIN v{APP_VERSION} • PS99"},
            }
            if fields:
                embed["fields"] = fields[:10]
            payload: dict[str, object] = {"username": "XUANTAM Rejoin Guard", "embeds": [embed]}
            self._queue.append((url, payload, now_m))
        self._wake.set()
        return True

    def stop(self) -> None:
        self._running = False
        self._wake.set()
        self._thread.join(timeout=1.5)

    def send_one_sync(self, url: str, payload: dict[str, object]) -> tuple[int, float]:
        """Sends one webhook item; returns (http_status, retry_after_sec)."""
        headers = {"Content-Type": "application/json", "User-Agent": DISCORD_USER_AGENT}
        if self._post_fn is not None:
            status, data, resp_hdrs = self._post_fn(url, headers, payload, 8)
        else:
            status, data, _, resp_hdrs = _http_json("POST", url, headers, payload=payload, timeout=8)
        retry_after = 0.0
        if status == 429:
            hdr_val = ""
            if isinstance(resp_hdrs, dict):
                hdr_val = str(resp_hdrs.get("retry-after", "")).strip()
            if hdr_val:
                try:
                    retry_after = float(hdr_val)
                except ValueError:
                    retry_after = 0.0
            if retry_after <= 0.0 and isinstance(data, dict):
                try:
                    retry_after = float(data.get("retry_after", 5.0))
                except (TypeError, ValueError):
                    retry_after = 5.0
            retry_after = max(1.0, min(120.0, retry_after))
        return int(status), retry_after

    def _loop(self) -> None:
        while self._running:
            with self._lock:
                has_item = bool(self._queue)
            if not has_item:
                self._wake.wait()
                self._wake.clear()
                continue
            now_m = time.monotonic()
            if now_m < self._next_send_mono:
                self._wake.wait(timeout=min(5.0, self._next_send_mono - now_m))
                self._wake.clear()
                continue
            with self._lock:
                if not self._queue:
                    continue
                url, payload, _ = self._queue.popleft()
            try:
                status, retry_after = self.send_one_sync(url, payload)
                if status == 429:
                    self._next_send_mono = time.monotonic() + retry_after
                    with self._lock:
                        self._queue.appendleft((url, payload, time.monotonic()))
                    if self._log_cb:
                        self._log_cb(f"[Webhook] 429 Retry-After {retry_after:.1f}s")
                elif status >= 500 or status == 0:
                    self._next_send_mono = time.monotonic() + 10.0
                    _LOGGER.warning("Webhook delivery HTTP %s", status)
                else:
                    self._next_send_mono = time.monotonic() + 1.0
            except (OSError, ValueError, RuntimeError) as exc:
                self._next_send_mono = time.monotonic() + 10.0
                _LOGGER.warning("Webhook worker error: %s", exc)


# ==============================================================================
# ULTRA-LIGHTWEIGHT SYSTEM MONITOR (/proc DIRECT READ)
# ==============================================================================
class SystemMonitor:
    __slots__ = (
        "_last_cpu",
        "_last_ram_pct",
        "_ncpu",
        "_prev_proc_ticks",
        "_prev_sys_ticks",
        "avail_ram_mb",
        "sys_ram_pct",
        "tool_rss_mb",
        "total_ram_mb",
    )

    def __init__(self) -> None:
        self._prev_proc_ticks: float | None = None
        self._prev_sys_ticks: float | None = None
        self._ncpu = max(1, os.cpu_count() or 1)
        self._last_cpu = 0.05
        self._last_ram_pct = 0.1
        self.sys_ram_pct = 50.0
        self.total_ram_mb = 0.0
        self.avail_ram_mb = 2048.0
        self.tool_rss_mb = 0.0

    def get_cpu_ram(self) -> tuple[float, float]:
        try:
            with open("/proc/self/stat", "r", encoding="utf-8") as f:
                s_line = f.read()
            after_comm = s_line.rsplit(")", 1)[1].split()
            proc_ticks = float(after_comm[11]) + float(after_comm[12])
            with open("/proc/stat", "r", encoding="utf-8") as f:
                c_line = f.readline()
            if c_line.startswith("cpu "):
                sys_ticks = sum(float(x) for x in c_line.split()[1:8])
                if self._prev_proc_ticks is not None and self._prev_sys_ticks is not None:
                    d_proc = proc_ticks - self._prev_proc_ticks
                    d_sys = sys_ticks - self._prev_sys_ticks
                    if d_sys > 0:
                        per_core = d_sys / float(self._ncpu)
                        self._last_cpu = round(max(0.01, min(100.0, (d_proc / max(1.0, per_core)) * 100.0)), 2)
                self._prev_proc_ticks = proc_ticks
                self._prev_sys_ticks = sys_ticks
        except (OSError, ValueError, IndexError):
            pass

        try:
            mem_total_kb = 0.0
            mem_avail_kb = 0.0
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        mem_total_kb = float(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        mem_avail_kb = float(line.split()[1])
                    if mem_total_kb > 0 and mem_avail_kb > 0:
                        break
            vm_rss_kb = 0.0
            with open("/proc/self/status", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        vm_rss_kb = float(line.split()[1])
                        break
            if mem_total_kb > 0:
                self.total_ram_mb = round(mem_total_kb / 1024.0, 1)
                if vm_rss_kb > 0:
                    self.tool_rss_mb = round(vm_rss_kb / 1024.0, 1)
                    self._last_ram_pct = round(max(0.1, min(100.0, (vm_rss_kb / mem_total_kb) * 100.0)), 1)
                if mem_avail_kb > 0:
                    self.avail_ram_mb = round(mem_avail_kb / 1024.0, 1)
                    self.sys_ram_pct = round(max(1.0, min(100.0, ((mem_total_kb - mem_avail_kb) / mem_total_kb) * 100.0)), 1)
        except (OSError, ValueError, IndexError):
            pass
        return self._last_cpu, self._last_ram_pct


# ==============================================================================
# TTY, TERMINAL & SHELL HELPERS (WITH PERSISTENT SHELL)
# ==============================================================================
class _CRLFStreamWrapper:
    """Ensures every newline written to a TTY emits \\r\\n even if Android su clears ONLCR."""

    def __init__(self, stream):
        self._stream = stream

    def write(self, data: str) -> int:
        if not data:
            return 0
        if isinstance(data, str) and "\n" in data:
            data = data.replace("\r\n", "\n").replace("\n", "\r\n")
        return self._stream.write(data)

    def flush(self) -> None:
        self._stream.flush()

    def isatty(self) -> bool:
        return bool(getattr(self._stream, "isatty", lambda: False)())

    def fileno(self) -> int:
        return self._stream.fileno()

    def __getattr__(self, name: str):
        return getattr(self._stream, name)


def restore_tty_mode() -> None:
    if termios is None:
        return
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            if not getattr(stream, "isatty", lambda: False)():
                continue
            fd = stream.fileno()
            attrs = termios.tcgetattr(fd)
            attrs[1] |= termios.OPOST | termios.ONLCR
            attrs[3] |= termios.ICANON | termios.ECHO | termios.ISIG
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
        except (OSError, ValueError, termios.error):
            pass


def install_tty_guard() -> None:
    restore_tty_mode()
    try:
        if getattr(sys.stdout, "isatty", lambda: False)() and not isinstance(sys.stdout, _CRLFStreamWrapper):
            sys.stdout = _CRLFStreamWrapper(sys.stdout)
        if getattr(sys.stderr, "isatty", lambda: False)() and not isinstance(sys.stderr, _CRLFStreamWrapper):
            sys.stderr = _CRLFStreamWrapper(sys.stderr)
    except OSError:
        pass


def get_term_cols(default: int = 56) -> int:
    try:
        cols = shutil.get_terminal_size((default, 24)).columns
        return max(44, cols)
    except OSError:
        return default


def run_cmd(cmd: list[str] | str, timeout: float = 10.0) -> tuple[int, str, str]:
    try:
        res = subprocess.run(
            cmd,
            shell=isinstance(cmd, str),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return res.returncode, (res.stdout or "").strip(), (res.stderr or "").strip()
    except subprocess.TimeoutExpired:
        return -1, "", f"timeout after {timeout}s"
    except (OSError, subprocess.SubprocessError) as e:
        return -1, "", str(e)


class PersistentShell:
    """Single reusable shell process to eliminate repeated fork+exec overhead on Android."""

    __slots__ = ("_lock", "_proc", "_seq", "_shell_bin")

    def __init__(self, shell_bin: str | None = None) -> None:
        if shell_bin:
            self._shell_bin = shell_bin
        elif os.path.isfile("/system/bin/sh"):
            self._shell_bin = "/system/bin/sh"
        else:
            self._shell_bin = "/bin/sh"
        self._proc: subprocess.Popen[bytes] | None = None
        self._lock = threading.Lock()
        self._seq = 0

    def _ensure_alive(self) -> subprocess.Popen[bytes]:
        if self._proc is not None and self._proc.poll() is None:
            return self._proc
        self.close()
        self._proc = subprocess.Popen(
            [self._shell_bin],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
        )
        return self._proc

    def run(self, command: str, timeout: float = 8.0) -> tuple[int, str]:
        with self._lock:
            self._seq += 1
            marker = f"__XT_DONE_{self._seq}_{os.getpid()}_"
            marker_b = marker.encode("ascii")
            try:
                proc = self._ensure_alive()
                if proc.stdin is None or proc.stdout is None:
                    self.close()
                    return -1, "shell pipes unavailable"
                script = f'{command}\nrc=$?; echo ""; echo "{marker}$rc"\n'
                proc.stdin.write(script.encode("utf-8"))
                proc.stdin.flush()

                out_fd = proc.stdout.fileno()
                deadline = time.monotonic() + max(0.5, float(timeout))
                buf = bytearray()
                while True:
                    rem = deadline - time.monotonic()
                    if rem <= 0:
                        self.close()
                        return -1, f"timeout after {timeout}s"
                    rlist, _, _ = select.select([out_fd], [], [], rem)
                    if not rlist:
                        self.close()
                        return -1, f"timeout after {timeout}s"
                    chunk = os.read(out_fd, 4096)
                    if not chunk:
                        self.close()
                        return -1, "shell EOF"
                    buf.extend(chunk)
                    idx = buf.rfind(marker_b)
                    if idx != -1:
                        nl_idx = buf.find(b"\n", idx)
                        if nl_idx != -1:
                            rc_bytes = bytes(buf[idx + len(marker_b) : nl_idx]).strip()
                            try:
                                rc = int(rc_bytes)
                            except ValueError:
                                rc = -1
                            body = bytes(buf[:idx]).decode("utf-8", errors="replace").strip()
                            return rc, body
                    if len(buf) > 524288:
                        # Prevent unbounded buffer if a noisy command runs wild
                        del buf[:262144]
            except (OSError, subprocess.SubprocessError) as exc:
                self.close()
                return -1, str(exc)

    def close(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        for pipe in (proc.stdin, proc.stdout):
            if pipe is not None:
                try:
                    pipe.close()
                except OSError:
                    pass
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=2.0)
        except (OSError, subprocess.TimeoutExpired):
            pass


def is_root() -> bool:
    try:
        return os.geteuid() == 0
    except AttributeError:
        return False


def protect_termux_from_oom() -> None:
    if not is_root():
        return
    for pid_str in (str(os.getpid()), str(os.getppid())):
        try:
            with open(f"/proc/{pid_str}/oom_score_adj", "w", encoding="utf-8") as f:
                f.write("-1000")
        except OSError:
            pass
    try:
        for pid_str in os.listdir("/proc"):
            if not pid_str.isdigit():
                continue
            try:
                with open(f"/proc/{pid_str}/cmdline", "rb") as f:
                    raw = f.read().replace(b"\x00", b"").decode("utf-8", errors="ignore")
                if "com.termux" in raw:
                    with open(f"/proc/{pid_str}/oom_score_adj", "w", encoding="utf-8") as f:
                        f.write("-1000")
            except OSError:
                continue
    except OSError:
        pass
    run_cmd(["settings", "put", "global", "settings_enable_monitor_phantom_procs", "false"], timeout=4)
    run_cmd(["device_config", "put", "activity_manager", "max_phantom_processes", "2147483647"], timeout=4)
    try:
        with open("/sys/power/wake_lock", "w", encoding="utf-8") as f:
            f.write("xuantam_rejoin_guard")
    except OSError:
        pass


def relieve_system_memory() -> None:
    """Safely drops Linux page/dentry caches under RAM pressure. Never kills apps."""
    if not is_root():
        return
    try:
        os.sync()
        with open("/proc/sys/vm/drop_caches", "w", encoding="utf-8") as f:
            f.write("1")
    except OSError:
        pass


def clear_package_transient_cache(pkg: str) -> None:
    """Clears volatile GPU/shader caches ONLY. Never touches Cookies, shared_prefs, or executor files."""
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
            shutil.rmtree(cpath, ignore_errors=True)


_CLIENT_FFLAGS_STAT_CACHE: dict[str, tuple[int, int, int]] = {}


def build_client_boot_fflags(idle_fps: int = 5) -> dict[str, object]:
    """Returns 57 verified safe pre-boot FFlags (FFlag/DFFlag/FInt/DFInt only, zero FString or API swaps)."""
    try:
        fps = max(3, min(15, int(idle_fps)))
    except (TypeError, ValueError):
        fps = 5
    return {
        "DFFlagDebugPauseVoxelizer": True,
        "FFlagDebugSkyGray": True,
        "FIntDebugForceMSAASamples": 0,
        "FIntFRMMinGrassDistance": 0,
        "FIntFRMMaxGrassDistance": 0,
        "FIntTaskSchedulerAutoThreadLimit": 2,
        "FIntTaskSchedulerThreadMin": 1,
        "DFIntTaskSchedulerTargetFps": max(10, fps),
        "DFIntDebugDynamicRenderKiloPixels": 16,
        "DFIntMaxFrameBufferSize": 1,
        "FIntCoreGlyphAtlasSize": 512,
        "FIntVulkanAllocatorMaxPooledAllocationKB": 32,
        "FIntGraphicsVulkanARMVaryingBufferMb": 32,
        "FFlagVulkanCompressedTextureAliasing": True,
        "FFlagGpuGeometryManagerSizeBucketing": True,
        "FFlagRenderAllocateShadowMapResourcesOnDemand2": True,
        "FIntRenderShadowMapDepthCacheMemLimit": 524288,
        "FIntDefaultMeshCacheSizeMB": 2,
        "FIntAnimationClipCacheBytes": 2097152,
        "FIntSoundCacheMinBudgetMB": 1,
        "FIntDefaultAudioDecodeBufferSizeMs": 100,
        "FIntLuauGcGoal": 105,
        "FIntLuauGcGoalCore": 105,
        "FIntLuauGcGoalNormal": 105,
        "FIntLuauGcGoalStartup": 130,
        "FIntLuauGcStartupWorkingSetMb": 24,
        "FIntTaskSchedulerMaxTempArenaSizeBytes": 131072,
        "FFlagAdServiceEnabled": False,
        "FFlagVideoCaptureServiceEnabled": False,
        "FFlagAnimationClipMemCacheEnabled": False,
        "DFFlagDebugMuteVoiceOutputThroughFmod": True,
        # v5.5 Full Boot-Allocation Texture, Terrain, Audio, Preload & Lighting Caps
        "DFIntUITextureHighMaxTotalTextureMemoryMB": 8,
        "DFIntUITextureLowMaxTotalTextureMemoryMB": 4,
        "DFIntUITextureHighMaxFrameJobCount": 2,
        "DFIntUITextureLowMaxFrameJobCount": 1,
        "DFIntUITextureMediumMaxSingleTextureMemoryMB": 2,
        "DFIntRenderTextureTargetPercentUsageOfRam": 8,
        "DFIntRenderTextureMipBias": 4,
        "FIntDebugTextureManagerSkipMips": 8,
        "DFIntDebugLimitMinTextureResolutionWhenSkipMips": 8,
        "DFIntTextureCompositorLowResFactor": 4,
        "FFlagTextureCompositorEagerRebake": False,
        "FIntTerrainOTAMaxTextureSize": 4,
        "DFIntTerrainGpuMeshMemoryTargetMib": 2,
        "DFIntMaxAudibleSoundChannels": 2,
        "DFIntMaxLoadableAudioChannelCount": 2,
        "DFIntMaxCompressedStreamsMemory": 16777216,
        "DFIntMemCacheMaxCapacityMB": 2,
        "DFIntStreamJobNOUVolumeCap": 1000,
        "DFIntAssetPreloading": 0,
        "DFIntNumAssetsMaxToPreload": 0,
        "FIntRenderLocalLightUpdatesMax": 0,
        "FIntRenderLocalLightUpdatesMin": 0,
        "FIntRenderMaxShadowAtlasUsageBeforeDownscale": 0,
        "FFlagRenderNoLowFrmBloom": True,
        "FFlagRenderReleaseDeviceCacheOnGarbageCollect": True,
        "FFlagFixTextureCompositorFramebufferManagement2": True,
    }


def deploy_client_app_settings(pkg: str, idle_fps: int = 5, data_dir: str | None = None) -> bool:
    """Atomically deploys safe ClientAppSettings.json before launching Roblox (stat-cached to avoid redundant writes)."""
    base_dir = data_dir or get_pkg_data_dir(pkg)
    if not base_dir:
        return False
    try:
        fps = max(3, min(15, int(idle_fps)))
    except (TypeError, ValueError):
        fps = 5
    client_dir = os.path.join(base_dir, "files", "ClientSettings")
    settings_path = os.path.join(client_dir, "ClientAppSettings.json")
    payload = json.dumps(build_client_boot_fflags(fps), indent=2, sort_keys=True) + "\n"
    expected_size = len(payload.encode("utf-8"))

    cached = _CLIENT_FFLAGS_STAT_CACHE.get(settings_path)
    if cached is not None:
        try:
            st = os.stat(settings_path)
            if cached == (st.st_size, st.st_mtime_ns, fps) and st.st_size == expected_size:
                return True
        except OSError:
            _CLIENT_FFLAGS_STAT_CACHE.pop(settings_path, None)

    try:
        if os.path.isfile(settings_path):
            st_cur = os.stat(settings_path)
            if st_cur.st_size == expected_size:
                with open(settings_path, "r", encoding="utf-8", errors="ignore") as f:
                    if f.read() == payload:
                        if len(_CLIENT_FFLAGS_STAT_CACHE) >= 256:
                            _CLIENT_FFLAGS_STAT_CACHE.clear()
                        _CLIENT_FFLAGS_STAT_CACHE[settings_path] = (st_cur.st_size, st_cur.st_mtime_ns, fps)
                        return True
    except OSError:
        pass

    try:
        os.makedirs(client_dir, exist_ok=True)
        atomic_write_text(settings_path, payload)
        fix_pkg_permissions(pkg, client_dir)
        fix_pkg_permissions(pkg, settings_path)
        try:
            os.chmod(client_dir, 0o775)
        except OSError:
            pass
        try:
            os.chmod(settings_path, 0o664)
        except OSError:
            pass
        st_new = os.stat(settings_path)
        if len(_CLIENT_FFLAGS_STAT_CACHE) >= 256:
            _CLIENT_FFLAGS_STAT_CACHE.clear()
        _CLIENT_FFLAGS_STAT_CACHE[settings_path] = (st_new.st_size, st_new.st_mtime_ns, fps)
        return True
    except OSError:
        return False


def cleanup_package_junk(pkg: str, data_dir: str | None = None, keep_logs: int = 2) -> tuple[int, int]:
    """Prunes old .log files (keeping newest keep_logs) and crashpad dirs ONLY. Never touches auth or executor files."""
    base_dir = data_dir or get_pkg_data_dir(pkg)
    if not base_dir:
        return 0, 0
    keep_n = max(0, int(keep_logs))
    removed_logs = 0
    removed_crashpads = 0

    for rel_log in ("files/appData/logs", "cache/logs"):
        ldir = os.path.join(base_dir, rel_log)
        if not os.path.isdir(ldir):
            continue
        log_entries: list[tuple[int, str]] = []
        try:
            with os.scandir(ldir) as it:
                for entry in it:
                    if not entry.name.lower().endswith(".log"):
                        continue
                    try:
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        st = entry.stat(follow_symlinks=False)
                        log_entries.append((st.st_mtime_ns, entry.path))
                    except OSError:
                        continue
        except OSError:
            continue
        if len(log_entries) > keep_n:
            log_entries.sort(key=lambda item: (item[0], item[1]), reverse=True)
            for _, old_path in log_entries[keep_n:]:
                try:
                    os.unlink(old_path)
                    removed_logs += 1
                except OSError:
                    pass

    for rel_cp in ("files/appData/crashpad", "files/crashpad", "cache/crashpad"):
        cp_dir = os.path.join(base_dir, rel_cp)
        if os.path.isdir(cp_dir) and not os.path.islink(cp_dir):
            shutil.rmtree(cp_dir, ignore_errors=True)
            if not os.path.exists(cp_dir):
                removed_crashpads += 1

    return removed_logs, removed_crashpads


def prune_package_http_cache(pkg: str, max_mb: int = 180, data_dir: str | None = None) -> float:
    """Deletes overgrown Roblox HTTP cache dirs ONLY when total exceeds max_mb (caller ensures package is stopped)."""
    if max_mb <= 0:
        return 0.0
    base_dir = data_dir or get_pkg_data_dir(pkg)
    if not base_dir:
        return 0.0
    existing_dirs: list[str] = []
    for rel_http in ("files/appData/http", "files/http", "cache/http"):
        hdir = os.path.join(base_dir, rel_http)
        if os.path.isdir(hdir) and not os.path.islink(hdir):
            existing_dirs.append(hdir)
    if not existing_dirs:
        return 0.0

    total_bytes = 0
    for root_dir in existing_dirs:
        stack = [root_dir]
        while stack:
            cur = stack.pop()
            try:
                with os.scandir(cur) as it:
                    for entry in it:
                        try:
                            if entry.is_symlink():
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                            elif entry.is_file(follow_symlinks=False):
                                total_bytes += entry.stat(follow_symlinks=False).st_size
                        except OSError:
                            continue
            except OSError:
                continue

    limit_bytes = int(max_mb) * 1048576
    if total_bytes <= limit_bytes:
        return 0.0

    for hdir in existing_dirs:
        shutil.rmtree(hdir, ignore_errors=True)
    return round(total_bytes / 1048576.0, 1)


def clear_screen() -> None:
    restore_tty_mode()
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def mask_name(name: str, enabled: bool = True) -> str:
    if not name or name == "Unknown":
        return "Unknown"
    if not enabled:
        return name
    if len(name) <= 4:
        return "***" + name[-1:]
    return "***" + name[-4:]


# ==============================================================================
# AUTOEXECUTE SELF-HEALING AUDITOR & STAT-CACHED HEARTBEAT / LOG TAILER
# ==============================================================================
STORAGE_ROOTS = ["/storage/emulated/0", "/sdcard", "/data/media/0"]
EXECUTOR_NAMES = [
    "Delta", "delta", "Noka", "noka", "NokaDelta", "Noka Delta", "NokaPremium",
    "Codex", "codex", "Fluxus", "fluxus",
    "Arceus X", "ArceusX", "Hydrogen", "Krnl", "VegaX", "Ronix", "Cryptic",
]
AUTOEXEC_SUBNAMES = ["Autoexecute", "autoexec", "AutoExec"]

_CACHED_AUTOEXEC_DIRS: list[str] = []
_CACHED_AUTOEXEC_PKGS: tuple[str, ...] = ()
_CACHED_AUTOEXEC_TS = 0.0
_AUTOEXEC_STAT_CACHE: dict[str, tuple[int, int]] = {}


def _dedup_existing_dirs(paths: list[str]) -> list[str]:
    """Deduplicates paths aliasing the same physical Android dir (/storage/emulated/0, /sdcard, /data/media/0)."""
    seen_ino: set[tuple[int, int]] = set()
    seen_real: set[str] = set()
    out: list[str] = []
    for p in paths:
        if not p:
            continue
        try:
            st = os.stat(p)
            if not stat.S_ISDIR(st.st_mode):
                continue
            if st.st_ino != 0:
                ino_key = (st.st_dev, st.st_ino)
                if ino_key in seen_ino:
                    continue
                seen_ino.add(ino_key)
                out.append(p)
                continue
        except OSError:
            pass
        # Fallback for not-yet-created dirs or virtual FS with st_ino == 0
        norm = p.rstrip("/") or p
        parent = os.path.dirname(norm)
        base = os.path.basename(norm)
        real_key = ""
        if parent:
            try:
                pst = os.stat(parent)
                if stat.S_ISDIR(pst.st_mode) and pst.st_ino != 0:
                    real_key = f"p:{pst.st_dev}:{pst.st_ino}:{base}"
            except OSError:
                pass
        if not real_key:
            real_key = os.path.realpath(p)
        if real_key in seen_real:
            continue
        seen_real.add(real_key)
        out.append(p)
    return out


def _discover_autoexecute_dirs(known_pkgs: list[str] | None = None, force: bool = False) -> list[str]:
    global _CACHED_AUTOEXEC_DIRS, _CACHED_AUTOEXEC_PKGS, _CACHED_AUTOEXEC_TS
    pkgs_key = tuple(sorted(known_pkgs or []))
    now_m = time.monotonic()
    if not force and _CACHED_AUTOEXEC_DIRS and pkgs_key == _CACHED_AUTOEXEC_PKGS and (now_m - _CACHED_AUTOEXEC_TS) < 120.0:
        return _CACHED_AUTOEXEC_DIRS

    found: list[str] = []

    def _add(path: str) -> None:
        if path and path not in found:
            found.append(path)

    for sroot in _dedup_existing_dirs(list(STORAGE_ROOTS)):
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
        if os.path.isdir(os.path.dirname(os.path.dirname(default_delta))):
            _add(default_delta)

    dedup_storage = _dedup_existing_dirs(list(STORAGE_ROOTS))
    for p in pkgs_key:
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
        for sroot in dedup_storage:
            ext_pkg = f"{sroot}/Android/data/{p}/files"
            if os.path.isdir(ext_pkg):
                for hit in glob.glob(f"{ext_pkg}/*/Autoexecute") + glob.glob(f"{ext_pkg}/*/autoexec"):
                    _add(hit)
                for ex_sub in ("Delta", "Noka"):
                    if os.path.isdir(f"{ext_pkg}/{ex_sub}"):
                        _add(f"{ext_pkg}/{ex_sub}/Autoexecute")

    deduped = _dedup_existing_dirs(found)
    _CACHED_AUTOEXEC_DIRS = deduped
    _CACHED_AUTOEXEC_PKGS = pkgs_key
    _CACHED_AUTOEXEC_TS = now_m
    return deduped


def verify_and_repair_autoexecute(
    known_pkgs: list[str] | None = None,
    force_rewrite: bool = False,
    idle_fps: int = 5,
) -> tuple[int, int, int]:
    """Stat-gated Lua deployer: only opens/writes/chowns files when missing or modified."""
    target_dirs = _discover_autoexecute_dirs(known_pkgs, force=force_rewrite)
    scripts_to_deploy = dict(LUA_SCRIPTS_MAP)
    scripts_to_deploy["xuantam_headless_ram.lua"] = build_lua_headless_ram(idle_fps)
    dirs_checked = 0
    files_repaired = 0
    files_ok = 0

    media_uid: int | None = None
    media_gid: int | None = None
    if force_rewrite:
        for mroot in ("/data/media/0", "/storage/emulated/0"):
            try:
                st = os.stat(mroot)
                media_uid, media_gid = st.st_uid, st.st_gid
                break
            except OSError:
                continue

    for d in target_dirs:
        if not os.path.isdir(d):
            try:
                os.makedirs(d, exist_ok=True)
            except OSError:
                continue
        if not os.path.isdir(d):
            continue
        dirs_checked += 1

        # Auto-clean deprecated legacy Lua scripts (e.g. removed leaderboard HUD) on existing devices
        for old_name in DEPRECATED_LUA_SCRIPTS:
            old_path = os.path.join(d, old_name)
            _AUTOEXEC_STAT_CACHE.pop(old_path, None)
            if os.path.isfile(old_path):
                try:
                    os.unlink(old_path)
                except OSError:
                    pass

        for fname, content in scripts_to_deploy.items():
            fpath = os.path.join(d, fname)
            need_write = force_rewrite
            if not need_write:
                try:
                    st_f = os.stat(fpath)
                    sig = (st_f.st_size, st_f.st_mtime_ns)
                    if _AUTOEXEC_STAT_CACHE.get(fpath) == sig:
                        files_ok += 1
                        continue
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as rf:
                        existing = rf.read()
                    if existing == content:
                        _AUTOEXEC_STAT_CACHE[fpath] = sig
                        files_ok += 1
                        continue
                    need_write = True
                except OSError:
                    need_write = True

            if need_write and atomic_write_text(fpath, content):
                if media_uid is None or media_gid is None:
                    for mroot in ("/data/media/0", "/storage/emulated/0"):
                        try:
                            st_m = os.stat(mroot)
                            media_uid, media_gid = st_m.st_uid, st_m.st_gid
                            break
                        except OSError:
                            continue
                if media_uid is not None and media_gid is not None:
                    try:
                        os.chown(os.path.dirname(d), media_uid, media_gid)
                        os.chmod(os.path.dirname(d), 0o777)
                        os.chown(d, media_uid, media_gid)
                        os.chmod(d, 0o777)
                        os.chown(fpath, media_uid, media_gid)
                        os.chmod(fpath, 0o666)
                    except OSError:
                        pass
                try:
                    st_new = os.stat(fpath)
                    _AUTOEXEC_STAT_CACHE[fpath] = (st_new.st_size, st_new.st_mtime_ns)
                except OSError:
                    _AUTOEXEC_STAT_CACHE.pop(fpath, None)
                files_repaired += 1

    if len(_AUTOEXEC_STAT_CACHE) > 256:
        _AUTOEXEC_STAT_CACHE.clear()
    return dirs_checked, files_repaired, files_ok


def deploy_lua_scripts(known_pkgs: list[str] | None = None, idle_fps: int = 5) -> int:
    _, repaired, ok = verify_and_repair_autoexecute(known_pkgs=known_pkgs, force_rewrite=True, idle_fps=idle_fps)
    return repaired + ok


class HeartbeatReader:
    """Stat-cached reader with direct uid path fast-path (0 os.listdir in steady-state)."""

    __slots__ = (
        "_cache_pkgs",
        "_cache_ts",
        "_file_cache",
        "_last_full_scan_mono",
        "_roots",
        "_uid_farm_path",
        "_uid_hb_path",
    )

    def __init__(self) -> None:
        self._roots: list[str] = []
        self._cache_pkgs: tuple[str, ...] = ()
        self._cache_ts = 0.0
        self._last_full_scan_mono = -1e9
        self._file_cache: dict[str, tuple[int, int, dict[str, object]]] = {}
        self._uid_hb_path: dict[str, str] = {}
        self._uid_farm_path: dict[str, str] = {}

    def _discover_roots(self, known_pkgs: list[str] | None = None) -> list[str]:
        pkgs_key = tuple(sorted(known_pkgs or []))
        now_m = time.monotonic()
        if self._roots and pkgs_key == self._cache_pkgs and (now_m - self._cache_ts) < 60.0:
            return self._roots
        roots: list[str] = []

        def _add(p: str) -> None:
            if p and p not in roots:
                roots.append(p)

        dedup_storage = _dedup_existing_dirs(list(STORAGE_ROOTS))
        for sroot in dedup_storage:
            for ex in EXECUTOR_NAMES:
                _add(os.path.join(sroot, ex, "Workspace", "oc_bridge"))
            for extra in glob.glob(f"{sroot}/*/Workspace/oc_bridge") + glob.glob(f"{sroot}/*/workspace/oc_bridge"):
                _add(extra)
        for p in pkgs_key:
            ddir = get_pkg_data_dir(p)
            for pkg_ws in glob.glob(f"{ddir}/files/*/Workspace/oc_bridge") + glob.glob(f"{ddir}/files/*/workspace/oc_bridge"):
                _add(pkg_ws)
            for sroot in dedup_storage:
                for ext_ws in glob.glob(f"{sroot}/Android/data/{p}/files/*/Workspace/oc_bridge"):
                    _add(ext_ws)
        deduped = _dedup_existing_dirs(roots)
        self._roots = deduped
        self._cache_pkgs = pkgs_key
        self._cache_ts = now_m
        return deduped

    def _read_json_if_changed(self, path: str) -> dict[str, object] | None:
        try:
            st = os.stat(path)
        except OSError:
            self._file_cache.pop(path, None)
            return None
        cached = self._file_cache.get(path)
        if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
            return cached[2]
        if st.st_size <= 0 or st.st_size > 65536:
            return None
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                obj = json.load(f)
        except (OSError, ValueError):
            return None
        if not isinstance(obj, dict):
            return None
        if len(self._file_cache) >= 128:
            self._file_cache.clear()
        self._file_cache[path] = (st.st_mtime_ns, st.st_size, obj)
        return obj

    def read_all(
        self,
        known_pkgs: list[str] | None = None,
        extra_filename: str = "",
        roots_override: list[str] | None = None,
        known_uids: list[str] | set[str] | None = None,
    ) -> tuple[dict[str, dict[str, object]], dict[str, dict[str, object]], dict[str, dict[str, object]], dict[str, dict[str, object]]]:
        """Returns (hb_by_uid, hb_by_user, farm_by_uid, farm_by_user)."""
        hb_uid: dict[str, dict[str, object]] = {}
        hb_user: dict[str, dict[str, object]] = {}
        farm_uid: dict[str, dict[str, object]] = {}
        farm_user: dict[str, dict[str, object]] = {}

        def _merge(obj: dict[str, object], by_u: dict[str, dict[str, object]], by_n: dict[str, dict[str, object]]) -> None:
            uid = str(obj.get("user_id", ""))
            uname = str(obj.get("username", "")).lower()
            try:
                ts = int(obj.get("ts", 0))
            except (TypeError, ValueError):
                ts = 0
            if uid:
                prev = by_u.get(uid)
                if not prev or ts >= int(prev.get("ts", 0) or 0):
                    by_u[uid] = obj
            if uname:
                prev_n = by_n.get(uname)
                if not prev_n or ts >= int(prev_n.get("ts", 0) or 0):
                    by_n[uname] = obj

        now_m = time.monotonic()
        uid_targets = [str(u).strip() for u in (known_uids or ()) if str(u).strip()]
        # Direct stat fast-path: 0 os.listdir when every known uid has a valid cached path & within 120s
        if (
            roots_override is None
            and uid_targets
            and (now_m - self._last_full_scan_mono) < 120.0
            and all(u in self._uid_hb_path for u in uid_targets)
        ):
            fast_ok = True
            for u in uid_targets:
                hb_path = self._uid_hb_path[u]
                obj = self._read_json_if_changed(hb_path)
                if obj is None:
                    self._uid_hb_path.pop(u, None)
                    self._uid_farm_path.pop(u, None)
                    fast_ok = False
                    break
                _merge(obj, hb_uid, hb_user)
                if extra_filename:
                    farm_path = self._uid_farm_path.get(u) or os.path.join(os.path.dirname(hb_path), extra_filename)
                    fobj = self._read_json_if_changed(farm_path)
                    if fobj is not None:
                        self._uid_farm_path[u] = farm_path
                        _merge(fobj, farm_uid, farm_user)
            if fast_ok:
                return hb_uid, hb_user, farm_uid, farm_user
            # Reset partial results before falling back to full scan
            hb_uid.clear()
            hb_user.clear()
            farm_uid.clear()
            farm_user.clear()

        roots = _dedup_existing_dirs(roots_override) if roots_override is not None else self._discover_roots(known_pkgs)
        for root in roots:
            if not os.path.isdir(root):
                continue
            try:
                entries = os.listdir(root)
            except OSError:
                continue
            for sub in entries:
                sub_dir = os.path.join(root, sub)
                hb_path = os.path.join(sub_dir, "heartbeat.json")
                obj = self._read_json_if_changed(hb_path)
                if obj is not None:
                    _merge(obj, hb_uid, hb_user)
                    uid_key = str(obj.get("user_id") or sub).strip()
                    if uid_key:
                        if len(self._uid_hb_path) >= 256:
                            self._uid_hb_path.clear()
                        self._uid_hb_path[uid_key] = hb_path
                if extra_filename:
                    farm_path = os.path.join(sub_dir, extra_filename)
                    fobj = self._read_json_if_changed(farm_path)
                    if fobj is not None:
                        _merge(fobj, farm_uid, farm_user)
                        fuid_key = str(fobj.get("user_id") or sub).strip()
                        if fuid_key:
                            if len(self._uid_farm_path) >= 256:
                                self._uid_farm_path.clear()
                            self._uid_farm_path[fuid_key] = farm_path
        if roots_override is None:
            self._last_full_scan_mono = now_m
        return hb_uid, hb_user, farm_uid, farm_user


@dataclasses.dataclass(slots=True)
class LogCursor:
    path: str = ""
    inode: int = 0
    offset: int = 0
    last_mtime_ns: int = 0
    last_size: int = 0
    last_scan_mono: float = 0.0


@dataclasses.dataclass(slots=True)
class LogSignal:
    fresh_bytes: int = 0
    error_code: str = ""
    error_message: str = ""
    auth_issue: bool = False
    teleporting: bool = False
    place_id: str = ""
    universe_id: int = 0
    ejected_home: bool = False


class IncrementalLogTailer:
    """Zero-waste incremental tailer: stat-gated, offset-based, truncate/rotate safe."""

    MAX_READ_BYTES = 65536
    __slots__ = ("_cursors",)

    def __init__(self) -> None:
        self._cursors: dict[str, LogCursor] = {}

    def reset(self, pkg: str) -> None:
        self._cursors.pop(pkg, None)

    def _find_latest_log(self, pkg: str, data_dir: str | None = None) -> str:
        base = data_dir or get_pkg_data_dir(pkg)
        newest_path = ""
        newest_mtime = -1
        for sub in ("files/appData/logs", "cache/logs"):
            log_dir = os.path.join(base, sub)
            if not os.path.isdir(log_dir):
                continue
            try:
                for name in os.listdir(log_dir):
                    if not name.endswith(".log"):
                        continue
                    fp = os.path.join(log_dir, name)
                    try:
                        mt = os.stat(fp).st_mtime_ns
                        if mt > newest_mtime:
                            newest_mtime = mt
                            newest_path = fp
                    except OSError:
                        continue
            except OSError:
                continue
        return newest_path

    def tail(
        self,
        pkg: str,
        now_mono: float,
        data_dir: str | None = None,
        log_path_override: str = "",
        min_mtime_wall: float = 0.0,
        skip_existing_on_attach: bool = False,
    ) -> LogSignal | None:
        cur = self._cursors.get(pkg)
        if cur is None:
            cur = LogCursor()
            self._cursors[pkg] = cur

        if log_path_override:
            cur.path = log_path_override
        elif not cur.path or (now_mono - cur.last_scan_mono) >= 30.0 or not os.path.isfile(cur.path):
            cur.last_scan_mono = now_mono
            latest = self._find_latest_log(pkg, data_dir=data_dir)
            if latest and latest != cur.path:
                cur.path = latest
                cur.offset = 0
                cur.inode = 0
                cur.last_mtime_ns = 0
                cur.last_size = 0

        if not cur.path:
            return None
        try:
            st = os.stat(cur.path)
        except OSError:
            cur.path = ""
            return None

        # Guard: ignore stale .log left over from previous session before relaunch
        if min_mtime_wall > 0.0 and st.st_mtime < min_mtime_wall:
            if not log_path_override:
                cur.path = ""
            return None

        # Short-circuit: file completely unchanged since last poll
        if st.st_ino == cur.inode and st.st_size == cur.last_size and st.st_mtime_ns == cur.last_mtime_ns:
            return None

        # When first attaching to an already-running tab's existing log, anchor at EOF so old pre-attach errors aren't re-read
        if skip_existing_on_attach and cur.inode == 0 and cur.last_size == 0 and st.st_size > 0:
            cur.inode = st.st_ino
            cur.offset = st.st_size
            cur.last_size = st.st_size
            cur.last_mtime_ns = st.st_mtime_ns
            return None

        # Log rotated or truncated -> reset offset cleanly
        if st.st_ino != cur.inode or st.st_size < cur.offset:
            cur.inode = st.st_ino
            cur.offset = 0

        # If starting fresh on a huge historical log, seek near tail to avoid parsing megabytes
        if cur.offset == 0 and st.st_size > self.MAX_READ_BYTES and cur.last_size == 0:
            cur.offset = st.st_size - self.MAX_READ_BYTES

        read_len = min(self.MAX_READ_BYTES, max(0, st.st_size - cur.offset))
        if read_len <= 0:
            cur.last_size = st.st_size
            cur.last_mtime_ns = st.st_mtime_ns
            return None

        try:
            with open(cur.path, "rb") as f:
                f.seek(cur.offset)
                raw = f.read(read_len)
        except OSError:
            return None

        cur.offset += len(raw)
        cur.last_size = st.st_size
        cur.last_mtime_ns = st.st_mtime_ns
        if not raw:
            return None

        text = raw.decode("utf-8", errors="replace")
        return parse_log_chunk(text, len(raw))


def parse_log_chunk(text: str, byte_len: int = 0) -> LogSignal:
    """Extracts Roblox/PS99 error codes, auth issues, teleports, and place/universe IDs."""
    sig = LogSignal(fresh_bytes=byte_len or len(text))
    m_auth = _RE_LOG_AUTH.search(text)
    if m_auth:
        sig.auth_issue = True
        sig.error_message = m_auth.group(0)[:120]

    for m_err in _RE_LOG_ERR_CODE.finditer(text):
        code = m_err.group(1) or m_err.group(2) or ""
        if code == "17":
            code = "279"
        if code:
            sig.error_code = code
            sig.error_message = m_err.group(0)[:120]

    m_tp = _RE_LOG_TELEPORT.search(text)
    if m_tp:
        sig.teleporting = True
        pid_hit = m_tp.group(1) or m_tp.group(2) or m_tp.group(3) or ""
        if pid_hit:
            sig.place_id = pid_hit

    for m_pu in _RE_LOG_PLACE_UNIVERSE.finditer(text):
        if m_pu.group(1):
            sig.place_id = m_pu.group(1)
        if m_pu.group(2):
            try:
                sig.universe_id = int(m_pu.group(2))
            except ValueError:
                pass

    if _RE_LOG_HOME_EJECT.search(text):
        sig.ejected_home = True
    return sig


# ==============================================================================
# ANDROID PACKAGE, PROCESS, COOKIE & ACCOUNT HELPERS (NOKA + CLONES + VNG)
# ==============================================================================
KNOWN_EXECUTOR_CLONE_HINTS = (
    "roblox", "rblx", "robiox", "vnggames", "delta", "codex", "fluxus", "arceus",
    "krnl", "hydrogen", "vegax", "trigon", "evon", "cryptic", "ronix",
    "alysse", "appleware",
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
    "libroblox.so", "libdelta", "libcodex", "libfluxus",
    "libarceus", "libhydrogen", "libronix", "libcryptic",
)


def acquire_engine_lock(lock_path: str) -> tuple[object | None, int]:
    """Acquires an exclusive non-blocking flock on lock_path.
    Returns (file_handle, 0) on success, or (None, holder_pid) if locked by another process.
    """
    ensure_dirs(os.path.dirname(lock_path) or BASE_DIR)
    try:
        lock_file = open(lock_path, "a+", encoding="utf-8")  # noqa: SIM115 (kept open for flock lifetime)
    except OSError as exc:
        _LOGGER.warning("Cannot open engine lock %s: %s", lock_path, exc)
        return None, -1
    if fcntl is not None:
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            holder_pid = 0
            try:
                lock_file.seek(0)
                raw = lock_file.read(64).strip()
                if raw.isdigit():
                    holder_pid = int(raw)
            except OSError:
                pass
            try:
                lock_file.close()
            except OSError:
                pass
            return None, holder_pid
    try:
        lock_file.seek(0)
        lock_file.truncate()
        lock_file.write(f"{os.getpid()}\n")
        lock_file.flush()
    except OSError:
        pass
    return lock_file, 0


def release_engine_lock(lock_fd: object | None) -> None:
    if lock_fd is None:
        return
    try:
        if fcntl is not None and hasattr(lock_fd, "fileno"):
            try:
                fcntl.flock(lock_fd.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        if hasattr(lock_fd, "close"):
            lock_fd.close()
    except OSError:
        pass


def tune_android_os_for_farming(
    shell: PersistentShell | None = None,
    swaps_path: str = "/proc/swaps",
    vm_root: str = "/proc/sys/vm",
) -> list[str]:
    """One-shot reversible root Android OS tuning (Doze off, animations 0, ZRAM-only VM params).
    Never disables GMS or changes wm size/density.
    """
    applied: list[str] = []

    def _run_one(cmd_str: str, argv: list[str]) -> bool:
        if shell is not None:
            rc, _ = shell.run(cmd_str, timeout=5.0)
            return rc == 0
        rc, _, _ = run_cmd(argv, timeout=5.0)
        return rc == 0

    if _run_one("dumpsys deviceidle disable", ["dumpsys", "deviceidle", "disable"]):
        applied.append("doze=off")

    anim_ok = True
    for prop in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
        if not _run_one(f"settings put global {prop} 0", ["settings", "put", "global", prop, "0"]):
            anim_ok = False
    if anim_ok:
        applied.append("anim=0")

    has_zram = False
    try:
        with open(swaps_path, "r", encoding="utf-8", errors="ignore") as f:
            has_zram = "zram" in f.read(8192).lower()
    except OSError:
        has_zram = False

    if has_zram:
        for fname, val, label in (
            ("swappiness", "100", "swappiness=100"),
            ("page-cluster", "0", "page-cluster=0"),
        ):
            target = os.path.join(vm_root, fname)
            try:
                with open(target, "w", encoding="utf-8") as vf:
                    vf.write(f"{val}\n")
                applied.append(label)
            except OSError:
                pass
    return applied


def unthrottle_packages_for_farming(pkgs: list[str], shell: PersistentShell | None = None) -> int:
    """Exempts each Roblox package from Android App Standby / Doze / background appops throttling (one-shot per pkg)."""
    if not pkgs:
        return 0
    ensure_system_path()
    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    cmd_bin = "/system/bin/cmd" if os.path.exists("/system/bin/cmd") else "cmd"
    dumpsys_bin = "/system/bin/dumpsys" if os.path.exists("/system/bin/dumpsys") else "dumpsys"

    def _exec(cmd_str: str, argv: list[str]) -> tuple[bool, str]:
        if shell is not None:
            rc, out = shell.run(cmd_str, timeout=4.0)
        else:
            rc, out, err = run_cmd(argv, timeout=4.0)
            out = out or err
        low = (out or "").lower()
        ok = (rc == 0) and ("error:" not in low) and ("unknown option" not in low) and ("exception" not in low)
        return ok, out or ""

    applied_count = 0
    seen: set[str] = set()
    for pkg in pkgs:
        if not pkg or pkg in seen:
            continue
        seen.add(pkg)
        uid = get_pkg_user_id(pkg)
        q_pkg = _sh_quote(pkg)
        q_uid = _sh_quote(uid)
        pkg_ok = False

        ok_b, _ = _exec(
            f"{am_bin} set-standby-bucket --user {q_uid} {q_pkg} active",
            [am_bin, "set-standby-bucket", "--user", uid, pkg, "active"],
        )
        if not ok_b:
            ok_b, _ = _exec(
                f"{am_bin} set-standby-bucket {q_pkg} active",
                [am_bin, "set-standby-bucket", pkg, "active"],
            )
        pkg_ok = pkg_ok or ok_b

        ok_wl, _ = _exec(
            f"{dumpsys_bin} deviceidle whitelist {_sh_quote(f'+{pkg}')}",
            [dumpsys_bin, "deviceidle", "whitelist", f"+{pkg}"],
        )
        pkg_ok = pkg_ok or ok_wl

        for op in ("RUN_IN_BACKGROUND", "RUN_ANY_IN_BACKGROUND"):
            ok_op, _ = _exec(
                f"{cmd_bin} appops set --user {q_uid} {q_pkg} {op} allow",
                [cmd_bin, "appops", "set", "--user", uid, pkg, op, "allow"],
            )
            pkg_ok = pkg_ok or ok_op

        if pkg_ok:
            applied_count += 1
    return applied_count


def ensure_system_path() -> None:
    cur_path = os.environ.get("PATH", "")
    extra_bins = ("/system/bin", "/system/xbin", "/vendor/bin", "/sbin", "/su/bin", "/magisk/.core/bin")
    parts = [p for p in cur_path.split(":") if p]
    for b in extra_bins:
        if b not in parts and os.path.isdir(b):
            parts.append(b)
    os.environ["PATH"] = ":".join(parts)


_PKG_DIR_CACHE: dict[str, tuple[str, str]] = {}
_LAUNCHER_COMP_CACHE: dict[str, str] = {}
_VNG_PKG_CACHE: dict[str, bool] = {}


def _invalidate_pkg_caches(pkg: str) -> None:
    if not pkg:
        return
    _PKG_DIR_CACHE.pop(pkg, None)
    _VNG_PKG_CACHE.pop(pkg, None)
    prefix = f"{pkg}:"
    for k in [key for key in _LAUNCHER_COMP_CACHE if key == pkg or key.startswith(prefix)]:
        _LAUNCHER_COMP_CACHE.pop(k, None)
    pkg_seg = f"/{pkg}/"
    for k in [key for key in _CLIENT_FFLAGS_STAT_CACHE if pkg_seg in key]:
        _CLIENT_FFLAGS_STAT_CACHE.pop(k, None)


def _resolve_pkg_dir_and_uid(pkg: str) -> tuple[str, str]:
    cached = _PKG_DIR_CACHE.get(pkg)
    if cached is not None:
        return cached
    p0 = f"/data/data/{pkg}"
    if os.path.isdir(p0):
        res = (p0, "0")
        if len(_PKG_DIR_CACHE) >= 256:
            _PKG_DIR_CACHE.clear()
        _PKG_DIR_CACHE[pkg] = res
        return res
    for hit in sorted(glob.glob(f"/data/user/*/{pkg}")):
        if os.path.isdir(hit):
            parts = hit.split("/")
            uid = parts[3] if len(parts) >= 4 and parts[3].isdigit() else "0"
            res = (hit, uid)
            if len(_PKG_DIR_CACHE) >= 256:
                _PKG_DIR_CACHE.clear()
            _PKG_DIR_CACHE[pkg] = res
            return res
    return p0, "0"


def get_pkg_data_dir(pkg: str) -> str:
    return _resolve_pkg_dir_and_uid(pkg)[0]


def get_pkg_user_id(pkg: str) -> str:
    return _resolve_pkg_dir_and_uid(pkg)[1]


def is_vng_package(pkg: str) -> bool:
    if not pkg:
        return False
    if "vng" in pkg.lower():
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
            except OSError:
                continue
    if len(_VNG_PKG_CACHE) > 256:
        _VNG_PKG_CACHE.clear()
    _VNG_PKG_CACHE[pkg] = detected
    return detected


def _read_packages_xml_codepaths() -> dict[str, str]:
    mapping: dict[str, str] = {}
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
            mn = _RE_PKG_NAME_ATTR.search(attrs)
            mc = _RE_PKG_CODEPATH_ATTR.search(attrs)
            if mn and mc:
                mapping[mn.group(1)] = mc.group(1)
    except OSError:
        pass
    return mapping


def _index_data_app_dirs() -> dict[str, str]:
    idx: dict[str, str] = {}
    for pattern in ("/data/app/*", "/data/app/*/*"):
        for d in glob.glob(pattern):
            if not os.path.isdir(d):
                continue
            bname = os.path.basename(d)
            if bname.startswith(("~~", "vmdl")):
                continue
            pkg_part = bname.split("-", 1)[0].strip()
            if "." in pkg_part and pkg_part not in idx:
                idx[pkg_part] = d
    return idx


_APK_ENGINE_CACHE: dict[str, tuple[int, bool]] = {}


def _apk_has_roblox_engine(apk_or_dir: str) -> bool:
    if not apk_or_dir:
        return False
    check_dirs: list[str] = []
    apk_files: list[str] = []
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

    if len(_APK_ENGINE_CACHE) > 256:
        _APK_ENGINE_CACHE.clear()

    for zpath in apk_files[:4]:
        st_m: int | None = None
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
            with zipfile.ZipFile(zpath, "r") as zf:
                names = zf.namelist()
                for entry in names:
                    low_e = entry.lower()
                    if any(h in low_e for h in _ENGINE_SO_HINTS) or entry.startswith(
                        ("assets/ExtraContent/", "assets/PlatformContent/", "assets/content/fonts/")
                    ):
                        matched_zip = True
                        break
                if not matched_zip and "AndroidManifest.xml" in names:
                    try:
                        with zf.open("AndroidManifest.xml") as mf:
                            manifest_bytes = mf.read(131072)
                        if any(sig in manifest_bytes for sig in _ROBLOX_MANIFEST_SIGS):
                            matched_zip = True
                    except OSError:
                        pass
        except (OSError, zipfile.BadZipFile):
            continue
        if st_m is not None:
            _APK_ENGINE_CACHE[zpath] = (st_m, matched_zip)
        if matched_zip:
            return True
    return False


def _is_roblox_clone_pkg(pkg: str, apk_path: str = "", app_dir_index: dict[str, str] | None = None) -> bool:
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
    if app_dir_index and pkg in app_dir_index and _apk_has_roblox_engine(app_dir_index[pkg]):
        return True
    for app_hit in glob.glob(f"/data/app/*{pkg}*") + glob.glob(f"/data/app/*/*{pkg}*"):
        if _apk_has_roblox_engine(app_hit):
            return True
    return False


def is_package_actually_installed(pkg: str, live_installed_set: set[str] | None = None) -> bool:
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
        except OSError:
            pass
    for cmd in (["/system/bin/pm", "path", pkg], ["su", "2000", "-c", f"pm path {pkg}"]):
        rc, out, _ = run_cmd(cmd, timeout=5)
        if rc == 0 and "package:" in out:
            return True
    return False


def get_installed_roblox_packages() -> list[str]:
    ensure_system_path()
    pkgs: set[str] = set()
    pkg_apk_map = _read_packages_xml_codepaths()
    app_dir_index = _index_data_app_dirs()
    for k, v in app_dir_index.items():
        pkg_apk_map.setdefault(k, v)
    registered_pkgs: set[str] = set()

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
                        if d_path and os.path.isdir(d_path) and _is_roblox_clone_pkg(p_name, apk_guess, app_dir_index):
                            pkgs.add(p_name)
        except OSError:
            has_pkg_list = False

    data_roots = ["/data/data"]
    if os.path.isdir("/data/user"):
        try:
            for u in os.listdir("/data/user"):
                upath = os.path.join("/data/user", u)
                if os.path.isdir(upath):
                    data_roots.append(upath)
        except OSError:
            pass

    for root in data_roots:
        try:
            if os.path.isdir(root):
                for entry in os.listdir(root):
                    if has_pkg_list and entry not in registered_pkgs:
                        continue
                    if entry not in pkgs and _is_roblox_clone_pkg(entry, pkg_apk_map.get(entry, ""), app_dir_index):
                        pkgs.add(entry)
        except OSError:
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
                found_any = False
                for line in out.splitlines():
                    line = line.strip()
                    if not line.startswith("package:"):
                        continue
                    found_any = True
                    body = line[len("package:") :]
                    apk_path = ""
                    pkg_name = body
                    if "=" in body:
                        apk_path, pkg_name = body.rsplit("=", 1)
                    pkg_name = pkg_name.strip()
                    if pkg_name and pkg_name not in pkgs and _is_roblox_clone_pkg(pkg_name, apk_path, app_dir_index):
                        pkgs.add(pkg_name)
                if found_any and pkgs:
                    break
    return sorted(pkgs)


def sync_package_map(
    cfg: dict[str, object],
    pkg_map: dict[str, dict[str, object]],
    allow_auto_add: bool = True,
) -> tuple[dict[str, dict[str, object]], list[str], list[str]]:
    live_pkgs = get_installed_roblox_packages()
    live_set = set(live_pkgs)
    changed = False
    removed: list[str] = []
    added: list[str] = []

    for p in list(pkg_map.keys()):
        if p not in live_set:
            del pkg_map[p]
            _invalidate_pkg_caches(p)
            removed.append(p)
            changed = True

    if (allow_auto_add and cfg.get("auto_sync_packages", True)) or (not pkg_map and live_pkgs):
        default_pid = str(cfg.get("default_place_id", PS99_PLACE_ID))
        qt_uri = str(cfg.get("active_launch_uri") or f"roblox://placeId={default_pid}")
        qt_label = str(cfg.get("active_label") or f"Pet Sim 99 ({default_pid})")
        vng_uri = str(cfg.get("active_vng_launch_uri") or qt_uri)
        vng_label = str(
            cfg.get("active_vng_label") or (f"[VNG] {qt_label}" if cfg.get("active_vng_launch_uri") else qt_label)
        )
        for p in live_pkgs:
            if p not in pkg_map:
                _invalidate_pkg_caches(p)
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


def get_running_pids(known_pkgs: list[str] | None = None) -> dict[str, int]:
    running: dict[str, int] = {}
    known_set = set(known_pkgs) if known_pkgs else set()
    try:
        entries = os.listdir("/proc")
    except OSError:
        return running
    for pid_str in entries:
        if not pid_str.isdigit():
            continue
        try:
            with open(f"/proc/{pid_str}/cmdline", "rb") as f:
                raw = f.read().replace(b"\x00", b"").decode("utf-8", errors="ignore").strip()
            if not raw:
                continue
            base_pkg = raw.split(":")[0]
            low = base_pkg.lower()
            if (base_pkg in known_set or any(k in low for k in ("roblox", "rblx", "robiox", "vnggames"))) and (
                ":" not in raw or base_pkg not in running
            ):
                running[base_pkg] = int(pid_str)
        except OSError:
            continue
    return running


def _check_single_pid_matches(pid: int, pkg: str) -> bool:
    if pid <= 0:
        return False
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            raw = f.read().replace(b"\x00", b"").decode("utf-8", errors="ignore").strip()
        return raw.split(":")[0] == pkg
    except OSError:
        return False


def _wait_for_pkg_pid(pkg: str, timeout_sec: float = 8.0) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if pkg in get_running_pids([pkg]):
            return True
        time.sleep(0.8)
    return pkg in get_running_pids([pkg])


def extract_account_info(pkg: str) -> tuple[str, str]:
    username = "Unknown"
    user_id = ""
    base = get_pkg_data_dir(pkg)
    if not os.path.isdir(base):
        return username, user_id
    for path in glob.glob(f"{base}/shared_prefs/*.xml") + glob.glob(f"{base}/files/*.json"):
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
        except OSError:
            continue
    return username, user_id


def get_pkg_uid_gid(pkg: str) -> tuple[int | None, int | None]:
    try:
        st = os.stat(get_pkg_data_dir(pkg))
        return st.st_uid, st.st_gid
    except OSError:
        return None, None


def fix_pkg_permissions(pkg: str, target_path: str) -> None:
    uid, gid = get_pkg_uid_gid(pkg)
    if uid is not None and gid is not None:
        try:
            os.chown(target_path, uid, gid)
            os.chmod(target_path, 0o660)
        except OSError:
            pass
    run_cmd(["restorecon", "-R", target_path], timeout=5)


def convert_share_link_to_protocol(raw_text: str) -> str:
    text = (raw_text or "").strip().strip('"').strip("'")
    if not text:
        return ""
    if any(c in text for c in "\r\n\x00"):
        text = text.replace("\r", "").replace("\n", "").replace("\x00", "")
    low = text.lower()
    if low.startswith("roblox-player://"):
        text = "roblox://" + text[len("roblox-player://") :]
        low = text.lower()
    elif low.startswith("roblox-player:"):
        text = "roblox:" + text[len("roblox-player:") :]
        low = text.lower()
    if low.startswith("roblox:"):
        return text
    try:
        parsed = urlparse(text)
    except ValueError:
        return ""
    host = (parsed.hostname or "").lower()
    path = parsed.path.rstrip("/")
    if (
        parsed.scheme in ("http", "https")
        and host.endswith(("roblox.com", "roblox.vn"))
        and path in ("/share", "/share-links")
    ):
        query = parse_qs(parsed.query)
        code = (query.get("code", [""])[0] or "").strip()
        kind = (query.get("type", ["Server"])[0] or "Server").strip() or "Server"
        if code and _RE_SHARE_VALID.fullmatch(code):
            return f"roblox://navigation/share_links?code={code}&type={kind}"
    return ""


def parse_server_target(raw_input: str, default_place_id: str = PS99_PLACE_ID, is_vng: bool = False) -> tuple[str, str, str]:
    tag = "[VNG] " if is_vng else ""
    s = (raw_input or "").strip().strip('"').strip("'")
    if not s:
        return default_place_id, f"roblox://placeId={default_place_id}", f"{tag}Pet Sim 99 ({default_place_id})"
    if s.isdigit():
        return s, f"roblox://placeId={s}", f"{tag}PlaceID ({s})"
    m_place = _RE_PLACE_GAME.search(s) or _RE_PLACE_ID.search(s)
    place_id = m_place.group(1) if m_place else default_place_id
    share_proto = convert_share_link_to_protocol(s)
    if share_proto and "share_links" in share_proto:
        m_sc = _RE_SHARE_CODE.search(share_proto)
        short_c = m_sc.group(1)[:8] if m_sc else "share"
        return place_id, share_proto, f"{tag}VIP Share ({short_c}..)"
    m_code = _RE_LINK_CODE.search(s)
    if m_code:
        return place_id, f"roblox://placeId={place_id}&linkCode={m_code.group(1)}", f"{tag}VIP ({place_id})"
    if share_proto.startswith("roblox:"):
        return place_id, share_proto, f"{tag}{share_proto[:26]}"
    return default_place_id, f"roblox://placeId={default_place_id}", f"{tag}Pet Sim 99 ({default_place_id})"


_CACHED_HW_MODEL: str | None = None
_CACHED_HW_INFO: tuple[str, str] | None = None
_CACHED_HW_TS = 0.0


def invalidate_hw_cache() -> None:
    global _CACHED_HW_INFO, _CACHED_HW_TS
    _CACHED_HW_INFO = None
    _CACHED_HW_TS = 0.0


def _read_build_prop_model() -> str:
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
                    if not model and line.startswith(("ro.product.model=", "ro.product.vendor.model=")):
                        model = line.split("=", 1)[1].strip()
                    elif not brand and line.startswith(("ro.product.manufacturer=", "ro.product.vendor.manufacturer=")):
                        brand = line.split("=", 1)[1].strip()
            if brand and model:
                break
        except OSError:
            continue
    if not model:
        _, model, _ = run_cmd(["getprop", "ro.product.model"], timeout=2)
    if not brand:
        _, brand, _ = run_cmd(["getprop", "ro.product.manufacturer"], timeout=2)
    _CACHED_HW_MODEL = f"{brand} {model}".strip() if (brand or model) else "Android Device"
    return _CACHED_HW_MODEL


def get_device_hw_info() -> tuple[str, str]:
    """Cached for 60s so header rendering never hits XML/getprop repeatedly."""
    global _CACHED_HW_INFO, _CACHED_HW_TS
    now_m = time.monotonic()
    if _CACHED_HW_INFO is not None and (now_m - _CACHED_HW_TS) < 60.0:
        return _CACHED_HW_INFO
    dev_name = _read_build_prop_model()
    aid = ""
    for xml_sec in ["/data/system/users/0/settings_secure.xml", *sorted(glob.glob("/data/system/users/*/settings_secure.xml"))]:
        if not os.path.isfile(xml_sec):
            continue
        try:
            with open(xml_sec, "rb") as f:
                txt = f.read(131072).decode("utf-8", errors="ignore")
            m = _RE_ANDROID_ID_ATTR.search(txt) or _RE_ANDROID_ID_LOOSE.search(txt)
            if m:
                aid = m.group(1)
                break
        except OSError:
            continue
    if not aid:
        _, out_aid, _ = run_cmd(["settings", "get", "secure", "android_id"], timeout=2)
        if out_aid and out_aid != "null":
            aid = out_aid.strip()
    _CACHED_HW_INFO = (dev_name, (aid or "Unknown").strip())
    _CACHED_HW_TS = now_m
    return _CACHED_HW_INFO


def _resolve_launcher_component(pkg: str, user_id: str = "0", shell: PersistentShell | None = None) -> str:
    cache_key = f"{pkg}:{user_id}"
    cached = _LAUNCHER_COMP_CACHE.get(cache_key)
    if cached:
        return cached
    cmd_bin = "/system/bin/cmd" if os.path.exists("/system/bin/cmd") else "cmd"
    if shell is not None:
        rc, out = shell.run(f"{cmd_bin} package resolve-activity --brief --user {user_id} {pkg}", timeout=6)
    else:
        rc, out, _ = run_cmd([cmd_bin, "package", "resolve-activity", "--brief", "--user", user_id, pkg], timeout=6)
    if rc == 0 and out:
        for line in reversed(out.splitlines()):
            line = line.strip()
            if "/" in line and not line.startswith("priority"):
                if len(_LAUNCHER_COMP_CACHE) >= 256:
                    _LAUNCHER_COMP_CACHE.clear()
                _LAUNCHER_COMP_CACHE[cache_key] = line
                return line
    return ""


def _sh_quote(arg: str) -> str:
    return "'" + str(arg).replace("'", "'\"'\"'") + "'"


def force_stop_package(pkg: str, shell: PersistentShell | None = None) -> None:
    ensure_system_path()
    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    user_id = get_pkg_user_id(pkg)
    if shell is not None:
        rc, _ = shell.run(f"{am_bin} force-stop --user {_sh_quote(user_id)} {_sh_quote(pkg)}", timeout=8)
        if rc != 0 and user_id != "0":
            shell.run(f"{am_bin} force-stop {_sh_quote(pkg)}", timeout=8)
    else:
        rc, _, _ = run_cmd([am_bin, "force-stop", "--user", user_id, pkg], timeout=8)
        if rc != 0 and user_id != "0":
            run_cmd([am_bin, "force-stop", pkg], timeout=8)


def launch_roblox_package(
    pkg: str,
    launch_uri: str,
    bypass: bool = False,
    change_face_id: bool = False,
    noka_auth_wait: float = 4.0,
    shell: PersistentShell | None = None,
) -> bool:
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
        invalidate_hw_cache()

    if bypass:
        clear_package_transient_cache(pkg)

    am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
    deeplink_cmd = [
        am_bin, "start", "--user", user_id, "-p", pkg,
        "-a", "android.intent.action.VIEW", "-d", launch_uri, "-f", "0x20000000",
    ]
    deeplink_sh = " ".join(_sh_quote(a) for a in deeplink_cmd)

    def _exec(args: list[str], t: float = 10.0) -> tuple[int, str, str]:
        if shell is not None:
            rc_s, out_s = shell.run(" ".join(_sh_quote(a) for a in args), timeout=t)
            return rc_s, out_s, ""
        return run_cmd(args, timeout=t)

    comp = _resolve_launcher_component(pkg, user_id, shell=shell)
    launched_main = False
    if comp:
        rc_m, out_m, err_m = _exec(
            [
                am_bin, "start", "--user", user_id, "-n", comp,
                "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER",
                "-f", "0x10000000",
            ],
            10.0,
        )
        comb_m = (out_m + " " + err_m).lower()
        if rc_m == 0 and "error:" not in comb_m and "does not exist" not in comb_m:
            launched_main = _wait_for_pkg_pid(pkg, timeout_sec=8.0)

    if not launched_main and pkg not in get_running_pids([pkg]):
        monkey_bin = "/system/bin/monkey" if os.path.exists("/system/bin/monkey") else "monkey"
        _exec([monkey_bin, "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], 8.0)
        launched_main = _wait_for_pkg_pid(pkg, timeout_sec=6.0)

    if launched_main or pkg in get_running_pids([pkg]):
        wait_s = max(4.5, float(noka_auth_wait)) if vng_pkg else max(1.5, float(noka_auth_wait))
        time.sleep(wait_s)
        if shell is not None:
            shell.run(deeplink_sh, timeout=10)
        else:
            run_cmd(deeplink_cmd, timeout=10)
        if vng_pkg and is_vip_uri:
            time.sleep(2.5)
            if shell is not None:
                shell.run(deeplink_sh, timeout=10)
            else:
                run_cmd(deeplink_cmd, timeout=10)
        return True

    cmd1 = [
        am_bin, "start", "--user", user_id, "-p", pkg,
        "-a", "android.intent.action.VIEW", "-d", launch_uri, "-f", "0x10000000",
    ]
    rc, out, err = _exec(cmd1, 10.0)
    combined = (out + " " + err).lower()
    if rc == 0 and "error:" not in combined and "unable to resolve" not in combined and _wait_for_pkg_pid(pkg, timeout_sec=8.0):
        if vng_pkg and is_vip_uri:
            time.sleep(3.0)
            _exec(deeplink_cmd, 10.0)
        return True
    return pkg in get_running_pids([pkg])


# ==============================================================================
# COOKIE INJECTION / EXPORT / FIX (WITH SAFE try/finally CONNECTION CLEANUP)
# ==============================================================================
def inject_cookie_to_package(pkg: str, cookie_val: str) -> tuple[bool, str]:
    cookie_val = cookie_val.strip()
    if not cookie_val:
        return False, "Empty cookie"
    force_stop_package(pkg)
    time.sleep(0.4)
    db_dir = f"{get_pkg_data_dir(pkg)}/app_webview/Default"
    db_path = os.path.join(db_dir, "Cookies")
    conn: sqlite3.Connection | None = None
    try:
        os.makedirs(db_dir, exist_ok=True)
        conn = sqlite3.connect(db_path, timeout=5.0)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cookies'")
        if not cur.fetchone():
            cur.execute(
                """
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
                """
            )
        cur.execute(
            "DELETE FROM cookies WHERE name='.ROBLOSECURITY' AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%')"
        )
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
        cur.execute(f"INSERT INTO cookies ({','.join(use_cols)}) VALUES ({placeholders})", [row_data[c] for c in use_cols])
        conn.commit()
        fix_pkg_permissions(pkg, db_path)
        if os.path.exists(db_path + "-journal"):
            fix_pkg_permissions(pkg, db_path + "-journal")
        return True, "Injected successfully"
    except (OSError, sqlite3.Error) as e:
        return False, str(e)
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass


def read_cookie_from_package(pkg: str) -> str:
    db_path = f"{get_pkg_data_dir(pkg)}/app_webview/Default/Cookies"
    if not os.path.exists(db_path):
        return ""
    tmp_db = os.path.join(BASE_DIR, f"tmp_{os.getpid()}_{pkg}.db")
    conn: sqlite3.Connection | None = None
    try:
        shutil.copy2(db_path, tmp_db)
        conn = sqlite3.connect(tmp_db, timeout=5.0)
        cur = conn.cursor()
        cur.execute(
            "SELECT value FROM cookies WHERE name='.ROBLOSECURITY' AND (host_key LIKE '%roblox.com%' OR host_key LIKE '%roblox.vn%') LIMIT 1"
        )
        row = cur.fetchone()
        return row[0] if row and row[0] else ""
    except (OSError, sqlite3.Error):
        return ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
        if os.path.exists(tmp_db):
            try:
                os.remove(tmp_db)
            except OSError:
                pass


def pull_next_unused_cookie(cfg: dict[str, object]) -> str:
    pool_file = CUSTOM_POOL_PATH if cfg.get("change_accounts_custom") else COOKIES_POOL_PATH
    if not os.path.exists(pool_file):
        return ""
    raw_used = cfg.get("used_cookies", [])
    used = set(raw_used) if isinstance(raw_used, list) else set()
    try:
        with open(pool_file, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                ck = line.strip()
                if "_|WARNING:" in ck:
                    ck = ck[ck.index("_|WARNING:") :]
                if ck and ck not in used:
                    used.add(ck)
                    cfg["used_cookies"] = list(used)
                    atomic_write_json(CONFIG_PATH, cfg)
                    return ck
    except OSError:
        pass
    return ""


# ==============================================================================
# SYSTEM ADAPTER (OS/ANDROID ABSTRACTION FOR ULTRA-LOW FOOTPRINT & MOCK TESTING)
# ==============================================================================
class SystemAdapter:
    """Centralizes all OS/Android interactions with O(tabs) checks & shell reuse."""

    def __init__(self) -> None:
        self.shell = PersistentShell()
        self.mon = SystemMonitor()
        self.hb_reader = HeartbeatReader()
        self.log_tailer = IncrementalLogTailer()
        self._shielded_pids: set[int] = set()
        self._unthrottled_pkgs: set[str] = set()
        self._pkg_list_sig: tuple[int, int] | None = None
        self._last_sync_pkgs: list[str] = []

    def close(self) -> None:
        self.shell.close()

    def monotonic(self) -> float:
        return time.monotonic()

    def wall_time(self) -> float:
        return time.time()

    def sleep_event(self, event: threading.Event, seconds: float) -> bool:
        return event.wait(timeout=max(0.05, seconds))

    def get_running_pids_fast(
        self,
        tracked_pids: dict[str, int],
        pkg_list: list[str],
        force_full_scan: bool = False,
        inactive_pkgs: set[str] | None = None,
    ) -> dict[str, int]:
        """O(tabs) direct /proc/<pid>/cmdline check; skips full scan when inactive tabs have pid==0."""
        if not pkg_list:
            return {}
        if force_full_scan:
            return get_running_pids(pkg_list)
        inactive = inactive_pkgs or set()
        alive: dict[str, int] = {}
        need_full_scan = False
        for p in pkg_list:
            pid = tracked_pids.get(p, 0)
            if pid > 0:
                if _check_single_pid_matches(pid, p):
                    alive[p] = pid
                elif p not in inactive:
                    need_full_scan = True
            elif p not in inactive:
                need_full_scan = True
        if not need_full_scan:
            return alive
        return get_running_pids(pkg_list)

    def shield_pids_once(self, pids_dict: dict[str, int]) -> None:
        if not is_root() or not pids_dict:
            return
        live_pids = set(pids_dict.values())
        self._shielded_pids &= live_pids
        for pid in live_pids:
            if pid in self._shielded_pids:
                continue
            try:
                with open(f"/proc/{pid}/oom_score_adj", "w", encoding="utf-8") as f:
                    f.write("-300")
                self._shielded_pids.add(pid)
            except OSError:
                pass

    def force_stop_and_verify(self, pkg: str, old_pid: int = 0, timeout: float = 5.0) -> bool:
        force_stop_package(pkg, shell=self.shell)
        start_m = self.monotonic()
        deadline = start_m + max(1.0, timeout)
        sigkill_sent = False
        while self.monotonic() < deadline:
            if old_pid > 0:
                if not _check_single_pid_matches(old_pid, pkg):
                    if pkg not in get_running_pids([pkg]):
                        self.log_tailer.reset(pkg)
                        return True
                elif not sigkill_sent and (self.monotonic() - start_m) >= 2.5:
                    # Re-verify PID still belongs to exact target package before SIGKILL
                    if _check_single_pid_matches(old_pid, pkg):
                        try:
                            os.kill(old_pid, signal.SIGKILL)
                        except OSError:
                            pass
                    sigkill_sent = True
            elif pkg not in get_running_pids([pkg]):
                self.log_tailer.reset(pkg)
                return True
            time.sleep(0.6)
        if old_pid > 0 and _check_single_pid_matches(old_pid, pkg):
            return False
        if pkg not in get_running_pids([pkg]):
            self.log_tailer.reset(pkg)
            return True
        return False

    def launch_package(
        self,
        pkg: str,
        launch_uri: str,
        bypass: bool = False,
        change_face_id: bool = False,
        noka_auth_wait: float = 4.0,
    ) -> tuple[bool, int]:
        ok = launch_roblox_package(
            pkg,
            launch_uri,
            bypass=bypass,
            change_face_id=change_face_id,
            noka_auth_wait=noka_auth_wait,
            shell=self.shell,
        )
        pid = get_running_pids([pkg]).get(pkg, 0) if ok else 0
        return ok, pid

    def resend_deeplink(self, pkg: str, launch_uri: str) -> bool:
        """Sends a single VIEW deeplink intent to an already-running package without force-stopping it."""
        ensure_system_path()
        uri = (launch_uri or "").strip()
        if uri and uri.lower().startswith(("http://", "https://", "roblox-player:")):
            conv = convert_share_link_to_protocol(uri)
            if conv:
                uri = conv
        if not uri:
            return False
        am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
        user_id = get_pkg_user_id(pkg)
        cmd = (
            f"{am_bin} start --user {_sh_quote(user_id)} -p {_sh_quote(pkg)} "
            f"-a android.intent.action.VIEW -d {_sh_quote(uri)} -f 0x20000000"
        )
        rc, out = self.shell.run(cmd, timeout=10.0)
        return rc == 0 and "error:" not in (out or "").lower()

    def read_pid_metrics(self, pid: int, proc_root: str = "/proc") -> tuple[float, int]:
        """Reads true memory footprint (Pss -> RssAnon -> VmRSS -> stat) and utime+stime CPU ticks."""
        if pid <= 0:
            return 0.0, -1
        pid_dir = os.path.join(proc_root, str(pid))
        stat_rss_mb = 0.0
        proc_ticks = -1
        try:
            with open(os.path.join(pid_dir, "stat"), "r", encoding="utf-8", errors="ignore") as f:
                raw = f.read()
            rparen = raw.rfind(")")
            if rparen != -1:
                fields = raw[rparen + 2 :].split()
                if len(fields) > 12:
                    proc_ticks = int(fields[11]) + int(fields[12])
                if len(fields) > 21:
                    rss_pages = int(fields[21])
                    if rss_pages > 0:
                        page_sz = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096
                        stat_rss_mb = round((rss_pages * page_sz) / 1048576.0, 1)
        except (OSError, ValueError):
            return 0.0, -1

        ram_mb = 0.0
        # Priority 1: True Proportional Set Size (Pss) from smaps_rollup
        try:
            with open(os.path.join(pid_dir, "smaps_rollup"), "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith("Pss:"):
                        parts = line.split()
                        if len(parts) >= 2 and parts[1].isdigit():
                            pss_kb = int(parts[1])
                            if pss_kb > 0:
                                ram_mb = round(pss_kb / 1024.0, 1)
                        break
        except OSError:
            pass

        # Priority 2: Private anonymous RSS (RssAnon) -> VmRSS in a single status open
        if ram_mb <= 0.0:
            rss_anon_kb = 0
            vm_rss_kb = 0
            try:
                with open(os.path.join(pid_dir, "status"), "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if line.startswith("RssAnon:"):
                            parts = line.split()
                            if len(parts) >= 2 and parts[1].isdigit():
                                rss_anon_kb = int(parts[1])
                        elif line.startswith("VmRSS:"):
                            parts = line.split()
                            if len(parts) >= 2 and parts[1].isdigit():
                                vm_rss_kb = int(parts[1])
                        if rss_anon_kb > 0 and vm_rss_kb > 0:
                            break
            except OSError:
                pass
            if rss_anon_kb > 0:
                ram_mb = round(rss_anon_kb / 1024.0, 1)
            elif vm_rss_kb > 0:
                ram_mb = round(vm_rss_kb / 1024.0, 1)

        # Priority 3: Fallback to /proc/<pid>/stat resident pages
        if ram_mb <= 0.0 and stat_rss_mb > 0.0:
            ram_mb = stat_rss_mb
        return ram_mb, proc_ticks

    def clear_transient_cache(self, pkg: str) -> None:
        clear_package_transient_cache(pkg)

    def deploy_client_fflags(self, pkg: str, idle_fps: int = 5) -> bool:
        return deploy_client_app_settings(pkg, idle_fps=idle_fps)

    def cleanup_package_junk(
        self,
        pkg: str,
        keep_logs: int = 2,
        http_cache_max_mb: int = 180,
    ) -> tuple[int, int]:
        res = cleanup_package_junk(pkg, keep_logs=keep_logs)
        if http_cache_max_mb > 0:
            prune_package_http_cache(pkg, max_mb=http_cache_max_mb)
        return res

    def unthrottle_packages(self, pkgs: list[str]) -> int:
        pending = [p for p in pkgs if p and p not in self._unthrottled_pkgs]
        if not pending:
            return 0
        applied = unthrottle_packages_for_farming(pending, shell=self.shell)
        self._unthrottled_pkgs.update(pending)
        return applied

    def relieve_memory(self) -> None:
        relieve_system_memory()

    def soft_trim_memory(self, pkgs: list[str]) -> int:
        """Requests Android RUNNING_LOW memory trim on live packages + drops page cache / compacts memory."""
        ensure_system_path()
        am_bin = "/system/bin/am" if os.path.exists("/system/bin/am") else "am"
        trimmed = 0
        for pkg in pkgs:
            if not pkg:
                continue
            user_id = get_pkg_user_id(pkg)
            cmd = f"{am_bin} send-trim-memory --user {_sh_quote(user_id)} {_sh_quote(pkg)} RUNNING_LOW"
            rc, out = self.shell.run(cmd, timeout=5.0)
            if rc == 0 and "error:" not in (out or "").lower():
                trimmed += 1
        self.relieve_memory()
        if is_root() and os.path.exists("/proc/sys/vm/compact_memory"):
            try:
                with open("/proc/sys/vm/compact_memory", "w", encoding="utf-8") as f:
                    f.write("1\n")
            except OSError:
                pass
        return trimmed

    def read_mem_stats(self) -> tuple[float, float, float, float]:
        """Returns (tool_cpu_pct, tool_ram_pct, sys_ram_pct, avail_ram_mb)."""
        cpu, ram_pct = self.mon.get_cpu_ram()
        return cpu, ram_pct, self.mon.sys_ram_pct, self.mon.avail_ram_mb

    def check_foreground_packages_batch(self, pkgs: list[str]) -> dict[str, str]:
        """Single batched dumpsys call via persistent shell -> maps pkg -> focused activity hint."""
        if not pkgs:
            return {}
        rc, out = self.shell.run(
            "dumpsys activity activities 2>/dev/null | grep -E 'mCurrentFocus|topResumedActivity|mResumedActivity' | head -n 6",
            timeout=5.0,
        )
        if rc != 0 or not out:
            return {}
        pkg_set = set(pkgs)
        focused_pkg = ""
        focused_act = ""
        m = _RE_DUMPSYS_FOCUS.search(out)
        if m:
            focused_pkg, focused_act = m.group(1), m.group(2)
        result: dict[str, str] = {}
        if focused_pkg:
            result["_focused_pkg"] = focused_pkg
            result["_focused_act"] = focused_act
            if focused_pkg in pkg_set:
                if _RE_ROBLOX_APP_HOME.search(focused_act):
                    result[focused_pkg] = "ROBLOX_HOME"
                elif _RE_ROBLOX_GAME_ACTIVITY.search(focused_act):
                    result[focused_pkg] = "ROBLOX_IN_GAME"
            elif _RE_HOME_ACTIVITY_HINT.search(focused_pkg) or _RE_HOME_ACTIVITY_HINT.search(focused_act):
                result["_launcher_home"] = focused_pkg
        return result

    def probe_network(self, timeout: float = 3.0, check_http_529: bool = False) -> bool:
        """Checks Roblox reachability directly (TCP for network outage; lightweight HTTP HEAD for 529 recovery)."""
        if check_http_529:
            url = "https://www.roblox.com/"
            if not HAS_WORKING_SSL:
                curl_bin = next(
                    (c for c in ("/data/data/com.termux/files/usr/bin/curl", "/system/bin/curl", "curl") if c == "curl" or os.path.isfile(c)),
                    None,
                )
                if not curl_bin:
                    return False
                rc, out, _ = run_cmd(
                    [curl_bin, "-sS", "-I", "-m", str(max(1, int(timeout))), "-o", os.devnull, "-w", "%{http_code}", url],
                    timeout=timeout + 2.0,
                )
                if rc != 0:
                    return False
                try:
                    code = int(out.strip())
                except ValueError:
                    return False
                return 0 < code < 500 and code != 529
            req = urllib.request.Request(url, headers={"User-Agent": DISCORD_USER_AGENT}, method="HEAD")
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    code = int(resp.getcode() or 0)
                    return 0 < code < 500 and code != 529
            except urllib.error.HTTPError as e:
                return 0 < e.code < 500 and e.code != 529
            except (urllib.error.URLError, OSError, ValueError):
                return False

        sock: socket.socket | None = None
        try:
            sock = socket.create_connection(("www.roblox.com", 443), timeout=timeout)
            return True
        except OSError:
            return False
        finally:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass

    def is_package_installed(self, pkg: str) -> bool:
        return is_package_actually_installed(pkg)

    def sync_packages_cached(
        self,
        cfg: dict[str, object],
        pkg_map: dict[str, dict[str, object]],
        allow_auto_add: bool = True,
    ) -> tuple[dict[str, dict[str, object]], list[str], list[str]]:
        pkg_list_file = "/data/system/packages.list"
        if pkg_map and os.path.isfile(pkg_list_file):
            try:
                st = os.stat(pkg_list_file)
                sig = (st.st_mtime_ns, st.st_size)
                if self._pkg_list_sig == sig:
                    return pkg_map, [], []
                self._pkg_list_sig = sig
            except OSError:
                pass
        return sync_package_map(cfg, pkg_map, allow_auto_add=allow_auto_add)

    def audit_autoexec_cached(
        self,
        known_pkgs: list[str],
        force_rewrite: bool = False,
        idle_fps: int = 5,
    ) -> tuple[int, int, int]:
        return verify_and_repair_autoexecute(known_pkgs, force_rewrite=force_rewrite, idle_fps=idle_fps)

    def read_heartbeats(
        self,
        known_pkgs: list[str],
        extra_filename: str = "",
        known_uids: list[str] | set[str] | None = None,
    ) -> tuple[dict[str, dict[str, object]], dict[str, dict[str, object]], dict[str, dict[str, object]], dict[str, dict[str, object]]]:
        return self.hb_reader.read_all(known_pkgs, extra_filename=extra_filename, known_uids=known_uids)

    def tail_native_log(
        self,
        pkg: str,
        now_mono: float,
        min_mtime_wall: float = 0.0,
        skip_existing_on_attach: bool = False,
    ) -> LogSignal | None:
        return self.log_tailer.tail(
            pkg,
            now_mono,
            min_mtime_wall=min_mtime_wall,
            skip_existing_on_attach=skip_existing_on_attach,
        )


# ==============================================================================
# PS99 STATE MACHINE, ERROR POLICY, BACKOFF & CIRCUIT BREAKER
# ==============================================================================
class TabState(str, enum.Enum):
    HEALTHY = "HEALTHY"
    LOADING = "LOADING"
    TRANSITIONING = "TRANSITIONING"
    SUSPECTED_ERROR = "SUSPECTED_ERROR"
    QUEUED_REJOIN = "QUEUED_REJOIN"
    LAUNCHING = "LAUNCHING"
    BACKOFF = "BACKOFF"
    QUARANTINED = "QUARANTINED"
    PAUSED_GLOBAL = "PAUSED_GLOBAL"
    PAUSED_MANUAL = "PAUSED_MANUAL"


@dataclasses.dataclass(slots=True, frozen=True)
class ErrorPolicy:
    code: str
    category: str       # NETWORK | AFK | KICK | CLIENT_BEHAVIOR | CONFLICT | VIP_PERM | OUTAGE | AUTH
    action: str         # QUEUE | BACKOFF | QUARANTINE | CIRCUIT_BREAKER
    label_vi: str
    alert: bool = False
    clear_cache: bool = False
    count_failure: bool = True


_ERROR_POLICIES: dict[str, ErrorPolicy] = {
    "277": ErrorPolicy("277", "NETWORK", "QUEUE", "Mất kết nối (277)", alert=False),
    "279": ErrorPolicy("279", "NETWORK", "QUEUE", "Không vào được SV (279)", alert=False),
    "260": ErrorPolicy("260", "NETWORK", "QUEUE", "Lỗi dữ liệu SV (260)", alert=False),
    "272": ErrorPolicy("272", "NETWORK", "QUEUE", "Mất kết nối (272)", alert=False),
    "769": ErrorPolicy("769", "NETWORK", "QUEUE", "Lỗi teleport (769)", alert=False),
    "772": ErrorPolicy("772", "NETWORK", "QUEUE", "Server đầy (772)", alert=False),
    "773": ErrorPolicy("773", "NETWORK", "QUEUE", "Lỗi chuyển map (773)", alert=False),
    "278": ErrorPolicy("278", "AFK", "QUEUE", "Kick AFK 20p (278)", alert=False, count_failure=False),
    "267": ErrorPolicy("267", "KICK", "BACKOFF", "Bị kick game (267)", alert=False),
    "268": ErrorPolicy("268", "CLIENT_BEHAVIOR", "BACKOFF", "Lỗi client (268)", alert=True, clear_cache=True),
    "273": ErrorPolicy("273", "CONFLICT", "BACKOFF", "Acc mở máy khác (273)", alert=True, count_failure=False),
    "264": ErrorPolicy("264", "CONFLICT", "BACKOFF", "Acc đang game khác (264)", alert=True, count_failure=False),
    "524": ErrorPolicy("524", "VIP_PERM", "BACKOFF", "VIP lỗi/hết quyền (524)", alert=True, count_failure=False),
    "529": ErrorPolicy("529", "OUTAGE", "CIRCUIT_BREAKER", "Roblox bảo trì/sập (529)", alert=True, count_failure=False),
    "403": ErrorPolicy("403", "AUTH", "QUARANTINE", "Lỗi xác thực (403)", alert=True, count_failure=False),
}


def classify_roblox_error(error_code: str, error_text: str = "") -> ErrorPolicy:
    code = str(error_code or "").strip()
    txt = str(error_text or "").strip()
    if code == "17":
        code = "279"
    if txt and _RE_LOG_AUTH.search(txt):
        disp = code if code else "AUTH"
        return ErrorPolicy(disp, "AUTH", "QUARANTINE", f"Lỗi tài khoản/Auth ({disp})", alert=True, count_failure=False)
    if code in _ERROR_POLICIES:
        return _ERROR_POLICIES[code]
    if txt:
        m = _RE_HTTP_ERR_CODE.search(txt)
        if m and m.group(1) in _ERROR_POLICIES:
            return _ERROR_POLICIES[m.group(1)]
        if "id=17" in txt.lower() or "id = 17" in txt.lower():
            return _ERROR_POLICIES["279"]
    return ErrorPolicy(code or "ERR", "NETWORK", "QUEUE", f"Ngắt kết nối ({code or 'ERR'})", alert=False)


def compute_backoff(
    retry_count: int,
    base_sec: float = 20.0,
    max_sec: float = 600.0,
    jitter_ratio: float = 0.2,
    rng: random.Random | None = None,
) -> float:
    exp = max(0, int(retry_count) - 1)
    raw = min(float(max_sec), max(1.0, float(base_sec)) * (2 ** min(exp, 16)))
    jr = max(0.0, min(0.5, float(jitter_ratio)))
    factor = (rng.uniform(1.0 - jr, 1.0 + jr) if rng is not None else random.uniform(1.0 - jr, 1.0 + jr))
    return round(max(1.0, min(float(max_sec), raw * factor)), 2)


@dataclasses.dataclass(slots=True)
class TabRuntime:
    pkg: str
    state: TabState = TabState.QUEUED_REJOIN
    pre_pause_state: TabState = TabState.QUEUED_REJOIN
    pid: int = 0
    reason: str = "Chờ mở lần đầu"
    last_error_code: str = ""
    last_place_id: str = ""
    last_universe_id: int = 0
    launched_mono: float = 0.0
    launched_wall: float = 0.0
    healthy_since_mono: float = 0.0
    last_force_kill_mono: float = 0.0
    last_hb_ts: int = 0
    min_session_hb_ts: int = 0
    last_hb_observed_mono: float = 0.0
    session_hb_seen: bool = False
    session_world_ready: bool = False
    last_farm_hb_ts: int = 0
    min_session_farm_ts: int = 0
    last_farm_hb_observed_mono: float = 0.0
    farm_hb_seen: bool = False
    transition_started_mono: float = 0.0
    strikes: int = 0
    last_strike_mono: float = 0.0
    suspected_reason: str = ""
    retry_count: int = 0
    rejoin_count: int = 0
    backoff_until_mono: float = 0.0
    queued_at_mono: float = 0.0
    queue_priority: int = 1
    no_hb_warned: bool = False
    executor_timeout_retried: bool = False
    huge_count: int = -1
    titanic_count: int = -1
    gems: int = -1
    last_asset_sig: tuple[int, int, int] = (-1, -1, -1)
    last_asset_progress_mono: float = 0.0
    stall_alerted: bool = False
    bridge_headless_done: bool = False
    deeplink_retried: bool = False
    log_joined_game: bool = False
    last_dgt: int = -1
    last_dgt_change_mono: float = 0.0
    last_proc_ticks: int = -1
    last_proc_tick_change_mono: float = 0.0
    last_metrics_read_mono: float = 0.0
    rss_mb: float = 0.0
    crash_mono: collections.deque = dataclasses.field(default_factory=lambda: collections.deque(maxlen=16))
    launch_lock: threading.Lock = dataclasses.field(default_factory=threading.Lock)


class CircuitBreaker:
    """Detects mass disconnects / Roblox 529 outages and prevents launch storms."""

    __slots__ = ("_events", "is_529_outage", "last_probe_mono", "paused_global", "reason")

    def __init__(self) -> None:
        self._events: collections.deque[tuple[float, str, str]] = collections.deque(maxlen=64)
        self.paused_global = False
        self.is_529_outage = False
        self.last_probe_mono = -1e9
        self.reason = ""

    def record(self, now_mono: float, pkg: str, code: str) -> None:
        self._events.append((now_mono, pkg, code))

    def should_trip(self, now_mono: float, active_tab_count: int, ratio: float, window_sec: float) -> tuple[bool, str]:
        cutoff = now_mono - max(10.0, window_sec)
        while self._events and self._events[0][0] < cutoff:
            self._events.popleft()
        if not self._events:
            return False, ""
        unique_pkgs = {pkg for _, pkg, _ in self._events}
        codes_529 = [pkg for _, pkg, c in self._events if c == "529"]
        if codes_529:
            return True, f"Roblox 529 ({len(set(codes_529))} tab)"
        if active_tab_count >= 2:
            needed = max(2, int((active_tab_count * ratio) + 0.999))
            if len(unique_pkgs) >= needed:
                return True, f"Rớt đồng loạt {len(unique_pkgs)}/{active_tab_count} tab"
        return False, ""

    def reset(self) -> None:
        self._events.clear()
        self.paused_global = False
        self.is_529_outage = False
        self.reason = ""


@dataclasses.dataclass(slots=True)
class EventEntry:
    wall_ts: float
    level: str  # OK | WARN | ERR | NET | INFO
    message: str


class RejoinEngine:
    """Single-loop deterministic PS99 auto-rejoin engine (100% decoupled from UI)."""

    def __init__(
        self,
        cfg: dict[str, object],
        pkg_map: dict[str, dict[str, object]],
        adapter: SystemAdapter,
        bypass: bool = False,
        force_kill_min: int | None = None,
        notifier: DiscordWebhookNotifier | None = None,
        hwid_worker: HwidResetWorker | None = None,
        config_path: str = CONFIG_PATH,
        packages_path: str = PACKAGES_PATH,
        heartbeat_path: str = TOOL_HEARTBEAT_PATH,
        rng: random.Random | None = None,
    ) -> None:
        self.cfg = cfg
        self.pkg_map = pkg_map
        self.adapter = adapter
        self.bypass = bypass
        self._force_kill_min_override: int | None = None if force_kill_min is None else max(0, int(force_kill_min))
        self.force_kill_min = (
            max(0, int(self._cfg_num("force_kill_min", 0)))
            if self._force_kill_min_override is None
            else self._force_kill_min_override
        )
        self.notifier = notifier
        self.hwid_worker = hwid_worker
        self.config_path = config_path
        self.packages_path = packages_path
        self.heartbeat_path = heartbeat_path
        self._rng = rng or random.Random()

        now_m = self.adapter.monotonic()
        now_w = self.adapter.wall_time()
        self.started_mono = now_m
        self.started_wall = now_w
        self.breaker = CircuitBreaker()
        self.tabs: dict[str, TabRuntime] = {}
        self.events: collections.deque[EventEntry] = collections.deque(maxlen=64)
        self.error_counts: collections.Counter[str] = collections.Counter()
        self.total_rejoins = 0
        self.total_ticks = 0
        self.last_launch_mono = -1e9
        self.next_launch_allowed_mono = now_m
        self.last_sync_mono = now_m
        self.last_autoexec_mono = now_m
        self.last_cache_drop_mono = -1e9
        self.last_ram_rotate_mono = -1e9
        self._low_ram_since_mono: float = 0.0
        self._soft_trim_done_mono: float = -1e9
        self._soft_trim_pending_since_mono: float = 0.0
        self._gems_baseline: dict[str, tuple[int, float]] = {}
        self._gems_latest: dict[str, int] = {}
        self.last_hb_write_mono = -1e9
        self.last_report_mono = now_m
        self.last_cfg_check_mono = now_m
        self.last_cfg_mtime_ns = self._get_config_mtime()
        self.last_cpu_pct = 0.0
        self.last_tool_ram_pct = 0.0
        self.last_sys_ram_pct = 0.0
        self.last_avail_ram_mb = 2048.0
        self.global_paused_manual = False
        self._booting_pkg: str = ""
        self.dirty = True
        self._need_initial_scan = True
        self.next_sleep_sec = float(self.cfg.get("active_loop_interval_sec", 3))
        self._event_lock = threading.Lock()
        self._control_lock = threading.Lock()

        stagger = max(1, int(self._cfg_num("launch_stagger_seconds", 35)))
        seq_boot = bool(self.cfg.get("sequential_boot_wait_ready", True))
        for idx, p in enumerate(sorted(self.pkg_map.keys())):
            info = self.pkg_map[p]
            tab = TabRuntime(
                pkg=p,
                state=TabState.QUEUED_REJOIN,
                reason="Chờ lượt mở đầu" if idx > 0 else "Chuẩn bị mở",
                last_force_kill_mono=now_m,
                queued_at_mono=now_m + (idx * 0.001),
                backoff_until_mono=now_m if (seq_boot or idx == 0) else (now_m + (idx * stagger)),
                queue_priority=1,
            )
            if info.get("place_id"):
                tab.last_place_id = str(info.get("place_id"))
            self.tabs[p] = tab

        self.emit("INFO", f"Khởi động engine v{APP_VERSION} ({len(self.tabs)} tab, PS99)")

    def _cfg_num(self, key: str, default: float) -> float:
        try:
            return float(self.cfg.get(key, default))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return float(default)

    def _get_config_mtime(self) -> int:
        try:
            return os.stat(self.config_path).st_mtime_ns
        except OSError:
            return 0

    def _hot_reload_config(self, now_m: float) -> None:
        if (now_m - self.last_cfg_check_mono) < 15.0:
            return
        self.last_cfg_check_mono = now_m
        mt = self._get_config_mtime()
        if mt and mt != self.last_cfg_mtime_ns:
            self.last_cfg_mtime_ns = mt
            updated, status = load_config_with_status(self.config_path, fallback=self.cfg)
            if status in ("ok", "upgraded"):
                self.cfg.update(updated)
                if self._force_kill_min_override is None:
                    self.force_kill_min = max(0, int(self._cfg_num("force_kill_min", 0)))
                self.emit("INFO", "Đã nạp lại config.json nóng")
            elif status == "error":
                self.emit("WARN", "config.json tạm lỗi cú pháp -> giữ nguyên cấu hình đang chạy")

    def emit(self, level: str, message: str) -> None:
        with self._event_lock:
            self.events.append(EventEntry(self.adapter.wall_time(), level, message[:180]))
            self.dirty = True
        log_fn = {
            "ERR": _LOGGER.error,
            "WARN": _LOGGER.warning,
            "NET": _LOGGER.warning,
        }.get(level, _LOGGER.info)
        log_fn("[%s] %s", level, message)

    def _count_error(self, code: str) -> None:
        key = str(code or "ERR")[:16]
        if key not in self.error_counts and len(self.error_counts) >= 32:
            return
        self.error_counts[key] += 1

    def _notify(
        self,
        dedup_key: str,
        title: str,
        desc: str,
        color: int = 0x38BDF8,
        cooldown: float = 120.0,
    ) -> None:
        if self.notifier is not None:
            self.notifier.enqueue(dedup_key, title, desc, color=color, cooldown_sec=cooldown)

    def _set_state(self, tab: TabRuntime, new_state: TabState, reason: str) -> None:
        if tab.state != new_state or tab.reason != reason:
            tab.state = new_state
            tab.reason = reason
            self.dirty = True

    def _mark_session_cleared(self, tab: TabRuntime, now_m: float, now_w: float | None = None) -> None:
        wall_now = self.adapter.wall_time() if now_w is None else now_w
        # Advance min_session_* floors BEFORE clearing last_*_ts so stale files from old session are never re-read
        tab.min_session_hb_ts = max(
            tab.min_session_hb_ts,
            (tab.last_hb_ts + 1) if tab.last_hb_ts > 0 else 0,
            int(wall_now),
        )
        tab.min_session_farm_ts = max(
            tab.min_session_farm_ts,
            (tab.last_farm_hb_ts + 1) if tab.last_farm_hb_ts > 0 else 0,
            int(wall_now),
        )
        tab.pid = 0
        tab.session_hb_seen = False
        tab.session_world_ready = False
        tab.farm_hb_seen = False
        tab.last_hb_ts = 0
        tab.last_hb_observed_mono = 0.0
        tab.last_farm_hb_ts = 0
        tab.last_farm_hb_observed_mono = 0.0
        tab.launched_mono = 0.0
        tab.healthy_since_mono = 0.0
        tab.transition_started_mono = 0.0
        tab.strikes = 0
        tab.suspected_reason = ""
        tab.no_hb_warned = False
        tab.huge_count = -1
        tab.titanic_count = -1
        tab.gems = -1
        tab.last_asset_sig = (-1, -1, -1)
        tab.last_asset_progress_mono = 0.0
        tab.stall_alerted = False
        tab.bridge_headless_done = False
        tab.deeplink_retried = False
        tab.log_joined_game = False
        tab.last_dgt = -1
        tab.last_dgt_change_mono = 0.0
        tab.last_proc_ticks = -1
        tab.last_proc_tick_change_mono = 0.0
        tab.last_metrics_read_mono = 0.0
        tab.rss_mb = 0.0
        tab.last_force_kill_mono = now_m
        if self._booting_pkg == tab.pkg:
            self._booting_pkg = ""

    def _queue_tab(self, tab: TabRuntime, now_m: float, priority: int, reason: str, delay_sec: float = 0.0) -> None:
        tab.queue_priority = priority
        tab.queued_at_mono = now_m
        if delay_sec > 0:
            tab.backoff_until_mono = max(tab.backoff_until_mono, now_m + delay_sec)
            self._set_state(tab, TabState.BACKOFF, reason)
        else:
            tab.backoff_until_mono = 0.0
            self._set_state(tab, TabState.QUEUED_REJOIN, reason)

    def _kill_and_schedule(
        self,
        tab: TabRuntime,
        now_m: float,
        policy: ErrorPolicy,
        source: str,
        bypass_circuit: bool = False,
    ) -> None:
        self._count_error(policy.code)
        tab.last_error_code = policy.code
        old_pid = tab.pid
        killed_ok = self.adapter.force_stop_and_verify(tab.pkg, old_pid=old_pid, timeout=5.0)
        if not killed_ok:
            self.emit("WARN", f"{tab.pkg}: force-stop chưa xác nhận tắt hẳn PID {old_pid}")
        self._mark_session_cleared(tab, now_m)

        if policy.clear_cache or (
            self.cfg.get("auto_clear_cache_on_crash", True) and tab.retry_count >= 2
        ):
            self.adapter.clear_transient_cache(tab.pkg)

        if policy.action == "QUARANTINE":
            self._set_state(tab, TabState.QUARANTINED, policy.label_vi)
            self.emit("ERR", f"{tab.pkg}: CÁCH LY ({policy.label_vi}) [{source}]")
            self._notify(
                f"quar:{tab.pkg}:{policy.code}",
                "Tab bị cách ly (Cần kiểm tra)",
                f"Gói `{tab.pkg}` • {policy.label_vi}\nNguồn: {source}\nĐã ngừng spam launch để bảo vệ tài khoản.",
                color=0xEF4444,
                cooldown=300.0,
            )
            return

        if policy.code in ("267", "273") and self.cfg.get("change_accounts"):
            new_ck = pull_next_unused_cookie(self.cfg)
            if new_ck:
                inject_cookie_to_package(tab.pkg, new_ck)
                self.emit("INFO", f"{tab.pkg}: đổi cookie theo lỗi {policy.code}")

        if policy.code == "524" and self.cfg.get("fallback_public_on_524", False):
            default_pid = str(self.cfg.get("default_place_id", PS99_PLACE_ID))
            self.pkg_map[tab.pkg]["launch_uri"] = f"roblox://placeId={default_pid}"
            self.pkg_map[tab.pkg]["label"] = f"PS99 Public ({default_pid})"
            self.emit("WARN", f"{tab.pkg}: lỗi 524 -> chuyển tạm sang Public {default_pid}")

        if policy.action == "CIRCUIT_BREAKER" and not bypass_circuit:
            self.breaker.record(now_m, tab.pkg, policy.code)
            cd = max(30.0, self._cfg_num("base_backoff_sec", 20.0) * 2.0)
            self._queue_tab(tab, now_m, priority=2, reason=policy.label_vi, delay_sec=cd)
            self.emit("NET", f"{tab.pkg}: {policy.label_vi} -> báo Circuit Breaker")
            self._notify(
                f"err529:{policy.code}",
                "Roblox gặp sự cố diện rộng (529)",
                f"Phát hiện lỗi 529 trên `{tab.pkg}`. Đang kích hoạt Circuit Breaker.",
                color=0xF59E0B,
                cooldown=180.0,
            )
            return

        if policy.category in ("NETWORK", "OUTAGE") and not bypass_circuit:
            self.breaker.record(now_m, tab.pkg, policy.code)

        if policy.count_failure:
            tab.retry_count += 1
            max_fail = max(2, int(self._cfg_num("max_consecutive_failures", 6)))
            if tab.retry_count >= max_fail:
                self._set_state(tab, TabState.QUARANTINED, f"Lỗi lặp x{tab.retry_count} ({policy.code})")
                self.emit("ERR", f"{tab.pkg}: CÁCH LY sau {tab.retry_count} lỗi liên tiếp ({policy.code})")
                self._notify(
                    f"maxfail:{tab.pkg}",
                    "Tab lỗi liên tiếp vượt ngưỡng",
                    f"Gói `{tab.pkg}` lỗi {tab.retry_count} lần liên tiếp (cuối: {policy.label_vi}). Đã cách ly.",
                    color=0xEF4444,
                    cooldown=300.0,
                )
                return

        if policy.category == "AFK":
            self._queue_tab(tab, now_m, priority=1, reason=policy.label_vi, delay_sec=0.0)
            self.emit("INFO", f"{tab.pkg}: {policy.label_vi} -> xếp hàng mở lại")
        elif policy.code == "267":
            cd = max(10.0, self._cfg_num("cooldown_267_sec", 45.0))
            self._queue_tab(tab, now_m, priority=2, reason=f"Kick 267 (nghỉ {int(cd)}s)", delay_sec=cd)
            self.emit("WARN", f"{tab.pkg}: {policy.label_vi} -> cooldown {int(cd)}s")
        elif policy.code == "268":
            cd = max(30.0, self._cfg_num("cooldown_268_sec", 180.0))
            self._queue_tab(tab, now_m, priority=2, reason=f"Lỗi 268 (nghỉ {int(cd)}s)", delay_sec=cd)
            self.emit("WARN", f"{tab.pkg}: {policy.label_vi} -> dọn cache, nghỉ {int(cd)}s")
            self._notify(
                f"err268:{tab.pkg}",
                "Cảnh báo lỗi client 268",
                f"Gói `{tab.pkg}` gặp mã 268. Đã dọn cache tạm và nghỉ {int(cd)}s.",
                color=0xF59E0B,
                cooldown=300.0,
            )
        elif policy.code in ("273", "264"):
            cd = max(60.0, self._cfg_num("cooldown_273_264_sec", 300.0))
            self._queue_tab(tab, now_m, priority=3, reason=f"{policy.code} (nghỉ {int(cd)}s)", delay_sec=cd)
            self.emit("WARN", f"{tab.pkg}: {policy.label_vi} -> KHÔNG mở đè, nghỉ {int(cd)}s")
            self._notify(
                f"conflict:{tab.pkg}:{policy.code}",
                "Xung đột phiên đăng nhập",
                f"Gói `{tab.pkg}` gặp `{policy.label_vi}`. Tạm nghỉ {int(cd)}s để tránh 2 máy đá nhau.",
                color=0xF59E0B,
                cooldown=300.0,
            )
        elif policy.code == "524":
            cd = max(60.0, self._cfg_num("cooldown_524_sec", 180.0))
            self._queue_tab(tab, now_m, priority=3, reason=f"VIP 524 (nghỉ {int(cd)}s)", delay_sec=cd)
            self.emit("WARN", f"{tab.pkg}: {policy.label_vi} -> nghỉ {int(cd)}s")
            self._notify(
                f"vip524:{tab.pkg}",
                "Lỗi quyền vào Server VIP (524)",
                f"Gói `{tab.pkg}` gặp mã 524 (VIP hết hạn/khóa). Giữ nguyên URI gốc, nghỉ {int(cd)}s.",
                color=0xF59E0B,
                cooldown=300.0,
            )
        else:
            if tab.retry_count <= 1:
                self._queue_tab(tab, now_m, priority=1, reason=policy.label_vi, delay_sec=0.0)
                self.emit("WARN", f"{tab.pkg}: {policy.label_vi} -> xếp hàng mở lại")
            else:
                delay = compute_backoff(
                    tab.retry_count,
                    self._cfg_num("base_backoff_sec", 20.0),
                    self._cfg_num("max_backoff_sec", 600.0),
                    self._cfg_num("backoff_jitter_ratio", 0.2),
                    rng=self._rng,
                )
                self._queue_tab(tab, now_m, priority=2, reason=f"{policy.code} backoff {int(delay)}s", delay_sec=delay)
                self.emit("WARN", f"{tab.pkg}: {policy.label_vi} x{tab.retry_count} -> backoff {int(delay)}s")

        if self.hwid_worker is not None and policy.category not in ("CONFLICT", "VIP_PERM", "AUTH"):
            self.hwid_worker.request_reset(f"{policy.code}: {tab.pkg}")

    def _register_strike(self, tab: TabRuntime, now_m: float, reason: str, debounce_override: float = 0.0) -> bool:
        """Returns True only when confirm_strikes consecutive debounced strikes are reached."""
        debounce = debounce_override if debounce_override > 0 else max(1.0, self._cfg_num("strike_debounce_sec", 10.0))
        needed = max(1, int(self._cfg_num("confirm_strikes", 3)))
        if tab.strikes == 0 or (now_m - tab.last_strike_mono) >= debounce:
            tab.strikes += 1
            tab.last_strike_mono = now_m
            tab.suspected_reason = reason
            self._set_state(tab, TabState.SUSPECTED_ERROR, f"{reason} ({tab.strikes}/{needed})")
            self.emit("WARN", f"{tab.pkg}: nghi lỗi '{reason}' strike {tab.strikes}/{needed}")
        return tab.strikes >= needed

    # --- Runtime Controls (for TUI Hotkeys & Tests) ---
    def toggle_pause_all(self) -> bool:
        with self._control_lock:
            self.global_paused_manual = not self.global_paused_manual
            for tab in self.tabs.values():
                if self.global_paused_manual:
                    if tab.state != TabState.PAUSED_MANUAL:
                        tab.pre_pause_state = tab.state
                        self._set_state(tab, TabState.PAUSED_MANUAL, "Tạm dừng thủ công")
                elif tab.state == TabState.PAUSED_MANUAL:
                    restored = tab.pre_pause_state if tab.pre_pause_state != TabState.PAUSED_MANUAL else TabState.QUEUED_REJOIN
                    self._set_state(tab, restored, "Đã tiếp tục")
            self.emit("INFO", "Tạm dừng toàn bộ tab" if self.global_paused_manual else "Tiếp tục theo dõi toàn bộ tab")
            return self.global_paused_manual

    def toggle_pause_tab(self, pkg: str) -> bool | None:
        with self._control_lock:
            tab = self.tabs.get(pkg)
            if tab is None:
                return None
            if tab.state == TabState.PAUSED_MANUAL:
                restored = tab.pre_pause_state if tab.pre_pause_state != TabState.PAUSED_MANUAL else TabState.QUEUED_REJOIN
                self._set_state(tab, restored, "Đã tiếp tục")
                self.emit("INFO", f"{pkg}: tiếp tục theo dõi")
                return False
            tab.pre_pause_state = tab.state
            self._set_state(tab, TabState.PAUSED_MANUAL, "Tạm dừng thủ công")
            self.emit("INFO", f"{pkg}: tạm dừng thủ công")
            return True

    def force_rejoin_tab(self, pkg: str) -> bool:
        with self._control_lock:
            tab = self.tabs.get(pkg)
            if tab is None:
                return False
            now_m = self.adapter.monotonic()
            if tab.pid > 0:
                self.adapter.force_stop_and_verify(pkg, old_pid=tab.pid, timeout=5.0)
            self._mark_session_cleared(tab, now_m)
            tab.executor_timeout_retried = False
            self._queue_tab(tab, now_m, priority=0, reason="Ép rejoin thủ công", delay_sec=0.0)
            self.emit("INFO", f"{pkg}: ép rejoin ngay")
            return True

    def unquarantine_tab(self, pkg: str | None = None) -> int:
        with self._control_lock:
            now_m = self.adapter.monotonic()
            count = 0
            targets = [self.tabs[pkg]] if (pkg and pkg in self.tabs) else list(self.tabs.values())
            for tab in targets:
                if tab.state == TabState.QUARANTINED:
                    tab.retry_count = 0
                    self._queue_tab(tab, now_m, priority=1, reason="Gỡ cách ly -> chờ mở", delay_sec=0.0)
                    count += 1
            if count > 0:
                self.emit("INFO", f"Đã gỡ cách ly {count} tab")
            return count

    def _enter_global_pause(self, now_m: float, reason: str, is_529: bool = False) -> None:
        self.breaker.paused_global = True
        self.breaker.is_529_outage = bool(is_529 or ("529" in reason))
        self.breaker.last_probe_mono = now_m
        self.breaker.reason = reason
        for tab in self.tabs.values():
            if tab.state in (TabState.QUEUED_REJOIN, TabState.BACKOFF, TabState.SUSPECTED_ERROR):
                tab.pre_pause_state = tab.state
                self._set_state(tab, TabState.PAUSED_GLOBAL, f"Chờ mạng ({reason})")
        self.emit("NET", f"Circuit Breaker MỞ: {reason} -> tạm dừng launch")
        self._notify(
            "cb:open",
            "Tạm dừng toàn bộ launch (Circuit Breaker)",
            f"Lý do: {reason}\nHệ thống sẽ ngừng spam kill/launch và probe định kỳ cho tới khi hồi phục.",
            color=0xEF4444,
            cooldown=180.0,
        )

    def _exit_global_pause(self, now_m: float) -> None:
        stagger = max(1.0, self._cfg_num("launch_stagger_seconds", 35.0))
        self.breaker.reset()
        q_idx = 0
        for p in sorted(self.tabs.keys()):
            tab = self.tabs[p]
            if tab.state == TabState.PAUSED_GLOBAL:
                tab.queued_at_mono = now_m + (q_idx * 0.001)
                tab.backoff_until_mono = now_m + (q_idx * stagger) if q_idx > 0 else now_m
                tab.queue_priority = 1
                self._set_state(tab, TabState.QUEUED_REJOIN, "Mạng hồi - chờ lượt")
                q_idx += 1
        self.next_launch_allowed_mono = now_m
        self.emit("OK", f"Mạng/Roblox đã hồi phục -> xả hàng đợi giãn cách ({q_idx} tab)")
        self._notify(
            "cb:close",
            "Mạng đã hồi phục",
            f"Circuit Breaker đã đóng. Đang xả lại hàng đợi giãn cách ({q_idx} tab, stagger {int(stagger)}s).",
            color=0x22C55E,
            cooldown=120.0,
        )

    def step(self) -> float:
        """Executes exactly one deterministic engine tick. Returns recommended sleep seconds."""
        self.total_ticks += 1
        now_m = self.adapter.monotonic()
        now_w = self.adapter.wall_time()
        self._hot_reload_config(now_m)

        # Periodic autoexec audit (stat-gated, near-zero cost)
        idle_fps = max(3, min(15, int(self._cfg_num("headless_idle_fps", 5))))
        autoexec_sec = max(12.0, self._cfg_num("autoexec_audit_sec", 12.0))
        if self.cfg.get("auto_deploy_lua", True) and (now_m - self.last_autoexec_mono) >= autoexec_sec:
            self.last_autoexec_mono = now_m
            d_cnt, rep_cnt, _ = self.adapter.audit_autoexec_cached(
                sorted(self.tabs.keys()),
                force_rewrite=False,
                idle_fps=idle_fps,
            )
            if rep_cnt > 0:
                self.emit("INFO", f"Autoexec: tự khôi phục {rep_cnt} file Lua ({d_cnt} thư mục)")

        # Periodic package sync (stat-gated on packages.list)
        sync_sec = max(10.0, self._cfg_num("sync_interval_sec", 15.0))
        if (now_m - self.last_sync_mono) >= sync_sec:
            self.last_sync_mono = now_m
            _, rem_pkgs, add_pkgs = self.adapter.sync_packages_cached(self.cfg, self.pkg_map, allow_auto_add=True)
            for rp in rem_pkgs:
                self.tabs.pop(rp, None)
                self._gems_baseline.pop(rp, None)
                self._gems_latest.pop(rp, None)
                self.emit("INFO", f"Đã gỡ app đã xóa: {rp}")
            for ap in add_pkgs:
                self.tabs[ap] = TabRuntime(pkg=ap, state=TabState.QUEUED_REJOIN, queued_at_mono=now_m, reason="App mới")
                if self.cfg.get("auto_deploy_lua", True):
                    self.adapter.audit_autoexec_cached([ap], force_rewrite=True, idle_fps=idle_fps)
                if self.cfg.get("auto_deploy_client_fflags", True):
                    self.adapter.deploy_client_fflags(ap, idle_fps=idle_fps)
                self.emit("INFO", f"Phát hiện app mới: {ap}")
            if add_pkgs and is_root() and self.cfg.get("auto_unthrottle_packages", True):
                unth_cnt = self.adapter.unthrottle_packages(add_pkgs)
                if unth_cnt > 0:
                    self.emit("INFO", f"Unthrottle nền Android: áp dụng cho {unth_cnt} gói mới")

        pkg_list = sorted(self.tabs.keys())
        cpu_pct, tool_ram_pct, sys_ram_pct, avail_ram_mb = self.adapter.read_mem_stats()
        self.last_cpu_pct = cpu_pct
        self.last_tool_ram_pct = tool_ram_pct
        self.last_sys_ram_pct = sys_ram_pct
        self.last_avail_ram_mb = avail_ram_mb

        ram_kill_pct = self._cfg_num("ram_kill_threshold", 96.0)
        ram_pause_pct = self._cfg_num("ram_pause_threshold", 90.0)
        min_free_mb = self._cfg_num("min_free_ram_mb", 450.0)
        if (sys_ram_pct >= ram_kill_pct or avail_ram_mb < min_free_mb * 0.6) and (now_m - self.last_cache_drop_mono) > 35.0:
            self.adapter.relieve_memory()
            self.last_cache_drop_mono = now_m
            self.emit("WARN", f"RAM thấp (trống {avail_ram_mb:.0f}MB, {sys_ram_pct:.1f}%) -> xả page cache an toàn")
            self._notify(
                "sys:lowram",
                "Cảnh báo RAM máy thấp",
                f"RAM trống còn `{avail_ram_mb:.0f} MB` (`{sys_ram_pct:.1f}%` đang dùng). Đã kéo giãn stagger & xả cache an toàn.",
                color=0xF59E0B,
                cooldown=300.0,
            )

        # If global circuit breaker is OPEN -> only keep 1 periodic probe (rate-limited)
        probe_sec = max(5.0, self._cfg_num("circuit_breaker_probe_sec", 20.0))
        if self.breaker.paused_global:
            if (now_m - self.breaker.last_probe_mono) >= probe_sec:
                self.breaker.last_probe_mono = now_m
                if self.adapter.probe_network(timeout=3.0, check_http_529=self.breaker.is_529_outage):
                    self._exit_global_pause(now_m)
            self._maybe_write_heartbeat(now_m, now_w)
            self.next_sleep_sec = max(2.0, min(probe_sec, self._cfg_num("idle_loop_interval_sec", 8.0)))
            return self.next_sleep_sec

        # TIER 1: Cheap O(tabs) PID liveness check (skip full /proc scan for stopped inactive tabs)
        tracked_pids = {p: self.tabs[p].pid for p in pkg_list}
        inactive_pkgs = {
            p for p in pkg_list
            if self.tabs[p].pid == 0
            and self.tabs[p].state in (
                TabState.PAUSED_MANUAL,
                TabState.QUARANTINED,
                TabState.BACKOFF,
                TabState.QUEUED_REJOIN,
            )
        }
        force_init_scan = self._need_initial_scan and any(
            self.tabs[p].state == TabState.QUEUED_REJOIN and self.tabs[p].pid == 0 for p in pkg_list
        )
        self._need_initial_scan = False
        live_pids = self.adapter.get_running_pids_fast(
            tracked_pids,
            pkg_list,
            force_full_scan=force_init_scan,
            inactive_pkgs=inactive_pkgs,
        )
        self.adapter.shield_pids_once(live_pids)

        # Read bridge heartbeats ONLY if at least 1 tab has a live PID
        hb_uid: dict[str, dict[str, object]] = {}
        hb_user: dict[str, dict[str, object]] = {}
        farm_uid: dict[str, dict[str, object]] = {}
        farm_user: dict[str, dict[str, object]] = {}
        farm_enabled = bool(self.cfg.get("farm_heartbeat_enabled", False))
        farm_fname = str(self.cfg.get("farm_heartbeat_filename", "farm_heartbeat.json")) if farm_enabled else ""
        if live_pids:
            live_uid_list = [str(self.pkg_map.get(p, {}).get("user_id", "") or "").strip() for p in live_pids]
            known_uids = live_uid_list if (live_uid_list and all(live_uid_list)) else None
            hb_uid, hb_user, farm_uid, farm_user = self.adapter.read_heartbeats(
                pkg_list,
                extra_filename=farm_fname,
                known_uids=known_uids,
            )

        # Gather params once per tick
        grace_sec = max(30.0, self._cfg_num("post_launch_grace_period", self._cfg_num("boot_grace_sec", 130.0)))
        loading_timeout = max(grace_sec, self._cfg_num("loading_timeout_sec", self._cfg_num("check_ui_time", 180.0)))
        teleport_timeout = max(20.0, self._cfg_num("teleport_timeout_sec", 75.0))
        hb_timeout = max(30.0, self._cfg_num("heartbeat_timeout_sec", 105.0))
        farm_timeout = max(30.0, self._cfg_num("farm_heartbeat_timeout_sec", 150.0))
        stable_reset_sec = max(60.0, self._cfg_num("stable_uptime_reset_seconds", 420.0))
        deeplink_retry_sec = max(10.0, self._cfg_num("deeplink_retry_after_sec", 45.0))
        attach_deeplink_sec = max(3.0, self._cfg_num("attach_deeplink_retry_sec", 10.0))
        not_in_game_timeout = max(deeplink_retry_sec + 10.0, self._cfg_num("not_in_game_timeout_sec", 115.0))
        freeze_dgt_timeout = max(30.0, self._cfg_num("freeze_dgt_timeout_sec", 120.0))
        proc_freeze_timeout = max(30.0, self._cfg_num("proc_freeze_timeout_sec", 90.0))
        ram_rotate_free = self._cfg_num("ram_rotate_free_mb", 550.0)
        http_cache_max_mb = max(0, int(self._cfg_num("http_cache_max_mb", 180)))
        gems_stall_timeout_min = max(0.0, self._cfg_num("gems_stall_timeout_min", 0.0))
        gems_stall_action = str(self.cfg.get("gems_stall_action", "rejoin") or "rejoin").strip().lower()
        ps99_universe = int(self._cfg_num("ps99_universe_id", PS99_UNIVERSE_ID))
        log_tail_on = bool(self.cfg.get("enable_native_log_tail", True))
        dumpsys_on = bool(self.cfg.get("enable_dumpsys_verify", True))
        blocked_set = {str(x) for x in (self.cfg.get("blocked_accounts") or [])}  # type: ignore[union-attr]
        need_dumpsys_pkgs: list[str] = []
        not_in_game_candidates: list[str] = []
        deeplink_candidates: list[str] = []
        bridge_not_in_game_pkgs: set[str] = set()
        ejected_home_pkgs: set[str] = set()
        no_hb_alive_candidates: list[str] = []

        for p in pkg_list:
            tab = self.tabs[p]
            info = self.pkg_map.get(p, {})
            if tab.state in (TabState.PAUSED_MANUAL, TabState.QUARANTINED):
                tab.pid = live_pids.get(p, 0)
                continue

            uname = str(info.get("username", "Unknown"))
            uid = str(info.get("user_id", ""))
            if self.cfg.get("auto_block") and (uname in blocked_set or uid in blocked_set or p in blocked_set):
                self._set_state(tab, TabState.QUARANTINED, "Bị chặn (auto_block)")
                continue

            pid = live_pids.get(p, 0)
            # --- TIER 1 SHORT-CIRCUIT: Dead PID -> handle crash immediately, skip Tiers 2-4 ---
            if pid <= 0:
                if tab.state in (
                    TabState.HEALTHY,
                    TabState.LOADING,
                    TabState.TRANSITIONING,
                    TabState.SUSPECTED_ERROR,
                    TabState.LAUNCHING,
                ) or tab.pid > 0:
                    # Process disappeared (crash / OOM kill) - local event, NEVER trip network CircuitBreaker
                    tab.crash_mono.append(now_m)
                    recent_crashes = sum(1 for t in tab.crash_mono if (now_m - t) < 240.0)
                    self._count_error("CRASH")
                    tab.last_error_code = "OOM/CRASH"
                    self._mark_session_cleared(tab, now_m, now_w)
                    tab.retry_count += 1
                    if self.cfg.get("auto_clean_logs_crashpad", True):
                        self.adapter.cleanup_package_junk(p, http_cache_max_mb=http_cache_max_mb)
                    if self.cfg.get("auto_clear_cache_on_crash", True) and recent_crashes >= 2:
                        self.adapter.clear_transient_cache(p)
                    max_fail = max(2, int(self._cfg_num("max_consecutive_failures", 6)))
                    if tab.retry_count >= max_fail:
                        self._set_state(tab, TabState.QUARANTINED, f"Crash lặp x{tab.retry_count}")
                        self.emit("ERR", f"{p}: CÁCH LY do crash/OOM liên tiếp x{tab.retry_count}")
                        self._notify(
                            f"crashquar:{p}",
                            "Tab crash liên tiếp - đã cách ly",
                            f"Gói `{p}` crash/OOM {tab.retry_count} lần liên tiếp.",
                            color=0xEF4444,
                            cooldown=300.0,
                        )
                    elif tab.retry_count <= 1:
                        cd = max(5.0, self._cfg_num("crash_cooldown_sec", 18.0))
                        self._queue_tab(tab, now_m, priority=0, reason=f"Crash/OOM (chờ {int(cd)}s)", delay_sec=cd)
                        self.emit("ERR", f"{p}: crash/OOM -> xếp ưu tiên cao (nghỉ {int(cd)}s)")
                    else:
                        delay = compute_backoff(
                            tab.retry_count,
                            self._cfg_num("base_backoff_sec", 20.0),
                            self._cfg_num("max_backoff_sec", 600.0),
                            self._cfg_num("backoff_jitter_ratio", 0.2),
                            rng=self._rng,
                        )
                        self._queue_tab(tab, now_m, priority=1, reason=f"Crash x{tab.retry_count} ({int(delay)}s)", delay_sec=delay)
                        self.emit("ERR", f"{p}: crash/OOM x{tab.retry_count} -> backoff {int(delay)}s")
                    if self.hwid_worker is not None:
                        self.hwid_worker.request_reset(f"Crash recovery: {p}")
                elif tab.state == TabState.BACKOFF and now_m >= tab.backoff_until_mono:
                    tab.backoff_until_mono = 0.0
                    self._set_state(tab, TabState.QUEUED_REJOIN, "Hết cooldown -> chờ mở")
                continue

            # Process is alive
            if tab.pid == 0:
                # Attached to an already-running process
                tab.pid = pid
                if tab.launched_mono <= 0:
                    tab.launched_mono = now_m
                    tab.launched_wall = now_w
                    tab.last_force_kill_mono = now_m
                if tab.state in (TabState.QUEUED_REJOIN, TabState.BACKOFF, TabState.LAUNCHING):
                    self._set_state(tab, TabState.LOADING, "Đang tải game")
            else:
                tab.pid = pid

            # Scheduled preventive restart
            if self.force_kill_min > 0 and (now_m - tab.last_force_kill_mono) >= (self.force_kill_min * 60.0):
                self.adapter.force_stop_and_verify(p, old_pid=pid, timeout=5.0)
                self._mark_session_cleared(tab, now_m, now_w)
                cd = max(5.0, self._cfg_num("crash_cooldown_sec", 18.0))
                self._queue_tab(tab, now_m, priority=2, reason=f"Restart định kỳ ({int(cd)}s)", delay_sec=cd)
                self.emit("INFO", f"{p}: restart định kỳ {self.force_kill_min}p")
                continue

            uptime = now_m - tab.launched_mono

            # --- LAYER 3 FREEZE CHECK (OS /proc RSS + CPU ticks, O(tabs), 25s throttled steady-state) ---
            if (
                tab.last_metrics_read_mono <= 0.0
                or (now_m - tab.last_metrics_read_mono) >= 25.0
                or tab.strikes > 0
                or avail_ram_mb < ram_rotate_free
            ):
                rss_mb, proc_ticks = self.adapter.read_pid_metrics(pid)
                tab.last_metrics_read_mono = now_m
                tab.rss_mb = rss_mb
                if proc_ticks >= 0:
                    if tab.last_proc_ticks < 0 or proc_ticks != tab.last_proc_ticks:
                        tab.last_proc_ticks = proc_ticks
                        tab.last_proc_tick_change_mono = now_m
                    elif (
                        uptime >= 30.0
                        and tab.last_proc_tick_change_mono > 0
                        and (now_m - tab.last_proc_tick_change_mono) > proc_freeze_timeout
                    ):
                        if self._register_strike(tab, now_m, f"Treo tiến trình >{int(proc_freeze_timeout)}s"):
                            self._kill_and_schedule(
                                tab,
                                now_m,
                                ErrorPolicy("FREEZE_PROC", "LOCAL", "QUEUE", "Treo/đóng băng app"),
                                source="proc_freeze",
                            )
                        continue

            # --- TIER 2: Stat-cached Bridge Heartbeat (+ optional Companion Farm Heartbeat) ---
            hb = hb_uid.get(uid) if uid else None
            if hb is None and uname != "Unknown":
                hb = hb_user.get(uname.lower())
            if hb is not None:
                if hb.get("username"):
                    uname = str(hb["username"])
                    info["username"] = uname
                if hb.get("user_id"):
                    uid = str(hb["user_id"])
                    info["user_id"] = uid
                try:
                    hb_ts = int(hb.get("ts", 0))
                except (TypeError, ValueError):
                    hb_ts = 0
                hb_floor = tab.min_session_hb_ts if tab.min_session_hb_ts > 0 else int(tab.launched_wall - 3)
                is_session_hb = hb_ts >= hb_floor
                if is_session_hb:
                    if hb_ts > tab.last_hb_ts:
                        tab.last_hb_ts = hb_ts
                        tab.last_hb_observed_mono = now_m
                        tab.session_hb_seen = True
                        tab.no_hb_warned = False
                    tab.bridge_headless_done = bool(hb.get("headless"))
                    for _hb_key, _tab_attr in (
                        ("huge_count", "huge_count"),
                        ("titanic_count", "titanic_count"),
                        ("gems", "gems"),
                    ):
                        _raw_v = hb.get(_hb_key)
                        if _raw_v is None or isinstance(_raw_v, bool):
                            continue
                        if isinstance(_raw_v, float) and (not math.isfinite(_raw_v) or not _raw_v.is_integer()):
                            continue
                        try:
                            _int_v = int(_raw_v)
                        except (TypeError, ValueError):
                            continue
                        if _int_v >= 0:
                            if getattr(tab, _tab_attr) != _int_v:
                                setattr(tab, _tab_attr, _int_v)
                                self.dirty = True
                            if _tab_attr == "gems":
                                self._gems_latest[p] = _int_v
                                if p not in self._gems_baseline:
                                    self._gems_baseline[p] = (_int_v, now_m)
                    # Parse DistributedGameTime (dgt) for Layer 2 silent-freeze detection
                    hb_dgt = -1
                    _raw_dgt = hb.get("dgt")
                    if (
                        _raw_dgt is not None
                        and not isinstance(_raw_dgt, bool)
                        and not (isinstance(_raw_dgt, float) and not math.isfinite(_raw_dgt))
                    ):
                        try:
                            hb_dgt = int(_raw_dgt)
                        except (TypeError, ValueError):
                            hb_dgt = -1
                    # Check explicit error from bridge immediately
                    if hb.get("error_prompt") or hb.get("error_code"):
                        ecode = str(hb.get("error_code") or "")
                        emsg = str(hb.get("error_message") or "")
                        policy = classify_roblox_error(ecode, emsg)
                        # Require 2 confirmations for ambiguous PROMPT without code; immediate for known codes
                        if (
                            ecode in ("", "PROMPT")
                            and policy.category != "AUTH"
                            and not self._register_strike(tab, now_m, "Hộp thoại lỗi", debounce_override=3.0)
                        ):
                            continue
                        self._kill_and_schedule(tab, now_m, policy, source="bridge")
                        continue

                    # Check Universe-Aware PS99 sub-place transitions (never cut initial boot grace!)
                    hb_place = str(hb.get("place_id") or "").strip()
                    hb_loaded = bool(hb.get("world_ready") or hb.get("game_loaded"))
                    hb_not_in_game = (hb_place in ("", "0")) and not hb_loaded
                    if not hb_not_in_game:
                        tab.log_joined_game = True
                    try:
                        hb_uni = int(hb.get("game_id") or 0)
                    except (TypeError, ValueError):
                        hb_uni = 0
                    tp_state = str(hb.get("teleport_state") or "")
                    if hb_uni > 0:
                        tab.last_universe_id = hb_uni
                    place_changed = bool(hb_place and hb_place != "0" and tab.last_place_id and hb_place != tab.last_place_id)
                    same_universe = (hb_uni == ps99_universe) or (tab.last_universe_id == ps99_universe)
                    is_subplace_transition = (tp_state in ("Started", "InProgress")) or (
                        tab.session_world_ready and place_changed and same_universe and not hb.get("world_ready")
                    )
                    if is_subplace_transition:
                        if tab.state != TabState.TRANSITIONING:
                            tab.transition_started_mono = now_m
                            tab.strikes = 0
                            tab.healthy_since_mono = 0.0
                            self._set_state(tab, TabState.TRANSITIONING, f"Đổi map PS99 ({hb_place or '...'})")
                            self.emit("INFO", f"{p}: đang chuyển sub-place PS99 ({tab.last_place_id} -> {hb_place})")
                        if hb_place and hb_place != "0":
                            tab.last_place_id = hb_place
                        # Stay in TRANSITIONING unless teleport_timeout_sec is exceeded
                        if (now_m - tab.transition_started_mono) <= teleport_timeout:
                            continue
                        self._kill_and_schedule(tab, now_m, classify_roblox_error("773", "teleport timeout"), source="teleport_timeout")
                        continue
                    if hb_place and hb_place != "0":
                        tab.last_place_id = hb_place

                    if hb_not_in_game:
                        # Bridge reports empty/0 place_id & not loaded -> fall through to Tier 3 & not-in-game check
                        bridge_not_in_game_pkgs.add(p)
                    else:
                        hb_age = now_m - tab.last_hb_observed_mono if tab.last_hb_observed_mono > 0 else 1e9
                        if hb_age <= hb_timeout:
                            if hb_loaded:
                                # Optional companion farm heartbeat check (prefer farm_ts over alive ts)
                                if farm_enabled:
                                    fhb = farm_uid.get(uid) if uid else None
                                    if fhb is None and uname != "Unknown":
                                        fhb = farm_user.get(uname.lower())
                                    if fhb is not None:
                                        try:
                                            raw_farm_ts = int(fhb.get("farm_ts", 0) or 0)
                                        except (TypeError, ValueError):
                                            raw_farm_ts = 0
                                        try:
                                            raw_alive_ts = int(fhb.get("ts", 0) or 0)
                                        except (TypeError, ValueError):
                                            raw_alive_ts = 0
                                        eff_fts = raw_farm_ts if raw_farm_ts > 0 else raw_alive_ts
                                        farm_floor = tab.min_session_farm_ts if tab.min_session_farm_ts > 0 else int(tab.launched_wall - 3)
                                        if eff_fts >= farm_floor and eff_fts > tab.last_farm_hb_ts:
                                            tab.last_farm_hb_ts = eff_fts
                                            tab.last_farm_hb_observed_mono = now_m
                                            tab.farm_hb_seen = True
                                    if tab.farm_hb_seen and (now_m - tab.last_farm_hb_observed_mono) > farm_timeout:
                                        if self._register_strike(tab, now_m, f"Farm đứng >{int(farm_timeout)}s"):
                                            self._kill_and_schedule(
                                                tab, now_m,
                                                ErrorPolicy("FARM_FREEZE", "LOCAL", "QUEUE", "Treo script farm"),
                                                source="farm_hb",
                                            )
                                        continue

                                # --- LAYER 2 FREEZE CHECK (DistributedGameTime stuck while HEALTHY) ---
                                was_transitioning = (tab.state == TabState.TRANSITIONING)
                                if was_transitioning or bool(hb.get("gameplay_paused")):
                                    tab.last_dgt_change_mono = now_m
                                    tab.last_asset_progress_mono = now_m
                                    if hb_dgt > 0:
                                        tab.last_dgt = hb_dgt
                                elif tab.session_world_ready and hb_dgt > 0:
                                    if tab.last_dgt <= 0 or hb_dgt != tab.last_dgt:
                                        tab.last_dgt = hb_dgt
                                        tab.last_dgt_change_mono = now_m
                                    elif (
                                        tab.last_dgt_change_mono > 0
                                        and (now_m - tab.last_dgt_change_mono) > freeze_dgt_timeout
                                    ):
                                        if self._register_strike(tab, now_m, f"Đóng băng game >{int(freeze_dgt_timeout)}s"):
                                            self._kill_and_schedule(
                                                tab,
                                                now_m,
                                                ErrorPolicy("FREEZE_DGT", "LOCAL", "QUEUE", "Đóng băng game ngầm"),
                                                source="dgt_freeze",
                                            )
                                        continue
                                elif hb_dgt > 0 and tab.last_dgt <= 0:
                                    tab.last_dgt = hb_dgt
                                    tab.last_dgt_change_mono = now_m

                                # --- ZERO-GEMS STALL GUARD (opt-in: gems_stall_timeout_min > 0) ---
                                if gems_stall_timeout_min > 0.0 and (
                                    tab.gems >= 0 or tab.huge_count >= 0 or tab.titanic_count >= 0
                                ):
                                    cur_sig = (tab.gems, tab.huge_count, tab.titanic_count)
                                    if tab.last_asset_sig != cur_sig or tab.last_asset_progress_mono <= 0.0:
                                        tab.last_asset_sig = cur_sig
                                        tab.last_asset_progress_mono = now_m
                                        tab.stall_alerted = False
                                    elif tab.session_world_ready and (now_m - tab.last_asset_progress_mono) >= (
                                        gems_stall_timeout_min * 60.0
                                    ):
                                        stall_cd = gems_stall_timeout_min * 60.0
                                        if gems_stall_action == "alert":
                                            if not tab.stall_alerted:
                                                tab.stall_alerted = True
                                                self.emit(
                                                    "WARN",
                                                    f"{p}: đứng sản lượng >{int(gems_stall_timeout_min)}p (chỉ cảnh báo)",
                                                )
                                                self._notify(
                                                    f"stall:{p}",
                                                    "Cảnh báo đứng sản lượng PS99",
                                                    f"Gói `{p}` (`{uname}`) không tăng Gems/Huge/TTN quá `{int(gems_stall_timeout_min)}` phút.",
                                                    color=0xF59E0B,
                                                    cooldown=stall_cd,
                                                )
                                        else:
                                            if self._register_strike(tab, now_m, f"Đứng farm >{int(gems_stall_timeout_min)}p"):
                                                self._kill_and_schedule(
                                                    tab,
                                                    now_m,
                                                    ErrorPolicy(
                                                        "GEMS_STALL",
                                                        "LOCAL",
                                                        "QUEUE",
                                                        "Đứng farm (không lên Gems/Pet)",
                                                        alert=True,
                                                        count_failure=False,
                                                    ),
                                                    source="gems_stall",
                                                )
                                                self._notify(
                                                    f"stall:{p}",
                                                    "Đứng sản lượng PS99 - đã rejoin",
                                                    f"Gói `{p}` (`{uname}`) không tăng Gems/Huge/TTN quá `{int(gems_stall_timeout_min)}` phút. Đã xếp hàng rejoin.",
                                                    color=0xF59E0B,
                                                    cooldown=stall_cd,
                                                )
                                            continue

                                # Fully healthy!
                                tab.session_world_ready = True
                                tab.strikes = 0
                                tab.suspected_reason = ""
                                tab.transition_started_mono = 0.0
                                if tab.healthy_since_mono <= 0:
                                    tab.healthy_since_mono = now_m
                                # Reset retry_count ONLY after stable_uptime_reset_seconds of continuous HEALTHY
                                if tab.retry_count > 0 and (now_m - tab.healthy_since_mono) >= stable_reset_sec:
                                    tab.retry_count = 0
                                    tab.executor_timeout_retried = False
                                    self.emit("OK", f"{p}: ổn định đủ {int(stable_reset_sec)}s -> reset retry_count=0")
                                self._set_state(tab, TabState.HEALTHY, "Đang farm ổn")
                            else:
                                # Game still loading inside grace/loading timeout
                                if tab.state == TabState.TRANSITIONING and (now_m - tab.transition_started_mono) <= teleport_timeout:
                                    continue
                                if uptime <= loading_timeout:
                                    self._set_state(tab, TabState.LOADING, f"Đang tải map ({int(uptime)}s)")
                                elif self._register_strike(tab, now_m, "Kẹt Loading quá hạn"):
                                    self._kill_and_schedule(
                                        tab, now_m,
                                        ErrorPolicy("LOAD_TIMEOUT", "LOCAL", "QUEUE", "Kẹt màn hình Loading"),
                                        source="loading_timeout",
                                    )
                            continue

            # --- TIER 3: Incremental Native Log Tail (only reads new bytes if stat changed) ---
            if log_tail_on:
                min_log_mtime = (
                    max(tab.launched_wall - 1.0, float(tab.min_session_hb_ts))
                    if tab.min_session_hb_ts > 0
                    else (tab.launched_wall - 1.0)
                )
                is_first_attach = tab.rejoin_count == 0 and tab.min_session_hb_ts == 0
                lsig = self.adapter.tail_native_log(
                    p,
                    now_m,
                    min_mtime_wall=min_log_mtime,
                    skip_existing_on_attach=is_first_attach,
                )
                if lsig is not None:
                    if lsig.teleporting or (lsig.place_id and str(lsig.place_id).strip() not in ("", "0")):
                        tab.log_joined_game = True
                    if lsig.ejected_home:
                        ejected_home_pkgs.add(p)
                    if lsig.auth_issue:
                        policy = classify_roblox_error("AUTH", lsig.error_message)
                        self._kill_and_schedule(tab, now_m, policy, source="log_tail")
                        continue
                    if lsig.error_code:
                        policy = classify_roblox_error(lsig.error_code, lsig.error_message)
                        self._kill_and_schedule(tab, now_m, policy, source="log_tail")
                        continue
                    if lsig.teleporting:
                        if lsig.place_id:
                            tab.last_place_id = lsig.place_id
                        # NEVER cut initial boot grace (LOADING -> TRANSITIONING) before session_world_ready
                        if tab.session_world_ready and tab.state != TabState.LOADING:
                            if tab.state != TabState.TRANSITIONING:
                                tab.transition_started_mono = now_m
                                tab.strikes = 0
                                tab.healthy_since_mono = 0.0
                                self._set_state(tab, TabState.TRANSITIONING, f"Đang teleport ({lsig.place_id or '...'})")
                            if (now_m - tab.transition_started_mono) <= teleport_timeout:
                                continue

            # Handle stale/missing heartbeat states
            if tab.state == TabState.TRANSITIONING:
                if (now_m - tab.transition_started_mono) <= teleport_timeout:
                    continue
                self._kill_and_schedule(
                    tab, now_m,
                    classify_roblox_error("773", "teleport timeout"),
                    source="teleport_timeout",
                )
                continue

            if tab.session_hb_seen and p not in bridge_not_in_game_pkgs:
                # --- LAYER 1 FREEZE CHECK (Bridge HB silence > hb_timeout) ---
                hb_age = now_m - tab.last_hb_observed_mono
                if hb_age > hb_timeout:
                    if self._register_strike(tab, now_m, f"Treo HB >{int(hb_timeout)}s"):
                        self._kill_and_schedule(
                            tab, now_m,
                            ErrorPolicy("FREEZE", "LOCAL", "QUEUE", f"Treo ngầm >{int(hb_timeout)}s"),
                            source="hb_freeze",
                        )
                    elif dumpsys_on and tab.strikes >= 2:
                        need_dumpsys_pkgs.append(p)
                continue

            # App running without valid in-game session HB -> queue sequential deeplink retry first
            eff_deeplink_sec = attach_deeplink_sec if tab.rejoin_count == 0 else deeplink_retry_sec
            if uptime >= eff_deeplink_sec and not tab.deeplink_retried and not tab.log_joined_game:
                deeplink_candidates.append(p)
                if self._booting_pkg and self._booting_pkg != p:
                    dl_wait_reason = f"Đợi {short_pkg(self._booting_pkg, 10)} vào game"
                else:
                    dl_wait_reason = "Chờ lượt gửi deeplink"
                self._set_state(tab, TabState.LOADING, dl_wait_reason)
                continue

            if uptime >= not_in_game_timeout:
                not_in_game_candidates.append(p)
                if dumpsys_on and p not in need_dumpsys_pkgs:
                    need_dumpsys_pkgs.append(p)

            if uptime <= max(grace_sec, loading_timeout):
                self._set_state(tab, TabState.LOADING, f"Đang khởi động ({int(uptime)}s)")
            else:
                if dumpsys_on and p not in need_dumpsys_pkgs:
                    need_dumpsys_pkgs.append(p)
                if not tab.log_joined_game or p in bridge_not_in_game_pkgs or p in ejected_home_pkgs:
                    if p not in not_in_game_candidates:
                        not_in_game_candidates.append(p)
                elif not tab.executor_timeout_retried:
                    if self._register_strike(tab, now_m, "Chưa nhận HB"):
                        tab.executor_timeout_retried = True
                        if self.cfg.get("auto_deploy_lua", True):
                            self.adapter.audit_autoexec_cached([p], force_rewrite=True, idle_fps=idle_fps)
                        self._kill_and_schedule(
                            tab, now_m,
                            ErrorPolicy("NO_HB", "LOCAL", "QUEUE", "Executor chưa nạp Lua"),
                            source="no_hb_timeout",
                        )
                else:
                    # Only promote to HEALTHY ("Sống (Không HB)") after Tier 4 confirms not ROBLOX_HOME
                    no_hb_alive_candidates.append(p)

        # --- TIER 4: Expensive batched dumpsys verification (ONLY for suspected / not-in-game tabs) ---
        fg: dict[str, str] = {}
        if dumpsys_on and need_dumpsys_pkgs:
            fg = self.adapter.check_foreground_packages_batch(need_dumpsys_pkgs)

        for p in not_in_game_candidates:
            tab = self.tabs.get(p)
            if not tab or tab.state in (TabState.QUEUED_REJOIN, TabState.BACKOFF, TabState.QUARANTINED, TabState.PAUSED_MANUAL):
                continue
            if fg.get(p) == "ROBLOX_HOME" or p in ejected_home_pkgs or p in bridge_not_in_game_pkgs:
                self._kill_and_schedule(
                    tab,
                    now_m,
                    ErrorPolicy("NOT_IN_GAME", "LOCAL", "QUEUE", "Mở tab nhưng chưa vào game"),
                    source="not_in_game",
                )
            elif not tab.log_joined_game:
                tab_uptime = now_m - tab.launched_mono
                if fg.get(p) == "ROBLOX_IN_GAME" or tab_uptime < grace_sec:
                    continue
                if self._register_strike(tab, now_m, "Mở tab chưa vào game", debounce_override=5.0):
                    self._kill_and_schedule(
                        tab,
                        now_m,
                        ErrorPolicy("NOT_IN_GAME", "LOCAL", "QUEUE", "Mở tab nhưng chưa vào game"),
                        source="not_in_game",
                    )

        for p in no_hb_alive_candidates:
            tab = self.tabs.get(p)
            if not tab or tab.state in (TabState.QUEUED_REJOIN, TabState.BACKOFF, TabState.QUARANTINED, TabState.PAUSED_MANUAL):
                continue
            if tab.log_joined_game and fg.get(p) != "ROBLOX_HOME":
                if not tab.no_hb_warned:
                    tab.no_hb_warned = True
                    self.emit("WARN", f"{p}: chạy không có bridge HB (giữ sống, không spam rejoin)")
                self._set_state(tab, TabState.HEALTHY, "Sống (Không HB)")
            else:
                self._kill_and_schedule(
                    tab,
                    now_m,
                    ErrorPolicy("NOT_IN_GAME", "LOCAL", "QUEUE", "Mở tab nhưng chưa vào game"),
                    source="not_in_game",
                )

        if fg:
            for p in need_dumpsys_pkgs:
                tab = self.tabs.get(p)
                if not tab or tab.state in (TabState.QUEUED_REJOIN, TabState.BACKOFF, TabState.QUARANTINED, TabState.PAUSED_MANUAL):
                    continue
                if fg.get(p) == "ROBLOX_HOME":
                    self._kill_and_schedule(
                        tab, now_m,
                        ErrorPolicy("HOME", "LOCAL", "QUEUE", "Văng về màn hình Roblox Home"),
                        source="dumpsys",
                    )

        # Check Global Circuit Breaker after scanning all tabs (strictly rate-limited probes)
        active_cnt = sum(
            1 for t in self.tabs.values() if t.state not in (TabState.PAUSED_MANUAL, TabState.QUARANTINED)
        )
        should_trip, trip_reason = self.breaker.should_trip(
            now_m,
            active_cnt,
            self._cfg_num("circuit_breaker_ratio", 0.5),
            self._cfg_num("circuit_breaker_window_sec", 60.0),
        )
        if should_trip:
            if "529" in trip_reason:
                self._enter_global_pause(now_m, trip_reason, is_529=True)
                self._maybe_write_heartbeat(now_m, now_w)
                self.next_sleep_sec = max(2.0, self._cfg_num("idle_loop_interval_sec", 8.0))
                return self.next_sleep_sec
            if (now_m - self.breaker.last_probe_mono) >= probe_sec:
                self.breaker.last_probe_mono = now_m
                if not self.adapter.probe_network(timeout=3.0, check_http_529=False):
                    self._enter_global_pause(now_m, trip_reason, is_529=False)
                    self._maybe_write_heartbeat(now_m, now_w)
                    self.next_sleep_sec = max(2.0, self._cfg_num("idle_loop_interval_sec", 8.0))
                    return self.next_sleep_sec

        # Release sequential boot gate if ready, then evaluate smart single-tab RAM rotation
        self._refresh_booting_state(now_m)
        self._maybe_rotate_heaviest_ram_tab(now_m, now_w, avail_ram_mb)

        # Process sequential deeplink queue (at most 1 tab/turn); skip launch queue in same tick if dispatched
        deeplink_sent = self._process_deeplink_queue(now_m, now_w, deeplink_candidates)

        # Process Staggered / Sequential Rejoin Queue
        if not deeplink_sent:
            self._process_launch_queue(now_m, now_w, ram_pause_pct, min_free_mb)

        # Periodic daemon heartbeat & optional Discord summary
        self._maybe_write_heartbeat(now_m, now_w)
        self._maybe_send_periodic_report(now_m)

        # Adaptive sleep: slower when every tab is HEALTHY/PAUSED, faster during transitions/loads
        any_busy = any(
            t.state in (TabState.LOADING, TabState.TRANSITIONING, TabState.SUSPECTED_ERROR, TabState.QUEUED_REJOIN, TabState.LAUNCHING)
            for t in self.tabs.values()
        )
        idle_s = max(3.0, self._cfg_num("idle_loop_interval_sec", 8.0))
        active_s = max(1.0, self._cfg_num("active_loop_interval_sec", 3.0))
        self.next_sleep_sec = active_s if any_busy else idle_s
        return self.next_sleep_sec

    def _refresh_booting_state(self, now_m: float) -> bool:
        """Evaluates sequential boot barrier. Returns True while waiting for _booting_pkg."""
        if not self._booting_pkg:
            return False
        seq_wait = bool(self.cfg.get("sequential_boot_wait_ready", True))
        bt = self.tabs.get(self._booting_pkg)
        if not seq_wait:
            if bt is None or bt.state not in (TabState.LAUNCHING, TabState.LOADING):
                self._booting_pkg = ""
            return False
        if bt is None or bt.state in (
            TabState.QUEUED_REJOIN,
            TabState.BACKOFF,
            TabState.QUARANTINED,
            TabState.PAUSED_MANUAL,
            TabState.PAUSED_GLOBAL,
        ):
            self._booting_pkg = ""
            return False
        post_ready_settle = max(0.0, self._cfg_num("post_ready_settle_sec", 15.0))
        seq_max_wait = max(30.0, self._cfg_num("sequential_boot_max_wait_sec", 160.0))
        auto_lua = bool(self.cfg.get("auto_deploy_lua", True))
        healthy_elapsed = (now_m - bt.healthy_since_mono) if bt.healthy_since_mono > 0 else 0.0
        headless_ok = (not auto_lua) or bt.bridge_headless_done or (healthy_elapsed >= 25.0)
        if (
            bt.state == TabState.HEALTHY
            and bt.session_world_ready
            and healthy_elapsed >= post_ready_settle
            and headless_ok
        ):
            self._booting_pkg = ""
            return False
        if bt.launched_mono > 0 and (now_m - bt.launched_mono) >= seq_max_wait:
            self._booting_pkg = ""
            return False
        return True

    def _process_deeplink_queue(self, now_m: float, now_w: float, candidates: list[str]) -> bool:
        """Dispatches resend_deeplink to at most 1 tab per turn while honoring sequential boot & stagger."""
        if not candidates or self.breaker.paused_global or self.global_paused_manual:
            return False
        valid: list[str] = []
        for pkg in candidates:
            tab = self.tabs.get(pkg)
            if (
                tab is not None
                and tab.pid > 0
                and not tab.deeplink_retried
                and tab.state
                not in (
                    TabState.QUEUED_REJOIN,
                    TabState.BACKOFF,
                    TabState.QUARANTINED,
                    TabState.PAUSED_MANUAL,
                    TabState.PAUSED_GLOBAL,
                )
            ):
                valid.append(pkg)
        if not valid:
            return False

        ordered = sorted(
            valid,
            key=lambda pkg: (
                0 if (self._booting_pkg and pkg == self._booting_pkg) else 1,
                self.tabs[pkg].launched_mono,
                pkg,
            ),
        )
        target_pkg = ordered[0]
        seq_wait = bool(self.cfg.get("sequential_boot_wait_ready", True))
        base_stagger = max(1.0, self._cfg_num("launch_stagger_seconds", 35.0))
        is_current_booting = bool(self._booting_pkg and target_pkg == self._booting_pkg)

        if self._booting_pkg and not is_current_booting and seq_wait:
            wait_reason = f"Đợi {short_pkg(self._booting_pkg, 10)} vào game"
            for pkg in ordered:
                self._set_state(self.tabs[pkg], TabState.LOADING, wait_reason)
            return False

        if not is_current_booting and now_m < self.next_launch_allowed_mono:
            for pkg in ordered:
                self._set_state(self.tabs[pkg], TabState.LOADING, "Chờ lượt gửi deeplink")
            return False

        tab = self.tabs[target_pkg]
        info = self.pkg_map.get(target_pkg, {})
        uri = str(info.get("launch_uri", f"roblox://placeId={PS99_PLACE_ID}"))
        self.adapter.resend_deeplink(target_pkg, uri)
        tab.deeplink_retried = True
        if not is_current_booting:
            tab.launched_mono = now_m
            tab.launched_wall = now_w
            self._booting_pkg = target_pkg
            self.next_launch_allowed_mono = now_m + base_stagger
            wait_reason = f"Đợi {short_pkg(target_pkg, 10)} vào game"
            for other_pkg in ordered[1:]:
                self._set_state(self.tabs[other_pkg], TabState.LOADING, wait_reason)
        self.emit("INFO", f"{target_pkg}: chưa vào game -> gửi lại deeplink")
        self._set_state(tab, TabState.LOADING, "Đã gửi lại deeplink - chờ vào game")
        return True

    def _maybe_rotate_heaviest_ram_tab(self, now_m: float, now_w: float, avail_ram_mb: float) -> None:
        if self.breaker.paused_global or self.global_paused_manual:
            self._low_ram_since_mono = 0.0
            self._soft_trim_pending_since_mono = 0.0
            return
        if not bool(self.cfg.get("ram_rotate_enabled", True)):
            self._low_ram_since_mono = 0.0
            self._soft_trim_pending_since_mono = 0.0
            return
        if self._booting_pkg or any(
            t.state in (TabState.LAUNCHING, TabState.LOADING, TabState.TRANSITIONING)
            for t in self.tabs.values()
        ):
            self._low_ram_since_mono = 0.0
            self._soft_trim_pending_since_mono = 0.0
            return
        ram_rotate_free = self._cfg_num("ram_rotate_free_mb", 550.0)
        ram_rotate_sustain = max(0.0, self._cfg_num("ram_rotate_sustain_sec", 30.0))
        if avail_ram_mb < ram_rotate_free:
            if self._low_ram_since_mono <= 0.0:
                self._low_ram_since_mono = now_m
            free_ram_trigger = (now_m - self._low_ram_since_mono) >= ram_rotate_sustain
        else:
            self._low_ram_since_mono = 0.0
            self._soft_trim_pending_since_mono = 0.0
            free_ram_trigger = False

        ram_rotate_cd = max(10.0, self._cfg_num("ram_rotate_cooldown_sec", 600.0))
        if (now_m - self.last_ram_rotate_mono) < ram_rotate_cd:
            return
        ram_tab_max_rss = max(0.0, self._cfg_num("ram_tab_max_rss_mb", 0.0))
        ram_min_uptime = max(0.0, self._cfg_num("ram_rotate_min_uptime_sec", 900.0))
        eligible = [
            t for t in self.tabs.values()
            if t.state == TabState.HEALTHY
            and t.pid > 0
            and t.rss_mb > 0
            and t.launched_mono > 0
            and (now_m - t.launched_mono) >= ram_min_uptime
        ]
        if not eligible:
            return
        heaviest = max(eligible, key=lambda t: (t.rss_mb, now_m - t.launched_mono))
        rss_trigger = (ram_tab_max_rss > 0.0) and (heaviest.rss_mb >= ram_tab_max_rss)
        if free_ram_trigger and not rss_trigger and bool(self.cfg.get("ram_soft_trim_enabled", True)):
            trim_wait = max(5.0, self._cfg_num("ram_soft_trim_wait_sec", 20.0))
            trim_cd = max(10.0, self._cfg_num("ram_soft_trim_cooldown_sec", 180.0))
            if self._soft_trim_pending_since_mono <= 0.0:
                if (now_m - self._soft_trim_done_mono) >= trim_cd:
                    trimmed = self.adapter.soft_trim_memory([t.pkg for t in eligible])
                    self._soft_trim_done_mono = now_m
                    self._soft_trim_pending_since_mono = now_m
                    self.emit(
                        "INFO",
                        f"RAM thấp ({avail_ram_mb:.0f}MB) -> xả RAM mềm {trimmed or len(eligible)} tab trước khi xoay vòng",
                    )
                    return
            elif (now_m - self._soft_trim_pending_since_mono) < trim_wait:
                return
        if free_ram_trigger or rss_trigger:
            rss_val = heaviest.rss_mb
            self.adapter.force_stop_and_verify(heaviest.pkg, old_pid=heaviest.pid, timeout=5.0)
            self.adapter.clear_transient_cache(heaviest.pkg)
            self._mark_session_cleared(heaviest, now_m, now_w)
            cd = max(5.0, self._cfg_num("crash_cooldown_sec", 18.0))
            self._queue_tab(heaviest, now_m, priority=2, reason=f"Xả RAM ({rss_val:.0f}MB)", delay_sec=cd)
            self.last_ram_rotate_mono = now_m
            self._low_ram_since_mono = 0.0
            self._soft_trim_pending_since_mono = 0.0
            self.emit("INFO", f"{heaviest.pkg}: xoay vòng xả RAM ({rss_val:.0f}MB, RAM trống {avail_ram_mb:.0f}MB)")
            self._notify(
                f"ramrot:{heaviest.pkg}",
                "Xoay vòng xả RAM",
                f"Khởi động lại tab nặng nhất `{heaviest.pkg}` (`{rss_val:.0f} MB`), RAM máy còn trống `{avail_ram_mb:.0f} MB`.",
                color=0x38BDF8,
                cooldown=ram_rotate_cd,
            )

    def _process_launch_queue(self, now_m: float, now_w: float, ram_pause_pct: float, min_free_mb: float) -> None:
        if self.breaker.paused_global or self.global_paused_manual:
            return
        max_concurrent = max(1, int(self._cfg_num("max_concurrent_launches", 1)))
        base_stagger = max(1.0, self._cfg_num("launch_stagger_seconds", 35.0))
        ram_mult = max(1.0, self._cfg_num("ram_stagger_multiplier", 1.8))
        seq_wait_ready = bool(self.cfg.get("sequential_boot_wait_ready", True))

        # Promote expired BACKOFF tabs back to QUEUED_REJOIN
        for tab in self.tabs.values():
            if tab.state == TabState.BACKOFF and tab.backoff_until_mono > 0 and now_m >= tab.backoff_until_mono:
                tab.backoff_until_mono = 0.0
                self._set_state(tab, TabState.QUEUED_REJOIN, "Hết cooldown -> chờ mở")

        # Sequential boot barrier: wait for current booting tab to reach world_ready + settle
        if self._refresh_booting_state(now_m):
            wait_reason = f"Đợi {short_pkg(self._booting_pkg, 10)} vào game"
            for tab in self.tabs.values():
                if tab.state == TabState.QUEUED_REJOIN:
                    self._set_state(tab, TabState.QUEUED_REJOIN, wait_reason)
            return

        if now_m < self.next_launch_allowed_mono:
            return

        # Enforce RAM safety threshold before launching
        low_ram = (self.last_sys_ram_pct >= ram_pause_pct) or (self.last_avail_ram_mb < min_free_mb)
        if low_ram:
            if (now_m - self.last_cache_drop_mono) > 25.0:
                self.adapter.relieve_memory()
                self.last_cache_drop_mono = now_m
            # Stretch stagger when RAM is tight rather than OOM-killing running tabs
            if self.last_avail_ram_mb < min_free_mb * 0.7 or self.last_sys_ram_pct >= min(98.0, ram_pause_pct + 4.0):
                for tab in self.tabs.values():
                    if tab.state == TabState.QUEUED_REJOIN:
                        self._set_state(tab, TabState.QUEUED_REJOIN, f"Chờ RAM ({self.last_avail_ram_mb:.0f}MB)")
                return
            effective_stagger = base_stagger * ram_mult
        else:
            effective_stagger = base_stagger

        currently_launching = sum(1 for t in self.tabs.values() if t.state == TabState.LAUNCHING)
        if currently_launching >= max_concurrent:
            return

        # Eligible queued tabs sorted by (priority ASC, queued_at_mono ASC)
        candidates = [
            t for t in self.tabs.values()
            if t.state == TabState.QUEUED_REJOIN and now_m >= t.backoff_until_mono
        ]
        if not candidates:
            return
        candidates.sort(key=lambda t: (t.queue_priority, t.queued_at_mono, t.pkg))

        for tab in candidates:
            if currently_launching >= max_concurrent:
                break
            if not tab.launch_lock.acquire(blocking=False):
                continue
            try:
                if not self.adapter.is_package_installed(tab.pkg):
                    self.last_sync_mono = 0.0
                    self._set_state(tab, TabState.QUARANTINED, "App đã gỡ")
                    continue
                idle_fps = max(3, min(15, int(self._cfg_num("headless_idle_fps", 5))))
                if self.cfg.get("auto_deploy_lua", True):
                    self.adapter.audit_autoexec_cached([tab.pkg], force_rewrite=False, idle_fps=idle_fps)
                if self.cfg.get("auto_clean_logs_crashpad", True):
                    http_max_mb = max(0, int(self._cfg_num("http_cache_max_mb", 180)))
                    self.adapter.cleanup_package_junk(tab.pkg, http_cache_max_mb=http_max_mb)
                if self.cfg.get("auto_deploy_client_fflags", True):
                    self.adapter.deploy_client_fflags(tab.pkg, idle_fps=idle_fps)

                self._set_state(tab, TabState.LAUNCHING, "Đang mở Roblox...")
                uri = str(self.pkg_map.get(tab.pkg, {}).get("launch_uri", f"roblox://placeId={PS99_PLACE_ID}"))
                ok, new_pid = self.adapter.launch_package(
                    tab.pkg,
                    uri,
                    bypass=self.bypass,
                    change_face_id=bool(self.cfg.get("change_acc_face_id", False)),
                    noka_auth_wait=float(self._cfg_num("noka_auth_wait_sec", 4.0)),
                )
                after_m = self.adapter.monotonic()
                after_w = self.adapter.wall_time()
                self.last_launch_mono = after_m
                self.next_launch_allowed_mono = after_m + effective_stagger

                if ok:
                    tab.min_session_hb_ts = max(
                        tab.min_session_hb_ts,
                        (tab.last_hb_ts + 1) if tab.last_hb_ts > 0 else 0,
                        int(after_w),
                    )
                    tab.min_session_farm_ts = max(
                        tab.min_session_farm_ts,
                        (tab.last_farm_hb_ts + 1) if tab.last_farm_hb_ts > 0 else 0,
                        int(after_w),
                    )
                    tab.pid = new_pid
                    tab.launched_mono = after_m
                    tab.launched_wall = after_w
                    tab.last_force_kill_mono = after_m
                    tab.session_hb_seen = False
                    tab.session_world_ready = False
                    tab.farm_hb_seen = False
                    tab.last_hb_ts = 0
                    tab.last_hb_observed_mono = 0.0
                    tab.last_farm_hb_ts = 0
                    tab.last_farm_hb_observed_mono = 0.0
                    tab.strikes = 0
                    tab.suspected_reason = ""
                    tab.last_asset_sig = (-1, -1, -1)
                    tab.last_asset_progress_mono = 0.0
                    tab.stall_alerted = False
                    tab.bridge_headless_done = False
                    tab.deeplink_retried = False
                    tab.log_joined_game = False
                    tab.last_dgt = -1
                    tab.last_dgt_change_mono = 0.0
                    tab.last_proc_ticks = -1
                    tab.last_proc_tick_change_mono = 0.0
                    tab.last_metrics_read_mono = 0.0
                    tab.rss_mb = 0.0
                    tab.rejoin_count += 1
                    self.total_rejoins += 1
                    self._booting_pkg = tab.pkg
                    self._set_state(tab, TabState.LOADING, "Mở OK - chờ tải map")
                    self.emit("OK", f"{tab.pkg}: mở thành công (lần {tab.rejoin_count}, PID {new_pid or '?'})")
                    if self.hwid_worker is not None:
                        self.hwid_worker.request_reset(f"Rejoin launch: {tab.pkg}")
                    currently_launching += 1
                    if seq_wait_ready:
                        break
                else:
                    tab.retry_count += 1
                    delay = compute_backoff(
                        tab.retry_count,
                        self._cfg_num("base_backoff_sec", 20.0),
                        self._cfg_num("max_backoff_sec", 600.0),
                        self._cfg_num("backoff_jitter_ratio", 0.2),
                        rng=self._rng,
                    )
                    self._queue_tab(tab, after_m, priority=2, reason=f"Mở lỗi (thử {int(delay)}s)", delay_sec=delay)
                    self.emit("WARN", f"{tab.pkg}: mở thất bại x{tab.retry_count} -> thử lại sau {int(delay)}s")
                    break
            finally:
                tab.launch_lock.release()

    def _maybe_write_heartbeat(self, now_m: float, now_w: float) -> None:
        if not self.cfg.get("tool_heartbeat_enabled", True):
            return
        if (now_m - self.last_hb_write_mono) < 30.0:
            return
        self.last_hb_write_mono = now_m
        online = sum(1 for t in self.tabs.values() if t.state == TabState.HEALTHY)
        write_daemon_heartbeat(
            self.heartbeat_path,
            {
                "version": APP_VERSION,
                "ts": int(now_w),
                "ticks": self.total_ticks,
                "online": online,
                "total": len(self.tabs),
                "rejoins": self.total_rejoins,
                "circuit_open": self.breaker.paused_global,
                "avail_ram_mb": round(self.last_avail_ram_mb, 1),
                "tool_cpu_pct": round(self.last_cpu_pct, 2),
            },
        )

    def get_fleet_asset_stats(self, now_m: float | None = None) -> dict[str, object]:
        """Aggregates fleet Gems, Huge/Titanic counts, and Gems/h rate across active & rejoining tabs."""
        now = self.adapter.monotonic() if now_m is None else now_m
        has_gems = any(t.gems >= 0 for t in self.tabs.values())
        total_gems = sum(t.gems for t in self.tabs.values() if t.gems >= 0)
        has_pets = any(t.huge_count >= 0 or t.titanic_count >= 0 for t in self.tabs.values())
        total_huge = sum(t.huge_count for t in self.tabs.values() if t.huge_count >= 0)
        total_titanic = sum(t.titanic_count for t in self.tabs.values() if t.titanic_count >= 0)

        rate_sum = 0.0
        rate_tabs = 0
        for p, (base_gems, base_mono) in self._gems_baseline.items():
            if p not in self.tabs:
                continue
            cur_gems = self.tabs[p].gems
            if cur_gems < 0:
                cur_gems = self._gems_latest.get(p, -1)
            elapsed = now - base_mono
            if cur_gems >= base_gems and elapsed >= 60.0:
                rate_sum += ((cur_gems - base_gems) * 3600.0) / elapsed
                rate_tabs += 1
        gems_per_hour = round(rate_sum) if rate_tabs > 0 else -1
        return {
            "has_gems": has_gems,
            "total_gems": total_gems,
            "has_pets": has_pets,
            "total_huge": total_huge,
            "total_titanic": total_titanic,
            "gems_per_hour": gems_per_hour,
        }

    def _maybe_send_periodic_report(self, now_m: float) -> None:
        if self.notifier is None or not self.notifier.enabled:
            return
        interval = max(300.0, self._cfg_num("discord_report_interval_sec", 3600.0))
        if (now_m - self.last_report_mono) < interval:
            return
        self.last_report_mono = now_m
        online = sum(1 for t in self.tabs.values() if t.state == TabState.HEALTHY)
        quar = sum(1 for t in self.tabs.values() if t.state == TabState.QUARANTINED)
        top_err = ", ".join(f"{k}:{v}" for k, v in self.error_counts.most_common(4)) or "Không có"
        assets = self.get_fleet_asset_stats(now_m)
        desc = (
            f"Online: `{online}/{len(self.tabs)}` • Cách ly: `{quar}`\n"
            f"Tổng rejoin: `{self.total_rejoins}` • RAM trống: `{self.last_avail_ram_mb:.0f} MB`\n"
            f"Top lỗi: `{top_err}`"
        )
        if assets["has_gems"] or assets["has_pets"]:
            gems_disp = fmt_compact_num(int(assets["total_gems"])) if assets["has_gems"] else "-"  # type: ignore[arg-type]
            gph = int(assets["gems_per_hour"])  # type: ignore[arg-type]
            rate_disp = f" (+{fmt_compact_num(gph)}/h)" if (assets["has_gems"] and gph > 0) else ""
            pets_disp = f"{assets['total_huge']}/{assets['total_titanic']}" if assets["has_pets"] else "-"
            desc += f"\nTài sản: Gems {gems_disp}{rate_disp} • Huge/TTN {pets_disp}"
        mtag = get_machine_tag(self.cfg)
        self.notifier.enqueue(
            "periodic:summary",
            f"[{mtag}] Báo cáo định kỳ PS99 Fleet",
            desc,
            color=0x22C55E if quar == 0 else 0xF59E0B,
            cooldown_sec=interval * 0.8,
        )


# ==============================================================================
# DECOUPLED RESPONSIVE DARK-SLATE ANSI TUI (TERMUX 44-COL + WIDE PC)
# ==============================================================================
_BADGE_MAP: dict[TabState, tuple[str, str]] = {
    TabState.HEALTHY: (C_MINT, "● LIVE"),
    TabState.LOADING: (C_SKY, "◐ LOAD"),
    TabState.TRANSITIONING: (C_TEAL, "⇄ MAP"),
    TabState.SUSPECTED_ERROR: (C_AMBER, "▲ WARN"),
    TabState.QUEUED_REJOIN: (C_YELLOW, "◷ QUEUE"),
    TabState.LAUNCHING: (C_CYAN, "▶ OPEN"),
    TabState.BACKOFF: (C_AMBER, "↻ WAIT"),
    TabState.QUARANTINED: (C_ROSE, "✖ QUAR"),
    TabState.PAUSED_GLOBAL: (C_PURPLE, "⏸ NET"),
    TabState.PAUSED_MANUAL: (C_SLATE, "⏸ PAUSE"),
}


def strip_ansi(text: str) -> str:
    return _RE_ANSI.sub("", text)


def _char_width(ch: str) -> int:
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def visible_len(text: str) -> int:
    return sum(_char_width(ch) for ch in strip_ansi(text))


def truncate_visible(text: str, max_cols: int) -> str:
    if max_cols <= 0:
        return ""
    plain = strip_ansi(text)
    if sum(_char_width(ch) for ch in plain) <= max_cols:
        return plain
    if max_cols <= 2:
        return "." * max_cols
    out: list[str] = []
    used = 0
    for ch in plain:
        w = _char_width(ch)
        if used + w > max_cols - 2:
            break
        out.append(ch)
        used += w
    return "".join(out) + ".."


def pad_visible(text: str, width: int) -> str:
    vis = visible_len(text)
    if vis >= width:
        return text
    return text + (" " * (width - vis))


def fmt_duration(seconds: float) -> str:
    s = max(0, int(seconds))
    if s >= 86400:
        return f"{s // 86400}d{(s % 86400) // 3600:02d}h"
    if s >= 3600:
        return f"{s // 3600}h{(s % 3600) // 60:02d}m"
    if s >= 60:
        return f"{s // 60}m{s % 60:02d}s"
    return f"{s}s"


def fmt_compact_num(val: int) -> str:
    try:
        n = int(val)
    except (TypeError, ValueError):
        return "-"
    if n < 0:
        return "-"
    if n >= 1_000_000_000:
        s = f"{n / 1e9:.2f}".rstrip("0").rstrip(".")
        return f"{s}B"
    if n >= 1_000_000:
        return f"{n / 1e6:.1f}M"
    if n >= 1_000:
        return f"{n / 1e3:.1f}K"
    return str(n)


def short_pkg(pkg: str, max_len: int) -> str:
    if len(pkg) <= max_len:
        return pkg
    if max_len <= 6:
        return pkg[:max_len]
    tail_len = max(3, max_len // 2 - 1)
    head_len = max_len - tail_len - 2
    return f"{pkg[:head_len]}..{pkg[-tail_len:]}"


class DashboardTUI:
    """Zero-bloat, decoupled ANSI dashboard with frame dedup & narrow Termux cards."""

    def __init__(self, engine: RejoinEngine, stream=None, refresh_sec: float = 3.0) -> None:
        self.engine = engine
        self.stream = stream if stream is not None else sys.stdout
        self.refresh_sec = max(1.0, float(refresh_sec))
        self.show_help = False
        self.errors_only = False
        self.selected_idx = 0
        self.render_count = 0
        self._last_render_mono = -1e9
        self._last_frame_sig = 0
        self._alt_screen_active = False

    def enter_alt_screen(self) -> None:
        if getattr(self.stream, "isatty", lambda: False)():
            try:
                self.stream.write("\033[?1049h\033[?25l")
                self.stream.flush()
                self._alt_screen_active = True
            except OSError:
                pass

    def leave_alt_screen(self) -> None:
        if self._alt_screen_active:
            try:
                self.stream.write("\033[?25h\033[?1049l")
                self.stream.flush()
            except OSError:
                pass
            self._alt_screen_active = False

    def build_frame(self, cols: int | None = None, now_m: float | None = None) -> str:
        w = max(44, cols if cols is not None else get_term_cols(56))
        now = self.engine.adapter.monotonic() if now_m is None else now_m
        inner = w - 2
        lines: list[str] = []

        def box_top() -> str:
            return f"{C_SLATE}╭{'─' * inner}╮{C_RESET}"

        def box_mid() -> str:
            return f"{C_SLATE}├{'─' * inner}┤{C_RESET}"

        def box_bot() -> str:
            return f"{C_SLATE}╰{'─' * inner}╯{C_RESET}"

        def box_line(content: str) -> str:
            if visible_len(content) > inner:
                content = truncate_visible(content, inner)
            return f"{C_SLATE}│{C_RESET}{pad_visible(content, inner)}{C_SLATE}│{C_RESET}"

        tabs = [self.engine.tabs[p] for p in sorted(self.engine.tabs.keys())]
        online = sum(1 for t in tabs if t.state == TabState.HEALTHY)
        queued = sum(1 for t in tabs if t.state in (TabState.QUEUED_REJOIN, TabState.BACKOFF, TabState.LAUNCHING))
        quar = sum(1 for t in tabs if t.state == TabState.QUARANTINED)
        net_label = f"{C_ROSE}CB-OPEN{C_RESET}" if self.engine.breaker.paused_global else (
            f"{C_SLATE}PAUSED{C_RESET}" if self.engine.global_paused_manual else f"{C_MINT}OK{C_RESET}"
        )
        up_str = fmt_duration(now - self.engine.started_mono)

        # Header KPI block
        lines.append(box_top())
        title = f" {C_BOLD}{C_SKY}XUANTAM v{APP_VERSION}{C_RESET} {C_SLATE}• PS99 • Up {up_str}{C_RESET}"
        if w >= 72:
            title += f" {C_SLATE}• Mạng:{C_RESET} {net_label}"
        lines.append(box_line(title))

        assets = self.engine.get_fleet_asset_stats(now)
        if w < 76:
            kpi1 = (
                f" ON:{C_MINT}{online}/{len(tabs)}{C_RESET}"
                f" Q:{C_YELLOW}{queued}{C_RESET}"
                f" CL:{C_ROSE if quar else C_SLATE}{quar}{C_RESET}"
                f" Mạng:{net_label}"
            )
            kpi2 = (
                f" RAM:{self.engine.last_avail_ram_mb:.0f}M"
                f" Tool:{self.engine.last_cpu_pct:.1f}%/{self.engine.last_tool_ram_pct:.1f}%"
                f" ({int(self.engine.next_sleep_sec)}s)"
            )
            lines.append(box_line(kpi1))
            lines.append(box_line(kpi2))
            if assets["has_gems"] or assets["has_pets"]:
                gph = int(assets["gems_per_hour"])  # type: ignore[arg-type]
                rate_n = f" {C_MINT}(+{fmt_compact_num(gph)}/h){C_RESET}" if (assets["has_gems"] and gph >= 0) else ""
                parts_n: list[str] = []
                if assets["has_gems"]:
                    parts_n.append(
                        f"{C_CYAN}G:{fmt_compact_num(int(assets['total_gems']))}{C_RESET}{rate_n}"  # type: ignore[arg-type]
                    )
                if assets["has_pets"]:
                    t_h = int(assets["total_huge"])  # type: ignore[arg-type]
                    t_t = int(assets["total_titanic"])  # type: ignore[arg-type]
                    pcol = C_AMBER if t_t > 0 else (C_MINT if t_h > 0 else C_SLATE)
                    parts_n.append(f"{pcol}H/T:{t_h}/{t_t}{C_RESET}")
                lines.append(box_line(" " + " ".join(parts_n)))
        else:
            kpi = (
                f" Online: {C_MINT}{online}/{len(tabs)}{C_RESET}"
                f"  Hàng đợi: {C_YELLOW}{queued}{C_RESET}"
                f"  Cách ly: {C_ROSE if quar else C_SLATE}{quar}{C_RESET}"
                f"  Rejoin: {C_WHITE}{self.engine.total_rejoins}{C_RESET}"
                f"  RAM trống: {C_WHITE}{self.engine.last_avail_ram_mb:.0f}MB{C_RESET}"
                f"  Tool: {C_WHITE}{self.engine.last_cpu_pct:.1f}%/{self.engine.last_tool_ram_pct:.1f}%{C_RESET}"
                f"  Nhịp: {C_TEAL}{int(self.engine.next_sleep_sec)}s{C_RESET}"
            )
            lines.append(box_line(kpi))
            if assets["has_gems"] or assets["has_pets"]:
                gph = int(assets["gems_per_hour"])  # type: ignore[arg-type]
                rate_w = f" {C_MINT}(+{fmt_compact_num(gph)}/h){C_RESET}" if (assets["has_gems"] and gph >= 0) else ""
                parts_w: list[str] = []
                if assets["has_gems"]:
                    parts_w.append(
                        f"Gems {C_CYAN}{fmt_compact_num(int(assets['total_gems']))}{C_RESET}{rate_w}"  # type: ignore[arg-type]
                    )
                if assets["has_pets"]:
                    t_h = int(assets["total_huge"])  # type: ignore[arg-type]
                    t_t = int(assets["total_titanic"])  # type: ignore[arg-type]
                    pcol = C_AMBER if t_t > 0 else (C_MINT if t_h > 0 else C_SLATE)
                    parts_w.append(f"Huge/TTN: {pcol}{t_h}/{t_t}{C_RESET}")
                lines.append(box_line(" Tài sản: " + "  ".join(parts_w)))

        lines.append(box_mid())

        if self.selected_idx >= max(1, len(tabs)):
            self.selected_idx = 0

        mask_on = bool(self.engine.cfg.get("mask_usernames", True))
        if w < 76:
            # Responsive 2-line Card layout for narrow Termux phone screens
            for idx, tab in enumerate(tabs):
                color, badge = _BADGE_MAP[tab.state]
                sel = f"{C_CYAN}>{C_RESET}" if idx == self.selected_idx else " "
                info = self.engine.pkg_map.get(tab.pkg, {})
                uname = mask_name(str(info.get("username", "Unknown")), mask_on)
                pkg_s = short_pkg(tab.pkg, max(10, inner - 23))
                up_t = fmt_duration(now - tab.launched_mono) if tab.launched_mono > 0 else "-"
                cd_t = f" {int(tab.backoff_until_mono - now)}s" if tab.backoff_until_mono > now else ""
                l1 = f"{sel}{color}{badge}{C_RESET} {C_CYAN}{pkg_s}{C_RESET} {C_SLATE}{truncate_visible(uname, 10)}{C_RESET}"
                err_s = tab.last_error_code or "-"
                meta_l2 = f"  {C_SLATE}Up:{up_t} R:{tab.rejoin_count} E:{err_s}{cd_t}{C_RESET}"
                asset_parts: list[str] = []
                if tab.gems >= 0:
                    asset_parts.append(f"{C_CYAN}G:{fmt_compact_num(tab.gems)}{C_RESET}")
                if tab.huge_count >= 0 and tab.titanic_count >= 0:
                    pet_col_n = C_AMBER if tab.titanic_count > 0 else (C_MINT if tab.huge_count > 0 else C_SLATE)
                    asset_parts.append(f"{pet_col_n}H/T:{tab.huge_count}/{tab.titanic_count}{C_RESET}")
                asset_seg = (" " + " ".join(asset_parts)) if asset_parts else ""
                rem_l2 = inner - visible_len(meta_l2) - visible_len(asset_seg) - 1
                if rem_l2 >= 4:
                    l2 = f"{meta_l2}{asset_seg} {truncate_visible(tab.reason, rem_l2)}"
                else:
                    l2 = f"{meta_l2}{asset_seg}"
                lines.append(box_line(l1))
                lines.append(box_line(l2))
        else:
            # Clean multi-column desktop table (Gems & Huge/TTN right next to Trạng thái)
            c_gem = 7
            c_pet = 8
            if w < 84:
                c_st = 7
                c_pkg = 9
                c_usr = 7
                c_up = 5
                c_rj = 2
                c_err = 6
            elif w < 94:
                c_st = 7
                c_pkg = min(13, max(10, inner // 7))
                c_usr = 9
                c_up = 6
                c_rj = 3
                c_err = 6
            elif w < 104:
                c_st = 8
                c_pkg = max(13, min(19, inner // 5))
                c_usr = 10
                c_up = 7
                c_rj = 3
                c_err = 7
            else:
                c_st = 9
                c_pkg = max(14, min(20, inner // 5))
                c_usr = 12
                c_up = 7
                c_rj = 4
                c_err = 9
            fixed_cols = 2 + c_st + c_pkg + c_usr + c_up + c_rj + c_err + c_gem + c_pet + 8
            c_rsn = max(10, inner - fixed_cols)
            usr_hdr = "Tài khoản" if c_usr >= 9 else "T.khoản"
            up_hdr = "Uptime" if c_up >= 6 else "Up"
            hdr = (
                f"  {C_PURPLE}{pad_visible('TT', c_st)} "
                f"{pad_visible('Gói', c_pkg)} "
                f"{pad_visible(usr_hdr, c_usr)} "
                f"{pad_visible(up_hdr, c_up)} "
                f"{pad_visible('RJ', c_rj)} "
                f"{pad_visible('Mã lỗi', c_err)} "
                f"{pad_visible('Trạng thái', c_rsn)} "
                f"{pad_visible('Gems', c_gem)} "
                f"{pad_visible('Huge/TTN', c_pet)}{C_RESET}"
            )
            lines.append(box_line(hdr))
            lines.append(box_mid())
            for idx, tab in enumerate(tabs):
                color, badge = _BADGE_MAP[tab.state]
                sel = f"{C_CYAN}>{C_RESET} " if idx == self.selected_idx else "  "
                info = self.engine.pkg_map.get(tab.pkg, {})
                uname = truncate_visible(mask_name(str(info.get("username", "Unknown")), mask_on), c_usr)
                pkg_s = short_pkg(tab.pkg, c_pkg)
                up_t = truncate_visible(
                    fmt_duration(now - tab.launched_mono) if tab.launched_mono > 0 else "-",
                    c_up,
                )
                rj_s = truncate_visible(str(tab.rejoin_count), c_rj)
                cd_t = f" ({int(tab.backoff_until_mono - now)}s)" if tab.backoff_until_mono > now else ""
                rsn_s = truncate_visible(tab.reason + cd_t, c_rsn)
                err_s = truncate_visible(tab.last_error_code or "-", c_err)
                gem_s = truncate_visible(fmt_compact_num(tab.gems), c_gem)
                gem_col = C_CYAN if tab.gems >= 0 else C_SLATE
                if tab.huge_count >= 0 and tab.titanic_count >= 0:
                    pet_s = truncate_visible(f"{tab.huge_count}/{tab.titanic_count}", c_pet)
                    if tab.titanic_count > 0:
                        pet_col = C_AMBER
                    elif tab.huge_count > 0:
                        pet_col = C_MINT
                    else:
                        pet_col = C_SLATE
                else:
                    pet_s = "-"
                    pet_col = C_SLATE
                row = (
                    f"{sel}{color}{pad_visible(badge, c_st)}{C_RESET} "
                    f"{C_CYAN}{pad_visible(pkg_s, c_pkg)}{C_RESET} "
                    f"{C_GREEN}{pad_visible(uname, c_usr)}{C_RESET} "
                    f"{C_WHITE}{pad_visible(up_t, c_up)}{C_RESET} "
                    f"{C_WHITE}{pad_visible(rj_s, c_rj)}{C_RESET} "
                    f"{C_AMBER if tab.last_error_code else C_SLATE}{pad_visible(err_s, c_err)}{C_RESET} "
                    f"{C_WHITE}{pad_visible(rsn_s, c_rsn)}{C_RESET} "
                    f"{gem_col}{pad_visible(gem_s, c_gem)}{C_RESET} "
                    f"{pet_col}{pad_visible(pet_s, c_pet)}{C_RESET}"
                )
                lines.append(box_line(row))

        # Event Feed (fixed 5-7 lines)
        lines.append(box_mid())
        feed_limit = 5 if w < 76 else 7
        filt_tag = "CHỈ LỖI" if self.errors_only else "TẤT CẢ"
        lines.append(box_line(f" {C_BOLD}{C_SKY}Sự kiện gần đây{C_RESET} {C_SLATE}({filt_tag}){C_RESET}"))
        ev_list = list(self.engine.events)
        if self.errors_only:
            ev_list = [e for e in ev_list if e.level in ("WARN", "ERR", "NET")]
        for ev in ev_list[-feed_limit:]:
            ts = time.strftime("%H:%M:%S", time.localtime(ev.wall_ts))
            lv_col = {
                "OK": C_MINT, "WARN": C_AMBER, "ERR": C_ROSE, "NET": C_PURPLE,
            }.get(ev.level, C_SKY)
            ev_txt = f" {C_SLATE}{ts}{C_RESET} {lv_col}{ev.level:<4}{C_RESET} {ev.message}"
            lines.append(box_line(ev_txt))

        # Footer Hotkey Bar / Help
        lines.append(box_mid())
        if self.show_help:
            lines.append(box_line(" [P]Dừng/Tiếp hết [M]Dừng 1 tab [R]Rejoin tab [U]Gỡ cách ly"))
            lines.append(box_line(" [J/K]Chọn tab [L]Lọc lỗi [H]Ẩn HD [Q]Thoát sạch"))
        elif w < 64:
            lines.append(box_line(f" {C_SLATE}[P]Dừng [R]RJ [M]1Tab [U]Gỡ [L]Lỗi [H]HD [Q]Thoát{C_RESET}"))
        else:
            lines.append(box_line(f" {C_SLATE}[P]Tạm dừng [J/K]Chọn [M]Tab [R]Rejoin [U]Gỡ CL [L]Lọc lỗi [H]Trợ giúp [Q]Thoát{C_RESET}"))
        lines.append(box_bot())
        return "\n".join(lines)

    def render(self, force: bool = False, cols: int | None = None) -> bool:
        now_m = self.engine.adapter.monotonic()
        if not force and not self.engine.dirty and (now_m - self._last_render_mono) < self.refresh_sec:
            return False
        if not force and (now_m - self._last_render_mono) < min(1.0, self.refresh_sec * 0.5):
            return False
        frame = self.build_frame(cols=cols, now_m=now_m)
        sig = hash(frame)
        self._last_render_mono = now_m
        self.engine.dirty = False
        if not force and sig == self._last_frame_sig:
            return False
        self._last_frame_sig = sig
        prefix = "\033[H" if self._alt_screen_active else "\033[2J\033[H"
        suffix = "\033[J" if self._alt_screen_active else "\n"
        payload = prefix + frame.replace("\n", "\033[K\n") + suffix
        try:
            self.stream.write(payload)
            self.stream.flush()
        except OSError:
            return False
        self.render_count += 1
        return True

    def handle_key(self, key: str) -> bool:
        """Handles a single hotkey or arrow escape sequence. Returns False if user asked to quit."""
        if key in ("\x1b[A", "\x1bOA"):
            k = "k"
        elif key in ("\x1b[B", "\x1bOB"):
            k = "j"
        else:
            k = (key or "").lower()
        pkgs = sorted(self.engine.tabs.keys())
        sel_pkg = pkgs[self.selected_idx % len(pkgs)] if pkgs else None
        if k == "q":
            return False
        if k == "p":
            self.engine.toggle_pause_all()
        elif k == "j" and pkgs:
            self.selected_idx = (self.selected_idx + 1) % len(pkgs)
            self.engine.dirty = True
        elif k == "k" and pkgs:
            self.selected_idx = (self.selected_idx - 1) % len(pkgs)
            self.engine.dirty = True
        elif k == "m" and sel_pkg:
            self.engine.toggle_pause_tab(sel_pkg)
        elif k == "r" and sel_pkg:
            self.engine.force_rejoin_tab(sel_pkg)
        elif k == "u":
            self.engine.unquarantine_tab(None)
        elif k == "l":
            self.errors_only = not self.errors_only
            self.engine.dirty = True
        elif k == "h":
            self.show_help = not self.show_help
            self.engine.dirty = True
        return True


def _poll_nonblocking_key(timeout_sec: float) -> str:
    """Reads raw bytes via os.read(fd, 16) after select so arrow keys work without buffer drift."""
    if termios is None or tty is None or not getattr(sys.stdin, "isatty", lambda: False)():
        return ""
    try:
        fd = sys.stdin.fileno()
        rlist, _, _ = select.select([fd], [], [], max(0.0, timeout_sec))
        if not rlist:
            return ""
        raw = os.read(fd, 16)
        if not raw:
            return ""
        if raw.startswith((b"\x1b[A", b"\x1bOA")):
            return "k"
        if raw.startswith((b"\x1b[B", b"\x1bOB")):
            return "j"
        return raw[:1].decode("utf-8", errors="ignore")
    except (OSError, ValueError):
        return ""


# ==============================================================================
# AUTO REJOIN RUNNER (WIRED ENGINE + OPTIONAL TUI / HEADLESS)
# ==============================================================================
def run_auto_rejoin(
    cfg: dict[str, object],
    pkg_map: dict[str, dict[str, object]],
    bypass: bool = False,
    headless: bool = False,
    force_kill_min: int | None = None,
) -> None:
    lock_path = os.path.join(BASE_DIR, "engine.lock")
    lock_fd, holder_pid = acquire_engine_lock(lock_path)
    if lock_fd is None and holder_pid >= 0:
        pid_hint = f" (PID {holder_pid})" if holder_pid > 0 else ""
        msg = f"Đã có một tiến trình XUANTAM REJOIN khác đang chạy{pid_hint} ({lock_path}). Từ chối chạy trùng!"
        _LOGGER.warning(msg)
        print(f"{C_RED}[✗] {msg}{C_RESET}")
        if not headless and getattr(sys.stdin, "isatty", lambda: False)():
            input("Nhấn Enter để quay lại...")
        return

    try:
        protect_termux_from_oom()
        nice_val = int(cfg.get("nice_priority", 0) or 0)
        if nice_val != 0:
            try:
                os.nice(max(-5, min(10, nice_val)))
            except OSError:
                pass

        adapter = SystemAdapter()
        pkg_map, rem_init, add_init = adapter.sync_packages_cached(cfg, pkg_map, allow_auto_add=True)
        if not pkg_map:
            adapter.close()
            print(f"{C_RED}[✗] Không tìm thấy gói Roblox nào trên máy!{C_RESET}")
            if not headless and getattr(sys.stdin, "isatty", lambda: False)():
                input("Nhấn Enter để quay lại...")
            return

        try:
            cfg_fkm = max(0, int(cfg.get("force_kill_min", 0) or 0))
        except (TypeError, ValueError):
            cfg_fkm = 0
        if force_kill_min is None:
            if headless or not getattr(sys.stdin, "isatty", lambda: False)():
                force_kill_min = cfg_fkm
            else:
                try:
                    raw_min = input(
                        f"{C_WHITE}Nhập chu kỳ restart phòng ngừa (phút, 0 = tắt) [Enter={cfg_fkm}]: {C_RESET}"
                    ).strip()
                    if raw_min == "":
                        force_kill_min = cfg_fkm
                    elif raw_min.isdigit():
                        force_kill_min = int(raw_min)
                        cfg["force_kill_min"] = force_kill_min
                        atomic_write_json(CONFIG_PATH, cfg)
                    else:
                        force_kill_min = cfg_fkm
                except (EOFError, KeyboardInterrupt, ValueError):
                    force_kill_min = cfg_fkm

        try:
            idle_fps = max(3, min(15, int(cfg.get("headless_idle_fps", 5) or 5)))
        except (TypeError, ValueError):
            idle_fps = 5

        sorted_init_pkgs = sorted(pkg_map.keys())
        if cfg.get("auto_deploy_lua", True):
            adapter.audit_autoexec_cached(sorted_init_pkgs, force_rewrite=True, idle_fps=idle_fps)
        if cfg.get("auto_deploy_client_fflags", True):
            for p in sorted_init_pkgs:
                adapter.deploy_client_fflags(p, idle_fps=idle_fps)

        notifier = DiscordWebhookNotifier(cfg, log_cb=lambda m: _LOGGER.info(m))
        hwid_worker = HwidResetWorker(cfg, log_cb=lambda m: _LOGGER.info(m))
        engine = RejoinEngine(
            cfg=cfg,
            pkg_map=pkg_map,
            adapter=adapter,
            bypass=bypass,
            force_kill_min=force_kill_min,
            notifier=notifier,
            hwid_worker=hwid_worker,
        )
        notifier._log_cb = lambda m: engine.emit("WARN", m)
        hwid_worker._log_cb = lambda m: engine.emit("INFO", m)

        if is_root() and cfg.get("auto_tune_android_os", True):
            tuned = tune_android_os_for_farming(shell=getattr(adapter, "shell", None))
            if tuned:
                engine.emit("INFO", f"OS Auto-Tune: {', '.join(tuned)}")
        if is_root() and cfg.get("auto_unthrottle_packages", True):
            unth_cnt = adapter.unthrottle_packages(sorted_init_pkgs)
            if unth_cnt > 0:
                engine.emit("INFO", f"Unthrottle nền Android: áp dụng cho {unth_cnt} gói Roblox")

        if rem_init:
            engine.emit("INFO", f"Đã gỡ app không còn cài: {', '.join(rem_init)}")
        if add_init:
            engine.emit("INFO", f"Đã thêm app mới: {', '.join(add_init)}")
        if cfg.get("auto_reset_hwid") and clean_discord_token(str(cfg.get("discord_token", ""))):
            hwid_worker.request_reset("Initial Rejoin Start")

        ui_on = (not headless) and bool(cfg.get("ui_enabled", True)) and getattr(sys.stdout, "isatty", lambda: False)()
        tui = DashboardTUI(engine, refresh_sec=float(cfg.get("ui_refresh_seconds", 3.0))) if ui_on else None

        stop_event = threading.Event()

        def _sig_handler(_sig, _frame) -> None:
            stop_event.set()

        old_sigint = signal.signal(signal.SIGINT, _sig_handler)
        old_sigterm = signal.signal(signal.SIGTERM, _sig_handler)

        old_term_attrs = None
        if tui is not None:
            tui.enter_alt_screen()
            if termios is not None and tty is not None and getattr(sys.stdin, "isatty", lambda: False)():
                try:
                    old_term_attrs = termios.tcgetattr(sys.stdin.fileno())
                    tty.setcbreak(sys.stdin.fileno())
                except (OSError, termios.error):
                    old_term_attrs = None
        else:
            _LOGGER.info("Running in headless/quiet mode (UI render disabled = 0%% overhead).")

        try:
            while not stop_event.is_set():
                sleep_sec = engine.step()
                if tui is not None:
                    tui.render()
                    deadline = adapter.monotonic() + sleep_sec
                    while not stop_event.is_set():
                        rem = deadline - adapter.monotonic()
                        if rem <= 0:
                            break
                        ch = _poll_nonblocking_key(min(0.4, rem))
                        if ch:
                            if not tui.handle_key(ch):
                                stop_event.set()
                                break
                            tui.render(force=True)
                            if ch.lower() in ("r", "u", "p", "m"):
                                break
                        elif stop_event.is_set():
                            break
                else:
                    stop_event.wait(timeout=sleep_sec)
        finally:
            if old_term_attrs is not None and termios is not None:
                try:
                    termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_term_attrs)
                except (OSError, termios.error):
                    pass
            if tui is not None:
                tui.leave_alt_screen()
            hwid_worker.stop()
            notifier.stop()
            adapter.close()
            signal.signal(signal.SIGINT, old_sigint)
            signal.signal(signal.SIGTERM, old_sigterm)
            atomic_write_json(PACKAGES_PATH, pkg_map)
            restore_tty_mode()
            print(f"\n{C_YELLOW}[!] Đã dừng XUANTAM REJOIN v{APP_VERSION} an toàn.{C_RESET}")
    finally:
        release_engine_lock(lock_fd)


# ==============================================================================
# MODERNIZED MENU & GROUPED CONFIGURATION (OPTIONS 1–15 PRESERVED)
# ==============================================================================
def print_header(cfg: dict[str, object], cpu_pct: float | None = None, ram_pct: float | None = None) -> None:
    cols = get_term_cols()
    if cols >= 68:
        print(ASCII_BANNER)
    else:
        w_box = max(36, cols - 2)
        title = f"XUANTAM REJOIN v{APP_VERSION}"
        print(f"{C_BOLD}{C_SKY}╭{'─' * w_box}╮{C_RESET}")
        print(f"{C_BOLD}{C_SKY}│{C_CYAN}{title:^{w_box}}{C_SKY}│{C_RESET}")
        print(f"{C_BOLD}{C_SKY}╰{'─' * w_box}╯{C_RESET}")
    def _yn(val: object) -> str:
        return f"{C_MINT}ON{C_RESET}" if val else f"{C_ROSE}OFF{C_RESET}"
    hwid_on = bool(cfg.get("auto_reset_hwid") and clean_discord_token(str(cfg.get("discord_token", ""))))
    wh_on = bool(str(cfg.get("discord_webhook_url", "") or "").strip())
    print(f"{C_SLATE}PS99 Place:{C_WHITE} {cfg.get('default_place_id', PS99_PLACE_ID)}{C_SLATE} | UI:{_yn(cfg.get('ui_enabled', True))} | Webhook:{_yn(wh_on)} | HWID:{_yn(hwid_on)}{C_RESET}")
    print(f"{C_SLATE}ChgAcc:{_yn(cfg.get('change_accounts'))} | FaceID:{_yn(cfg.get('change_acc_face_id'))} | CaptchaLock:{_yn(cfg.get('change_acc_captcha_lock'))} | AutoBlock:{_yn(cfg.get('auto_block'))}{C_RESET}")
    dev_model, dev_aid = get_device_hw_info()
    print(f"{C_DIM}Thiết bị: {C_WHITE}{truncate_visible(dev_model, max(16, cols - 14))}{C_DIM} | ID: {C_WHITE}{dev_aid}{C_RESET}")
    if cpu_pct is not None and ram_pct is not None:
        print(f"{C_DIM}CPU: {C_WHITE}{cpu_pct:.2f}%{C_DIM} | RAM Tool: {C_WHITE}{ram_pct:.1f}%{C_RESET}")


def print_menu(cfg: dict[str, object]) -> None:
    clear_screen()
    print_header(cfg)
    cols = get_term_cols()
    W1 = 4
    W2 = max(36, min(50, cols - W1 - 3))
    top = f"{C_SLATE}╭{'─' * W1}┬{'─' * W2}╮{C_RESET}"
    mid = f"{C_SLATE}├{'─' * W1}┼{'─' * W2}┤{C_RESET}"
    bot = f"{C_SLATE}╰{'─' * W1}┴{'─' * W2}╯{C_RESET}"

    def sec(title: str) -> None:
        print(f"{C_SLATE}│{C_RESET}{'':^{W1}}{C_SLATE}│{C_RESET} {C_DIM}{pad_visible(truncate_visible(title, W2 - 1), W2 - 1)}{C_RESET}{C_SLATE}│{C_RESET}")

    def row(num: int, text: str, color: str = C_MINT) -> None:
        t = pad_visible(truncate_visible(text, W2 - 1), W2 - 1)
        print(f"{C_SLATE}│{C_RESET} {C_PURPLE}{num!s:<{W1 - 1}}{C_RESET}{C_SLATE}│{C_RESET} {color}{t}{C_RESET}{C_SLATE}│{C_RESET}")

    print(f"{C_AMBER}XUANTAM Rejoin v{APP_VERSION} • Menu Điều Khiển{C_RESET}")
    print(top)
    sec("— Auto Rejoin (PS99 Ultra-Low) —")
    row(1, "Start auto rejoin (TUI mới)")
    row(2, "Start auto rejoin with bypass")
    print(mid)
    sec("— Server Setup (QT + VNG) —")
    row(3, "Chọn package & gán link VIP/Place ID")
    row(4, "Danh sách package đã chọn")
    row(5, "Tự động chọn tất cả QT & VNG + link VIP")
    print(mid)
    sec("— Tabs —")
    row(6, "Mở toàn bộ tab Roblox (giãn cách)")
    print(mid)
    sec("— Account / Cookie —")
    row(7, "Đăng nhập bằng cookie")
    row(8, "Đăng xuất Roblox")
    row(9, "Fix cookie đăng nhập (sao chép tab)")
    row(10, "Xuất cookie từ các package")
    print(mid)
    sec("— System —")
    row(11, "Đặt Android ID")
    row(12, "Tải / Cài APK từ GoFile hoặc Download")
    print(mid)
    row(13, "Cấu hình chi tiết (chia nhóm)", C_AMBER)
    row(14, "Thoát", C_ROSE)
    row(15, "Auto Reset HWID (Discord + Token)", C_CYAN)
    print(bot)
    print(f"{C_DIM}{truncate_visible('Mẹo: chạy nền siêu nhẹ bằng tham số --start --headless', cols - 1)}{C_RESET}")


def option_select_packages_and_link(cfg: dict[str, object], pkg_map: dict[str, dict[str, object]]) -> dict[str, dict[str, object]]:
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] Không tìm thấy gói Roblox nào!{C_RESET}")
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
            pkgs[int(tok.strip()) - 1]
            for tok in sel.split(",")
            if tok.strip().isdigit() and 1 <= int(tok.strip()) <= len(pkgs)
        ]
    if not chosen:
        print(f"{C_RED}[✗] Lựa chọn không hợp lệ.{C_RESET}")
        input("Press Enter to return...")
        return pkg_map
    default_pid = str(cfg.get("default_place_id", PS99_PLACE_ID))
    raw_link = input(
        f"{C_WHITE}Nhập VIP Server link hoặc Place ID [Enter = PS99 ({default_pid})]: {C_RESET}"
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
            "label": p_label,
        }
    atomic_write_json(PACKAGES_PATH, new_map)
    sample_lbl = parse_server_target(raw_link, default_pid, is_vng=(has_vng and not has_qt))[2]
    print(f"{C_GREEN}[✓] Đã lưu {len(chosen)} package -> {sample_lbl}{C_RESET}")
    input("Press Enter to return...")
    return new_map


def option_list_selected(cfg: dict[str, object], pkg_map: dict[str, dict[str, object]]) -> None:
    clear_screen()
    print_header(cfg)
    pkg_map, removed, _ = sync_package_map(cfg, pkg_map, allow_auto_add=False)
    if removed:
        print(f"{C_YELLOW}[Sync] Đã gỡ package không còn cài: {', '.join(removed)}{C_RESET}")
    print(f"\n{C_YELLOW}Selected Packages ({len(pkg_map)}):{C_RESET}")
    if not pkg_map:
        print(f"{C_DIM}  (Chưa cấu hình. Dùng mục 3 hoặc 5){C_RESET}")
    else:
        for i, (p, info) in enumerate(sorted(pkg_map.items()), 1):
            ck = read_cookie_from_package(p)
            ck_stat = f"{C_GREEN}Cookie OK{C_RESET}" if ck else f"{C_RED}No Cookie{C_RESET}"
            ed = info.get("edition") or ("VNG" if is_vng_package(p) else "QT")
            ed_tag = f"{C_YELLOW}[VNG]{C_RESET}" if ed == "VNG" else f"{C_CYAN}[QT]{C_RESET}"
            print(f"  {C_PURPLE}[{i}]{C_RESET} {ed_tag} {C_CYAN}{p}{C_RESET} | User: {C_GREEN}{info.get('username','Unknown')}{C_RESET} | {C_WHITE}{info.get('label','Pet Sim 99')}{C_RESET} | {ck_stat}")
    input("\nPress Enter to return...")


def option_auto_select_all(cfg: dict[str, object]) -> dict[str, dict[str, object]]:
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] Không tìm thấy gói Roblox nào!{C_RESET}")
        input("Press Enter to return...")
        return {}
    qt_pkgs = [p for p in pkgs if not is_vng_package(p)]
    vng_pkgs = [p for p in pkgs if is_vng_package(p)]
    default_pid = str(cfg.get("default_place_id", PS99_PLACE_ID))
    print(f"\n{C_CYAN}Phát hiện: {len(qt_pkgs)} tab QT | {len(vng_pkgs)} tab VNG{C_RESET}")
    raw_qt = input(f"{C_WHITE}Link VIP/Place ID cho QT/ALL [Enter = PS99 ({default_pid})]: {C_RESET}").strip()
    raw_vng = raw_qt
    if vng_pkgs:
        vng_in = input(f"{C_WHITE}Link VIP riêng cho VNG ({len(vng_pkgs)} tab) [Enter = dùng chung]: {C_RESET}").strip()
        if vng_in:
            raw_vng = vng_in
    qt_place, qt_uri, qt_label = parse_server_target(raw_qt, default_pid, is_vng=False)
    vng_place, vng_uri, vng_label = parse_server_target(raw_vng, default_pid, is_vng=True)
    cfg["active_launch_uri"] = qt_uri
    cfg["active_label"] = qt_label
    cfg["active_vng_launch_uri"] = vng_uri
    cfg["active_vng_label"] = vng_label
    atomic_write_json(CONFIG_PATH, cfg)
    new_map: dict[str, dict[str, object]] = {}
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


def option_open_all_tabs(cfg: dict[str, object], pkg_map: dict[str, dict[str, object]]) -> None:
    clear_screen()
    print_header(cfg)
    pkg_map, _, _ = sync_package_map(cfg, pkg_map, allow_auto_add=True)
    pkgs = sorted(pkg_map.keys()) if pkg_map else get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] Không tìm thấy gói Roblox nào!{C_RESET}")
        input("Press Enter to return...")
        return
    try:
        idle_fps = max(3, min(15, int(cfg.get("headless_idle_fps", 5) or 5)))
    except (TypeError, ValueError):
        idle_fps = 5
    if cfg.get("auto_deploy_lua", True):
        d_cnt, rep, ok = verify_and_repair_autoexecute(pkgs, force_rewrite=True, idle_fps=idle_fps)
        print(f"{C_CYAN}[Autoexec] Imported {rep + ok} Lua file(s) into {d_cnt} folder(s).{C_RESET}")
    delay = max(5, int(cfg.get("launch_stagger_seconds", cfg.get("stagger_delay_sec", 35))))
    default_pid = str(cfg.get("default_place_id", PS99_PLACE_ID))
    print(f"\n{C_CYAN}Mở {len(pkgs)} tab với giãn cách {delay}s...{C_RESET}")
    shell = PersistentShell()
    try:
        for i, p in enumerate(pkgs, 1):
            relieve_system_memory()
            if cfg.get("auto_clean_logs_crashpad", True):
                cleanup_package_junk(p)
            if cfg.get("auto_deploy_client_fflags", True):
                deploy_client_app_settings(p, idle_fps=idle_fps)
            uri = str(pkg_map.get(p, {}).get("launch_uri", f"roblox://placeId={default_pid}"))
            print(f"  [{i}/{len(pkgs)}] Opening {C_GREEN}{p}{C_RESET} -> {uri}")
            ok = launch_roblox_package(
                p, uri, bypass=False,
                change_face_id=bool(cfg.get("change_acc_face_id", False)),
                noka_auth_wait=float(cfg.get("noka_auth_wait_sec", 4)),
                shell=shell,
            )
            if not ok:
                print(f"  {C_RED}[!] {p} mở thất bại - bỏ qua.{C_RESET}")
                continue
            if i < len(pkgs):
                time.sleep(delay)
    finally:
        shell.close()
    print(f"{C_GREEN}[✓] Đã mở toàn bộ tab Roblox.{C_RESET}")
    input("Press Enter to return...")


def option_login_cookie(cfg: dict[str, object]) -> None:
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    if not pkgs:
        print(f"{C_RED}[✗] Không tìm thấy gói Roblox nào!{C_RESET}")
        input("Press Enter to return...")
        return
    for i, p in enumerate(pkgs, 1):
        print(f"  {C_PURPLE}[{i}]{C_RESET} {p}")
    print(f"  {C_PURPLE}[B]{C_RESET} Bulk import from {COOKIES_POOL_PATH}")
    choice = input(f"\n{C_WHITE}Chọn số package hoặc 'B': {C_RESET}").strip().upper()
    if choice == "B":
        if not os.path.exists(COOKIES_POOL_PATH):
            print(f"{C_RED}[✗] Không thấy file: {COOKIES_POOL_PATH}{C_RESET}")
            input("Press Enter to return...")
            return
        with open(COOKIES_POOL_PATH, "r", encoding="utf-8", errors="ignore") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        for p, ck in zip(pkgs, lines, strict=False):
            if "_|WARNING:" in ck:
                ck = ck[ck.index("_|WARNING:") :]
            ok, msg = inject_cookie_to_package(p, ck)
            print(f"  {p}: {C_GREEN if ok else C_RED}{msg}{C_RESET}")
    elif choice.isdigit() and 1 <= int(choice) <= len(pkgs):
        target_pkg = pkgs[int(choice) - 1]
        ck = input(f"{C_WHITE}Dán .ROBLOSECURITY cookie: {C_RESET}").strip()
        if "_|WARNING:" in ck:
            ck = ck[ck.index("_|WARNING:") :]
        ok, msg = inject_cookie_to_package(target_pkg, ck)
        print(f"  {target_pkg}: {C_GREEN if ok else C_RED}{msg}{C_RESET}")
    else:
        print(f"{C_RED}[✗] Lựa chọn không hợp lệ.{C_RESET}")
    input("Press Enter to return...")


def option_logout_roblox(cfg: dict[str, object]) -> None:
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    for i, p in enumerate(pkgs, 1):
        print(f"  {C_PURPLE}[{i}]{C_RESET} {p}")
    sel = input(f"\n{C_WHITE}Chọn số package để logout (vd 1,2 hoặc 'all'): {C_RESET}").strip().lower()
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
            except OSError:
                pass
        print(f"  {C_GREEN}[✓] Đã logout {p}{C_RESET}")
    input("Press Enter to return...")


def option_fix_login_cookie(cfg: dict[str, object]) -> None:
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    if len(pkgs) < 2:
        print(f"{C_YELLOW}[!] Cần ít nhất 2 package để sao chép cookie.{C_RESET}")
        input("Press Enter to return...")
        return
    for i, p in enumerate(pkgs, 1):
        uname, _ = extract_account_info(p)
        print(f"  {C_PURPLE}[{i}]{C_RESET} {p} ({uname})")
    src_i = input(f"\n{C_WHITE}Package nguồn (đã đăng nhập): {C_RESET}").strip()
    dst_s = input(f"{C_WHITE}Package đích (vd 2,3 hoặc 'all'): {C_RESET}").strip().lower()
    if not (src_i.isdigit() and 1 <= int(src_i) <= len(pkgs)):
        print(f"{C_RED}[✗] Nguồn không hợp lệ.{C_RESET}")
        input("Press Enter to return...")
        return
    src_pkg = pkgs[int(src_i) - 1]
    targets = [p for p in pkgs if p != src_pkg] if dst_s == "all" else [
        pkgs[int(x) - 1]
        for x in dst_s.split(",")
        if x.strip().isdigit() and 1 <= int(x.strip()) <= len(pkgs) and pkgs[int(x.strip()) - 1] != src_pkg
    ]
    src_db = f"{get_pkg_data_dir(src_pkg)}/app_webview/Default/Cookies"
    if not os.path.exists(src_db):
        print(f"{C_RED}[✗] Package nguồn không có file Cookies!{C_RESET}")
        input("Press Enter to return...")
        return
    for dst_pkg in targets:
        force_stop_package(dst_pkg)
        dst_dir = f"{get_pkg_data_dir(dst_pkg)}/app_webview/Default"
        os.makedirs(dst_dir, exist_ok=True)
        dst_db = os.path.join(dst_dir, "Cookies")
        shutil.copy2(src_db, dst_db)
        fix_pkg_permissions(dst_pkg, dst_db)
        print(f"  {C_GREEN}[✓] Đã sao chép cookie -> {dst_pkg}{C_RESET}")
    input("Press Enter to return...")


def option_export_cookies(cfg: dict[str, object]) -> None:
    clear_screen()
    print_header(cfg)
    pkgs = get_installed_roblox_packages()
    out_file = os.path.join(BASE_DIR, "exported_cookies.txt")
    exported: list[str] = []
    for p in pkgs:
        ck = read_cookie_from_package(p)
        uname, _ = extract_account_info(p)
        if ck:
            exported.append(f"{p}|{uname}|{ck}")
            print(f"  {C_GREEN}[✓] {p} ({uname}){C_RESET}")
        else:
            print(f"  {C_DIM}[-] {p} (no cookie){C_RESET}")
    atomic_write_text(out_file, "\n".join(exported))
    print(f"\n{C_CYAN}Đã lưu {len(exported)} cookie vào: {out_file}{C_RESET}")
    input("Press Enter to return...")


def option_set_android_id(cfg: dict[str, object]) -> None:
    clear_screen()
    print_header(cfg)
    _, cur_id, _ = run_cmd(["settings", "get", "secure", "android_id"], timeout=5)
    print(f"\n{C_CYAN}Android ID hiện tại: {C_WHITE}{cur_id}{C_RESET}")
    val = input(f"{C_WHITE}Nhập Android ID 16 hex [Enter = ngẫu nhiên]: {C_RESET}").strip()
    if not val:
        val = "".join(random.choices("0123456789abcdef", k=16))
    rc, _, err = run_cmd(["settings", "put", "secure", "android_id", val], timeout=5)
    if rc == 0:
        invalidate_hw_cache()
        print(f"{C_GREEN}[✓] Đã cập nhật Android ID: {val}{C_RESET}")
    else:
        print(f"{C_RED}[✗] Lỗi: {err}{C_RESET}")
    input("Press Enter to return...")


def option_download_apk(cfg: dict[str, object]) -> None:
    clear_screen()
    print_header(cfg)
    print(f"\n{C_CYAN}Tải / Cài đặt APK{C_RESET}")
    dl_dir = "/storage/emulated/0/Download"
    apks = glob.glob(os.path.join(dl_dir, "*.apk")) if os.path.isdir(dl_dir) else []
    if apks:
        for i, a in enumerate(apks, 1):
            print(f"  [{i}] {os.path.basename(a)}")
    choice = input(f"\n{C_WHITE}Nhập số APK, 'all', hoặc dán URL: {C_RESET}").strip()
    if choice.lower() == "all" and apks:
        for a in apks:
            rc, out, err = run_cmd(["pm", "install", "-r", a], timeout=120)
            print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
    elif choice.isdigit() and 1 <= int(choice) <= len(apks):
        a = apks[int(choice) - 1]
        rc, out, err = run_cmd(["pm", "install", "-r", a], timeout=120)
        print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
    elif choice.startswith(("http://", "https://")):
        dest = os.path.join(BASE_DIR, "roblox_clone.apk")
        print(f"  Đang tải về {dest}...")
        try:
            if HAS_WORKING_SSL:
                req = urllib.request.Request(choice, headers={"User-Agent": DISCORD_USER_AGENT})
                with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as out_f:
                    shutil.copyfileobj(resp, out_f, length=65536)
            else:
                curl_bin = "/data/data/com.termux/files/usr/bin/curl" if os.path.isfile("/data/data/com.termux/files/usr/bin/curl") else "curl"
                rc_d, _, err_d = run_cmd([curl_bin, "-fL", choice, "-o", dest], timeout=180)
                if rc_d != 0:
                    raise RuntimeError(err_d or "curl download failed")
            rc, out, err = run_cmd(["pm", "install", "-r", dest], timeout=120)
            print(f"  {C_GREEN if rc == 0 else C_RED}{out or err}{C_RESET}")
        except (OSError, urllib.error.URLError, RuntimeError) as e:
            print(f"  {C_RED}[✗] Lỗi: {e}{C_RESET}")
    input("Press Enter to return...")


def _validate_cfg_value(key: str, typ: type, raw: str) -> tuple[bool, object, str]:
    try:
        if typ is int:
            val = int(raw)
            if key == "headless_idle_fps" and not (3 <= val <= 15):
                return False, None, "headless_idle_fps phải trong khoảng 3–15"
            if val < 0:
                return False, None, "Giá trị phải >= 0"
            return True, val, ""
        if typ is float:
            val_f = float(raw)
            if val_f < 0 or (key.endswith("threshold") and val_f > 100):
                return False, None, "Giá trị ngoài biên hợp lệ"
            return True, val_f, ""
        if key == "gems_stall_action":
            act = raw.strip().lower()
            if act not in ("rejoin", "alert"):
                return False, None, "gems_stall_action chỉ nhận 'rejoin' hoặc 'alert'"
            return True, act, ""
        return True, raw, ""
    except ValueError:
        return False, None, f"Cần nhập kiểu {typ.__name__}"


def option_configuration(cfg: dict[str, object]) -> dict[str, object]:
    groups = [
        ("Cơ bản", [
            ("default_place_id", "Place ID mặc định (PS99)", str),
            ("machine_name", "Tên máy (hiển thị trên Discord)", str),
            ("ui_enabled", "Bật giao diện TUI", bool),
            ("ui_refresh_seconds", "Nhịp làm mới TUI (giây)", int),
            ("mask_usernames", "Che tên tài khoản (***name)", bool),
            ("auto_deploy_lua", "Tự cài Lua Headless + Bridge", bool),
            ("auto_deploy_client_fflags", "Bơm Pre-Boot FFlags (ClientSettings)", bool),
            ("headless_idle_fps", "Trần FPS Idle chế độ Headless (3-15)", int),
            ("auto_tune_android_os", "Tự tối ưu Android OS an toàn (Root)", bool),
            ("auto_unthrottle_packages", "Chống Android bóp nền từng gói (Root)", bool),
            ("auto_clean_logs_crashpad", "Tự dọn rác .log cũ & crashpad", bool),
            ("auto_sync_packages", "Tự đồng bộ app cài/gỡ", bool),
            ("log_level", "Mức log file (INFO/WARN/ERROR)", str),
        ]),
        ("Hàng đợi & RAM", [
            ("max_concurrent_launches", "Số tab mở đồng thời tối đa", int),
            ("sequential_boot_wait_ready", "Mở nối tiếp đợi tab vào game", bool),
            ("post_ready_settle_sec", "Chờ ổn định sau world_ready (giây)", int),
            ("launch_stagger_seconds", "Giãn cách mở giữa 2 tab (giây)", int),
            ("stagger_delay_sec", "Stagger legacy v4.4 (giây)", int),
            ("min_free_ram_mb", "RAM trống tối thiểu trước mở (MB)", int),
            ("ram_rotate_enabled", "Tự xoay vòng tab ăn RAM lớn nhất", bool),
            ("ram_soft_trim_enabled", "Xả RAM mềm trước khi xoay vòng", bool),
            ("ram_rotate_free_mb", "RAM trống kích hoạt xoay vòng (MB)", int),
            ("ram_tab_max_rss_mb", "Trần RSS 1 tab (MB, 0=tắt)", int),
            ("ram_rotate_cooldown_sec", "Cooldown giữa 2 lần xoay vòng (giây)", int),
            ("ram_rotate_min_uptime_sec", "Uptime tối thiểu trước xả RAM (giây)", int),
            ("ram_rotate_sustain_sec", "Giữ RAM thấp liên tục trước xả (giây)", int),
            ("http_cache_max_mb", "Ngưỡng tỉa HTTP cache khi tắt (MB, 0=tắt)", int),
            ("force_kill_min", "Restart phòng ngừa định kỳ (phút)", int),
            ("ram_pause_threshold", "Ngưỡng RAM tạm dừng mở (%)", float),
            ("ram_kill_threshold", "Ngưỡng RAM xả page cache (%)", float),
            ("idle_loop_interval_sec", "Nhịp ngủ khi tất cả khỏe (giây)", int),
            ("active_loop_interval_sec", "Nhịp quét khi đang mở/lỗi (giây)", int),
            ("auto_clear_cache_on_crash", "Xóa cache GPU tạm khi crash lặp", bool),
        ]),
        ("Chống lỗi PS99", [
            ("post_launch_grace_period", "Grace sau khi launch (giây)", int),
            ("loading_timeout_sec", "Timeout màn Loading (giây)", int),
            ("attach_deeplink_retry_sec", "Gửi lại deeplink tab attach sẵn (giây)", int),
            ("not_in_game_timeout_sec", "Timeout mở app chưa vào game (giây)", int),
            ("teleport_timeout_sec", "Timeout đổi sub-place PS99 (giây)", int),
            ("confirm_strikes", "Số lần xác nhận lỗi ngầm (strikes)", int),
            ("heartbeat_timeout_sec", "Timeout bridge HB (giây)", int),
            ("freeze_dgt_timeout_sec", "Timeout đóng băng game DGT (giây)", int),
            ("gems_stall_timeout_min", "Cảnh báo/rejoin đứng farm (phút, 0=tắt)", int),
            ("gems_stall_action", "Hành động khi đứng farm (rejoin/alert)", str),
            ("base_backoff_sec", "Backoff cơ bản (giây)", int),
            ("max_backoff_sec", "Backoff trần tối đa (giây)", int),
            ("stable_uptime_reset_seconds", "Thời gian khỏe reset retry (giây)", int),
            ("max_consecutive_failures", "Lỗi liên tiếp -> cách ly", int),
            ("cooldown_267_sec", "Cooldown lỗi 267 (giây)", int),
            ("cooldown_268_sec", "Cooldown lỗi 268 (giây)", int),
            ("cooldown_273_264_sec", "Cooldown lỗi 273/264 (giây)", int),
            ("cooldown_524_sec", "Cooldown lỗi VIP 524 (giây)", int),
            ("fallback_public_on_524", "Tự chuyển Public khi VIP 524", bool),
            ("farm_heartbeat_enabled", "Bật companion farm heartbeat", bool),
            ("enable_native_log_tail", "Bật đọc log Roblox tăng dần", bool),
            ("enable_dumpsys_verify", "Bật xác minh dumpsys khi nghi lỗi", bool),
        ]),
        ("Discord & Bảo vệ", [
            ("discord_webhook_url", "URL Discord Webhook cảnh báo", str),
            ("discord_report_interval_sec", "Chu kỳ báo cáo Discord (giây)", int),
            ("auto_reset_hwid", "Auto Reset HWID (Mục 15)", bool),
            ("hwid_reset_cooldown_sec", "Cooldown Reset HWID (giây)", int),
            ("change_accounts", "Đổi acc khi lỗi 267/273", bool),
            ("change_accounts_custom", "Dùng custom_accounts.txt", bool),
            ("change_acc_face_id", "Đổi Android ID khi mở", bool),
            ("change_acc_captcha_lock", "Khóa captcha đổi acc", bool),
            ("auto_block", "Auto block tài khoản", bool),
        ]),
    ]

    flat: list[tuple[str, str, type]] = []
    while True:
        clear_screen()
        print_header(cfg)
        print(f"\n{C_AMBER}⚙ Cấu hình v{APP_VERSION} (chia nhóm){C_RESET}")
        flat.clear()
        for gname, gitems in groups:
            print(f"{C_CYAN}  ── {gname} ──{C_RESET}")
            for k, label, typ in gitems:
                flat.append((k, label, typ))
                idx = len(flat)
                val_disp = mask_token(str(cfg.get(k, ""))) if k == "discord_webhook_url" and cfg.get(k) else cfg.get(k)
                print(f"  {C_PURPLE}[{idx:2d}]{C_RESET} {label:<36}: {C_WHITE}{val_disp}{C_RESET}")
        print(f"  {C_PURPLE}[ 0]{C_RESET} Quay lại Menu")
        sel = input(f"\n{C_WHITE}Chọn mục cần sửa: {C_RESET}").strip()
        if sel in ("0", ""):
            break
        if sel.isdigit() and 1 <= int(sel) <= len(flat):
            key, label, typ = flat[int(sel) - 1]
            if typ is bool:
                cfg[key] = not bool(cfg.get(key))
                atomic_write_json(CONFIG_PATH, cfg)
            else:
                raw_val = input(f"Nhập giá trị mới cho {label}: ").strip()
                if raw_val or key in ("discord_webhook_url", "machine_name"):
                    ok, parsed, err_msg = _validate_cfg_value(key, typ, raw_val)
                    if ok:
                        cfg[key] = parsed
                        if key == "launch_stagger_seconds":
                            cfg["stagger_delay_sec"] = parsed
                        elif key == "stagger_delay_sec":
                            cfg["launch_stagger_seconds"] = parsed
                        elif key == "headless_idle_fps":
                            _AUTOEXEC_STAT_CACHE.clear()
                            _CLIENT_FFLAGS_STAT_CACHE.clear()
                        atomic_write_json(CONFIG_PATH, cfg)
                    else:
                        print(f"{C_RED}[✗] {err_msg}{C_RESET}")
                        time.sleep(1.0)
    return cfg


def option_auto_reset_hwid(cfg: dict[str, object]) -> dict[str, object]:
    while True:
        clear_screen()
        print_header(cfg)
        tok = clean_discord_token(str(cfg.get("discord_token", "")))
        url = str(cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL))
        enabled = bool(cfg.get("auto_reset_hwid"))
        cd = int(cfg.get("hwid_reset_cooldown_sec", 60))
        print(f"\n{C_CYAN}Auto Reset HWID (Discord Luarmor Panel){C_RESET}")
        print(f"  Auto Reset on Rejoin & Crash : {C_GREEN if enabled else C_RED}{'ENABLED' if enabled else 'DISABLED'}{C_RESET}")
        print(f"  Discord Account Token        : {C_WHITE}{mask_token(tok)}{C_RESET}")
        print(f"  Target Message Link          : {C_YELLOW}{url}{C_RESET}")
        print(f"  Reset Cooldown (sec)         : {C_WHITE}{cd}s{C_RESET}\n")
        print(f"  {C_PURPLE}[1]{C_RESET} Nhập / Đổi Discord Token")
        print(f"  {C_PURPLE}[2]{C_RESET} Bật / Tắt Auto Reset HWID ({'ON' if enabled else 'OFF'})")
        print(f"  {C_PURPLE}[3]{C_RESET} Đổi link tin nhắn Discord [Enter = mặc định]")
        print(f"  {C_PURPLE}[4]{C_RESET} Test bấm nút Reset HWID ngay")
        print(f"  {C_PURPLE}[5]{C_RESET} Xóa Discord Token")
        print(f"  {C_PURPLE}[0]{C_RESET} Quay lại Menu chính")
        sel = input(f"\n{C_WHITE}Chọn mục (0-5): {C_RESET}").strip()
        if sel in ("0", ""):
            break
        if sel == "1":
            cleaned = clean_discord_token(input(f"{C_WHITE}Nhập Discord Token: {C_RESET}").strip())
            if not cleaned:
                print(f"{C_RED}[✗] Token trống!{C_RESET}")
                input("Press Enter...")
                continue
            ok, info = validate_discord_token(cleaned)
            cfg["discord_token"] = cleaned
            if ok:
                cfg["auto_reset_hwid"] = True
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_GREEN}[✓] Token hợp lệ: {info} -> Đã BẬT!{C_RESET}")
            else:
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_RED}[✗] Token lỗi ({info}).{C_RESET}")
            input("Press Enter...")
        elif sel == "2":
            if not enabled and not tok:
                print(f"{C_YELLOW}[!] Nhập Token ở mục [1] trước.{C_RESET}")
                input("Press Enter...")
                continue
            cfg["auto_reset_hwid"] = not enabled
            atomic_write_json(CONFIG_PATH, cfg)
            time.sleep(0.5)
        elif sel == "3":
            new_url = input(f"{C_WHITE}Dán link Discord [Enter = mặc định]: {C_RESET}").strip() or DEFAULT_DISCORD_HWID_URL
            g_id, c_id, m_id = parse_discord_message_url(new_url)
            if not c_id or not m_id:
                print(f"{C_RED}[✗] Link không hợp lệ!{C_RESET}")
            else:
                cfg["discord_hwid_url"] = new_url
                atomic_write_json(CONFIG_PATH, cfg)
                print(f"{C_GREEN}[✓] Đã lưu (Guild={g_id}, Channel={c_id}, Msg={m_id}){C_RESET}")
            input("Press Enter...")
        elif sel == "4":
            if not tok:
                print(f"{C_RED}[✗] Chưa nhập Token!{C_RESET}")
                input("Press Enter...")
                continue
            ok, msg = trigger_discord_hwid_reset(tok, url)
            print(f"{C_GREEN if ok else C_RED}[{'✓' if ok else '✗'}] {msg}{C_RESET}")
            input("Press Enter...")
        elif sel == "5":
            cfg["discord_token"] = ""
            cfg["auto_reset_hwid"] = False
            atomic_write_json(CONFIG_PATH, cfg)
            print(f"{C_YELLOW}[✓] Đã xóa token.{C_RESET}")
            time.sleep(0.5)
    return cfg


# ==============================================================================
# CLI ENTRYPOINT & MAIN LOOP
# ==============================================================================
def _background_boot_tasks(cfg: dict[str, object], initial_pkgs: list[str]) -> None:
    try:
        if is_root():
            protect_termux_from_oom()
        if cfg.get("auto_deploy_lua", True):
            try:
                idle_fps = max(3, min(15, int(cfg.get("headless_idle_fps", 5) or 5)))
            except (TypeError, ValueError):
                idle_fps = 5
            verify_and_repair_autoexecute(initial_pkgs, force_rewrite=False, idle_fps=idle_fps)
    except OSError as exc:
        _LOGGER.debug("boot task error: %s", exc)


def parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="xuantam_rejoin",
        description=f"XUANTAM REJOIN v{APP_VERSION} - PS99 Ultra-Low Footprint Auto-Rejoin",
    )
    parser.add_argument("--start", action="store_true", help="Chạy thẳng engine auto-rejoin")
    parser.add_argument("--bypass", action="store_true", help="Bật chế độ bypass cache khi mở")
    parser.add_argument("--headless", action="store_true", help="Chạy nền không vẽ TUI (0%% UI CPU)")
    parser.add_argument("--quiet", action="store_true", help="Đồng nghĩa --headless")
    parser.add_argument("--force-kill-min", type=int, default=None, help="Restart phòng ngừa mỗi N phút (0 = tắt)")
    parser.add_argument("--config", type=str, default=None, help="Đường dẫn file config.json tùy chọn")
    parser.add_argument("--log-level", type=str, default=None, help="Mức log: DEBUG, INFO, WARN, ERROR")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    global CONFIG_PATH
    args = parse_cli_args(argv)
    if args.config:
        CONFIG_PATH = os.path.abspath(args.config)

    install_tty_guard()
    ensure_system_path()
    ensure_dirs(BASE_DIR)

    cfg, cfg_status = load_config_with_status(CONFIG_PATH, fallback=DEFAULT_CONFIG)
    effective_log_level = args.log_level.upper() if args.log_level else str(cfg.get("log_level", "INFO"))
    setup_rotating_logger(
        LOGS_DIR,
        level=effective_log_level,
        max_bytes=int(cfg.get("log_max_bytes", 2097152)),
        backup_count=int(cfg.get("log_backup_count", 3)),
    )
    if cfg_status == "error":
        _LOGGER.warning("Config %s bị lỗi JSON/IO; giữ nguyên file gốc (không ghi đè), chạy bằng mặc định.", CONFIG_PATH)
    elif cfg_status in ("missing", "upgraded"):
        atomic_write_json(CONFIG_PATH, cfg)
    pkg_map_raw = load_json(PACKAGES_PATH, {})
    pkg_map: dict[str, dict[str, object]] = pkg_map_raw if isinstance(pkg_map_raw, dict) else {}

    headless_mode = bool(args.headless or args.quiet or not cfg.get("ui_enabled", True))
    if args.start or args.headless or args.quiet:
        run_auto_rejoin(
            cfg,
            pkg_map,
            bypass=bool(args.bypass),
            headless=headless_mode,
            force_kill_min=args.force_kill_min,
        )
        return

    sys.stdout.write(f"{C_CYAN}[*] Loading XUANTAM REJOIN v{APP_VERSION}...{C_RESET}\n")
    sys.stdout.flush()
    if not is_root():
        print(f"{C_YELLOW}[!] Đang chạy không có root (su). Chạy bằng 'su -c' để đủ quyền.{C_RESET}")
        time.sleep(0.5)

    threading.Thread(
        target=_background_boot_tasks,
        args=(cfg, list(pkg_map.keys())),
        name="xt-boot",
        daemon=True,
    ).start()

    while True:
        try:
            print_menu(cfg)
            restore_tty_mode()
            choice = input(f"{C_WHITE}Nhập lựa chọn: {C_RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            restore_tty_mode()
            print(f"\n{C_GREEN}Đã thoát XUANTAM REJOIN v{APP_VERSION}.{C_RESET}")
            break
        if choice == "1":
            run_auto_rejoin(cfg, pkg_map, bypass=False, headless=not cfg.get("ui_enabled", True))
        elif choice == "2":
            run_auto_rejoin(cfg, pkg_map, bypass=True, headless=not cfg.get("ui_enabled", True))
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
            print(f"{C_GREEN}Đã thoát XUANTAM REJOIN v{APP_VERSION}.{C_RESET}")
            break
        elif choice == "15":
            cfg = option_auto_reset_hwid(cfg)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        restore_tty_mode()
    except Exception:  # noqa: BLE001
        restore_tty_mode()
        traceback.print_exc()
