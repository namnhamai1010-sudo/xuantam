cat << 'EOF' > xuantam_sys_opt.py
#!/usr/bin/env python3
import hashlib
import os
import shlex
import stat
import subprocess
import sys
import time

ROBLOX_KEYWORDS = ("roblox", "delta", "arceus", "codex", "fluxus", "hydrogen")
EXCLUDED_KEYWORDS = ("termux", "vmos", "redfinger", "ugphone", "cloudphone", "repair")
LOOP_INTERVAL_SEC = 45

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

def run_sh(cmd, timeout=20):
    try:
        res = subprocess.run(
            ["su", "-c", cmd] if os.geteuid() != 0 else ["sh", "-c", cmd],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=timeout,
        )
        return res.stdout or ""
    except Exception:
        return ""

def exec_sh(cmd, timeout=20):
    try:
        res = subprocess.run(
            ["su", "-c", cmd] if os.geteuid() != 0 else ["sh", "-c", cmd],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
        )
        return res.returncode == 0
    except Exception:
        return False

def check_root():
    if os.geteuid() == 0:
        return True
    return run_sh("id -u", timeout=5).strip() == "0"

def get_installed_roblox_pkgs():
    pkgs = set()
    out = run_sh("pm list packages -3")
    for line in out.splitlines():
        pkg = line.replace("package:", "").strip()
        low = pkg.lower()
        if pkg and not any(x in low for x in EXCLUDED_KEYWORDS):
            if any(k in low for k in ROBLOX_KEYWORDS):
                pkgs.add(pkg)
    return sorted(pkgs)

def get_running_roblox_pids(known_pkgs):
    pids = []
    out = run_sh("ps -A -o PID,ARGS")
    for line in out.splitlines()[1:]:
        parts = line.split(None, 1)
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        pid, args = parts[0], parts[1].split()[0]
        low = args.lower()
        if ":" in args or any(x in low for x in EXCLUDED_KEYWORDS):
            continue
        if args in known_pkgs or any(k in low for k in ROBLOX_KEYWORDS):
            pids.append((pid, args))
    return pids

def tune_android_kernel():
    print("[1/4] Tinh chinh tham so Kernel VM & tat hieu ung he thong...")
    self_pid = os.getpid()
    cmd = (
        f"echo -300 > /proc/{self_pid}/oom_score_adj 2>/dev/null || true; "
        "echo 0 > /proc/sys/vm/page-cluster 2>/dev/null || true; "
        "echo 35 > /proc/sys/vm/swappiness 2>/dev/null || true; "
        "echo 150 > /proc/sys/vm/vfs_cache_pressure 2>/dev/null || true; "
        "echo 0 > /proc/sys/vm/watermark_boost_factor 2>/dev/null || true; "
        "echo 500 > /proc/sys/vm/dirty_expire_centisecs 2>/dev/null || true; "
        "settings put global window_animation_scale 0 2>/dev/null || true; "
        "settings put global transition_animation_scale 0 2>/dev/null || true; "
        "settings put global animator_duration_scale 0 2>/dev/null || true"
    )
    exec_sh(cmd, timeout=10)

def dedup_native_libs(pkg_names):
    if len(pkg_names) < 2:
        return
    print(f"[2/4] Dang quet & gop chung thu vien .so cho {len(pkg_names)} ban clone...")
    py_code = f"""
import glob, hashlib, os, stat, subprocess

PKGS = {pkg_names!r}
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
            tmp_fp = dst_fp + '.oc_tmp'
            try:
                if os.path.exists(tmp_fp): os.remove(tmp_fp)
                subprocess.check_call(['ln', canon_fp, tmp_fp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.replace(tmp_fp, dst_fp)
                linked += 1
                saved_bytes += key[1]
            except Exception:
                if os.path.exists(tmp_fp): os.remove(tmp_fp)

print(f"Gop thanh cong {{linked}} file | Tiet kiem ~{{saved_bytes / 1048576.0:.1f}} MB RAM")
"""
    t_lib = "/data/data/com.termux/files/usr/lib"
    py_bin = f"env LD_LIBRARY_PATH={t_lib} {shlex.quote(sys.executable)}" if os.path.isdir(t_lib) else shlex.quote(sys.executable)
    out = run_sh(f"{py_bin} -c {shlex.quote(py_code)}", timeout=45).strip()
    if out:
        print(f"      -> {out}")

