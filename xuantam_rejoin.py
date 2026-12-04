#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM HUB - TOOL REJOIN & SIÊU FIX LAG (TERMUX EDITION v3.1)
  - Chuyên trị treo đa tab Roblox & Clone (Noka FREE, Delta, v.v.) trên Cloud Phone
  - Nhận diện Root trực tiếp (uid=0) + Tự quét mọi bản Clone Roblox/Noka
  - Auto-Rejoin 3 tầng (Process + Window + Lua Heartbeat Watchdog)
  - Siêu Fix Lag 3 lớp (FFlags + Android Kernel/RAM + Lua Dark AFK Overlay)
  - Tích hợp sẵn Module API Key & Web Check (Tắt mặc định, sẵn sàng bật khi cần)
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

# ==============================================================================
# CẤU HÌNH MÀU SẮC GIAO DIỆN TERMUX (ANSI)
# ==============================================================================
class Color:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    BLACK   = "\033[30m"
    RED     = "\033[91m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    BLUE    = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN    = "\033[96m"
    WHITE   = "\033[97m"

# ==============================================================================
# ĐƯỜNG DẪN & HẰNG SỐ HỆ THỐNG
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "xuantam_config.json")
LOG_FILE = os.path.join(BASE_DIR, "xuantam_rejoin.log")

DEFAULT_PLACE_ID = "8737899170"  # Pet Simulator 99

EXECUTOR_PATHS = [
    "/sdcard/Delta",
    "/storage/emulated/0/Delta",
    "/sdcard/Noka",
    "/storage/emulated/0/Noka",
    "/sdcard/Codex",
    "/storage/emulated/0/Codex",
    "/sdcard/Fluxus",
    "/storage/emulated/0/Fluxus",
    "/sdcard/Arceus X",
    "/storage/emulated/0/Arceus X",
    "/sdcard/Hydrogen",
    "/storage/emulated/0/Hydrogen",
]

DEFAULT_CONFIG = {
    "tool_name": "XUANTAM HUB REJOIN",
    "version": "3.1",
    "place_id": DEFAULT_PLACE_ID,
    "vip_server_link": "",
    "selected_packages": [],          # Rỗng = tự động chạy tất cả package Roblox/Noka tìm thấy
    "check_interval": 5,              # Chu kỳ quét trạng thái (giây)
    "heartbeat_timeout": 55,          # Quá số giây này không có tín hiệu Lua -> Rejoin
    "launch_delay": 7,                # Độ trễ giữa mỗi lần mở tab (giây) để chống nghẽn CPU
    "rejoin_cooldown": 25,            # Thời gian chờ tối thiểu giữa 2 lần rejoin cùng 1 tab
    "lag_fix": {
        "apply_fflags": True,         # Tối ưu ClientAppSettings.json siêu nhẹ
        "optimize_android": True,     # Tắt animation, tối ưu OOM, dọn RAM
        "auto_clean_ram_min": 15,     # Tự động dọn RAM mỗi 15 phút (0 = tắt)
        "lua_fix_lag": True,          # Tự tiêm Lua giảm đồ họa + chống AFK
        "lua_black_screen": True      # Bật màn hình đen AFK tiết kiệm GPU (có nút bật/tắt)
    },
    "web_api": {
        "enabled": False,             # Tắt mặc định để tập trung chạy Rejoin local
        "endpoint_url": "https://your-domain.com/api/v1/heartbeat",
        "api_key": "",
        "device_name": "CloudPhone-01",
        "push_interval": 15
    }
}

# ==============================================================================
# BỘ FFLAGS SIÊU FIX LAG (TỐI ƯU FPS & GIẢM NGỐN RAM/GPU)
# ==============================================================================
ULTRA_LIGHT_FFLAGS = {
    "DFIntTaskSchedulerTargetFps": 30,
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
    "DFIntMaxFrameBufferSize": 1
}

