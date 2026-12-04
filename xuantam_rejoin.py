#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM HUB - TOOL REJOIN & SIÊU TỐI ƯU RAM/CPU v3.5 (NO-AUTOEXEC EDITION)
- Quét TOÀN BỘ Roblox & mọi bản Clone (Noka, Zam, Delta, VNG, AppCloner...)
- Hoàn toàn KHÔNG đụng vào Autoexecute (bạn tự tiêm script qua Executor)
- Siêu tối ưu hệ thống 4 tầng:
  1. Hard-link Deduplicate thư viện .so/.vdex giữa các clone (tiết kiệm hàng trăm MB RAM)
  2. Thread-level CPU Tuning (ép âm thanh/telemetry về idle, hạ đồ họa, giữ nguyên Worker)
  3. Kernel VM & Memory Reclaim (khóa oom_score_adj -900, dọn file cache, ép app nền)
  4. FFlags Ultra-Potato (tắt bóng, vân bề mặt, telemetry, giới hạn FPS gốc)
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
    "version": "3.5",
    "place_id": DEFAULT_PLACE_ID,
    "vip_server_link": "",
    "selected_packages": [],
    "check_interval": 10,
    "launch_delay": 8,
    "rejoin_cooldown": 35,
    "lag_fix": {
        "apply_fflags": True,
        "dedup_libs": True,
        "optimize_kernel": True,
        "thread_cpu_tune": True,
        "auto_clean_ram_min": 8,
        "target_fps_cap": 15
    },
    "web_api": {
        "enabled": False,
        "endpoint_url": "https://your-domain.com/api/v1/heartbeat",
        "api_key": "",
        "device_name": "CloudPhone-01",
        "push_interval": 20
    }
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

    def run(self, cmd, root=True, timeout=12):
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
        packages = set()
        keywords = (
            "roblox", "noka", "delta", "codex", "fluxus", "arceus",
            "hydrogen", "vega", "krnl", "trigon", "evon", "zam"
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
                elif line == "===APPDATA_SCAN===":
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
        """
        Lấy đồng thời PID và mức RAM thực tế (RSS MB) của từng package chỉ bằng 1 lệnh ps
        """
        stats = {p: {"pid": None, "rss_mb": 0} for p in packages}
        if not packages:
            return stats
        rc, out, _ = self.run("ps -A -o PID,RSS,ARGS 2>/dev/null || ps -o PID,RSS,NAME 2>/dev/null", root=True, timeout=5)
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
# BỘ SIÊU TỐI ƯU RAM & CPU CẤP KERNEL (KHÔNG AUTOEXECUTE)
# ==============================================================================
class DeepSystemOptimizer:
    def __init__(self, sys_helper: SystemHelper, logger):
        self.sys = sys_helper
        self.log = logger
        self.last_dedup_summary = "Chưa chạy"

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

    def dedup_native_libs(self, packages):
        """
        Gộp chung inode cho các thư viện libroblox.so / .vdex trùng lặp giữa các bản clone.
        Giúp tất cả tab dùng chung 1 vùng Page-Cache trên RAM thay vì nhân đôi dung lượng.
        """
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
            if not os.path.isfile(fp) or os.path.islink(fp): continue
            try:
                st = os.stat(fp)
                if st.st_size < 1048576: continue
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
        if not se: continue
        by_sig.setdefault((sha256(fp), se), []).append((fp, ino))
    for (_, _), matches in by_sig.items():
        if len(matches) < 2: continue
        canon_fp, canon_ino = matches[0]
        for dst_fp, dst_ino in matches[1:]:
            if dst_ino == canon_ino: continue
            tmp_fp = dst_fp + '.xt_tmp'
            try:
                if os.path.exists(tmp_fp): os.remove(tmp_fp)
                subprocess.check_call(['ln', canon_fp, tmp_fp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.replace(tmp_fp, dst_fp)
                linked += 1
                saved_bytes += key[1]
            except Exception:
                if os.path.exists(tmp_fp): os.remove(tmp_fp)

print(f"Gộp {{linked}} file (~{{saved_bytes / 1048576.0:.0f}}MB)")
"""
        t_lib = "/data/data/com.termux/files/usr/lib"
        py_bin = f"env LD_LIBRARY_PATH={t_lib} {shlex.quote(sys.executable)}" if os.path.isdir(t_lib) else shlex.quote(sys.executable)
        rc, out, _ = self.sys.run(f"{py_bin} -c {shlex.quote(py_code)}", root=True, timeout=40)
        if rc == 0 and out:
            self.last_dedup_summary = out.strip()
            self.log(f"[Dedup .so] {self.last_dedup_summary}", "INFO")

    def optimize_android_kernel(self):
        """
        Tinh chỉnh tham số VM Kernel, tắt hiệu ứng UI, giới hạn tiến trình nền và nén dịch vụ Google
        """
        self_pid = os.getpid()
        bloat_cmds = " ; ".join(
            f"if pidof {p} >/dev/null 2>&1; then cmd activity force-stop {p} >/dev/null 2>&1 || am force-stop {p} >/dev/null 2>&1 || true; fi"
            for p in BLOAT_PACKAGES
        )
        cmd = (
            f"echo -300 > /proc/{self_pid}/oom_score_adj 2>/dev/null || true; "
            "echo 0 > /proc/sys/vm/page-cluster 2>/dev/null || true; "
            "echo 35 > /proc/sys/vm/swappiness 2>/dev/null || true; "
            "echo 150 > /proc/sys/vm/vfs_cache_pressure 2>/dev/null || true; "
            "echo 0 > /proc/sys/vm/watermark_boost_factor 2>/dev/null || true; "
            "echo 500 > /proc/sys/vm/dirty_expire_centisecs 2>/dev/null || true; "
            "settings put global window_animation_scale 0.0 2>/dev/null || true; "
            "settings put global transition_animation_scale 0.0 2>/dev/null || true; "
            "settings put global animator_duration_scale 0.0 2>/dev/null || true; "
            "settings put global activity_manager_constants max_cached_processes=4 2>/dev/null || true; "
            f"{bloat_cmds}; "
            "for bp in $(ps -A -o PID,ARGS 2>/dev/null | grep -E 'com\\.google\\.process\\.gservices|com\\.google\\.android\\.gms|android\\.process\\.media' | grep -v grep | awk '{print $1}'); do "
            "  [ -d \"/proc/$bp\" ] || continue; "
            "  echo 3 > \"/proc/$bp/clear_refs\" 2>/dev/null || true; "
            "  echo file > \"/proc/$bp/reclaim\" 2>/dev/null || true; "
            "done; "
            "sync; echo 3 > /proc/sys/vm/drop_caches 2>/dev/null || true"
        )
        self.sys.run(cmd, root=True, timeout=12)

    def tune_and_protect_pids(self, pid_list, enable_thread_tune=True):
        """
        1. Khóa oom_score_adj = -900 chống Android lmkd giết nhầm tab game
        2. Thu hồi bộ nhớ file thừa (clear_refs=3, reclaim=file) mà không làm giật game
        3. Tinh chỉnh từng luồng con: ép âm thanh/telemetry sang idle, hạ đồ họa xuống +19, giữ nguyên RBX Worker chính
        """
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

        cmd = (
            f"for pid in {pids_space}; do "
            "  [ -d \"/proc/$pid\" ] || continue; "
            "  echo -900 > \"/proc/$pid/oom_score_adj\" 2>/dev/null || true; "
            "  ionice -c 2 -n 6 -p \"$pid\" >/dev/null 2>&1 || true; "
            "  [ -f \"/proc/$pid/clear_refs\" ] && echo 3 > \"/proc/$pid/clear_refs\" 2>/dev/null || true; "
            "  [ -f \"/proc/$pid/reclaim\" ] && echo file > \"/proc/$pid/reclaim\" 2>/dev/null || true; "
            f"{thread_block}"
            "done"
        )
        self.sys.run(cmd, root=True, timeout=8)

    def clean_ram_now(self):
        self.optimize_android_kernel()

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
# BỘ ĐIỀU KHIỂN AUTO-REJOIN & GIÁM SÁT TIẾN TRÌNH (KHÔNG CẦN AUTOEXECUTE)
# ==============================================================================
class XuantamRejoinEngine:
    def __init__(self):
        self.sys = SystemHelper()
        self.config = self.load_config()
        self.optimizer = DeepSystemOptimizer(self.sys, self.log)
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

    def launch_or_rejoin_package(self, pkg, reason="Khởi động"):
        info = self.instances.setdefault(pkg, {
            "package": pkg,
            "user_id": "Unknown",
            "username": self.sys.format_pkg_short_name(pkg),
            "state": "STARTING",
            "pid": "-",
            "rss_mb": 0,
            "rejoin_count": 0,
            "last_rejoin": 0,
            "last_reason": reason
        })

        now = time.time()
        cooldown = int(self.config.get("rejoin_cooldown", 35))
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
        target_fps = int(lag_cfg.get("target_fps_cap", 15))

        if lag_cfg.get("optimize_kernel", True):
            self.optimizer.optimize_android_kernel()

        if lag_cfg.get("dedup_libs", True) and len(pkgs) >= 2:
            self.optimizer.dedup_native_libs(pkgs)

        if lag_cfg.get("apply_fflags", True) and pkgs:
            self.optimizer.apply_fflags_to_packages(pkgs, target_fps=target_fps)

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
        lines.append(f"{Color.CYAN}{Color.BOLD}║   XUANTAM HUB REJOIN v3.5 - SIÊU TỐI ƯU RAM/CPU (NO-LUA)   ║{Color.RESET}")
        lines.append(f"{Color.CYAN}{Color.BOLD}╚════════════════════════════════════════════════════════════╝{Color.RESET}")
        lines.append(
            f" Quyền: [{root_badge}] | PlaceID: {Color.YELLOW}{self.config.get('place_id')}{Color.RESET} | "
            f"Dedup .so: {Color.GREEN}{dedup_info}{Color.RESET}"
        )
        lines.append(
            f" RAM: {Color.GREEN}{used_ram}/{total_ram}MB ({ram_pct}%){Color.RESET} | "
            f"Trống: {Color.CYAN}{avail_ram}MB{Color.RESET} | CPU: {Color.YELLOW}{cpu_load}{Color.RESET} | "
            f"Uptime: {uh:02d}:{um:02d}:{us:02d}"
        )
        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        lines.append(f"{Color.BOLD} {'TÀI KHOẢN / CLONE':<25} {'TRẠNG THÁI':<13} {'PID':<7} {'RAM':<7} {'REJOIN'}{Color.RESET}")
        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")

        if not self.instances:
            lines.append(f" {Color.YELLOW}Đang quét tất cả các bản Roblox Clone trên máy ảo...{Color.RESET}")
        else:
            for pkg, info in self.instances.items():
                uname = info.get("username", "Unknown")
                short_pkg = self.sys.format_pkg_short_name(pkg)
                display_name = f"{uname[:13]} ({short_pkg[:9]})"
                state = info.get("state", "INIT")
                if state == "ONLINE":
                    st_str = f"{Color.GREEN}● ONLINE{Color.RESET}    "
                elif state == "LOADING":
                    st_str = f"{Color.CYAN}◐ LOADING{Color.RESET}   "
                elif state == "REJOINING":
                    st_str = f"{Color.YELLOW}↻ REJOINING{Color.RESET} "
                else:
                    st_str = f"{Color.RED}✖ OFFLINE{Color.RESET}   "

                pid_str = str(info.get("pid") or "-")
                rss_str = f"{info.get('rss_mb', 0)}M" if info.get("rss_mb", 0) > 0 else "-"
                rj = info.get("rejoin_count", 0)
                lines.append(f" {display_name:<25} {st_str} {pid_str:<7} {rss_str:<7} {rj} lần")

        lines.append(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        lines.append(f" {Color.GREEN}* Chế độ sạch: Không tự chép Lua. Bạn tự Execute script bằng Executor.{Color.RESET}")
        lines.append(f" {Color.DIM}Nhấn [Ctrl + C] để tạm dừng và quay về Menu cấu hình.{Color.RESET}")
        sys.stdout.write("\n".join(lines) + "\n")
        sys.stdout.flush()

    def start_watchdog(self):
        print(f"\n{Color.YELLOW}[*] Đang tinh chỉnh Kernel, gộp thư viện .so & nạp FFlags Ultra-Potato...{Color.RESET}")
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
                "pid": "-",
                "rss_mb": 0,
                "rejoin_count": 0,
                "last_rejoin": 0,
                "last_reason": ""
            }

        try:
            while self.running:
                now = time.time()
                lag_cfg = self.config.get("lag_fix", {})

                clean_min = int(lag_cfg.get("auto_clean_ram_min", 8))
                if clean_min > 0 and (now - self.last_ram_clean) >= clean_min * 60:
                    self.optimizer.clean_ram_now()
                    self.last_ram_clean = now

                proc_stats = self.sys.get_running_process_stats(pkgs)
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

                    pstat = proc_stats.get(pkg, {})
                    pid = pstat.get("pid")
                    rss_mb = pstat.get("rss_mb", 0)

                    if not pid:
                        info["state"] = "OFFLINE"
                        info["pid"] = "-"
                        info["rss_mb"] = 0
                        if self.launch_or_rejoin_package(pkg, reason="App chưa mở / Bị Crash"):
                            self.render_live_dashboard()
                            time.sleep(launch_delay)
                        continue

                    info["pid"] = pid
                    info["rss_mb"] = rss_mb
                    active_pids.append(pid)

                    # Nếu tiến trình sống nhưng tụt RAM dưới 55MB (treo màn hình đen/zombie) -> Rejoin
                    since_launch = now - info.get("last_rejoin", 0)
                    if rss_mb < 55 and (info.get("last_rejoin", 0) == 0 or since_launch > 60):
                        if self.launch_or_rejoin_package(pkg, reason=f"Tiến trình treo ({rss_mb}MB RAM)"):
                            self.render_live_dashboard()
                            time.sleep(launch_delay)
                        continue

                    if info.get("last_rejoin", 0) > 0 and since_launch < 15:
                        info["state"] = "LOADING"
                    else:
                        info["state"] = "ONLINE"

                self.optimizer.tune_and_protect_pids(
                    active_pids,
                    enable_thread_tune=lag_cfg.get("thread_cpu_tune", True)
                )

                self.render_live_dashboard()
                time.sleep(max(5, int(self.config.get("check_interval", 10))))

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
        print(f"{Color.CYAN}{Color.BOLD}║   XUANTAM HUB REJOIN v3.5 - SIÊU TỐI ƯU RAM/CPU (NO-LUA)   ║{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}╚════════════════════════════════════════════════════════════╝{Color.RESET}")
        print(f"  Trạng thái Root : {badge(engine.sys.has_root)} | Roblox Clone tìm thấy: {Color.YELLOW}{len(pkgs)}{Color.RESET}")
        print(f"  Game PlaceID    : {Color.CYAN}{cfg.get('place_id')}{Color.RESET} (PS99: 8737899170)")
        print(f"  Chế độ mở tab   : {Color.GREEN}{pkg_display}{Color.RESET} | AutoExecute: {Color.RED}ĐÃ GỠ BỎ{Color.RESET}")
        print(f"{Color.DIM}──────────────────────────────────────────────────────────────{Color.RESET}")
        print(f"  {Color.GREEN}{Color.BOLD}[1] BẮT ĐẦU CHẠY ALL ROBLOX CLONE + SIÊU TỐI ƯU RAM/CPU{Color.RESET}")
        print(f"  {Color.WHITE}[2] Đổi PlaceID hoặc Link VIP Server{Color.RESET}")
        print(f"  {Color.WHITE}[3] Xem & Chọn Roblox Clone (Mặc định mở TẤT CẢ){Color.RESET}")
        print(f"  {Color.WHITE}[4] Cấu hình Siêu Tối Ưu Hệ Thống:{Color.RESET}")
        print(f"      - Gộp thư viện .so (Tiết kiệm RAM): [{badge(lag.get('dedup_libs'))}] | Ép luồng CPU: [{badge(lag.get('thread_cpu_tune'))}]")
        print(f"      - FFlags Ultra-Potato ({lag.get('target_fps_cap', 15)} FPS)     : [{badge(lag.get('apply_fflags'))}] | Kernel VM   : [{badge(lag.get('optimize_kernel'))}]")
        print(f"  {Color.WHITE}[5] Gộp .so & Dọn Sạch RAM Hệ Thống Ngay Lập Tức{Color.RESET}")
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
            print(f"\n{Color.CYAN}--- CẤU HÌNH SIÊU TỐI ƯU RAM & CPU ---{Color.RESET}")
            print(f"  [1] Đổi giới hạn FPS FFlags gốc (Hiện tại: {lag.get('target_fps_cap', 15)} FPS)")
            print("  [2] Bật/Tắt Gộp thư viện .so/.vdex giữa các clone (Hard-link RAM)")
            print("  [3] Bật/Tắt Tinh chỉnh luồng CPU (Ép âm thanh/telemetry về idle)")
            print("  [4] Bật/Tắt FFlags Ultra-Potato (ClientAppSettings.json)")
            print("  [5] Bật/Tắt Tối ưu Kernel VM & Dọn rác ứng dụng nền")
            sub = input(" ➤ Chọn mục: ").strip()
            if sub == "1":
                val = input(" ➤ Nhập mức FPS gốc (Khuyên dùng 10 đến 20 FPS): ").strip()
                if val.isdigit() and 5 <= int(val) <= 60:
                    lag["target_fps_cap"] = int(val)
            elif sub == "2":
                lag["dedup_libs"] = not lag.get("dedup_libs", True)
            elif sub == "3":
                lag["thread_cpu_tune"] = not lag.get("thread_cpu_tune", True)
            elif sub == "4":
                lag["apply_fflags"] = not lag.get("apply_fflags", True)
            elif sub == "5":
                lag["optimize_kernel"] = not lag.get("optimize_kernel", True)
            cfg["lag_fix"] = lag
            engine.save_config(cfg)
            print(f"{Color.GREEN}✔ Đã lưu cài đặt Siêu Tối Ưu!{Color.RESET}")
            time.sleep(0.8)

        elif choice == "5":
            print(f"\n{Color.YELLOW}Đang gộp thư viện .so, tinh chỉnh Kernel và dọn RAM...{Color.RESET}")
            engine.prepare_environment()
            _, used, avail, pct = engine.sys.get_ram_info()
            print(f"{Color.GREEN}✔ Hoàn tất ({engine.optimizer.last_dedup_summary}) | RAM trống: {avail} MB ({pct}% đang dùng).{Color.RESET}")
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
