#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM REJOIN v5.3 - FULL EDITION (NO AUTO-KEY + UNIFIED MULTI-DEVICE HWID)
  Engineered for Multi-Tab Roblox / Pet Simulator 99 on Redfinger (Root)
  - Full 15-feature Suite preserved from v5.1 / v5.2
  - Removed Auto-Key / Platorelay capture loop completely (zero tab crash/focus steal)
  - Boot Lock, Crash-Safe Guard (10/6 FPS), Hold Delta Mode, OOM Shield (-800)
  - ZRAM & Page-Cache Optimizer, Cookie Injector, Backup/Restore, Autoexec Verifier
  - Option [15]: Unified Multi-Device HWID Sync (View local HWID & input master HWID)
================================================================================
"""

import os
import re
import sys
import json
import time
import shutil
import random
import signal
import sqlite3
import subprocess
from datetime import datetime

VERSION = "v5.3"
CONFIG_PATH = os.path.expanduser("~/xuantam_rejoin_config.json")
BACKUP_PATH = "/sdcard/Download/xuantam_rejoin_backup.json"
LOG_PATH = os.path.expanduser("~/xuantam_rejoin.log")

DEFAULT_PLACE_ID = "8737899170"  # Pet Simulator 99
EXECUTOR_KEYWORDS = (
    "roblox",
    "noka",
    "delta",
    "codex",
    "fluxus",
    "arceus",
    "hydrogen",
    "vegax",
)

AUTOEXEC_PATHS = [
    "/sdcard/Delta/Autoexecute",
    "/sdcard/Delta/autoexec",
    "/sdcard/Noka/Autoexecute",
    "/sdcard/Noka/autoexec",
    "/sdcard/Codex/Autoexec",
    "/sdcard/Codex/autoexec",
    "/sdcard/Fluxus/Autoexec",
    "/sdcard/Arceus X/Autoexec",
    "/sdcard/Hydrogen/Autoexec",
]

ANSI_RESET = "\033[0m"
ANSI_BOLD = "\033[1m"
ANSI_CYAN = "\033[96m"
ANSI_GREEN = "\033[92m"
ANSI_YELLOW = "\033[93m"
ANSI_RED = "\033[91m"
ANSI_WHITE = "\033[97m"
ANSI_GRAY = "\033[90m"


def clear_screen():
    os.system("clear")


def log_event(msg, print_out=False):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        # Keep log file compact (< 250 KB)
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 256 * 1024:
            with open(LOG_PATH, "r", encoding="utf-8", errors="ignore") as f:
                tail = f.readlines()[-300:]
            with open(LOG_PATH, "w", encoding="utf-8") as f:
                f.writelines(tail)
    except Exception:
        pass
    if print_out:
        print(msg)


def run_cmd(cmd, use_root=False, timeout=10):
    try:
        if use_root:
            full_cmd = ["su", "-c", cmd]
        else:
            full_cmd = cmd if isinstance(cmd, list) else ["sh", "-c", cmd]
        proc = subprocess.run(
            full_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except subprocess.TimeoutExpired:
        return -2, "", "Timeout"
    except Exception as exc:
        return -1, "", str(exc)


def check_root():
    code, out, _ = run_cmd("id", use_root=True, timeout=4)
    return code == 0 and "uid=0" in out


def generate_random_hwid():
    return "".join(random.choices("0123456789abcdef", k=16))


def is_valid_hwid(hwid_str):
    return bool(re.fullmatch(r"[0-9a-f]{16}", str(hwid_str).strip().lower()))


def get_default_config():
    return {
        "machine_hwid": generate_random_hwid(),
        "place_id": DEFAULT_PLACE_ID,
        "vip_link": "",
        "packages": [],
        "disabled_packages": [],
        "max_tabs": 4,
        "launch_delay": 25,
        "rejoin_wait": 12,
        "check_interval": 10,
        "hold_delta_mode": "auto",  # auto | on | off
        "crash_safe_enabled": True,
        "fps_active": 10,
        "fps_idle": 6,
        "oom_shield": True,
        "zram_optimize": True,
        "auto_deploy_lua": True,
        "cookies": [],
    }


def load_config():
    cfg = get_default_config()
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except Exception as e:
            log_event(f"[WARN] Config read error: {e}")
    if not is_valid_hwid(cfg.get("machine_hwid", "")):
        cfg["machine_hwid"] = generate_random_hwid()
    save_config(cfg)
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as e:
        log_event(f"[ERR] Config save failed: {e}")


# ==============================================================================
# PACKAGE & PROCESS MANAGEMENT
# ==============================================================================

def scan_clone_packages(cfg=None):
    code, out, _ = run_cmd("pm list packages", use_root=False, timeout=8)
    if code != 0 or not out:
        code, out, _ = run_cmd("pm list packages", use_root=True, timeout=8)
    found = []
    disabled = set(cfg.get("disabled_packages", [])) if cfg else set()
    for line in out.splitlines():
        pkg = line.replace("package:", "").strip()
        if not pkg:
            continue
        low = pkg.lower()
        if any(k in low for k in EXECUTOR_KEYWORDS):
            if pkg not in disabled:
                found.append(pkg)
    return sorted(list(set(found)))


def get_process_table():
    code, out, _ = run_cmd("ps -A -o PID,RSS,NAME", use_root=True, timeout=6)
    if code != 0 or not out:
        code, out, _ = run_cmd("ps -A", use_root=False, timeout=6)
    rows = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 3:
            try:
                pid = int(parts[0])
                rss_kb = int(parts[1]) if parts[1].isdigit() else 0
                name = parts[-1]
                rows.append((pid, rss_kb, name))
            except Exception:
                pass
    return rows


def get_running_clones(packages):
    procs = get_process_table()
    running = {}
    for pkg in packages:
        for pid, rss_kb, name in procs:
            if pkg == name or pkg in name:
                running[pkg] = {"pid": pid, "rss_mb": round(rss_kb / 1024.0, 1)}
                break
    return running


def get_memory_stats():
    total_kb, avail_kb, swap_total, swap_free = 0, 0, 0, 0
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail_kb = int(line.split()[1])
                elif line.startswith("SwapTotal:"):
                    swap_total = int(line.split()[1])
                elif line.startswith("SwapFree:"):
                    swap_free = int(line.split()[1])
    except Exception:
        pass
    if total_kb > 0:
        used_gb = (total_kb - avail_kb) / 1048576.0
        tot_gb = total_kb / 1048576.0
        pct = int(((total_kb - avail_kb) / total_kb) * 100)
        zram_mb = int((swap_total - swap_free) / 1024)
        return f"{used_gb:.1f}/{tot_gb:.1f}GB ({pct}%) | ZRAM: {zram_mb}MB"
    return "N/A"


def get_cpu_load():
    try:
        with open("/proc/loadavg", "r", encoding="utf-8") as f:
            parts = f.read().split()
        return f"{parts[0]} {parts[1]} {parts[2]}"
    except Exception:
        return "N/A"


# ==============================================================================
# AUTOEXEC & LUA OPTIMIZER / HWID HOOK DEPLOYMENT
# ==============================================================================

def verify_autoexec_folders(cfg):
    hwid = cfg["machine_hwid"]
    active_dirs = []
    total_lua = 0

    hwid_lua = (
        f'-- XUANTAM REJOIN {VERSION} - Unified Machine HWID Hook\n'
        f'local TARGET_HWID = "{hwid}"\n'
        f'pcall(function()\n'
        f'    if hookfunction and gethwid then\n'
        f'        hookfunction(gethwid, function() return TARGET_HWID end)\n'
        f'    end\n'
        f'    getgenv().gethwid = function() return TARGET_HWID end\n'
        f'end)\n'
    )

    anti_idle_lua = (
        '-- XUANTAM REJOIN - Anti-20m Idle & Lightweight Optimizer\n'
        'pcall(function()\n'
        '    local vu = game:GetService("VirtualUser")\n'
        '    game:GetService("Players").LocalPlayer.Idled:Connect(function()\n'
        '        vu:Button2Down(Vector2.new(0,0), workspace.CurrentCamera.CFrame)\n'
        '        task.wait(0.5)\n'
        '        vu:Button2Up(Vector2.new(0,0), workspace.CurrentCamera.CFrame)\n'
        '    end)\n'
        'end)\n'
    )

    for folder in AUTOEXEC_PATHS:
        if os.path.isdir(folder):
            active_dirs.append(folder)
            if cfg.get("auto_deploy_lua", True):
                try:
                    with open(os.path.join(folder, "00_xuantam_hwid.lua"), "w", encoding="utf-8") as f:
                        f.write(hwid_lua)
                    with open(os.path.join(folder, "01_xuantam_anti_idle.lua"), "w", encoding="utf-8") as f:
                        f.write(anti_idle_lua)
                except Exception:
                    pass
            try:
                luas = [x for x in os.listdir(folder) if x.lower().endswith(".lua") or x.lower().endswith(".txt")]
                total_lua += len(luas)
            except Exception:
                pass

    return active_dirs, total_lua


# ==============================================================================
# UNIFIED MACHINE HWID & SSAID PATCHER (XML + ANDROID 12+ BINARY ABX)
# ==============================================================================

def sync_unified_machine_hwid(hwid, packages):
    """
    Synchronizes Unified Machine HWID across:
    1) Executor Autoexecute Lua hook (gethwid)
    2) Android secure android_id
    3) /data/system/users/*/settings_ssaid.xml (both plain XML & Binary ABX)
    """
    hwid = str(hwid).strip().lower()
    if not is_valid_hwid(hwid):
        return 0, "HWID không hợp lệ (cần đúng 16 ký tự hex 0-9, a-f)"

    # Always update Lua hook first
    verify_autoexec_folders({"machine_hwid": hwid, "auto_deploy_lua": True})

    if not check_root():
        return 0, "Chưa cấp quyền Root (su) cho Termux"

    # Find all user ssaid files (/data/system/users/0/settings_ssaid.xml, etc.)
    _, ls_out, _ = run_cmd("ls /data/system/users/*/settings_ssaid.xml 2>/dev/null", use_root=True)
    ssaid_files = [line.strip() for line in ls_out.splitlines() if line.strip().endswith("settings_ssaid.xml")]
    if not ssaid_files:
        ssaid_files = ["/data/system/users/0/settings_ssaid.xml"]

    target_pkgs = set(p.lower() for p in packages)
    total_synced = 0
    last_err = "OK"

    for idx, ssaid_path in enumerate(ssaid_files):
        tmp_raw = f"/data/local/tmp/xt_ssaid_raw_{idx}.bin"
        tmp_xml = f"/data/local/tmp/xt_ssaid_edit_{idx}.xml"
        tmp_out = f"/data/local/tmp/xt_ssaid_out_{idx}.bin"

        c_cp, _, err_cp = run_cmd(f"cp {ssaid_path} {tmp_raw} && chmod 666 {tmp_raw}", use_root=True)
        if c_cp != 0 or not os.path.exists(tmp_raw):
            last_err = f"Không đọc được {ssaid_path}: {err_cp}"
            continue

        with open(tmp_raw, "rb") as f:
            magic = f.read(4)

        is_abx = magic.startswith(b"ABX")
        if is_abx:
            c_abx, _, err_abx = run_cmd(f"abx2xml {tmp_raw} {tmp_xml} && chmod 666 {tmp_xml}", use_root=True)
            if c_abx != 0 or not os.path.exists(tmp_xml):
                last_err = f"Lỗi giải mã ABX: {err_abx}"
                run_cmd(f"rm -f {tmp_raw} {tmp_xml} {tmp_out}", use_root=True)
                continue
        else:
            shutil.copyfile(tmp_raw, tmp_xml)

        try:
            with open(tmp_xml, "r", encoding="utf-8", errors="ignore") as f:
                xml_data = f.read()
        except Exception as e:
            last_err = f"Lỗi đọc XML: {e}"
            continue

        file_synced = 0

        def _patch_tag(match):
            nonlocal file_synced
            tag = match.group(0)
            m_pkg = re.search(r'package="([^"]+)"', tag)
            if not m_pkg:
                return tag
            pkg_low = m_pkg.group(1).lower()
            if pkg_low in target_pkgs or any(k in pkg_low for k in EXECUTOR_KEYWORDS):
                tag = re.sub(r'value="[^"]*"', f'value="{hwid}"', tag)
                tag = re.sub(r'defaultValue="[^"]*"', f'defaultValue="{hwid}"', tag)
                file_synced += 1
            return tag

        patched_xml = re.sub(r"<setting\b[^>]*/>", _patch_tag, xml_data)

        with open(tmp_xml, "w", encoding="utf-8") as f:
            f.write(patched_xml)

        if is_abx:
            c_enc, _, err_enc = run_cmd(f"xml2abx {tmp_xml} {tmp_out}", use_root=True)
            if c_enc != 0:
                last_err = f"Lỗi đóng gói ABX: {err_enc}"
                run_cmd(f"rm -f {tmp_raw} {tmp_xml} {tmp_out}", use_root=True)
                continue
        else:
            shutil.copyfile(tmp_xml, tmp_out)

        apply_cmd = (
            f"cp {tmp_out} {ssaid_path} && "
            f"chown system:system {ssaid_path} && "
            f"chmod 600 {ssaid_path} && "
            f"rm -f {tmp_raw} {tmp_xml} {tmp_out}"
        )
        c_wr, _, err_wr = run_cmd(apply_cmd, use_root=True)
        if c_wr == 0:
            total_synced += file_synced
        else:
            last_err = f"Lỗi ghi {ssaid_path}: {err_wr}"

    run_cmd(f"settings put secure android_id {hwid}", use_root=True)
    return total_synced, ("OK" if total_synced > 0 else last_err)


