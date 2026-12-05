#!/usr/bin/env python3
# REDFINGER REJOIN - Ultra-Light Edition (Zero Bloat, Low CPU/RAM)
import json
import os
import re
import select
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

try:
    import termios
    import tty
    HAS_TTY = sys.stdin.isatty()
except Exception:
    HAS_TTY = False

# ============================================================
# MÀU SẮC & CẤU HÌNH CƠ BẢN
# ============================================================
C_CYAN   = "\033[96m"
C_GREEN  = "\033[92m"
C_YELLOW = "\033[93m"
C_RED    = "\033[91m"
C_WHITE  = "\033[97m"
C_BOLD   = "\033[1m"
C_DIM    = "\033[2m"
C_RESET  = "\033[0m"

CHROME_EPOCH_OFFSET     = 11644473600
ROBLOX_DISCONNECT_CODES = ("260", "261", "262", "264", "266", "267", "268", "272", "273", "274", "275", "277", "278", "279", "529")
CLIENT_KEYWORDS         = ("roblox", "codex", "delta", "noka", "arceus", "fluxus", "hydrogen", "vega", "trigon", "evon")
EXCLUDED_KEYWORDS       = ("vmos", "redfinger", "ugphone", "cloudphone", "termux", "repair", "parallel", "dualspace", "virtual")

ANTIAFK_LUA = r"""-- Clean Anti-AFK (No White-Screen, No GUI)
if getgenv and getgenv().__CLEAN_AFK then return end
if getgenv then getgenv().__CLEAN_AFK = true end

task.spawn(function()
    local Players = game:GetService("Players")
    local VirtualUser = game:GetService("VirtualUser")
    local RunService = game:GetService("RunService")
    pcall(function() RunService:Set3dRenderingEnabled(true) end)

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    local function disableIdled()
        if getconnections then
            pcall(function()
                for _, c in pairs(getconnections(lp.Idled)) do
                    pcall(function()
                        if c.Disable then c:Disable() elseif c.Disconnect then c:Disconnect() end
                    end)
                end
            end)
        end
    end

    disableIdled()
    lp.Idled:Connect(function()
        pcall(function()
            VirtualUser:CaptureController()
            VirtualUser:ClickButton2(Vector2.new(400, 400))
        end)
    end)

    while task.wait(120) do
        disableIdled()
        pcall(function()
            VirtualUser:CaptureController()
            VirtualUser:ClickButton2(Vector2.new(400, 400))
        end)
    end
end)
"""

def get_work_dir():
    sd = "/sdcard/Download/rf_rejoin"
    try:
        os.makedirs(sd, exist_ok=True)
        test = os.path.join(sd, ".ok")
        with open(test, "w") as f:
            f.write("1")
        os.remove(test)
        return sd
    except Exception:
        hm = os.path.expanduser("~/rf_rejoin")
        os.makedirs(hm, exist_ok=True)
        return hm

WORK_DIR     = get_work_dir()
CFG_PATH     = os.path.join(WORK_DIR, "config.json")
COOKIES_PATH = os.path.join(WORK_DIR, "cookies.txt")
SCRIPT_PATH  = os.path.join(WORK_DIR, "script.lua")

DEFAULT_CFG = {
    "game_id": "8737899170",
    "private_server": "",
    "check_interval": 15,
    "rejoin_delay": 6,
    "join_grace": 110,
    "auto_trim_sec": 600,
    "packages": [],
    "accounts": {},
}

# ============================================================
# SHELL & ROOT TỐI GIẢN
# ============================================================
def _is_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0

def _check_root():
    if _is_root():
        return True
    try:
        r = subprocess.run(["su", "-c", "id -u"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=4)
        return r.returncode == 0 and r.stdout.strip() == "0"
    except Exception:
        return False

HAS_ROOT = _check_root()
AM_BIN = "/system/bin/am" if os.path.isfile("/system/bin/am") else "am"

def _clean_env():
    env = os.environ.copy()
    env["PATH"] = "/system/bin:/system/xbin:/sbin:/vendor/bin:" + env.get("PATH", "")
    env.pop("LD_LIBRARY_PATH", None)
    return env

def run_sh(cmd, timeout=12):
    try:
        argv = ["su", "-c", cmd] if (HAS_ROOT and not _is_root()) else ["sh", "-c", cmd]
        r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=timeout, env=_clean_env())
        return r.stdout or ""
    except Exception:
        return ""