# ==============================================================================
# SCRIPT LUA TỰ ĐỘNG TIÊM VÀO EXECUTOR (HEARTBEAT + ANTI-AFK + FIX LAG + DARK UI)
# ==============================================================================
def build_lua_payload(enable_fix_lag=True, enable_black_screen=True):
    fix_lag_flag = "true" if enable_fix_lag else "false"
    black_screen_flag = "true" if enable_black_screen else "false"

    return f"""-- [[ XUANTAM HUB REJOIN - AUTO-EXECUTE COMPANION v3.1 ]]
repeat task.wait(0.5) until game:IsLoaded()

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")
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
local USER_ID = tostring(LocalPlayer.UserId)
local HB_FILE = "xuantam_hb_" .. USER_ID .. ".json"

-- 1. CHỐNG AFK 20 PHÚT
pcall(function()
    LocalPlayer.Idled:Connect(function()
        VirtualUser:CaptureController()
        VirtualUser:ClickButton2(Vector2.new(0, 0))
    end)
end)

-- 2. TỰ ĐỘNG RECONNECT KHI BỊ DISCONNECT / KICK
pcall(function()
    GuiService.ErrorMessageChanged:Connect(function()
        task.wait(2)
        pcall(function()
            TeleportService:Teleport(game.PlaceId, LocalPlayer)
        end)
    end)
end)

-- 3. SIÊU FIX LAG TRONG GAME
local function applyUltraFixLag()
    if not ENABLE_FIX_LAG then return end
    pcall(function()
        settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
        Lighting.GlobalShadows = false
        Lighting.FogEnd = 9e9
        Lighting.Brightness = 0
        for _, v in ipairs(Lighting:GetChildren()) do
            if v:IsA("PostEffect") or v:IsA("Sky") or v:IsA("Atmosphere") then
                v.Enabled = false
            end
        end
    end)

    local function stripInstance(obj)
        pcall(function()
            if obj:IsA("ParticleEmitter") or obj:IsA("Trail") or obj:IsA("Beam")
               or obj:IsA("Smoke") or obj:IsA("Fire") or obj:IsA("Sparkles") then
                obj.Enabled = false
            elseif obj:IsA("BasePart") then
                obj.Material = Enum.Material.SmoothPlastic
                obj.Reflectance = 0
                obj.CastShadow = false
            elseif obj:IsA("Decal") or obj:IsA("Texture") then
                obj.Transparency = 1
            end
        end)
    end

    for _, desc in ipairs(workspace:GetDescendants()) do
        stripInstance(desc)
    end
    workspace.DescendantAdded:Connect(stripInstance)
end

task.spawn(applyUltraFixLag)

-- 4. MÀN HÌNH ĐEN CHỮ TRẮNG TIẾT KIỆM GPU (CÓ NÚT BẬT/TẮT)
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
        bg.Visible = ENABLE_BLACK_SCREEN
        bg.Parent = sg

        local infoLabel = Instance.new("TextLabel")
        infoLabel.Name = "StatusText"
        infoLabel.Size = UDim2.new(0.9, 0, 0.35, 0)
        infoLabel.Position = UDim2.new(0.05, 0, 0.32, 0)
        infoLabel.BackgroundTransparency = 1
        infoLabel.TextColor3 = Color3.fromRGB(255, 255, 255)
        infoLabel.Font = Enum.Font.Code
        infoLabel.TextSize = 16
        infoLabel.TextWrapped = true
        infoLabel.Text = "XUANTAM HUB REJOIN\\nĐang khởi tạo..."
        infoLabel.Parent = bg

        local toggleBtn = Instance.new("TextButton")
        toggleBtn.Name = "ToggleDarkBtn"
        toggleBtn.Size = UDim2.new(0, 115, 0, 30)
        toggleBtn.Position = UDim2.new(0, 10, 0, 42)
        toggleBtn.BackgroundColor3 = Color3.fromRGB(18, 18, 18)
        toggleBtn.BorderColor3 = Color3.fromRGB(90, 90, 90)
        toggleBtn.TextColor3 = Color3.fromRGB(255, 255, 255)
        toggleBtn.Font = Enum.Font.Code
        toggleBtn.TextSize = 12
        toggleBtn.Text = ENABLE_BLACK_SCREEN and "[Màn Đen: ON]" or "[Màn Đen: OFF]"
        toggleBtn.Parent = sg

        toggleBtn.MouseButton1Click:Connect(function()
            bg.Visible = not bg.Visible
            toggleBtn.Text = bg.Visible and "[Màn Đen: ON]" or "[Màn Đen: OFF]"
            pcall(function()
                RunService:Set3dRenderingEnabled(not bg.Visible)
            end)
        end)

        if ENABLE_BLACK_SCREEN then
            pcall(function() RunService:Set3dRenderingEnabled(false) end)
        end

        local currentFps = 30
        RunService.RenderStepped:Connect(function(dt)
            if dt > 0 then
                currentFps = math.floor(1 / dt)
            end
        end)

        task.spawn(function()
            local startTick = os.time()
            while task.wait(2) do
                local elapsed = os.time() - startTick
                local h = math.floor(elapsed / 3600)
                local m = math.floor((elapsed % 3600) / 60)
                local s = elapsed % 60
                local ping = 0
                pcall(function()
                    ping = math.floor(Stats.Network.ServerStatsItem["Data Ping"]:GetValue())
                end)
                infoLabel.Text = string.format(
                    "XUANTAM HUB REJOIN v3.1\\nAcc: %s (%s)\\nFPS: %d | Ping: %dms\\nTreo máy: %02d:%02d:%02d",
                    LocalPlayer.Name, USER_ID, currentFps, ping, h, m, s
                )
            end
        end)
    end)
end

task.spawn(setupDarkOverlay)

-- 5. GỬI NHỊP TIM (HEARTBEAT) CHO TERMUX WATCHDOG
local fpsVal = 30
RunService.RenderStepped:Connect(function(dt)
    if dt > 0 then fpsVal = math.floor(1 / dt) end
end)

task.spawn(function()
    while true do
        pcall(function()
            if writefile then
                local pingVal = 0
                pcall(function()
                    pingVal = math.floor(Stats.Network.ServerStatsItem["Data Ping"]:GetValue())
                end)
                local payload = {{
                    user_id = USER_ID,
                    username = LocalPlayer.Name,
                    place_id = tostring(game.PlaceId),
                    job_id = tostring(game.JobId),
                    fps = fpsVal,
                    ping = pingVal,
                    timestamp = os.time()
                }}
                writefile(HB_FILE, HttpService:JSONEncode(payload))
            end
        end)
        task.wait(5)
    end
end)
"""