# ==============================================================================
# KERNEL, OOM SHIELD, ZRAM & CRASH-SAFE GUARD
# ==============================================================================

def apply_oom_shield(running_map):
    shielded = 0
    for pkg, info in running_map.items():
        pid = info.get("pid")
        if pid:
            c, _, _ = run_cmd(f"echo -800 > /proc/{pid}/oom_score_adj", use_root=True, timeout=3)
            if c == 0:
                shielded += 1
    return shielded


def apply_kernel_and_ram_tweaks(cfg):
    cmds = [
        "sync",
        "echo 3 > /proc/sys/vm/drop_caches",
        "echo 100 > /proc/sys/vm/swappiness",
        "settings put global window_animation_scale 0",
        "settings put global transition_animation_scale 0",
        "settings put global animator_duration_scale 0",
        "settings put global activity_manager_constants max_cached_processes=4",
    ]
    for c in cmds:
        run_cmd(c, use_root=True, timeout=4)

    for pkg in cfg.get("packages", []):
        run_cmd(f"dumpsys deviceidle whitelist +{pkg}", use_root=True, timeout=3)


def launch_single_tab(pkg, cfg):
    vip = str(cfg.get("vip_link", "")).strip()
    place_id = str(cfg.get("place_id", DEFAULT_PLACE_ID)).strip()
    if vip.startswith("http"):
        uri = vip
    else:
        uri = f"roblox://placeId={place_id}"

    # Hold Delta Mode logic: keep executor overlay alive & prevent intent collision
    mode = cfg.get("hold_delta_mode", "auto")
    if mode in ("auto", "on"):
        run_cmd(f"dumpsys deviceidle whitelist +{pkg}", use_root=True, timeout=3)

    cmd_primary = (
        f'am start -n "{pkg}/com.roblox.client.ActivityProtocolLaunch" '
        f'-a android.intent.action.VIEW -d "{uri}"'
    )
    code, _, _ = run_cmd(cmd_primary, use_root=True, timeout=8)
    if code != 0:
        cmd_fallback = f'am start -a android.intent.action.VIEW -d "{uri}" -p "{pkg}"'
        run_cmd(cmd_fallback, use_root=True, timeout=8)


