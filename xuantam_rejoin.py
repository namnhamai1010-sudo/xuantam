#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
XUANTAM REJON - Multi-Clone Roblox Auto Rejoin & Peak Headless Manager (100% Local)
Tích hợp: Pre-boot ClientAppSettings + Peak Headless v8.3 (No3D/8FPS/FFlags/PotatoMode) + Local Bridge
"""

import os
import re
import sys
import json
import time
import shutil
import random
import sqlite3
import hashlib
import subprocess
import urllib.request
from datetime import datetime

# ==================== CẤU HÌNH ĐƯỜNG DẪN ====================
BASE_DIR = "/storage/emulated/0/Download/XUANTAM_REJON"
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
PACKAGES_FILE = os.path.join(BASE_DIR, "selected_packages.json")
ACCOUNTS_POOL_FILE = os.path.join(BASE_DIR, "accounts_pool.txt")
CUSTOM_ACCOUNTS_FILE = os.path.join(BASE_DIR, "custom_accounts.json")
EXPORT_COOKIES_FILE = "/storage/emulated/0/Download/xuantam_exported_cookies.txt"

# ==================== MÀU SẮC ANSI ====================
RESET = "\033[0m"
BOLD = "\033[1m"
CYAN = "\033[96m"
BLUE = "\033[94m"
PURPLE = "\033[95m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
WHITE = "\033[97m"
GRAY = "\033[90m"

# ==================== BANNER ASCII XUANTAM REJON ====================
BANNER_ART = f"""{BLUE}{BOLD}
 ██╗  ██╗██╗   ██╗ █████╗ ███╗   ██╗████████╗ █████╗ ███╗   ███╗
 ╚██╗██╔╝██║   ██║██╔══██╗████╗  ██║╚══██╔══╝██╔══██╗████╗ ████║
  ╚███╔╝ ██║   ██║███████║██╔██╗ ██║   ██║   ███████║██╔████╔██║
  ██╔██╗ ██║   ██║██╔══██║██║╚██╗██║   ██║   ██╔══██║██║╚██╔╝██║
 ██╔╝ ██╗╚██████╔╝██║  ██║██║ ╚████║   ██║   ██║  ██║██║ ╚═╝ ██║
 ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝   ╚═╝  ╚═╝╚═╝     ╚═╝
          {CYAN}██████╗ ███████╗     ██╗ ██████╗ ███╗   ██╗
          ██╔══██╗██╔════╝     ██║██╔═══██╗████╗  ██║
          ██████╔╝█████╗       ██║██║   ██║██╔██╗ ██║
          ██╔══██╗██╔══╝  ██   ██║██║   ██║██║╚██╗██║
          ██║  ██║███████╗╚█████╔╝╚██████╔╝██║ ╚████║
          ╚═╝  ╚═╝╚══════╝ ╚════╝  ╚═════╝ ╚═╝  ╚═══╝{RESET}
"""

# ==================== PRE-BOOT CLIENT FFLAGS (GIẢM RAM NGAY TỪ LÚC MỞ APP) ====================
CLIENT_APP_SETTINGS = {
    "DFFlagDebugPauseVoxelizer": True,
    "DFIntTextureCompositorActiveJobs": 1,
    "DFIntPerformanceControlTextureQualityBestUtility": -1,
    "DFIntCSGLevelOfDetailSwitchingDistance": 0,
    "DFIntCSGLevelOfDetailSwitchingDistanceL12": 0,
    "DFIntCSGLevelOfDetailSwitchingDistanceL23": 0,
    "DFIntCSGLevelOfDetailSwitchingDistanceL34": 0,
    "FFlagDebugSkyGray": True,
    "DFIntDebugFRMQualityLevelOverride": 1,
    "FIntFRMMinGrassDistance": 0,
    "FIntFRMMaxGrassDistance": 0,
    "FIntTaskSchedulerAutoThreadLimit": 2,
    "DFIntTaskSchedulerTargetFps": 12,
    "FIntTaskSchedulerThreadMin": 1,
    "DFIntDebugDynamicRenderKiloPixels": 16,
    "DFIntMaxFrameBufferSize": 1,
    "FIntRenderLocalLightUpdatesMax": 0,
    "FIntRenderLocalLightUpdatesMin": 0,
    "DFIntHttpCacheCleanMinFilesRequired": 1,
    "DFIntHttpCacheCleanMaxFilesToKeep": 1,
    "DFIntHttpCacheAsyncWriterMaxPendingSize": 1048576,
    "DFIntHttpCacheCleanScheduleAfterMs": 30000,
    "FIntGrassMovementReducedMotionFactor": 0,
    "DFIntBatchThumbnailResultsSizeCap": 1,
    "FIntRenderMaxShadowAtlasUsageBeforeDownscale": 0,
    "FIntDebugForceMSAASamples": 0,
    "FIntTerrainOTAMaxTextureSize": 4,
    "DFIntTextureCompositorLowResFactor": 4,
    "FFlagTextureCompositorEagerRebake": False,
    "FIntDebugTextureManagerSkipMips": 8,
    "DFIntDebugLimitMinTextureResolutionWhenSkipMips": 8,
    "FIntTerrainArraySliceSize": 0,
    "DFIntAssetPreloading": 0,
    "DFIntNumAssetsMaxToPreload": 0,
    "DFFlagDisableDPIScale": True,
    "FFlagVideoCaptureServiceEnabled": False,
    "FIntGraphicsOptimizationModeFRMFrameRateTarget": 1,
    "FFlagFastGPULightCulling3": True,
    "FFlagEnableInGameMenuChrome": False,
    "FFlagEnableInGameMenuModernization": False,
    "FFlagEnableBubbleChatFromChatService": False,
    "DFIntMemoryUtilityCurveTotalMemoryReserve": 1800000000,
    "DFIntInitialAudioAssetCacheSize": 4000000,
    "DFIntPerformanceControlSoundCacheFixedHeadroomMB": 1,
    "FIntVulkanAllocatorMaxPooledAllocationKB": 32,
    "FIntLuauGcGoal": 105,
    "FIntLuauGcGoalStartup": 140,
    "FIntLuauGcStartupWorkingSetMb": 32,
    "DFIntLuauGcStepMul": 350,
    "DFIntLuauGcStepSizeKb": 16,
    "FIntMeshContentProviderForceCacheSize": 4194304,
    "FIntDefaultMeshCacheSizeMB": 2,
    "DFIntUITextureHighMaxTotalTextureMemoryMB": 12,
    "DFIntUITextureMediumMaxTotalTextureMemoryMB": 8,
    "DFIntUITextureLowMaxTotalTextureMemoryMB": 4,
    "DFIntRenderTextureTargetPercentUsageOfRam": 10,
    "DFIntRenderTextureMipBias": 4,
    "DFIntRenderMeshLodMinBudgetMB": 4,
    "FIntFMODSoundChannels": 32,
    "DFIntMinAudibleSoundChannels": 1,
    "DFIntMaxAudibleSoundChannels": 4,
    "FIntSoundCacheMinBudgetMB": 1,
    "FIntSoundLowMemoryCacheFloorMB": 1,
    "FIntAnimationClipCacheBytes": 4194304,
    "DFIntTerrainGpuMeshMemoryTargetMib": 4,
    "DFIntMemCacheMaxCapacityMB": 2,
    "FFlagHttpCacheForcedAssetEviction": True,
    "FFlagFixTextureCompositorFramebufferManagement2": True,
    "DFIntMaxCompressedStreamsMemory": 33554432,
    "DFIntPhysicsStepLimitMaxFPS": 30,
    "DFIntPhysicsStepLimitDutyPercent": 60,
    "DFFlagRakNetCapSplitPacketAllocation": True,
    "DFFlagRakNetLimitReceiveQueue": True,
    "DFFlagRakNetEnsureAckSendLoopIsFinite": True,
    "DFFlagRakNetDetectRecvThreadOverload": True,
    "FIntCoreGlyphAtlasSize": 512,
    "DFIntAnimationLodThrottleMaxFramesToSkip": 60,
    "DFFlagDebugMuteVoiceOutputThroughFmod": True,
}

# ==================== LUA 1: LOCAL HEARTBEAT BRIDGE (100% OFFLINE) ====================
LUA_BRIDGE_SCRIPT = r"""-- XUANTAM REJON: Local Heartbeat Bridge (100% Offline / No Remote Commands)
local BRIDGE_VER = 13
if getgenv and getgenv().__XUANTAM_BRIDGE_VER == BRIDGE_VER then return end
if getgenv then
    if getgenv().__XUANTAM_CB_CONNS then
        for _, c in ipairs(getgenv().__XUANTAM_CB_CONNS) do
            pcall(function() c:Disconnect() end)
        end
    end
    getgenv().__XUANTAM_CB_CONNS = {}
    getgenv().__XUANTAM_BRIDGE_VER = BRIDGE_VER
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

    local function wallClock()
        local ok, dt = pcall(DateTime.now)
        if ok and dt then return dt.UnixTimestampMillis / 1000 end
        return (tick and tick()) or os.time()
    end

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    if not writefile then return end

    local uid = tostring(lp.UserId)
    local rootDir = "xuantam_bridge"
    local acctDir = rootDir .. "/" .. uid
    local function ensureDirs()
        if makefolder then
            if not (isfolder and isfolder(rootDir)) then pcall(makefolder, rootDir) end
            if not (isfolder and isfolder(acctDir)) then pcall(makefolder, acctDir) end
        end
    end
    ensureDirs()

    local hbPath = acctDir .. "/heartbeat.json"
    local startWall = wallClock()
    local lastHb = startWall
    local winStartWall = startWall
    local winPrevTick = 0
    local winFrames = 0
    local winFirstTick = 0
    local winLastTick = 0
    local isTeleporting = false
    local teleportTs = 0

    local cHb = RunService.Heartbeat:Connect(function()
        local tNow = wallClock()
        if winFrames == 0 then winFirstTick = tNow end
        winFrames = winFrames + 1
        winLastTick = tNow
    end)

    local cErr = nil
    pcall(function()
        cErr = GuiService.ErrorMessageChanged:Connect(function()
            lastHb = 0
        end)
    end)

    local function computeFps(nowWall)
        local rawFps = nil
        if winPrevTick > 0 and winFrames >= 1 and winLastTick > winPrevTick then
            local denom = winLastTick - winPrevTick
            if denom > 0.05 then rawFps = winFrames / denom end
        elseif winFrames >= 3 and winLastTick > winFirstTick then
            local denom = winLastTick - winFirstTick
            if denom > 0.05 then rawFps = (winFrames - 1) / denom end
        elseif winFrames >= 1 and (nowWall - winStartWall) >= 1.2 then
            rawFps = winFrames / math.max(nowWall - winStartWall, 0.5)
        elseif (nowWall - winStartWall) >= 1.5 then
            rawFps = 0
        end
        if rawFps == nil then return 0 end
        return math.floor(rawFps + 0.5)
    end

    local function detectDisconnectCode()
        local errCode = 0
        pcall(function()
            local ec = GuiService:GetErrorCode()
            if ec and ec.Value and ec.Value > 0 then errCode = ec.Value end
        end)
        if errCode > 0 then return tostring(errCode), true end

        local promptErr = ""
        local hasPrompt = false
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
                        if hit then promptErr = hit; break end
                    end
                end
                if promptErr == "" then promptErr = "PROMPT" end
            end
        end)
        if promptErr ~= "" then return promptErr, true end

        local gm = ""
        pcall(function()
            if GuiService.GetErrorMessage then gm = tostring(GuiService:GetErrorMessage() or "") end
        end)
        if gm ~= "" then
            local c = string.match(gm, "Error Code:%s*(%d+)") or string.match(gm, "%((%d%d%d)%)") or "PROMPT"
            return c, true
        end
        return "", hasPrompt
    end

    local function writeHeartbeat(resetWin)
        local nowWall = wallClock()
        local fps = computeFps(nowWall)
        local errStr, hasPrompt = detectDisconnectCode()
        local gameLoaded = false
        pcall(function() gameLoaded = (game:IsLoaded() == true) end)
        local worldReady = gameLoaded
        if gameLoaded and tonumber(game.GameId) == 3317771874 then
            local psReady = false
            pcall(function()
                local lib = ReplicatedStorage and ReplicatedStorage:FindFirstChild("Library")
                if lib and lib:GetAttribute("IsLoaded") == true and lp and lp:GetAttribute("__LOADED") == true then
                    psReady = true
                end
            end)
            worldReady = psReady
        end
        local gpPaused = false
        pcall(function() gpPaused = (lp.GameplayPaused == true) end)

        local payload = {
            brand = "XUANTAM REJON",
            user_id = uid,
            username = lp.Name,
            game_id = game.GameId,
            place_id = game.PlaceId,
            job_id = game.JobId,
            fps = fps,
            gameplay_paused = gpPaused,
            teleporting = isTeleporting,
            game_loaded = gameLoaded,
            world_ready = worldReady,
            error_prompt = hasPrompt,
            error_code = errStr,
            ts = os.time(),
        }
        local okE, enc = pcall(HttpService.JSONEncode, HttpService, payload)
        if okE and type(enc) == "string" then
            if not pcall(writefile, hbPath, enc) then
                ensureDirs()
                pcall(writefile, hbPath, enc)
            end
        end
        if resetWin then
            winPrevTick = winLastTick
            winStartWall = nowWall
            winFrames = 0
            winFirstTick = 0
            winLastTick = 0
        end
    end

    local cTp = nil
    pcall(function()
        cTp = lp.OnTeleport:Connect(function(tpState)
            if tpState == Enum.TeleportState.Started or tpState == Enum.TeleportState.InProgress then
                isTeleporting = true
                teleportTs = os.time()
                writeHeartbeat(false)
            elseif tpState == Enum.TeleportState.Failed then
                isTeleporting = false
                teleportTs = 0
                writeHeartbeat(false)
            end
        end)
    end)

    if getgenv and getgenv().__XUANTAM_CB_CONNS then
        table.insert(getgenv().__XUANTAM_CB_CONNS, cHb)
        if cErr then table.insert(getgenv().__XUANTAM_CB_CONNS, cErr) end
        if cTp then table.insert(getgenv().__XUANTAM_CB_CONNS, cTp) end
    end

    pcall(writeHeartbeat, false)
    while true do
        if getgenv and getgenv().__XUANTAM_BRIDGE_VER ~= BRIDGE_VER then break end
        pcall(function()
            local now = wallClock()
            if isTeleporting and teleportTs > 0 and (os.time() - teleportTs) >= 45 then
                isTeleporting = false
                teleportTs = 0
            end
            local _, hasPromptNow = detectDisconnectCode()
            if hasPromptNow and (now - lastHb >= 2.0) then
                lastHb = now
                writeHeartbeat(false)
            elseif now - lastHb >= 5.0 then
                lastHb = now
                writeHeartbeat(true)
            end
        end)
        task.wait(2.0)
    end
end)
"""

# ==================== LUA 2: ACCOUNT TAB OVERLAY ====================
LUA_TABNAME_SCRIPT = r"""-- XUANTAM REJON: Account Overlay Label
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
    lbl.Size = UDim2.new(0, 210, 0, 20)
    lbl.Position = UDim2.new(0.5, -105, 0, 2)
    lbl.BackgroundColor3 = Color3.fromRGB(0, 0, 0)
    lbl.BackgroundTransparency = 0.15
    lbl.BorderSizePixel = 1
    lbl.BorderColor3 = Color3.fromRGB(255, 255, 255)
    lbl.Font = Enum.Font.GothamBold
    lbl.TextSize = 11
    lbl.TextColor3 = Color3.fromRGB(255, 255, 255)
    lbl.TextTruncate = Enum.TextTruncate.AtEnd
    lbl.Text = "XUANTAM REJON | " .. lp.Name
    lbl.Parent = sg

    local corner = Instance.new("UICorner")
    corner.CornerRadius = UDim.new(0, 4)
    corner.Parent = lbl
