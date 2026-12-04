#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
XUANTAM HUB REJOIN v4.0 - COMPACT TERMUX EDITION
- Giao diện gọn chuẩn màn hình nhỏ (không vỡ khung)
- Autoexecute ZArchiver: chỉ chạy Anti-AFK + Reconnect + Heartbeat (không màn đen)
- Mục [5]: Dọn RAM, gộp .so & ép CPU độc lập
"""

import os
import sys
import re
import time
import json
import shlex
import subprocess
from datetime import datetime

try:
    os.nice(10)
except Exception:
    pass


class C:
    R = "\033[0m"
    B = "\033[1m"
    D = "\033[2m"
    RED = "\033[91m"
    GRN = "\033[92m"
    YLW = "\033[93m"
    CYN = "\033[96m"
    WHT = "\033[97m"


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "xuantam_config.json")
LOG_FILE = os.path.join(BASE_DIR, "xuantam_rejoin.log")
DEFAULT_PLACE_ID = "8737899170"

DEFAULT_CONFIG = {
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
        "auto_clean_ram_min": 5,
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


def build_lua_companion():
    return """-- [[ XUANTAM HUB v4.0 - HEARTBEAT & ANTI-AFK ]]
repeat task.wait(0.5) until game:IsLoaded()

local Players = game:GetService("Players")
local VirtualUser = game:GetService("VirtualUser")
local TeleportService = game:GetService("TeleportService")
local GuiService = game:GetService("GuiService")
local HttpService = game:GetService("HttpService")

local LocalPlayer = Players.LocalPlayer
while not LocalPlayer do
    task.wait(0.5)
    LocalPlayer = Players.LocalPlayer
end

local USER_ID = tostring(LocalPlayer.UserId)
local HB_FILE = "xuantam_hb_" .. USER_ID .. ".json"

pcall(function()
    LocalPlayer.Idled:Connect(function()
        VirtualUser:CaptureController()
        VirtualUser:ClickButton2(Vector2.new(0, 0))
    end)
end)

pcall(function()
    GuiService.ErrorMessageChanged:Connect(function()
        task.wait(2)
        pcall(function()
            TeleportService:Teleport(game.PlaceId, LocalPlayer)
        end)
    end)
end)