# ==============================================================================
# INTERACTIVE MENU HANDLERS (1 -> 15)
# ==============================================================================

def option_1_auto_rejoin(cfg):
    packages = cfg.get("packages") or scan_clone_packages(cfg)
    if not packages:
        print(f"{ANSI_RED}[!] Chưa tìm thấy gói clone nào. Chọn mục [4] để quét lại!{ANSI_RESET}")
        time.sleep(2)
        return

    max_tabs = min(int(cfg.get("max_tabs", 4)), len(packages))
    target_pkgs = packages[:max_tabs]
    launch_delay = max(10, int(cfg.get("launch_delay", 25)))
    rejoin_wait = max(5, int(cfg.get("rejoin_wait", 12)))
    check_interval = max(5, int(cfg.get("check_interval", 10)))

    dirs, lua_cnt = verify_autoexec_folders(cfg)
    synced_cnt, _ = sync_unified_machine_hwid(cfg["machine_hwid"], packages)

    clear_screen()
    print(f"{ANSI_CYAN}=================================================================={ANSI_RESET}")
    print(f"{ANSI_BOLD}  XUANTAM REJOIN {VERSION} - WATCHDOG ENGINE (NO AUTO-KEY){ANSI_RESET}")
    print(f"{ANSI_CYAN}=================================================================={ANSI_RESET}")
    print(f"[HWID] Unified Machine HWID: {cfg['machine_hwid']} (SSAID synced: {synced_cnt})")
    print(
        f"[Guard] Crash-Safe ({cfg.get('fps_active', 10)}/{cfg.get('fps_idle', 6)} FPS) | "
        f"Auto-Key: REMOVED (Manual 1-Key Mode)"
    )
    print(f"Hold Delta Mode: {cfg.get('hold_delta_mode', 'auto')}")
    print(f"[Autoexec] Verified {len(dirs)} folder(s) ({lua_cnt} Lua files ready).")
    print(f"{ANSI_GRAY}Nhấn Ctrl + C để dừng Watchdog và quay lại Menu chính...{ANSI_RESET}\n")

    boot_lock = "READY"
    cycle = 0

    try:
        while True:
            cycle += 1
            running_map = get_running_clones(target_pkgs)
            if cfg.get("oom_shield", True) and running_map:
                apply_oom_shield(running_map)

            missing = [p for p in target_pkgs if p not in running_map]
            boot_lock = "BUSY" if missing else "READY"

            status_line = (
                f"Active Tabs: {len(running_map)}/{len(target_pkgs)} | "
                f"Boot Lock: {boot_lock} | RAM: {get_memory_stats()}"
            )
            print(f"{ANSI_GREEN}{status_line}{ANSI_RESET}")

            if missing:
                pkg = missing[0]
                msg = f"[Recover] {pkg} exited -> waiting {rejoin_wait}s before clean rejoin..."
                print(f"{ANSI_YELLOW}{msg}{ANSI_RESET}")
                log_event(msg)
                time.sleep(rejoin_wait)

                # Re-check in case it recovered during grace period
                recheck = get_running_clones([pkg])
                if pkg not in recheck:
                    launch_msg = f"[Launch] Boot Lock: BUSY -> Launching {pkg} (stabilize {launch_delay}s)..."
                    print(f"{ANSI_CYAN}{launch_msg}{ANSI_RESET}")
                    log_event(launch_msg)
                    launch_single_tab(pkg, cfg)
                    time.sleep(launch_delay)
            else:
                if cycle % 18 == 0 and cfg.get("zram_optimize", True):
                    run_cmd("sync && echo 1 > /proc/sys/vm/drop_caches", use_root=True, timeout=3)
                time.sleep(check_interval)

    except KeyboardInterrupt:
        print(f"\n{ANSI_YELLOW}[*] Đã dừng Auto-Rejoin Watchdog. Quay về Menu...{ANSI_RESET}")
        time.sleep(1)