end)
"""

# ==================== LUA 3: PEAK HEADLESS v8.3 (ULTRA RAM & CPU OPTIMIZER) ====================
LUA_HEADLESS_SCRIPT = r"""--!optimize 2
-- XUANTAM REJON: Peak Headless v8.3 (Zero-Thrash RAM-First + Budgeted Queue Strip + PotatoMode)
local HEADLESS_CFG_SIG = "xuantam_v83_12_8_192_opt118"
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
        for _, k in ipairs({ "__XUANTAM_HEADLESS_EXTRA_CONNS", "__XUANTAM_HEADLESS_PLAYER_CONNS", "__XUANTAM_HEADLESS_ANIM_CONNS" }) do
            local t = g[k]
            if type(t) == "table" then
                for _, c in pairs(t) do pcall(function() c:Disconnect() end) end
            end
            g[k] = nil
        end
        if type(g.__XUANTAM_DISABLED_SCRIPTS) == "table" then
            for _, s in ipairs(g.__XUANTAM_DISABLED_SCRIPTS) do
                pcall(function() if s and s.Parent then s.Disabled = false end end)
            end
            g.__XUANTAM_DISABLED_SCRIPTS = {}
        end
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
        g.__XUANTAM_MUTED_WORLDFX = {}
        if type(g.__XUANTAM_HEADLESS_FX_STUBS) == "table" then
            for _, sc in pairs(g.__XUANTAM_HEADLESS_FX_STUBS) do pcall(function() sc:Disconnect() end) end
        end
        g.__XUANTAM_HEADLESS_FX_STUBS = nil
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
local TARGET_FPS_CAP = 12
local IDLE_FPS_CAP = 8
local GOVERNOR_BOOT_CLOCK = os.clock()
local fpsBoostUntil = GOVERNOR_BOOT_CLOCK + 150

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
            if pl and pl:GetAttribute("__LOADED") ~= true and (nowC - GOVERNOR_BOOT_CLOCK) < 180 then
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
    {"DFFlagDebugPauseVoxelizer", "DebugPauseVoxelizer", "true"},
    {"DFIntTextureCompositorActiveJobs", "TextureCompositorActiveJobs", "1"},
    {"DFIntPerformanceControlTextureQualityBestUtility", "PerformanceControlTextureQualityBestUtility", "-1"},
    {"DFIntCSGLevelOfDetailSwitchingDistance", "CSGLevelOfDetailSwitchingDistance", "0"},
    {"DFIntCSGLevelOfDetailSwitchingDistanceL12", "CSGLevelOfDetailSwitchingDistanceL12", "0"},
    {"DFIntCSGLevelOfDetailSwitchingDistanceL23", "CSGLevelOfDetailSwitchingDistanceL23", "0"},
    {"DFIntCSGLevelOfDetailSwitchingDistanceL34", "CSGLevelOfDetailSwitchingDistanceL34", "0"},
    {"FFlagDebugSkyGray", "DebugSkyGray", "true"},
    {"DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1"},
    {"FIntFRMMinGrassDistance", "FRMMinGrassDistance", "0"},
    {"FIntFRMMaxGrassDistance", "FRMMaxGrassDistance", "0"},
    {"FIntTaskSchedulerAutoThreadLimit", "TaskSchedulerAutoThreadLimit", "2"},
    {"DFIntTaskSchedulerTargetFps", "TaskSchedulerTargetFps", tostring(math.max(8, tonumber(TARGET_FPS_CAP) or 12))},
    {"FIntTaskSchedulerThreadMin", "TaskSchedulerThreadMin", "1"},
    {"DFIntDebugDynamicRenderKiloPixels", "DebugDynamicRenderKiloPixels", "16"},
    {"DFIntMaxFrameBufferSize", "MaxFrameBufferSize", "1"},
    {"FIntRenderLocalLightUpdatesMax", "RenderLocalLightUpdatesMax", "0"},
    {"FIntRenderLocalLightUpdatesMin", "RenderLocalLightUpdatesMin", "0"},
    {"DFIntHttpCacheCleanMinFilesRequired", "HttpCacheCleanMinFilesRequired", "1"},
    {"DFIntHttpCacheCleanMaxFilesToKeep", "HttpCacheCleanMaxFilesToKeep", "1"},
    {"DFIntHttpCacheAsyncWriterMaxPendingSize", "HttpCacheAsyncWriterMaxPendingSize", "1048576"},
    {"DFIntHttpCacheCleanScheduleAfterMs", "HttpCacheCleanScheduleAfterMs", "30000"},
    {"DFIntHttpCurlMaxCachedHandlesPerHost", "HttpCurlMaxCachedHandlesPerHost", "2"},
    {"DFIntHttpCurlConnectionCacheSize", "HttpCurlConnectionCacheSize", "4"},
    {"FIntGrassMovementReducedMotionFactor", "GrassMovementReducedMotionFactor", "0"},
    {"DFIntBatchThumbnailResultsSizeCap", "BatchThumbnailResultsSizeCap", "1"},
    {"DFIntContentProviderPreloadHangTelemetryHundredthsPercentage", "ContentProviderPreloadHangTelemetryHundredthsPercentage", "0"},
    {"FIntRenderMaxShadowAtlasUsageBeforeDownscale", "RenderMaxShadowAtlasUsageBeforeDownscale", "0"},
    {"FIntDebugForceMSAASamples", "DebugForceMSAASamples", "0"},
    {"FIntTerrainOTAMaxTextureSize", "TerrainOTAMaxTextureSize", "4"},
    {"FIntRenderLocalLightFadeInMs", "RenderLocalLightFadeInMs", "0"},
    {"DFIntTextureCompositorLowResFactor", "TextureCompositorLowResFactor", "4"},
    {"FFlagTextureCompositorEagerRebake", "TextureCompositorEagerRebake", "false"},
    {"FIntDebugTextureManagerSkipMips", "DebugTextureManagerSkipMips", "8"},
    {"DFIntDebugLimitMinTextureResolutionWhenSkipMips", "DebugLimitMinTextureResolutionWhenSkipMips", "8"},
    {"FIntTerrainArraySliceSize", "TerrainArraySliceSize", "0"},
    {"DFIntAssetPreloading", "AssetPreloading", "0"},
    {"DFIntNumAssetsMaxToPreload", "NumAssetsMaxToPreload", "0"},
    {"DFIntMaxMissedWorldStepsRemembered", "MaxMissedWorldStepsRemembered", "1"},
    {"DFFlagDisableDPIScale", "DisableDPIScale", "true"},
    {"FIntRenderMeshOptimizeVertexBuffer", "RenderMeshOptimizeVertexBuffer", "1"},
    {"FFlagVideoCaptureServiceEnabled", "VideoCaptureServiceEnabled", "false"},
    {"FIntGraphicsOptimizationModeFRMFrameRateTarget", "GraphicsOptimizationModeFRMFrameRateTarget", "1"},
    {"FIntGraphicsOptimizationModeMaxFrameTimeTargetMs", "GraphicsOptimizationModeMaxFrameTimeTargetMs", "1000"},
    {"DFIntGraphicsOptimizationModePerformanceScalePercent", "GraphicsOptimizationModePerformanceScalePercent", "10"},
    {"FFlagFastGPULightCulling3", "FastGPULightCulling3", "true"},
    {"FFlagUserSoundsUseRelativeVelocity2", "UserSoundsUseRelativeVelocity2", "true"},
    {"FFlagEnableInGameMenuChrome", "EnableInGameMenuChrome", "false"},
    {"FFlagEnableInGameMenuModernization", "EnableInGameMenuModernization", "false"},
    {"FFlagEnableBubbleChatFromChatService", "EnableBubbleChatFromChatService", "false"},
    {"DFIntRenderClampRoughnessMax", "RenderClampRoughnessMax", "0"},
    {"DFIntClusterCompressionLevel", "ClusterCompressionLevel", "0"},
    {"DFIntClientLightingTechnologyChangedTelemetryHundredthsPercent", "ClientLightingTechnologyChangedTelemetryHundredthsPercent", "0"},
    {"DFIntMemoryUtilityCurveTotalMemoryReserve", "MemoryUtilityCurveTotalMemoryReserve", "1800000000"},
    {"DFIntInitialAudioAssetCacheSize", "InitialAudioAssetCacheSize", "4000000"},
    {"DFIntPerformanceControlSoundCacheFixedHeadroomMB", "PerformanceControlSoundCacheFixedHeadroomMB", "1"},
    {"DFIntFontSubsystemEvictionThresholdMs", "FontSubsystemEvictionThresholdMs", "10000"},
    {"DFIntWrapContentProviderHotCacheSize", "WrapContentProviderHotCacheSize", "262144"},
    {"FIntWrapContentProviderMaxBundleCount", "WrapContentProviderMaxBundleCount", "2"},
    {"FIntVulkanAllocatorMaxPooledAllocationKB", "VulkanAllocatorMaxPooledAllocationKB", "32"},
    {"FIntLuauGcGoal", "LuauGcGoal", "105"},
    {"FIntLuauGcGoalStartup", "LuauGcGoalStartup", "140"},
    {"FIntLuauGcStartupWorkingSetMb", "LuauGcStartupWorkingSetMb", "32"},
    {"DFIntLuauGcStepMul", "LuauGcStepMul", "350"},
    {"DFIntLuauGcStepSizeKb", "LuauGcStepSizeKb", "16"},
    {"FIntMeshContentProviderForceCacheSize", "MeshContentProviderForceCacheSize", "4194304"},
    {"FIntDefaultMeshCacheSizeMB", "DefaultMeshCacheSizeMB", "2"},
    {"FIntSmoothClusterTaskQueueMaxParallelTasks", "SmoothClusterTaskQueueMaxParallelTasks", "1"},
    {"DFIntNetworkStreamingGCMaxMicroSecondLimit", "NetworkStreamingGCMaxMicroSecondLimit", "8000"},
    {"DFIntNetworkStreamingGCUrgentMaxMicroSecondLimit", "NetworkStreamingGCUrgentMaxMicroSecondLimit", "12000"},
    {"DFIntStreamJobNOUVolumeCap", "StreamJobNOUVolumeCap", "1500"},
    {"DFIntStreamJobNOUVolumeLengthCap", "StreamJobNOUVolumeLengthCap", "64"},
    {"DFIntMaxClientSimulationRadius", "MaxClientSimulationRadius", "200"},
    {"DFIntMaxProcessPacketsStepsPerCyclic", "MaxProcessPacketsStepsPerCyclic", "20"},
    {"DFIntMaxProcessPacketsStepsAccumulated", "MaxProcessPacketsStepsAccumulated", "60"},
    {"DFIntMaxProcessPacketsJobScaling", "MaxProcessPacketsJobScaling", "20"},
    {"DFIntClientPacketMaxDelayMs", "ClientPacketMaxDelayMs", "30"},
    {"DFIntRakNetResendRttMultiple", "RakNetResendRttMultiple", "2"},
    {"DFIntMaxFramesToSend", "MaxFramesToSend", "4"},
    {"DFIntWaitOnRecvFromLoopEndedMS", "WaitOnRecvFromLoopEndedMS", "1500"},
    {"DFIntWaitOnUpdateNetworkLoopEndedMS", "WaitOnUpdateNetworkLoopEndedMS", "1500"},
    {"DFIntWorldStepMax", "WorldStepMax", "4"},
    {"DFIntInterpolationNumParallelTasks", "InterpolationNumParallelTasks", "2"},
    {"FFlagAdServiceEnabled", "AdServiceEnabled", "false"},
    {"FFlagEnableExperienceNotificationOptInPrompt", "EnableExperienceNotificationOptInPrompt", "false"},
    {"FFlagEnableChromeAudioFocusManagement", "EnableChromeAudioFocusManagement", "false"},
    {"DFIntTrackCountryRegionAPIHundredthsPercent", "TrackCountryRegionAPIHundredthsPercent", "0"},
    {"DFIntHttpInfluxHundredthsPercentage", "HttpInfluxHundredthsPercentage", "0"},
    {"FFlagAnimationClipMemCacheEnabled", "AnimationClipMemCacheEnabled", "false"},
    {"FFlagRenderDebugCheckThreading2", "RenderDebugCheckThreading2", "false"},
    {"FFlagDebugCheckRenderThreading", "DebugCheckRenderThreading", "false"},
    {"FFlagEnableInGameMenuDurationLogger", "EnableInGameMenuDurationLogger", "false"},
    {"FFlagEnablePreferredTextSizeGuiService", "EnablePreferredTextSizeGuiService", "false"},
    {"FFlagEnableMaterialGenerator", "EnableMaterialGenerator", "false"},
    {"FFlagEnablePerfAudioCollection", "EnablePerfAudioCollection", "false"},
    {"FFlagRenderNoLowFrmBloom", "RenderNoLowFrmBloom", "true"},
    {"FFlagRenderAllocateShadowMapResourcesOnDemand2", "RenderAllocateShadowMapResourcesOnDemand2", "true"},
    {"FIntRenderShadowMapDepthCacheMemLimit", "RenderShadowMapDepthCacheMemLimit", "524288"},
    {"FIntRenderShadowMapDepthCacheMinNodes", "RenderShadowMapDepthCacheMinNodes", "1"},
    {"FIntGraphicsVulkanARMVaryingBufferMb", "GraphicsVulkanARMVaryingBufferMb", "32"},
    {"FFlagRenderReleaseDeviceCacheOnGarbageCollect", "RenderReleaseDeviceCacheOnGarbageCollect", "true"},
    {"FFlagGpuGeometryManagerSizeBucketing", "GpuGeometryManagerSizeBucketing", "true"},
    {"FFlagVulkanCompressedTextureAliasing", "VulkanCompressedTextureAliasing", "true"},
    {"DFIntUITextureHighMaxTotalTextureMemoryMB", "UITextureHighMaxTotalTextureMemoryMB", "12"},
    {"DFIntUITextureMediumMaxTotalTextureMemoryMB", "UITextureMediumMaxTotalTextureMemoryMB", "8"},
    {"DFIntUITextureLowMaxTotalTextureMemoryMB", "UITextureLowMaxTotalTextureMemoryMB", "4"},
    {"DFIntUITextureHighMaxSingleTextureMemoryMB", "UITextureHighMaxSingleTextureMemoryMB", "2"},
    {"DFIntUITextureHighMaxRenderTextureSize", "UITextureHighMaxRenderTextureSize", "512"},
    {"DFIntUITextureLowMaxRenderTextureSize", "UITextureLowMaxRenderTextureSize", "256"},
    {"DFIntUITextureGCFrameCount", "UITextureGCFrameCount", "10"},
    {"DFIntUIGradientCacheResolution", "UIGradientCacheResolution", "64"},
    {"FFlagCanvasGroupSkipCacheForDefaults", "CanvasGroupSkipCacheForDefaults", "true"},
    {"FFlagCanvasGroupSkipCacheOrphansTexture2", "CanvasGroupSkipCacheOrphansTexture2", "true"},
    {"DFFlagCanvasGroupIndividualDrawWhenOOM", "CanvasGroupIndividualDrawWhenOOM", "true"},
    {"FIntLuauGcGoalCore", "LuauGcGoalCore", "105"},
    {"FIntLuauGcGoalNormal", "LuauGcGoalNormal", "105"},
    {"DFIntRenderTextureTargetPercentUsageOfRam", "RenderTextureTargetPercentUsageOfRam", "10"},
    {"DFIntRenderTextureMipBias", "RenderTextureMipBias", "4"},
    {"DFIntRenderMeshLodMinBudgetMB", "RenderMeshLodMinBudgetMB", "4"},
    {"DFIntRenderPostFxBasePixelCount", "RenderPostFxBasePixelCount", "65536"},
    {"DFFlagDebugContentProviderSkipPreloadFromTextureManager", "DebugContentProviderSkipPreloadFromTextureManager", "true"},
    {"FFlagRenderParticlesCapNonVisibleEmission", "RenderParticlesCapNonVisibleEmission", "true"},
    {"FFlagRenderParticlesNonVisibleSimBudget", "RenderParticlesNonVisibleSimBudget", "true"},
    {"DFIntRenderParticlesNonVisibleSimBudgetMicros", "RenderParticlesNonVisibleSimBudgetMicros", "50"},
    {"FIntFMODSoundChannels", "FMODSoundChannels", "32"},
    {"DFIntMinAudibleSoundChannels", "MinAudibleSoundChannels", "1"},
    {"DFIntMaxAudibleSoundChannels", "MaxAudibleSoundChannels", "4"},
    {"FIntSoundCacheMinBudgetMB", "SoundCacheMinBudgetMB", "1"},
    {"FIntSoundLowMemoryCacheFloorMB", "SoundLowMemoryCacheFloorMB", "1"},
    {"FIntAudioMetadataCacheSizeKB", "AudioMetadataCacheSizeKB", "32"},
    {"DFIntMinSoundStreamSizeBytes", "MinSoundStreamSizeBytes", "65536"},
    {"FIntAnimationClipCacheBytes", "AnimationClipCacheBytes", "4194304"},
    {"FIntAnimationClipPlaybackFrozenCacheBytes", "AnimationClipPlaybackFrozenCacheBytes", "1048576"},
    {"FIntAnimationClipFullCacheEntries", "AnimationClipFullCacheEntries", "16"},
    {"DFIntAnimationLodCleanupIntervalSeconds", "AnimationLodCleanupIntervalSeconds", "5"},
    {"DFIntTerrainGpuMeshMemoryTargetMib", "TerrainGpuMeshMemoryTargetMib", "4"},
    {"DFIntTerrain_UnpackOnDemand_MinCachedChunks", "Terrain_UnpackOnDemand_MinCachedChunks", "8"},
    {"FIntSmoothTerrainPhysicsCacheSize", "SmoothTerrainPhysicsCacheSize", "1048576"},
    {"DFFlagStreamingUnsubscribedTerrainGCEveryStep", "StreamingUnsubscribedTerrainGCEveryStep", "true"},
    {"FFlagStreamingIntermediateTerrainLODGC", "StreamingIntermediateTerrainLODGC", "true"},
    {"DFIntVoxelGridChunkCacheSoftCap", "VoxelGridChunkCacheSoftCap", "64"},
    {"DFIntVoxelGridChunkCacherHardCap", "VoxelGridChunkCacherHardCap", "128"},
    {"DFIntComposeDecalCacheMaxSize", "ComposeDecalCacheMaxSize", "16"},
    {"DFIntMemCacheMaxCapacityMB", "MemCacheMaxCapacityMB", "2"},
    {"FFlagHttpCacheForcedAssetEviction", "HttpCacheForcedAssetEviction", "true"},
    {"FIntPhysicsSolverCollisionPoolBucketSize", "PhysicsSolverCollisionPoolBucketSize", "512"},
    {"FFlagFixTextureCompositorFramebufferManagement2", "FixTextureCompositorFramebufferManagement2", "true"},
    {"DFIntMaxCompressedStreamsMemory", "MaxCompressedStreamsMemory", "33554432"},
    {"DFIntNetworkStreamingGCMaxMicroSecondLimitPartsModels", "NetworkStreamingGCMaxMicroSecondLimitPartsModels", "12000"},
    {"DFIntNetworkStreamingGCUrgentMaxMicroSecondLimitPartsModels", "NetworkStreamingGCUrgentMaxMicroSecondLimitPartsModels", "20000"},
    {"DFIntPhysicsStepLimitMaxFPS", "PhysicsStepLimitMaxFPS", "30"},
    {"DFIntPhysicsStepLimitDutyPercent", "PhysicsStepLimitDutyPercent", "60"},
    {"DFIntVoxelJobManagerRenderThreadJobTimeMicroSeconds", "VoxelJobManagerRenderThreadJobTimeMicroSeconds", "500"},
    {"DFFlagRakNetCapSplitPacketAllocation", "RakNetCapSplitPacketAllocation", "true"},
    {"DFFlagRakNetLimitReceiveQueue", "RakNetLimitReceiveQueue", "true"},
    {"DFFlagRakNetEnsureAckSendLoopIsFinite", "RakNetEnsureAckSendLoopIsFinite", "true"},
    {"DFFlagRakNetDetectRecvThreadOverload", "RakNetDetectRecvThreadOverload", "true"},
    {"FIntCoreGlyphAtlasSize", "CoreGlyphAtlasSize", "512"},
    {"DFIntFontSubsystemEvictionMaxFrameDeltaMs", "FontSubsystemEvictionMaxFrameDeltaMs", "1000"},
    {"DFIntHttpCacheCleanCheckAfterKB", "HttpCacheCleanCheckAfterKB", "16384"},
    {"DFIntHttpCacheEntryUseMmapSizeThresholdBytes", "HttpCacheEntryUseMmapSizeThresholdBytes", "262144"},
    {"FIntTaskSchedulerMaxTempArenaSizeBytes", "TaskSchedulerMaxTempArenaSizeBytes", "131072"},
    {"DFIntUITextureHighMaxFrameJobCount", "UITextureHighMaxFrameJobCount", "2"},
    {"DFIntUITextureLowMaxFrameJobCount", "UITextureLowMaxFrameJobCount", "1"},
    {"DFIntUITextureMediumMaxSingleTextureMemoryMB", "UITextureMediumMaxSingleTextureMemoryMB", "2"},
    {"DFIntDynamicTextureManagerPrepareBudgetMicroSeconds", "DynamicTextureManagerPrepareBudgetMicroSeconds", "250"},
    {"DFIntSseClientMaxFrameBufferKB", "SseClientMaxFrameBufferKB", "64"},
    {"DFFlagPerformanceControlLowPowerTextureQualityEnabled", "PerformanceControlLowPowerTextureQualityEnabled", "true"},
    {"DFIntPerformanceControlLowPowerTextureQualityPercent", "PerformanceControlLowPowerTextureQualityPercent", "25"},
    {"DFIntAnimationLodThrottleMaxFramesToSkip", "AnimationLodThrottleMaxFramesToSkip", "60"},
    {"DFIntAnimationParallelTimeBudgetUs", "AnimationParallelTimeBudgetUs", "250"},
    {"DFIntMaxLoadableAudioChannelCount", "MaxLoadableAudioChannelCount", "2"},
    {"FIntDefaultAudioDecodeBufferSizeMs", "DefaultAudioDecodeBufferSizeMs", "100"},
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
        game:GetService("RunService"):Set3dRenderingEnabled(not DISABLE_3D_RENDER)
    end)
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
            pcall(sethiddenproperty, ws, "FluidForces", Enum.FluidForces.Default)
            pcall(sethiddenproperty, ws, "RenderingCacheOptimizations", Enum.RenderingCacheOptimizationMode.Enabled)
            pcall(sethiddenproperty, ws, "PlayerCharacterDestroyBehavior", Enum.PlayerCharacterDestroyBehavior.Enabled)
        end
        pcall(function() lt.PrioritizeLightingQuality = false end)
        pcall(function()
            lt.EnvironmentDiffuseScale = 0
            lt.EnvironmentSpecularScale = 0
            lt.ShadowSoftness = 0
        end)
        pcall(function() ws.GlobalWind = Vector3.zero end)
        pcall(function() ws.AirDensity = 0 end)
        if ws.StreamingEnabled then
            local tgtR, minR = 192, 96
            pcall(function() tgtR = math.min(tgtR, ws.StreamingTargetRadius) end)
            pcall(function() minR = math.min(minR, ws.StreamingMinRadius, tgtR) end)
            pcall(function() ws.StreamingMinRadius = minR end)
            pcall(function() ws.StreamingTargetRadius = tgtR end)
            if sethiddenproperty then
                pcall(sethiddenproperty, ws, "StreamingMinRadius", minR)
                pcall(sethiddenproperty, ws, "StreamingTargetRadius", tgtR)
            end
        end
    end)
    pcall(function()
        local stg = game:GetService("StarterGui")
        stg:SetCoreGuiEnabled(Enum.CoreGuiType.All, false)
        pcall(function() stg:SetCore("BadgesNotificationsActive", false) end)
        pcall(function() stg:SetCore("PointsNotificationsActive", false) end)
        pcall(function() stg:SetCore("ChatActive", false) end)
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
        local gs = game:GetService("GuiService")
        if gs then
            gs.AutoSelectGuiEnabled = false
            pcall(function() gs.GuiNavigationEnabled = false end)
            gs.TouchControlsEnabled = not DISABLE_3D_RENDER
        end
    end)
    pcall(function()
        local chatSvc = game:GetService("Chat")
        if chatSvc then chatSvc.BubbleChatEnabled = false end
    end)
    pcall(function()
        local ss = game:GetService("SoundService")
        if ss then
            pcall(function() ss.AmbientReverb = Enum.ReverbType.NoReverb end)
            pcall(function() ss.DopplerScale = 0 end)
            pcall(function() ss.RolloffScale = 0 end)
        end
    end)