def clean_background_bloat():
    cmds = [
        f"if pidof {p} >/dev/null 2>&1; then cmd activity force-stop {p} >/dev/null 2>&1 || am force-stop {p} >/dev/null 2>&1 || true; fi"
        for p in BLOAT_PACKAGES
    ]
    cmds.append(
        "for bp in $(ps -A -o PID,ARGS 2>/dev/null | grep -E 'com\\.google\\.process\\.gservices|com\\.google\\.android\\.gms|android\\.process\\.media' | grep -v grep | awk '{print $1}'); do "
        "  [ -d \"/proc/$bp\" ] || continue; "
        "  echo 3 > \"/proc/$bp/clear_refs\" 2>/dev/null || true; "
        "  echo file > \"/proc/$bp/reclaim\" 2>/dev/null || true; "
        "done"
    )
    exec_sh("; ".join(cmds), timeout=15)

def optimize_roblox_pids(pid_tuples):
    if not pid_tuples:
        return
    pids_space = " ".join(p for p, _ in pid_tuples)
    cmd = (
        f"for pid in {pids_space}; do "
        "  [ -d \"/proc/$pid\" ] || continue; "
        "  echo -100 > \"/proc/$pid/oom_score_adj\" 2>/dev/null || true; "
        "  renice -n 10 -p \"$pid\" >/dev/null 2>&1 || true; "
        "  ionice -c 2 -n 7 -p \"$pid\" >/dev/null 2>&1 || true; "
        "  [ -f \"/proc/$pid/clear_refs\" ] && echo 3 > \"/proc/$pid/clear_refs\" 2>/dev/null || true; "
        "  [ -f \"/proc/$pid/reclaim\" ] && echo file > \"/proc/$pid/reclaim\" 2>/dev/null || true; "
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
        "done"
    )
    exec_sh(cmd, timeout=10)

def get_ram_summary():
    raw = run_sh("grep -E '^(MemTotal|MemAvailable):' /proc/meminfo")
    info = {}
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            info[parts[0].rstrip(":")] = int(parts[1]) // 1024
    tot = info.get("MemTotal", 0)
    avail = info.get("MemAvailable", 0)
    used = max(0, tot - avail)
    return used, tot

def main():
    os.system("clear")
    print("==================================================")
    print("   XUANTAM SYSTEM OPTIMIZER (ROOT KERNEL TUNER)   ")
    print("   Che do: Chi toi uu may - Khong AutoExecute     ")
    print("==================================================")

    if not check_root():
        print("[LOI] Can quyen Root (su) de toi uu nhan he thong!")
        sys.exit(1)

    tune_android_kernel()
    installed_pkgs = get_installed_roblox_pkgs()
    dedup_native_libs(installed_pkgs)

    print("[3/4] Dang don rac ung dung nen Google/System...")
    clean_background_bloat()

    print(f"[4/4] Bat dau vong lap giam sat & toi uu CPU/RAM (chu ky {LOOP_INTERVAL_SEC}s)...")
    print("      Ban co the mo Roblox va tu Execute script ngay bay gio.\n")

    cycle = 0
    while True:
        try:
            running = get_running_roblox_pids(installed_pkgs)
            optimize_roblox_pids(running)
            if cycle % 5 == 0:
                clean_background_bloat()
            used_mb, tot_mb = get_ram_summary()
            ts = time.strftime("%H:%M:%S")
            print(f"[{ts}] Dang bao ve {len(running)} tab Roblox | RAM he thong: {used_mb}/{tot_mb} MB")
            cycle += 1
            time.sleep(LOOP_INTERVAL_SEC)
        except KeyboardInterrupt:
            print("\nDa dung trinh toi uu he thong.")
            break
        except Exception:
            time.sleep(5)

if __name__ == "__main__":
    main()
EOF