def exec_sh(cmd, timeout=12):
    try:
        argv = ["su", "-c", cmd] if (HAS_ROOT and not _is_root()) else ["sh", "-c", cmd]
        r = subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout, env=_clean_env())
        return r.returncode
    except Exception:
        return 1

# ============================================================
# QUẢN LÝ CONFIG & COOKIE
# ============================================================
def load_cfg():
    os.makedirs(WORK_DIR, exist_ok=True)
    if not os.path.isfile(COOKIES_PATH):
        with open(COOKIES_PATH, "w", encoding="utf-8") as f:
            f.write("# Dan 1 cookie Roblox moi dong\n")
    if not os.path.isfile(SCRIPT_PATH):
        with open(SCRIPT_PATH, "w", encoding="utf-8") as f:
            f.write("-- Dan script Lua cua ban vao day\n")
    raw = {}
    if os.path.isfile(CFG_PATH):
        try:
            with open(CFG_PATH, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception:
            raw = {}
    cfg = dict(DEFAULT_CFG)
    if isinstance(raw, dict):
        cfg.update(raw)
    return cfg

def save_cfg(cfg):
    tmp = CFG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    os.replace(tmp, CFG_PATH)

def normalize_cookie(raw):
    ck = (raw or "").strip().strip('"').strip("'")
    if ".ROBLOSECURITY=" in ck:
        ck = ck.split(".ROBLOSECURITY=", 1)[1].split(";", 1)[0].strip()
    idx = ck.find("_|WARNING:")
    if idx != -1:
        ck = ck[idx:]
    return ck.split(";", 1)[0].strip()

def verify_cookie(ck):
    try:
        req = urllib.request.Request(
            "https://users.roblox.com/v1/users/authenticated",
            headers={
                "Cookie": f".ROBLOSECURITY={ck}",
                "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36",
            },
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return {"uid": str(data["id"]), "name": data["name"], "cookie": ck}
    except Exception:
        pass
    return None

def inject_cookie(pkg, ck):
    if not HAS_ROOT:
        return False
    exec_sh(f"{AM_BIN} force-stop {shlex.quote(pkg)}")
    time.sleep(0.3)
    data_dir = f"/data/data/{pkg}"
    owner = run_sh(f"stat -L -c '%u:%g' {shlex.quote(data_dir)}").strip()
    if ":" not in owner:
        return False
    wv_dir = f"{data_dir}/app_webview"
    ck_dst = f"{wv_dir}/Default/Cookies"
    tmp_dir = tempfile.mkdtemp(prefix="rf_ck_")
    try:
        tmp_db = os.path.join(tmp_dir, "Cookies")
        con = sqlite3.connect(tmp_db)
        cur = con.cursor()
        cur.execute("PRAGMA journal_mode=DELETE")
        cur.execute("CREATE TABLE meta(key LONGVARCHAR NOT NULL UNIQUE PRIMARY KEY, value LONGVARCHAR)")
        cur.execute(
            "CREATE TABLE cookies(creation_utc INTEGER NOT NULL, host_key TEXT NOT NULL, top_frame_site_key TEXT NOT NULL, "
            "name TEXT NOT NULL, value TEXT NOT NULL, encrypted_value BLOB NOT NULL, path TEXT NOT NULL, expires_utc INTEGER NOT NULL, "
            "is_secure INTEGER NOT NULL, is_httponly INTEGER NOT NULL, last_access_utc INTEGER NOT NULL, has_expires INTEGER NOT NULL, "
            "is_persistent INTEGER NOT NULL, priority INTEGER NOT NULL, samesite INTEGER NOT NULL, source_scheme INTEGER NOT NULL, "
            "source_port INTEGER NOT NULL, is_same_party INTEGER NOT NULL, last_update_utc INTEGER NOT NULL)"
        )
        cur.execute("CREATE UNIQUE INDEX cookies_unique_index ON cookies(host_key, top_frame_site_key, name, path)")
        cur.executemany("INSERT INTO meta VALUES (?,?)", [("mmap_status", "-1"), ("version", "18"), ("last_compatible_version", "18")])
        now_us = int((time.time() + CHROME_EPOCH_OFFSET) * 1_000_000)
        exp_us = now_us + 365 * 86400 * 1_000_000
        cur.execute(
            "INSERT INTO cookies VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (now_us, ".roblox.com", "", ".ROBLOSECURITY", ck, b"", "/", exp_us, 1, 1, now_us, 1, 1, 1, -1, 2, 443, 0, now_us),
        )
        con.commit()
        con.close()

        exec_sh(
            f"rm -f {shlex.quote(ck_dst)}-wal {shlex.quote(ck_dst)}-shm {shlex.quote(ck_dst)}-journal "
            f"{shlex.quote(data_dir + '/files/appData/LocalStorage/appStorage.json')}; "
            f"mkdir -p {shlex.quote(wv_dir + '/Default')} && cat {shlex.quote(tmp_db)} > {shlex.quote(ck_dst)} && "
            f"chown -R {shlex.quote(owner)} {shlex.quote(wv_dir)} && chmod 770 {shlex.quote(wv_dir)} {shlex.quote(wv_dir + '/Default')} && chmod 660 {shlex.quote(ck_dst)}"
        )
        return True
    except Exception:
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

# ============================================================
# TỐI ƯU REDFINGER (DEDUP .SO + KERNEL + CLEAN AUTOEXEC)
# ============================================================
def optimize_redfinger_once(packages):
    if not HAS_ROOT:
        return
    self_pid = os.getpid()
    exec_sh(
        f"echo -500 > /proc/{self_pid}/oom_score_adj 2>/dev/null || true; "
        "echo 0 > /proc/sys/vm/page-cluster 2>/dev/null || true; "
        "echo 60 > /proc/sys/vm/swappiness 2>/dev/null || true; "
        "echo 150 > /proc/sys/vm/vfs_cache_pressure 2>/dev/null || true; "
        "settings put global window_animation_scale 0 2>/dev/null || true; "
        "settings put global transition_animation_scale 0 2>/dev/null || true; "
        "settings put global animator_duration_scale 0 2>/dev/null || true; "
        "am kill-all 2>/dev/null || true",
        timeout=8,
    )
    if len(packages) >= 2:
        py_code = (
            "import glob,os,stat,subprocess\n"
            f"PKGS={packages!r}\n"
            "g={}\n"
            "for p in PKGS:\n"
            "  for pat in [f'/data/app/{p}-*/lib/arm64/*.so', f'/data/app/~~*/{p}-*/lib/arm64/*.so']:\n"
            "    for f in glob.glob(pat):\n"
            "      if os.path.isfile(f) and not os.path.islink(f):\n"
            "        st=os.stat(f)\n"
            "        if st.st_size>=1048576:\n"
            "          g.setdefault((os.path.basename(f),st.st_size,st.st_dev,st.st_uid,st.st_gid,stat.S_IMODE(st.st_mode)),[]).append((f,st.st_ino))\n"
            "for k,it in g.items():\n"
            "  if len(it)<2: continue\n"
            "  c_f,c_i=it[0]\n"
            "  for d_f,d_i in it[1:]:\n"
            "    if d_i!=c_i:\n"
            "      t=d_f+'.tmp'\n"
            "      try:\n"
            "        subprocess.check_call(['ln',c_f,t])\n"
            "        os.replace(t,d_f)\n"
            "      except Exception:\n"
            "        if os.path.exists(t): os.remove(t)\n"
        )
        t_lib = "/data/data/com.termux/files/usr/lib"
        py_bin = f"env LD_LIBRARY_PATH={t_lib} {shlex.quote(sys.executable)}" if os.path.isdir(t_lib) else shlex.quote(sys.executable)
        exec_sh(f"{py_bin} -c {shlex.quote(py_code)} 2>/dev/null", timeout=25)

def trim_ram_safe(packages, pid_map):
    if not HAS_ROOT:
        return
    exec_sh("sync; echo 1 > /proc/sys/vm/drop_caches 2>/dev/null || true", timeout=4)
    cmds = []
    for pkg in packages:
        cmds.append(f"rm -rf /data/data/{pkg}/cache/* /data/data/{pkg}/app_webview/Default/Cache/* 2>/dev/null || true")
        for pid in pid_map.get(pkg, []):
            cmds.append(
                f"echo 100 > /proc/{pid}/oom_score_adj 2>/dev/null || true; "
                f"[ -f /proc/{pid}/reclaim ] && echo file > /proc/{pid}/reclaim 2>/dev/null || true"
            )
    if cmds:
        exec_sh("; ".join(cmds), timeout=8)

def sync_autoexec(packages):
    # Xoá sạch file màn trắng cũ & nạp Anti-AFK + script.lua của người dùng
    if HAS_ROOT:
        exec_sh(
            "find /sdcard /data/media/0 /data/data -maxdepth 6 "
            "\\( -name 'xuantam_headless_ram.lua' -o -name 'ClientAppSettings.json' \\) -exec rm -f {} + 2>/dev/null || true",
            timeout=8,
        )
    user_lua = ""
    if os.path.isfile(SCRIPT_PATH):
        with open(SCRIPT_PATH, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read().strip()
            if txt and not txt.startswith("-- Dan script Lua"):
                user_lua = txt + "\n"

    dirs = ["/sdcard/Delta/Autoexecute", "/sdcard/Codex/Autoexecute", "/sdcard/Noka/Autoexecute", "/sdcard/Arceus X/Autoexecute"]
    for pkg in packages:
        for base in (f"/sdcard/Android/data/{pkg}/files", f"/data/data/{pkg}/files"):
            for sub in ("Autoexecute", "Delta/Autoexecute", "Codex/Autoexecute", "Noka/Autoexecute", "gloop/external/Autoexecute"):
                dirs.append(f"{base}/{sub}")

    tmp_dir = tempfile.mkdtemp(prefix="rf_ae_")
    try:
        afk_tmp = os.path.join(tmp_dir, "rf_antiafk.lua")
        usr_tmp = os.path.join(tmp_dir, "rf_user.lua")
        with open(afk_tmp, "w", encoding="utf-8") as f:
            f.write(ANTIAFK_LUA)
        if user_lua:
            with open(usr_tmp, "w", encoding="utf-8") as f:
                f.write(user_lua)

        for d in dirs:
            if os.path.isdir(d) or d in ("/sdcard/Delta/Autoexecute", "/sdcard/Noka/Autoexecute"):
                cp_usr = f"&& cat {shlex.quote(usr_tmp)} > {shlex.quote(d + '/rf_user.lua')}" if user_lua else f"&& rm -f {shlex.quote(d + '/rf_user.lua')}"
                exec_sh(f"mkdir -p {shlex.quote(d)} && cat {shlex.quote(afk_tmp)} > {shlex.quote(d + '/rf_antiafk.lua')} {cp_usr} 2>/dev/null || true")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

# ============================================================
# QUÉT GÓI, PID, UDP & PRESENCE SIÊU NHẸ (ZERO SUBPROCESS)
# ============================================================
def scan_roblox_packages():
    found = set()
    for line in run_sh('cmd package query-activities -a android.intent.action.VIEW -d "roblox://"').splitlines():
        line = line.strip()
        if line.startswith("packageName="):
            pkg = line.split("=", 1)[1].strip()
            if pkg and not any(k in pkg.lower() for k in EXCLUDED_KEYWORDS):
                found.add(pkg)
    for line in run_sh("pm list packages -3").splitlines():
        pkg = line.replace("package:", "").strip()
        low = pkg.lower()
        if pkg and not any(k in low for k in EXCLUDED_KEYWORDS) and any(k in low for k in CLIENT_KEYWORDS):
            found.add(pkg)
    return sorted(found, key=lambda s: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)])

def read_pkg_user(pkg):
    if not HAS_ROOT:
        return "", ""
    base = f"/data/data/{pkg}"
    raw = run_sh(f"cat {shlex.quote(base + '/files/appData/LocalStorage/appStorage.json')} 2>/dev/null", timeout=2)
    if raw:
        try:
            d = json.loads(raw)
            uid = str(d.get("UserId") or "")
            uname = str(d.get("Username") or "")
            if uid.isdigit() and int(uid) > 0:
                return uid, uname
        except Exception:
            pass
    xml = run_sh(f"grep -E 'name=\"(userid_long|username)\"' {shlex.quote(base + '/shared_prefs/prefs.xml')} 2>/dev/null", timeout=2)
    um = re.search(r'name="userid_long"[^>]*?(?:value="(\d+)"|>(\d+)<)', xml)
    nm = re.search(r'name="username"[^>]*>([^<]+)<', xml)
    return (um.group(1) or um.group(2) if um else ""), (nm.group(1).strip() if nm else "")

def get_running_pids(packages):
    pkg_set = set(packages)
    pid_map = {p: [] for p in packages}
    # Đọc trực tiếp /proc không tốn CPU
    try:
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            try:
                with open(f"/proc/{entry}/cmdline", "rb") as f:
                    cmd = f.read().split(b"\x00", 1)[0].decode("utf-8", "ignore")
                if cmd in pkg_set:
                    pid_map[cmd].append(entry)
            except Exception:
                continue
    except Exception:
        pass
    if any(pid_map.values()):
        return pid_map
    # Dự phòng nếu kernel bật hidepid
    out = run_sh("ps -A -o PID,ARGS", timeout=3)
    for ln in out.splitlines()[1:]:
        parts = ln.split(None, 1)
        if len(parts) == 2 and parts[0].isdigit():
            name = parts[1].split()[0]
            if name in pkg_set:
                pid_map[name].append(parts[0])
    return pid_map

def has_game_udp(pids):
    for pid in pids:
        for netf in (f"/proc/{pid}/net/udp", f"/proc/{pid}/net/udp6"):
            try:
                with open(netf, "r") as f:
                    for ln in f.readlines()[1:]:
                        cols = ln.split()
                        if len(cols) >= 3 and not cols[2].endswith(":0000") and not cols[2].startswith("00000000:"):
                            return True
            except Exception:
                continue
    return False

def get_disconnect_errors(pid_map):
    all_pids = [p for plist in pid_map.values() for p in plist]
    if not all_pids:
        return {}
    pid_to_pkg = {p: pkg for pkg, plist in pid_map.items() for p in plist}
    pat_pid = "|".join(all_pids)
    pat_code = "|".join(ROBLOX_DISCONNECT_CODES)
    logs = run_sh(f"logcat -d -v threadtime -t 100 2>/dev/null | grep -E ' +({pat_pid}) ' || true", timeout=3)
    errs = {}
    for ln in reversed(logs.splitlines()):
        m = re.match(r"^\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d{3}\s+(\d+)\s", ln)
        if not m:
            continue
        pkg = pid_to_pkg.get(m.group(1))
        if not pkg or pkg in errs:
            continue
        low = ln.lower()
        if "idled for 20 minutes" in low:
            errs[pkg] = "278"
        elif "same account launched" in low:
            errs[pkg] = "273"
        else:
            mc = re.search(rf"(?:error\s*code|disconnect|kicked)[^\n]{{0,40}}\b({pat_code})\b", low)
            if mc:
                errs[pkg] = mc.group(1)
    return errs

_PREV_CPU = None
def get_cpu_ram():
    global _PREV_CPU
    cpu = 0.0
    try:
        with open("/proc/stat", "r") as f:
            p = f.readline().split()
        vals = [int(x) for x in p[1:8]]
        idle = vals[3] + vals[4]
        tot = sum(vals)
        if _PREV_CPU and tot > _PREV_CPU[0]:
            cpu = round(max(0.0, min(100.0, (1.0 - (idle - _PREV_CPU[1]) / (tot - _PREV_CPU[0])) * 100.0)), 1)
        _PREV_CPU = (tot, idle)
    except Exception:
        pass

    used_gb, tot_gb = 0.0, 0.0
    try:
        mi = {}
        with open("/proc/meminfo", "r") as f:
            for ln in f:
                ps = ln.split()
                if len(ps) >= 2 and ps[1].isdigit():
                    mi[ps[0].rstrip(":")] = int(ps[1])
        tot_kb = mi.get("MemTotal", 0)
        avail_kb = mi.get("MemAvailable", mi.get("MemFree", 0) + mi.get("Cached", 0))
        tot_gb = round(tot_kb / 1048576.0, 2)
        used_gb = round(max(0, tot_kb - avail_kb) / 1048576.0, 2)
    except Exception:
        pass
    return cpu, used_gb, tot_gb

def mask_username(name):
    if not name:
        return "******..."
    if len(name) <= 3:
        return "*" * len(name)
    return "******" + name[-3:]

def fmt_uptime(sec):
    s = int(max(0, sec))
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m}m {s}s"