end

applyFastFlags()
applyEngineCaps()

local PS99_RUNTIME_MUTE_GUIS = {
    ["GUIFX Holder"] = true, ["WelcomeBackFlyLayer"] = true, ["EggOpenAnimation"] = true,
    ["ArrowHolder"] = true, ["RandomDrops"] = true, ["GoalsSide"] = true,
    ["MainLeft"] = true, ["ProgressBars"] = true, ["Notifications"] = true,
    ["Tutorial"] = true, ["DummyGui"] = true, ["IslandChanged"] = true,
    ["RankUp"] = true, ["MasteryPerk"] = true, ["Rebirth"] = true,
    ["_PETMODELS"] = true, ["ExclusiveShop"] = true, ["Inventory"] = true,
    ["_MACHINES"] = true, ["Guilds"] = true, ["Rank"] = true,
    ["Leagues"] = true, ["_INSTANCES"] = true, ["_MISC"] = true,
    ["EventPass"] = true, ["InventorySelect"] = true, ["PaidPowerup"] = true,
    ["TradeWindow"] = true, ["ExclusiveRaffle"] = true, ["FeastPass"] = true,
    ["WagerWindow"] = true, ["Enchants"] = true, ["Mastery"] = true,
    ["Ultimates"] = true, ["TeleportMap"] = true, ["BoothHistory"] = true,
    ["SecurityPin"] = true, ["Message"] = true, ["BoothPrompt"] = true,
    ["FarmInventory"] = true, ["Box"] = true, ["FreePet"] = true,
    ["PlayerProfile"] = true, ["LoginStreak"] = true, ["InviteFriends"] = true,
    ["TradeHistory"] = true, ["Settings"] = true, ["LuckyBlockDeal"] = true,
    ["FantasypackDeal"] = true, ["StarterpackDeal"] = true, ["Changelog"] = true,
    ["RaidSummary"] = true, ["GrinchRaidSummary"] = true, ["Keybinds"] = true,
    ["FarmingGoalsSide"] = true, ["Goal"] = true, ["FarmMessage"] = true,
    ["WelcomeBack"] = true, ["WelcomeBackIntro"] = true, ["HatchSettings"] = true,
    ["RebirthDetails"] = true, ["MainMobile"] = true, ["WelcomeBackReveal"] = true,
}

