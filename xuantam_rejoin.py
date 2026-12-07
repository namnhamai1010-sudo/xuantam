#!/usr/bin/env python3
import os
import sys
import time
import json
import re
import glob
import random
import subprocess
from urllib.parse import urlparse, parse_qs

# ==========================================
# XUANTAM REJON - TERMUX ROOT AUTO REJOIN
# No Key | No Cookie | Offline Local Bridge
# ==========================================

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xuantam_config.json")
CLIENT_LUA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xuantam_client.lua")

# Colors
C_RESET  = "\033[0m"
C_BOLD   = "\033[1m"
C_BLUE   = "\033[94m"
C_CYAN   = "\033[96m"
C_GREEN  = "\033[92m"
C_YELLOW = "\033[93m"
C_RED    = "\033[91m"
C_PURPLE = "\033[95m"
C_GRAY   = "\033[90m"
C_WHITE  = "\033[97m"

DEFAULT_CONFIG = {
    "packages": {},          # { "com.roblox.client": { "link": "...", "place_id": "..." } }
    "check_ui_time": 180,    # Timeout (giây) chờ executor load heartbeat
    "launch_delay": 15,      # Delay (giây) giữa mỗi lần mở tab
    "loop_interval": 8,      # Chu kỳ quét trạng thái (giây)
    "auto_clear_cache": True,
    "mask_username": True,
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in DEFAULT_CONFIG.items():
                if k not in data:
                    data[k] = v
            return data
        except Exception:
            pass
    return json.loads(json.dumps(DEFAULT_CONFIG))

def save_config(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"{C_RED}[!] Lỗi lưu config: {e}{C_RESET}")

def run_cmd(cmd):
    try:
        res = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=15)
        return res.stdout.strip()
    except Exception:
        return ""

def check_root():
    uid = run_cmd("id -u")
    return uid == "0"

def clear_screen():
    os.system("clear")

def print_banner():
    banner = f"""{C_BLUE}{C_BOLD}
█ █ █ █ ▄▀▄ █▄ █ ▀█▀ ▄▀▄ █▄ ▄█   █▀▄ █▀▀   █ ▄▀▄ █▄ █
▄▀▄ █▄█ █▀█ █ ▀█  █  █▀█ █ ▀ █   █▀▄ █▀▀ ▄ █ █ █ █ ▀█
▀ ▀  ▀  ▀ ▀ ▀  ▀  ▀  ▀ ▀ ▀   ▀   ▀ ▀ ▀▀▀ ▀▄▀  ▀  ▀  ▀{C_RESET}"""
    print(banner)

def print_status_header(cfg):
    pkg_count = len(cfg.get("packages", {}))
    ui_time = cfg.get("check_ui_time", 180)
    delay = cfg.get("launch_delay", 15)
    cache_st = f"{C_GREEN}Enable{C_RESET}" if cfg.get("auto_clear_cache") else f"{C_RED}Disable{C_RESET}"
    print(f"{C_GREEN}Check executor method: {C_CYAN}Local Bridge (No Server){C_RESET}")
    print(f"{C_GREEN}Key / Cookie system: {C_YELLOW}Disabled (Free Offline){C_RESET}")
    print(f"{C_GREEN}Selected packages: {C_WHITE}{pkg_count}{C_RESET}")
    print(f"{C_GREEN}Check UI time: {C_YELLOW}{ui_time}s{C_RESET}")
    print(f"{C_GREEN}Launch delay: {C_YELLOW}{delay}s{C_RESET}")
    print(f"{C_GREEN}Auto clear cache: {cache_st}")

def get_cpu_ram():
    # Đọc RAM từ /proc/meminfo
    ram_pct = 0.0
    try:
        mem_total = 0
        mem_avail = 0
        with open("/proc/meminfo", "r") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    mem_total = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    mem_avail = int(line.split()[1])
        if mem_total > 0:
            ram_pct = round(((mem_total - mem_avail) / mem_total) * 100.0, 1)
    except Exception:
        pass

    # Đọc CPU từ /proc/stat
    cpu_pct = 0.0
    try:
        def read_cpu():
            with open("/proc/stat", "r") as f:
                parts = [float(x) for x in f.readline().split()[1:8]]
            idle = parts[3] + parts[4]
            total = sum(parts)
            return idle, total
        i1, t1 = read_cpu()
        time.sleep(0.15)
        i2, t2 = read_cpu()
        dt = t2 - t1
        if dt > 0:
            cpu_pct = round((1.0 - (i2 - i1) / dt) * 100.0, 2)
    except Exception:
        pass
    return cpu_pct, ram_pct