def build_uri(game_id, vip):
    vip = (vip or "").strip()
    gid = str(game_id or "").strip()
    if vip:
        if vip.startswith(("roblox://", "https://", "http://")):
            if "http" in vip and "/games/" in vip:
                parsed = urllib.parse.urlparse(vip)
                qs = urllib.parse.parse_qs(parsed.query)
                code = (qs.get("privateServerLinkCode") or qs.get("linkCode") or [""])[0]
                mg = re.search(r"/games/(\d+)", parsed.path)
                rg = mg.group(1) if mg else gid
                if rg and code:
                    return f"roblox://placeId={rg}&linkCode={urllib.parse.quote(code)}"
            return vip
        if gid:
            return f"roblox://placeId={gid}&linkCode={urllib.parse.quote(vip)}"
    return f"roblox://placeId={gid}"

# ============================================================
# GIAO DIỆN GIỐNG HỆT ẢNH & VÒNG LẶP CHÍNH
# ============================================================
def read_key(timeout):
    if not HAS_TTY:
        time.sleep(timeout)
        return ""
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        r, _, _ = select.select([sys.stdin], [], [], timeout)
        return sys.stdin.read(1) if r else ""
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)

def draw_ui(cfg, rows, start_ts, running, note):
    cpu, used_gb, tot_gb = get_cpu_ram()
    up_str = fmt_uptime(time.time() - start_ts)
    inst_cnt = len(rows)

    out = ["\033[H"]
    out.append(f"{C_WHITE}{C_BOLD}┌────────────────────────────────────────────────────────────────────────────┐{C_RESET}")
    out.append(f"{C_WHITE}{C_BOLD}│  ____                        ____       _       _                          │{C_RESET}")
    out.append(f"{C_WHITE}{C_BOLD}│ |  _ \\  __ ___      ___ __  |  _ \\ ___ (_) ___ (_)_ __                     │{C_RESET}")
    out.append(f"{C_WHITE}{C_BOLD}│ | | | |/ _` \\ \\ /\\ / / '_ \\ | |_) / _ \\| |/ _ \\| | '_ \\                    │{C_RESET}")
    out.append(f"{C_WHITE}{C_BOLD}│ | |_| | (_| |\\ V  V /| | | ||  _ <  __/| | (_) | | | | |                   │{C_RESET}")
    out.append(f"{C_WHITE}{C_BOLD}│ |____/ \\__,_| \\_/\\_/ |_| |_||_| \\_\\___|/ |\\___/|_|_| |_|                   │{C_RESET}")
    out.append(f"{C_WHITE}{C_BOLD}│                                      |__/   {C_DIM}Redfinger Ultra-Light{C_RESET}{C_WHITE}{C_BOLD}          │{C_RESET}")
    out.append(f"{C_WHITE}{C_BOLD}└────────────────────────────────────────────────────────────────────────────┘{C_RESET}")

    state_tag = f"{C_GREEN}RUN{C_RESET}" if running else f"{C_YELLOW}PAUSE{C_RESET}"
    out.append(
        f" 🖥  CPU: {C_CYAN}{cpu:.1f}%{C_RESET} | "
        f"🧠 RAM: {C_YELLOW}{used_gb:.2f}GB/{tot_gb:.2f}GB{C_RESET} | "
        f"🔥 Instances: {C_GREEN}{inst_cnt}{C_RESET} | "
        f"⏱ Uptime: {C_WHITE}{up_str}{C_RESET} [{state_tag}]"
    )

    sep = "+-----------------------+-------------+------------+----------------------+-------------+-------+"
    out.append(sep)
    out.append("| Package               | User        | Status     | Info                 | Time        | Delay |")
    out.append(sep)

    if not rows:
        out.append("| Chua tim thay package Roblox nao. Nhan [2] de quet Clone & nap Cookie!                        |")
    else:
        for r in rows:
            pkg_col = r["pkg"][:21].ljust(21)
            usr_col = r["user"][:11].ljust(11)
            if r["online"]:
                st_col = f"{C_GREEN}Online ✅ {C_RESET}"
            elif r["joining"]:
                st_col = f"{C_YELLOW}Joining ⏳{C_RESET}"
            else:
                st_col = f"{C_RED}Offline ❌{C_RESET}"
            inf_col = r["info"][:20].ljust(20)
            tim_col = r["time"][:11].ljust(11)
            dly_col = f"{r['delay']}s".ljust(5)
            out.append(f"| {pkg_col} | {usr_col} | {st_col} | {inf_col} | {tim_col} | {dly_col} |")

    out.append(sep)
    out.append(f" {C_DIM}PlaceID: {cfg.get('game_id')} | VIP: {'Co' if cfg.get('private_server') else 'Khong'} | {note}{C_RESET}")
    out.append(f" {C_GREEN}[1]{C_RESET} Chay/Dung  {C_GREEN}[2]{C_RESET} Quet & Cookie  {C_GREEN}[3]{C_RESET} Doi Game/VIP  {C_GREEN}[4]{C_RESET} Don RAM  {C_RED}[5]{C_RESET} Tat All  {C_RED}[0]{C_RESET} Thoat\033[J")
    sys.stdout.write("\n".join(out) + "\n")
    sys.stdout.flush()

