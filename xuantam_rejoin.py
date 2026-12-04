#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM HUB REJOIN v3.7 - AUTOEXEC HEARTBEAT + SIÊU TỐI ƯU RAM/CPU & ÉP RAM
- Giữ thư mục Autoexecute (ZArchiver) để chạy nhịp tim Rejoin & Anti-AFK
- Đã XÓA SẠCH màn hình đen & Lua fix lag xóa đồ họa/CoreGui
- Siêu tối ưu hiệu năng máy: Gộp .so, Ép luồng CPU, Siêu ép RAM Kernel
================================================================================
"""

import os
import sys
import re
import time
import json
import shlex
import threading
import subprocess
import urllib.request
from datetime import datetime

try:
    os.nice(10)
except Exception:
    pass


class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "xuantam_config.json")
LOG_FILE = os.path.join(BASE_DIR, "xuantam_rejoin.log")

DEFAULT_PLACE_ID = "8737899170"  # Pet Simulator 99

DEFAULT_CONFIG = {
    "tool_name": "XUANTAM HUB REJOIN",
    "version": "3.7",
    "place_id": DEFAULT_PLACE_ID,
    "vip_server_link": "",
    "selected_packages": [],
    "check_interval": 8,
    "heartbeat_timeout": 60,
    "launch_delay": 7,
    "rejoin_cooldown": 30,
    "perf": {
        "deploy_autoexec_hb": True,
        "dedup_libs": True,
        "optimize_kernel": True,
        "thread_cpu_tune": True,
        "ultra_ram_squeeze": True,
        "apply_fflags": True,
        "auto_clean_ram_min": 5,
        "target_fps_cap": 15,
    },
    "web_api": {
        "enabled": False,
        "endpoint_url": "https://your-domain.com/api/v1/heartbeat",
        "api_key": "",
        "device_name": "CloudPhone-01",
        "push_interval": 20,
    },
}

BLOAT_PACKAGES = (
    "com.android.vending",
    "com.google.android.apps.photos",
    "com.google.android.youtube",
    "com.google.android.gm",
    "com.google.android.videos",
    "com.google.android.music",
    "com.google.android.apps.docs",
    "com.google.android.apps.turbo",
    "com.google.android.feedback",
)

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
    "FFlagDebugDisableTelemetryV2Stat": True,
}


# ==============================================================================
# LUA COMPANION SIÊU NHẸ (CHỈ ANTI-AFK + AUTO-RECONNECT + HEARTBEAT, KHÔNG MÀN ĐEN)
# ==============================================================================
def build_lua_companion():
    return """-- [[ XUANTAM HUB v3.7 - LIGHTWEIGHT HEARTBEAT & ANTI-AFK (NO BLACK SCREEN) ]]
repeat task.wait(0.5) until game:IsLoaded()

local Players = game:GetService("Players")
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

local USER_ID = tostring(LocalPlayer.UserId)
local HB_FILE = "xuantam_hb_" .. USER_ID .. ".json"

-- 1. CHỐNG KICK AFK 20 PHÚT
pcall(function()
    LocalPlayer.Idled:Connect(function()
        VirtualUser:CaptureController()
        VirtualUser:ClickButton2(Vector2.new(0, 0))
    end)
end)

-- 2. TỰ ĐỘNG KẾT NỐI LẠI KHI BỊ KICK / RỚT MẠNG
pcall(function()
    GuiService.ErrorMessageChanged:Connect(function()
        task.wait(2)
        pcall(function()
            TeleportService:Teleport(game.PlaceId, LocalPlayer)
        end)
    end)
end)