task.spawn(function()
    while true do
        pcall(function()
            if writefile then
                writefile(HB_FILE, HttpService:JSONEncode({
                    user_id = USER_ID,
                    username = LocalPlayer.Name,
                    timestamp = os.time()
                }))
            end
        end)
        task.wait(5)
    end
end)
"""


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
        echo "===LIB==="
        find /data/app /data/data -maxdepth 4 -name "libroblox.so" 2>/dev/null
        echo "===DATA==="
        ls -d /data/data/*/files/appData 2>/dev/null
        """
        rc, out, _ = self.run(scan_script, root=True, timeout=10)
        if rc == 0 and out:
            sec = "PKG"
            for line in out.splitlines():
                line = line.strip()
                if not line:
                    continue
                if line == "===LIB===":
                    sec = "LIB"
                    continue
                if line == "===DATA===":
                    sec = "DATA"
                    continue
                if sec == "PKG":
                    pkg = line.replace("package:", "").strip()
                    low = pkg.lower()
                    if any(k in low for k in keywords) and not any(x in low for x in excluded):
                        packages.add(pkg)
                elif sec == "LIB":
                    for part in line.split("/"):
                        if "." in part and not part.startswith("~~") and not part.endswith(".so"):
                            clean = part.split("-")[0].strip()
                            if clean and "." in clean:
                                packages.add(clean)
                elif sec == "DATA":
                    parts = line.split("/")
                    if len(parts) >= 4 and "." in parts[3]:
                        packages.add(parts[3].strip())
        return sorted(list(packages))

    def format_pkg_short(self, pkg):
        low = pkg.lower()
        nums = re.findall(r"\d+", pkg)
        suf = f"-{nums[-1]}" if nums else ""
        for tag, label in (("noka", "Noka"), ("zam", "Zam"), ("delta", "Delta"), ("codex", "Codex")):
            if tag in low:
                return f"{label}{suf}"
        if pkg == "com.roblox.client":
            return "Roblox"
        short = pkg.split(".")[-1]
        return f"{short[:8]}{suf}" if suf and not short.endswith(nums[-1]) else short[:10]

    def get_running_stats(self, packages):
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
                    if ":" not in name and name in pkg_set and stats[name]["pid"] is None:
                        stats[name]["pid"] = pid
                        stats[name]["rss_mb"] = max(1, rss_kb // 1024)
        return stats

    def read_account_info(self, pkg):
        if not self.has_root:
            return None, None
        path = f"/data/data/{pkg}/files/appData/LocalStorage/appStorage.json"
        rc, out, _ = self.run(f"cat '{path}' 2>/dev/null", root=True, timeout=3)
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


class PerformanceOptimizer:
    def __init__(self, sys_helper: SystemHelper, logger):
        self.sys = sys_helper
        self.log = logger
        self.dedup_text = "0 file"

    def deploy_autoexec(self, packages):
        tmp_lua = os.path.join(BASE_DIR, ".tmp_companion.lua")
        try:
            with open(tmp_lua, "w", encoding="utf-8") as f:
                f.write(build_lua_companion())
        except Exception as e:
            self.log(f"Lỗi tạo Lua: {e}", "ERR")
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
            ae_dirs.update({"/sdcard/Delta/Autoexecute", "/sdcard/Noka/Autoexecute"})

        cmds = [
            f"mkdir -p '{d}' && cp -f '{tmp_lua}' '{d}/xuantam_rejoin_companion.lua' && chmod 664 '{d}/xuantam_rejoin_companion.lua'"
            for d in ae_dirs
        ]
        if cmds:
            self.sys.run(" ; ".join(cmds), root=True, timeout=10)

        try:
            os.remove(tmp_lua)
        except Exception:
            pass
        return len(ae_dirs)

    def dedup_native_libs(self, packages):
        if not self.sys.has_root or len(packages) < 2:
            self.dedup_text = "Bỏ qua"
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
    for pat in (
        f'/data/app/{{pkg}}-*/lib/arm64/*.so', f'/data/app/~~*/{{pkg}}-*/lib/arm64/*.so',
        f'/data/app/{{pkg}}-*/lib/arm/*.so', f'/data/app/~~*/{{pkg}}-*/lib/arm/*.so',
        f'/data/app/{{pkg}}-*/oat/arm64/*.vdex', f'/data/app/~~*/{{pkg}}-*/oat/arm64/*.vdex',
    ):
        for fp in glob.glob(pat):
            if not os.path.isfile(fp) or os.path.islink(fp): continue
            try:
                st = os.stat(fp)
                if st.st_size < 1048576: continue
                key = (os.path.basename(fp), st.st_size, st.st_dev, st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode))
                groups.setdefault(key, []).append((fp, st.st_ino))
            except Exception: pass