def get_installed_roblox_packages():
    out = run_cmd("pm list packages | grep -i roblox")
    pkgs = []
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("package:"):
            pkg = line.split(":", 1)[1].strip()
            if pkg:
                pkgs.append(pkg)
    return sorted(pkgs)

def parse_server_link(raw_input):
    raw = raw_input.strip()
    if not raw:
        return None, None
    # Nếu chỉ nhập Place ID (số)
    if raw.isdigit():
        return raw, f"roblox://placeId={raw}"
    # Nếu đã là roblox://
    if raw.startswith("roblox://"):
        m = re.search(r"placeId=(\d+)", raw)
        pid = m.group(1) if m else "0"
        return pid, raw
    # Link https://www.roblox.com/games/<placeId>/...?privateServerLinkCode=<code>
    m_place = re.search(r"roblox\.com/games/(\d+)", raw)
    parsed = urlparse(raw)
    qs = parse_qs(parsed.query)
    link_code = qs.get("privateServerLinkCode", [None])[0] or qs.get("linkCode", [None])[0]
    if m_place:
        pid = m_place.group(1)
        if link_code:
            return pid, f"roblox://placeId={pid}&linkCode={link_code}"
        return pid, f"roblox://placeId={pid}"
    # Link dạng /share?code=...&type=Server
    if "roblox.com/share" in raw:
        return "share", raw
    return "custom", raw

def get_package_user_info(pkg):
    """Đọc UserId & Username của package từ appStorage.json (cần Root)"""
    storage_paths = [
        f"/data/data/{pkg}/files/appData/LocalStorage/appStorage.json",
        f"/data/user/0/{pkg}/files/appData/LocalStorage/appStorage.json",
    ]
    for sp in storage_paths:
        if os.path.exists(sp):
            try:
                with open(sp, "r", encoding="utf-8", errors="ignore") as f:
                    data = json.load(f)
                uid = str(data.get("UserId", "")).strip()
                uname = str(data.get("Username", "")).strip()
                if uid and uid != "-1" and uid != "0":
                    return uid, uname
            except Exception:
                pass
    return "", ""

def mask_name(name, do_mask=True):
    if not name:
        return "Unknown"
    if not do_mask or len(name) <= 4:
        return name
    return "***" + name[-4:]