-- 3. GHI NHỊP TIM (HEARTBEAT) CHO WATCHDOG TERMUX MỖI 5 GIÂY
task.spawn(function()
    while true do
        local fpsNow = 0
        pcall(function()
            fpsNow = math.floor(workspace:GetRealPhysicsFPS())
        end)

        local pingNow = 0
        pcall(function()
            pingNow = math.floor(Stats.Network.ServerStatsItem["Data Ping"]:GetValue())
        end)

        pcall(function()
            if writefile then
                local payload = {
                    user_id = USER_ID,
                    username = LocalPlayer.Name,
                    place_id = tostring(game.PlaceId),
                    job_id = tostring(game.JobId),
                    fps = fpsNow,
                    ping = pingNow,
                    timestamp = os.time()
                }
                writefile(HB_FILE, HttpService:JSONEncode(payload))
            end
        end)

        task.wait(5)
    end
end)
"""


# ==============================================================================
# LỚP HỆ THỐNG & QUÉT TẤT CẢ ROBLOX CLONE
# ==============================================================================
class SystemHelper:
    def __init__(self):
        self.is_uid0 = hasattr(os, "geteuid") and os.geteuid() == 0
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
                timeout=4,
            )
            return "uid=0" in res.stdout
        except Exception:
            return False

    def run(self, cmd, root=True, timeout=12):
        try:
            if self.is_uid0 or not root or not self.has_root:
                proc = subprocess.run(
                    cmd,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=timeout,
                )
            else:
                proc = subprocess.run(
                    ["su", "-c", cmd],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=timeout,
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
        packages = set()
        keywords = (
            "roblox", "noka", "delta", "codex", "fluxus", "arceus",
            "hydrogen", "vega", "krnl", "trigon", "evon", "zam",
        )
        excluded = ("termux", "vmos", "redfinger", "ugphone", "cloudphone", "repair")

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
                if line == "===APPDATA_SCAN===":
                    section = "APPDATA"
                    continue

                if section == "PKG":
                    pkg = line.replace("package:", "").strip()
                    low = pkg.lower()
                    if any(k in low for k in keywords) and not any(x in low for x in excluded):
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

    def get_running_process_stats(self, packages):
        stats = {p: {"pid": None, "rss_mb": 0} for p in packages}
        if not packages:
            return stats
        rc, out, _ = self.run(
            "ps -A -o PID,RSS,ARGS 2>/dev/null || ps -o PID,RSS,NAME 2>/dev/null",
            root=True,
            timeout=5,
        )
        if rc == 0 and out:
            pkg_set = set(packages)
            for line in out.splitlines()[1:]:
                parts = line.split()
                if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit():
                    pid, rss_kb, name = parts[0], int(parts[1]), parts[2]
                    if ":" in name:
                        continue
                    if name in pkg_set and stats[name]["pid"] is None:
                        stats[name]["pid"] = pid
                        stats[name]["rss_mb"] = max(1, rss_kb // 1024)
        return stats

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
# BỘ SIÊU TỐI ƯU HIỆU NĂNG MÁY + AUTOEXECUTE COMPANION (ZARCHIVER)
# ==============================================================================
class PerformanceOptimizer:
    def __init__(self, sys_helper: SystemHelper, logger):
        self.sys = sys_helper
        self.log = logger
        self.last_dedup_summary = "Chưa chạy"

    def deploy_autoexec_companion(self, packages):
        """
        Ghi file xuantam_rejoin_companion.lua vào thư mục Autoexecute (truy cập qua ZArchiver)
        Không xóa hay sửa các file .lua khác mà người dùng tự dán vào.
        """
        payload = build_lua_companion()
        tmp_lua = os.path.join(BASE_DIR, ".tmp_companion.lua")
        try:
            with open(tmp_lua, "w", encoding="utf-8") as f:
                f.write(payload)
        except Exception as e:
            self.log(f"Lỗi tạo Lua companion: {e}", "ERR")
            return 0

        ae_dirs = set()
        for sd in ("/sdcard", "/storage/emulated/0"):
            if os.path.isdir(sd):
                try:
                    for entry in os.listdir(sd):
                        p1 = os.path.join(sd, entry)
                        if os.path.isdir(p1):
                            for sub in ("Autoexecute", "autoexecute"):
                                cand = os.path.join(p1, sub)
                                if os.path.isdir(cand) or entry.lower() in (
                                    "delta", "noka", "codex", "fluxus", "hydrogen", "arceus x", "zam"
                                ):
                                    ae_dirs.add(cand)
                except Exception:
                    pass

        for pkg in packages:
            pkg_files = f"/sdcard/Android/data/{pkg}/files"
            rc, out, _ = self.sys.run(
                f"find '{pkg_files}' -maxdepth 3 -iname 'autoexecute' -type d 2>/dev/null",
                root=True,
                timeout=4,
            )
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
            cmds.append(f"mkdir -p '{d}' && cp -f '{tmp_lua}' '{target}' && chmod 664 '{target}'")

        if cmds:
            self.sys.run(" ; ".join(cmds), root=True, timeout=10)

        try:
            os.remove(tmp_lua)
        except Exception:
            pass
        return len(ae_dirs)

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
            for d in (
                f"/sdcard/Android/data/{pkg}/files/ClientSettings",
                f"/data/data/{pkg}/files/ClientSettings",
            ):
                cmds.append(
                    f"mkdir -p '{d}' && cp -f '{tmp_file}' '{d}/ClientAppSettings.json' "
                    f"&& chmod 664 '{d}/ClientAppSettings.json'"
                )

        if cmds:
            self.sys.run(" ; ".join(cmds), root=True, timeout=12)

        try:
            os.remove(tmp_file)
        except Exception:
            pass
        return len(packages)

    def dedup_native_libs(self, packages):
        if not self.sys.has_root or len(packages) < 2:
            self.last_dedup_summary = "Bỏ qua (<2 clone)"
            return

        py_code = f"""
