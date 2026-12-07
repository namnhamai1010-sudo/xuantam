cat << 'EOF' > /data/data/com.termux/files/home/xuantam_rejoin.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
XUANTAM REJON - Multi-Clone Roblox Auto Rejoin & Manager (100% Local / No Remote Telemetry)
Tích hợp Full Peak Headless v8.3 (110+ FFlags, Compatibility Lighting, RenderStepped/Remote Prune)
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

# ==================== 1. LUA BRIDGE CỤC BỘ (KHÔNG GỬI DỮ LIỆU RA NGOÀI) ====================
LUA_BRIDGE_SCRIPT = r"""-- XUANTAM REJON: Local Heartbeat Bridge (100% Offline / No Remote Commands)
local BRIDGE_VER = 13
if getgenv and getgenv().__XUANTAM_BRIDGE_VER == BRIDGE_VER then return end
if getgenv then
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
    local frames = 0
    local lastWin = os.clock()

    RunService.Heartbeat:Connect(function()
        frames = frames + 1
    end)

    local function detectDisconnectCode()
        local errCode = 0
        pcall(function()
            local ec = GuiService:GetErrorCode()
            if ec and ec.Value and ec.Value > 0 then
                errCode = ec.Value
            end
        end)
        if errCode > 0 then
            return tostring(errCode), true
        end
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
                        if hit then
                            promptErr = hit
                            break
                        end
                    end
                end
                if promptErr == "" then promptErr = "PROMPT" end
            end
        end)
        return promptErr, hasPrompt
    end

    while true do
        pcall(function()
            local nowC = os.clock()
            local dt = math.max(0.1, nowC - lastWin)
            local fps = math.floor((frames / dt) + 0.5)
            frames = 0
            lastWin = nowC

            local errStr, hasPrompt = detectDisconnectCode()
            local gameLoaded = false
            pcall(function() gameLoaded = (game:IsLoaded() == true) end)
            local worldReady = gameLoaded
            if gameLoaded and tonumber(game.GameId) == 3317771874 then
                local psReady = false
                pcall(function()
                    local lib = ReplicatedStorage and ReplicatedStorage:FindFirstChild("Library")
                    if lib and lib:GetAttribute("IsLoaded") == true and lp:GetAttribute("__LOADED") == true then
                        psReady = true
                    end
                end)
                worldReady = psReady
            end

            local payload = {
                brand = "XUANTAM REJON",
                user_id = uid,
                username = lp.Name,
                game_id = game.GameId,
                place_id = game.PlaceId,
                job_id = game.JobId,
                fps = fps,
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
        end)
        task.wait(5.0)
    end
end)
"""

# ==================== 2. LUA OVERLAY TÊN TÀI KHOẢN (NỀN ĐEN CHỮ TRẮNG) ====================
LUA_TABNAME_SCRIPT = r"""-- XUANTAM REJON: Account Overlay Label (High Contrast Black/White)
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
    lbl.Size = UDim2.new(0, 220, 0, 22)
    lbl.Position = UDim2.new(0.5, -110, 0, 2)
    lbl.BackgroundColor3 = Color3.fromRGB(0, 0, 0)
    lbl.BackgroundTransparency = 0.1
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

# ==================== 3. LUA FULL PEAK HEADLESS v8.3 (ÉP RAM + CPU TỐI ĐA) ====================
LUA_HEADLESS_SCRIPT = r"""--!optimize 2
-- XUANTAM REJON: Peak Headless v8.3 (Zero-Thrash RAM-First + 110+ FFlags + RenderStepped/Remote Prune)
local HEADLESS_CFG_SIG = "xuantam_v83_true_12_8_192_opt118"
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
local fpsBoostUntil = GOVERNOR_BOOT_CLOCK + 120

