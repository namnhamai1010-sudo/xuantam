#!/usr/bin/env python3
# XUANTAM REJON v3.3 - Fast Autoexec + Real Tab RAM/CPU Trim + Visible Farm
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

def build_ultra_lua(fps_cap=8):
    return f"""-- XUANTAM REJON v3.3: Fast Executor Init -> Delayed 8FPS & Effect Strip (No Backdrop)
if getgenv and getgenv().__XT_ULTRA_VER == 33 then return end
if getgenv then getgenv().__XT_ULTRA_VER = 33 end

task.spawn(function()
    local FPS_TARGET = {int(fps_cap)}
    local Players = game:GetService("Players")
    local RunService = game:GetService("RunService")
    local Lighting = game:GetService("Lighting")
    local CoreGui = game:GetService("CoreGui")
    local VirtualUser = game:GetService("VirtualUser")

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    -- 1. Xoa sach lop nen & nhan cu, giu nguyen man hinh 3D de xem farm
    local function cleanOldOverlays()
        pcall(function() RunService:Set3dRenderingEnabled(true) end)
        local roots = {{CoreGui}}
        if gethui then
            pcall(function() table.insert(roots, gethui()) end)
        end
        for _, r in ipairs(roots) do
            pcall(function()
                for _, name in ipairs({{"XT_BlackBackdrop", "RF_BlackBackdrop", "XuantamTabLabel"}}) do
                    local old = r:FindFirstChild(name)
                    if old then old:Destroy() end
                end
            end)
        end
    end
    cleanOldOverlays()

    -- 2. Anti-AFK ngam
    local function unhookIdled()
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

    local function keepAlivePulse()
        unhookIdled()
        pcall(function()
            VirtualUser:CaptureController()
            VirtualUser:ClickButton2(Vector2.new(400, 400))
        end)
    end

    keepAlivePulse()
    lp.Idled:Connect(function()
        keepAlivePulse()
    end)

    -- 3. CHO 30 GIAY DE NOKA & SCRIPT FARM LOAD XONG 100% MOI HA FPS (Tranh nghen Autoexec)
    if not game:IsLoaded() then game.Loaded:Wait() end
    task.wait(30)

    if setfpscap then pcall(setfpscap, FPS_TARGET) end
    pcall(function()
        UserSettings():GetService("UserGameSettings").MasterVolume = 0
        settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
        Lighting.GlobalShadows = false
        Lighting.FogEnd = 9e9
        for _, v in ipairs(Lighting:GetChildren()) do
            if v:IsA("PostEffect") or v:IsA("Atmosphere") or v:IsA("Sky") or v:IsA("Clouds") then
                pcall(function() v.Enabled = false end)
            end
        end
    end)

    -- 4. Tat hat hieu ung trung/pet & bong do de giam tai CPU ve 3D (van nhin ro map & nhan vat)
    local function lightenObj(obj)
        if obj:IsA("BasePart") then
            obj.CastShadow = false
            obj.Reflectance = 0
        elseif obj:IsA("ParticleEmitter") or obj:IsA("Trail") or obj:IsA("Beam") or obj:IsA("Fire") or obj:IsA("Smoke") or obj:IsA("Sparkles") or obj:IsA("Highlight") then
            obj.Enabled = false
        elseif obj:IsA("Sound") then
            obj.Volume = 0
        end
    end
    for _, d in ipairs(workspace:GetDescendants()) do
        pcall(lightenObj, d)
    end
    workspace.DescendantAdded:Connect(function(d)
        pcall(lightenObj, d)
    end)

    while task.wait(45) do
        if setfpscap then pcall(setfpscap, FPS_TARGET) end
        cleanOldOverlays()
        keepAlivePulse()
    end
end)
"""