# ==============================================================================
# LỚP TIỆN ÍCH HỆ THỐNG & ROOT SHELL (HỖ TRỢ TRỰC TIẾP UID=0 & SU)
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

    def detect_roblox_packages(self):
        """Tìm toàn bộ gói Roblox chính & các bản Clone (Noka FREE, Delta, v.v.)"""
        keywords = ("roblox", "noka", "delta", "codex", "fluxus", "arceus")
        packages = set()

        rc, out, _ = self.run("pm list packages", root=True, timeout=8)
        if rc == 0 and out:
            for line in out.splitlines():
                pkg = line.replace("package:", "").strip()
                low = pkg.lower()
                if any(k in low for k in keywords):
                    packages.add(pkg)

        for base_dir in ("/data/data", "/sdcard/Android/data"):
            rc2, out2, _ = self.run(f"ls -1 {base_dir} 2>/dev/null", root=True, timeout=5)
            if rc2 == 0 and out2:
                for item in out2.splitlines():
                    pkg = item.strip()
                    low = pkg.lower()
                    if any(k in low for k in keywords):
                        packages.add(pkg)

        return sorted(list(packages))

    def format_pkg_short_name(self, pkg):
        low = pkg.lower()
        if "noka" in low:
            nums = re.findall(r"\d+", pkg)
            return f"Noka-{nums[-1]}" if nums else "Noka"
        if pkg == "com.roblox.client":
            return "Roblox-Chinh"
        return pkg.replace("com.roblox.", "rbx.")

    def get_package_pid(self, pkg):
        rc, out, _ = self.run(f"pidof {pkg}", root=True, timeout=4)
        if rc == 0 and out.strip():
            return out.strip().split()[0]
        return None

    def is_package_in_foreground_or_alive(self, pkg):
        pid = self.get_package_pid(pkg)
        if not pid:
            return False, None
        return True, pid

    def read_roblox_account_info(self, pkg):
        if not self.has_root:
            return None, None
        storage_path = f"/data/data/{pkg}/files/appData/LocalStorage/appStorage.json"
        rc, out, _ = self.run(f"cat '{storage_path}'", root=True, timeout=4)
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
# BỘ TỐI ƯU SIÊU FIX LAG HỆ THỐNG & FFLAGS
# ==============================================================================
class LagOptimizer:
    def __init__(self, sys_helper: SystemHelper, logger):
        self.sys = sys_helper
        self.log = logger

    def apply_fflags_to_packages(self, packages):
        fflags_json = json.dumps(ULTRA_LIGHT_FFLAGS, indent=2)
        tmp_file = os.path.join(BASE_DIR, ".tmp_fflags.json")
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                f.write(fflags_json)
        except Exception as e:
            self.log(f"Lỗi tạo file FFlags tạm: {e}", "ERR")
            return 0

        applied = 0
        for pkg in packages:
            target_dirs = [
                f"/sdcard/Android/data/{pkg}/files/ClientSettings",
                f"/data/data/{pkg}/files/ClientSettings"
            ]
            for d in target_dirs:
                self.sys.run(f"mkdir -p '{d}'", root=True, timeout=4)
                rc, _, _ = self.sys.run(
                    f"cp '{tmp_file}' '{d}/ClientAppSettings.json' && chmod 664 '{d}/ClientAppSettings.json'",
                    root=True,
                    timeout=5
                )
                if rc == 0:
                    applied += 1
        try:
            os.remove(tmp_file)
        except Exception:
            pass
        return applied

    def optimize_android_environment(self):
        cmds = [
            "settings put global window_animation_scale 0.0",
            "settings put global transition_animation_scale 0.0",
            "settings put global animator_duration_scale 0.0",
            "settings put global activity_manager_constants max_cached_processes=8",
            "sync",
            "echo 3 > /proc/sys/vm/drop_caches"
        ]
        for c in cmds:
            self.sys.run(c, root=True, timeout=4)

    def protect_roblox_oom(self, pid):
        if pid and self.sys.has_root:
            self.sys.run(f"echo -900 > /proc/{pid}/oom_score_adj", root=True, timeout=2)

    def clean_ram_now(self):
        self.sys.run("sync && echo 3 > /proc/sys/vm/drop_caches", root=True, timeout=5)

    def deploy_lua_autoexecute(self, enable_fix_lag=True, enable_black_screen=True):
        payload = build_lua_payload(enable_fix_lag, enable_black_screen)
        deployed_count = 0

        candidate_bases = list(EXECUTOR_PATHS)
        for sd in ("/sdcard", "/storage/emulated/0"):
            if os.path.isdir(sd):
                try:
                    for entry in os.listdir(sd):
                        full_p = os.path.join(sd, entry)
                        if os.path.isdir(full_p) and full_p not in candidate_bases:
                            if os.path.isdir(os.path.join(full_p, "Autoexecute")) or os.path.isdir(os.path.join(full_p, "autoexecute")):
                                candidate_bases.append(full_p)
                except Exception:
                    pass

        for base in candidate_bases:
            if os.path.exists(base) or self.sys.run(f"[ -d '{base}' ] && echo yes", root=True)[1] == "yes":
                for sub in ["Autoexecute", "autoexecute"]:
                    ae_dir = os.path.join(base, sub)
                    self.sys.run(f"mkdir -p '{ae_dir}'", root=True, timeout=3)
                    target = os.path.join(ae_dir, "xuantam_rejoin_companion.lua")
                    try:
                        os.makedirs(ae_dir, exist_ok=True)
                        with open(target, "w", encoding="utf-8") as f:
                            f.write(payload)
                        deployed_count += 1
                    except Exception:
                        tmp_lua = os.path.join(BASE_DIR, ".tmp_companion.lua")
                        with open(tmp_lua, "w", encoding="utf-8") as f:
                            f.write(payload)
                        rc, _, _ = self.sys.run(f"cp '{tmp_lua}' '{target}'", root=True, timeout=4)
                        if rc == 0:
                            deployed_count += 1
        return deployed_count