def find_heartbeat(uid):
    """Tìm file heartbeat.json của UserId trong thư mục Workspace của các Executor"""
    if not uid:
        return None
    search_roots = [
        "/sdcard",
        "/storage/emulated/0",
        "/data/media/0",
    ]
    for root in search_roots:
        pattern = os.path.join(root, "*", "Workspace", "oc_bridge", str(uid), "heartbeat.json")
        matches = glob.glob(pattern)
        if not matches:
            pattern2 = os.path.join(root, "*", "workspace", "oc_bridge", str(uid), "heartbeat.json")
            matches = glob.glob(pattern2)
        if matches:
            # Lấy file mới nhất
            matches.sort(key=lambda p: os.path.getmtime(p), reverse=True)
            try:
                with open(matches[0], "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
    return None

def is_pkg_running(pkg):
    out = run_cmd(f"pidof {pkg}")
    return bool(out.strip())

def launch_package(pkg, deep_link, clear_cache=False):
    run_cmd(f"am force-stop {pkg}")
    time.sleep(0.6)
    if clear_cache:
        run_cmd(f"rm -rf /data/data/{pkg}/cache/* /data/user/0/{pkg}/cache/*")
    # Mở app trước để khởi tạo tiến trình sạch
    run_cmd(f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1")
    time.sleep(2.0)
    if deep_link:
        safe_uri = deep_link.replace('"', '\\"')
        run_cmd(f'am start -a android.intent.action.VIEW -d "{safe_uri}" -p {pkg}')

def randomize_android_id():
    new_id = "".join(random.choices("0123456789abcdef", k=16))
    run_cmd(f"settings put secure android_id {new_id}")
    return new_id

def deploy_lua_to_executors():
    if not os.path.exists(CLIENT_LUA_FILE):
        print(f"{C_RED}[!] Không tìm thấy file {CLIENT_LUA_FILE} cạnh script Python!{C_RESET}")
        return 0
    bases = ["/sdcard", "/storage/emulated/0"]
    exec_names = ["Delta", "Codex", "Arceus X", "Fluxus", "Hydrogen", "Vegax", "Cryptic", "Evon"]
    copied = 0
    seen_dirs = set()
    for b in bases:
        for en in exec_names:
            for sub in ["Autoexec", "autoexec", "AutoExec"]:
                target_dir = os.path.join(b, en, sub)
                if os.path.isdir(target_dir):
                    real_d = os.path.realpath(target_dir)
                    if real_d not in seen_dirs:
                        seen_dirs.add(real_d)
                        dst = os.path.join(target_dir, "xuantam_client.lua")
                        run_cmd(f'cp -f "{CLIENT_LUA_FILE}" "{dst}"')
                        print(f"{C_GREEN}[+] Đã chép xuantam_client.lua -> {dst}{C_RESET}")
                        copied += 1
    return copied

# ==========================================
# MENU ACTIONS
# ==========================================

def menu_select_packages(cfg):
    pkgs = get_installed_roblox_packages()
    if not pkgs:
        print(f"\n{C_RED}[!] Không tìm thấy package Roblox nào trên máy!{C_RESET}")
        input("Nhấn Enter để quay lại...")
        return
    print(f"\n{C_CYAN}Danh sách package Roblox tìm thấy:{C_RESET}")
    for idx, p in enumerate(pkgs, 1):
        uid, uname = get_package_user_info(p)
        u_str = f" ({uname})" if uname else ""
        mark = f"{C_GREEN}[Đã chọn]{C_RESET}" if p in cfg["packages"] else ""
        print(f"  {C_YELLOW}{idx}.{C_RESET} {p}{C_GRAY}{u_str}{C_RESET} {mark}")

    sel = input(f"\n{C_WHITE}Nhập số thứ tự package muốn chọn (vd: 1,2,3 hoặc all): {C_RESET}").strip()
    if not sel:
        return
    chosen = []
    if sel.lower() == "all":
        chosen = pkgs
    else:
        for part in sel.split(","):
            part = part.strip()
            if part.isdigit():
                i = int(part) - 1
                if 0 <= i < len(pkgs):
                    chosen.append(pkgs[i])
    if not chosen:
        print(f"{C_RED}[!] Lựa chọn không hợp lệ.{C_RESET}")
        time.sleep(1.2)
        return

    mode = input(f"{C_WHITE}Dùng chung 1 link cho tất cả (1) hay nhập riêng từng acc (2)? [1/2]: {C_RESET}").strip()
    if mode == "2":
        for p in chosen:
            raw_link = input(f"  Link/PlaceID cho {C_CYAN}{p}{C_RESET}: ").strip()
            pid, dlink = parse_server_link(raw_link)
            if dlink:
                cfg["packages"][p] = {"place_id": pid, "link": dlink, "raw": raw_link}
    else:
        raw_link = input(f"{C_WHITE}Nhập Link Private Server hoặc Place ID: {C_RESET}").strip()
        pid, dlink = parse_server_link(raw_link)
        if dlink:
            for p in chosen:
                cfg["packages"][p] = {"place_id": pid, "link": dlink, "raw": raw_link}
    save_config(cfg)
    print(f"{C_GREEN}[✓] Đã lưu cấu hình cho {len(chosen)} package!{C_RESET}")
    time.sleep(1.2)

def menu_auto_select_all(cfg):
    pkgs = get_installed_roblox_packages()
    if not pkgs:
        print(f"\n{C_RED}[!] Không tìm thấy package Roblox nào!{C_RESET}")
        time.sleep(1.5)
        return
    raw_link = input(f"\n{C_WHITE}Nhập 1 Link Server / Place ID áp dụng cho toàn bộ {len(pkgs)} package: {C_RESET}").strip()
    pid, dlink = parse_server_link(raw_link)
    if not dlink:
        print(f"{C_RED}[!] Link không hợp lệ!{C_RESET}")
        time.sleep(1.2)
        return
    cfg["packages"] = {}
    for p in pkgs:
        cfg["packages"][p] = {"place_id": pid, "link": dlink, "raw": raw_link}
    save_config(cfg)
    print(f"{C_GREEN}[✓] Đã gán toàn bộ {len(pkgs)} package vào server!{C_RESET}")
    time.sleep(1.2)

def menu_list_selected(cfg):
    print(f"\n{C_CYAN}=== Danh sách Package đã cấu hình ==={C_RESET}")
    if not cfg["packages"]:
        print(f"{C_GRAY}  (Chưa có package nào được chọn){C_RESET}")
    else:
        for idx, (pkg, info) in enumerate(cfg["packages"].items(), 1):
            uid, uname = get_package_user_info(pkg)
            u_disp = uname if uname else "Chưa đăng nhập / Chưa rõ"
            print(f"  {C_YELLOW}{idx}.{C_RESET} {C_GREEN}{pkg}{C_RESET} | Acc: {C_WHITE}{u_disp}{C_RESET} | Place: {C_CYAN}{info.get('place_id')}{C_RESET}")
    input(f"\n{C_GRAY}Nhấn Enter để quay lại...{C_RESET}")

def menu_open_all_tabs(cfg):
    if not cfg["packages"]:
        print(f"\n{C_RED}[!] Chưa chọn package nào! Hãy chọn ở mục 3 hoặc 5 trước.{C_RESET}")
        time.sleep(1.5)
        return
    delay = cfg.get("launch_delay", 15)
    print(f"\n{C_CYAN}[*] Đang mở lần lượt {len(cfg['packages'])} tab Roblox (delay {delay}s)...{C_RESET}")
    for idx, (pkg, info) in enumerate(cfg["packages"].items(), 1):
        print(f"  [{idx}/{len(cfg['packages'])}] Launching {C_GREEN}{pkg}{C_RESET}...")
        launch_package(pkg, info.get("link", ""), cfg.get("auto_clear_cache", True))
        if idx < len(cfg["packages"]):
            time.sleep(delay)
    print(f"{C_GREEN}[✓] Đã mở xong tất cả các tab!{C_RESET}")
    time.sleep(1.5)

def menu_configuration(cfg):
    while True:
        clear_screen()
        print_banner()
        print(f"\n{C_PURPLE}{C_BOLD}=== CONFIGURATION (XUANTAM REJON) ==={C_RESET}")
        print(f"  {C_YELLOW}1.{C_RESET} Check UI time (hiện tại: {C_CYAN}{cfg.get('check_ui_time', 180)}s{C_RESET})")
        print(f"  {C_YELLOW}2.{C_RESET} Delay mở giữa các tab (hiện tại: {C_CYAN}{cfg.get('launch_delay', 15)}s{C_RESET})")
        print(f"  {C_YELLOW}3.{C_RESET} Tự động xóa cache khi rejoin (hiện tại: {C_CYAN}{cfg.get('auto_clear_cache')}{C_RESET})")
        print(f"  {C_YELLOW}4.{C_RESET} Ẩn bớt tên nhân vật *** (hiện tại: {C_CYAN}{cfg.get('mask_username')}{C_RESET})")
        print(f"  {C_YELLOW}5.{C_RESET} Xóa toàn bộ danh sách package đã chọn")
        print(f"  {C_RED}0.{C_RESET} Quay lại menu chính")
        ch = input(f"\n{C_PURPLE}Chọn mục: {C_RESET}").strip()
        if ch == "1":
            val = input("Nhập số giây Check UI time (khuyên dùng 150-240): ").strip()
            if val.isdigit() and int(val) >= 30:
                cfg["check_ui_time"] = int(val)
                save_config(cfg)
        elif ch == "2":
            val = input("Nhập số giây delay giữa các tab (khuyên dùng 10-25): ").strip()
            if val.isdigit() and int(val) >= 2:
                cfg["launch_delay"] = int(val)
                save_config(cfg)
        elif ch == "3":
            cfg["auto_clear_cache"] = not cfg.get("auto_clear_cache", True)
            save_config(cfg)
        elif ch == "4":
            cfg["mask_username"] = not cfg.get("mask_username", True)
            save_config(cfg)
        elif ch == "5":
            cfg["packages"] = {}
            save_config(cfg)
            print(f"{C_GREEN}Đã reset danh sách package!{C_RESET}")
            time.sleep(1)
        elif ch == "0":
            break

# ==========================================
# AUTO REJOIN WATCHDOG LOOP
# ==========================================

def start_auto_rejoin(cfg, use_bypass=False):
    if not cfg["packages"]:
        print(f"\n{C_RED}[!] Chưa có package nào được cấu hình! Hãy chọn mục 3 hoặc 5 trước.{C_RESET}")
        time.sleep(1.8)
        return

    if use_bypass:
        new_aid = randomize_android_id()
        print(f"{C_YELLOW}[*] Bypass Mode: Đã đổi Android ID sang {new_id}{C_RESET}")
        time.sleep(1.0)

    state = {}
    now = time.time()
    delay = cfg.get("launch_delay", 15)
    for idx, pkg in enumerate(cfg["packages"].keys()):
        uid, uname = get_package_user_info(pkg)
        state[pkg] = {
            "uid": uid,
            "username": uname,
            "status": f"Waiting turn to launch ({idx * delay}s)...",
            "color": C_YELLOW,
            "next_launch_at": now + (idx * delay),
            "launched_at": 0,
            "last_hb_ts": 0,
            "zero_fps_streak": 0,
        }

    logs = []
    def add_log(msg):
        ts_str = time.strftime("%H:%M:%S")
        logs.append(f"{C_GRAY}[{ts_str}]{C_RESET} {msg}")
        if len(logs) > 12:
            logs.pop(0)

    add_log(f"{C_GREEN}Bắt đầu giám sát {len(state)} tài khoản (Nhấn Ctrl+C để dừng)...{C_RESET}")
    ui_timeout = cfg.get("check_ui_time", 180)
    do_mask = cfg.get("mask_username", True)

    try:
        while True:
            now = time.time()
            cpu_pct, ram_pct = get_cpu_ram()

            for pkg, info in cfg["packages"].items():
                st = state[pkg]
                # Cập nhật lại uid/username nếu trước đó chưa đọc được
                if not st["uid"] or not st["username"]:
                    u_id, u_nm = get_package_user_info(pkg)
                    if u_id:
                        st["uid"] = u_id
                    if u_nm:
                        st["username"] = u_nm

                # Đang chờ tới lượt mở lần đầu
                if st["launched_at"] == 0:
                    rem = int(st["next_launch_at"] - now)
                    if rem > 0:
                        st["status"] = f"Waiting turn to launch ({rem}s)..."
                        st["color"] = C_YELLOW
                        continue
                    else:
                        st["status"] = "Initializing..."
                        st["color"] = C_CYAN
                        st["launched_at"] = now
                        st["zero_fps_streak"] = 0
                        add_log(f"Launching {C_CYAN}{pkg}{C_RESET} ({mask_name(st['username'], do_mask)})")
                        launch_package(pkg, info.get("link", ""), cfg.get("auto_clear_cache", True))
                        continue

                # Kiểm tra tiến trình còn sống không
                running = is_pkg_running(pkg)
                if not running:
                    st["status"] = "Crashed / Closed - Rejoining..."
                    st["color"] = C_RED
                    st["launched_at"] = now
                    st["zero_fps_streak"] = 0
                    if use_bypass:
                        randomize_android_id()
                    add_log(f"{C_RED}[!] {pkg} bị tắt đột ngột -> Đang mở lại...{C_RESET}")
                    launch_package(pkg, info.get("link", ""), cfg.get("auto_clear_cache", True))
                    continue

                # Kiểm tra heartbeat.json từ xuantam_client.lua
                hb = find_heartbeat(st["uid"])
                elapsed_since_launch = now - st["launched_at"]

                if hb and isinstance(hb, dict):
                    if hb.get("username"):
                        st["username"] = str(hb.get("username"))
                    hb_ts = float(hb.get("ts", 0))
                    age = now - hb_ts
                    err_prompt = hb.get("error_prompt", False)
                    err_code = str(hb.get("error_code", "")).strip()
                    fps = hb.get("fps")
                    ping = hb.get("ping_ms")

                    # Chỉ xét heartbeat thuộc phiên chạy hiện tại (sau lúc launch - 5s)
                    if hb_ts >= (st["launched_at"] - 5):
                        if err_prompt or err_code:
                            code_lbl = err_code if err_code else "DISCONNECT"
                            st["status"] = f"Error ({code_lbl}) - Rejoining..."
                            st["color"] = C_RED
                            st["launched_at"] = now
                            st["zero_fps_streak"] = 0
                            if use_bypass:
                                randomize_android_id()
                            add_log(f"{C_RED}[!] {mask_name(st['username'], do_mask)} dính lỗi {code_lbl} -> Rejoin!{C_RESET}")
                            launch_package(pkg, info.get("link", ""), cfg.get("auto_clear_cache", True))
                            continue

                        if age > 45:
                            st["status"] = f"Frozen ({int(age)}s) - Rejoining..."
                            st["color"] = C_RED
                            st["launched_at"] = now
                            add_log(f"{C_RED}[!] {mask_name(st['username'], do_mask)} treo heartbeat {int(age)}s -> Rejoin!{C_RESET}")
                            launch_package(pkg, info.get("link", ""), cfg.get("auto_clear_cache", True))
                            continue

                        if fps == 0:
                            st["zero_fps_streak"] += 1
                        else:
                            st["zero_fps_streak"] = 0

                        if st["zero_fps_streak"] >= 5:
                            st["status"] = "0 FPS Freeze - Rejoining..."
                            st["color"] = C_RED
                            st["launched_at"] = now
                            st["zero_fps_streak"] = 0
                            add_log(f"{C_RED}[!] {mask_name(st['username'], do_mask)} đứng hình 0 FPS -> Rejoin!{C_RESET}")
                            launch_package(pkg, info.get("link", ""), cfg.get("auto_clear_cache", True))
                            continue

                        fps_txt = f"{fps} FPS" if fps is not None else "OK"
                        ping_txt = f" | {ping}ms" if ping is not None else ""
                        st["status"] = f"Joined ({fps_txt}{ping_txt})"
                        st["color"] = C_GREEN
                        continue

                # Chưa có heartbeat mới
                if elapsed_since_launch > ui_timeout:
                    st["status"] = f"Timeout ({ui_timeout}s) - Relaunching..."
                    st["color"] = C_RED
                    st["launched_at"] = now
                    if use_bypass:
                        randomize_android_id()
                    add_log(f"{C_YELLOW}Executor did not load within {ui_timeout}s for {pkg} -> Relaunching...{C_RESET}")
                    launch_package(pkg, info.get("link", ""), cfg.get("auto_clear_cache", True))
                else:
                    st["status"] = f"Initializing ({int(elapsed_since_launch)}s)..."
                    st["color"] = C_CYAN

            # Vẽ giao diện Dashboard giống ảnh
            clear_screen()
            print_banner()
            print_status_header(cfg)
            print(f"{C_WHITE}{C_BOLD}        CPU: {cpu_pct}% | RAM: {ram_pct}%{C_RESET}")

            w_pkg, w_usr, w_sts = 20, 14, 28
            top_b = f"┌{'─'*w_pkg}┬{'─'*w_usr}┬{'─'*w_sts}┐"
            mid_b = f"├{'─'*w_pkg}┼{'─'*w_usr}┼{'─'*w_sts}┤"
            bot_b = f"└{'─'*w_pkg}┴{'─'*w_usr}┴{'─'*w_sts}┘"

            print(C_GRAY + top_b + C_RESET)
            print(
                f"{C_GRAY}│{C_RESET} {C_PURPLE}{'Package':<{w_pkg-2}}{C_RESET} "
                f"{C_GRAY}│{C_RESET} {C_PURPLE}{'Username':<{w_usr-2}}{C_RESET} "
                f"{C_GRAY}│{C_RESET} {C_PURPLE}{'Status':<{w_sts-2}}{C_RESET} {C_GRAY}│{C_RESET}"
            )
            print(C_GRAY + mid_b + C_RESET)

            for pkg, st in state.items():
                p_disp = (pkg[:w_pkg-4] + "..") if len(pkg) > w_pkg - 2 else pkg
                u_raw = mask_name(st["username"], do_mask)
                u_disp = (u_raw[:w_usr-4] + "..") if len(u_raw) > w_usr - 2 else u_raw
                s_raw = st["status"]
                s_disp = (s_raw[:w_sts-4] + "..") if len(s_raw) > w_sts - 2 else s_raw
                col = st["color"]
                print(
                    f"{C_GRAY}│{C_RESET} {C_CYAN}{p_disp:<{w_pkg-2}}{C_RESET} "
                    f"{C_GRAY}│{C_RESET} {C_GREEN}{u_disp:<{w_usr-2}}{C_RESET} "
                    f"{C_GRAY}│{C_RESET} {col}{s_disp:<{w_sts-2}}{C_RESET} {C_GRAY}│{C_RESET}"
                )
            print(C_GRAY + bot_b + C_RESET)

            print("")
            for lg in logs:
                print(lg)

            time.sleep(cfg.get("loop_interval", 8))

    except KeyboardInterrupt:
        print(f"\n{C_YELLOW}[*] Đã dừng Auto Rejoin. Quay lại menu chính...{C_RESET}")
        time.sleep(1.2)

# ==========================================
# MAIN TUI MENU
# ==========================================

def main():
    if not check_root():
        print(f"{C_RED}[!] Tool cần quyền ROOT! Hãy chạy bằng lệnh: su -c 'python3 xuantam_rejoin.py'{C_RESET}")
        sys.exit(1)

    cfg = load_config()
    while True:
        clear_screen()
        print_banner()
        print_status_header(cfg)
        print(f"\n           {C_YELLOW}{C_BOLD}⚡ XUANTAM REJON Menu{C_RESET}")

        w = 56
        print(f"{C_GRAY}┌{'─'*w}┐{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_BLUE}— Auto Rejoin —{C_RESET}{' '*(w-17)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}1{C_RESET}  {C_GREEN}Start auto rejoin{C_RESET}{' '*(w-22)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}2{C_RESET}  {C_GREEN}Start auto rejoin with bypass{C_RESET}{' '*(w-34)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}├{'─'*w}┤{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_BLUE}— Server Setup —{C_RESET}{' '*(w-18)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}3{C_RESET}  {C_GREEN}Select packages & assign server link{C_RESET}{' '*(w-41)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}4{C_RESET}  {C_GREEN}List selected packages{C_RESET}{' '*(w-27)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}5{C_RESET}  {C_GREEN}Auto-select all Roblox packages with one link{C_RESET}{' '*(w-50)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}├{'─'*w}┤{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_BLUE}— Tabs —{C_RESET}{' '*(w-10)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}6{C_RESET}  {C_GREEN}Open all Roblox tabs{C_RESET}{' '*(w-25)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}├{'─'*w}┤{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_BLUE}— System —{C_RESET}{' '*(w-12)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}7{C_RESET}  {C_GREEN}Set Random Android ID{C_RESET}{' '*(w-26)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}8{C_RESET}  {C_GREEN}Install xuantam_client.lua to Executor autoexec{C_RESET}{' '*(w-52)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}├{'─'*w}┤{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}9{C_RESET}  {C_YELLOW}0 Configuration{C_RESET}{' '*(w-20)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}│{C_RESET}  {C_RED}10{C_RESET} {C_RED}Exit{C_RESET}{' '*(w-9)}{C_GRAY}│{C_RESET}")
        print(f"{C_GRAY}└{'─'*w}┘{C_RESET}")

        choice = input(f"\n{C_PURPLE}{C_BOLD}Enter choice: {C_RESET}").strip()
        if choice == "1":
            start_auto_rejoin(cfg, use_bypass=False)
        elif choice == "2":
            start_auto_rejoin(cfg, use_bypass=True)
        elif choice == "3":
            menu_select_packages(cfg)
        elif choice == "4":
            menu_list_selected(cfg)
        elif choice == "5":
            menu_auto_select_all(cfg)
        elif choice == "6":
            menu_open_all_tabs(cfg)
        elif choice == "7":
            aid = randomize_android_id()
            print(f"\n{C_GREEN}[✓] Đã đổi Android ID mới: {C_YELLOW}{aid}{C_RESET}")
            time.sleep(1.5)
        elif choice == "8":
            cnt = deploy_lua_to_executors()
            if cnt == 0:
                print(f"{C_YELLOW}[!] Không tự tìm thấy thư mục autoexec, hãy chép thủ công xuantam_client.lua vào thư mục autoexec của Executor.{C_RESET}")
            time.sleep(2.0)
        elif choice in ("9", "0"):
            menu_configuration(cfg)
        elif choice == "10":
            print(f"{C_CYAN}Tạm biệt!{C_RESET}")
            break

if __name__ == "__main__":
    main()