task.spawn(function()
    local Stats = game:GetService("Stats")
    if not game:IsLoaded() then game.Loaded:Wait() end
    applyEngineCaps()

    local Players = game:GetService("Players")
    local RunService = game:GetService("RunService")
    local Lighting = game:GetService("Lighting")
    local Workspace = game:GetService("Workspace")
    local ReplicatedStorage = game:GetService("ReplicatedStorage")
    local SoundService = game:GetService("SoundService")
    local TweenService = game:GetService("TweenService")
    local Debris = game:GetService("Debris")

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end
    local tChar = os.time()
    while not lp.Character and (os.time() - tChar) < 5 do
        task.wait(0.25)
    end
    task.wait(2.0)

    local CoreGuiSvc = game:GetService("CoreGui")
    local hiddenUiRoot = nil
    if gethui then
        local okH, hui = pcall(gethui)
        if okH and typeof(hui) == "Instance" then hiddenUiRoot = hui end
    end

    local function isTweenCollapsible(obj, props)
        if obj:IsA("ValueBase") or obj:IsA("Camera") or obj:IsA("Humanoid") then return false end
        if obj:IsA("Seat") or obj:IsA("VehicleSeat") or obj:IsA("BodyMover") or obj:IsA("Constraint") then return false end
        if obj.Name == "HumanoidRootPart" then return false end
        local ch = Players.LocalPlayer and Players.LocalPlayer.Character
        if ch and (obj == ch or obj:IsDescendantOf(ch)) then return false end
        if obj:IsDescendantOf(CoreGuiSvc) then return false end
        if hiddenUiRoot and obj:IsDescendantOf(hiddenUiRoot) then return false end
        if type(props) == "table" and (props.CFrame ~= nil or props.Position ~= nil or props.WorldPivot ~= nil) then
            if obj:IsA("BasePart") or obj:IsA("Model") then
                local debF = Workspace:FindFirstChild("__DEBRIS")
                local thF = Workspace:FindFirstChild("__THINGS")
                if not ((debF and obj:IsDescendantOf(debF)) or (thF and obj:IsDescendantOf(thF))) then
                    return false
                end
            end
        end
        return true
    end

    if getgenv then getgenv().__XUANTAM_TWEEN_COLLAPSIBLE = isTweenCollapsible end
    if hookfunction and newcclosure and getgenv and not getgenv().__XUANTAM_TWEEN_HOOKED then
        getgenv().__XUANTAM_TWEEN_HOOKED = true
        pcall(function()
            local COLLAPSED_TWEEN_INFO = TweenInfo.new(0.001, Enum.EasingStyle.Linear, Enum.EasingDirection.Out, 0, false, 0)
            local origCreate
            origCreate = hookfunction(TweenService.Create, newcclosure(function(self, obj, info, props, ...)
                if getgenv and getgenv().__XUANTAM_HEADLESS_ACTIVE and typeof(info) == "TweenInfo" and typeof(obj) == "Instance" then
                    local chk = getgenv().__XUANTAM_TWEEN_COLLAPSIBLE or isTweenCollapsible
                    local okC, collapse = pcall(chk, obj, props)
                    if okC and collapse and (info.Time > 0.01 or info.RepeatCount ~= 0) then
                        info = COLLAPSED_TWEEN_INFO
                    end
                end
                return origCreate(self, obj, info, props, ...)
            end))
        end)
        pcall(function()
            local origAddItem
            local debrisFolderRef = nil
            origAddItem = hookfunction(Debris.AddItem, newcclosure(function(self, item, lifetime, ...)
                if getgenv and getgenv().__XUANTAM_HEADLESS_ACTIVE and typeof(item) == "Instance" then
                    local ch = Players.LocalPlayer and Players.LocalPlayer.Character
                    local isLocalChar = ch and (item == ch or item:IsDescendantOf(ch))
                    if not isLocalChar then
                        local iName = item.Name
                        if not iName:find("SafeFloor", 1, true) and iName ~= "Medium" and iName ~= "Small" and iName ~= "Large" and not iName:find("Arrow", 1, true) then
                            local isPureFx = item:IsA("ParticleEmitter") or item:IsA("Sound")
                                or item:IsA("Explosion") or item:IsA("BillboardGui") or item:IsA("SurfaceGui")
                                or item:IsA("Beam") or item:IsA("Trail") or item:IsA("Light")
                            local debF = debrisFolderRef
                            if not debF or not debF.Parent then
                                debF = Workspace:FindFirstChild("__DEBRIS")
                                debrisFolderRef = debF
                            end
                            local inDebris = debF and item:IsDescendantOf(debF)
                            if isPureFx or inDebris then
                                local lt = tonumber(lifetime) or 0
                                if lt > 0.05 then lifetime = 0.05 end
                            end
                        end
                    end
                end
                return origAddItem(self, item, lifetime, ...)
            end))
        end)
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
        "contest", "gift", "wild", "cocoa",
        "mysterystorecmds", "buffcmds", "flexibleflagcmds", "foreverpacks", "hoverboard",
    }

    local function matchesAny(str, list)
        local low = string.lower(tostring(str or ""))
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

    local HARD_PROTECT = {
        "handshake", "anticheat", "anti-cheat", "antiafk", "anti afk", "antiidle", "idled", "kick", "ping",
        "replicat", "loader", "remote", "network", "teleport", "heartbeatcheck",
        "library.functions.adddebris", "adddebris",
        "mysterystorecmds.swap", "mysterystorecmds.pad", "mysterystorecmds.boxdropfx",
    }

    local function isProtectedCore(str)
        local low = string.lower(relPath(str))
        for _, hp in ipairs(HARD_PROTECT) do
            if low:find(hp, 1, true) then return true end
        end
        if low:find("eggopening", 1, true) or low:find("egg opening", 1, true) then return false end
        if low:find("worldfx", 1, true) or low:find("guifx", 1, true) or low:find("ultimates hud", 1, true) then return false end
        if low:find("notificationcmds.notificationinstance", 1, true)
            or low:find("coinsounds", 1, true) or low:find("breakprofiler", 1, true) then
            return false
        end
        if low:find("turkeyfx", 1, true) or low:find("pumpkintycooncmds.shore", 1, true) or low:find("join event sidebar", 1, true) then
            return false
        end
        if low:find("dynamicthumbstick", 1, true) or low:find("touchjump", 1, true) or low:find("cameramodule", 1, true) or low:find("player statues", 1, true) then
            return false
        end
        if low:find("controlmodule", 1, true) then return true end
        return matchesAny(low, CORE_WHITELIST)
    end

    local function isPs99Game()
        local lib = ReplicatedStorage:FindFirstChild("Library")
        return lib ~= nil and (lib:FindFirstChild("Variables") ~= nil or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables") ~= nil))
    end

    local PROTECTED_GUI_KEYWORDS = {
        "xuantam", "kaitun", "dashboard", "hub", "delta",
        "fluent", "rayfield", "orion", "windui", "linoria", "maclib",
        "eblans", "luarmor", "redz", "hoho", "banana", "speedhub",
    }

    local function isProtectedGui(sg)
        if not sg then return true end
        local n = sg.Name
        if n == "XuantamTabLabel" or n == "XuantamNo3dBackdrop" or n == "Main" or n == "Kaitun_Dashboard_UI" then
            return true
        end
        local low = string.lower(n)
        for _, kw in ipairs(PROTECTED_GUI_KEYWORDS) do
            if low:find(kw, 1, true) ~= nil then return true end
        end
        local okDyn, isDyn = pcall(function()
            if n == "_FullscreenTestGui" or n == "_DeviceTestGui" then return false end
            local isPs99 = isPs99Game()
            if isPs99 and PS99_RUNTIME_MUTE_GUIS[n] then return false end
            local stg = game:GetService("StarterGui")
            if stg and stg:FindFirstChild(n) ~= nil then
                if n ~= "ScreenGui" or sg:FindFirstChildWhichIsA("LocalScript", true) ~= nil then
                    return false
                end
            end
            local rsA = ReplicatedStorage:FindFirstChild("Assets")
            local rsUi = rsA and rsA:FindFirstChild("UI")
            if rsUi and rsUi:FindFirstChild(n) ~= nil then return false end
            if not isPs99 then return true end
            return sg:FindFirstChildWhichIsA("LocalScript", true) == nil
        end)
        return okDyn and isDyn == true
    end

    local scriptVerdictCache = {}
    local function pruneDeadInstanceKeys(tbl)
        for inst in pairs(tbl) do
            if not inst or not inst.Parent then tbl[inst] = nil end
        end
    end

    local function disableVisualLocalScripts()
        pruneDeadInstanceKeys(scriptVerdictCache)
        local disabledScripts = (getgenv and getgenv().__XUANTAM_DISABLED_SCRIPTS) or {}
        if getgenv then getgenv().__XUANTAM_DISABLED_SCRIPTS = disabledScripts end
        local kept, seen = {}, {}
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
        if getgenv then getgenv().__XUANTAM_DISABLED_SCRIPTS = kept end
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

    local RENDER_STEP_KEEP = {
        "controlmodule", "playerpet", "custompet", "breakablefrontend",
        "hoverboard", "autofarm", "auto farm", "auto tapper", "auto hatch", "autobreak",
        "orbcmds", "lootbag", "tradingcmds", "trade", "combat", "weapon", "tool", "aim",
        "movement", "character", "controller", "mysterystorecmds",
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

    local function isProtectedRenderLoop(str)
        local low = string.lower(relPath(str))
        if low:find("scripts.guis.teleport map", 1, true) or low:find("scripts.guis.trade notification", 1, true) then
            return false
        end
        for _, hp in ipairs(HARD_PROTECT) do
            if low:find(hp, 1, true) then return true end
        end
        if low:find("eggopening", 1, true) or low:find("egg opening", 1, true) then return false end
        if low:find("dynamicthumbstick", 1, true) or low:find("touchthumbstick", 1, true) then return false end
        if low:find("worldfx", 1, true) or low:find("guifx", 1, true) or low:find("ultimates hud", 1, true) then return false end
        if low:find("notificationcmds.notificationinstance", 1, true) or low:find("coinsounds", 1, true) or low:find("breakprofiler", 1, true) then
            return false
        end
        return matchesAny(low, RENDER_STEP_KEEP)
    end

    local visualLoopsDisabled = 0
    local function pruneVisualRenderLoops()
        if not getconnections then return end
        local isPs99 = isPs99Game()

        local function scanSignal(sig, requireVisualName)
            if not sig then return end
            local okC, conns = pcall(getconnections, sig)
            if not okC or not conns then return end
            for _, c in ipairs(conns) do
                pcall(function()
                    if not c then return end
                    local fn = c.Function
                    if not fn then return end
                    if iscclosure and iscclosure(fn) then return end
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
                    local isRenderSig = (requireVisualName == "render")
                    local keepLoop = (isRenderSig and DISABLE_3D_RENDER) and isProtectedRenderLoop(rel) or isProtectedCore(rel)
                    if keepLoop then
                        if not c.Enabled then pcall(function() c:Enable() end) end
                        return
                    end
                    if not c.Enabled then return end
                    if isRenderSig then
                        if not isPs99 then
                            if not DISABLE_3D_RENDER or not matchesAny(rel, RENDER_3D_ON_PATTERNS) then return end
                        else
                            local rPats = DISABLE_3D_RENDER and RENDER_ONLY_PATTERNS or RENDER_3D_ON_PATTERNS
                            if not (matchesAny(rel, VISUAL_PATTERNS) or matchesAny(rel, rPats)) then return end
                        end
                    elseif requireVisualName then
                        if not isPs99 or not matchesAny(rel, VISUAL_PATTERNS) then return end
                    end
                    c:Disable()
                    visualLoopsDisabled += 1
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

    local REMOTE_FX_PATTERNS = {
        "vfx", "fx", "effect", "sound", "audio", "music", "particle", "notification",
        "popup", "camerashake", "screenshake", "firework", "confetti", "toast", "banner", "explosion",
    }
    local REMOTE_KEEP_PATTERNS = {
        "breakable", "orb", "lootbag", "egg", "pet", "trade", "mail", "currency", "item", "inventory", "teleport",
        "zone", "instance", "damage", "reward", "hatch", "quest", "rank", "booth", "claim",
    }
    local PS99_EXACT_FX_REMOTES = {
        ["TNT_Animate"] = true, ["Pets_ReplicateChanges"] = true, ["Breakables_UpdatePets"] = true,
        ["Breakables_Bonus"] = true, ["Breakables_DestroyEffect"] = true, ["Enchant_Equip_Animation"] = true,
        ["Random Events: Coin Jar Data"] = true, ["Fruits: Activated"] = true, ["Potions: Activated"] = true,
        ["Potions: Particles"] = true, ["XPPotions: Particles"] = true, ["New Machine VFX"] = true,
        ["Magic Orbs: Fire"] = true, ["Lootbags_Effect"] = true, ["Gold Machine: Activate"] = true,
        ["Rainbow Machine: Activate"] = true, ["Eggs_PlayOpenAnimation"] = true,
    }
    local function SHARED_FX_NOOP() end
    local fxRemoteCache, fxNetWatched, fxNetDirty = nil, nil, true
    local fxNetWatchConn = nil

    local function muteVisualRemoteListeners()
        if not getconnections then return end
        pcall(function()
            local isPs99 = isPs99Game()
            if not isPs99 then return end
            local netFolder = ReplicatedStorage:FindFirstChild("Network")
            if netFolder and fxNetWatched ~= netFolder then
                fxNetWatched = netFolder
                fxNetDirty = true
                if fxNetWatchConn then pcall(function() fxNetWatchConn:Disconnect() end) end
                fxNetWatchConn = netFolder.ChildAdded:Connect(function(ch)
                    if not isCurrentRun() then return end
                    if ch and (ch:IsA("Folder") or ((ch:IsA("RemoteEvent") or ch:IsA("UnreliableRemoteEvent")) and (matchesAny(ch.Name, REMOTE_FX_PATTERNS) or PS99_EXACT_FX_REMOTES[ch.Name]))) then
                        fxNetDirty = true
                    end
                end)
                if getgenv then
                    if getgenv().__XUANTAM_HEADLESS_FX_NET_CONN then pcall(function() getgenv().__XUANTAM_HEADLESS_FX_NET_CONN:Disconnect() end) end
                    getgenv().__XUANTAM_HEADLESS_FX_NET_CONN = fxNetWatchConn
                end
            end
            if fxRemoteCache == nil or fxNetDirty then
                local target = netFolder or ReplicatedStorage
                local okD, desc = pcall(function() return target:GetDescendants() end)
                if not okD or not desc then return end
                local found = {}
                for i, inst in ipairs(desc) do
                    if not netFolder and i % 1500 == 0 then task.wait() end
                    if inst:IsA("RemoteEvent") or inst:IsA("UnreliableRemoteEvent") then
                        local exactPs99 = PS99_EXACT_FX_REMOTES[inst.Name] == true
                        if exactPs99 or (matchesAny(inst.Name, REMOTE_FX_PATTERNS) and not matchesAny(inst.Name, REMOTE_KEEP_PATTERNS)) then
                            found[#found + 1] = { inst, exactPs99 }
                        end
                    end
                end
                fxRemoteCache = found
                fxNetDirty = false
            end
            local fxStubs = (getgenv and getgenv().__XUANTAM_HEADLESS_FX_STUBS) or {}
            if getgenv then getgenv().__XUANTAM_HEADLESS_FX_STUBS = fxStubs end
            for _, entry in ipairs(fxRemoteCache) do
                local inst, exactPs99 = entry[1], entry[2]
                if inst and inst.Parent then
                    local okC, conns = pcall(getconnections, inst.OnClientEvent)
                    if okC and conns then
                        local ownStub = fxStubs[inst]
                        local disabledAny, hasActiveOther = false, false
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
                                        if exactPs99 or not isProtectedCore(relPath(src)) then
                                            c:Disable()
                                            disabledAny = true
                                            return
                                        end
                                    end
                                    hasActiveOther = true
                                end)
                            end
                        end
                        if disabledAny and not ownStub and not hasActiveOther then
                            local okStub, stub = pcall(function() return inst.OnClientEvent:Connect(SHARED_FX_NOOP) end)
                            if okStub and stub then fxStubs[inst] = stub end
                        end
                    end
                end
            end
        end)
    end

    local function safeRequire(mod, timeoutSec)
        local box = nil
        task.spawn(function() box = { pcall(require, mod) } end)
        local t0 = os.clock()
        while box == nil and (os.clock() - t0) < (timeoutSec or 3) do task.wait(0.1) end
        if box == nil then return false, "timeout" end
        return box[1], box[2]
    end

    local function muteVisualWorldFxModules()
        local mutedWfx = (getgenv and getgenv().__XUANTAM_MUTED_WORLDFX) or {}
        if getgenv then getgenv().__XUANTAM_MUTED_WORLDFX = mutedWfx end
        local libF = ReplicatedStorage:FindFirstChild("Library")
        local cliF = libF and libF:FindFirstChild("Client")
        local wfxF = cliF and cliF:FindFirstChild("WorldFX")
        local apMod = wfxF and wfxF:FindFirstChild("ArrowPointer3D")
        if not apMod or not apMod:IsA("ModuleScript") or mutedWfx[apMod] then return end
        mutedWfx[apMod] = true
        pcall(function()
            local okM, mod = safeRequire(apMod, 3)
            if not okM or type(mod) ~= "table" then return end
            local NOOP_OBJ = {}
            local NOOP_FN = function(...) return NOOP_OBJ end
            setmetatable(NOOP_OBJ, { __index = function() return NOOP_FN end, __newindex = function() end, __call = function() return NOOP_OBJ end })
            for k, v in pairs(mod) do
                if type(v) == "function" then
                    local kl = string.lower(tostring(k))
                    if kl:sub(1, 2) ~= "is" and kl:sub(1, 3) ~= "has" and kl:sub(1, 3) ~= "get" then
                        pcall(function() mod[k] = function(...) return NOOP_OBJ end end)
                    end
                end
            end
        end)
    end

    local function stripLightingChild(c)
        if not c then return end
        if c:IsA("PostEffect") then pcall(function() c.Enabled = false end)
        elseif c:IsA("Atmosphere") then pcall(function() c.Density = 0; c.Offset = 0; c.Glare = 0; c.Haze = 0 end)
        elseif c:IsA("Clouds") then pcall(function() c.Enabled = false; c.Cover = 0 end)
        elseif c:IsA("Sky") then
            pcall(function()
                c.SkyboxBk = ""; c.SkyboxDn = ""; c.SkyboxFt = ""; c.SkyboxLf = ""; c.SkyboxRt = ""; c.SkyboxUp = ""
                c.SunTextureId = ""; c.MoonTextureId = ""; c.StarCount = 0; c.CelestialBodiesShown = false
            end)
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
            Lighting.GlobalShadows = false
            Lighting.FogEnd = 9e9
            Lighting.Brightness = 0
            pcall(function() Lighting.ShadowSoftness = 0 end)
            pcall(function() Lighting.EnvironmentDiffuseScale = 0; Lighting.EnvironmentSpecularScale = 0 end)
            for _, c in ipairs(Lighting:GetChildren()) do stripLightingChild(c) end
        end)
        pcall(function()
            local ter = Workspace:FindFirstChildOfClass("Terrain")
            if ter then
                ter.WaterWaveSize = 0; ter.WaterWaveSpeed = 0; ter.WaterReflectance = 0; ter.WaterTransparency = 1
                if sethiddenproperty then pcall(sethiddenproperty, ter, "Decoration", false) end
                pcall(function() ter.Decoration = false end)
            end
        end)
    end

    local animConns = {}
    if getgenv then getgenv().__XUANTAM_HEADLESS_ANIM_CONNS = animConns end

    local function isLocalAnimator(anim)
        local ch = lp and lp.Character
        if ch and anim:IsDescendantOf(ch) then return true end
        local okM, m = pcall(function() return anim:FindFirstAncestorOfClass("Model") end)
        return okM and m ~= nil and lp ~= nil and m.Name == lp.Name
    end

    local function silenceAnimator(anim)
        if not anim or not anim:IsA("Animator") or isLocalAnimator(anim) then return end
        pcall(function() anim.PreferLodEnabled = true end)
        pcall(function()
            for _, trk in ipairs(anim:GetPlayingAnimationTracks()) do pcall(function() trk:Stop(0) end) end
        end)
        if not animConns[anim] then
            local okC, connA = pcall(function()
                return anim.AnimationPlayed:Connect(function(trk)
                    if isCurrentRun() then pcall(function() trk:Stop(0) end) end
                end)
            end)
            if okC and connA then animConns[anim] = connA end
        end
    end

    local ZERO_LIFETIME = NumberRange.new(0)
    local ZERO_SIZE = NumberSequence.new(0)
    local ONE_TRANSP = NumberSequence.new(1)

    local function stripBasePart(inst)
        inst.Material = Enum.Material.SmoothPlastic
        inst.Reflectance = 0
        inst.CastShadow = false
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
                    if ch:IsA("TouchTransmitter") or ch:IsA("ClickDetector") or ch:IsA("ProximityPrompt") then return false end
                end
                return true
            end)
            if okQ and quiet then
                pcall(function() inst.CanTouch = false; inst.CanQuery = false end)
            end
        end
    end

    local STRIP_HANDLERS = {
        MeshPart = function(inst)
            stripBasePart(inst)
            pcall(function() inst.TextureID = "" end)
            pcall(function() inst.DoubleSided = false end)
        end,
        Part = stripBasePart, WedgePart = stripBasePart, CornerWedgePart = stripBasePart,
        TrussPart = stripBasePart, UnionOperation = stripBasePart, SpawnLocation = stripBasePart,
        BillboardGui = function(inst) pcall(function() inst.Enabled = false; inst.MaxDistance = 1 end) end,
        SurfaceGui = function(inst) pcall(function() inst.Enabled = false; inst.PixelsPerStud = 1 end) end,
        Decal = function(inst) inst.Transparency = 1; pcall(function() inst.Texture = "" end) end,
        Texture = function(inst) inst.Transparency = 1; pcall(function() inst.Texture = "" end) end,
        ParticleEmitter = function(inst)
            pcall(function()
                inst.Enabled = false; inst.Rate = 0; inst.Lifetime = ZERO_LIFETIME
                inst.Size = ZERO_SIZE; inst.Transparency = ONE_TRANSP; inst.Texture = ""; inst:Clear()
            end)
        end,
        Trail = function(inst) pcall(function() inst.Enabled = false; inst.Texture = ""; inst.Transparency = ONE_TRANSP end) end,
        Beam = function(inst) pcall(function() inst.Enabled = false; inst.Texture = ""; inst.Width0 = 0; inst.Width1 = 0 end) end,
        Fire = function(inst) pcall(function() inst.Enabled = false; inst.Size = 0; inst.Heat = 0 end) end,
        Smoke = function(inst) pcall(function() inst.Enabled = false; inst.Opacity = 0; inst.Size = 0 end) end,
        Sparkles = function(inst) pcall(function() inst.Enabled = false end) end,
        PointLight = function(inst) pcall(function() inst.Enabled = false; inst.Brightness = 0 end) end,
        SpotLight = function(inst) pcall(function() inst.Enabled = false; inst.Brightness = 0 end) end,
        SurfaceLight = function(inst) pcall(function() inst.Enabled = false; inst.Brightness = 0 end) end,
        Highlight = function(inst) pcall(function() inst.Enabled = false; inst.FillTransparency = 1; inst.OutlineTransparency = 1 end) end,
        SpecialMesh = function(inst) pcall(function() inst.TextureId = "" end) end,
        Sound = function(inst)
            inst.Volume = 0
            if inst.Looped then inst.Looped = false; pcall(function() inst:Stop(); inst.SoundId = "" end) end
        end,
        ViewportFrame = function(inst) inst.Visible = false end,
        ImageLabel = function(inst) pcall(function() inst.Image = "" end) end,
        ImageButton = function(inst) pcall(function() inst.Image = ""; inst.HoverImage = ""; inst.PressedImage = "" end) end,
        UIGradient = function(inst) pcall(function() inst.Enabled = false end) end,
        UIStroke = function(inst) pcall(function() inst.Enabled = false end) end,
        Animator = silenceAnimator,
        Humanoid = function(hum)
            if not isLocalAnimator(hum) then
                pcall(function() hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None end)
                pcall(function() hum.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff end)
            end
        end,
    }

    local function stripInstance(inst)
        if not inst then return end
        local iName = inst.Name
        if iName:find("SafeFloor", 1, true) then return end
        if iName == "Highlight" and inst.Parent and inst.Parent.Name == "RenderedEggs" then return end
        local h = STRIP_HANDLERS[inst.ClassName]
        if h then h(inst)
        elseif inst:IsA("BasePart") then stripBasePart(inst) end
    end

    local strippedGuiRoots = {}
    local function stripGuiSubtreeVisuals(root, keepUi)
        local t0 = os.clock()
        for gi, inst in ipairs(root:GetDescendants()) do
            if not isCurrentRun() then break end
            local cls = inst.ClassName
            if cls == "ViewportFrame" or cls == "VideoFrame" or cls == "CanvasGroup" then
                if not keepUi then pcall(function() inst.Visible = false end) end
            elseif cls == "BillboardGui" or cls == "SurfaceGui" or cls == "UIGradient" or cls == "UIStroke" then
                pcall(function() inst.Enabled = false end)
            elseif cls == "ImageLabel" or cls == "ImageButton" then
                if not keepUi then pcall(function() inst.Image = "" end) end
            end
            if (gi % 64) == 0 and (os.clock() - t0) >= 0.002 then task.wait(); t0 = os.clock() end
        end
    end

    local function mutePlayerGuiViewports(topOnly)
        local disabledGuis = (getgenv and getgenv().__XUANTAM_DISABLED_GUIS) or {}
        if getgenv then getgenv().__XUANTAM_DISABLED_GUIS = disabledGuis end
        pcall(function()
            local pg = lp:FindFirstChildOfClass("PlayerGui")
            if not pg then return end
            for _, sg in ipairs(pg:GetChildren()) do
                if sg:IsA("ScreenGui") then
                    local keepUi = isProtectedGui(sg)
                    if DISABLE_3D_RENDER and sg.Enabled and not keepUi then
                        pcall(function() sg.Enabled = false; disabledGuis[sg] = true end)
                    end
                    if not topOnly and not strippedGuiRoots[sg] and (sg.Name == "Main" or not keepUi) then
                        strippedGuiRoots[sg] = true
                        stripGuiSubtreeVisuals(sg, keepUi)
                    end
                elseif sg:IsA("BillboardGui") or sg:IsA("SurfaceGui") then
                    pcall(function() sg.Enabled = false end)
                end
            end
        end)
    end

    local function syncNo3dBackdrop()
        pcall(function()
            local pg = lp and (lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 2))
            if not pg then return end
            local existing = pg:FindFirstChild("XuantamNo3dBackdrop")
            if existing and existing:IsA("ScreenGui") then
                existing.Enabled = true
                return
            end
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
            fr.BackgroundColor3 = Color3.fromRGB(0, 0, 0)
            fr.Parent = sg
            sg.Parent = pg
        end)
    end

    local VISUAL_RENDER_STEP_NAMES = {
        "ItemUI_TileAnimations", "ItemUI_VariantTileFX", "SpawnDoorLockShake",
        "ClickToMoveResizeTrail", "UpgradeFruitsSelectorMachine",
    }
    local CAMERA_RENDER_STEP_NAMES = {
        "cameraRenderUpdate", "RbxCameraRenderStep", "CameraController",
        "ControlScriptRenderstep", "Freecam", "RbxCharacterSounds",
    }
    local function unbindVisualRenderSteps()
        for _, bName in ipairs(VISUAL_RENDER_STEP_NAMES) do pcall(function() RunService:UnbindFromRenderStep(bName) end) end
        if DISABLE_3D_RENDER then
            for _, cName in ipairs(CAMERA_RENDER_STEP_NAMES) do pcall(function() RunService:UnbindFromRenderStep(cName) end) end
            pcall(function()
                local cam = Workspace.CurrentCamera
                if cam and cam.CameraType ~= Enum.CameraType.Scriptable then
                    if getgenv and getgenv().__XUANTAM_ORIG_CAM_TYPE == nil then
                        getgenv().__XUANTAM_ORIG_CAM_TYPE = cam.CameraType
                    end
                    cam.CameraType = Enum.CameraType.Scriptable
                end
            end)
        end
    end

    local function purgePureScenery()
        if not DISABLE_3D_RENDER then return end
        local things = Workspace:FindFirstChild("__THINGS")
        if not things then return end
        local function hasCollideOrInteractive(node)
            if not node then return true end
            if node:IsA("BasePart") and node.CanCollide then return true end
            if node:IsA("ClickDetector") or node:IsA("ProximityPrompt") or node:IsA("TouchTransmitter")
                or node:IsA("RemoteEvent") or node:IsA("BaseScript") or node:IsA("Humanoid") then
                return true
            end
            for _, d in ipairs(node:GetDescendants()) do
                if (d:IsA("BasePart") and d.CanCollide) or d:IsA("ClickDetector") or d:IsA("ProximityPrompt")
                    or d:IsA("TouchTransmitter") or d:IsA("RemoteEvent") or d:IsA("BaseScript") or d:IsA("Humanoid") then
                    return true
                end
            end
            return false
        end
        for _, ch in ipairs(Workspace:GetChildren()) do
            if ch.Name == "Map" or ch.Name:match("^Map%d+$") then
                for _, zone in ipairs(ch:GetChildren()) do
                    local lod = zone:FindFirstChild("PARTS_LOD")
                    if lod then
                        for _, lc in ipairs(lod:GetChildren()) do
                            if not hasCollideOrInteractive(lc) then pcall(function() lc:Destroy() end) end
                        end
                    end
                end
            end
        end
    end

    local function muteOtherPlayers()
        pcall(function()
            for _, plr in ipairs(Players:GetPlayers()) do
                if plr ~= lp and plr.Character then
                    for _, inst in ipairs(plr.Character:GetDescendants()) do
                        if inst:IsA("Accessory") or inst:IsA("Hat") or inst:IsA("Shirt") or inst:IsA("Pants") then
                            pcall(function() inst:Destroy() end)
                        elseif inst:IsA("Animator") then
                            silenceAnimator(inst)
                        elseif inst:IsA("BasePart") then
                            inst.Transparency = 1
                            pcall(function() inst.CanCollide = false; inst.CanTouch = false; inst.CanQuery = false end)
                        end
                    end
                end
            end
        end)
    end

    applyEngineCaps()
    stripLightingAndTerrain()
    mutePlayerGuiViewports(false)
    syncNo3dBackdrop()
    unbindVisualRenderSteps()
    disableVisualLocalScripts()
    pruneVisualRenderLoops()
    muteVisualRemoteListeners()
    muteVisualWorldFxModules()
    purgePureScenery()
    muteOtherPlayers()

    local t0 = os.clock()
    for i, inst in ipairs(Workspace:GetDescendants()) do
        if not isCurrentRun() then break end
        stripInstance(inst)
        if (i % 64) == 0 and (os.clock() - t0) >= 0.002 then task.wait(); t0 = os.clock() end
    end

    local conn = Workspace.DescendantAdded:Connect(function(inst)
        if isCurrentRun() then pcall(stripInstance, inst) end
    end)
    if getgenv then getgenv().__XUANTAM_HEADLESS_CONN = conn end

    task.delay(20, function()
        if not isCurrentRun() then return end
        mutePlayerGuiViewports(false)
        unbindVisualRenderSteps()
        disableVisualLocalScripts()
        pruneVisualRenderLoops()
        muteVisualRemoteListeners()
        reapplyDynamicFastFlags()
    end)

    local lastGpuGcPulse = 0
    local bootClock = os.clock()
    local tabPhaseJitter = ((lp and tonumber(lp.UserId) or 0) % 13) * 0.8
    local planIdx = 0

    while isCurrentRun() do
        planIdx += 1
        task.wait(15.0 + (planIdx == 1 and tabPhaseJitter or 0))
        if not isCurrentRun() then break end

        enforceFpsGovernor()
        if DISABLE_3D_RENDER then
            pcall(function() RunService:Set3dRenderingEnabled(false) end)
            syncNo3dBackdrop()
        end

        if (planIdx % 4) == 0 then
            pcall(function()
                mutePlayerGuiViewports(true)
                unbindVisualRenderSteps()
                pruneVisualRenderLoops()
                muteOtherPlayers()
                reapplyDynamicFastFlags()
            end)
            -- Ghi opti_state.json cục bộ để Dashboard Python đọc dung lượng RAM thực của tab
            pcall(function()
                if writefile then
                    local uid = tostring(lp.UserId)
                    local acctDir = "xuantam_bridge/" .. uid
                    local totMb = math.floor(Stats:GetTotalMemoryUsageMb() + 0.5)
                    local HttpService = game:GetService("HttpService")
                    writefile(acctDir .. "/opti_state.json", HttpService:JSONEncode({
                        ts = os.time(),
                        total_mb = totMb,
                        fps_cap = currentFpsCap(),
                    }))
                end
            end)
        end

        -- Gated GPU DeviceCache GC pulse (giải phóng ~56MB GPU geom cache mỗi 10 phút)
        local nowC = os.clock()
        if DISABLE_3D_RENDER and (nowC - bootClock) >= 180 and (nowC - lastGpuGcPulse) >= 600 then
            lastGpuGcPulse = nowC
            pcall(function()
                syncNo3dBackdrop()
                RunService:Set3dRenderingEnabled(true)
                for _ = 1, 4 do RunService.RenderStepped:Wait() end
                RunService:Set3dRenderingEnabled(false)
            end)
        end
    end