# ==============================================================================
# MODULE BÁO CÁO WEB API & API KEY (SẴN SÀNG KÍCH HOẠT KHI LÀM WEB XONG)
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
            interval = max(5, int(web_cfg.get("push_interval", 15)))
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
# BỘ ĐIỀU KHIỂN AUTO-REJOIN CHÍNH (WATCHDOG ENGINE)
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
        all_pkgs = self.sys.detect_roblox_packages()
        selected = self.config.get("selected_packages", [])
        if selected:
            valid = [p for p in selected if p in all_pkgs]
            return valid if valid else all_pkgs
        return all_pkgs

    def read_lua_heartbeats(self):
        hb_map = {}
        workspace_dirs = [
            "/sdcard/Delta/Workspace",
            "/storage/emulated/0/Delta/Workspace",
            "/sdcard/Noka/Workspace",
            "/storage/emulated/0/Noka/Workspace",
            "/sdcard/Codex/Workspace",
            "/sdcard/Fluxus/Workspace",
            "/sdcard/Hydrogen/Workspace",
            "/sdcard"
        ]
        for sd in ("/sdcard", "/storage/emulated/0"):
            if os.path.isdir(sd):
                try:
                    for entry in os.listdir(sd):
                        ws = os.path.join(sd, entry, "Workspace")
                        if os.path.isdir(ws) and ws not in workspace_dirs:
                            workspace_dirs.append(ws)
                except Exception:
                    pass

        for wdir in workspace_dirs:
            if not os.path.isdir(wdir):
                continue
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
        cooldown = int(self.config.get("rejoin_cooldown", 25))
        if now - info.get("last_rejoin", 0) < cooldown and info.get("last_rejoin", 0) > 0:
            return False

        info["state"] = "REJOINING"
        info["last_rejoin"] = now
        info["last_reason"] = reason
        info["rejoin_count"] = info.get("rejoin_count", 0) + 1
        self.log(f"{pkg} -> Rejoin ({reason}) | Lần #{info['rejoin_count']}", "WARN")

        self.sys.run(f"am force-stop {pkg}", root=True, timeout=6)
        self.sys.run(f"rm -rf /data/data/{pkg}/cache/*", root=True, timeout=4)
        time.sleep(1.2)

        vip_link = self.config.get("vip_server_link", "").strip()
        place_id = str(self.config.get("place_id", DEFAULT_PLACE_ID)).strip()

        if vip_link.startswith("http") or vip_link.startswith("roblox://"):
            launch_cmd = f'am start -a android.intent.action.VIEW -d "{vip_link}" -p {pkg}'
        else:
            deep_url = f"roblox://placeId={place_id}"
            launch_cmd = f'am start -a android.intent.action.VIEW -d "{deep_url}" -p {pkg}'

        rc, _, _ = self.sys.run(launch_cmd, root=True, timeout=8)
        if rc != 0:
            self.sys.run(f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1", root=True, timeout=6)

        time.sleep(1.5)
        pid = self.sys.get_package_pid(pkg)
        if pid:
            self.optimizer.protect_roblox_oom(pid)
        info["state"] = "LOADING"
        return True

    def prepare_environment(self):
        pkgs = self.get_target_packages()
        lag_cfg = self.config.get("lag_fix", {})

        if lag_cfg.get("optimize_android", True):
            self.optimizer.optimize_android_environment()

        if lag_cfg.get("apply_fflags", True) and pkgs:
            self.optimizer.apply_fflags_to_packages(pkgs)

        if lag_cfg.get("lua_fix_lag", True) or lag_cfg.get("lua_black_screen", True):
            self.optimizer.deploy_lua_autoexecute(
                enable_fix_lag=lag_cfg.get("lua_fix_lag", True),
                enable_black_screen=lag_cfg.get("lua_black_screen", True)
            )
        return pkgs

    def render_live_dashboard(self):
        total_ram, used_ram, avail_ram, ram_pct = self.sys.get_ram_info()
        cpu_load = self.sys.get_cpu_load()
        uptime_sec = int(time.time() - self.start_time)
        uh, um, us = uptime_sec // 3600, (uptime_sec % 3600) // 60, uptime_sec % 60

        web_on = self.config.get("web_api", {}).get("enabled", False)
        web_badge = f"{Color.GREEN}ON{Color.RESET}" if web_on else f"{Color.DIM}OFF (Chờ Web){Color.RESET}"
        root_badge = f"{Color.GREEN}ROOT OK{Color.RESET}" if self.sys.has_root else f"{Color.RED}NO-ROOT{Color.RESET}"

        lines = []
        lines.append("\033[H\033[J")
        lines.append(f"{Color.CYAN}{Color.BOLD}╔════════════════════════════════════════════════════════════╗{Color.RESET}")
        lines.append(f"{Color.CYAN}{Color.BOLD}║   XUANTAM HUB REJOIN v3.1 - SIÊU FIX LAG & AUTO-WATCHDOG   ║{Color.RESET}")
        lines.append(f"{Color.CYAN}{Color.BOLD}╚════════════════════════════════════════════════════════════╝{Color.RESET}")
        lines.append(
            f" Quyền: [{root_badge}] | PlaceID: {Color.YELLOW}{self.config.get('place_id')}{Color.RESET} | "
            f"Web API: [{web_badge}]"
        )
        lines.append(
            f" RAM Máy Ảo: {Color.GREEN}{used_ram}/{total_ram} MB ({ram_pct}%){Color.RESET} | "
            f"Trống: {Color.CYAN}{avail_ram} MB{Color.RESET} | CPU Load: {Color.YELLOW}{cpu_load}{Color.RESET} | "
            f"Uptime: {uh:02d}:{um:02d}:{us:02d}"
        )
        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        lines.append(f"{Color.BOLD} {'TÀI KHOẢN / PACKAGE':<26} {'TRẠNG THÁI':<13} {'FPS':<5} {'PING':<6} {'REJOIN'}{Color.RESET}")
        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")

        if not self.instances:
            lines.append(f" {Color.YELLOW}Đang quét các gói Roblox/Noka trên máy ảo...{Color.RESET}")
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
            print(f"\n{Color.RED}[!] Không tìm thấy gói Roblox/Noka nào trên máy ảo!{Color.RESET}")
            if not self.sys.has_root:
                print(f"{Color.YELLOW}    -> Lưu ý: Trạng thái Root đang TẮT! Hãy mở app 'Tools (ROOT)' trên máy ảo để cấp quyền Root cho Termux.{Color.RESET}")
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

                clean_min = int(self.config.get("lag_fix", {}).get("auto_clean_ram_min", 15))
                if clean_min > 0 and (now - self.last_ram_clean) >= clean_min * 60:
                    self.optimizer.clean_ram_now()
                    self.last_ram_clean = now
                    self.log("Đã tự động dọn RAM định kỳ.", "INFO")

                hb_map = self.read_lua_heartbeats()
                hb_timeout = int(self.config.get("heartbeat_timeout", 55))
                launch_delay = int(self.config.get("launch_delay", 7))

                for pkg in pkgs:
                    if not self.running:
                        break

                    info = self.instances[pkg]
                    uid, uname = self.sys.read_roblox_account_info(pkg)
                    if uid:
                        info["user_id"] = uid
                    if uname:
                        info["username"] = uname

                    alive, pid = self.sys.is_package_in_foreground_or_alive(pkg)

                    if not alive:
                        info["state"] = "OFFLINE"
                        info["fps"] = 0
                        if self.launch_or_rejoin_package(pkg, reason="App bị tắt / Crash"):
                            self.render_live_dashboard()
                            time.sleep(launch_delay)
                        continue

                    self.optimizer.protect_roblox_oom(pid)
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
                                if self.launch_or_rejoin_package(pkg, reason=f"Treo game ({int(hb_age)}s mất tín hiệu)"):
                                    self.render_live_dashboard()
                                    time.sleep(launch_delay)
                    else:
                        since_launch = now - info.get("last_rejoin", 0)
                        if info.get("last_rejoin", 0) == 0:
                            info["state"] = "ONLINE"
                        elif since_launch > max(hb_timeout + 20, 75):
                            if self.launch_or_rejoin_package(pkg, reason="Vào game quá lâu không phản hồi"):
                                self.render_live_dashboard()
                                time.sleep(launch_delay)
                        else:
                            info["state"] = "LOADING"

                self.render_live_dashboard()
                time.sleep(max(2, int(self.config.get("check_interval", 5))))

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
        pkgs = engine.sys.detect_roblox_packages()
        sel_pkgs = cfg.get("selected_packages", [])
        pkg_display = f"Tất cả ({len(pkgs)} tab)" if not sel_pkgs else f"{len(sel_pkgs)}/{len(pkgs)} tab đã chọn"

        def badge(flag):
            return f"{Color.GREEN}BẬT{Color.RESET}" if flag else f"{Color.RED}TẮT{Color.RESET}"

        print(f"{Color.CYAN}{Color.BOLD}╔════════════════════════════════════════════════════════════╗{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}║          XUANTAM HUB REJOIN v3.1 - MENU ĐIỀU KHIỂN         ║{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}╚════════════════════════════════════════════════════════════╝{Color.RESET}")
        print(f"  Trạng thái Root : {badge(engine.sys.has_root)} | Gói Roblox/Noka tìm thấy: {Color.YELLOW}{len(pkgs)}{Color.RESET}")
        print(f"  Game PlaceID    : {Color.CYAN}{cfg.get('place_id')}{Color.RESET} (PS99: 8737899170)")
        print(f"  Phạm vi chạy    : {Color.GREEN}{pkg_display}{Color.RESET}")
        if not engine.sys.has_root:
            print(f"  {Color.YELLOW}[!] Cảnh báo: Chưa có Root! Mở app 'Tools (ROOT)' trên máy ảo để cấp quyền cho Termux.{Color.RESET}")
        print(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        print(f"  {Color.GREEN}{Color.BOLD}[1] BẮT ĐẦU CHẠY AUTO-REJOIN + SIÊU FIX LAG (TREO MÁY){Color.RESET}")
        print(f"  {Color.WHITE}[2] Đổi PlaceID hoặc Link VIP Server{Color.RESET}")
        print(f"  {Color.WHITE}[3] Chọn gói Roblox / Noka (Chạy tất cả / Chọn từng tab){Color.RESET}")
        print(f"  {Color.WHITE}[4] Cấu hình Siêu Fix Lag:{Color.RESET}")
        print(f"      - FFlags siêu nhẹ: [{badge(lag.get('apply_fflags'))}] | Tối ưu Android/RAM: [{badge(lag.get('optimize_android'))}]")
        print(f"      - Lua giảm đồ họa: [{badge(lag.get('lua_fix_lag'))}] | Màn hình đen AFK  : [{badge(lag.get('lua_black_screen'))}]")
        print(f"  {Color.WHITE}[5] Dọn RAM & Áp dụng Fix Lag ngay lập tức{Color.RESET}")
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
            print(f"\n{Color.CYAN}Danh sách gói Roblox / Noka trên máy:{Color.RESET}")
            if not pkgs:
                print(f"{Color.RED}Không tìm thấy gói nào.{Color.RESET}")
                if not engine.sys.has_root:
                    print(f"{Color.YELLOW}Hãy mở app 'Tools (ROOT)' trên màn hình chính máy ảo -> cấp quyền Root cho Termux rồi mở lại tool!{Color.RESET}")
                time.sleep(2.5)
                continue
            for idx, p in enumerate(pkgs, 1):
                uid, uname = engine.sys.read_roblox_account_info(p)
                short_n = engine.sys.format_pkg_short_name(p)
                acc_tag = f" -> Acc: {uname}" if uname else f" ({short_n})"
                print(f"  [{idx}] {p}{Color.YELLOW}{acc_tag}{Color.RESET}")
            print(f"  [0] Chọn TẤT CẢ ({len(pkgs)} gói)")
            sel = input("\n ➤ Nhập số thứ tự cách nhau bởi dấu phẩy (vd: 1,2) hoặc 0: ").strip()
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
            print(f"{Color.GREEN}✔ Đã cập nhật danh sách gói chạy!{Color.RESET}")
            time.sleep(1)

        elif choice == "4":
            print(f"\n{Color.CYAN}--- CẤU HÌNH SIÊU FIX LAG ---{Color.RESET}")
            print("  [1] Bật/Tắt FFlags siêu nhẹ (ClientAppSettings.json)")
            print("  [2] Bật/Tắt Tối ưu Android & Dọn RAM định kỳ")
            print("  [3] Bật/Tắt Lua Fix Lag trong game")
            print("  [4] Bật/Tắt Màn hình đen AFK tiết kiệm GPU")
            sub = input(" ➤ Chọn mục muốn đổi trạng thái: ").strip()
            if sub == "1":
                lag["apply_fflags"] = not lag.get("apply_fflags", True)
            elif sub == "2":
                lag["optimize_android"] = not lag.get("optimize_android", True)
            elif sub == "3":
                lag["lua_fix_lag"] = not lag.get("lua_fix_lag", True)
            elif sub == "4":
                lag["lua_black_screen"] = not lag.get("lua_black_screen", True)
            cfg["lag_fix"] = lag
            engine.save_config(cfg)
            print(f"{Color.GREEN}✔ Đã lưu cài đặt Fix Lag!{Color.RESET}")
            time.sleep(0.8)

        elif choice == "5":
            print(f"\n{Color.YELLOW}Đang tối ưu hệ thống, ghi FFlags và dọn RAM...{Color.RESET}")
            engine.prepare_environment()
            engine.optimizer.clean_ram_now()
            _, used, avail, pct = engine.sys.get_ram_info()
            print(f"{Color.GREEN}✔ Hoàn tất! RAM trống hiện tại: {avail} MB ({pct}% đang dùng).{Color.RESET}")
            time.sleep(1.8)

        elif choice == "6":
            print(f"\n{Color.CYAN}--- CẤU HÌNH WEB API & API KEY (DÀNH CHO WEB DASHBOARD) ---{Color.RESET}")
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
                url = input(" ➤ Nhập URL API (vd: https://webcuaban.com/api/heartbeat): ").strip()
                if url:
                    web["endpoint_url"] = url
            elif wsub == "3":
                key = input(" ➤ Nhập API Key: ").strip()
                if key:
                    web["api_key"] = key
            elif wsub == "4":
                dname = input(" ➤ Nhập tên máy ảo (vd: VM-01): ").strip()
                if dname:
                    web["device_name"] = dname
            cfg["web_api"] = web
            engine.save_config(cfg)
            print(f"{Color.GREEN}✔ Đã lưu cấu hình Web API!{Color.RESET}")
            time.sleep(1)

        elif choice == "0":
            print(f"{Color.CYAN}Tạm biệt! Hẹn gặp lại.{Color.RESET}")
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