def get_work_dir():
    sd = "/sdcard/Download/xuantam_rejon"
    try:
        os.makedirs(sd, exist_ok=True)
        test = os.path.join(sd, ".ok")
        with open(test, "w") as f:
            f.write("1")
        os.remove(test)
        return sd
    except Exception:
        hm = os.path.expanduser("~/xuantam_rejon")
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
    "join_grace": 120,
    "stagger_sec": 25,
    "auto_trim_sec": 120,
    "fps_cap": 8,
    "v33_migrated": True,
    "packages": [],
    "accounts": {},
}

# ============================================================
# SHELL & ROOT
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
# CONFIG & COOKIE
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
        if not raw.get("v33_migrated"):
            cfg["fps_cap"] = 8
            cfg["stagger_sec"] = 25
            cfg["v33_migrated"] = True
            save_cfg(cfg)
    cfg["auto_trim_sec"] = max(30, int(cfg.get("auto_trim_sec", 120) or 120))
    cfg["fps_cap"] = max(5, min(60, int(cfg.get("fps_cap", 8) or 8)))
    cfg["stagger_sec"] = max(15, int(cfg.get("stagger_sec", 25) or 25))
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
    tmp_dir = tempfile.mkdtemp(prefix="xt_ck_")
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
# TỐI ƯU CẤP HỆ THỐNG + ÉP XẢ HEAP THẬT CỦA TỪNG TAB ROBLOX
# ============================================================
def optimize_redfinger_boot(packages):
    if not HAS_ROOT:
        return
    self_pid = os.getpid()
    exec_sh(
        f"echo -800 > /proc/{self_pid}/oom_score_adj 2>/dev/null || true; "
        "echo 0 > /proc/sys/vm/page-cluster 2>/dev/null || true; "
        "echo 100 > /proc/sys/vm/swappiness 2>/dev/null || true; "
        "echo 200 > /proc/sys/vm/vfs_cache_pressure 2>/dev/null || true; "
        "for d in logd statsd traced tombstoned mdnsd; do p=$(pidof $d 2>/dev/null); [ -n \"$p\" ] && renice -n 19 -p $p >/dev/null 2>&1; done; "
        "settings put global window_animation_scale 0 2>/dev/null || true; "
        "settings put global transition_animation_scale 0 2>/dev/null || true; "
        "settings put global animator_duration_scale 0 2>/dev/null || true; "
        "am kill-all 2>/dev/null || true",
        timeout=10,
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

def sweep_ram_and_cpu_120s(packages, pid_map):
    if not HAS_ROOT:
        return
    all_pids = [p for plist in pid_map.values() for p in plist if str(p).isdigit()]
    pids_str = " ".join(all_pids)
    trim_cmds = []
    cache_rm = []
    for pkg in packages:
        trim_cmds.append(f"{AM_BIN} send-trim-memory {shlex.quote(pkg)} RUNNING_LOW 2>/dev/null || true")
        trim_cmds.append(f"pkill -9 -f {shlex.quote(pkg + ':crashpad')} 2>/dev/null || true")
        cache_rm.append(f"/data/data/{pkg}/cache/* /data/data/{pkg}/app_webview/Default/Cache/* /data/data/{pkg}/files/Roblox/logs/*")

    cmd = (
        f"{'; '.join(trim_cmds)}; "
        "sync; echo 1 > /proc/sys/vm/drop_caches 2>/dev/null || true; "
        f"rm -rf {' '.join(cache_rm)} 2>/dev/null || true; "
        "am kill-all 2>/dev/null || true; "
        f"for p in {pids_str}; do "
        "  [ -d \"/proc/$p\" ] || continue; "
        "  echo 50 > \"/proc/$p/oom_score_adj\" 2>/dev/null || true; "
        "  ionice -c 3 -p \"$p\" >/dev/null 2>&1 || true; "
        "  [ -f \"/proc/$p/reclaim\" ] && echo all > \"/proc/$p/reclaim\" 2>/dev/null || true; "
        "  for td in /proc/$p/task/*; do "
        "    [ -f \"$td/comm\" ] || continue; "
        "    tid=\"${td##*/}\"; "
        "    IFS= read -r cn < \"$td/comm\" 2>/dev/null || continue; "
        "    case \"$cn\" in "
        "      *FMOD*|*Audio*|*AAudio*|*OpenSL*|*Sound*|*Crashpad*|*Perfetto*|*Telemetry*|*Chrome_Child*) "
        "        chrt -i -p 0 \"$tid\" >/dev/null 2>&1 || true; "
        "        renice -n 19 -p \"$tid\" >/dev/null 2>&1 || true ;; "
        "    esac; "
        "  done; "
        "done"
    )
    exec_sh(cmd, timeout=12)

def sync_autoexec(packages, fps_cap=8):
    if HAS_ROOT:
        # Xoa sach toan bo file cu de tranh xung dot / nhan [XT] sot lai
        exec_sh(
            "find /sdcard /data/media/0 /data/data -maxdepth 6 "
            "\\( -name 'xuantam_*.lua' -o -name 'ClientAppSettings.json' -o -name 'rf_antiafk.lua' -o -name 'rf_optimize.lua' \\) -exec rm -f {} + 2>/dev/null || true",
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

    tmp_dir = tempfile.mkdtemp(prefix="xt_ae_")
    try:
        opt_tmp = os.path.join(tmp_dir, "xt_ultra_opt.lua")
        usr_tmp = os.path.join(tmp_dir, "xt_user.lua")
        with open(opt_tmp, "w", encoding="utf-8") as f:
            f.write(build_ultra_lua(fps_cap=fps_cap))
        if user_lua:
            with open(usr_tmp, "w", encoding="utf-8") as f:
                f.write(user_lua)

        for d in dirs:
            if os.path.isdir(d) or d in ("/sdcard/Delta/Autoexecute", "/sdcard/Noka/Autoexecute"):
                cp_usr = f"&& cat {shlex.quote(usr_tmp)} > {shlex.quote(d + '/xt_user.lua')}" if user_lua else f"&& rm -f {shlex.quote(d + '/xt_user.lua')}"
                exec_sh(f"mkdir -p {shlex.quote(d)} && cat {shlex.quote(opt_tmp)} > {shlex.quote(d + '/xt_ultra_opt.lua')} {cp_usr} 2>/dev/null || true")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

# ============================================================
# QUÉT GÓI, PID, UDP & ĐO CPU/RAM THỰC TẾ CỦA 4 TAB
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
    out = run_sh("ps -A -o PID,ARGS", timeout=3)
    for ln in out.splitlines()[1:]:
        parts = ln.split(None, 1)
        if len(parts) == 2 and parts[0].isdigit():
            name = parts[1].split()[0]
            if name in pkg_set:
                pid_map[name].append(parts[0])
    return pid_map

def get_tabs_rss_gb(pid_map):
    total_pages = 0
    for plist in pid_map.values():
        for pid in plist:
            try:
                with open(f"/proc/{pid}/statm", "r") as f:
                    parts = f.read().split()
                if len(parts) >= 3:
                    rp, sp = int(parts[1]), int(parts[2])
                    total_pages += max(rp // 2, rp - (sp // 2))
            except Exception:
                continue
    return round((total_pages * 4) / 1048576.0, 2)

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
# GIAO DIỆN XUANTAM REJON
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

def draw_ui(cfg, rows, start_ts, running, note, next_sweep_sec, tab_ram_gb=0.0):
    cols = shutil.get_terminal_size((50, 24)).columns
    cpu, used_gb, tot_gb = get_cpu_ram()
    up_str = fmt_uptime(time.time() - start_ts)
    inst_cnt = len(rows)
    state_tag = f"{C_GREEN}RUN{C_RESET}" if running else f"{C_YELLOW}PAUSE{C_RESET}"
    fps_tag = f"{cfg.get('fps_cap', 8)}fps"

    out = ["\033[H"]
    if cols < 76:
        w = max(40, cols - 2)
        bar = "─" * w
        out.append(f"{C_CYAN}{C_BOLD}┌{bar}┐{C_RESET}")
        out.append(f"{C_CYAN}{C_BOLD}│ ⚡ XUANTAM REJON ({fps_tag} • TabRAM:{tab_ram_gb:.2f}G)".ljust(w + 1) + f"│{C_RESET}")
        out.append(f"{C_CYAN}{C_BOLD}└{bar}┘{C_RESET}")
        out.append(f" CPU:{C_CYAN}{cpu:.1f}%{C_RESET} │ RAM:{C_YELLOW}{used_gb:.2f}/{tot_gb:.1f}G{C_RESET} │ Quet:{C_GREEN}{next_sweep_sec}s{C_RESET}")
        out.append(f" Tab:{C_GREEN}{inst_cnt}{C_RESET} │ Up:{up_str} [{state_tag}]")
        sep = "+---------------+---------+--------+-----------+"
        out.append(sep)
        out.append("| Package       | User    | Status | Info      |")
        out.append(sep)
        if not rows:
            out.append("| Dang auto [2+7] khoi dong cac tab...          |")
        else:
            for r in rows:
                short_p = r["pkg"].replace("com.roblox.", "rblx.")[:13].ljust(13)
                usr = r["user"][:7].ljust(7)
                st = f"{C_GREEN}On ✅ {C_RESET}" if r["online"] else (f"{C_YELLOW}Join⏳{C_RESET}" if r["joining"] else f"{C_RED}Off ❌{C_RESET}")
                inf = r["short_info"][:9].ljust(9)
                out.append(f"| {short_p} | {usr} | {st} | {inf} |")
        out.append(sep)
        out.append(f" {C_DIM}{note[:w]}{C_RESET}")
        out.append(f" {C_GREEN}[1]{C_RESET}Run {C_GREEN}[2]{C_RESET}Quet {C_GREEN}[3]{C_RESET}Game {C_GREEN}[4]{C_RESET}Don {C_GREEN}[7]{C_RESET}ReAll {C_RED}[0]{C_RESET}Out\033[J")
    else:
        out.append(f"{C_CYAN}{C_BOLD}┌────────────────────────────────────────────────────────────────────────────┐{C_RESET}")
        out.append(f"{C_CYAN}{C_BOLD}│  __  ___   _  _   _  _   _ _____ _   __  __   ____  _____     _  ___  _   _ │{C_RESET}")
        out.append(f"{C_CYAN}{C_BOLD}│  \\ \\/ / | | |/ \\ | \\| | |_   _/_\\ | |  \\/  | |  _ \\| ____|   | |/ _ \\| \\ | |│{C_RESET}")
        out.append(f"{C_CYAN}{C_BOLD}│   >  <| |_| / _ \\| .` |   | |/ _ \\| | |\\/| | | |_) |  _|  _  | | | | |  \\| |│{C_RESET}")
        out.append(f"{C_CYAN}{C_BOLD}│  /_/\\_\\\\___/_/ \\_\\_|\\_|   |_/_/ \\_\\_|_|  |_| |  _ <| |___| |_| | |_| | |\\  |│{C_RESET}")
        out.append(f"{C_CYAN}{C_BOLD}│                                              |_| \\_\\_____|\\___/ \\___/|_| \\_|│{C_RESET}")
        out.append(f"{C_CYAN}{C_BOLD}│  {C_WHITE}Auto [2+7] Khoi Dong • Xem Farm ({fps_tag} sau 30s • Quet 120s){C_CYAN}             │{C_RESET}")
        out.append(f"{C_CYAN}{C_BOLD}└────────────────────────────────────────────────────────────────────────────┘{C_RESET}")
        out.append(
            f" 🖥 CPU:{C_CYAN}{cpu:.1f}%{C_RESET} │ "
            f"🧠 SysRAM:{C_YELLOW}{used_gb:.2f}/{tot_gb:.1f}G{C_RESET} │ "
            f"🎮 TabRAM:{C_GREEN}{tab_ram_gb:.2f}G{C_RESET} │ "
            f"🧹 {C_GREEN}{next_sweep_sec}s{C_RESET} │ "
            f"{up_str} [{state_tag}]"
        )
        sep = "+-----------------------+-------------+------------+----------------------+-------------+-------+"
        out.append(sep)
        out.append("| Package               | User        | Status     | Info                 | Time        | Delay |")
        out.append(sep)
        if not rows:
            out.append("| Dang tu dong quet Clone & mo lai toan bo tab...                                           |")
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
        out.append(f" {C_GREEN}[1]{C_RESET} Chay/Dung  {C_GREEN}[2]{C_RESET} Quet & Nap  {C_GREEN}[3]{C_RESET} Game/VIP  {C_GREEN}[4]{C_RESET} Don Ngay  {C_GREEN}[7]{C_RESET} Mo Lai All  {C_RED}[5]{C_RESET} Tat All  {C_RED}[0]{C_RESET} Thoat\033[J")

    sys.stdout.write("\n".join(out) + "\n")
    sys.stdout.flush()

def run_scan_and_sync(cfg):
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
    sync_autoexec(pkgs, cfg.get("fps_cap", 8))
    optimize_redfinger_boot(pkgs)
    return pkgs

def relaunch_all_tabs(cfg, pkgs, start_ts, running, launch_ts, next_sweep_sec):
    sync_autoexec(pkgs, cfg.get("fps_cap", 8))
    uri = build_uri(cfg.get("game_id"), cfg.get("private_server"))
    r_delay = int(cfg.get("rejoin_delay", 6))
    stagger = int(cfg.get("stagger_sec", 25))
    for idx, pkg in enumerate(pkgs, 1):
        now_clock = time.strftime("%I:%M:%S %p")
        preview_rows = [
            {
                "pkg": p,
                "user": mask_username((cfg.get("accounts") or {}).get(p, {}).get("name", "")),
                "online": i < idx,
                "joining": i == idx,
                "info": "Da mo lai" if i < idx else ("Dang mo & load..." if i == idx else "Cho den luot..."),
                "short_info": "Done" if i < idx else ("Opening" if i == idx else "Wait"),
                "time": now_clock,
                "delay": r_delay,
            }
            for i, p in enumerate(pkgs, 1)
        ]
        draw_ui(cfg, preview_rows, start_ts, running, f"Auto [7]: Mo tab {idx}/{len(pkgs)} (cho {stagger}s load Noka)", next_sweep_sec)
        exec_sh(f"{AM_BIN} force-stop {shlex.quote(pkg)}")
        time.sleep(3)
        exec_sh("logcat -c 2>/dev/null || true", timeout=2)
        exec_sh(f"{AM_BIN} start -a android.intent.action.VIEW -d {shlex.quote(uri)} -p {shlex.quote(pkg)}")
        launch_ts[pkg] = time.time()
        if idx < len(pkgs):
            time.sleep(stagger)

def main():
    cfg = load_cfg()
    start_ts = time.time()
    launch_ts = {}
    running = True
    sweep_int = int(cfg.get("auto_trim_sec", 120))

    draw_ui(cfg, [], start_ts, running, "Auto [2]: Quet clone & xoa file cu...", sweep_int)
    pkgs = run_scan_and_sync(cfg)
    if pkgs:
        relaunch_all_tabs(cfg, pkgs, start_ts, running, launch_ts, sweep_int)
    pid_map = get_running_pids(pkgs)
    sweep_ram_and_cpu_120s(pkgs, pid_map)
    last_sweep_ts = time.time()
    note = f"Da auto [2+7] xong {len(pkgs)} tab"

    while True:
        pkgs = cfg.get("packages") or []
        accounts = cfg.get("accounts") or {}
        pid_map = get_running_pids(pkgs)
        tab_ram_gb = get_tabs_rss_gb(pid_map)
        errs = get_disconnect_errors(pid_map)
        now = time.time()
        now_clock = time.strftime("%I:%M:%S %p")
        r_delay = int(cfg.get("rejoin_delay", 6))
        grace = int(cfg.get("join_grace", 120))
        sweep_int = int(cfg.get("auto_trim_sec", 120))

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
                info_txt, short_txt = "Tab dang tat", "Tat"
            elif err_code:
                online, joining = False, False
                info_txt, short_txt = f"Loi {err_code} - Rejoin", f"Err {err_code}"
            elif udp_ok:
                online, joining = True, False
                info_txt, short_txt = "Dang o dung game 🎮", "In-Game"
            elif in_grace:
                online, joining = False, True
                info_txt, short_txt = "Dang vao game...", "Loading"
            else:
                online, joining = True, False
                info_txt, short_txt = "Dang treo game 🎮", "Alive"

            rows.append({
                "pkg": pkg,
                "user": user_masked,
                "online": online,
                "joining": joining,
                "info": info_txt,
                "short_info": short_txt,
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

        if (now - last_sweep_ts) >= sweep_int:
            before_ram = tab_ram_gb
            sweep_ram_and_cpu_120s(pkgs, pid_map)
            last_sweep_ts = time.time()
            after_ram = get_tabs_rss_gb(get_running_pids(pkgs))
            saved_mb = max(0, int(round((before_ram - after_ram) * 1024)))
            tab_ram_gb = after_ram
            note = f"Quet 120s: giam {saved_mb}MB TabRAM"

        next_sweep_sec = max(0, int(sweep_int - (time.time() - last_sweep_ts)))
        draw_ui(cfg, rows, start_ts, running, note, next_sweep_sec, tab_ram_gb)

        key = read_key(float(cfg.get("check_interval", 15)))
        if key == "0":
            break
        elif key == "1":
            running = not running
            note = "Da bat Auto Rejoin" if running else "Da tam dung Rejoin"
        elif key == "2":
            draw_ui(cfg, rows, start_ts, running, "Dang quet clone & xoa file cu...", next_sweep_sec, tab_ram_gb)
            pkgs = run_scan_and_sync(cfg)
            sweep_ram_and_cpu_120s(pkgs, get_running_pids(pkgs))
            last_sweep_ts = time.time()
            note = f"Da quet & nap xong {len(pkgs)} clone"
        elif key == "3":
            sys.stdout.write(f"\n{C_CYAN}>> Place ID moi (Enter giu {cfg.get('game_id')}): {C_RESET}")
            sys.stdout.flush()
            gid = input().strip()
            sys.stdout.write(f"{C_CYAN}>> Link VIP ('none' xoa, Enter giu): {C_RESET}")
            sys.stdout.flush()
            vip = input().strip()
            if gid:
                cfg["game_id"] = gid
            if vip.lower() == "none":
                cfg["private_server"] = ""
            elif vip:
                cfg["private_server"] = vip
            save_cfg(cfg)
            note = "Da cap nhat Game ID/VIP"
        elif key == "4":
            before_ram = tab_ram_gb
            sweep_ram_and_cpu_120s(pkgs, pid_map)
            last_sweep_ts = time.time()
            after_ram = get_tabs_rss_gb(get_running_pids(pkgs))
            saved_mb = max(0, int(round((before_ram - after_ram) * 1024)))
            note = f"Da ep giam {saved_mb}MB RAM 4 tab"
        elif key == "5":
            running = False
            for pkg in pkgs:
                exec_sh(f"{AM_BIN} force-stop {shlex.quote(pkg)}")
            note = "Da tat toan bo tab Roblox"
        elif key == "7":
            relaunch_all_tabs(cfg, pkgs, start_ts, running, launch_ts, next_sweep_sec)
            sweep_ram_and_cpu_120s(pkgs, get_running_pids(pkgs))
            last_sweep_ts = time.time()
            note = "Da mo lai toan bo tab"

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
