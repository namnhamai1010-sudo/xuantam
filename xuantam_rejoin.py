#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM HUB - TOOL REJOIN & SIÊU TỐI ƯU v3.2 (ULTRA-POTATO EDITION)
  - Quét TOÀN BỘ Roblox & mọi bản Clone (Noka, Zam, AppCloner, VNG, v.v.)
    bằng chữ ký nhân game (libroblox.so / appData)
  - Siêu tối ưu giảm lag 4 tầng:
      1. Dynamic FPS Cap (8 FPS khi bật Màn Đen AFK -> giảm 70% CPU/GPU)
      2. FFlags Ultra-Potato (tắt bóng, vân bề mặt, nước, telemetry, giảm RAM)
      3. Lua Deep Stripper (tắt CoreGui, âm thanh, hiệu ứng, batch xử lý spawn)
      4. Watchdog siêu nhẹ (os.nice(10), gộp lệnh ps, cache UserId, dọn RAM)
================================================================================
"""

import os
import sys
import re
import time
import json
import threading
import subprocess
import urllib.request
import urllib.error
from datetime import datetime

# Hạ ưu tiên CPU của tiến trình Python Watchdog để nhường toàn bộ CPU cho Roblox
try:
    os.nice(10)
except Exception:
    pass

# ==============================================================================
# CẤU HÌNH MÀU SẮC GIAO DIỆN TERMUX (ANSI)
# ==============================================================================
class Color:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    RED     = "\033[91m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    BLUE    = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN    = "\033[96m"
    WHITE   = "\033[97m"

# ==============================================================================
# ĐƯỜNG DẪN & CẤU HÌNH MẶC ĐỊNH
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "xuantam_config.json")
LOG_FILE = os.path.join(BASE_DIR, "xuantam_rejoin.log")

DEFAULT_PLACE_ID = "8737899170"  # Pet Simulator 99

DEFAULT_CONFIG = {
    "tool_name": "XUANTAM HUB REJOIN",
    "version": "3.2",
    "place_id": DEFAULT_PLACE_ID,
    "vip_server_link": "",
    "selected_packages": [],          # Rỗng = mở TẤT CẢ Roblox & mọi bản Clone tìm thấy
    "check_interval": 8,              # Chu kỳ quét 8s giúp giảm tải CPU tối đa
    "heartbeat_timeout": 60,          # Quá 60s không có nhịp tim Lua -> Rejoin
    "launch_delay": 8,                # Giãn cách mở từng tab 8s chống nghẽn CPU máy ảo
    "rejoin_cooldown": 30,            # Chống spam rejoin liên tục
    "lag_fix": {
        "apply_fflags": True,         # Ghi ClientAppSettings.json siêu nhẹ
        "optimize_android": True,     # Tắt animation, giới hạn tiến trình nền, dọn cache
        "auto_clean_ram_min": 10,     # Tự động dọn RAM mỗi 10 phút
        "lua_fix_lag": True,          # Xóa hiệu ứng, tắt âm thanh, tắt CoreGui thừa
        "lua_black_screen": True,     # Bật màn hình đen AFK tiết kiệm GPU
        "afk_fps_cap": 8,             # Giới hạn FPS khi bật Màn Đen (8 FPS cực nhẹ máy)
        "active_fps_cap": 24          # Giới hạn FPS khi tắt Màn Đen để thao tác
    },
    "web_api": {
        "enabled": False,
        "endpoint_url": "https://your-domain.com/api/v1/heartbeat",
        "api_key": "",
        "device_name": "CloudPhone-01",
        "push_interval": 20
    }
}

# ==============================================================================
# BỘ FFLAGS ULTRA-POTATO (ÉP ĐỒ HỌA THẤP NHẤT + TẮT TELEMETRY + GIẢM NGỐN RAM)
# ==============================================================================
ULTRA_POTATO_FFLAGS = {
    "DFIntTaskSchedulerTargetFps": 15,
    "FFlagDebugGraphicsPreferVulkan": False,
    "FFlagDebugGraphicsPreferOpenGLES3": True,
    "DFFlagDebugRenderForceTechnologyVoxel": True,
    "FFlagFastGPULightCulling3": True,
    "DFIntDebugFRMQualityLevelOverride": 1,
    "FIntDebugForceMSAASamples": 1,
    "FFlagDisablePostFx": True,
    "DFFlagDisableDPIScale": True,
    "FIntRenderShadowIntensity": 0,
    "FIntRenderShadowMapBias": 0,
    "DFIntTextureQualityOverride": 0,
    "DFFlagTextureQualityOverrideEnabled": True,
    "FFlagDebugSkyGray": True,
    "FFlagDebugDisableOTAMupdate": True,
    "DFIntCSGLevelOfDetailSwitchingDistance": 0,
    "DFIntCSGLevelOfDetailSwitchingDistanceL12": 0,
    "DFIntCSGLevelOfDetailSwitchingDistanceL23": 0,
    "DFIntCSGLevelOfDetailSwitchingDistanceL34": 0,
    "FFlagEnableInGameMenuModernization": False,
    "FFlagHandleAltEnterFullscreenManually": False,
    "DFFlagDebugPauseVoxelizer": True,
    "FIntTerrainArraySliceSize": 4,
    "DFIntMaxFrameBufferSize": 1,
    "FFlagGlobalWindRendering": False,
    "FFlagGlobalWindActivated": False,
    "FFlagRenderNoLowLod": False,
    "FIntFRMMinGrassDistance": 0,
    "FIntFRMMaxGrassDistance": 0,
    "FIntRenderGrassDetailStrands": 0,
    "FFlagDebugDisableTelemetryEphemeralCounter": True,
    "FFlagDebugDisableTelemetryEphemeralStat": True,
    "FFlagDebugDisableTelemetryEventIngest": True,
    "FFlagDebugDisableTelemetryPoint": True,
    "FFlagDebugDisableTelemetryV2Counter": True,
    "FFlagDebugDisableTelemetryV2Event": True,
    "FFlagDebugDisableTelemetryV2Stat": True
}

# ==============================================================================
# SCRIPT LUA SIÊU TỐI ƯU TIÊM VÀO EXECUTOR (FPS CAP + BATCH STRIP + DARK AFK)
# ==============================================================================
def build_lua_payload(enable_fix_lag=True, enable_black_screen=True, afk_fps=8, active_fps=24):
    fix_lag_flag = "true" if enable_fix_lag else "false"
    black_screen_flag = "true" if enable_black_screen else "false"
    afk_fps_val = max(3, min(30, int(afk_fps)))
    active_fps_val = max(10, min(60, int(active_fps)))

    return f"""-- [[ XUANTAM HUB REJOIN - ULTRA-POTATO COMPANION v3.2 ]]