import glob, hashlib, os, stat, subprocess

PKGS = {packages!r}
def get_se(p):
    try:
        out = subprocess.check_output(['ls', '-Z', p], stderr=subprocess.DEVNULL, text=True).strip()
        return out.split()[0] if out else ''
    except Exception:
        return ''

def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for ch in iter(lambda: f.read(1048576), b''):
            h.update(ch)
    return h.hexdigest()

groups = {{}}
for pkg in PKGS:
    pats = [
        f'/data/app/{{pkg}}-*/lib/arm64/*.so', f'/data/app/~~*/{{pkg}}-*/lib/arm64/*.so',
        f'/data/app/{{pkg}}-*/lib/arm/*.so', f'/data/app/~~*/{{pkg}}-*/lib/arm/*.so',
        f'/data/app/{{pkg}}-*/oat/arm64/*.vdex', f'/data/app/~~*/{{pkg}}-*/oat/arm64/*.vdex',
    ]
    for pat in pats:
        for fp in glob.glob(pat):
            if not os.path.isfile(fp) or os.path.islink(fp):
                continue
            try:
                st = os.stat(fp)
                if st.st_size < 1048576:
                    continue
                key = (os.path.basename(fp), st.st_size, st.st_dev, st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode))
                groups.setdefault(key, []).append((fp, st.st_ino))
            except Exception:
                pass