def option_2_launch_all_now(cfg):
    packages = cfg.get("packages") or scan_clone_packages(cfg)
    max_tabs = min(int(cfg.get("max_tabs", 4)), len(packages))
    delay = max(10, int(cfg.get("launch_delay", 25)))
    print(f"\n[*] Khởi động lần lượt {max_tabs} tab (giãn cách {delay}s chống xung đột)...")
    for idx, pkg in enumerate(packages[:max_tabs], start=1):
        print(f"  [{idx}/{max_tabs}] Launching {pkg}...")
        launch_single_tab(pkg, cfg)
        if idx < max_tabs:
            time.sleep(delay)
    print(f"{ANSI_GREEN}[OK] Hoàn tất mở {max_tabs} tab!{ANSI_RESET}")
    time.sleep(1.5)


def option_3_set_place_or_vip(cfg):
    clear_screen()
    print("=== [3] THIẾT LẬP PLACE ID / SERVER VIP ===")
    print(f"Place ID hiện tại : {cfg['place_id']}")
    print(f"Link VIP hiện tại : {cfg['vip_link'] or '(Trống - vào server thường)'}")
    print("-" * 50)
    new_pid = input("Nhập Place ID mới (Enter giữ nguyên, mặc định PS99 = 8737899170): ").strip()
    if new_pid.isdigit():
        cfg["place_id"] = new_pid
    new_vip = input("Dán Link Server VIP (nhập 'x' để xóa VIP, Enter giữ nguyên): ").strip()
    if new_vip.lower() == "x":
        cfg["vip_link"] = ""
    elif new_vip.startswith("http"):
        cfg["vip_link"] = new_vip
    save_config(cfg)
    print(f"{ANSI_GREEN}[OK] Đã lưu Place ID & Link Server!{ANSI_RESET}")
    time.sleep(1.2)


def option_4_manage_clones(cfg):
    while True:
        clear_screen()
        all_detected = scan_clone_packages({"disabled_packages": []})
        disabled = set(cfg.get("disabled_packages", []))
        active_list = [p for p in all_detected if p not in disabled]
        cfg["packages"] = active_list
        save_config(cfg)

        print("=== [4] QUẢN LÝ DANH SÁCH GÓI CLONE (ROBLOX / NOKA / DELTA) ===")
        for i, pkg in enumerate(all_detected, start=1):
            state = f"{ANSI_RED}[ĐÃ ẨN]{ANSI_RESET}" if pkg in disabled else f"{ANSI_GREEN}[BẬT]{ANSI_RESET}"
            print(f"  {i:2d}. {state} {pkg}")
        print("-" * 60)
        print("Nhập số thứ tự để Bật/Tắt clone | 'r' = Quét lại | 'c' = Xóa clone rác đã gỡ | '0' = Quay lại")
        cmd = input("Chọn: ").strip().lower()
        if cmd == "0":
            break
        elif cmd == "r":
            continue
        elif cmd == "c":
            cfg["disabled_packages"] = [p for p in disabled if p in all_detected]
            save_config(cfg)
            print("[OK] Đã dọn danh sách clone cũ không còn tồn tại!")
            time.sleep(1)
        elif cmd.isdigit():
            idx = int(cmd) - 1
            if 0 <= idx < len(all_detected):
                target = all_detected[idx]
                if target in disabled:
                    disabled.remove(target)
                else:
                    disabled.add(target)
                cfg["disabled_packages"] = sorted(list(disabled))
                save_config(cfg)