linked, saved = 0, 0
for key, items in groups.items():
    if len(items) < 2 or len({{ino for _, ino in items}}) <= 1: continue
    by_sig = {{}}
    for fp, ino in items:
        se = get_se(fp)
        if se: by_sig.setdefault((sha256(fp), se), []).append((fp, ino))
    for matches in by_sig.values():
        if len(matches) < 2: continue
        cfp, cino = matches[0]
        for dfp, dino in matches[1:]:
            if dino == cino: continue
            tmp = dfp + '.xt_tmp'
            try:
                if os.path.exists(tmp): os.remove(tmp)
                subprocess.check_call(['ln', cfp, tmp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.replace(tmp, dfp)
                linked += 1
                saved += key[1]
            except Exception:
                if os.path.exists(tmp): os.remove(tmp)
print(f"{{linked}} file (~{{saved / 1048576.0:.0f}}MB)")
"""
        t_lib = "/data/data/com.termux/files/usr/lib"
        py_bin = f"env LD_LIBRARY_PATH={t_lib} {shlex.quote(sys.executable)}" if os.path.isdir(t_lib) else shlex.quote(sys.executable)
        rc, out, _ = self.sys.run(f"{py_bin} -c {shlex.quote(py_code)}", root=True, timeout=40)
        if rc == 0 and out:
            self.dedup_text = out.strip()

    def optimize_kernel(self, ultra_squeeze=True):
        self_pid = os.getpid()
        bloat = " ; ".join(
            f"if pidof {p} >/dev/null 2>&1; then cmd activity force-stop {p} >/dev/null 2>&1 || am force-stop {p} >/dev/null 2>&1 || true; fi"
            for p in BLOAT_PACKAGES
        )
        squeeze = (
            "for bp in $(ps -A -o PID,ARGS 2>/dev/null | grep -E 'gservices|gms|android\\.process\\.media|webview_zygote|sandboxed_process' | grep -v grep | awk '{print $1}'); do "
            "  [ -d \"/proc/$bp\" ] || continue; "
            "  echo 3 > \"/proc/$bp/clear_refs\" 2>/dev/null || true; "
            "  echo all > \"/proc/$bp/reclaim\" 2>/dev/null || echo file > \"/proc/$bp/reclaim\" 2>/dev/null || true; "
            "done; "
            if ultra_squeeze else ""
        )
        swap_v = "60" if ultra_squeeze else "35"
        cmd = (
            f"echo -400 > /proc/{self_pid}/oom_score_adj 2>/dev/null || true; "
            "echo 0 > /proc/sys/vm/page-cluster 2>/dev/null || true; "
            f"echo {swap_v} > /proc/sys/vm/swappiness 2>/dev/null || true; "
            "echo 180 > /proc/sys/vm/vfs_cache_pressure 2>/dev/null || true; "
            "echo 0 > /proc/sys/vm/watermark_boost_factor 2>/dev/null || true; "
            "settings put global window_animation_scale 0.0 2>/dev/null || true; "
            "settings put global transition_animation_scale 0.0 2>/dev/null || true; "
            "settings put global animator_duration_scale 0.0 2>/dev/null || true; "
            "settings put global activity_manager_constants max_cached_processes=3 2>/dev/null || true; "
            f"{bloat}; {squeeze}"
            "sync; echo 3 > /proc/sys/vm/drop_caches 2>/dev/null || true"
        )
        self.sys.run(cmd, root=True, timeout=14)

    def tune_pids(self, pids, thread_tune=True, ultra_squeeze=True):
        if not self.sys.has_root or not pids:
            return
        pids_str = " ".join(str(p) for p in pids if p)
        if not pids_str:
            return

        t_block = ""
        if thread_tune:
            t_block = (
                "  for td in /proc/$pid/task/*; do "
                "    [ -f \"$td/comm\" ] || continue; "
                "    tid=\"${td##*/}\"; "
                "    IFS= read -r cn < \"$td/comm\" 2>/dev/null || continue; "
                "    case \"$cn\" in "
                "      *FMOD*|*fmod*|*Audio*|*audio*|*Sound*|*sound*|*AAudio*|*OpenSL*|*Crashpad*|*Telemetry*|*Perfetto*) "
                "        chrt -i -p 0 \"$tid\" >/dev/null 2>&1 || true; "
                "        renice -n 19 -p \"$tid\" >/dev/null 2>&1 || true ;; "
                "      *RenderThread*|*hwuiTask*|*Shader*|*Vulkan*|*GLThread*|*Mali*|*mali*|*kgsl*|*GPU*|*EGL*) "
                "        renice -n 19 -p \"$tid\" >/dev/null 2>&1 || true ;; "
                "    esac; "
                "  done; "
            )

        rec = "  [ -f \"/proc/$pid/reclaim\" ] && echo file > \"/proc/$pid/reclaim\" 2>/dev/null || true; " if ultra_squeeze else ""
        cmd = (
            f"for pid in {pids_str}; do "
            "  [ -d \"/proc/$pid\" ] || continue; "
            "  echo -900 > \"/proc/$pid/oom_score_adj\" 2>/dev/null || true; "
            "  ionice -c 2 -n 6 -p \"$pid\" >/dev/null 2>&1 || true; "
            "  [ -f \"/proc/$pid/clear_refs\" ] && echo 3 > \"/proc/$pid/clear_refs\" 2>/dev/null || true; "
            f"{rec}{t_block}"
            "done"
        )
        self.sys.run(cmd, root=True, timeout=8)


class XuantamEngine:
    def __init__(self):
        self.sys = SystemHelper()
        self.cfg = self.load_config()
        self.opt = PerformanceOptimizer(self.sys, self.log)
        self.running = False
        self.instances = {}
        self.last_clean = time.time()
        self.start_time = time.time()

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
            self.cfg = cfg
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def log(self, msg, level="INFO"):
        ts = datetime.now().strftime("%H:%M:%S")
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"[{ts}] [{level}] {msg}\n")
        except Exception:
            pass

    def get_targets(self):
        all_pkgs = self.sys.detect_all_roblox_clones()
        sel = self.cfg.get("selected_packages", [])
        if sel:
            valid = [p for p in sel if p in all_pkgs]
            return valid if valid else all_pkgs
        return all_pkgs

    def optimize_machine_only(self):
        pkgs = self.get_targets()
        perf = self.cfg.get("perf", {})
        sq = bool(perf.get("ultra_ram_squeeze", True))
        self.opt.optimize_kernel(ultra_squeeze=sq)
        if perf.get("dedup_libs", True) and len(pkgs) >= 2:
            self.opt.dedup_native_libs(pkgs)
        if pkgs:
            st = self.sys.get_running_stats(pkgs)
            pids = [v["pid"] for v in st.values() if v.get("pid")]
            if pids:
                self.opt.tune_pids(pids, thread_tune=perf.get("thread_cpu_tune", True), ultra_squeeze=sq)

    def read_heartbeats(self):
        hb_map = {}
        for sd in ("/sdcard", "/storage/emulated/0"):
            if not os.path.isdir(sd):
                continue
            try:
                for entry in os.listdir(sd):
                    ws = os.path.join(sd, entry, "Workspace")
                    if not os.path.isdir(ws):
                        continue
                    for fn in os.listdir(ws):
                        if fn.startswith("xuantam_hb_") and fn.endswith(".json"):
                            with open(os.path.join(ws, fn), "r", encoding="utf-8") as f:
                                data = json.load(f)
                            uid = str(data.get("user_id", ""))
                            if uid and data.get("timestamp", 0) >= hb_map.get(uid, {}).get("timestamp", 0):
                                hb_map[uid] = data
            except Exception:
                continue
        return hb_map

    def launch_pkg(self, pkg, reason):
        info = self.instances.setdefault(pkg, {
            "user_id": "Unknown",
            "username": self.sys.format_pkg_short(pkg),
            "state": "INIT",
            "rss_mb": 0,
            "rejoin": 0,
            "last_rj": 0,
        })
        now = time.time()
        cd = int(self.cfg.get("rejoin_cooldown", 30))
        if info["last_rj"] > 0 and now - info["last_rj"] < cd:
            return False

        info["state"] = "REJOIN"
        info["last_rj"] = now
        info["rejoin"] += 1
        self.log(f"{pkg} -> Rejoin ({reason}) #{info['rejoin']}", "WARN")

        vip = self.cfg.get("vip_server_link", "").strip()
        pid = str(self.cfg.get("place_id", DEFAULT_PLACE_ID)).strip()
        url = vip if (vip.startswith("http") or vip.startswith("roblox://")) else f"roblox://placeId={pid}"

        cmd = (
            f"am force-stop {pkg} ; "
            f"rm -rf /data/data/{pkg}/cache/* /data/data/{pkg}/code_cache/* 2>/dev/null ; "
            f"sleep 1 ; "
            f"am start -a android.intent.action.VIEW -d '{url}' -p {pkg} "
            f"|| monkey -p {pkg} -c android.intent.category.LAUNCHER 1"
        )
        self.sys.run(cmd, root=True, timeout=10)

        uid, uname = self.sys.read_account_info(pkg)
        if uid:
            info["user_id"] = uid
        if uname:
            info["username"] = uname
        info["state"] = "LOADING"
        return True

    def render_dashboard(self):
        tot, used, avail, pct = self.sys.get_ram_info()
        cpu = self.sys.get_cpu_load()
        up = int(time.time() - self.start_time)
        h, m, s = up // 3600, (up % 3600) // 60, up % 60
        rt = f"{C.GRN}ROOT{C.R}" if self.sys.has_root else f"{C.RED}NO-ROOT{C.R}"

        out = [
            "\033[H\033[J",
            f"{C.CYN}{C.B}============================================{C.R}",
            f"{C.CYN}{C.B}      XUANTAM HUB REJOIN v4.0 [RUNNING]     {C.R}",
            f"{C.CYN}{C.B}============================================{C.R}",
            f" {rt} | ID:{C.YLW}{self.cfg.get('place_id')}{C.R} | Up:{h:02d}:{m:02d}:{s:02d}",
            f" RAM:{C.GRN}{used}/{tot}M ({pct}%){C.R} | Trống:{C.CYN}{avail}M{C.R} | CPU:{C.YLW}{cpu}{C.R}",
            f"{C.D}--------------------------------------------{C.R}",
            f"{C.B} {'TÀI KHOẢN':<17} {'TRẠNG THÁI':<10} {'RAM':<5} {'RJ'}{C.R}",
            f"{C.D}--------------------------------------------{C.R}",
        ]

        if not self.instances:
            out.append(f" {C.YLW}Đang quét các bản Roblox Clone...{C.R}")
        else:
            for pkg, info in self.instances.items():
                short = self.sys.format_pkg_short(pkg)
                name = f"{info['username'][:10]}({short[:5]})"
                st = info["state"]
                if st == "ONLINE":
                    st_col = f"{C.GRN}● ONLINE  {C.R}"
                elif st == "LOADING":
                    st_col = f"{C.CYN}◐ LOADING {C.R}"
                elif st == "REJOIN":
                    st_col = f"{C.YLW}↻ REJOIN  {C.R}"
                else:
                    st_col = f"{C.RED}✖ OFFLINE {C.R}"
                ram_s = f"{info['rss_mb']}M" if info["rss_mb"] > 0 else "-"
                out.append(f" {name:<17} {st_col} {ram_s:<5} {info['rejoin']}")

        out.append(f"{C.D}--------------------------------------------{C.R}")
        out.append(f" {C.D}[Ctrl + C] Tạm dừng & về Menu{C.R}")
        sys.stdout.write("\n".join(out) + "\n")
        sys.stdout.flush()

    def start_watchdog(self):
        print(f"\n{C.YLW}[*] Đang tối ưu máy & nạp Heartbeat...{C.R}")
        pkgs = self.get_targets()
        if not pkgs:
            print(f"{C.RED}[!] Không tìm thấy Roblox / Clone nào!{C.R}")
            time.sleep(2)
            return

        perf = self.cfg.get("perf", {})
        self.optimize_machine_only()
        if perf.get("deploy_autoexec_hb", True):
            self.opt.deploy_autoexec(pkgs)

        self.running = True
        self.start_time = time.time()
        for pkg in pkgs:
            uid, uname = self.sys.read_account_info(pkg)
            self.instances[pkg] = {
                "user_id": uid or "Unknown",
                "username": uname or self.sys.format_pkg_short(pkg),
                "state": "INIT",
                "rss_mb": 0,
                "rejoin": 0,
                "last_rj": 0,
            }

        try:
            while self.running:
                now = time.time()
                sq = bool(perf.get("ultra_ram_squeeze", True))
                clean_m = int(perf.get("auto_clean_ram_min", 5))
                if clean_m > 0 and (now - self.last_clean) >= clean_m * 60:
                    self.opt.optimize_kernel(ultra_squeeze=sq)
                    self.last_clean = now

                proc = self.sys.get_running_stats(pkgs)
                hb_map = self.read_heartbeats()
                hb_to = int(self.cfg.get("heartbeat_timeout", 60))
                delay = int(self.cfg.get("launch_delay", 7))
                pids = []

                for pkg in pkgs:
                    if not self.running:
                        break
                    info = self.instances[pkg]
                    if info["user_id"] == "Unknown":
                        uid, uname = self.sys.read_account_info(pkg)
                        if uid:
                            info["user_id"] = uid
                        if uname:
                            info["username"] = uname

                    pid = proc.get(pkg, {}).get("pid")
                    rss = proc.get(pkg, {}).get("rss_mb", 0)

                    if not pid:
                        info["state"] = "OFFLINE"
                        info["rss_mb"] = 0
                        if self.launch_pkg(pkg, "Crash/Tắt"):
                            self.render_dashboard()
                            time.sleep(delay)
                        continue

                    info["rss_mb"] = rss
                    pids.append(pid)
                    hb = hb_map.get(info["user_id"])
                    since = now - info["last_rj"]

                    if hb:
                        age = now - float(hb.get("timestamp", 0))
                        if hb.get("username"):
                            info["username"] = hb["username"]
                        if age <= hb_to:
                            info["state"] = "ONLINE"
                        elif since > hb_to:
                            if self.launch_pkg(pkg, f"Treo {int(age)}s"):
                                self.render_dashboard()
                                time.sleep(delay)
                    else:
                        if rss < 55 and (info["last_rj"] == 0 or since > 60):
                            if self.launch_pkg(pkg, f"Treo {rss}MB"):
                                self.render_dashboard()
                                time.sleep(delay)
                        elif info["last_rj"] == 0:
                            info["state"] = "ONLINE"
                        elif since > max(hb_to + 20, 80):
                            if self.launch_pkg(pkg, "Load lâu"):
                                self.render_dashboard()
                                time.sleep(delay)
                        else:
                            info["state"] = "LOADING"

                self.opt.tune_pids(pids, thread_tune=perf.get("thread_cpu_tune", True), ultra_squeeze=sq)
                self.render_dashboard()
                time.sleep(max(5, int(self.cfg.get("check_interval", 8))))

        except KeyboardInterrupt:
            self.running = False
            print(f"\n{C.YLW}[!] Đã tạm dừng. Về Menu...{C.R}")
            time.sleep(0.8)


def menu(eng: XuantamEngine):
    def b(flag):
        return f"{C.GRN}BẬT{C.R}" if flag else f"{C.RED}TẮT{C.R}"

    while True:
        sys.stdout.write("\033[H\033[J")
        sys.stdout.flush()
        cfg = eng.cfg
        perf = cfg.get("perf", {})
        pkgs = eng.sys.detect_all_roblox_clones()
        sel = cfg.get("selected_packages", [])
        tab_txt = f"Tất cả ({len(pkgs)})" if not sel else f"{len(sel)}/{len(pkgs)} clone"

        print(f"{C.CYN}{C.B}============================================{C.R}")
        print(f"{C.CYN}{C.B}        XUANTAM HUB REJOIN v4.0             {C.R}")
        print(f"{C.CYN}{C.B}============================================{C.R}")
        print(f" Root: {b(eng.sys.has_root)} | Clone: {C.YLW}{len(pkgs)}{C.R} | Mở: {C.GRN}{tab_txt}{C.R}")
        print(f" Game ID: {C.CYN}{cfg.get('place_id')}{C.R}")
        print(f"{C.D}--------------------------------------------{C.R}")
        print(f" {C.GRN}{C.B}[1] CHẠY AUTO-REJOIN & TỐI ƯU MÁY{C.R}")
        print(f" {C.WHT}[2] Đổi PlaceID / Link VIP{C.R}")
        print(f" {C.WHT}[3] Chọn Clone muốn mở{C.R}")
        print(f" {C.WHT}[4] Tùy chỉnh Tối ưu & Autoexecute{C.R}")
        print(f" {C.CYN}{C.B}[5] Dọn RAM & Ép Hiệu Năng Máy Ngay{C.R}")
        print(f" {C.RED}[0] Thoát{C.R}")
        print(f"{C.D}--------------------------------------------{C.R}")

        ch = input(f"{C.CYN} ➤ Chọn: {C.R}").strip()

        if ch == "1":
            eng.start_watchdog()

        elif ch == "2":
            pid = input(f"\n ➤ PlaceID mới (Enter giữ {cfg.get('place_id')}): ").strip()
            if pid.isdigit():
                cfg["place_id"] = pid
            vip = input(" ➤ Link VIP ('none' để xóa, Enter giữ): ").strip()
            if vip.lower() == "none":
                cfg["vip_server_link"] = ""
            elif vip:
                cfg["vip_server_link"] = vip
            eng.save_config(cfg)
            print(f"{C.GRN}✔ Đã lưu!{C.R}")
            time.sleep(0.8)

        elif ch == "3":
            print(f"\n{C.CYN}Danh sách Clone:{C.R}")
            if not pkgs:
                print(f"{C.RED}Không tìm thấy clone nào.{C.R}")
                time.sleep(1.5)
                continue
            for i, p in enumerate(pkgs, 1):
                _, uname = eng.sys.read_account_info(p)
                tag = f" ({uname})" if uname else f" ({eng.sys.format_pkg_short(p)})"
                print(f" [{i}] {p}{C.YLW}{tag}{C.R}")
            print(f" [0] Mở tất cả ({len(pkgs)})")
            s = input("\n ➤ Nhập số (vd: 1,2) hoặc 0: ").strip()
            if s == "0":
                cfg["selected_packages"] = []
            else:
                chosen = [pkgs[int(x.strip()) - 1] for x in s.split(",") if x.strip().isdigit() and 1 <= int(x.strip()) <= len(pkgs)]
                if chosen:
                    cfg["selected_packages"] = chosen
            eng.save_config(cfg)
            print(f"{C.GRN}✔ Đã cập nhật!{C.R}")
            time.sleep(0.8)

        elif ch == "4":
            while True:
                sys.stdout.write("\033[H\033[J")
                print(f"{C.CYN}{C.B}--- TÙY CHỈNH TỐI ƯU & AUTOEXECUTE ---{C.R}")
                print(f" [1] Siêu ép RAM nền   : [{b(perf.get('ultra_ram_squeeze'))}]")
                print(f" [2] Gộp thư viện .so  : [{b(perf.get('dedup_libs'))}]")
                print(f" [3] Ép luồng CPU      : [{b(perf.get('thread_cpu_tune'))}]")
                print(f" [4] Autoexecute HB    : [{b(perf.get('deploy_autoexec_hb'))}]")
                print(" [0] Quay lại")
                sub = input(f"\n{C.CYN} ➤ Chọn mục bật/tắt: {C.R}").strip()
                if sub == "1":
                    perf["ultra_ram_squeeze"] = not perf.get("ultra_ram_squeeze", True)
                elif sub == "2":
                    perf["dedup_libs"] = not perf.get("dedup_libs", True)
                elif sub == "3":
                    perf["thread_cpu_tune"] = not perf.get("thread_cpu_tune", True)
                elif sub == "4":
                    perf["deploy_autoexec_hb"] = not perf.get("deploy_autoexec_hb", True)
                elif sub == "0":
                    break
                cfg["perf"] = perf
                eng.save_config(cfg)

        elif ch == "5":
            _, _, before, _ = eng.sys.get_ram_info()
            print(f"\n{C.YLW}Đang dọn RAM & tối ưu CPU máy...{C.R}")
            eng.optimize_machine_only()
            _, _, after, pct = eng.sys.get_ram_info()
            diff = after - before
            sign = "+" if diff >= 0 else ""
            print(f"{C.GRN}✔ Xong! RAM trống: {after}MB ({sign}{diff}MB) | Dùng: {pct}% | Gộp: {eng.opt.dedup_text}{C.R}")
            time.sleep(1.5)

        elif ch == "0":
            break


def main():
    eng = XuantamEngine()
    if "--start" in sys.argv or "-s" in sys.argv:
        eng.start_watchdog()
    else:
        menu(eng)


if __name__ == "__main__":
    main()