def main():
    cfg = load_cfg()
    if not cfg.get("packages"):
        cfg["packages"] = scan_roblox_packages()
        save_cfg(cfg)

    sync_autoexec(cfg["packages"])
    optimize_redfinger_once(cfg["packages"])

    start_ts = time.time()
    last_trim_ts = time.time()
    launch_ts = {}
    running = True
    note = "San sang"

    while True:
        pkgs = cfg.get("packages") or []
        accounts = cfg.get("accounts") or {}
        pid_map = get_running_pids(pkgs)
        errs = get_disconnect_errors(pid_map)
        now = time.time()
        now_clock = time.strftime("%I:%M:%S %p")
        r_delay = int(cfg.get("rejoin_delay", 6))
        grace = int(cfg.get("join_grace", 110))

        rows = []
        launched_this_tick = False

        for pkg in pkgs:
            pids = pid_map.get(pkg, [])
            acc = accounts.get(pkg, {})
            if not acc.get("name"):
                uid, uname = read_pkg_user(pkg)
                if uid or uname:
                    acc = {"uid": uid, "name": uname}
                    accounts[pkg] = acc
                    cfg["accounts"] = accounts
                    save_cfg(cfg)

            user_masked = mask_username(acc.get("name", ""))
            err_code = errs.get(pkg, "")
            in_grace = (now - launch_ts.get(pkg, 0)) < grace
            udp_ok = has_game_udp(pids) if pids else False

            if not pids:
                online, joining = False, False
                info_txt = "Tab dang tat"
            elif err_code:
                online, joining = False, False
                info_txt = f"Loi {err_code} - Rejoin"
            elif udp_ok:
                online, joining = True, False
                info_txt = "Dang o dung game 🎮"
            elif in_grace:
                online, joining = False, True
                info_txt = "Dang vao game..."
            else:
                # Tab van dang mo & khong co ma loi -> giu nguyen, khong rejoin oan
                online, joining = True, False
                info_txt = "Dang treo game 🎮"

            rows.append({
                "pkg": pkg,
                "user": user_masked,
                "online": online,
                "joining": joining,
                "info": info_txt,
                "time": now_clock,
                "delay": r_delay,
            })

            if running and not launched_this_tick:
                need_rejoin = (not pids) or (bool(err_code) and not in_grace)
                if need_rejoin:
                    if pids:
                        exec_sh(f"{AM_BIN} force-stop {shlex.quote(pkg)}")
                        time.sleep(r_delay)
                    exec_sh("logcat -c 2>/dev/null || true", timeout=2)
                    uri = build_uri(cfg.get("game_id"), cfg.get("private_server"))
                    exec_sh(f"{AM_BIN} start -a android.intent.action.VIEW -d {shlex.quote(uri)} -p {shlex.quote(pkg)}")
                    launch_ts[pkg] = time.time()
                    launched_this_tick = True
                    note = f"Da mo lai {pkg}"

        # Dinh ky don RAM an toan moi 10 phut
        trim_int = int(cfg.get("auto_trim_sec", 600))
        if trim_int > 0 and (now - last_trim_ts) >= trim_int:
            trim_ram_safe(pkgs, pid_map)
            last_trim_ts = now
            note = "Da don RAM dinh ky"

        draw_ui(cfg, rows, start_ts, running, note)

        key = read_key(float(cfg.get("check_interval", 15)))
        if key == "0":
            break
        elif key == "1":
            running = not running
            note = "Da bat Auto Rejoin" if running else "Da tam dung Rejoin"
        elif key == "2":
            note = "Dang quet clone & cookie..."
            draw_ui(cfg, rows, start_ts, running, note)
            pkgs = scan_roblox_packages()
            cfg["packages"] = pkgs
            if os.path.isfile(COOKIES_PATH):
                with open(COOKIES_PATH, "r", encoding="utf-8", errors="ignore") as f:
                    cks = [normalize_cookie(l) for l in f if l.strip() and not l.startswith("#")]
                cks = [c for c in cks if len(c) > 50]
                for idx, pkg in enumerate(pkgs):
                    if idx < len(cks):
                        v = verify_cookie(cks[idx])
                        if v and inject_cookie(pkg, v["cookie"]):
                            cfg.setdefault("accounts", {})[pkg] = {"uid": v["uid"], "name": v["name"]}
            save_cfg(cfg)
            sync_autoexec(pkgs)
            optimize_redfinger_once(pkgs)
            note = f"Dong bo xong {len(pkgs)} clone"
        elif key == "3":
            sys.stdout.write(f"\n{C_CYAN}>> Nhap Place ID moi (Enter giu nguyen {cfg.get('game_id')}): {C_RESET}")
            sys.stdout.flush()
            gid = input().strip()
            sys.stdout.write(f"{C_CYAN}>> Nhap Link VIP ('none' de xoa, Enter giu nguyen): {C_RESET}")
            sys.stdout.flush()
            vip = input().strip()
            if gid:
                cfg["game_id"] = gid
            if vip.lower() == "none":
                cfg["private_server"] = ""
            elif vip:
                cfg["private_server"] = vip
            save_cfg(cfg)
            note = "Da cap nhat Game ID / VIP"
        elif key == "4":
            trim_ram_safe(pkgs, pid_map)
            last_trim_ts = time.time()
            note = "Da ep don RAM sach"
        elif key == "5":
            running = False
            for pkg in pkgs:
                exec_sh(f"{AM_BIN} force-stop {shlex.quote(pkg)}")
            note = "Da tat toan bo tab Roblox"

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