end)
"""

# ==================== QUẢN LÝ CẤU HÌNH ====================
DEFAULT_CONFIG = {
    "check_executor_method": "bridge+ui",
    "change_accounts": False,
    "change_accounts_custom": False,
    "change_acc_face_id": True,
    "change_acc_captcha_lock": True,
    "check_ui_time": 180,
    "auto_block": False,
    "auto_delta_mode": "auto",
    "launch_stagger_sec": 12,
    "deploy_headless_lua": True,
}


def ensure_storage():
    os.makedirs(BASE_DIR, exist_ok=True)
    if not os.path.exists(CONFIG_FILE):
        save_json(CONFIG_FILE, DEFAULT_CONFIG)
    if not os.path.exists(PACKAGES_FILE):
        save_json(PACKAGES_FILE, {})
    if not os.path.exists(ACCOUNTS_POOL_FILE):
        with open(ACCOUNTS_POOL_FILE, "w", encoding="utf-8") as f:
            f.write("# Dán mỗi dòng 1 cookie .ROBLOSECURITY vào đây để tự động đổi acc khi bị khóa/ban\n")
    if not os.path.exists(CUSTOM_ACCOUNTS_FILE):
        save_json(CUSTOM_ACCOUNTS_FILE, {})


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(default, dict) and isinstance(data, dict):
                merged = dict(default)
                merged.update(data)
                return merged
            return data
    except Exception:
        return dict(default) if isinstance(default, dict) else default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ==================== TIỆN ÍCH SHELL / ROOT & ĐO CPU/RAM CHUẨN ====================
def run_cmd(cmd, timeout=15):
    try:
        res = subprocess.run(
            cmd,
            shell=isinstance(cmd, str),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except Exception as e:
        return -1, "", str(e)


def clear_screen():
    os.system("clear")


def format_status_bool(val):
    return f"{GREEN}Enable{RESET}" if val else f"{YELLOW}Disable{RESET}"


_PREV_CPU_TIMES = None


def get_cpu_ram_usage():
    """Đo % CPU thực tế từ /proc/stat delta (không dùng loadavg ảo) và % RAM thực tế từ /proc/meminfo."""
    global _PREV_CPU_TIMES
    cpu_pct = 0.0
    ram_pct = 0.0

    try:
        with open("/proc/stat", "r") as f:
            line = f.readline()
        if line.startswith("cpu "):
            parts = [int(x) for x in line.split()[1:]]
            idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
            total = sum(parts)
            if _PREV_CPU_TIMES is not None:
                prev_total, prev_idle = _PREV_CPU_TIMES
                dt_total = total - prev_total
                dt_idle = idle - prev_idle
                if dt_total > 0:
                    cpu_pct = max(0.0, min(100.0, ((dt_total - dt_idle) / dt_total) * 100.0))
            _PREV_CPU_TIMES = (total, idle)
    except Exception:
        pass

    try:
        with open("/proc/meminfo", "r") as f:
            mem_total = 0
            mem_avail = 0
            for line in f:
                if line.startswith("MemTotal:"):
                    mem_total = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    mem_avail = int(line.split()[1])
            if mem_total > 0:
                ram_pct = ((mem_total - mem_avail) / mem_total) * 100.0
    except Exception:
        pass

    return cpu_pct, ram_pct


def trim_system_memory(packages, ram_pct):
    """Giải phóng cache RAM Android định kỳ để giữ RAM thấp trên Redfinger."""
    for pkg in packages:
        run_cmd(f"am send-trim-memory {pkg} RUNNING_LOW", timeout=3)
    if ram_pct >= 45.0:
        run_cmd("sync && echo 1 > /proc/sys/vm/drop_caches", timeout=3)


def print_status_header(cfg, show_sys_stats=False):
    print(f"{GREEN}Check executor method{RESET}")
    print(f"{GREEN}Change accounts: {format_status_bool(cfg.get('change_accounts'))}")
    print(f"{GREEN}Change accounts custom: {format_status_bool(cfg.get('change_accounts_custom'))}")
    print(f"{GREEN}Change acc face id: {format_status_bool(cfg.get('change_acc_face_id'))}")
    print(f"{GREEN}Change acc captcha lock: {format_status_bool(cfg.get('change_acc_captcha_lock'))}")
    print(f"{GREEN}Check UI time: {WHITE}{cfg.get('check_ui_time', 180)}{RESET}")
    print(f"{GREEN}Auto block: {format_status_bool(cfg.get('auto_block'))}")
    print(f"{GREEN}Auto Delta Mode: {CYAN}{cfg.get('auto_delta_mode', 'auto')}{RESET}")
    if show_sys_stats:
        cpu_pct, ram_pct = get_cpu_ram_usage()
        print(f"          {WHITE}CPU: {CYAN}{cpu_pct:.2f}%{WHITE} / RAM: {CYAN}{ram_pct:.1f}%{RESET}")


# ==================== NHẬN DIỆN TẤT CẢ ROBLOX CLONE ====================
def find_all_roblox_packages():
    found = set()
    rc, out, _ = run_cmd("pm list packages")
    if rc == 0 and out:
        for line in out.splitlines():
            pkg = line.replace("package:", "").strip()
            if not pkg:
                continue
            low = pkg.lower()
            if "roblox" in low or "rblx" in low:
                found.add(pkg)

    if os.path.isdir("/data/data"):
        try:
            for pkg in os.listdir("/data/data"):
                if pkg in found:
                    continue
                p_dir = os.path.join("/data/data", pkg)
                if not os.path.isdir(p_dir):
                    continue
                if (
                    os.path.exists(os.path.join(p_dir, "files", "appData"))
                    or os.path.exists(os.path.join(p_dir, "lib", "libroblox.so"))
                    or os.path.exists(os.path.join(p_dir, "shared_prefs", "com.roblox.client_preferences.xml"))
                ):
                    found.add(pkg)
        except Exception:
            pass

    def sort_key(p):
        if p == "com.roblox.client":
            return (0, "", 0)
        m = re.search(r"(\d+)$", p)
        if m:
            return (1, p[: m.start()], int(m.group(1)))
        return (2, p, 0)

    return sorted(found, key=sort_key)


def get_package_uid_gid(pkg):
    p_dir = f"/data/data/{pkg}"
    try:
        st = os.stat(p_dir)
        return st.st_uid, st.st_gid
    except Exception:
        return None, None


def fix_permissions(pkg, target_path):
    uid, gid = get_package_uid_gid(pkg)
    if uid is not None and gid is not None:
        run_cmd(f"chown -R {uid}:{gid} '{target_path}'")
    run_cmd(f"restorecon -R '{target_path}'")


def get_package_pid(pkg):
    rc, out, _ = run_cmd(f"pidof {pkg}")
    if rc == 0 and out:
        return out.split()[0]
    return None


# ==================== TRIỂN KHAI FFLAGS & LUA SCRIPTS CHO TẤT CẢ CLONE ====================
def deploy_client_settings_fflags(packages):
    """Ghi sẵn ClientAppSettings.json vào từng clone để tối ưu RAM trước khi Roblox khởi động."""
    payload = json.dumps(CLIENT_APP_SETTINGS, indent=2)
    count = 0
    for pkg in packages:
        for base in [f"/data/data/{pkg}/files", f"/storage/emulated/0/Android/data/{pkg}/files"]:
            if not os.path.isdir(base):
                continue
            cs_dir = os.path.join(base, "ClientSettings")
            try:
                os.makedirs(cs_dir, exist_ok=True)
                cs_file = os.path.join(cs_dir, "ClientAppSettings.json")
                with open(cs_file, "w", encoding="utf-8") as f:
                    f.write(payload)
                if base.startswith("/data/data"):
                    fix_permissions(pkg, cs_dir)
                count += 1
            except Exception:
                pass
    return count


def find_all_executor_autoexec_dirs(packages, delta_mode="auto"):
    dirs = set()
    global_roots = [
        "/storage/emulated/0/Delta/Autoexecute",
        "/storage/emulated/0/Codex/Autoexec",
        "/storage/emulated/0/Arceus X/Autoexec",
        "/storage/emulated/0/Fluxus/Autoexec",
        "/storage/emulated/0/Hydrogen/autoexec",
        "/storage/emulated/0/VegaX/Autoexec",
        "/storage/emulated/0/Cryptic/Autoexec",
        "/storage/emulated/0/Krnl/autoexec",
    ]
    for g in global_roots:
        parent = os.path.dirname(g)
        if os.path.isdir(parent):
            os.makedirs(g, exist_ok=True)
            dirs.add(g)

    for pkg in packages:
        for base in [f"/storage/emulated/0/Android/data/{pkg}/files", f"/data/data/{pkg}/files"]:
            if not os.path.isdir(base):
                continue
            for exec_sub in [
                "Delta/Autoexecute",
                "Codex/Autoexec",
                "Arceus X/Autoexec",
                "Fluxus/Autoexec",
                "Hydrogen/autoexec",
                "VegaX/Autoexec",
                "autoexec",
                "Autoexecute",
            ]:
                full_p = os.path.join(base, exec_sub)
                if os.path.isdir(os.path.dirname(full_p)):
                    try:
                        os.makedirs(full_p, exist_ok=True)
                        dirs.add(full_p)
                    except Exception:
                        pass
    return sorted(dirs)


def deploy_local_lua_scripts(packages, cfg):
    deploy_client_settings_fflags(packages)
    autoexec_dirs = find_all_executor_autoexec_dirs(packages, cfg.get("auto_delta_mode", "auto"))
    deployed = 0
    for d in autoexec_dirs:
        try:
            with open(os.path.join(d, "xuantam_bridge.lua"), "w", encoding="utf-8") as f:
                f.write(LUA_BRIDGE_SCRIPT)
            with open(os.path.join(d, "xuantam_tabname.lua"), "w", encoding="utf-8") as f:
                f.write(LUA_TABNAME_SCRIPT)
            if cfg.get("deploy_headless_lua", True):
                with open(os.path.join(d, "xuantam_headless_ram.lua"), "w", encoding="utf-8") as f:
                    f.write(LUA_HEADLESS_SCRIPT)
            else:
                hl_f = os.path.join(d, "xuantam_headless_ram.lua")
                if os.path.exists(hl_f):
                    os.remove(hl_f)
            deployed += 1
        except Exception:
            pass
    return deployed


def read_local_telemetry(packages):
    """Đọc heartbeat.json và opti_state.json cục bộ từ workspace của tất cả executor/clone."""
    hb_by_uid, hb_by_uname = {}, {}
    opti_by_uid = {}

    search_roots = [
        "/storage/emulated/0/Delta/Workspace/xuantam_bridge",
        "/storage/emulated/0/Codex/Workspace/xuantam_bridge",
        "/storage/emulated/0/Arceus X/Workspace/xuantam_bridge",
        "/storage/emulated/0/Fluxus/Workspace/xuantam_bridge",
        "/storage/emulated/0/Hydrogen/workspace/xuantam_bridge",
    ]
    for pkg in packages:
        for base in [f"/storage/emulated/0/Android/data/{pkg}/files", f"/data/data/{pkg}/files"]:
            if not os.path.isdir(base):
                continue
            for sub in [
                "Delta/Workspace/xuantam_bridge",
                "Codex/Workspace/xuantam_bridge",
                "Arceus X/Workspace/xuantam_bridge",
                "Fluxus/Workspace/xuantam_bridge",
                "workspace/xuantam_bridge",
                "Workspace/xuantam_bridge",
            ]:
                p = os.path.join(base, sub)
                if os.path.isdir(p):
                    search_roots.append(p)

    for root in search_roots:
        if not os.path.isdir(root):
            continue
        try:
            for uid_dir in os.listdir(root):
                hb_file = os.path.join(root, uid_dir, "heartbeat.json")
                if os.path.isfile(hb_file):
                    with open(hb_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    uid_str = str(data.get("user_id") or uid_dir)
                    uname_str = str(data.get("username") or "").lower()
                    prev = hb_by_uid.get(uid_str)
                    if not prev or int(data.get("ts", 0)) >= int(prev.get("ts", 0)):
                        hb_by_uid[uid_str] = data
                        if uname_str:
                            hb_by_uname[uname_str] = data

                opti_file = os.path.join(root, uid_dir, "opti_state.json")
                if os.path.isfile(opti_file):
                    with open(opti_file, "r", encoding="utf-8") as f:
                        odata = json.load(f)
                    opti_by_uid[str(uid_dir)] = odata
        except Exception:
            pass
    return hb_by_uid, hb_by_uname, opti_by_uid


# ==================== QUẢN LÝ COOKIE & TÀI KHOẢN (100% LOCAL) ====================
def get_cookie_db_paths(pkg):
    return [
        f"/data/data/{pkg}/app_webview/Default/Cookies",
        f"/data/data/{pkg}/app_webview/Cookies",
    ]


def extract_cookie_from_package(pkg):
    for db_path in get_cookie_db_paths(pkg):
        if not os.path.exists(db_path):
            continue
        tmp_db = f"/data/local/tmp/xt_ck_{pkg}_{random.randint(1000,9999)}.db"
        try:
            shutil.copy2(db_path, tmp_db)
            conn = sqlite3.connect(tmp_db)
            cur = conn.cursor()
            cur.execute(
                "SELECT value FROM cookies WHERE host_key LIKE '%roblox.com%' AND name = '.ROBLOSECURITY' LIMIT 1"
            )
            row = cur.fetchone()
            conn.close()
            if row and row[0] and len(row[0]) > 30:
                return row[0].strip()
        except Exception:
            pass
        finally:
            if os.path.exists(tmp_db):
                try:
                    os.remove(tmp_db)
                except Exception:
                    pass
    return ""


def get_username_from_package(pkg):
    storage_candidates = [
        f"/data/data/{pkg}/files/appData/LocalStorage/appStorage.json",
        f"/storage/emulated/0/Android/data/{pkg}/files/appData/LocalStorage/appStorage.json",
    ]
    for path in storage_candidates:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    data = json.load(f)
                uname = data.get("Username") or data.get("username") or ""
                uid = str(data.get("UserId") or data.get("userId") or "")
                if uname:
                    return uname, uid
            except Exception:
                pass
    return "Unknown", ""


def mask_username(uname):
    if not uname or uname == "Unknown":
        return "***unknown"
    if len(uname) <= 4:
        return "***" + uname
    return "***" + uname[-4:]


def inject_cookie_to_package(pkg, cookie_val):
    cookie_val = cookie_val.strip()
    if not cookie_val:
        return False, "Cookie trống"

    run_cmd(f"am force-stop {pkg}")
    time.sleep(0.5)

    db_path = None
    for candidate in get_cookie_db_paths(pkg):
        if os.path.exists(candidate):
            db_path = candidate
            break

    if not db_path:
        run_cmd(f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1")
        time.sleep(6.0)
        run_cmd(f"am force-stop {pkg}")
        time.sleep(0.5)
        for candidate in get_cookie_db_paths(pkg):
            if os.path.exists(candidate):
                db_path = candidate
                break

    if not db_path:
        return False, f"Không tìm thấy WebView Cookies DB cho {pkg}"

    for suffix in ["-wal", "-shm", "-journal"]:
        if os.path.exists(db_path + suffix):
            try:
                os.remove(db_path + suffix)
            except Exception:
                pass

    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(cookies)")
        cols = [r[1] for r in cur.fetchall()]
        if not cols:
            conn.close()
            return False, "Bảng cookies chưa được khởi tạo"

        cur.execute("DELETE FROM cookies WHERE host_key LIKE '%roblox.com%' AND name = '.ROBLOSECURITY'")

        now_webkit = int((time.time() + 11644473600) * 1_000_000)
        exp_webkit = now_webkit + (10 * 365 * 24 * 3600 * 1_000_000)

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
        }

        insert_cols = [c for c in cols if c in row_data]
        placeholders = ", ".join(["?"] * len(insert_cols))
        col_names = ", ".join(insert_cols)
        values = [row_data[c] for c in insert_cols]

        cur.execute(f"INSERT INTO cookies ({col_names}) VALUES ({placeholders})", values)
        conn.commit()
        conn.close()

        fix_permissions(pkg, f"/data/data/{pkg}/app_webview")
        return True, "Đã nạp cookie thành công"
    except Exception as e:
        return False, f"Lỗi SQLite: {e}"


# ==================== PHÂN TÍCH LINK SERVER & MỞ TAB ROBLOX ====================
def parse_server_link_to_uri(raw_link):
    raw_link = (raw_link or "").strip()
    if not raw_link:
        return "roblox://"
    if raw_link.startswith("roblox://"):
        return raw_link
    if raw_link.isdigit():
        return f"roblox://placeId={raw_link}"

    m_share = re.search(r"roblox\.com/share\?code=([a-zA-Z0-9_-]+)", raw_link)
    if m_share:
        return f"roblox://navigation/share_links?code={m_share.group(1)}&type=Server"

    m_place = re.search(r"roblox\.com/games/(\d+)", raw_link)
    m_code = re.search(r"privateServerLinkCode=([a-zA-Z0-9_-]+)", raw_link)
    if m_place and m_code:
        return f"roblox://placeId={m_place.group(1)}&linkCode={m_code.group(1)}"
    if m_place:
        return f"roblox://placeId={m_place.group(1)}"
    return raw_link


def launch_roblox_package(pkg, server_link, use_bypass=False):
    deploy_client_settings_fflags([pkg])
    if use_bypass:
        for cache_sub in [
            f"/data/data/{pkg}/cache",
            f"/data/data/{pkg}/code_cache",
            f"/data/data/{pkg}/app_webview/Default/GPUCache",
            f"/data/data/{pkg}/app_webview/Default/Code Cache",
        ]:
            if os.path.isdir(cache_sub):
                run_cmd(f"rm -rf '{cache_sub}'/*")
        fix_permissions(pkg, f"/data/data/{pkg}")

    uri = parse_server_link_to_uri(server_link)
    cmd = (
        f'am start -n {pkg}/com.roblox.client.ActivityProtocolLaunch '
        f'-a android.intent.action.VIEW -d "{uri}" '
        f'--activity-clear-top --activity-single-top -p {pkg}'
    )
    rc, _, _ = run_cmd(cmd)
    if rc != 0:
        cmd_fb = f'am start -a android.intent.action.VIEW -d "{uri}" -p {pkg}'
        rc2, _, _ = run_cmd(cmd_fb)
        if rc2 != 0:
            run_cmd(f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1")


def check_logcat_security_locks(pid):
    """Chỉ bắt URL xác minh Face ID / Captcha thực sự (tránh báo nhầm lúc khởi động app)."""
    if not pid:
        return None
    rc, out, _ = run_cmd(f"logcat -d -t 80 --pid={pid}", timeout=4)
    if rc != 0 or not out:
        return None
    low = out.lower()
    if "withpersona.com/verify" in low or "persona-verify" in low:
        return "FACE_ID"
    if "arkoselabs.com/fc/" in low or "funcaptcha.com/fc/" in low:
        return "CAPTCHA"
    return None


# ==================== CÁC CHỨC NĂNG MENU (1 -> 14) ====================
def menu_1_or_2_auto_rejoin(cfg, use_bypass=False):
    selected = load_json(PACKAGES_FILE, {})
    if not selected:
        print(f"\n{RED}[!] Chưa chọn package Roblox nào! Hãy chọn mục 3 hoặc 5 trước.{RESET}")
        input("Nhấn Enter để quay lại...")
        return

    try:
        raw_min = input(f"{WHITE}Enter force rejoin/kill Roblox interval in minutes: {RESET}").strip()
        force_interval_min = float(raw_min) if raw_min else 0.0
    except ValueError:
        force_interval_min = 0.0

    print(f"{GREEN}Deploying ClientAppSettings FFlags & Peak Headless v8.3 to all clones...{RESET}")
    deployed_cnt = deploy_local_lua_scripts(list(selected.keys()), cfg)
    print(f"{CYAN}[XUANTAM REJON] Deployed local bridge & v8.3 headless optimizer to {deployed_cnt} executor folder(s).{RESET}")
    time.sleep(1.0)

    # Khởi tạo baseline CPU stat
    get_cpu_ram_usage()

    pkg_list = list(selected.keys())
    stagger_sec = max(3, int(cfg.get("launch_stagger_sec", 12)))
    check_ui_timeout = max(30, int(cfg.get("check_ui_time", 180)))

    state = {}
    now = time.time()
    for idx, pkg in enumerate(pkg_list):
        uname, uid = get_username_from_package(pkg)
        state[pkg] = {
            "username": uname,
            "uid": uid,
            "status": "Initializing",
            "launch_at": now + (idx * stagger_sec),
            "launched_ts": 0.0,
            "last_force_ts": now,
            "exec_warned": False,
        }

    event_logs = []
    last_mem_trim_ts = 0.0

    def push_event(msg):
        ts_str = datetime.now().strftime("%H:%M:%S")
        event_logs.append(f"[{ts_str}] {msg}")
        if len(event_logs) > 14:
            event_logs.pop(0)

    if cfg.get("change_acc_captcha_lock"):
        push_event(f"{YELLOW}[captcha] No valid solver URLs configured - third-party sending disabled.{RESET}")

    try:
        while True:
            now = time.time()
            hb_uid, hb_uname, opti_uid = read_local_telemetry(pkg_list)

            # Dọn RAM định kỳ mỗi 45 giây để giữ RAM siêu nhẹ trên Redfinger
            if (now - last_mem_trim_ts) >= 45.0:
                last_mem_trim_ts = now
                _, cur_ram = get_cpu_ram_usage()
                trim_system_memory(pkg_list, cur_ram)

            for pkg in pkg_list:
                st = state[pkg]
                link = selected.get(pkg, "")
                pid = get_package_pid(pkg)

                if st["username"] == "Unknown":
                    u, i = get_username_from_package(pkg)
                    if u != "Unknown":
                        st["username"], st["uid"] = u, i

                if force_interval_min > 0 and st["launched_ts"] > 0:
                    if (now - st["last_force_ts"]) >= (force_interval_min * 60):
                        st["last_force_ts"] = now
                        st["status"] = "Force Rejoining..."
                        push_event(f"{CYAN}[{pkg}] Force interval ({force_interval_min}m) -> Restarting...{RESET}")
                        run_cmd(f"am force-stop {pkg}")
                        time.sleep(1.0)
                        st["launch_at"] = now + 2
                        st["launched_ts"] = 0
                        continue

                if st["launched_ts"] == 0:
                    rem = int(st["launch_at"] - now)
                    if rem > 0:
                        st["status"] = f"{YELLOW}Waiting turn to launch ({rem}s)...{RESET}"
                        continue
                    else:
                        st["status"] = f"{CYAN}Launching...{RESET}"
                        launch_roblox_package(pkg, link, use_bypass=use_bypass)
                        st["launched_ts"] = now
                        st["exec_warned"] = False
                        continue

                if not pid:
                    if (now - st["launched_ts"]) > 8:
                        st["status"] = f"{RED}Closed/Crashed -> Rejoining{RESET}"
                        push_event(f"{RED}[{pkg}] App closed/crashed -> Rejoining...{RESET}")
                        st["launch_at"] = now + 3
                        st["launched_ts"] = 0
                    continue

                if cfg.get("change_acc_face_id") or cfg.get("change_acc_captcha_lock"):
                    lock_type = check_logcat_security_locks(pid)
                    if lock_type == "FACE_ID" and cfg.get("change_acc_face_id"):
                        st["status"] = f"{RED}Face ID Lock Detected!{RESET}"
                        push_event(f"{RED}[{pkg}] Face ID / Age Verify detected!{RESET}")
                        if cfg.get("change_accounts"):
                            rotate_account_cookie(pkg, cfg, push_event)
                            st["launch_at"] = now + 3
                            st["launched_ts"] = 0
                        continue
                    elif lock_type == "CAPTCHA" and cfg.get("change_acc_captcha_lock"):
                        st["status"] = f"{YELLOW}Captcha Lock Detected!{RESET}"
                        push_event(f"{YELLOW}[{pkg}] Captcha detected (local only).{RESET}")
                        if cfg.get("change_accounts"):
                            rotate_account_cookie(pkg, cfg, push_event)
                            st["launch_at"] = now + 3
                            st["launched_ts"] = 0
                        continue

                hb = hb_uid.get(st["uid"]) or hb_uname.get(st["username"].lower())
                if hb:
                    hb_age = now - float(hb.get("ts", 0))
                    err_code = str(hb.get("error_code") or "")
                    has_prompt = hb.get("error_prompt") is True
                    is_tp = hb.get("teleporting") is True

                    if has_prompt or err_code in {"277", "278", "267", "268", "279", "529", "773", "PROMPT"}:
                        st["status"] = f"{RED}Error {err_code} -> Rejoining{RESET}"
                        push_event(f"{RED}[{pkg}] Disconnected (Code {err_code}) -> Rejoining...{RESET}")
                        run_cmd(f"am force-stop {pkg}")
                        st["launch_at"] = now + 4
                        st["launched_ts"] = 0
                        continue

                    if is_tp:
                        st["status"] = f"{CYAN}Teleporting...{RESET}"
                    elif hb_age <= 35:
                        fps_val = hb.get("fps", 0)
                        opti = opti_uid.get(str(hb.get("user_id") or st["uid"]))
                        mb_str = f" | {opti['total_mb']}MB" if (opti and opti.get("total_mb")) else ""
                        st["status"] = f"{GREEN}Joined (FPS:{fps_val}{mb_str}){RESET}"
                        st["exec_warned"] = False
                    else:
                        st["status"] = f"{YELLOW}Freeze ({int(hb_age)}s)...{RESET}"
                        if hb_age > 90:
                            push_event(f"{RED}[{pkg}] Frozen >90s -> Force Restarting...{RESET}")
                            run_cmd(f"am force-stop {pkg}")
                            st["launch_at"] = now + 3
                            st["launched_ts"] = 0
                else:
                    elapsed = int(now - st["launched_ts"])
                    st["status"] = f"{GREEN}Joined{RESET}" if elapsed > 20 else f"{YELLOW}Initializing{RESET}"
                    if elapsed >= check_ui_timeout and not st["exec_warned"]:
                        st["exec_warned"] = True
                        target_id = st["uid"] if st["uid"] else pkg
                        push_event(
                            f"{YELLOW}Executor did not load within {check_ui_timeout} seconds for {target_id}{RESET}"
                        )

            clear_screen()
            print(BANNER_ART)
            print_status_header(cfg, show_sys_stats=True)
            print()
            print(f"{PURPLE}+------------------------+---------------+----------------------------------+{RESET}")
            print(f"{PURPLE}| {RED}{'Package':<22}{PURPLE} | {RED}{'Username':<13}{PURPLE} | {RED}{'Status':<32}{PURPLE} |{RESET}")
            print(f"{PURPLE}+------------------------+---------------+----------------------------------+{RESET}")
            for pkg in pkg_list:
                st = state[pkg]
                p_disp = (pkg[:20] + "..") if len(pkg) > 22 else pkg
                u_disp = mask_username(st["username"])
                s_disp = st["status"]
                ansi_len = len(re.sub(r"\033\[[0-9;]*m", "", s_disp))
                pad = max(0, 32 - ansi_len)
                print(f"{PURPLE}| {CYAN}{p_disp:<22}{PURPLE} | {GREEN}{u_disp:<13}{PURPLE} | {s_disp}{' ' * pad}{PURPLE} |{RESET}")
            print(f"{PURPLE}+------------------------+---------------+----------------------------------+{RESET}")

            print(f"\n{CYAN}Pre-checking accounts & executor status (Ctrl+C to return to Menu)...{RESET}")
            for ev in event_logs[-10:]:
                print(f"  {ev}")

            time.sleep(3.0)
    except KeyboardInterrupt:
        print(f"\n{YELLOW}[!] Đã dừng Auto Rejoin, quay về Menu chính...{RESET}")
        time.sleep(1.0)


def rotate_account_cookie(pkg, cfg, log_fn):
    cookies = []
    if cfg.get("change_accounts_custom"):
        custom_map = load_json(CUSTOM_ACCOUNTS_FILE, {})
        cookies = custom_map.get(pkg, [])
    if not cookies and os.path.exists(ACCOUNTS_POOL_FILE):
        with open(ACCOUNTS_POOL_FILE, "r", encoding="utf-8") as f:
            cookies = [ln.strip() for ln in f if ln.strip() and not ln.strip().startswith("#")]
    if not cookies:
        log_fn(f"{YELLOW}[{pkg}] Không còn cookie dự phòng trong pool cục bộ.{RESET}")
        return
    next_ck = cookies.pop(0)
    ok, msg = inject_cookie_to_package(pkg, next_ck)
    if ok:
        log_fn(f"{GREEN}[{pkg}] Đã đổi sang cookie mới thành công!{RESET}")
        if cfg.get("change_accounts_custom"):
            custom_map = load_json(CUSTOM_ACCOUNTS_FILE, {})
            custom_map[pkg] = cookies
            save_json(CUSTOM_ACCOUNTS_FILE, custom_map)
        else:
            with open(ACCOUNTS_POOL_FILE, "w", encoding="utf-8") as f:
                for c in cookies:
                    f.write(c + "\n")
    else:
        log_fn(f"{RED}[{pkg}] Đổi cookie thất bại: {msg}{RESET}")


def menu_3_select_packages():
    pkgs = find_all_roblox_packages()
    if not pkgs:
        print(f"\n{RED}[!] Không tìm thấy bản Roblox nào trên máy!{RESET}")
        input("Nhấn Enter để quay lại...")
        return

    print(f"\n{CYAN}{BOLD}=== DANH SÁCH TẤT CẢ ROBLOX & CLONE TÌM THẤY ({len(pkgs)}) ==={RESET}")
    for i, p in enumerate(pkgs, 1):
        uname, _ = get_username_from_package(p)
        print(f"  {GREEN}{i:2d}.{RESET} {WHITE}{p:<28}{RESET} {GRAY}({uname}){RESET}")

    raw = input(f"\n{YELLOW}Nhập số thứ tự muốn chọn (VD: 1,2,3 hoặc 1-5 hoặc all): {RESET}").strip().lower()
    chosen = []
    if raw == "all":
        chosen = pkgs
    else:
        for part in raw.split(","):
            part = part.strip()
            if "-" in part:
                a, b = part.split("-", 1)
                if a.isdigit() and b.isdigit():
                    for idx in range(int(a), int(b) + 1):
                        if 1 <= idx <= len(pkgs) and pkgs[idx - 1] not in chosen:
                            chosen.append(pkgs[idx - 1])
            elif part.isdigit():
                idx = int(part)
                if 1 <= idx <= len(pkgs) and pkgs[idx - 1] not in chosen:
                    chosen.append(pkgs[idx - 1])

    if not chosen:
        print(f"{RED}[!] Lựa chọn không hợp lệ.{RESET}")
        time.sleep(1.2)
        return

    mode_link = input(f"{CYAN}Dùng 1 link chung cho tất cả (y) hay nhập riêng từng tab (n)? [Y/n]: {RESET}").strip().lower()
    selected = load_json(PACKAGES_FILE, {})
    if mode_link != "n":
        link = input(f"{WHITE}Nhập Link Server VIP / Share Link / Place ID: {RESET}").strip()
        for p in chosen:
            selected[p] = link
    else:
        for p in chosen:
            link = input(f"{WHITE}Link cho {CYAN}{p}{WHITE}: {RESET}").strip()
            selected[p] = link

    save_json(PACKAGES_FILE, selected)
    print(f"{GREEN}[✓] Đã lưu {len(chosen)} package vào cấu hình XUANTAM REJON!{RESET}")
    time.sleep(1.2)


def menu_4_list_selected():
    selected = load_json(PACKAGES_FILE, {})
    print(f"\n{CYAN}{BOLD}=== DANH SÁCH PACKAGE ĐÃ CHỌN ({len(selected)}) ==={RESET}")
    if not selected:
        print(f"  {YELLOW}(Trống - Hãy dùng mục 3 hoặc 5 để thêm){RESET}")
    else:
        for i, (pkg, link) in enumerate(selected.items(), 1):
            uname, _ = get_username_from_package(pkg)
            short_link = (link[:42] + "...") if len(link) > 45 else (link or "(Trang chủ)")
            print(f"  {GREEN}{i:2d}.{RESET} {WHITE}{pkg:<25}{RESET} | {CYAN}{uname:<15}{RESET} | {GRAY}{short_link}{RESET}")
    input(f"\n{WHITE}Nhấn Enter để quay lại Menu...{RESET}")


def menu_5_auto_select_all():
    pkgs = find_all_roblox_packages()
    if not pkgs:
        print(f"\n{RED}[!] Không tìm thấy bản Roblox nào trên máy!{RESET}")
        input("Nhấn Enter để quay lại...")
        return

    print(f"\n{GREEN}[✓] Tìm thấy {len(pkgs)} bản Roblox/Clone:{RESET}")
    for p in pkgs:
        print(f"   - {CYAN}{p}{RESET}")
    link = input(f"\n{WHITE}Nhập 1 Link Server / Place ID áp dụng cho TẤT CẢ: {RESET}").strip()
    selected = {p: link for p in pkgs}
    save_json(PACKAGES_FILE, selected)
    print(f"{GREEN}[✓] Đã gán link thành công cho toàn bộ {len(pkgs)} package!{RESET}")
    time.sleep(1.2)


def menu_6_open_all_tabs(cfg):
    selected = load_json(PACKAGES_FILE, {})
    if not selected:
        pkgs = find_all_roblox_packages()
        selected = {p: "" for p in pkgs}
    if not selected:
        print(f"{RED}[!] Không có package nào để mở!{RESET}")
        time.sleep(1.2)
        return

    deploy_local_lua_scripts(list(selected.keys()), cfg)
    stagger = max(2, int(cfg.get("launch_stagger_sec", 8)))
    print(f"\n{CYAN}[XUANTAM REJON] Đang mở lần lượt {len(selected)} tab Roblox (cách nhau {stagger}s)...{RESET}")
    for idx, (pkg, link) in enumerate(selected.items(), 1):
        print(f"  {GREEN}[{idx}/{len(selected)}]{RESET} Opening {WHITE}{pkg}{RESET}...")
        launch_roblox_package(pkg, link, use_bypass=False)
        if idx < len(selected):
            time.sleep(stagger)
    print(f"{GREEN}[✓] Đã mở xong tất cả các tab!{RESET}")
    time.sleep(1.2)


def menu_7_login_via_cookie():
    pkgs = find_all_roblox_packages()
    if not pkgs:
        print(f"{RED}[!] Không tìm thấy bản Roblox nào!{RESET}")
        time.sleep(1.2)
        return

    print(f"\n{CYAN}{BOLD}=== NẠP COOKIE (.ROBLOSECURITY) VÀO CLONE ==={RESET}")
    for i, p in enumerate(pkgs, 1):
        uname, _ = get_username_from_package(p)
        print(f"  {GREEN}{i:2d}.{RESET} {WHITE}{p:<28}{RESET} {GRAY}({uname}){RESET}")
    print(f"  {YELLOW} 0.{RESET} Nạp hàng loạt từ file {CYAN}{ACCOUNTS_POOL_FILE}{RESET}")

    choice = input(f"\n{WHITE}Chọn số thứ tự package (hoặc 0 để nạp hàng loạt): {RESET}").strip()
    if choice == "0":
        if not os.path.exists(ACCOUNTS_POOL_FILE):
            print(f"{RED}[!] Không tìm thấy file {ACCOUNTS_POOL_FILE}{RESET}")
            time.sleep(1.5)
            return
        with open(ACCOUNTS_POOL_FILE, "r", encoding="utf-8") as f:
            cookies = [ln.strip() for ln in f if ln.strip() and not ln.strip().startswith("#")]
        if not cookies:
            print(f"{RED}[!] File trống, chưa có cookie nào!{RESET}")
            time.sleep(1.5)
            return
        for pkg, ck in zip(pkgs, cookies):
            ok, msg = inject_cookie_to_package(pkg, ck)
            print(f"  {GREEN if ok else RED}[{pkg}] {msg}{RESET}")
        input("\nNhấn Enter để quay lại...")
        return

    if choice.isdigit() and 1 <= int(choice) <= len(pkgs):
        target_pkg = pkgs[int(choice) - 1]
        ck = input(f"{WHITE}Dán cookie .ROBLOSECURITY cho {CYAN}{target_pkg}{WHITE}: {RESET}").strip()
        ok, msg = inject_cookie_to_package(target_pkg, ck)
        print(f"{GREEN if ok else RED}[{target_pkg}] {msg}{RESET}")
        time.sleep(1.5)


def menu_8_logout_roblox():
    pkgs = find_all_roblox_packages()
    if not pkgs:
        print(f"{RED}[!] Không tìm thấy bản Roblox nào!{RESET}")
        time.sleep(1.2)
        return

    print(f"\n{CYAN}{BOLD}=== ĐĂNG XUẤT ROBLOX (LOGOUT) ==={RESET}")
    for i, p in enumerate(pkgs, 1):
        uname, _ = get_username_from_package(p)
        print(f"  {GREEN}{i:2d}.{RESET} {WHITE}{p:<28}{RESET} {GRAY}({uname}){RESET}")
    raw = input(f"\n{YELLOW}Nhập số package muốn Logout (hoặc 'all' cho tất cả): {RESET}").strip().lower()
    targets = pkgs if raw == "all" else [pkgs[int(raw) - 1]] if (raw.isdigit() and 1 <= int(raw) <= len(pkgs)) else []
    for pkg in targets:
        run_cmd(f"am force-stop {pkg}")
        for db in get_cookie_db_paths(pkg):
            if os.path.exists(db):
                try:
                    conn = sqlite3.connect(db)
                    conn.execute("DELETE FROM cookies WHERE host_key LIKE '%roblox.com%'")
                    conn.commit()
                    conn.close()
                except Exception:
                    pass
        run_cmd(f"rm -rf '/data/data/{pkg}/files/appData/LocalStorage/appStorage.json'")
        print(f"  {GREEN}[✓] Đã đăng xuất sạch {pkg}{RESET}")
    time.sleep(1.2)


def menu_9_fix_login_cookie():
    pkgs = find_all_roblox_packages()
    if len(pkgs) < 2:
        print(f"{RED}[!] Cần ít nhất 2 bản Roblox/Clone trên máy để sao chép phiên đăng nhập!{RESET}")
        time.sleep(1.5)
        return

    print(f"\n{CYAN}{BOLD}=== FIX LOGIN COOKIE (COPY TỪ PACKAGE ĐÃ ĐĂNG NHẬP) ==={RESET}")
    for i, p in enumerate(pkgs, 1):
        uname, _ = get_username_from_package(p)
        print(f"  {GREEN}{i:2d}.{RESET} {WHITE}{p:<28}{RESET} {GRAY}({uname}){RESET}")

    src_in = input(f"\n{WHITE}Chọn số package NGUỒN (đã login sẵn): {RESET}").strip()
    if not (src_in.isdigit() and 1 <= int(src_in) <= len(pkgs)):
        return
    src_pkg = pkgs[int(src_in) - 1]

    dst_in = input(f"{WHITE}Chọn số package ĐÍCH (hoặc 'all' để copy sang tất cả clone còn lại): {RESET}").strip().lower()
    targets = [p for p in pkgs if p != src_pkg] if dst_in == "all" else (
        [pkgs[int(dst_in) - 1]] if (dst_in.isdigit() and 1 <= int(dst_in) <= len(pkgs)) else []
    )

    run_cmd(f"am force-stop {src_pkg}")
    src_wv = f"/data/data/{src_pkg}/app_webview"
    if not os.path.isdir(src_wv):
        print(f"{RED}[!] Package nguồn {src_pkg} chưa có dữ liệu app_webview!{RESET}")
        time.sleep(1.5)
        return

    for dst_pkg in targets:
        run_cmd(f"am force-stop {dst_pkg}")
        dst_wv = f"/data/data/{dst_pkg}/app_webview"
        run_cmd(f"rm -rf '{dst_wv}'")
        run_cmd(f"cp -af '{src_wv}' '{dst_wv}'")
        fix_permissions(dst_pkg, dst_wv)
        print(f"  {GREEN}[✓] Đã đồng bộ login cookie từ {src_pkg} -> {dst_pkg}{RESET}")
    time.sleep(1.5)


def menu_10_export_cookies():
    pkgs = find_all_roblox_packages()
    print(f"\n{CYAN}{BOLD}=== XUẤT COOKIE CỤC BỘ (KHÔNG GỬI ĐI ĐÂU) ==={RESET}")
    exported = []
    for pkg in pkgs:
        ck = extract_cookie_from_package(pkg)
        uname, _ = get_username_from_package(pkg)
        if ck:
            exported.append((pkg, uname, ck))
            print(f"  {GREEN}[✓] {pkg} ({uname}):{RESET} {GRAY}{ck[:38]}...{RESET}")
        else:
            print(f"  {YELLOW}[-] {pkg}: Chưa đăng nhập hoặc cookie trống{RESET}")

    if exported:
        with open(EXPORT_COOKIES_FILE, "w", encoding="utf-8") as f:
            f.write(f"# XUANTAM REJON Local Cookie Export - {datetime.now()}\n")
            for pkg, uname, ck in exported:
                f.write(f"{pkg} | {uname} | {ck}\n")
        print(f"\n{GREEN}[✓] Đã lưu {len(exported)} cookie vào file nội bộ:\n    {WHITE}{EXPORT_COOKIES_FILE}{RESET}")
    else:
        print(f"\n{RED}[!] Không xuất được cookie nào.{RESET}")
    input("\nNhấn Enter để quay lại...")


def menu_11_set_android_id():
    _, cur_id, _ = run_cmd("settings get secure android_id")
    print(f"\n{CYAN}{BOLD}=== QUẢN LÝ ANDROID ID (BYPASS DEVICE BAN) ==={RESET}")
    print(f"  Android ID hiện tại: {GREEN}{cur_id}{RESET}")
    print(f"  {WHITE}1.{RESET} Tạo ngẫu nhiên Android ID mới (16 ký tự hex)")
    print(f"  {WHITE}2.{RESET} Nhập thủ công Android ID")
    print(f"  {WHITE}0.{RESET} Quay lại")
    c = input(f"\n{WHITE}Chọn: {RESET}").strip()
    new_id = ""
    if c == "1":
        new_id = hashlib.md5(f"{time.time()}_{random.random()}".encode()).hexdigest()[:16]
    elif c == "2":
        new_id = input("Nhập 16 ký tự hex (0-9, a-f): ").strip().lower()
    if new_id and re.fullmatch(r"[0-9a-f]{16}", new_id):
        run_cmd(f"settings put secure android_id {new_id}")
        print(f"{GREEN}[✓] Đã đổi Android ID thành: {WHITE}{new_id}{RESET}")
        time.sleep(1.5)


def menu_12_download_apk_gofile():
    print(f"\n{CYAN}{BOLD}=== TẢI APK TỪ GOFILE VỀ MÁY ==={RESET}")
    url = input(f"{WHITE}Dán link GoFile (VD: https://gofile.io/d/xxxxxx): {RESET}").strip()
    m = re.search(r"gofile\.io/d/([a-zA-Z0-9]+)", url)
    if not m:
        print(f"{RED}[!] Link GoFile không hợp lệ!{RESET}")
        time.sleep(1.5)
        return

    content_id = m.group(1)
    try:
        print(f"{YELLOW}[*] Đang lấy token khách từ GoFile...{RESET}")
        req_acc = urllib.request.Request(
            "https://api.gofile.io/accounts",
            data=b"",
            headers={"User-Agent": "Mozilla/5.0"},
            method="POST",
        )
        with urllib.request.urlopen(req_acc, timeout=15) as resp:
            acc_data = json.loads(resp.read().decode("utf-8"))
        token = acc_data["data"]["token"]

        req_cnt = urllib.request.Request(
            f"https://api.gofile.io/contents/{content_id}?wt=4fd6sg89d7s6",
            headers={"Authorization": f"Bearer {token}", "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req_cnt, timeout=15) as resp:
            cnt_data = json.loads(resp.read().decode("utf-8"))

        children = cnt_data.get("data", {}).get("children", {})
        apk_item = None
        for _, item in children.items():
            if str(item.get("name", "")).lower().endswith(".apk"):
                apk_item = item
                break
        if not apk_item and children:
            apk_item = next(iter(children.values()))

        if not apk_item:
            print(f"{RED}[!] Không tìm thấy file APK trong link GoFile này.{RESET}")
            time.sleep(1.5)
            return

        dl_link = apk_item["link"]
        fname = apk_item["name"]
        out_path = os.path.join("/storage/emulated/0/Download", fname)
        print(f"{CYAN}[*] Đang tải {fname} -> {out_path} ...{RESET}")

        req_dl = urllib.request.Request(
            dl_link,
            headers={"Cookie": f"accountToken={token}", "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req_dl, timeout=120) as r, open(out_path, "wb") as out_f:
            shutil.copyfileobj(r, out_f)

        print(f"{GREEN}[✓] Tải hoàn tất: {out_path}{RESET}")
        inst = input(f"{YELLOW}Bạn có muốn cài đặt ngay APK này không? [y/N]: {RESET}").strip().lower()
        if inst == "y":
            print(f"{CYAN}[*] Đang cài đặt APK...{RESET}")
            rc, out, err = run_cmd(f"pm install -r '{out_path}'", timeout=120)
            print(f"{GREEN if rc == 0 else RED}{out or err}{RESET}")
    except Exception as e:
        print(f"{RED}[!] Lỗi tải GoFile: {e}{RESET}")
    input("\nNhấn Enter để quay lại...")


def menu_13_configuration(cfg):
    while True:
        clear_screen()
        print(BANNER_ART)
        print(f"{CYAN}{BOLD}=== ⚙ XUANTAM REJON CONFIGURATION ==={RESET}\n")
        print(f"  {GREEN}1.{RESET} Check executor method      : {CYAN}{cfg['check_executor_method']}{RESET}")
        print(f"  {GREEN}2.{RESET} Change accounts            : {format_status_bool(cfg['change_accounts'])}")
        print(f"  {GREEN}3.{RESET} Change accounts custom     : {format_status_bool(cfg['change_accounts_custom'])}")
        print(f"  {GREEN}4.{RESET} Change acc face id         : {format_status_bool(cfg['change_acc_face_id'])}")
        print(f"  {GREEN}5.{RESET} Change acc captcha lock    : {format_status_bool(cfg['change_acc_captcha_lock'])}")
        print(f"  {GREEN}6.{RESET} Check UI time (giây)       : {WHITE}{cfg['check_ui_time']}{RESET}")
        print(f"  {GREEN}7.{RESET} Auto block                 : {format_status_bool(cfg['auto_block'])}")
        print(f"  {GREEN}8.{RESET} Auto Delta Mode            : {CYAN}{cfg['auto_delta_mode']}{RESET}")
        print(f"  {GREEN}9.{RESET} Delay mở từng tab (giây)   : {WHITE}{cfg['launch_stagger_sec']}{RESET}")
        print(f" {GREEN}10.{RESET} Peak Headless v8.3 Lua     : {format_status_bool(cfg['deploy_headless_lua'])}")
        print(f"  {RED}0.{RESET} Lưu & Quay lại Menu chính\n")

        c = input(f"{RED}Chọn mục cần chỉnh: {RESET}").strip()
        if c == "0":
            save_json(CONFIG_FILE, cfg)
            break
        elif c == "1":
            modes = ["bridge+ui", "bridge", "process"]
            cur = cfg.get("check_executor_method", "bridge+ui")
            cfg["check_executor_method"] = modes[(modes.index(cur) + 1) % len(modes)] if cur in modes else "bridge+ui"
        elif c == "2":
            cfg["change_accounts"] = not cfg["change_accounts"]
        elif c == "3":
            cfg["change_accounts_custom"] = not cfg["change_accounts_custom"]
        elif c == "4":
            cfg["change_acc_face_id"] = not cfg["change_acc_face_id"]
        elif c == "5":
            cfg["change_acc_captcha_lock"] = not cfg["change_acc_captcha_lock"]
        elif c == "6":
            val = input("Nhập thời gian Check UI time (giây, mặc định 180): ").strip()
            if val.isdigit() and int(val) >= 15:
                cfg["check_ui_time"] = int(val)
        elif c == "7":
            cfg["auto_block"] = not cfg["auto_block"]
        elif c == "8":
            dmodes = ["auto", "delta", "codex", "arceusx", "fluxus", "off"]
            cur = cfg.get("auto_delta_mode", "auto")
            cfg["auto_delta_mode"] = dmodes[(dmodes.index(cur) + 1) % len(dmodes)] if cur in dmodes else "auto"
        elif c == "9":
            val = input("Nhập độ trễ mở giữa các tab (giây, khuyên dùng 10-15 cho Redfinger): ").strip()
            if val.isdigit() and int(val) >= 1:
                cfg["launch_stagger_sec"] = int(val)
        elif c == "10":
            cfg["deploy_headless_lua"] = not cfg["deploy_headless_lua"]
        save_json(CONFIG_FILE, cfg)


# ==================== MENU CHÍNH ====================
def main_menu():
    if os.geteuid() != 0:
        print(f"{YELLOW}[!] Cảnh báo: Bạn chưa chạy bằng quyền Root (su). Đang tự động nâng quyền...{RESET}")
        os.execvp("su", ["su", "-c", f"python3 {os.path.abspath(__file__)}"])

    ensure_storage()
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)

    while True:
        clear_screen()
        print(BANNER_ART)
        print_status_header(cfg, show_sys_stats=False)
        print(f"\n                 {YELLOW}{BOLD}⚡ XUANTAM REJON Menu{RESET}")
        print(f"{GRAY}+----+------------------------------------------------------+{RESET}")
        print(f"{GRAY}|    | {BLUE}— Auto Rejoin —                                      {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}1  {GRAY}| {CYAN}Start auto rejoin                                    {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}2  {GRAY}| {CYAN}Start auto rejoin with bypass                        {GRAY}|{RESET}")
        print(f"{GRAY}+----+------------------------------------------------------+{RESET}")
        print(f"{GRAY}|    | {BLUE}— Server Setup —                                     {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}3  {GRAY}| {CYAN}Select packages & assign server link                 {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}4  {GRAY}| {CYAN}List selected packages                               {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}5  {GRAY}| {CYAN}Auto-select all Roblox packages with one link        {GRAY}|{RESET}")
        print(f"{GRAY}+----+------------------------------------------------------+{RESET}")
        print(f"{GRAY}|    | {BLUE}— Tabs —                                             {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}6  {GRAY}| {CYAN}Open all Roblox tabs                                 {GRAY}|{RESET}")
        print(f"{GRAY}+----+------------------------------------------------------+{RESET}")
        print(f"{GRAY}|    | {BLUE}— Account / Cookie —                                 {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}7  {GRAY}| {CYAN}Login via cookie                                     {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}8  {GRAY}| {CYAN}Logout Roblox                                        {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}9  {GRAY}| {CYAN}Fix login cookie (copy from existing package)        {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}10 {GRAY}| {CYAN}Export cookies from packages                         {GRAY}|{RESET}")
        print(f"{GRAY}+----+------------------------------------------------------+{RESET}")
        print(f"{GRAY}|    | {BLUE}— System —                                           {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}11 {GRAY}| {CYAN}Set Android ID                                       {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}12 {GRAY}| {CYAN}Download APK from GoFile                             {GRAY}|{RESET}")
        print(f"{GRAY}+----+------------------------------------------------------+{RESET}")
        print(f"{GRAY}| {PURPLE}13 {GRAY}| {GREEN}⚙ Configuration                                      {GRAY}|{RESET}")
        print(f"{GRAY}| {PURPLE}14 {GRAY}| {RED}Exit                                                 {GRAY}|{RESET}")
        print(f"{GRAY}+----+------------------------------------------------------+{RESET}")

        choice = input(f"\n{RED}Enter choice: {RESET}").strip()

        if choice == "1":
            menu_1_or_2_auto_rejoin(cfg, use_bypass=False)
        elif choice == "2":
            menu_1_or_2_auto_rejoin(cfg, use_bypass=True)
        elif choice == "3":
            menu_3_select_packages()
        elif choice == "4":
            menu_4_list_selected()
        elif choice == "5":
            menu_5_auto_select_all()
        elif choice == "6":
            menu_6_open_all_tabs(cfg)
        elif choice == "7":
            menu_7_login_via_cookie()
        elif choice == "8":
            menu_8_logout_roblox()
        elif choice == "9":
            menu_9_fix_login_cookie()
        elif choice == "10":
            menu_10_export_cookies()
        elif choice == "11":
            menu_11_set_android_id()
        elif choice == "12":
            menu_12_download_apk_gofile()
        elif choice == "13":
            menu_13_configuration(cfg)
        elif choice == "14":
            print(f"{GREEN}Đã thoát XUANTAM REJON.{RESET}")
            break


if __name__ == "__main__":
    main_menu()