linked = 0
saved_bytes = 0
for key, items in groups.items():
    if len(items) < 2 or len({{ino for _, ino in items}}) <= 1:
        continue
    by_sig = {{}}
    for fp, ino in items:
        se = get_se(fp)
        if not se:
            continue
        by_sig.setdefault((sha256(fp), se), []).append((fp, ino))
    for (_, _), matches in by_sig.items():
        if len(matches) < 2:
            continue
        canon_fp, canon_ino = matches[0]
        for dst_fp, dst_ino in matches[1:]:
            if dst_ino == canon_ino:
                continue
            tmp_fp = dst_fp + '.xt_tmp'
            try:
                if os.path.exists(tmp_fp):
                    os.remove(tmp_fp)
                subprocess.check_call(['ln', canon_fp, tmp_fp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.replace(tmp_fp, dst_fp)
                linked += 1
                saved_bytes += key[1]
            except Exception:
                if os.path.exists(tmp_fp):
                    os.remove(tmp_fp)

print(f"Gộp {{linked}} file (~{{saved_bytes / 1048576.0:.0f}}MB)")
"""
        t_lib = "/data/data/com.termux/files/usr/lib"
        py_bin = (
            f"env LD_LIBRARY_PATH={t_lib} {shlex.quote(sys.executable)}"
            if os.path.isdir(t_lib)
            else shlex.quote(sys.executable)
        )
        rc, out, _ = self.sys.run(f"{py_bin} -c {shlex.quote(py_code)}", root=True, timeout=40)
        if rc == 0 and out:
            self.last_dedup_summary = out.strip()
            self.log(f"[Dedup .so] {self.last_dedup_summary}", "INFO")

    def optimize_android_kernel(self, ultra_squeeze=True):
        self_pid = os.getpid()
        bloat_cmds = " ; ".join(
            f"if pidof {p} >/dev/null 2>&1; then cmd activity force-stop {p} >/dev/null 2>&1 || am force-stop {p} >/dev/null 2>&1 || true; fi"
            for p in BLOAT_PACKAGES
        )
        squeeze_cmd = (
            "for bp in $(ps -A -o PID,ARGS 2>/dev/null | grep -E 'com\\.google\\.process\\.gservices|com\\.google\\.android\\.gms|android\\.process\\.media|webview_zygote|sandboxed_process' | grep -v grep | awk '{print $1}'); do "
            "  [ -d \"/proc/$bp\" ] || continue; "
            "  echo 3 > \"/proc/$bp/clear_refs\" 2>/dev/null || true; "
            "  echo all > \"/proc/$bp/reclaim\" 2>/dev/null || echo file > \"/proc/$bp/reclaim\" 2>/dev/null || true; "
            "done; "
            if ultra_squeeze
            else ""
        )
        swappiness_val = "60" if ultra_squeeze else "35"

        cmd = (
            f"echo -400 > /proc/{self_pid}/oom_score_adj 2>/dev/null || true; "
            "echo 0 > /proc/sys/vm/page-cluster 2>/dev/null || true; "
            f"echo {swappiness_val} > /proc/sys/vm/swappiness 2>/dev/null || true; "
            "echo 180 > /proc/sys/vm/vfs_cache_pressure 2>/dev/null || true; "
            "echo 0 > /proc/sys/vm/watermark_boost_factor 2>/dev/null || true; "
            "echo 400 > /proc/sys/vm/dirty_expire_centisecs 2>/dev/null || true; "
            "settings put global window_animation_scale 0.0 2>/dev/null || true; "
            "settings put global transition_animation_scale 0.0 2>/dev/null || true; "
            "settings put global animator_duration_scale 0.0 2>/dev/null || true; "
            "settings put global activity_manager_constants max_cached_processes=3 2>/dev/null || true; "
            f"{bloat_cmds}; "
            f"{squeeze_cmd}"
            "sync; echo 3 > /proc/sys/vm/drop_caches 2>/dev/null || true"
        )
        self.sys.run(cmd, root=True, timeout=14)

    def tune_and_protect_pids(self, pid_list, enable_thread_tune=True, ultra_squeeze=True):
        if not self.sys.has_root or not pid_list:
            return
        pids_space = " ".join(str(p) for p in pid_list if p)
        if not pids_space:
            return

        thread_block = ""
        if enable_thread_tune:
            thread_block = (
                "  for td in /proc/$pid/task/*; do "
                "    [ -f \"$td/comm\" ] || continue; "
                "    tid=\"${td##*/}\"; "
                "    IFS= read -r cn < \"$td/comm\" 2>/dev/null || continue; "
                "    case \"$cn\" in "
                "      *FMOD*|*fmod*|*Audio*|*audio*|*Sound*|*sound*|*AAudio*|*OpenSL*|*MediaCodec*|*Crashpad*|*Telemetry*|*Analytics*|*Perfetto*) "
                "        chrt -i -p 0 \"$tid\" >/dev/null 2>&1 || true; "
                "        renice -n 19 -p \"$tid\" >/dev/null 2>&1 || true; "
                "        ;; "
                "      *RenderThread*|*hwuiTask*|*Profile*|*Jit*|*Shader*|*Vulkan*|*GLThread*|*Mali*|*mali*|*kgsl*|*GPU*|*EGL*|*HWC*) "
                "        renice -n 19 -p \"$tid\" >/dev/null 2>&1 || true; "
                "        ;; "
                "      *\"RBX Worker E\"*|*\"RBX Worker F\"*|*\"RBX Worker G\"*|*\"RBX Worker H\"*) "
                "        renice -n 16 -p \"$tid\" >/dev/null 2>&1 || true; "
                "        ;; "
                "    esac; "
                "  done; "
            )

        reclaim_line = (
            "  [ -f \"/proc/$pid/reclaim\" ] && echo file > \"/proc/$pid/reclaim\" 2>/dev/null || true; "
            if ultra_squeeze
            else ""
        )

        cmd = (
            f"for pid in {pids_space}; do "
            "  [ -d \"/proc/$pid\" ] || continue; "
            "  echo -900 > \"/proc/$pid/oom_score_adj\" 2>/dev/null || true; "
            "  ionice -c 2 -n 6 -p \"$pid\" >/dev/null 2>&1 || true; "
            "  [ -f \"/proc/$pid/clear_refs\" ] && echo 3 > \"/proc/$pid/clear_refs\" 2>/dev/null || true; "
            f"{reclaim_line}"
            f"{thread_block}"
            "done"
        )
        self.sys.run(cmd, root=True, timeout=8)

    def clean_ram_now(self, ultra_squeeze=True):
        self.optimize_android_kernel(ultra_squeeze=ultra_squeeze)


# ==============================================================================
# MODULE BÁO CÁO WEB API & API KEY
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
                "active_tabs": sum(1 for x in instances.values() if x.get("state") == "ONLINE"),
            },
            "accounts": list(instances.values()),
        }

        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            web_cfg["endpoint_url"],
            data=data_bytes,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {web_cfg['api_key']}",
                "X-API-Key": web_cfg["api_key"],
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.status


# ==============================================================================
# BỘ ĐIỀU KHIỂN AUTO-REJOIN (KẾT HỢP NHỊP TIM AUTOEXEC + GIÁM SÁT PID/RAM)
# ==============================================================================
class XuantamRejoinEngine:
    def __init__(self):
        self.sys = SystemHelper()
        self.config = self.load_config()
        self.optimizer = PerformanceOptimizer(self.sys, self.log)
        self.running = False
        self.instances = {}
        self.last_ram_clean = time.time()
        self.start_time = time.time()
        self.reporter = WebTelemetryReporter(
            lambda: self.config,
            lambda: self.instances,
            self.sys,
            self.log,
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
        info = self.instances.setdefault(
            pkg,
            {
                "package": pkg,
                "user_id": "Unknown",
                "username": self.sys.format_pkg_short_name(pkg),
                "state": "STARTING",
                "pid": "-",
                "rss_mb": 0,
                "fps": 0,
                "ping": 0,
                "rejoin_count": 0,
                "last_rejoin": 0,
                "last_reason": reason,
            },
        )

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
        deep_url = (
            vip_link
            if (vip_link.startswith("http") or vip_link.startswith("roblox://"))
            else f"roblox://placeId={place_id}"
        )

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
        perf = self.config.get("perf", {})
        target_fps = int(perf.get("target_fps_cap", 15))
        ultra_squeeze = bool(perf.get("ultra_ram_squeeze", True))

        if perf.get("optimize_kernel", True):
            self.optimizer.optimize_android_kernel(ultra_squeeze=ultra_squeeze)

        if perf.get("dedup_libs", True) and len(pkgs) >= 2:
            self.optimizer.dedup_native_libs(pkgs)

        if perf.get("apply_fflags", True) and pkgs:
            self.optimizer.apply_fflags_to_packages(pkgs, target_fps=target_fps)

        if perf.get("deploy_autoexec_hb", True):
            self.optimizer.deploy_autoexec_companion(pkgs)

        return pkgs

    def render_live_dashboard(self):
        total_ram, used_ram, avail_ram, ram_pct = self.sys.get_ram_info()
        cpu_load = self.sys.get_cpu_load()
        uptime_sec = int(time.time() - self.start_time)
        uh, um, us = uptime_sec // 3600, (uptime_sec % 3600) // 60, uptime_sec % 60

        root_badge = f"{Color.GREEN}ROOT OK{Color.RESET}" if self.sys.has_root else f"{Color.RED}NO-ROOT{Color.RESET}"
        dedup_info = self.optimizer.last_dedup_summary

        lines = []
        lines.append("\033[H\033[J")
        lines.append(f"{Color.CYAN}{Color.BOLD}╔════════════════════════════════════════════════════════════╗{Color.RESET}")
        lines.append(f"{Color.CYAN}{Color.BOLD}║   XUANTAM HUB v3.7 - AUTOEXEC + SIÊU TỐI ƯU HIỆU NĂNG MÁY  ║{Color.RESET}")
        lines.append(f"{Color.CYAN}{Color.BOLD}╚════════════════════════════════════════════════════════════╝{Color.RESET}")
        lines.append(
            f" Quyền: [{root_badge}] | PlaceID: {Color.YELLOW}{self.config.get('place_id')}{Color.RESET} | "
            f"Dedup: {Color.GREEN}{dedup_info}{Color.RESET}"
        )
        lines.append(
            f" RAM: {Color.GREEN}{used_ram}/{total_ram}MB ({ram_pct}%){Color.RESET} | "
            f"Trống: {Color.CYAN}{avail_ram}MB{Color.RESET} | CPU: {Color.YELLOW}{cpu_load}{Color.RESET} | "
            f"Uptime: {uh:02d}:{um:02d}:{us:02d}"
        )
        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        lines.append(f"{Color.BOLD} {'TÀI KHOẢN / CLONE':<24} {'TRẠNG THÁI':<12} {'RAM':<6} {'FPS':<5} {'PING':<6} {'RJ'}{Color.RESET}")
        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")

        if not self.instances:
            lines.append(f" {Color.YELLOW}Đang quét tất cả các bản Roblox Clone trên máy ảo...{Color.RESET}")
        else:
            for pkg, info in self.instances.items():
                uname = info.get("username", "Unknown")
                short_pkg = self.sys.format_pkg_short_name(pkg)
                display_name = f"{uname[:13]} ({short_pkg[:8]})"
                state = info.get("state", "INIT")
                if state == "ONLINE":
                    st_str = f"{Color.GREEN}● ONLINE{Color.RESET}   "
                elif state == "LOADING":
                    st_str = f"{Color.CYAN}◐ LOADING{Color.RESET}  "
                elif state == "REJOINING":
                    st_str = f"{Color.YELLOW}↻ REJOIN{Color.RESET}   "
                else:
                    st_str = f"{Color.RED}✖ OFFLINE{Color.RESET}  "

                rss_str = f"{info.get('rss_mb', 0)}M" if info.get("rss_mb", 0) > 0 else "-"
                fps_val = info.get("fps", 0)
                ping_val = info.get("ping", 0)
                rj = info.get("rejoin_count", 0)
                lines.append(f" {display_name:<24} {st_str} {rss_str:<6} {fps_val:<5} {ping_val:<6} {rj}")

        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        lines.append(f" {Color.GREEN}* Autoexecute: Giữ file Lua cá nhân + companion (Không màn đen).{Color.RESET}")
        lines.append(f" {Color.DIM}Nhấn [Ctrl + C] để tạm dừng và quay về Menu cấu hình.{Color.RESET}")
        sys.stdout.write("\n".join(lines) + "\n")
        sys.stdout.flush()

    def start_watchdog(self):
        print(f"\n{Color.YELLOW}[*] Đang tối ưu hiệu năng máy, gộp .so & nạp Autoexecute companion...{Color.RESET}")
        pkgs = self.prepare_environment()
        if not pkgs:
            print(f"\n{Color.RED}[!] Không tìm thấy bản Roblox / Clone nào trên máy ảo!{Color.RESET}")
            if not self.sys.has_root:
                print(f"{Color.YELLOW}    -> Cấp quyền Root (su) cho Termux rồi thử lại.{Color.RESET}")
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
                "pid": "-",
                "rss_mb": 0,
                "fps": 0,
                "ping": 0,
                "rejoin_count": 0,
                "last_rejoin": 0,
                "last_reason": "",
            }

        try:
            while self.running:
                now = time.time()
                perf = self.config.get("perf", {})
                ultra_squeeze = bool(perf.get("ultra_ram_squeeze", True))

                clean_min = int(perf.get("auto_clean_ram_min", 5))
                if clean_min > 0 and (now - self.last_ram_clean) >= clean_min * 60:
                    self.optimizer.clean_ram_now(ultra_squeeze=ultra_squeeze)
                    self.last_ram_clean = now

                proc_stats = self.sys.get_running_process_stats(pkgs)
                hb_map = self.read_lua_heartbeats()
                hb_timeout = int(self.config.get("heartbeat_timeout", 60))
                launch_delay = int(self.config.get("launch_delay", 7))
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

                    pstat = proc_stats.get(pkg, {})
                    pid = pstat.get("pid")
                    rss_mb = pstat.get("rss_mb", 0)

                    if not pid:
                        info["state"] = "OFFLINE"
                        info["pid"] = "-"
                        info["rss_mb"] = 0
                        info["fps"] = 0
                        if self.launch_or_rejoin_package(pkg, reason="App tắt / Crash"):
                            self.render_live_dashboard()
                            time.sleep(launch_delay)
                        continue

                    info["pid"] = pid
                    info["rss_mb"] = rss_mb
                    active_pids.append(pid)

                    hb = hb_map.get(info["user_id"])
                    since_launch = now - info.get("last_rejoin", 0)

                    if hb:
                        hb_age = now - float(hb.get("timestamp", 0))
                        info["fps"] = int(hb.get("fps", 0))
                        info["ping"] = int(hb.get("ping", 0))
                        if hb.get("username"):
                            info["username"] = hb["username"]

                        if hb_age <= hb_timeout:
                            info["state"] = "ONLINE"
                        else:
                            if since_launch > hb_timeout:
                                if self.launch_or_rejoin_package(pkg, reason=f"Treo game ({int(hb_age)}s)"):
                                    self.render_live_dashboard()
                                    time.sleep(launch_delay)
                    else:
                        if rss_mb < 55 and (info.get("last_rejoin", 0) == 0 or since_launch > 60):
                            if self.launch_or_rejoin_package(pkg, reason=f"Treo tiến trình ({rss_mb}MB)"):
                                self.render_live_dashboard()
                                time.sleep(launch_delay)
                        elif info.get("last_rejoin", 0) == 0:
                            info["state"] = "ONLINE"
                        elif since_launch > max(hb_timeout + 20, 80):
                            if self.launch_or_rejoin_package(pkg, reason="Vào game quá lâu"):
                                self.render_live_dashboard()
                                time.sleep(launch_delay)
                        else:
                            info["state"] = "LOADING"

                self.optimizer.tune_and_protect_pids(
                    active_pids,
                    enable_thread_tune=perf.get("thread_cpu_tune", True),
                    ultra_squeeze=ultra_squeeze,
                )

                self.render_live_dashboard()
                time.sleep(max(5, int(self.config.get("check_interval", 8))))

        except KeyboardInterrupt:
            self.running = False
            self.reporter.stop()
            print(f"\n{Color.YELLOW}[!] Đã tạm dừng Watchdog. Quay về Menu cấu hình...{Color.RESET}")
            time.sleep(1)


def clear_screen():
    sys.stdout.write("\033[H\033[J")
    sys.stdout.flush()


def interactive_menu(engine: XuantamRejoinEngine):
    while True:
        clear_screen()
        cfg = engine.config
        perf = cfg.get("perf", {})
        web = cfg.get("web_api", {})
        pkgs = engine.sys.detect_all_roblox_clones()
        sel_pkgs = cfg.get("selected_packages", [])
        pkg_display = f"MỞ TẤT CẢ ({len(pkgs)} clone)" if not sel_pkgs else f"{len(sel_pkgs)}/{len(pkgs)} clone đã chọn"

        def badge(flag):
            return f"{Color.GREEN}BẬT{Color.RESET}" if flag else f"{Color.RED}TẮT{Color.RESET}"

        print(f"{Color.CYAN}{Color.BOLD}╔════════════════════════════════════════════════════════════╗{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}║   XUANTAM HUB v3.7 - AUTOEXEC + SIÊU TỐI ƯU HIỆU NĂNG MÁY  ║{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}╚════════════════════════════════════════════════════════════╝{Color.RESET}")
        print(f"  Quyền Root      : {badge(engine.sys.has_root)} | Clone phát hiện: {Color.YELLOW}{len(pkgs)}{Color.RESET}")
        print(f"  Game PlaceID    : {Color.CYAN}{cfg.get('place_id')}{Color.RESET} (PS99: 8737899170)")
        print(f"  Autoexec HB     : [{badge(perf.get('deploy_autoexec_hb'))}] (Không màn đen) | Tab: {Color.GREEN}{pkg_display}{Color.RESET}")
        print(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        print(f"  {Color.GREEN}{Color.BOLD}[1] BẮT ĐẦU CHẠY ALL CLONE + SIÊU TỐI ƯU HIỆU NĂNG MÁY{Color.RESET}")
        print(f"  {Color.WHITE}[2] Đổi PlaceID hoặc Link VIP Server{Color.RESET}")
        print(f"  {Color.WHITE}[3] Xem & Chọn Roblox Clone (Mặc định mở TẤT CẢ){Color.RESET}")
        print(f"  {Color.WHITE}[4] Cấu hình Hiệu Năng & Autoexecute:{Color.RESET}")
        print(f"      - Siêu ép RAM: [{badge(perf.get('ultra_ram_squeeze'))}] | Gộp .so: [{badge(perf.get('dedup_libs'))}] | Ép CPU: [{badge(perf.get('thread_cpu_tune'))}]")
        print(f"      - FFlags ({perf.get('target_fps_cap', 15)} FPS): [{badge(perf.get('apply_fflags'))}] | Autoexec HB: [{badge(perf.get('deploy_autoexec_hb'))}]")
        print(f"  {Color.WHITE}[5] Tối Ưu RAM/CPU & Nạp Autoexec Companion Ngay{Color.RESET}")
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
                _, uname = engine.sys.read_roblox_account_info(p)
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
            print(f"\n{Color.CYAN}--- CẤU HÌNH HIỆU NĂNG MÁY & AUTOEXECUTE ---{Color.RESET}")
            print(f"  [1] Đổi giới hạn FPS FFlags gốc (Hiện tại: {perf.get('target_fps_cap', 15)} FPS)")
            print("  [2] Bật/Tắt Siêu ép RAM tiến trình nền & swap")
            print("  [3] Bật/Tắt Gộp thư viện .so/.vdex giữa các clone")
            print("  [4] Bật/Tắt Tinh chỉnh luồng CPU (âm thanh/telemetry/đồ họa)")
            print("  [5] Bật/Tắt FFlags Engine (ClientAppSettings.json)")
            print("  [6] Bật/Tắt Ghi companion vào Autoexecute (Anti-AFK & Heartbeat)")
            sub = input(" ➤ Chọn mục: ").strip()
            if sub == "1":
                val = input(" ➤ Nhập mức FPS gốc (5 đến 60): ").strip()
                if val.isdigit() and 5 <= int(val) <= 60:
                    perf["target_fps_cap"] = int(val)
            elif sub == "2":
                perf["ultra_ram_squeeze"] = not perf.get("ultra_ram_squeeze", True)
            elif sub == "3":
                perf["dedup_libs"] = not perf.get("dedup_libs", True)
            elif sub == "4":
                perf["thread_cpu_tune"] = not perf.get("thread_cpu_tune", True)
            elif sub == "5":
                perf["apply_fflags"] = not perf.get("apply_fflags", True)
            elif sub == "6":
                perf["deploy_autoexec_hb"] = not perf.get("deploy_autoexec_hb", True)
            cfg["perf"] = perf
            engine.save_config(cfg)
            print(f"{Color.GREEN}✔ Đã lưu cài đặt!{Color.RESET}")
            time.sleep(0.8)

        elif choice == "5":
            print(f"\n{Color.YELLOW}Đang siêu ép RAM, gộp .so và nạp Autoexecute companion...{Color.RESET}")
            engine.prepare_environment()
            _, _, avail, pct = engine.sys.get_ram_info()
            print(f"{Color.GREEN}✔ Xong ({engine.optimizer.last_dedup_summary}) | RAM trống: {avail}MB ({pct}% dùng).{Color.RESET}")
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


def main():
    engine = XuantamRejoinEngine()
    if "--start" in sys.argv or "-s" in sys.argv:
        engine.start_watchdog()
    else:
        interactive_menu(engine)


if __name__ == "__main__":
    main()