local function currentFpsCap()
    local nowC = os.clock()
    if IDLE_FPS_CAP >= TARGET_FPS_CAP or nowC < fpsBoostUntil or (nowC - GOVERNOR_BOOT_CLOCK) < 75 then
        return TARGET_FPS_CAP
    end
    local okWait, holdBoot = pcall(function()
        local rs = game:GetService("ReplicatedStorage")
        local lib = rs and rs:FindFirstChild("Library")
        if lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables"))) then
            local pl = game:GetService("Players").LocalPlayer
            if pl and pl:GetAttribute("__LOADED") ~= true and (nowC - GOVERNOR_BOOT_CLOCK) < 150 then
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
            pcall(sethiddenproperty, ws, "RenderingCacheOptimizations", Enum.RenderingCacheOptimizationMode.Enabled)
            pcall(sethiddenproperty, ws, "PlayerCharacterDestroyBehavior", Enum.PlayerCharacterDestroyBehavior.Enabled)
        end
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
    ["ArrowHolder"] = true, ["RandomDrops"] = true, ["GoalsSide"] = true, ["MainLeft"] = true,
    ["ProgressBars"] = true, ["Notifications"] = true, ["Tutorial"] = true, ["DummyGui"] = true,
    ["IslandChanged"] = true, ["RankUp"] = true, ["MasteryPerk"] = true, ["Rebirth"] = true,
    ["_PETMODELS"] = true, ["ExclusiveShop"] = true, ["Inventory"] = true, ["_MACHINES"] = true,
    ["Guilds"] = true, ["Rank"] = true, ["Leagues"] = true, ["_INSTANCES"] = true, ["_MISC"] = true,
    ["EventPass"] = true, ["InventorySelect"] = true, ["PaidPowerup"] = true, ["TradeWindow"] = true,
    ["ExclusiveRaffle"] = true, ["FeastPass"] = true, ["WagerWindow"] = true, ["Enchants"] = true,
    ["Mastery"] = true, ["Ultimates"] = true, ["TeleportMap"] = true, ["BoothHistory"] = true,
    ["SecurityPin"] = true, ["Message"] = true, ["BoothPrompt"] = true, ["FarmInventory"] = true,
    ["Box"] = true, ["FreePet"] = true, ["PlayerProfile"] = true, ["LoginStreak"] = true,
    ["InviteFriends"] = true, ["TradeHistory"] = true, ["Settings"] = true, ["LuckyBlockDeal"] = true,
    ["FantasypackDeal"] = true, ["StarterpackDeal"] = true, ["Changelog"] = true, ["RaidSummary"] = true,
    ["GrinchRaidSummary"] = true, ["Keybinds"] = true, ["FarmingGoalsSide"] = true, ["Goal"] = true,
    ["FarmMessage"] = true, ["WelcomeBack"] = true, ["WelcomeBackIntro"] = true, ["HatchSettings"] = true,
    ["RebirthDetails"] = true, ["MainMobile"] = true, ["WelcomeBackReveal"] = true,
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
    local CoreGuiSvc = game:GetService("CoreGui")

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    local VISUAL_PATTERNS = {
        "eggopeningfrontend", "egg opening", "guifx", "worldfx", "machine animations",
        "vfx", "turkeyfx", "particle", "sound", "music", "ambient", "footstep",
        "minimap", "balloon", "rainbow trail", "guifx.rainbow", "arrow3d", "arrowpointer",
        "camerashake", "screenshake", "firework", "confetti", "wings hud", "ultimates hud",
        "leveling xp bar", "bottom buttons", "hide important ui", "achievements", "weather",
        "popup", "toast", "banner", "lighting manager", "card flashing", "player statues",
        "mini leaderboards", "spawn leaderboards", "league leaderboards", "adminshows",
        "misc.water", "tilevisibility", "pumpkintycooncmds.shore", "clientboat",
        "cameramodule", "dynamicthumbstick", "touchjump", "statue", "emotes",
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
        "contest", "gift", "wild", "cocoa", "mysterystorecmds", "buffcmds",
    }
    local HARD_PROTECT = {
        "handshake", "anticheat", "anti-cheat", "antiafk", "anti afk", "antiidle", "idled", "kick", "ping",
        "replicat", "loader", "remote", "network", "teleport", "heartbeatcheck",
        "library.functions.adddebris", "adddebris", "mysterystorecmds.swap", "mysterystorecmds.pad",
    }

    local function matchesAny(str, list)
        local low = string.lower(tostring(str or ""))
        for _, pat in ipairs(list) do
            if low:find(pat, 1, true) then return true end
        end
        return false
    end

    local function relPath(str)
        local sp = tostring(str or "")
        for _, pre in ipairs({ "Players." .. lp.Name .. ".", "Workspace." .. lp.Name .. ".", "ReplicatedStorage.", "ReplicatedFirst.", "StarterPlayer." }) do
            if sp:sub(1, #pre) == pre then return sp:sub(#pre + 1) end
        end
        return sp
    end

    local function isProtectedCore(str)
        local low = string.lower(relPath(str))
        for _, hp in ipairs(HARD_PROTECT) do
            if low:find(hp, 1, true) then return true end
        end
        if low:find("eggopening", 1, true) or low:find("worldfx", 1, true) or low:find("guifx", 1, true) then
            return false
        end
        return matchesAny(low, CORE_WHITELIST)
    end

    local function isPs99Game()
        local lib = ReplicatedStorage:FindFirstChild("Library")
        return lib ~= nil and (lib:FindFirstChild("Variables") ~= nil or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables") ~= nil))
    end

    local PROTECTED_GUI_KEYWORDS = {
        "kaitun", "xuantam", "dashboard", "hub", "delta",
        "fluent", "rayfield", "orion", "windui", "linoria", "maclib",
        "luarmor", "redz", "hoho", "banana", "speedhub",
    }

    local function isProtectedGui(sg)
        if not sg then return true end
        local n = sg.Name
        if n == "XuantamTabLabel" or n == "XuantamNo3dBackdrop" or n == "Kaitun_Dashboard_UI" then
            return true
        end
        local low = string.lower(n)
        for _, kw in ipairs(PROTECTED_GUI_KEYWORDS) do
            if low:find(kw, 1, true) ~= nil then return true end
        end
        if isPs99Game() and PS99_RUNTIME_MUTE_GUIS[n] then
            return false
        end
        return false
    end

    local function pruneVisualRenderLoops()
        if not getconnections then return end
        local isPs99 = isPs99Game()
        local function scanSignal(sig, isRender)
            if not sig then return end
            local okC, conns = pcall(getconnections, sig)
            if not okC or not conns then return end
            for _, c in ipairs(conns) do
                pcall(function()
                    if not c or not c.Enabled or not c.Function then return end
                    if iscclosure and iscclosure(c.Function) then return end
                    local okS, src = pcall(function() return debug and debug.info and debug.info(c.Function, "s") end)
                    if not okS or type(src) ~= "string" or src == "" or src == "[C]" then return end
                    local rel = relPath(src)
                    if isProtectedCore(rel) then return end
                    if isPs99 and matchesAny(rel, VISUAL_PATTERNS) then
                        c:Disable()
                    elseif isRender and DISABLE_3D_RENDER and matchesAny(rel, { "frontend", "gui", "hud", "cameramodule", "vfx", "guifx", "worldfx" }) then
                        c:Disable()
                    end
                end)
            end
        end
        scanSignal(RunService.RenderStepped, true)
        pcall(function() if RunService.PreRender then scanSignal(RunService.PreRender, true) end end)
        scanSignal(RunService.Heartbeat, false)
        scanSignal(RunService.Stepped, false)
    end

    local PS99_EXACT_FX_REMOTES = {
        ["TNT_Animate"] = true, ["Pets_ReplicateChanges"] = true, ["Breakables_UpdatePets"] = true,
        ["Breakables_Bonus"] = true, ["Breakables_DestroyEffect"] = true, ["Enchant_Equip_Animation"] = true,
        ["Fruits: Activated"] = true, ["Potions: Activated"] = true, ["Potions: Particles"] = true,
        ["New Machine VFX"] = true, ["Magic Orbs: Fire"] = true, ["Lootbags_Effect"] = true,
        ["Gold Machine: Activate"] = true, ["Rainbow Machine: Activate"] = true, ["Eggs_PlayOpenAnimation"] = true,
    }
    local function SHARED_FX_NOOP() end
    local function muteVisualRemoteListeners()
        if not getconnections or not isPs99Game() then return end
        pcall(function()
            local net = ReplicatedStorage:FindFirstChild("Network")
            if not net then return end
            for _, inst in ipairs(net:GetDescendants()) do
                if (inst:IsA("RemoteEvent") or inst:IsA("UnreliableRemoteEvent")) and PS99_EXACT_FX_REMOTES[inst.Name] then
                    local okC, conns = pcall(getconnections, inst.OnClientEvent)
                    if okC and conns then
                        for _, c in ipairs(conns) do
                            pcall(function()
                                if c and c.Enabled and c.Function ~= SHARED_FX_NOOP then
                                    c:Disable()
                                end
                            end)
                        end
                    end
                end
            end
        end)
    end

    local function stripLightingAndTerrain()
        pcall(function()
            local lib = ReplicatedStorage:FindFirstChild("Library")
            local varsInst = lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables")))
            if varsInst and varsInst:IsA("ModuleScript") then
                local okV, vars = pcall(require, varsInst)
                if okV and type(vars) == "table" then vars.PotatoMode = true end
            end
        end)
        pcall(function()
            Lighting.GlobalShadows = false
            Lighting.FogEnd = 9e9
            Lighting.Brightness = 0
            for _, c in ipairs(Lighting:GetChildren()) do
                if c:IsA("PostEffect") then pcall(function() c.Enabled = false end)
                elseif c:IsA("Atmosphere") then pcall(function() c.Density = 0; c.Haze = 0 end)
                elseif c:IsA("Clouds") then pcall(function() c.Enabled = false; c.Cover = 0 end)
                elseif c:IsA("Sky") then
                    pcall(function()
                        c.SkyboxBk = ""; c.SkyboxDn = ""; c.SkyboxFt = ""
                        c.SkyboxLf = ""; c.SkyboxRt = ""; c.SkyboxUp = ""
                        c.SunTextureId = ""; c.MoonTextureId = ""; c.StarCount = 0
                    end)
                end
            end
        end)
        pcall(function()
            local ter = Workspace:FindFirstChildOfClass("Terrain")
            if ter then
                ter.WaterWaveSize = 0; ter.WaterWaveSpeed = 0
                ter.WaterReflectance = 0; ter.WaterTransparency = 1
                pcall(function() ter.Decoration = false end)
            end
        end)
    end

    local function stripInstance(inst)
        if not inst then return end
        local cls = inst.ClassName
        if cls == "ParticleEmitter" or cls == "Trail" or cls == "Beam" or cls == "Fire" or cls == "Smoke" or cls == "Sparkles" then
            pcall(function() inst.Enabled = false end)
        elseif cls == "PointLight" or cls == "SpotLight" or cls == "SurfaceLight" or cls == "Highlight" then
            pcall(function() inst.Enabled = false end)
        elseif cls == "Decal" or cls == "Texture" then
            pcall(function() inst.Transparency = 1; inst.Texture = "" end)
        elseif cls == "Sound" then
            pcall(function()
                inst.Volume = 0
                if inst.Looped then inst.Looped = false; inst:Stop(); inst.SoundId = "" end
            end)
        elseif cls == "BillboardGui" or cls == "SurfaceGui" then
            pcall(function() inst.Enabled = false end)
        elseif cls == "MeshPart" then
            pcall(function()
                inst.Material = Enum.Material.SmoothPlastic
                inst.CastShadow = false
                inst.Reflectance = 0
                inst.TextureID = ""
            end)
        elseif inst:IsA("BasePart") then
            pcall(function()
                inst.Material = Enum.Material.SmoothPlastic
                inst.CastShadow = false
                inst.Reflectance = 0
            end)
        end
    end

    local function mutePlayerGuiViewports()
        pcall(function()
            local pg = lp:FindFirstChildOfClass("PlayerGui")
            if not pg then return end
            for _, sg in ipairs(pg:GetChildren()) do
                if sg:IsA("ScreenGui") and not isProtectedGui(sg) then
                    if DISABLE_3D_RENDER and sg.Enabled then
                        pcall(function() sg.Enabled = false end)
                    end
                    for _, d in ipairs(sg:GetDescendants()) do
                        local c = d.ClassName
                        if c == "ViewportFrame" or c == "VideoFrame" then
                            pcall(function() d.Visible = false end)
                        elseif c == "ImageLabel" or c == "ImageButton" then
                            pcall(function() d.Image = "" end)
                        elseif c == "UIGradient" or c == "UIStroke" then
                            pcall(function() d.Enabled = false end)
                        end
                    end
                end
            end
        end)
    end

    local function syncNo3dBackdrop()
        pcall(function()
            local pg = lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 5)
            if not pg then return end
            local existing = pg:FindFirstChild("XuantamNo3dBackdrop")
            if existing then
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
            fr.BackgroundColor3 = Color3.fromRGB(0, 0, 0)
            fr.BorderSizePixel = 0
            fr.Parent = sg
            sg.Parent = pg
        end)
    end

    -- Anti-AFK 20 phút chống văng Error 278
    pcall(function()
        local vu = game:GetService("VirtualUser")
        if vu then
            lp.Idled:Connect(function()
                pcall(function()
                    vu:CaptureController()
                    vu:ClickButton2(Vector2.zero)
                end)
            end)
        end
    end)

    syncNo3dBackdrop()
    stripLightingAndTerrain()
    mutePlayerGuiViewports()
    pruneVisualRenderLoops()
    muteVisualRemoteListeners()

    for i, d in ipairs(Workspace:GetDescendants()) do
        stripInstance(d)
        if i % 250 == 0 then task.wait() end
    end

    Workspace.DescendantAdded:Connect(function(inst)
        if isCurrentRun() then stripInstance(inst) end
    end)

    pcall(function()
        local pg = lp:FindFirstChildOfClass("PlayerGui")
        if pg then
            pg.ChildAdded:Connect(function(sg)
                if isCurrentRun() and sg:IsA("ScreenGui") and not isProtectedGui(sg) then
                    pcall(function() sg.Enabled = false end)
                end
            end)
        end
    end)

    while isCurrentRun() do
        task.wait(15)
        applyEngineCaps()
        mutePlayerGuiViewports()
        pruneVisualRenderLoops()
        reapplyDynamicFastFlags()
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
            f.write("# Dán mỗi dòng 1 cookie .ROBLOSECURITY vào đây\n")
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


# ==================== ĐO CPU & RAM THỰC TẾ CỦA VM (KHÔNG BỊ LỖI 100% HOST LOADAVG) ====================
_PREV_CPU_STAT = None


def get_cpu_ram_usage():
    global _PREV_CPU_STAT
    cpu_pct = 0.0
    ram_pct = 0.0
    try:
        with open("/proc/stat", "r") as f:
            parts = f.readline().split()
        if len(parts) >= 5 and parts[0] == "cpu":
            vals = [int(x) for x in parts[1:8]]
            total = sum(vals)
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            if _PREV_CPU_STAT is not None:
                dt_total = max(1, total - _PREV_CPU_STAT[0])
                dt_idle = max(0, idle - _PREV_CPU_STAT[1])
                cpu_pct = max(0.0, min(100.0, ((dt_total - dt_idle) / dt_total) * 100.0))
            _PREV_CPU_STAT = (total, idle)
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
    try:
        st = os.stat(f"/data/data/{pkg}")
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
            if row and row[0] and len(str(row[0])) > 30:
                return str(row[0]).strip()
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
    for path in [
        f"/data/data/{pkg}/files/appData/LocalStorage/appStorage.json",
        f"/storage/emulated/0/Android/data/{pkg}/files/appData/LocalStorage/appStorage.json",
    ]:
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


# ==================== EXECUTOR & BRIDGE AUTO-DEPLOY (ALL CLONES) ====================
def find_all_executor_autoexec_dirs(packages):
    dirs = set()
    for g in [
        "/storage/emulated/0/Delta/Autoexecute",
        "/storage/emulated/0/Codex/Autoexec",
        "/storage/emulated/0/Arceus X/Autoexec",
        "/storage/emulated/0/Fluxus/Autoexec",
        "/storage/emulated/0/Hydrogen/autoexec",
        "/storage/emulated/0/VegaX/Autoexec",
        "/storage/emulated/0/Cryptic/Autoexec",
        "/storage/emulated/0/Krnl/autoexec",
    ]:
        if os.path.isdir(os.path.dirname(g)):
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
    autoexec_dirs = find_all_executor_autoexec_dirs(packages)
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


def read_local_heartbeats(packages):
    hb_by_uid = {}
    hb_by_uname = {}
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
        except Exception:
            pass
    return hb_by_uid, hb_by_uname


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
    # Xóa sạch logcat cũ trước khi mở tab mới để tránh đọc nhầm log cũ
    run_cmd("logcat -c", timeout=3)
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
    """Chỉ kiểm tra URL xác minh thực sự (không bắt nhầm tên thư viện SDK khi khởi động)."""
    if not pid:
        return None
    rc, out, _ = run_cmd(f"logcat -d -t 80 --pid={pid}", timeout=4)
    if rc != 0 or not out:
        return None
    low = out.lower()
    if any(k in low for k in ["withpersona.com/verify", "persona.com/verify", "age-verification/start"]):
        return "FACE_ID"
    if any(k in low for k in ["arkoselabs.com/fc/", "funcaptcha.com/fc/"]):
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

    print(f"{GREEN}Opening all packages to refresh login files...{RESET}")
    deployed_cnt = deploy_local_lua_scripts(list(selected.keys()), cfg)
    print(f"{CYAN}[XUANTAM REJON] Deployed Peak Headless v8.3 & Bridge to {deployed_cnt} executor folder(s).{RESET}")
    get_cpu_ram_usage()  # Khởi tạo mốc đo CPU đầu tiên
    time.sleep(1.0)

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
            "last_sec_check": 0.0,
            "exec_warned": False,
        }

    event_logs = []

    def push_event(msg):
        ts_str = datetime.now().strftime("%H:%M:%S")
        event_logs.append(f"[{ts_str}] {msg}")
        if len(event_logs) > 12:
            event_logs.pop(0)

    if cfg.get("change_acc_captcha_lock"):
        push_event(f"{YELLOW}[captcha] No valid solver URLs configured - third-party sending disabled.{RESET}")

    try:
        while True:
            now = time.time()
            hb_uid, hb_uname = read_local_heartbeats(pkg_list)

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

                # Chỉ quét logcat 30 giây/lần để tiết kiệm CPU
                if (cfg.get("change_acc_face_id") or cfg.get("change_acc_captcha_lock")) and (now - st["last_sec_check"]) >= 30:
                    st["last_sec_check"] = now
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

                    if has_prompt or err_code in {"277", "278", "267", "268", "279", "529", "773", "PROMPT"}:
                        st["status"] = f"{RED}Error {err_code} -> Rejoining{RESET}"
                        push_event(f"{RED}[{pkg}] Disconnected (Code {err_code}) -> Rejoining...{RESET}")
                        run_cmd(f"am force-stop {pkg}")
                        st["launch_at"] = now + 4
                        st["launched_ts"] = 0
                        continue

                    if hb_age <= 35:
                        fps_val = hb.get("fps", 0)
                        st["status"] = f"{GREEN}Joined (FPS:{fps_val}){RESET}"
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

            time.sleep(4.0)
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
        print(f"{RED}[!] Cần ít nhất 2 bản Roblox/Clone trên máy!{RESET}")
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
        print(f" {GREEN}10.{RESET} Auto-deploy Headless Lua   : {format_status_bool(cfg['deploy_headless_lua'])}")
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


def main_menu():
    if os.geteuid() != 0:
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
EOF
su -c "export PATH=\$PATH:/data/data/com.termux/files/usr/bin && export TERM=xterm-256color && export TMPDIR=/data/data/com.termux/files/usr/tmp && export LD_LIBRARY_PATH=/data/data/com.termux/files/usr/lib && cd /storage/emulated/0/Download && python3 /data/data/com.termux/files/home/xuantam_rejoin.py"