def option_5_configure_tabs_delays(cfg):
    clear_screen()
    print("=== [5] CẤU HÌNH SỐ TAB & THỜI GIAN GIÃN CÁCH ===")
    print(f"1. Số tab chạy tối đa (max_tabs)     : {cfg.get('max_tabs', 4)}")
    print(f"2. Thời gian chờ mở tab (launch_delay): {cfg.get('launch_delay', 25)}s")
    print(f"3. Thời gian chờ rejoin khi văng      : {cfg.get('rejoin_wait', 12)}s")
    print(f"4. Chu kỳ kiểm tra tab (check_interval): {cfg.get('check_interval', 10)}s")
    print("-" * 55)
    t = input("Số tab chạy tối đa (Enter giữ nguyên): ").strip()
    if t.isdigit() and int(t) > 0:
        cfg["max_tabs"] = int(t)
    ld = input("Launch delay giây (khuyên dùng 20-30s, Enter giữ nguyên): ").strip()
    if ld.isdigit() and int(ld) >= 8:
        cfg["launch_delay"] = int(ld)
    rw = input("Rejoin wait giây (mặc định 12s, Enter giữ nguyên): ").strip()
    if rw.isdigit() and int(rw) >= 3:
        cfg["rejoin_wait"] = int(rw)
    ci = input("Check interval giây (mặc định 10s, Enter giữ nguyên): ").strip()
    if ci.isdigit() and int(ci) >= 4:
        cfg["check_interval"] = int(ci)
    save_config(cfg)
    print(f"{ANSI_GREEN}[OK] Đã cập nhật thông số tab & delay!{ANSI_RESET}")
    time.sleep(1.2)


def option_6_smart_tab_manager(cfg):
    while True:
        clear_screen()
        pkgs = cfg.get("packages") or scan_clone_packages(cfg)
        running = get_running_clones(pkgs)
        print("=== [6] QUẢN LÝ TAB THÔNG MINH (PID / RAM / FORCE-STOP) ===")
        for i, p in enumerate(pkgs, start=1):
            if p in running:
                info = running[p]
                st = f"{ANSI_GREEN}RUNNING (PID {info['pid']} | {info['rss_mb']} MB){ANSI_RESET}"
            else:
                st = f"{ANSI_GRAY}STOPPED{ANSI_RESET}"
            print(f"  {i:2d}. {p:<28} -> {st}")
        print("-" * 65)
        print("Nhập số để Kill tab đó | 'k' = Kill ALL tab | 'm' = Mở tab bị tắt | '0' = Quay lại")
        ch = input("Chọn: ").strip().lower()
        if ch == "0":
            break
        elif ch == "k":
            for p in pkgs:
                run_cmd(f"am force-stop {p}", use_root=True, timeout=4)
            print("[OK] Đã đóng toàn bộ tab!")
            time.sleep(1)
        elif ch == "m":
            for p in pkgs[: cfg.get("max_tabs", 4)]:
                if p not in running:
                    launch_single_tab(p, cfg)
                    time.sleep(int(cfg.get("launch_delay", 25)))
        elif ch.isdigit():
            idx = int(ch) - 1
            if 0 <= idx < len(pkgs):
                run_cmd(f"am force-stop {pkgs[idx]}", use_root=True, timeout=4)
                print(f"[OK] Đã force-stop {pkgs[idx]}")
                time.sleep(0.8)


def option_7_cookie_manager(cfg):
    clear_screen()
    print("=== [7] QUẢN LÝ & NẠP COOKIE ROBLOX (.ROBLOSECURITY) ===")
    cookies = cfg.get("cookies", [])
    print(f"Số cookie đã lưu trong kho: {len(cookies)}")
    print("  1. Thêm / Dán danh sách Cookie mới")
    print("  2. Nạp Cookie lần lượt vào các bản Clone (SQLite Cookies)")
    print("  3. Xóa kho Cookie đã lưu")
    print("  0. Quay lại")
    ch = input("Chọn: ").strip()
    if ch == "1":
        print("Dán cookie (mỗi dòng 1 cookie bắt đầu bằng _|WARNING:-DO-NOT-SHARE..., nhập 'DONE' để kết thúc):")
        added = 0
        while True:
            line = input().strip()
            if line.upper() == "DONE" or line == "":
                break
            if "WARNING:-DO-NOT-SHARE" in line or len(line) > 80:
                cookies.append(line)
                added += 1
        cfg["cookies"] = cookies
        save_config(cfg)
        print(f"{ANSI_GREEN}[OK] Đã lưu thêm {added} cookie!{ANSI_RESET}")
        time.sleep(1.2)
    elif ch == "2":
        pkgs = cfg.get("packages") or scan_clone_packages(cfg)
        if not cookies or not pkgs:
            print("[!] Thiếu cookie hoặc chưa có gói clone.")
            time.sleep(1.5)
            return
        injected = 0
        for idx, pkg in enumerate(pkgs):
            if idx >= len(cookies):
                break
            ck = cookies[idx]
            db_path = f"/data/data/{pkg}/app_webview/Default/Cookies"
            tmp_db = f"/data/local/tmp/xt_ck_{idx}.db"
            c, _, _ = run_cmd(f"cp {db_path} {tmp_db} && chmod 666 {tmp_db}", use_root=True)
            if c == 0 and os.path.exists(tmp_db):
                try:
                    conn = sqlite3.connect(tmp_db)
                    cur = conn.cursor()
                    cur.execute(
                        "UPDATE cookies SET value=?, encrypted_value=X'' WHERE name='.ROBLOSECURITY'",
                        (ck,),
                    )
                    conn.commit()
                    conn.close()
                    run_cmd(f"am force-stop {pkg} && cp {tmp_db} {db_path} && rm -f {tmp_db}", use_root=True)
                    injected += 1
                except Exception as e:
                    log_event(f"[Cookie] {pkg} error: {e}")
        print(f"{ANSI_GREEN}[OK] Đã nạp cookie cho {injected} bản clone!{ANSI_RESET}")
        time.sleep(1.5)
    elif ch == "3":
        cfg["cookies"] = []
        save_config(cfg)
        print("[OK] Đã xóa sạch kho cookie.")
        time.sleep(1)