repeat task.wait(0.5) until game:IsLoaded()

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")
local StarterGui = game:GetService("StarterGui")
local VirtualUser = game:GetService("VirtualUser")
local TeleportService = game:GetService("TeleportService")
local GuiService = game:GetService("GuiService")
local Stats = game:GetService("Stats")
local HttpService = game:GetService("HttpService")

local LocalPlayer = Players.LocalPlayer
while not LocalPlayer do
    task.wait(0.5)
    LocalPlayer = Players.LocalPlayer
end

local ENABLE_FIX_LAG = {fix_lag_flag}
local ENABLE_BLACK_SCREEN = {black_screen_flag}
local AFK_FPS_CAP = {afk_fps_val}
local ACTIVE_FPS_CAP = {active_fps_val}

local USER_ID = tostring(LocalPlayer.UserId)
local HB_FILE = "xuantam_hb_" .. USER_ID .. ".json"
local isBlackOn = ENABLE_BLACK_SCREEN

local function applyFpsCap(targetFps)
    pcall(function()
        if setfpscap then
            setfpscap(targetFps)
        end
    end)
end

-- Áp dụng giới hạn FPS ngay khi vào game
applyFpsCap(isBlackOn and AFK_FPS_CAP or ACTIVE_FPS_CAP)

-- 1. CHỐNG AFK 20 PHÚT
pcall(function()
    LocalPlayer.Idled:Connect(function()
        VirtualUser:CaptureController()
        VirtualUser:ClickButton2(Vector2.new(0, 0))
    end)
end)

-- 2. TỰ ĐỘNG RECONNECT KHI MẤT KẾT NỐI / BỊ KICK
pcall(function()
    GuiService.ErrorMessageChanged:Connect(function()
        task.wait(2)
        pcall(function()
            TeleportService:Teleport(game.PlaceId, LocalPlayer)
        end)
    end)
end)