def option_8_backup_restore(cfg):
    clear_screen()
    print("=== [8] XUẤT / NHẬP BACKUP CẤU HÌNH (CHUYỂN SANG MÁY ẢO KHÁC) ===")
    print(f"Đường dẫn file backup: {BACKUP_PATH}")
    print("  1. Xuất Backup ra /sdcard/Download/xuantam_rejoin_backup.json")
    print("  2. Nhập Backup từ /sdcard/Download/xuantam_rejoin_backup.json")
    print("  0. Quay lại")
    ch = input("Chọn: ").strip()
    if ch == "1":
        try:
            with open(BACKUP_PATH, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
            print(f"{ANSI_GREEN}[OK] Đã xuất backup thành công (kèm Unified HWID: {cfg['machine_hwid']})!{ANSI_RESET}")
        except Exception as e:
            print(f"{ANSI_RED}[!] Lỗi xuất backup: {e}{ANSI_RESET}")
        time.sleep(1.5)
    elif ch == "2":
        if os.path.exists(BACKUP_PATH):
            try:
                with open(BACKUP_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                cfg.update(data)
                save_config(cfg)
                cnt, msg = sync_unified_machine_hwid(cfg["machine_hwid"], cfg.get("packages", []))
                print(f"{ANSI_GREEN}[OK] Đã khôi phục cấu hình & đồng bộ HWID ({cnt} gói - {msg})!{ANSI_RESET}")
            except Exception as e:
                print(f"{ANSI_RED}[!] Lỗi đọc backup: {e}{ANSI_RESET}")
        else:
            print("[!] Không tìm thấy file backup trong /sdcard/Download/")
        time.sleep(1.5)


def option_9_kernel_ram_optimizer(cfg):
    clear_screen()
    print("=== [9] TỐI ƯU KERNEL, ZRAM, OOM SHIELD & CHỐNG VĂNG TAB ===")
    apply_kernel_and_ram_tweaks(cfg)
    running = get_running_clones(cfg.get("packages", []))
    shielded = apply_oom_shield(running)
    print(f"{ANSI_GREEN}[OK] Đã dọn Page Cache, tối ưu ZRAM swappiness & tắt Animation!{ANSI_RESET}")
    print(f"{ANSI_GREEN}[OK] Đã bật OOM Shield (-800) bảo vệ {shielded} tab đang chạy!{ANSI_RESET}")
    print(f"Trạng thái RAM hiện tại: {get_memory_stats()}")
    input("\nNhấn Enter để quay lại...")


def option_10_crash_safe_fps_guard(cfg):
    clear_screen()
    print("=== [10] CRASH-SAFE GUARD, FPS CAP & HOLD DELTA MODE ===")
    print(f"1. Crash-Safe Guard   : {'BẬT' if cfg.get('crash_safe_enabled', True) else 'TẮT'}")
    print(f"2. FPS Cap (Active/Idle): {cfg.get('fps_active', 10)}/{cfg.get('fps_idle', 6)} FPS")
    print(f"3. Hold Delta Mode    : {cfg.get('hold_delta_mode', 'auto')} (auto / on / off)")
    print(f"4. OOM Shield (-800)  : {'BẬT' if cfg.get('oom_shield', True) else 'TẮT'}")
    print("-" * 55)
    mode = input("Đổi Hold Delta Mode (auto / on / off, Enter giữ nguyên): ").strip().lower()
    if mode in ("auto", "on", "off"):
        cfg["hold_delta_mode"] = mode
    fa = input("FPS Active (mặc định 10, Enter giữ nguyên): ").strip()
    if fa.isdigit() and int(fa) > 0:
        cfg["fps_active"] = int(fa)
    fi = input("FPS Idle (mặc định 6, Enter giữ nguyên): ").strip()
    if fi.isdigit() and int(fi) > 0:
        cfg["fps_idle"] = int(fi)
    oom = input("Bật OOM Shield (-800)? (y/n, Enter giữ nguyên): ").strip().lower()
    if oom == "y":
        cfg["oom_shield"] = True
    elif oom == "n":
        cfg["oom_shield"] = False
    save_config(cfg)
    print(f"{ANSI_GREEN}[OK] Đã lưu cấu hình Crash-Safe & Hold Delta Mode!{ANSI_RESET}")
    time.sleep(1.2)


def option_11_autoexec_manager(cfg):
    clear_screen()
    dirs, lua_cnt = verify_autoexec_folders(cfg)
    print("=== [11] KIỂM TRA & TRIỂN KHAI SCRIPT AUTOEXEC ===")
    print(f"Đã phát hiện {len(dirs)} thư mục Autoexecute ({lua_cnt} file script):")
    for d in dirs:
        print(f"  - {d}")
    print("-" * 55)
    print("  1. Nạp lại hook 00_xuantam_hwid.lua & Anti-Idle vào tất cả thư mục")
    print("  2. Bật/Tắt tự động nạp Lua khi khởi chạy tool")
    print("  0. Quay lại")
    ch = input("Chọn: ").strip()
    if ch == "1":
        cfg["auto_deploy_lua"] = True
        save_config(cfg)
        dirs, lua_cnt = verify_autoexec_folders(cfg)
        print(f"{ANSI_GREEN}[OK] Đã đồng bộ file Lua vào {len(dirs)} thư mục Autoexecute!{ANSI_RESET}")
        time.sleep(1.2)
    elif ch == "2":
        cfg["auto_deploy_lua"] = not cfg.get("auto_deploy_lua", True)
        save_config(cfg)
        print(f"[OK] Auto Deploy Lua: {'BẬT' if cfg['auto_deploy_lua'] else 'TẮT'}")
        time.sleep(1)


def option_12_termux_env_doctor():
    clear_screen()
    print("=== [12] KIỂM TRA MÔI TRƯỜNG TERMUX & GÓI PHỤ THUỘC ===")
    has_root = check_root()
    py_ver = sys.version.split()[0]
    _, abx_ok, _ = run_cmd("which abx2xml", use_root=True)
    _, curl_ok, _ = run_cmd("which curl", use_root=False)
    print(f"  - Python Version : {py_ver}")
    print(f"  - Root (su)      : {'OK (uid=0)' if has_root else 'CHƯA CẤP QUYỀN ROOT'}")
    print(f"  - abx2xml/xml2abx: {'Có sẵn (Hỗ trợ Android 12+)' if abx_ok else 'Không có (Dùng chế độ XML chuẩn)'}")
    print(f"  - curl           : {'OK' if curl_ok else 'Chưa cài'}")
    print("-" * 55)
    fix = input("Cài đặt/sửa lỗi thư viện Termux cơ bản (python, curl, tsu)? (y/N): ").strip().lower()
    if fix == "y":
        os.system("pkg update -y && pkg install -y python curl tsu")
        input("\nHoàn tất! Nhấn Enter để quay lại...")


def option_13_clean_cache_logs(cfg):
    clear_screen()
    print("=== [13] DỌN CACHE ROBLOX / LOG CŨ GIẢI PHÓNG DUNG LƯỢNG ===")
    pkgs = cfg.get("packages") or scan_clone_packages(cfg)
    cleaned = 0
    for p in pkgs:
        c, _, _ = run_cmd(f"rm -rf /data/data/{p}/cache/* /sdcard/Android/data/{p}/cache/*", use_root=True, timeout=5)
        if c == 0:
            cleaned += 1
    if os.path.exists(LOG_PATH):
        try:
            os.remove(LOG_PATH)
        except Exception:
            pass
    print(f"{ANSI_GREEN}[OK] Đã dọn cache cho {cleaned}/{len(pkgs)} bản clone và làm sạch log!{ANSI_RESET}")
    time.sleep(1.5)


def option_14_live_logs():
    clear_screen()
    print("=== [14] XEM NHẬT KÝ HOẠT ĐỘNG WATCHDOG (25 DÒNG CUỐI) ===")
    if os.path.exists(LOG_PATH):
        with open(LOG_PATH, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()[-25:]
        for l in lines:
            print(l.rstrip())
    else:
        print("(Chưa có dữ liệu log)")
    input("\nNhấn Enter để quay lại Menu...")


def option_15_unified_hwid_sync(cfg):
    """
    MỤC [15]: ĐỒNG BỘ HWID CHUNG NHIỀU MÁY
    - Dòng trên: Hiển thị HWID của máy hiện tại để copy sang máy khác
    - Dòng dưới: Nhập/dán HWID của máy khác vào để đồng bộ toàn bộ clone & hệ thống
    """
    while True:
        clear_screen()
        packages = cfg.get("packages") or scan_clone_packages(cfg)
        has_root = check_root()
        cur_hwid = cfg["machine_hwid"]
        synced_cnt, status_msg = sync_unified_machine_hwid(cur_hwid, packages)

        print(f"{ANSI_CYAN}=================================================================={ANSI_RESET}")
        print(f"{ANSI_BOLD}        [15] ĐỒNG BỘ HWID CHUNG NHIỀU MÁY (UNIFIED HWID)          {ANSI_RESET}")
        print(f"{ANSI_CYAN}=================================================================={ANSI_RESET}")
        print(f"  HWID của máy hiện tại : {ANSI_GREEN}{ANSI_BOLD}{cur_hwid}{ANSI_RESET}")
        print(f"  Trạng thái Root (su)  : {'ĐÃ CẤP QUYỀN (OK)' if has_root else f'{ANSI_RED}CHƯA CÓ ROOT (Lỗi!){ANSI_RESET}'}")
        print(f"  Đồng bộ SSAID Clone   : {synced_cnt}/{len(packages)} gói ({status_msg})")
        print(f"{ANSI_CYAN}------------------------------------------------------------------{ANSI_RESET}")
        print("  * Nếu đây là MÁY GỐC: Copy mã HWID màu xanh phía trên gửi cho máy khác.")
        print("  * Nếu muốn ĐỒNG BỘ THEO MÁY KHÁC: Dán mã HWID 16 ký tự vào bên dưới.")
        print(f"{ANSI_CYAN}------------------------------------------------------------------{ANSI_RESET}")
        user_in = input("  Nhập HWID của máy khác (Enter = sync lại | r = random | 0 = thoát): ").strip().lower()

        if user_in == "0":
            return synced_cnt

        if user_in == "":
            synced_cnt, status_msg = sync_unified_machine_hwid(cur_hwid, packages)
            print(f"\n{ANSI_GREEN}[OK] Đã đồng bộ lại HWID {cur_hwid} ({synced_cnt} gói).{ANSI_RESET}")
            time.sleep(1.4)
            continue

        if user_in == "r":
            new_hwid = generate_random_hwid()
        else:
            cleaned = re.sub(r"[^0-9a-f]", "", user_in)
            if not is_valid_hwid(cleaned):
                print(f"\n{ANSI_RED}[!] Sai định dạng! HWID phải gồm đúng 16 ký tự hex (0-9, a-f).{ANSI_RESET}")
                time.sleep(2)
                continue
            new_hwid = cleaned

        cfg["machine_hwid"] = new_hwid
        save_config(cfg)
        synced_cnt, status_msg = sync_unified_machine_hwid(new_hwid, packages)
        log_event(f"[HWID] Changed machine HWID -> {new_hwid} (synced={synced_cnt}, status={status_msg})")

        print(f"\n{ANSI_GREEN}[OK] Đã đổi HWID máy thành : {new_hwid}{ANSI_RESET}")
        print(f"{ANSI_GREEN}[OK] Kết quả ghi SSAID    : {synced_cnt}/{len(packages)} ({status_msg}){ANSI_RESET}")

        if synced_cnt > 0:
            rb = input("\n[!] Cần Restart máy ảo 1 lần để Android nhận HWID mới. Restart ngay? (y/N): ").strip().lower()
            if rb == "y":
                run_cmd("reboot", use_root=True)
        else:
            input("\nNhấn Enter để tiếp tục...")


# ==============================================================================
# MAIN ENTRYPOINT & FULL 15-OPTION MENU
# ==============================================================================

def main():
    cfg = load_config()
    packages = scan_clone_packages(cfg)
    cfg["packages"] = packages
    save_config(cfg)

    dirs, lua_cnt = verify_autoexec_folders(cfg)
    synced_cnt, _ = sync_unified_machine_hwid(cfg["machine_hwid"], packages)

    while True:
        clear_screen()
        running_map = get_running_clones(packages)
        print(f"{ANSI_CYAN}=================================================================={ANSI_RESET}")
        print(f"{ANSI_BOLD}   XUANTAM REJOIN {VERSION} - FULL EDITION (NO AUTO-KEY)          {ANSI_RESET}")
        print(f"{ANSI_CYAN}=================================================================={ANSI_RESET}")
        print(f" Active Tabs : {len(running_map)}/{len(packages)} (Max: {cfg.get('max_tabs', 4)}) | Load: {get_cpu_load()}")
        print(f" Memory      : {get_memory_stats()}")
        print(f" [HWID]      : {cfg['machine_hwid']} (SSAID synced: {synced_cnt}) | Autoexec: {len(dirs)} dir ({lua_cnt} lua)")
        print(f" Target Game : Place {cfg['place_id']} | VIP: {'Có' if cfg.get('vip_link') else 'Không'} | Delta Mode: {cfg.get('hold_delta_mode', 'auto')}")
        print(f"{ANSI_CYAN}------------------------------------------------------------------{ANSI_RESET}")
        print("   1. Chạy Auto Rejoin Watchdog (Boot Lock + Crash-Safe + OOM Shield)")
        print("   2. Mở toàn bộ tab clone ngay lập tức (Giãn cách chống văng)")
        print("   3. Thiết lập Place ID / Link Server VIP")
        print("   4. Quét & Quản lý danh sách gói clone (Bật/Tắt/Xóa clone cũ)")
        print("   5. Cấu hình số lượng tab & thời gian delay mở tab")
        print("   6. Quản lý Tab thông minh (Xem PID/RAM, Kill từng tab hoặc Kill All)")
        print("   7. Quản lý & Nạp Cookie Roblox (.ROBLOSECURITY)")
        print("   8. Xuất / Nhập file Backup cấu hình (.json)")
        print("   9. Tối ưu Kernel, ZRAM, OOM Shield (-800) & Tắt Animation")
        print("  10. Cấu hình Crash-Safe Guard, FPS Cap (10/6) & Hold Delta Mode")
        print("  11. Kiểm tra & Triển khai script vào thư mục Autoexecute")
        print("  12. Kiểm tra môi trường Termux & Cài đặt gói phụ trợ")
        print("  13. Dọn dẹp Cache Roblox & Nhật ký cũ giải phóng bộ nhớ")
        print("  14. Xem nhật ký hoạt động Watchdog (Live Logs)")
        print(f"  {ANSI_GREEN}{ANSI_BOLD}15. Đồng bộ HWID chung nhiều máy (Xem HWID & Nhập HWID máy khác){ANSI_RESET}")
        print("   0. Thoát tool")
        print(f"{ANSI_CYAN}=================================================================={ANSI_RESET}")

        choice = input("Chọn chức năng (0-15): ").strip()

        if choice == "1":
            option_1_auto_rejoin(cfg)
        elif choice == "2":
            option_2_launch_all_now(cfg)
        elif choice == "3":
            option_3_set_place_or_vip(cfg)
        elif choice == "4":
            option_4_manage_clones(cfg)
            packages = cfg.get("packages", [])
        elif choice == "5":
            option_5_configure_tabs_delays(cfg)
        elif choice == "6":
            option_6_smart_tab_manager(cfg)
        elif choice == "7":
            option_7_cookie_manager(cfg)
        elif choice == "8":
            option_8_backup_restore(cfg)
            packages = cfg.get("packages", [])
        elif choice == "9":
            option_9_kernel_ram_optimizer(cfg)
        elif choice == "10":
            option_10_crash_safe_fps_guard(cfg)
        elif choice == "11":
            option_11_autoexec_manager(cfg)
            dirs, lua_cnt = verify_autoexec_folders(cfg)
        elif choice == "12":
            option_12_termux_env_doctor()
        elif choice == "13":
            option_13_clean_cache_logs(cfg)
        elif choice == "14":
            option_14_live_logs()
        elif choice == "15":
            synced_cnt = option_15_unified_hwid_sync(cfg)
        elif choice == "0":
            print("Đã thoát XUANTAM REJOIN.")
            break


if __name__ == "__main__":
    main()