-- 3. SIÊU FIX LAG TẬN GỐC (TẮT ÂM THANH, COREGUI, ĐỒ HỌA & GOM NHÓM XỬ LÝ SPAWN)
local function applyUltraPotatoFixLag()
    if not ENABLE_FIX_LAG then return end

    pcall(function()
        StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.All, false)
    end)
    pcall(function()
        UserSettings():GetService("UserGameSettings").MasterVolume = 0
        UserSettings():GetService("UserGameSettings").SavedQualityLevel = Enum.SavedQualitySetting.QualityLevel1
        settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
    end)

    pcall(function()
        Lighting.GlobalShadows = false
        Lighting.FogEnd = 9e9
        Lighting.Brightness = 0
        Lighting.EnvironmentDiffuseScale = 0
        Lighting.EnvironmentSpecularScale = 0
        for _, v in ipairs(Lighting:GetChildren()) do
            if v:IsA("PostEffect") or v:IsA("Sky") or v:IsA("Atmosphere") or v:IsA("Clouds") then
                pcall(function() v.Enabled = false end)
                pcall(function() v:Destroy() end)
            end
        end
    end)

    pcall(function()
        local terrain = workspace:FindFirstChildOfClass("Terrain")
        if terrain then
            terrain.WaterWaveSize = 0
            terrain.WaterWaveSpeed = 0
            terrain.WaterReflectance = 0
            terrain.WaterTransparency = 1
            terrain.Decoration = false
        end
    end)

    local function stripObject(obj)
        if not obj or not obj.Parent then return end
        pcall(function()
            if obj:IsA("ParticleEmitter") or obj:IsA("Trail") or obj:IsA("Beam")
               or obj:IsA("Smoke") or obj:IsA("Fire") or obj:IsA("Sparkles") or obj:IsA("Highlight") then
                obj.Enabled = false
            elseif obj:IsA("BasePart") then
                obj.Material = Enum.Material.SmoothPlastic
                obj.Reflectance = 0
                obj.CastShadow = false
                if obj:IsA("MeshPart") then
                    obj.TextureID = ""
                    obj.RenderFidelity = Enum.RenderFidelity.Performance
                end
            elseif obj:IsA("Decal") or obj:IsA("Texture") then
                obj.Transparency = 1
            elseif obj:IsA("SpecialMesh") then
                obj.TextureId = ""
            elseif obj:IsA("Shirt") or obj:IsA("Pants") or obj:IsA("ShirtGraphic") then
                obj:Destroy()
            elseif obj:IsA("Sound") then
                obj.Volume = 0
                obj:Stop()
            end
        end)
    end

    task.spawn(function()
        local allDesc = workspace:GetDescendants()
        for i = 1, #allDesc do
            stripObject(allDesc[i])
            if i % 250 == 0 then
                task.wait()
            end
        end
    end)

    local pendingQueue = {{}}
    workspace.DescendantAdded:Connect(function(desc)
        pendingQueue[#pendingQueue + 1] = desc
    end)

    task.spawn(function()
        while task.wait(0.25) do
            if #pendingQueue > 0 then
                local batch = pendingQueue
                pendingQueue = {{}}
                for i = 1, #batch do
                    stripObject(batch[i])
                    if i % 150 == 0 then
                        task.wait()
                    end
                end
            end
        end
    end)
end

task.spawn(applyUltraPotatoFixLag)

-- 4. MÀN HÌNH ĐEN CHỮ TRẮNG SIÊU NHẸ (TỰ ĐỘNG ÉP FPS XUỐNG 8 KHI BẬT)
local function setupDarkOverlay()
    pcall(function()
        local parentGui = (gethui and gethui()) or game:GetService("CoreGui")
        if parentGui:FindFirstChild("XuantamDarkAFK") then
            parentGui.XuantamDarkAFK:Destroy()
        end

        local sg = Instance.new("ScreenGui")
        sg.Name = "XuantamDarkAFK"
        sg.ResetOnSpawn = false
        sg.IgnoreGuiInset = true
        sg.DisplayOrder = 999999
        sg.Parent = parentGui

        local bg = Instance.new("Frame")
        bg.Name = "BlackCover"
        bg.Size = UDim2.new(1, 0, 1, 0)
        bg.BackgroundColor3 = Color3.fromRGB(0, 0, 0)
        bg.BorderSizePixel = 0
        bg.Visible = isBlackOn
        bg.Parent = sg

        local infoLabel = Instance.new("TextLabel")
        infoLabel.Name = "StatusText"
        infoLabel.Size = UDim2.new(0.92, 0, 0.38, 0)
        infoLabel.Position = UDim2.new(0.04, 0, 0.30, 0)
        infoLabel.BackgroundTransparency = 1
        infoLabel.TextColor3 = Color3.fromRGB(255, 255, 255)
        infoLabel.Font = Enum.Font.Code
        infoLabel.TextSize = 15
        infoLabel.TextWrapped = true
        infoLabel.Text = "XUANTAM HUB v3.2 (ULTRA-POTATO)\\nĐang khởi tạo..."
        infoLabel.Parent = bg

        local toggleBtn = Instance.new("TextButton")
        toggleBtn.Name = "ToggleDarkBtn"
        toggleBtn.Size = UDim2.new(0, 130, 0, 28)
        toggleBtn.Position = UDim2.new(0, 8, 0, 38)
        toggleBtn.BackgroundColor3 = Color3.fromRGB(15, 15, 15)
        toggleBtn.BorderColor3 = Color3.fromRGB(85, 85, 85)
        toggleBtn.TextColor3 = Color3.fromRGB(255, 255, 255)
        toggleBtn.Font = Enum.Font.Code
        toggleBtn.TextSize = 12
        toggleBtn.Text = isBlackOn and ("[Màn Đen: ON " .. AFK_FPS_CAP .. "FPS]") or "[Màn Đen: OFF]"
        toggleBtn.Parent = sg

        local function syncRenderState()
            bg.Visible = isBlackOn
            toggleBtn.Text = isBlackOn and ("[Màn Đen: ON " .. AFK_FPS_CAP .. "FPS]") or "[Màn Đen: OFF]"
            applyFpsCap(isBlackOn and AFK_FPS_CAP or ACTIVE_FPS_CAP)
            pcall(function()
                RunService:Set3dRenderingEnabled(not isBlackOn)
            end)
        end

        toggleBtn.MouseButton1Click:Connect(function()
            isBlackOn = not isBlackOn
            syncRenderState()
        end)

        syncRenderState()

        task.spawn(function()
            local startTick = os.time()
            while true do
                local elapsed = os.time() - startTick
                local h = math.floor(elapsed / 3600)
                local m = math.floor((elapsed % 3600) / 60)
                local s = elapsed % 60

                local fpsNow = 0
                pcall(function()
                    fpsNow = math.floor(workspace:GetRealPhysicsFPS())
                end)
                if fpsNow <= 0 then
                    fpsNow = isBlackOn and AFK_FPS_CAP or ACTIVE_FPS_CAP
                end

                local pingNow = 0
                pcall(function()
                    pingNow = math.floor(Stats.Network.ServerStatsItem["Data Ping"]:GetValue())
                end)

                if isBlackOn then
                    infoLabel.Text = string.format(
                        "XUANTAM HUB v3.2 [SIÊU TỐI ƯU]\\nAcc: %s (%s)\\nFPS Cap: %d | Ping: %dms\\nTreo máy: %02d:%02d:%02d",
                        LocalPlayer.Name, USER_ID, fpsNow, pingNow, h, m, s
                    )
                end

                pcall(function()
                    if writefile then
                        local payload = {{
                            user_id = USER_ID,
                            username = LocalPlayer.Name,
                            place_id = tostring(game.PlaceId),
                            job_id = tostring(game.JobId),
                            fps = fpsNow,
                            ping = pingNow,
                            timestamp = os.time()
                        }}
                        writefile(HB_FILE, HttpService:JSONEncode(payload))
                    end
                end)

                task.wait(5)
            end
        end)
    end)
end

task.spawn(setupDarkOverlay)
"""

# ==============================================================================
# LỚP HỆ THỐNG & QUÉT TẤT CẢ ROBLOX CLONE BẰNG CHỮ KÝ NHÂN GAME
# ==============================================================================
class SystemHelper:
    def __init__(self):
        self.is_uid0 = (hasattr(os, "geteuid") and os.geteuid() == 0)
        self.has_root = self._check_root()

    def _check_root(self):
        if self.is_uid0:
            return True
        try:
            res = subprocess.run(
                ["su", "-c", "id"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=4
            )
            return "uid=0" in res.stdout
        except Exception:
            return False

    def run(self, cmd, root=True, timeout=10):
        try:
            if self.is_uid0 or not root or not self.has_root:
                proc = subprocess.run(
                    cmd,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=timeout
                )
            else:
                proc = subprocess.run(
                    ["su", "-c", cmd],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=timeout
                )
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
        except Exception as e:
            return -1, "", str(e)

    def get_ram_info(self):
        total_mb, avail_mb = 0, 0
        try:
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        total_mb = int(line.split()[1]) // 1024
                    elif line.startswith("MemAvailable:"):
                        avail_mb = int(line.split()[1]) // 1024
            used_mb = max(0, total_mb - avail_mb)
            pct = round((used_mb / total_mb) * 100, 1) if total_mb > 0 else 0.0
            return total_mb, used_mb, avail_mb, pct
        except Exception:
            return 0, 0, 0, 0.0

    def get_cpu_load(self):
        try:
            with open("/proc/loadavg", "r") as f:
                return float(f.read().split()[0])
        except Exception:
            return 0.0

    def detect_all_roblox_clones(self):
        """
        Quét TOÀN BỘ Roblox & mọi bản Clone bất kể tên gói (Noka, Zam, AppCloner, VNG, Parallel...):
        1. Quét theo từ khóa tên gói phổ biến
        2. Quét chữ ký thư viện gốc 'libroblox.so' trong /data/app & /data/data
        3. Quét thư mục dữ liệu '/data/data/*/files/appData' đặc trưng của Roblox
        """
        packages = set()
        keywords = (
            "roblox", "noka", "delta", "codex", "fluxus", "arceus",
            "hydrogen", "vega", "krnl", "trigon", "evon", "zam"
        )

        scan_script = """
        pm list packages 2>/dev/null
        echo "===LIB_SCAN==="
        find /data/app /data/data -maxdepth 4 -name "libroblox.so" 2>/dev/null
        echo "===APPDATA_SCAN==="
        ls -d /data/data/*/files/appData 2>/dev/null
        """
        rc, out, _ = self.run(scan_script, root=True, timeout=10)
        if rc == 0 and out:
            section = "PKG"
            for line in out.splitlines():
                line = line.strip()
                if not line:
                    continue
                if line == "===LIB_SCAN===":
                    section = "LIB"
                    continue
                elif line == "===APPDATA_SCAN===":
                    section = "APPDATA"
                    continue

                if section == "PKG":
                    pkg = line.replace("package:", "").strip()
                    low = pkg.lower()
                    if any(k in low for k in keywords):
                        packages.add(pkg)
                elif section == "LIB":
                    for part in line.split("/"):
                        if "." in part and not part.startswith("~~") and not part.endswith(".so"):
                            pkg_clean = part.split("-")[0].strip()
                            if pkg_clean and "." in pkg_clean:
                                packages.add(pkg_clean)
                elif section == "APPDATA":
                    parts = line.split("/")
                    if len(parts) >= 4 and "." in parts[3]:
                        packages.add(parts[3].strip())

        return sorted(list(packages))

    def format_pkg_short_name(self, pkg):
        low = pkg.lower()
        nums = re.findall(r"\d+", pkg)
        suffix = f"-{nums[-1]}" if nums else ""
        if "noka" in low:
            return f"Noka{suffix}"
        if "zam" in low:
            return f"Zam{suffix}"
        if "delta" in low:
            return f"Delta{suffix}"
        if "codex" in low:
            return f"Codex{suffix}"
        if pkg == "com.roblox.client":
            return "Roblox-Chinh"
        short = pkg.split(".")[-1]
        return f"{short[:10]}{suffix}" if suffix and not short.endswith(nums[-1]) else short[:12]

    def get_all_running_pids(self, packages):
        pid_map = {p: None for p in packages}
        if not packages:
            return pid_map
        rc, out, _ = self.run("ps -A -o PID,NAME 2>/dev/null || ps -o PID,NAME 2>/dev/null", root=True, timeout=5)
        if rc == 0 and out:
            pkg_set = set(packages)
            for line in out.splitlines():
                parts = line.strip().split()
                if len(parts) >= 2 and parts[0].isdigit():
                    pid, name = parts[0], parts[-1]
                    if name in pkg_set and pid_map[name] is None:
                        pid_map[name] = pid
        else:
            for p in packages:
                rc2, out2, _ = self.run(f"pidof {p}", root=True, timeout=2)
                if rc2 == 0 and out2.strip():
                    pid_map[p] = out2.strip().split()[0]
        return pid_map

    def read_roblox_account_info(self, pkg):
        if not self.has_root:
            return None, None
        storage_path = f"/data/data/{pkg}/files/appData/LocalStorage/appStorage.json"
        rc, out, _ = self.run(f"cat '{storage_path}' 2>/dev/null", root=True, timeout=3)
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

# ==============================================================================
# BỘ TỐI ƯU SIÊU FIX LAG (ANDROID KERNEL + FFLAGS + EXECUTOR AUTOEXECUTE)
# ==============================================================================
class LagOptimizer:
    def __init__(self, sys_helper: SystemHelper, logger):
        self.sys = sys_helper
        self.log = logger

    def apply_fflags_to_packages(self, packages, target_fps=15):
        fflags = dict(ULTRA_POTATO_FFLAGS)
        fflags["DFIntTaskSchedulerTargetFps"] = max(5, int(target_fps))
        fflags_json = json.dumps(fflags, indent=2)

        tmp_file = os.path.join(BASE_DIR, ".tmp_fflags.json")
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                f.write(fflags_json)
        except Exception as e:
            self.log(f"Lỗi tạo FFlags tạm: {e}", "ERR")
            return 0

        cmds = []
        for pkg in packages:
            for d in (f"/sdcard/Android/data/{pkg}/files/ClientSettings", f"/data/data/{pkg}/files/ClientSettings"):
                cmds.append(f"mkdir -p '{d}' && cp -f '{tmp_file}' '{d}/ClientAppSettings.json' && chmod 664 '{d}/ClientAppSettings.json'")

        if cmds:
            self.sys.run(" ; ".join(cmds), root=True, timeout=12)

        try:
            os.remove(tmp_file)
        except Exception:
            pass
        return len(packages)

    def optimize_android_environment(self):
        cmd = (
            "settings put global window_animation_scale 0.0; "
            "settings put global transition_animation_scale 0.0; "
            "settings put global animator_duration_scale 0.0; "
            "settings put global activity_manager_constants max_cached_processes=4; "
            "am kill-all 2>/dev/null; "
            "sync; echo 3 > /proc/sys/vm/drop_caches"
        )
        self.sys.run(cmd, root=True, timeout=6)

    def protect_and_boost_pids(self, pid_list):
        if not self.sys.has_root or not pid_list:
            return
        cmds = [f"echo -900 > /proc/{pid}/oom_score_adj 2>/dev/null" for pid in pid_list if pid]
        if cmds:
            self.sys.run(" ; ".join(cmds), root=True, timeout=3)

    def clean_ram_now(self):
        self.sys.run("sync && echo 3 > /proc/sys/vm/drop_caches", root=True, timeout=5)

    def deploy_lua_autoexecute(self, packages, enable_fix_lag=True, enable_black_screen=True, afk_fps=8, active_fps=24):
        payload = build_lua_payload(enable_fix_lag, enable_black_screen, afk_fps, active_fps)
        tmp_lua = os.path.join(BASE_DIR, ".tmp_companion.lua")
        with open(tmp_lua, "w", encoding="utf-8") as f:
            f.write(payload)

        ae_dirs = set()
        for sd in ("/sdcard", "/storage/emulated/0"):
            if os.path.isdir(sd):
                try:
                    for entry in os.listdir(sd):
                        p1 = os.path.join(sd, entry)
                        if os.path.isdir(p1):
                            for sub in ("Autoexecute", "autoexecute"):
                                cand = os.path.join(p1, sub)
                                if os.path.isdir(cand) or entry.lower() in ("delta", "noka", "codex", "fluxus", "hydrogen", "arceus x", "zam"):
                                    ae_dirs.add(cand)
                except Exception:
                    pass

        for pkg in packages:
            pkg_files = f"/sdcard/Android/data/{pkg}/files"
            rc, out, _ = self.sys.run(f"find '{pkg_files}' -maxdepth 3 -iname 'autoexecute' -type d 2>/dev/null", root=True, timeout=4)
            if rc == 0 and out:
                for line in out.splitlines():
                    if line.strip():
                        ae_dirs.add(line.strip())

        if not ae_dirs:
            ae_dirs.add("/sdcard/Delta/Autoexecute")
            ae_dirs.add("/sdcard/Noka/Autoexecute")

        cmds = []
        for d in ae_dirs:
            target = os.path.join(d, "xuantam_rejoin_companion.lua")
            cmds.append(f"mkdir -p '{d}' && cp -f '{tmp_lua}' '{target}'")

        if cmds:
            self.sys.run(" ; ".join(cmds), root=True, timeout=10)

        try:
            os.remove(tmp_lua)
        except Exception:
            pass
        return len(ae_dirs)

# ==============================================================================
# MODULE BÁO CÁO WEB API & API KEY (TẮT MẶC ĐỊNH - SẴN SÀNG KHI LÀM WEB)
# ==============================================================================
class WebTelemetryReporter:
    def __init__(self, config_getter, status_getter, sys_helper: SystemHelper, logger):
        self.get_config = config_getter
        self.get_status = status_getter
        self.sys = sys_helper
        self.log = logger
        self._stop_event = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()

    def _loop(self):
        while not self._stop_event.is_set():
            cfg = self.get_config()
            web_cfg = cfg.get("web_api", {})
            if web_cfg.get("enabled") and web_cfg.get("endpoint_url") and web_cfg.get("api_key"):
                try:
                    self.push_once(web_cfg)
                except Exception as e:
                    self.log(f"[WebAPI] Lỗi gửi dữ liệu: {e}", "WARN")
            interval = max(10, int(web_cfg.get("push_interval", 20)))
            self._stop_event.wait(interval)

    def push_once(self, web_cfg):
        total_ram, used_ram, avail_ram, ram_pct = self.sys.get_ram_info()
        cpu_load = self.sys.get_cpu_load()
        instances = self.get_status()

        payload = {
            "device_name": web_cfg.get("device_name", "CloudPhone-01"),
            "timestamp": int(time.time()),
            "vm_metrics": {
                "status": "online",
                "cpu_load": cpu_load,
                "ram_total_mb": total_ram,
                "ram_used_mb": used_ram,
                "ram_avail_mb": avail_ram,
                "ram_percent": ram_pct,
                "active_tabs": sum(1 for x in instances.values() if x.get("state") == "ONLINE")
            },
            "accounts": list(instances.values())
        }

        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            web_cfg["endpoint_url"],
            data=data_bytes,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {web_cfg['api_key']}",
                "X-API-Key": web_cfg["api_key"]
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.status

# ==============================================================================
# BỘ ĐIỀU KHIỂN AUTO-REJOIN SIÊU NHẸ (WATCHDOG ENGINE)
# ==============================================================================
class XuantamRejoinEngine:
    def __init__(self):
        self.sys = SystemHelper()
        self.config = self.load_config()
        self.optimizer = LagOptimizer(self.sys, self.log)
        self.running = False
        self.instances = {}
        self.last_ram_clean = time.time()
        self.start_time = time.time()
        self.reporter = WebTelemetryReporter(
            lambda: self.config,
            lambda: self.instances,
            self.sys,
            self.log
        )

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                merged = json.loads(json.dumps(DEFAULT_CONFIG))
                for k, v in saved.items():
                    if isinstance(v, dict) and k in merged:
                        merged[k].update(v)
                    else:
                        merged[k] = v
                return merged
            except Exception:
                pass
        self.save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))

    def save_config(self, cfg=None):
        if cfg is not None:
            self.config = cfg
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.log(f"Không thể lưu config: {e}", "ERR")

    def log(self, msg, level="INFO"):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] [{level}] {msg}"
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    def get_target_packages(self):
        all_pkgs = self.sys.detect_all_roblox_clones()
        selected = self.config.get("selected_packages", [])
        if selected:
            valid = [p for p in selected if p in all_pkgs]
            return valid if valid else all_pkgs
        return all_pkgs

    def read_lua_heartbeats(self):
        hb_map = {}
        workspace_dirs = []
        for sd in ("/sdcard", "/storage/emulated/0"):
            if os.path.isdir(sd):
                try:
                    for entry in os.listdir(sd):
                        ws = os.path.join(sd, entry, "Workspace")
                        if os.path.isdir(ws):
                            workspace_dirs.append(ws)
                except Exception:
                    pass

        for wdir in workspace_dirs:
            try:
                for fname in os.listdir(wdir):
                    if fname.startswith("xuantam_hb_") and fname.endswith(".json"):
                        fpath = os.path.join(wdir, fname)
                        with open(fpath, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        uid = str(data.get("user_id", ""))
                        if uid:
                            prev = hb_map.get(uid)
                            if not prev or data.get("timestamp", 0) >= prev.get("timestamp", 0):
                                hb_map[uid] = data
            except Exception:
                continue
        return hb_map

    def launch_or_rejoin_package(self, pkg, reason="Khởi động"):
        info = self.instances.setdefault(pkg, {
            "package": pkg,
            "user_id": "Unknown",
            "username": self.sys.format_pkg_short_name(pkg),
            "state": "STARTING",
            "fps": 0,
            "ping": 0,
            "rejoin_count": 0,
            "last_rejoin": 0,
            "last_reason": reason
        })

        now = time.time()
        cooldown = int(self.config.get("rejoin_cooldown", 30))
        if now - info.get("last_rejoin", 0) < cooldown and info.get("last_rejoin", 0) > 0:
            return False

        info["state"] = "REJOINING"
        info["last_rejoin"] = now
        info["last_reason"] = reason
        info["rejoin_count"] = info.get("rejoin_count", 0) + 1
        self.log(f"{pkg} -> Rejoin ({reason}) | Lần #{info['rejoin_count']}", "WARN")

        vip_link = self.config.get("vip_server_link", "").strip()
        place_id = str(self.config.get("place_id", DEFAULT_PLACE_ID)).strip()
        deep_url = vip_link if (vip_link.startswith("http") or vip_link.startswith("roblox://")) else f"roblox://placeId={place_id}"

        combined_cmd = (
            f"am force-stop {pkg} ; "
            f"rm -rf /data/data/{pkg}/cache/* /data/data/{pkg}/code_cache/* 2>/dev/null ; "
            f"sleep 1 ; "
            f"am start -a android.intent.action.VIEW -d '{deep_url}' -p {pkg} "
            f"|| monkey -p {pkg} -c android.intent.category.LAUNCHER 1"
        )
        self.sys.run(combined_cmd, root=True, timeout=10)

        uid, uname = self.sys.read_roblox_account_info(pkg)
        if uid:
            info["user_id"] = uid
        if uname:
            info["username"] = uname

        info["state"] = "LOADING"
        return True

    def prepare_environment(self):
        pkgs = self.get_target_packages()
        lag_cfg = self.config.get("lag_fix", {})
        afk_fps = int(lag_cfg.get("afk_fps_cap", 8))
        active_fps = int(lag_cfg.get("active_fps_cap", 24))

        if lag_cfg.get("optimize_android", True):
            self.optimizer.optimize_android_environment()

        if lag_cfg.get("apply_fflags", True) and pkgs:
            self.optimizer.apply_fflags_to_packages(pkgs, target_fps=max(afk_fps, 12))

        if lag_cfg.get("lua_fix_lag", True) or lag_cfg.get("lua_black_screen", True):
            self.optimizer.deploy_lua_autoexecute(
                packages=pkgs,
                enable_fix_lag=lag_cfg.get("lua_fix_lag", True),
                enable_black_screen=lag_cfg.get("lua_black_screen", True),
                afk_fps=afk_fps,
                active_fps=active_fps
            )
        return pkgs

    def render_live_dashboard(self):
        total_ram, used_ram, avail_ram, ram_pct = self.sys.get_ram_info()
        cpu_load = self.sys.get_cpu_load()
        uptime_sec = int(time.time() - self.start_time)
        uh, um, us = uptime_sec // 3600, (uptime_sec % 3600) // 60, uptime_sec % 60

        afk_fps = self.config.get("lag_fix", {}).get("afk_fps_cap", 8)
        web_on = self.config.get("web_api", {}).get("enabled", False)
        web_badge = f"{Color.GREEN}ON{Color.RESET}" if web_on else f"{Color.DIM}OFF{Color.RESET}"
        root_badge = f"{Color.GREEN}ROOT OK{Color.RESET}" if self.sys.has_root else f"{Color.RED}NO-ROOT{Color.RESET}"

        lines = []
        lines.append("\033[H\033[J")
        lines.append(f"{Color.CYAN}{Color.BOLD}╔════════════════════════════════════════════════════════════╗{Color.RESET}")
        lines.append(f"{Color.CYAN}{Color.BOLD}║   XUANTAM HUB REJOIN v3.2 - SIÊU TỐI ƯU ALL ROBLOX CLONE   ║{Color.RESET}")
        lines.append(f"{Color.CYAN}{Color.BOLD}╚════════════════════════════════════════════════════════════╝{Color.RESET}")
        lines.append(
            f" Quyền: [{root_badge}] | FPS Cap AFK: {Color.GREEN}{afk_fps} FPS{Color.RESET} | "
            f"PlaceID: {Color.YELLOW}{self.config.get('place_id')}{Color.RESET} | Web: [{web_badge}]"
        )
        lines.append(
            f" RAM: {Color.GREEN}{used_ram}/{total_ram}MB ({ram_pct}%){Color.RESET} | "
            f"Trống: {Color.CYAN}{avail_ram}MB{Color.RESET} | CPU: {Color.YELLOW}{cpu_load}{Color.RESET} | "
            f"Uptime: {uh:02d}:{um:02d}:{us:02d}"
        )
        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        lines.append(f"{Color.BOLD} {'TÀI KHOẢN / CLONE':<26} {'TRẠNG THÁI':<13} {'FPS':<5} {'PING':<6} {'REJOIN'}{Color.RESET}")
        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")

        if not self.instances:
            lines.append(f" {Color.YELLOW}Đang quét tất cả các bản Roblox Clone trên máy ảo...{Color.RESET}")
        else:
            for pkg, info in self.instances.items():
                uname = info.get("username", "Unknown")
                short_pkg = self.sys.format_pkg_short_name(pkg)
                display_name = f"{uname[:14]} ({short_pkg[:10]})"
                state = info.get("state", "INIT")
                if state == "ONLINE":
                    st_str = f"{Color.GREEN}● ONLINE{Color.RESET}    "
                elif state == "LOADING":
                    st_str = f"{Color.CYAN}◐ LOADING{Color.RESET}   "
                elif state == "REJOINING":
                    st_str = f"{Color.YELLOW}↻ REJOINING{Color.RESET} "
                else:
                    st_str = f"{Color.RED}✖ OFFLINE{Color.RESET}   "

                fps = info.get("fps", 0)
                ping = info.get("ping", 0)
                rj = info.get("rejoin_count", 0)
                lines.append(f" {display_name:<26} {st_str} {fps:<5} {ping:<6} {rj} lần")

        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        lines.append(f" {Color.DIM}Nhấn [Ctrl + C] để tạm dừng và quay về Menu cấu hình.{Color.RESET}")
        sys.stdout.write("\n".join(lines) + "\n")
        sys.stdout.flush()

    def start_watchdog(self):
        pkgs = self.prepare_environment()
        if not pkgs:
            print(f"\n{Color.RED}[!] Không tìm thấy bản Roblox / Clone nào trên máy ảo!{Color.RESET}")
            if not self.sys.has_root:
                print(f"{Color.YELLOW}    -> Mở app 'Tools (ROOT)' trên máy ảo để cấp quyền Root cho Termux.{Color.RESET}")
            time.sleep(3)
            return

        self.running = True
        self.start_time = time.time()
        self.reporter.start()

        for pkg in pkgs:
            uid, uname = self.sys.read_roblox_account_info(pkg)
            self.instances[pkg] = {
                "package": pkg,
                "user_id": uid or "Unknown",
                "username": uname or self.sys.format_pkg_short_name(pkg),
                "state": "CHECKING",
                "fps": 0,
                "ping": 0,
                "rejoin_count": 0,
                "last_rejoin": 0,
                "last_reason": ""
            }

        try:
            while self.running:
                now = time.time()

                clean_min = int(self.config.get("lag_fix", {}).get("auto_clean_ram_min", 10))
                if clean_min > 0 and (now - self.last_ram_clean) >= clean_min * 60:
                    self.optimizer.clean_ram_now()
                    self.last_ram_clean = now

                pid_map = self.sys.get_all_running_pids(pkgs)
                hb_map = self.read_lua_heartbeats()
                hb_timeout = int(self.config.get("heartbeat_timeout", 60))
                launch_delay = int(self.config.get("launch_delay", 8))

                active_pids = []

                for pkg in pkgs:
                    if not self.running:
                        break

                    info = self.instances[pkg]
                    if info["user_id"] == "Unknown":
                        uid, uname = self.sys.read_roblox_account_info(pkg)
                        if uid:
                            info["user_id"] = uid
                        if uname:
                            info["username"] = uname

                    pid = pid_map.get(pkg)
                    if not pid:
                        info["state"] = "OFFLINE"
                        info["fps"] = 0
                        if self.launch_or_rejoin_package(pkg, reason="App bị tắt / Crash"):
                            self.render_live_dashboard()
                            time.sleep(launch_delay)
                        continue

                    active_pids.append(pid)
                    hb = hb_map.get(info["user_id"])

                    if hb:
                        hb_age = now - float(hb.get("timestamp", 0))
                        info["fps"] = int(hb.get("fps", 0))
                        info["ping"] = int(hb.get("ping", 0))
                        if hb.get("username"):
                            info["username"] = hb["username"]

                        if hb_age <= hb_timeout:
                            info["state"] = "ONLINE"
                        else:
                            if now - info.get("last_rejoin", 0) > hb_timeout:
                                if self.launch_or_rejoin_package(pkg, reason=f"Treo game ({int(hb_age)}s)"):
                                    self.render_live_dashboard()
                                    time.sleep(launch_delay)
                    else:
                        since_launch = now - info.get("last_rejoin", 0)
                        if info.get("last_rejoin", 0) == 0:
                            info["state"] = "ONLINE"
                        elif since_launch > max(hb_timeout + 20, 80):
                            if self.launch_or_rejoin_package(pkg, reason="Vào game quá lâu"):
                                self.render_live_dashboard()
                                time.sleep(launch_delay)
                        else:
                            info["state"] = "LOADING"

                self.optimizer.protect_and_boost_pids(active_pids)

                self.render_live_dashboard()
                time.sleep(max(4, int(self.config.get("check_interval", 8))))

        except KeyboardInterrupt:
            self.running = False
            self.reporter.stop()
            print(f"\n{Color.YELLOW}[!] Đã tạm dừng Watchdog. Quay về Menu chính...{Color.RESET}")
            time.sleep(1)

# ==============================================================================
# GIAO DIỆN MENU CẤU HÌNH TERMUX
# ==============================================================================
def clear_screen():
    sys.stdout.write("\033[H\033[J")
    sys.stdout.flush()

def interactive_menu(engine: XuantamRejoinEngine):
    while True:
        clear_screen()
        cfg = engine.config
        lag = cfg.get("lag_fix", {})
        web = cfg.get("web_api", {})
        pkgs = engine.sys.detect_all_roblox_clones()
        sel_pkgs = cfg.get("selected_packages", [])
        pkg_display = f"MỞ TẤT CẢ ({len(pkgs)} clone)" if not sel_pkgs else f"{len(sel_pkgs)}/{len(pkgs)} clone đã chọn"

        def badge(flag):
            return f"{Color.GREEN}BẬT{Color.RESET}" if flag else f"{Color.RED}TẮT{Color.RESET}"

        print(f"{Color.CYAN}{Color.BOLD}╔════════════════════════════════════════════════════════════╗{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}║      XUANTAM HUB REJOIN v3.2 - SIÊU TỐI ƯU ALL CLONE       ║{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}╚════════════════════════════════════════════════════════════╝{Color.RESET}")
        print(f"  Trạng thái Root : {badge(engine.sys.has_root)} | Tất cả Roblox Clone tìm thấy: {Color.YELLOW}{len(pkgs)}{Color.RESET}")
        print(f"  Game PlaceID    : {Color.CYAN}{cfg.get('place_id')}{Color.RESET} (PS99: 8737899170)")
        print(f"  Chế độ mở tab   : {Color.GREEN}{pkg_display}{Color.RESET}")
        print(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        print(f"  {Color.GREEN}{Color.BOLD}[1] BẮT ĐẦU CHẠY ALL ROBLOX CLONE + SIÊU TỐI ƯU GIẢM LAG{Color.RESET}")
        print(f"  {Color.WHITE}[2] Đổi PlaceID hoặc Link VIP Server{Color.RESET}")
        print(f"  {Color.WHITE}[3] Xem & Chọn Roblox Clone (Mặc định mở TẤT CẢ){Color.RESET}")
        print(f"  {Color.WHITE}[4] Cấu hình Siêu Tối Ưu Giảm Lag:{Color.RESET}")
        print(f"      - FPS Màn Đen AFK: {Color.CYAN}{lag.get('afk_fps_cap', 8)} FPS{Color.RESET} | FFlags Ultra-Potato: [{badge(lag.get('apply_fflags'))}]")
        print(f"      - Lua Xóa Đồ Họa : [{badge(lag.get('lua_fix_lag'))}] | Màn Hình Đen AFK   : [{badge(lag.get('lua_black_screen'))}]")
        print(f"  {Color.WHITE}[5] Dọn RAM & Áp dụng Siêu Fix Lag ngay lập tức{Color.RESET}")
        print(f"  {Color.DIM}[6] Cài đặt Web API & API Key [Hiện tại: {badge(web.get('enabled'))}{Color.DIM}]{Color.RESET}")
        print(f"  {Color.RED}[0] Thoát Tool{Color.RESET}")
        print(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")

        choice = input(f"{Color.CYAN} ➤ Nhập lựa chọn của bạn: {Color.RESET}").strip()

        if choice == "1":
            engine.start_watchdog()

        elif choice == "2":
            print(f"\n{Color.YELLOW}Nhập PlaceID mới (Enter để giữ nguyên {cfg.get('place_id')}):{Color.RESET}")
            new_pid = input(" ➤ PlaceID: ").strip()
            if new_pid.isdigit():
                cfg["place_id"] = new_pid
            print(f"{Color.YELLOW}Nhập Link VIP Server (Nhập 'none' để xóa, Enter để giữ nguyên):{Color.RESET}")
            new_vip = input(" ➤ VIP Link: ").strip()
            if new_vip.lower() == "none":
                cfg["vip_server_link"] = ""
            elif new_vip:
                cfg["vip_server_link"] = new_vip
            engine.save_config(cfg)
            print(f"{Color.GREEN}✔ Đã lưu cấu hình Game!{Color.RESET}")
            time.sleep(1)

        elif choice == "3":
            print(f"\n{Color.CYAN}Danh sách TOÀN BỘ Roblox & Clone phát hiện trên máy:{Color.RESET}")
            if not pkgs:
                print(f"{Color.RED}Không tìm thấy gói nào. Kiểm tra lại quyền Root!{Color.RESET}")
                time.sleep(2)
                continue
            for idx, p in enumerate(pkgs, 1):
                uid, uname = engine.sys.read_roblox_account_info(p)
                short_n = engine.sys.format_pkg_short_name(p)
                acc_tag = f" -> Acc: {uname}" if uname else f" ({short_n})"
                print(f"  [{idx}] {p}{Color.YELLOW}{acc_tag}{Color.RESET}")
            print(f"  [0] Mở TẤT CẢ ({len(pkgs)} clone - Khuyên dùng)")
            sel = input("\n ➤ Nhập số thứ tự (vd: 1,2) hoặc 0 để mở tất cả: ").strip()
            if sel == "0":
                cfg["selected_packages"] = []
            else:
                chosen = []
                for part in sel.split(","):
                    part = part.strip()
                    if part.isdigit() and 1 <= int(part) <= len(pkgs):
                        chosen.append(pkgs[int(part) - 1])
                if chosen:
                    cfg["selected_packages"] = chosen
            engine.save_config(cfg)
            print(f"{Color.GREEN}✔ Đã cập nhật danh sách mở tab!{Color.RESET}")
            time.sleep(1)

        elif choice == "4":
            print(f"\n{Color.CYAN}--- CẤU HÌNH SIÊU TỐI ƯU GIẢM LAG ---{Color.RESET}")
            print(f"  [1] Đổi giới hạn FPS khi bật Màn Đen AFK (Hiện tại: {lag.get('afk_fps_cap', 8)} FPS)")
            print("  [2] Bật/Tắt FFlags Ultra-Potato (ClientAppSettings.json)")
            print("  [3] Bật/Tắt Tối ưu Android & Dọn RAM định kỳ")
            print("  [4] Bật/Tắt Lua Xóa Đồ Họa, Âm Thanh & CoreGui")
            print("  [5] Bật/Tắt Màn Hình Đen AFK")
            sub = input(" ➤ Chọn mục: ").strip()
            if sub == "1":
                val = input(" ➤ Nhập mức FPS AFK (Khuyên dùng 5 đến 10 FPS): ").strip()
                if val.isdigit() and 3 <= int(val) <= 30:
                    lag["afk_fps_cap"] = int(val)
            elif sub == "2":
                lag["apply_fflags"] = not lag.get("apply_fflags", True)
            elif sub == "3":
                lag["optimize_android"] = not lag.get("optimize_android", True)
            elif sub == "4":
                lag["lua_fix_lag"] = not lag.get("lua_fix_lag", True)
            elif sub == "5":
                lag["lua_black_screen"] = not lag.get("lua_black_screen", True)
            cfg["lag_fix"] = lag
            engine.save_config(cfg)
            print(f"{Color.GREEN}✔ Đã lưu cài đặt Siêu Tối Ưu!{Color.RESET}")
            time.sleep(0.8)

        elif choice == "5":
            print(f"\n{Color.YELLOW}Đang áp dụng FFlags Ultra-Potato, tiêm Lua và dọn RAM...{Color.RESET}")
            engine.prepare_environment()
            engine.optimizer.clean_ram_now()
            _, used, avail, pct = engine.sys.get_ram_info()
            print(f"{Color.GREEN}✔ Hoàn tất! RAM trống hiện tại: {avail} MB ({pct}% đang dùng).{Color.RESET}")
            time.sleep(1.5)

        elif choice == "6":
            print(f"\n{Color.CYAN}--- CẤU HÌNH WEB API & API KEY ---{Color.RESET}")
            print(f"  Trạng thái hiện tại : {badge(web.get('enabled'))}")
            print(f"  Endpoint URL        : {web.get('endpoint_url')}")
            print(f"  API Key             : {'********' if web.get('api_key') else '(Chưa nhập)'}")
            print(f"  Tên máy ảo          : {web.get('device_name')}")
            print("\n  [1] Bật / Tắt gửi dữ liệu lên Web")
            print("  [2] Nhập Endpoint URL")
            print("  [3] Nhập API Key")
            print("  [4] Đặt tên máy ảo (Device Name)")
            wsub = input(" ➤ Chọn: ").strip()
            if wsub == "1":
                web["enabled"] = not web.get("enabled", False)
            elif wsub == "2":
                url = input(" ➤ Nhập URL API: ").strip()
                if url:
                    web["endpoint_url"] = url
            elif wsub == "3":
                key = input(" ➤ Nhập API Key: ").strip()
                if key:
                    web["api_key"] = key
            elif wsub == "4":
                dname = input(" ➤ Nhập tên máy ảo: ").strip()
                if dname:
                    web["device_name"] = dname
            cfg["web_api"] = web
            engine.save_config(cfg)
            print(f"{Color.GREEN}✔ Đã lưu cấu hình Web API!{Color.RESET}")
            time.sleep(1)

        elif choice == "0":
            print(f"{Color.CYAN}Tạm biệt!{Color.RESET}")
            break

# ==============================================================================
# ENTRY POINT
# ==============================================================================
def main():
    engine = XuantamRejoinEngine()
    if "--start" in sys.argv or "-s" in sys.argv:
        engine.start_watchdog()
    else:
        interactive_menu(engine)

if __name__ == "__main__":
    main()
