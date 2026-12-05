#!/usr/bin/env python3
# XUANTAM REJON v2.6 (Fix 20m Kick on No-3D + Dark Overlay + Noka Autoexec)
import sys
import glob

for _p in glob.glob("/data/data/com.termux/files/usr/lib/python*/site-packages"):
    if _p not in sys.path:
        sys.path.append(_p)
for _p in glob.glob("/data/data/com.termux/files/usr/local/lib/python*/site-packages"):
    if _p not in sys.path:
        sys.path.append(_p)

import json
import os
import re
import select
import shlex
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import urllib.parse

try:
    import termios
    import tty
    HAS_TTY = sys.stdin.isatty()
except Exception:
    HAS_TTY = False

try:
    import requests
except ImportError:
    os.system("pip install --break-system-packages --no-cache-dir requests >/dev/null 2>&1 || pkg install -y python-requests >/dev/null 2>&1")
    import requests

C_CYAN   = "\033[96m"
C_GREEN  = "\033[92m"
C_YELLOW = "\033[93m"
C_RED    = "\033[91m"
C_WHITE  = "\033[97m"
C_BOLD   = "\033[1m"
C_DIM    = "\033[2m"
C_RESET  = "\033[0m"

APP_NAME    = "XUANTAM REJON"
APP_VERSION = "v2.6 No-20m"

CHROME_EPOCH_OFFSET       = 11644473600
COOKIE_TTL_DAYS           = 365
ROBLOX_PREFS_USER_KEYS    = ("userid_long", "username", "displayName", "under13")
ROBLOX_DISCONNECT_CODES   = ("260", "261", "262", "264", "266", "267", "268", "272", "273", "274", "275", "277", "278", "279", "529")
LAUNCH_GRACE_SECONDS      = 120
OFFLINE_STRIKES_TO_REJOIN = 10
ROBLOX_HTTP_UA            = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36"

DELTA_ROOT_DIR            = "/sdcard/Delta"
DELTA_PRIMARY_AUTOEXEC    = "/sdcard/Delta/Autoexecute"
DELTA_WORKSPACE_DIR       = "/sdcard/Delta/Workspace"
OC_BRIDGE_SUBDIR          = "oc_bridge"

TAB_OVERLAY_FILENAME      = "xuantam_tabname.lua"
CONSOLE_BRIDGE_FILENAME   = "xuantam_local_bridge.lua"
PS99_TRACKER_FILENAME     = "xuantam_ps99_track.lua"
HEADLESS_RAM_FILENAME     = "xuantam_headless_ram.lua"
ANTIAFK_FILENAME          = "xuantam_antiafk.lua"
PS99_UNIVERSE_ID          = 3317771874

EXCLUDED_CONTAINER_KEYWORDS = (
    "vmos", "redfinger", "ugphone", "cloudphone", "90phone",
    "parallel.space", "parallelspace", "dualspace", "dualaid",
    "multiaccount", "multispace", "multiplex", "virtualapp",
    "virtualxposed", "virtualphone", "phonegaga", "genymotion",
    "noxplayer", "bignox", "ldplayer", "bluestacks", "microvirt",
    "memu", "leapdroid", "termux", "roblox.repair",
)

ROBLOX_CLIENT_KEYWORDS = (
    "roblox", "delta", "arceus", "codex", "fluxus",
    "hydrogen", "vega", "trigon", "evon", "noka",
)

ANTIAFK_LUA = r"""-- Managed by XUANTAM REJON v2.6: Anti-AFK xuyên màn đen / No-3D
local env = (getgenv and getgenv()) or _G
local runId = (env.__XT_ANTIAFK_RUN or 0) + 1
env.__XT_ANTIAFK_RUN = runId
env.XuantamAntiAFK = true

if env.__XT_ANTIAFK_CONNS then
    for _, c in ipairs(env.__XT_ANTIAFK_CONNS) do
        pcall(function() c:Disconnect() end)
    end
end

task.spawn(function()
    local Players = game:GetService("Players")
    local RunService = game:GetService("RunService")
    local VirtualUser = game:GetService("VirtualUser")
    local okVIM, VirtualInputManager = pcall(function()
        return game:GetService("VirtualInputManager")
    end)

    local LocalPlayer = Players.LocalPlayer
    while not LocalPlayer do
        Players.PlayerAdded:Wait()
        LocalPlayer = Players.LocalPlayer
    end

    local intervalSec = 180

    local function sendActivityPulse()
        if not env.XuantamAntiAFK or env.__XT_ANTIAFK_RUN ~= runId then return end

        -- Nhả 3D 0.25s để Android SurfaceView nhận sự kiện đầu vào reset mốc 20p
        local wasNo3D = (env.__XT_NO3D_ENABLED == true)
        if wasNo3D then
            pcall(function() RunService:Set3dRenderingEnabled(true) end)
            task.wait(0.12)
        end

        pcall(function()
            local cam = workspace.CurrentCamera
            local cf = cam and cam.CFrame or CFrame.new()
            VirtualUser:CaptureController()
            VirtualUser:Button2Down(Vector2.new(1, 1), cf)
            task.wait(0.06)
            VirtualUser:Button2Up(Vector2.new(1, 1), cf)
        end)

        if type(mouse1click) == "function" then
            pcall(mouse1click)
        end
        if type(keypress) == "function" and type(keyrelease) == "function" then
            pcall(function()
                keypress(0x20)
                task.wait(0.05)
                keyrelease(0x20)
            end)
        elseif okVIM and VirtualInputManager then
            pcall(function()
                VirtualInputManager:SendKeyEvent(true, Enum.KeyCode.Space, false, game)
                task.wait(0.05)
                VirtualInputManager:SendKeyEvent(false, Enum.KeyCode.Space, false, game)
            end)
        end

        pcall(function()
            local char = LocalPlayer.Character
            local hrp = char and char:FindFirstChild("HumanoidRootPart")
            local hum = char and char:FindFirstChildOfClass("Humanoid")
            if hrp and hum and hum.Health > 0 then
                local origin = hrp.CFrame
                hrp.CFrame = origin * CFrame.new(0.25, 0, 0)
                task.wait(0.1)
                hrp.CFrame = origin
            end
        end)

        if wasNo3D then
            task.wait(0.08)
            pcall(function() RunService:Set3dRenderingEnabled(false) end)
        end
    end

    local function unhookIdled()
        if getconnections then
            for _, conn in pairs(getconnections(LocalPlayer.Idled)) do
                pcall(function()
                    if conn.Disable then
                        conn:Disable()
                    elseif conn.Disconnect then
                        conn:Disconnect()
                    end
                end)
            end
        end
    end

    unhookIdled()

    env.__XT_ANTIAFK_CONNS = {
        LocalPlayer.Idled:Connect(function()
            if env.XuantamAntiAFK and env.__XT_ANTIAFK_RUN == runId then
                sendActivityPulse()
            end
        end),
        LocalPlayer.CharacterAdded:Connect(function()
            task.wait(1)
            if env.XuantamAntiAFK and env.__XT_ANTIAFK_RUN == runId then
                unhookIdled()
            end
        end),
    }

    task.delay(25, sendActivityPulse)

    while env.__XT_ANTIAFK_RUN == runId do
        task.wait(intervalSec)
        if env.XuantamAntiAFK and env.__XT_ANTIAFK_RUN == runId then
            sendActivityPulse()
        end
    end
end)
"""

TAB_OVERLAY_LUA = r"""-- Managed by XUANTAM REJON v2.6
if getgenv and getgenv().__XT_TAB_OVERLAY then return end
if getgenv then getgenv().__XT_TAB_OVERLAY = true end

task.spawn(function()
    local Players = game:GetService("Players")
    local CoreGui = game:GetService("CoreGui")
    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    local parentGui = (gethui and gethui()) or CoreGui
    local old = parentGui:FindFirstChild("XuantamTabLabel")
    if old then old:Destroy() end

    local sg = Instance.new("ScreenGui")
    sg.Name = "XuantamTabLabel"
    sg.ResetOnSpawn = false
    sg.IgnoreGuiInset = true
    sg.DisplayOrder = 999999
    sg.Parent = parentGui

    local lbl = Instance.new("TextLabel")
    lbl.Name = "AccountName"
    lbl.Size = UDim2.new(0, 165, 0, 18)
    lbl.Position = UDim2.new(0.5, -82, 0, 2)
    lbl.BackgroundColor3 = Color3.fromRGB(10, 14, 20)
    lbl.BackgroundTransparency = 0.2
    lbl.BorderSizePixel = 0
    lbl.Font = Enum.Font.GothamBold
    lbl.TextSize = 10
    lbl.TextColor3 = Color3.fromRGB(100, 245, 175)
    lbl.TextTruncate = Enum.TextTruncate.AtEnd
    lbl.Text = "[XT] " .. lp.Name
    lbl.Parent = sg
end)
"""

CONSOLE_BRIDGE_LUA = r"""-- Managed by XUANTAM REJON v2.6: Heartbeat nội bộ chống rejoin oan
local BRIDGE_VER = 3
if getgenv and getgenv().__XT_LOCAL_BRIDGE_VER == BRIDGE_VER then return end
if getgenv then getgenv().__XT_LOCAL_BRIDGE_VER = BRIDGE_VER end

task.spawn(function()
    local Players = game:GetService("Players")
    local HttpService = game:GetService("HttpService")
    local RunService = game:GetService("RunService")
    local GuiService = game:GetService("GuiService")

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end
    if not writefile then return end

    local uid = tostring(lp.UserId)
    local unameLow = string.lower(lp.Name)
    local rootDir = "oc_bridge"
    local acctDir = rootDir .. "/" .. uid
    if isfolder and makefolder then
        if not isfolder(rootDir) then pcall(makefolder, rootDir) end
        if not isfolder(acctDir) then pcall(makefolder, acctDir) end
    end

    local hbPath = acctDir .. "/heartbeat.json"
    local namePath = rootDir .. "/user_" .. unameLow .. ".json"
    local dtSample = 0.2

    RunService.Heartbeat:Connect(function(dt)
        if dt and dt > 0 then
            dtSample = dtSample * 0.85 + dt * 0.15
        end
    end)

    local tickN = 0
    while true do
        if getgenv and getgenv().__XT_LOCAL_BRIDGE_VER ~= BRIDGE_VER then break end
        local fps = math.floor(1 / math.max(dtSample, 0.001))
        local errCode = 0
        pcall(function()
            local ec = GuiService:GetErrorCode()
            if ec and ec.Value and ec.Value > 0 then errCode = ec.Value end
        end)
        local payload = HttpService:JSONEncode({
            user_id = uid,
            username = lp.Name,
            game_id = game.GameId,
            place_id = game.PlaceId,
            fps = fps,
            error_code = (errCode > 0) and tostring(errCode) or "",
            ts = os.time(),
        })
        pcall(writefile, hbPath, payload)
        tickN = tickN + 1
        if tickN % 2 == 0 then
            pcall(writefile, namePath, payload)
        end
        task.wait(8.0)
    end
end)
"""

PS99_TRACKER_LUA = r"""-- Managed by XUANTAM REJON v2.6: Thu thập chỉ số PS99 siêu nhẹ
local TRACKER_VER = 2
if getgenv and getgenv().__XT_PS99_TRACKER_VER == TRACKER_VER then return end
if getgenv then getgenv().__XT_PS99_TRACKER_VER = TRACKER_VER end

task.spawn(function()
    if not game:IsLoaded() then game.Loaded:Wait() end
    if tonumber(game.GameId) ~= 3317771874 then return end

    local Players = game:GetService("Players")
    local ReplicatedStorage = game:GetService("ReplicatedStorage")
    local HttpService = game:GetService("HttpService")

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end
    if not writefile then return end

    local library = ReplicatedStorage:WaitForChild("Library", 25)
    local client = library and library:FindFirstChild("Client")
    if not (client and client:FindFirstChild("Save")) then return end

    local Save, CurrencyCmds
    pcall(function() Save = require(client:FindFirstChild("Save")) end)
    pcall(function() CurrencyCmds = require(client:FindFirstChild("CurrencyCmds")) end)
    if not (Save and Save.Get) then return end

    local uid = tostring(lp.UserId)
    local acctDir = "oc_bridge/" .. uid
    if isfolder and makefolder then
        if not isfolder("oc_bridge") then pcall(makefolder, "oc_bridge") end
        if not isfolder(acctDir) then pcall(makefolder, acctDir) end
    end
    local telPath = acctDir .. "/telemetry.json"

    while true do
        if getgenv and getgenv().__XT_PS99_TRACKER_VER ~= TRACKER_VER then break end
        pcall(function()
            local saveData = Save.Get()
            if type(saveData) ~= "table" then return end
            local gems = 0
            if CurrencyCmds and CurrencyCmds.Get then
                local ok, v = pcall(CurrencyCmds.Get, "Diamonds")
                if ok and type(v) == "number" then gems = v end
            end
            local payload = {
                game_key = "ps99",
                username = lp.Name,
                gems = gems,
                ts = os.time(),
            }
            pcall(writefile, telPath, HttpService:JSONEncode(payload))
        end)
        task.wait(40.0)
    end
end)
"""

HEADLESS_RAM_LUA_TEMPLATE = r"""-- Managed by XUANTAM REJON v2.6: Safe Dark Headless RAM (No White Glare)
local env = (getgenv and getgenv()) or _G
local HEADLESS_CFG_SIG = "xt_v26___DISABLE_3D_RENDER_____TARGET_FPS_CAP_____IDLE_FPS_CAP__"
if env.__XT_HEADLESS_SIG == HEADLESS_CFG_SIG and env.__XT_HEADLESS_ACTIVE then return end
env.__XT_HEADLESS_ACTIVE = true
env.__XT_HEADLESS_SIG = HEADLESS_CFG_SIG

local DISABLE_3D_RENDER = __DISABLE_3D_RENDER__
local TARGET_FPS_CAP = __TARGET_FPS_CAP__
local IDLE_FPS_CAP = __IDLE_FPS_CAP__
env.__XT_NO3D_ENABLED = DISABLE_3D_RENDER
local fpsBoostUntil = os.clock() + 85

local function currentFpsCap()
    if IDLE_FPS_CAP >= TARGET_FPS_CAP or os.clock() < fpsBoostUntil then
        return TARGET_FPS_CAP
    end
    return IDLE_FPS_CAP
end

local function ensureDarkCurtain()
    if not DISABLE_3D_RENDER then return end
    pcall(function()
        local CoreGui = game:GetService("CoreGui")
        local parentGui = (gethui and gethui()) or CoreGui
        if parentGui:FindFirstChild("XuantamDarkCover") then return end
        local sg = Instance.new("ScreenGui")
        sg.Name = "XuantamDarkCover"
        sg.ResetOnSpawn = false
        sg.IgnoreGuiInset = true
        sg.DisplayOrder = 100
        sg.Parent = parentGui

        local bg = Instance.new("Frame")
        bg.Size = UDim2.new(1, 0, 1, 0)
        bg.BackgroundColor3 = Color3.fromRGB(6, 8, 12)
        bg.BorderSizePixel = 0
        bg.Active = false
        bg.Parent = sg
    end)
end

local function applyEngineCaps()
    if type(setfpscap) == "function" then
        pcall(setfpscap, currentFpsCap())
    end
    pcall(function()
        settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
        settings().Rendering.MeshPartDetailLevel = Enum.MeshPartDetailLevel.Level01
    end)
    pcall(function()
        local ugs = UserSettings():GetService("UserGameSettings")
        ugs.MasterVolume = 0
        ugs.SavedQualityLevel = Enum.SavedQualitySetting.QualityLevel1
    end)
    ensureDarkCurtain()
    pcall(function()
        game:GetService("RunService"):Set3dRenderingEnabled(not DISABLE_3D_RENDER)
    end)
    pcall(function()
        game:GetService("StarterGui"):SetCoreGuiEnabled(Enum.CoreGuiType.All, false)
    end)
end

applyEngineCaps()

task.spawn(function()
    if not game:IsLoaded() then game.Loaded:Wait() end
    applyEngineCaps()

    local Players = game:GetService("Players")
    local RunService = game:GetService("RunService")
    local Lighting = game:GetService("Lighting")
    local Workspace = game:GetService("Workspace")
    local ReplicatedStorage = game:GetService("ReplicatedStorage")
    local SoundService = game:GetService("SoundService")

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    task.wait(1.5)

    pcall(function()
        local lib = ReplicatedStorage:FindFirstChild("Library")
        local varsInst = lib and (lib:FindFirstChild("Variables") or (lib:FindFirstChild("Client") and lib.Client:FindFirstChild("Variables")))
        if varsInst and varsInst:IsA("ModuleScript") then
            local okV, vars = pcall(require, varsInst)
            if okV and type(vars) == "table" then vars.PotatoMode = true end
        end
    end)

    pcall(function()
        Lighting.GlobalShadows = false
        Lighting.FogEnd = 9e9
        Lighting.Brightness = 0
        for _, c in ipairs(Lighting:GetChildren()) do
            if c:IsA("PostEffect") or c:IsA("Clouds") then
                c.Enabled = false
            elseif c:IsA("Atmosphere") then
                c.Density = 0; c.Glare = 0; c.Haze = 0
            end
        end
    end)

    pcall(function()
        local ter = Workspace:FindFirstChildOfClass("Terrain")
        if ter then
            ter.WaterWaveSize = 0
            ter.WaterWaveSpeed = 0
            ter.WaterReflectance = 0
            ter.WaterTransparency = 1
            ter.Decoration = false
        end
    end)

    local function stripFast(inst)
        local cls = inst.ClassName
        if cls == "ParticleEmitter" or cls == "Trail" or cls == "Beam" or cls == "Fire" or cls == "Smoke" or cls == "Sparkles" or cls == "Highlight" then
            inst.Enabled = false
        elseif cls == "Decal" or cls == "Texture" then
            inst.Transparency = 1
        elseif cls == "Sound" then
            inst.Volume = 0
            inst:Stop()
        elseif cls == "ViewportFrame" then
            inst.Visible = false
        elseif cls == "PointLight" or cls == "SpotLight" or cls == "SurfaceLight" then
            inst.Enabled = false
        elseif cls == "Part" or cls == "MeshPart" or cls == "UnionOperation" then
            inst.Material = Enum.Material.SmoothPlastic
            inst.Reflectance = 0
            inst.CastShadow = false
        end
    end

    for i, inst in ipairs(Workspace:GetDescendants()) do
        stripFast(inst)
        if i % 600 == 0 then task.wait() end
    end

    local stripConn = Workspace.DescendantAdded:Connect(stripFast)
    task.delay(60, function()
        if stripConn then stripConn:Disconnect(); stripConn = nil end
    end)

    local pg = lp:FindFirstChildOfClass("PlayerGui")
    if pg then
        for i, inst in ipairs(pg:GetDescendants()) do
            if inst.ClassName == "ViewportFrame" or inst.ClassName == "ParticleEmitter" then
                stripFast(inst)
            end
            if i % 400 == 0 then task.wait() end
        end
        local pgConn = pg.DescendantAdded:Connect(function(inst)
            local cls = inst.ClassName
            if cls == "ViewportFrame" or cls == "ParticleEmitter" or cls == "Sound" then
                stripFast(inst)
            end
        end)
        task.delay(60, function()
            if pgConn then pgConn:Disconnect(); pgConn = nil end
        end)
    end

    local function hideOtherChar(plr)
        if plr == lp then return end
        local function onChar(ch)
            task.delay(1.0, function()
                if not (ch and ch.Parent) then return end
                for _, d in ipairs(ch:GetDescendants()) do
                    if d:IsA("BasePart") then
                        d.LocalTransparencyModifier = 1
                    elseif d:IsA("Decal") or d:IsA("Texture") then
                        d.Transparency = 1
                    end
                end
            end)
        end
        if plr.Character then onChar(plr.Character) end
        plr.CharacterAdded:Connect(onChar)
    end
    for _, plr in ipairs(Players:GetPlayers()) do hideOtherChar(plr) end
    Players.PlayerAdded:Connect(hideOtherChar)

    pcall(function()
        for _, s in ipairs(SoundService:GetDescendants()) do
            if s.ClassName == "Sound" then s.Volume = 0; s:Stop() end
        end
    end)

    env.__XT_HEADLESS_DONE = true

    while env.__XT_HEADLESS_ACTIVE do
        task.wait(25.0)
        if type(setfpscap) == "function" then
            pcall(setfpscap, currentFpsCap())
        end
        ensureDarkCurtain()
        if DISABLE_3D_RENDER then
            pcall(function() RunService:Set3dRenderingEnabled(false) end)
        end
        local things = Workspace:FindFirstChild("__THINGS")
        if things then
            for _, folderName in ipairs({"Orbs", "Lootbags"}) do
                local f = things:FindFirstChild(folderName)
                if f then
                    for _, obj in ipairs(f:GetChildren()) do
                        if obj:IsA("BasePart") then obj.Transparency = 1 end
                    end
                end
            end
        end
    end
end)
"""

HEADLESS_CLIENT_FFLAGS = {
    "DFIntTextureCompositorActiveJobs": "0",
    "FFlagDisablePostFx": "True",
    "DFFlagTextureQualityOverrideEnabled": "True",
    "DFIntTextureQualityOverride": "0",
    "FIntRenderShadowIntensity": "0",
    "FFlagDebugSkyGray": "True",
    "DFIntDebugFRMQualityLevelOverride": "1",
    "FFlagLuaAppEnableLowMemoryMode": "True",
    "FIntFRMMinGrassDistance": "0",
    "FIntFRMMaxGrassDistance": "0",
    "FIntRenderGrassDetailStrands": "0",
    "FIntSoundServiceMaxChannels": "1",
    "DFIntDebugDynamicRenderKiloPixels": "8",
    "FIntMSAASampleCount": "0",
    "DFFlagDebugRenderForceTechnologyVoxel": "True",
}

def get_work_dir():
    sd_dir = "/sdcard/Download/xuantam_rejon"
    home_dir = os.path.expanduser("~/xuantam_rejon")
    try:
        os.makedirs(sd_dir, exist_ok=True)
        probe = os.path.join(sd_dir, ".write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return sd_dir
    except Exception:
        os.makedirs(home_dir, exist_ok=True)
        return home_dir

WORK_DIR     = get_work_dir()
CFG_PATH     = os.path.join(WORK_DIR, "config.json")
COOKIES_PATH = os.path.join(WORK_DIR, "cookies.txt")
SCRIPT_PATH  = os.path.join(WORK_DIR, "script.lua")

DEFAULT_CONFIG = {
    "game_id": "8737899170",
    "private_server": "",
    "delay": 30,
    "wait_join": LAUNCH_GRACE_SECONDS,
    "rejoin_delay": 6,
    "stagger_delay": 22,
    "offline_strikes": OFFLINE_STRIKES_TO_REJOIN,
    "auto_scan": True,
    "scan_all_users": False,
    "max_tabs": 0,
    "anti_afk": True,
    "tab_name_overlay": True,
    "local_bridge": True,
    "ps99_tracker": True,
    "headless_enabled": True,
    "headless_no_3d": True,
    "headless_fps_cap": 10,
    "headless_idle_fps_cap": 5,
    "headless_root_reclaim": True,
    "headless_memcg_target_mb": 420,
    "auto_compact_enabled": True,
    "auto_compact_interval": 360,
    "autoexec_enabled": True,
    "autoexec_filename": "xuantam_auto.lua",
    "packages": [],
    "accounts": [],
}

_CFG_LOCK = threading.RLock()

def ensure_workspace_files():
    with _CFG_LOCK:
        os.makedirs(WORK_DIR, exist_ok=True)
        if not os.path.exists(CFG_PATH):
            save_cfg(json.loads(json.dumps(DEFAULT_CONFIG)))
        if not os.path.exists(COOKIES_PATH):
            with open(COOKIES_PATH, "w", encoding="utf-8") as f:
                f.write("# Dan 1 cookie Roblox moi dong\n")
        if not os.path.exists(SCRIPT_PATH):
            with open(SCRIPT_PATH, "w", encoding="utf-8") as f:
                f.write("-- Dan script Lua cua ban vao day de tu dong chay khi vao game\n")

def load_cfg():
    with _CFG_LOCK:
        ensure_workspace_files()
        try:
            with open(CFG_PATH, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception:
            raw = {}
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        if isinstance(raw, dict):
            for k in cfg:
                if k in raw:
                    cfg[k] = raw[k]
        cfg["game_id"] = str(cfg.get("game_id") or "").strip()
        cfg["private_server"] = str(cfg.get("private_server") or "").strip()
        cfg["delay"] = max(8, int(cfg.get("delay", 30) or 30))
        cfg["wait_join"] = max(45, min(300, int(cfg.get("wait_join", LAUNCH_GRACE_SECONDS) or LAUNCH_GRACE_SECONDS)))
        cfg["rejoin_delay"] = max(2, min(180, int(cfg.get("rejoin_delay", 6) or 6)))
        cfg["stagger_delay"] = max(8, int(cfg.get("stagger_delay", 22) or 22))
        cfg["offline_strikes"] = max(6, min(20, int(cfg.get("offline_strikes", OFFLINE_STRIKES_TO_REJOIN) or OFFLINE_STRIKES_TO_REJOIN)))
        cfg["max_tabs"] = max(0, int(cfg.get("max_tabs", 0) or 0))
        cfg["headless_fps_cap"] = max(4, min(60, int(cfg.get("headless_fps_cap", 10) or 10)))
        cfg["headless_idle_fps_cap"] = max(4, min(cfg["headless_fps_cap"], int(cfg.get("headless_idle_fps_cap", 5) or 5)))
        cfg["headless_memcg_target_mb"] = max(180, min(950, int(cfg.get("headless_memcg_target_mb", 420) or 420)))
        ac_int = int(cfg.get("auto_compact_interval", 360) if cfg.get("auto_compact_interval") is not None else 360)
        cfg["auto_compact_interval"] = 0 if ac_int <= 0 else max(30, min(900, ac_int))
        cfg["auto_compact_enabled"] = cfg["auto_compact_interval"] > 0

        norm_pkgs = []
        for item in (cfg.get("packages") or []):
            if isinstance(item, str):
                norm_pkgs.append({"pkg": item, "active": True, "user_id": 0})
            elif isinstance(item, dict) and item.get("pkg"):
                norm_pkgs.append({
                    "pkg": str(item["pkg"]).strip(),
                    "active": bool(item.get("active", True)),
                    "user_id": int(item.get("user_id", 0) or 0),
                })
        cfg["packages"] = norm_pkgs
        return cfg

def save_cfg(data):
    with _CFG_LOCK:
        os.makedirs(WORK_DIR, exist_ok=True)
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix=".xt_cfg_", suffix=".tmp", dir=WORK_DIR)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                json.dump(data, f, indent=2)
                f.flush()
            os.replace(tmp_path, CFG_PATH)
            tmp_path = None
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

def _is_root_uid():
    geteuid = getattr(os, "geteuid", None)
    return bool(geteuid and geteuid() == 0)

def has_root():
    try:
        if _is_root_uid():
            return True
        res = subprocess.run(["su", "-c", "id -u"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5)
        return res.returncode == 0 and res.stdout.strip() == "0"
    except Exception:
        return False

HAS_ROOT = has_root()
_ANDROID_SYS_PATH = "/system/bin:/system/xbin:/sbin:/vendor/bin:/odm/bin"
ANDROID_AM = "/system/bin/am" if os.path.isfile("/system/bin/am") else "am"

def _android_shell_env():
    env = os.environ.copy()
    cur_path = env.get("PATH", "")
    env["PATH"] = f"{_ANDROID_SYS_PATH}:{cur_path}" if cur_path else _ANDROID_SYS_PATH
    env.pop("LD_LIBRARY_PATH", None)
    return env

def run_shell(cmd, timeout=20):
    try:
        argv = ["su", "-c", cmd] if (HAS_ROOT and not _is_root_uid()) else ["sh", "-c", cmd]
        res = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=timeout, env=_android_shell_env())
        return res.stdout or ""
    except Exception:
        return ""

def exec_shell(cmd, timeout=20):
    try:
        argv = ["su", "-c", cmd] if (HAS_ROOT and not _is_root_uid()) else ["sh", "-c", cmd]
        res = subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout, env=_android_shell_env())
        return res.returncode
    except Exception:
        return 1

def pkg_key(pkg, user_id=0):
    return f"{pkg}@{int(user_id)}"

def _natural_sort_key(text):
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", str(text))]

def get_android_users():
    users = [0]
    for line in run_shell("pm list users").splitlines():
        m = re.search(r"UserInfo\{(\d+):", line)
        if m:
            uid = int(m.group(1))
            if uid not in users:
                users.append(uid)
    return users

def get_data_dir(pkg, user_id=0):
    uid = int(user_id)
    primary = f"/data/data/{pkg}" if uid == 0 else f"/data/user/{uid}/{pkg}"
    if not HAS_ROOT or not pkg:
        return primary
    user_alt = f"/data/user/{uid}/{pkg}"
    if _is_root_uid() and os.path.isdir(primary):
        return primary
    if _is_root_uid() and os.path.isdir(user_alt):
        return user_alt
    if run_shell(f"[ -d {shlex.quote(primary)} ] && echo ok").strip() == "ok":
        return primary
    if user_alt != primary and run_shell(f"[ -d {shlex.quote(user_alt)} ] && echo ok").strip() == "ok":
        return user_alt
    return primary

_PS_SNAP_LOCK = threading.Lock()
_PS_SNAP_CACHE = {"ts": 0.0, "out": ""}

def _invalidate_ps_cache():
    with _PS_SNAP_LOCK:
        _PS_SNAP_CACHE["ts"] = 0.0

def get_pkg_pid(pkg, user_id=0, force_refresh=False):
    uid = int(user_id)
    user_prefix = f"u{uid}_"
    pids = []
    now = time.time()
    with _PS_SNAP_LOCK:
        if not force_refresh and _PS_SNAP_CACHE["out"] and (now - _PS_SNAP_CACHE["ts"]) < 3.0:
            out = _PS_SNAP_CACHE["out"]
        else:
            out = run_shell("ps -A -o USER,PID,ARGS")
            if out:
                _PS_SNAP_CACHE["out"] = out
                _PS_SNAP_CACHE["ts"] = time.time()
    if out:
        for line in out.splitlines()[1:]:
            parts = line.split(None, 2)
            if len(parts) < 3:
                continue
            proc_user, proc_pid, proc_args = parts[0], parts[1], parts[2]
            proc_name = proc_args.split()[0] if proc_args else ""
            if proc_name == pkg and proc_user.startswith(user_prefix) and proc_pid.isdigit():
                pids.append(proc_pid)
    if pids:
        return " ".join(pids)
    if uid == 0 and not out:
        return run_shell(f"pidof {shlex.quote(pkg)}").strip()
    return ""

_BATCH_LOCK = threading.Lock()
_BATCH_CACHE = {"ts": 0.0, "data": {}}
BATCH_TTL = 4.0

def _batch_proc_snapshot(pids, force=False):
    pids = [str(p) for p in pids if str(p).isdigit()]
    now = time.time()
    with _BATCH_LOCK:
        if not force and (now - _BATCH_CACHE["ts"]) < BATCH_TTL:
            return _BATCH_CACHE["data"]
    if not pids:
        return {}
    parts = []
    for p in pids[:64]:
        parts.append(
            f"echo 'P {p}'; cat /proc/{p}/statm 2>/dev/null | cut -d' ' -f1,2,3; "
            f"awk 'NR>1 && $3 !~ /^0+:0000$/ && $3 ~ /:/ {{print \"U\"; exit}}' "
            f"/proc/{p}/net/udp /proc/{p}/net/udp6 2>/dev/null"
        )
    out = run_shell(";".join(parts), timeout=6)
    data = {}
    cur = None
    for ln in out.splitlines():
        ln = ln.strip()
        if ln.startswith("P "):
            cur = ln[2:].strip()
            data[cur] = {"statm": 0, "shr": 0, "udp": False}
        elif cur:
            if ln == "U":
                data[cur]["udp"] = True
            elif ln and ln[0].isdigit():
                f = ln.split()
                try:
                    data[cur]["statm"] = int(f[0])
                    data[cur]["shr"] = int(f[2]) if len(f) >= 3 else 0
                except Exception:
                    pass
    with _BATCH_LOCK:
        _BATCH_CACHE["ts"] = time.time()
        _BATCH_CACHE["data"] = data
    return data

def pick_main_pid(pid_str, snap):
    pids = [p for p in str(pid_str or "").split() if p.isdigit()]
    if not pids:
        return ""
    if len(pids) == 1:
        return pids[0]
    best = pids[0]
    best_statm = -1
    for p in pids:
        st = (snap.get(p) or {}).get("statm", 0)
        if st > best_statm:
            best_statm = st
            best = p
    return best

def rss_from_batch(pid, snap):
    info = snap.get(str(pid))
    if not info or not info["statm"]:
        return 0
    rp, sp = info["statm"], info["shr"]
    eff = max(rp // 2, rp - (sp // 2))
    return int(round((eff * _PAGE_KB) / 1024.0))

def udp_from_batch(pid, snap):
    info = snap.get(str(pid))
    return bool(info and info["udp"])

def has_active_game_udp(pid_str):
    pids = [p for p in str(pid_str or "").split() if p.isdigit()]
    if not pids:
        return False
    snap = _batch_proc_snapshot(pids, force=True)
    main_p = pick_main_pid(pid_str, snap)
    return udp_from_batch(main_p, snap)

_IDENT_CACHE = {}
_IDENT_LOCK = threading.Lock()
_IDENT_TTL = 300.0

def read_pkg_identity_cached(pkg, user_id=0):
    k = pkg_key(pkg, user_id)
    now = time.time()
    with _IDENT_LOCK:
        hit = _IDENT_CACHE.get(k)
        if hit and (now - hit[0]) < _IDENT_TTL:
            return hit[1], hit[2]
    uid, uname = read_pkg_identity(pkg, user_id)
    if uid or uname:
        with _IDENT_LOCK:
            _IDENT_CACHE[k] = (now, uid, uname)
    return uid, uname

def force_stop_pkg(pkg, user_id=0):
    uid = int(user_id)
    q_pkg = shlex.quote(pkg)
    user_flag = f"--user {uid}" if uid != 0 else ""
    exec_shell(f"{ANDROID_AM} force-stop {user_flag} {q_pkg}")
    exec_shell(f"pkill -9 -f {shlex.quote(pkg + ':')} 2>/dev/null || true")
    time.sleep(0.2)
    _invalidate_ps_cache()
    rem_pid = get_pkg_pid(pkg, uid, force_refresh=True)
    if rem_pid:
        exec_shell(f"kill -9 {rem_pid}")
        time.sleep(0.15)
        _invalidate_ps_cache()
        return not bool(get_pkg_pid(pkg, uid, force_refresh=True))
    return True

def _is_excluded_container(pkg):
    low = pkg.lower()
    return any(k in low for k in EXCLUDED_CONTAINER_KEYWORDS)

def scan_packages(all_users=False):
    found = {}
    users = get_android_users() if all_users else [0]
    for user_id in users:
        user_flag = f"--user {user_id}" if user_id != 0 else ""
        q_out = run_shell(f'cmd package query-activities {user_flag} -a android.intent.action.VIEW -d "roblox://"')
        for line in q_out.splitlines():
            line = line.strip()
            if line.startswith("packageName="):
                pkg = line.split("=", 1)[1].strip()
                if pkg and not _is_excluded_container(pkg):
                    found[pkg_key(pkg, user_id)] = {"pkg": pkg, "user_id": user_id}

        for line in run_shell(f"pm list packages {user_flag} -3").splitlines():
            pkg = line.replace("package:", "").strip()
            if not pkg or _is_excluded_container(pkg):
                continue
            if any(k in pkg.lower() for k in ROBLOX_CLIENT_KEYWORDS):
                found[pkg_key(pkg, user_id)] = {"pkg": pkg, "user_id": user_id}

    return sorted(found.values(), key=lambda x: (x["user_id"], _natural_sort_key(x["pkg"])))

def sync_packages_with_scan(cfg):
    detected = scan_packages(all_users=bool(cfg.get("scan_all_users", False)))
    det_keys = {pkg_key(d["pkg"], d["user_id"]) for d in detected}
    merged = []
    for p in (cfg.get("packages") or []):
        k = pkg_key(p["pkg"], p.get("user_id", 0))
        if k in det_keys:
            merged.append({"pkg": p["pkg"], "active": bool(p.get("active", True)), "user_id": int(p.get("user_id", 0))})
    seen = {pkg_key(p["pkg"], p["user_id"]) for p in merged}
    for d in detected:
        k = pkg_key(d["pkg"], d["user_id"])
        if k not in seen:
            merged.append({"pkg": d["pkg"], "active": True, "user_id": d["user_id"]})
            seen.add(k)
    cfg["packages"] = merged
    return merged

_PREV_CPU = None
_PAGE_KB = max(4, (os.sysconf("SC_PAGE_SIZE") // 1024) if hasattr(os, "sysconf") else 4)
_SYS_HP_LOCK = threading.Lock()
_SYS_HP_CACHE = {"ts": 0.0, "val": None}

def get_system_health():
    now = time.time()
    with _SYS_HP_LOCK:
        if _SYS_HP_CACHE["val"] and (now - _SYS_HP_CACHE["ts"]) < 2.0:
            return _SYS_HP_CACHE["val"]
    global _PREV_CPU
    cpu_pct = 0.0
    try:
        raw_stat = ""
        try:
            with open("/proc/stat", "r", encoding="utf-8") as f:
                raw_stat = f.readline()
        except Exception:
            raw_stat = run_shell("head -n 1 /proc/stat", timeout=2)
        parts = raw_stat.split()
        if parts and parts[0] == "cpu" and len(parts) >= 5:
            vals = [int(x) for x in parts[1:9]]
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            total = sum(vals)
            if _PREV_CPU and total > _PREV_CPU[0]:
                dt = total - _PREV_CPU[0]
                di = max(0, idle - _PREV_CPU[1])
                cpu_pct = round(max(0.0, min(100.0, (1.0 - di / dt) * 100.0)), 1)
            _PREV_CPU = (total, idle)
    except Exception:
        pass

    ram_total_mb, ram_used_mb, ram_avail_mb, ram_pct = 0, 0, 0, 0.0
    swap_total_mb, swap_free_mb = 0, 0
    try:
        mem_raw = ""
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                mem_raw = f.read()
        except Exception:
            mem_raw = run_shell("cat /proc/meminfo", timeout=2)
        mi = {}
        for ln in mem_raw.splitlines():
            ps = ln.split()
            if len(ps) >= 2 and ps[1].isdigit():
                mi[ps[0].rstrip(":")] = int(ps[1])
        tot_kb = mi.get("MemTotal", 0)
        if tot_kb > 0:
            reclaim_kb = mi.get("MemFree", 0) + mi.get("Buffers", 0) + max(0, mi.get("Cached", 0) - mi.get("Shmem", 0)) + mi.get("SReclaimable", 0)
            avail_kb = min(mi.get("MemAvailable", reclaim_kb), reclaim_kb) if "MemAvailable" in mi else reclaim_kb
            avail_kb = max(0, min(tot_kb, avail_kb))
            used_kb = max(0, tot_kb - avail_kb)
            ram_total_mb = tot_kb // 1024
            ram_avail_mb = avail_kb // 1024
            ram_used_mb = used_kb // 1024
            ram_pct = round((used_kb / tot_kb) * 100.0, 1)
        swap_total_mb = mi.get("SwapTotal", 0) // 1024
        swap_free_mb = mi.get("SwapFree", 0) // 1024
    except Exception:
        pass

    val = {
        "cpu_pct": cpu_pct,
        "ram_total_mb": ram_total_mb,
        "ram_used_mb": ram_used_mb,
        "ram_avail_mb": ram_avail_mb,
        "ram_pct": ram_pct,
        "swap_total_mb": swap_total_mb,
        "swap_free_mb": swap_free_mb,
    }
    with _SYS_HP_LOCK:
        _SYS_HP_CACHE["ts"] = time.time()
        _SYS_HP_CACHE["val"] = val
    return val

def get_pid_rss_mb(pid_str):
    pids = [p for p in str(pid_str or "").split() if p.isdigit()]
    if not pids:
        return 0
    snap = _batch_proc_snapshot(pids)
    main_p = pick_main_pid(pid_str, snap)
    return rss_from_batch(main_p, snap)

def normalize_cookie(raw_cookie):
    if not raw_cookie:
        return ""
    ck = raw_cookie.strip().strip('"').strip("'")
    if ".ROBLOSECURITY=" in ck:
        ck = ck.split(".ROBLOSECURITY=", 1)[1].split(";", 1)[0].strip()
    warn_idx = ck.find("_|WARNING:")
    if warn_idx != -1:
        ck = ck[warn_idx:].strip()
    if ";" in ck:
        ck = ck.split(";", 1)[0].strip()
    return ck.strip().strip('"').strip("'")

def read_cookies_file(path=COOKIES_PATH):
    if not os.path.isfile(path):
        return []
    cookies, seen = [], set()
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            ck = normalize_cookie(s)
            if len(ck) > 50 and ck not in seen:
                cookies.append(ck)
                seen.add(ck)
    return cookies

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": ROBLOX_HTTP_UA})

def verify_cookie(cookie):
    try:
        ck = normalize_cookie(cookie)
        if not ck:
            return None
        r = _SESSION.get(
            "https://users.roblox.com/v1/users/authenticated",
            cookies={".ROBLOSECURITY": ck},
            timeout=10,
        )
        if r.status_code == 200:
            data = r.json()
            return {"uid": str(data["id"]), "name": data["name"], "cookie": ck}
    except Exception:
        pass
    return None

_LAST_PRESENCE_TS = 0.0
_LAST_PRESENCE_MAP = {}

def check_presences_batch(accounts):
    global _LAST_PRESENCE_TS, _LAST_PRESENCE_MAP
    now = time.time()
    if (now - _LAST_PRESENCE_TS) < 45.0 and _LAST_PRESENCE_MAP:
        return dict(_LAST_PRESENCE_MAP)

    uids = []
    auth_cookie = None
    for acc in accounts:
        if not acc or not acc.get("uid"):
            continue
        uid_str = str(acc["uid"])
        if uid_str.isdigit() and int(uid_str) not in uids:
            uids.append(int(uid_str))
        if not auth_cookie and acc.get("cookie"):
            auth_cookie = normalize_cookie(acc["cookie"])
    if not uids:
        return {}
    out = {str(u): None for u in uids}
    try:
        cookies = {".ROBLOSECURITY": auth_cookie} if auth_cookie else None
        r = _SESSION.post(
            "https://presence.roblox.com/v1/presence/users",
            json={"userIds": uids},
            cookies=cookies,
            timeout=8,
        )
        if r.status_code == 200:
            for item in r.json().get("userPresences", []):
                uk = str(item.get("userId", ""))
                if uk in out:
                    out[uk] = (item.get("userPresenceType") == 2)
            _LAST_PRESENCE_TS = now
            _LAST_PRESENCE_MAP = dict(out)
    except Exception:
        pass
    return out

_LOGCAT_RE = re.compile(r"^\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d{3}\s+(\d+)\s")

def detect_disconnect_errors_batch(pid_to_key):
    if not pid_to_key:
        return {}
    pid_filter = "|".join(re.escape(p) for p in pid_to_key) or "0"
    logs = run_shell(
        f"logcat -d -v threadtime -t 150 2>/dev/null | grep -E ' +({pid_filter}) ' || true",
        timeout=4,
    )
    if not logs:
        return {}
    codes_pat = "|".join(ROBLOX_DISCONNECT_CODES)
    found_errors = {}
    for line in reversed(logs.splitlines()):
        m = _LOGCAT_RE.match(line)
        if not m:
            continue
        pid = m.group(1)
        k = pid_to_key.get(pid)
        if not k or k in found_errors:
            continue
        low = line.lower()
        if "idled for 20 minutes" in low:
            found_errors[k] = "278"
        elif "same account launched" in low:
            found_errors[k] = "273"
        else:
            mc = re.search(rf"(?:error\s*code|disconnect(?:ed|ing)?|connection\s+(?:lost|failed)|kicked)[^\n]{{0,50}}\b({codes_pat})\b", low)
            if mc:
                found_errors[k] = mc.group(1)
    return found_errors

def build_launch_uri(game_id, private_server=""):
    ps = (private_server or "").strip()
    gid = str(game_id or "").strip()
    if ps:
        if ps.startswith(("roblox://", "robloxmobile://")):
            return ps
        if ps.startswith(("http://", "https://")):
            parsed = urllib.parse.urlparse(ps)
            qs = urllib.parse.parse_qs(parsed.query)
            if "/share" in parsed.path.lower() and qs.get("code"):
                code = qs["code"][0].strip()
                stype = (qs.get("type") or ["Server"])[0].strip()
                return f"https://www.roblox.com/share?code={urllib.parse.quote(code)}&type={urllib.parse.quote(stype)}"
            link_code = (qs.get("privateServerLinkCode") or qs.get("linkCode") or [""])[0].strip()
            m_gid = re.search(r"/games/(\d+)", parsed.path)
            resolved_gid = m_gid.group(1) if m_gid else gid
            if resolved_gid and link_code:
                return f"roblox://placeId={resolved_gid}&linkCode={urllib.parse.quote(link_code)}"
            if resolved_gid:
                return f"roblox://placeId={resolved_gid}"
            return ps
        if gid:
            return f"roblox://placeId={gid}&linkCode={urllib.parse.quote(ps)}"
    return f"roblox://placeId={gid}"

def read_pkg_identity(pkg, user_id=0):
    if not HAS_ROOT or not pkg:
        return "", ""
    base = get_data_dir(pkg, user_id)
    raw_json = run_shell(f"cat {shlex.quote(base + '/files/appData/LocalStorage/appStorage.json')}", timeout=3)
    if raw_json:
        try:
            data = json.loads(raw_json)
            if isinstance(data, dict):
                uid = str(data.get("UserId") or "").strip()
                uname = str(data.get("Username") or "").strip()
                if uid.isdigit() and int(uid) > 0:
                    return uid, uname
        except Exception:
            pass
    snippet = run_shell(f"grep -E 'name=\"(userid_long|username)\"' {shlex.quote(base + '/shared_prefs/prefs.xml')}", timeout=3)
    uid_m = re.search(r'name="userid_long"[^>]*?(?:value="(\d+)"|>(\d+)<)', snippet)
    uname_m = re.search(r'name="username"[^>]*>([^<]+)<', snippet)
    uid = (uid_m.group(1) or uid_m.group(2)) if uid_m else ""
    uname = uname_m.group(1).strip() if uname_m else ""
    return (uid if uid.isdigit() and int(uid) > 0 else ""), uname

def _create_fallback_cookies_db(db_path):
    if os.path.exists(db_path):
        os.remove(db_path)
    con = sqlite3.connect(db_path)
    try:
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
        cur.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", [("mmap_status", "-1"), ("version", "18"), ("last_compatible_version", "18")])
        con.commit()
    finally:
        con.close()

def inject_cookie_to_pkg(pkg, cookie, user_id=0):
    if not HAS_ROOT:
        return False, "Cần quyền Root (su)"
    ck = normalize_cookie(cookie)
    if not pkg or not ck:
        return False, "Package hoặc Cookie không hợp lệ"

    uid = int(user_id)
    if get_pkg_pid(pkg, uid):
        force_stop_pkg(pkg, uid)
        time.sleep(0.5)

    data_dir = get_data_dir(pkg, uid)
    owner = run_shell(f"stat -L -c '%u:%g' {shlex.quote(data_dir)}").strip()
    if not owner or ":" not in owner:
        return False, f"Không tìm thấy {data_dir}"

    webview_dir = f"{data_dir}/app_webview"
    cookies_path = f"{webview_dir}/Default/Cookies"
    tmp_dir = tempfile.mkdtemp(prefix="xt_ck_")
    try:
        tmp_db = os.path.join(tmp_dir, "Cookies")
        uid_gid = f"{os.getuid()}:{os.getgid()}" if hasattr(os, "getuid") else "0:0"
        exec_shell(f"if [ -f {shlex.quote(cookies_path)} ]; then cat {shlex.quote(cookies_path)} > {shlex.quote(tmp_db)} && chown {uid_gid} {shlex.quote(tmp_db)}; fi")

        has_tbl = False
        if os.path.isfile(tmp_db) and os.path.getsize(tmp_db) >= 1024:
            try:
                c = sqlite3.connect(tmp_db)
                has_tbl = c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cookies'").fetchone() is not None
                c.close()
            except Exception:
                has_tbl = False
        if not has_tbl:
            _create_fallback_cookies_db(tmp_db)

        con = sqlite3.connect(tmp_db)
        try:
            cur = con.cursor()
            cur.execute("PRAGMA journal_mode=DELETE")
            col_info = list(cur.execute("PRAGMA table_info(cookies)"))
            now_us = int((time.time() + CHROME_EPOCH_OFFSET) * 1_000_000)
            exp_us = now_us + COOKIE_TTL_DAYS * 86400 * 1_000_000
            defaults = {
                "creation_utc": now_us, "host_key": ".roblox.com", "top_frame_site_key": "",
                "name": ".ROBLOSECURITY", "value": ck, "encrypted_value": b"", "path": "/",
                "expires_utc": exp_us, "is_secure": 1, "is_httponly": 1, "last_access_utc": now_us,
                "has_expires": 1, "is_persistent": 1, "priority": 1, "samesite": -1,
                "source_scheme": 2, "source_port": 443, "is_same_party": 0, "last_update_utc": now_us,
            }
            cols, vals = [], []
            for _cid, name, ctype, _nn, _df, _pk in col_info:
                cols.append(name)
                if name in defaults:
                    vals.append(defaults[name])
                elif "BLOB" in (ctype or "").upper():
                    vals.append(b"")
                elif any(t in (ctype or "").upper() for t in ("CHAR", "TEXT")):
                    vals.append("")
                else:
                    vals.append(0)
            cur.execute("DELETE FROM cookies WHERE name = '.ROBLOSECURITY'")
            cur.execute(f"INSERT OR REPLACE INTO cookies ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", vals)
            con.commit()
        finally:
            con.close()

        keys_pat = "|".join(ROBLOX_PREFS_USER_KEYS)
        exec_shell(
            f"rm -f {shlex.quote(cookies_path)}-journal {shlex.quote(cookies_path)}-wal {shlex.quote(cookies_path)}-shm "
            f"{shlex.quote(data_dir + '/files/appData/LocalStorage/appStorage.json')}"
        )
        prefs_path = f"{data_dir}/shared_prefs/prefs.xml"
        tmp_prefs = os.path.join(tmp_dir, "prefs.xml")
        exec_shell(f"if [ -f {shlex.quote(prefs_path)} ]; then cat {shlex.quote(prefs_path)} > {shlex.quote(tmp_prefs)} && chown {uid_gid} {shlex.quote(tmp_prefs)}; fi")
        if os.path.isfile(tmp_prefs):
            with open(tmp_prefs, "r", encoding="utf-8", errors="ignore") as f:
                xml_txt = f.read()
            cleaned = re.sub(rf'^[ \t]*<(?:string|long|int|boolean)\s+name="(?:{keys_pat})"[^>]*?(?:/>|>.*?</(?:string|long|int|boolean)>)[ \t]*\r?\n?', "", xml_txt, flags=re.MULTILINE | re.DOTALL)
            if cleaned != xml_txt:
                with open(tmp_prefs, "w", encoding="utf-8") as f:
                    f.write(cleaned)
                exec_shell(f"cat {shlex.quote(tmp_prefs)} > {shlex.quote(prefs_path)} && chown {shlex.quote(owner)} {shlex.quote(prefs_path)} && chmod 660 {shlex.quote(prefs_path)}")

        q_wv = shlex.quote(webview_dir)
        q_dir = shlex.quote(os.path.dirname(cookies_path))
        q_dst = shlex.quote(cookies_path)
        q_tmp = shlex.quote(tmp_db)
        q_own = shlex.quote(owner)
        rc = exec_shell(
            f"mkdir -p {q_dir} && cat {q_tmp} > {q_dst} && chown {q_own} {q_wv} {q_dir} {q_dst} && "
            f"chmod 770 {q_wv} {q_dir} && chmod 660 {q_dst} && (restorecon {q_wv} {q_dir} {q_dst} 2>/dev/null || true)"
        )
        return (rc == 0), ("OK" if rc == 0 else "Lỗi ghi Cookies DB")
    except Exception as e:
        return False, str(e)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

_SYNC_SIG = {}

def _write_text_if_changed(dst_path, content):
    sig = (len(content), hash(content) & 0xFFFFFFFF)
    if _SYNC_SIG.get(dst_path) == sig and os.path.isfile(dst_path):
        return False
    dst_dir = os.path.dirname(dst_path)
    try:
        os.makedirs(dst_dir, exist_ok=True)
        with open(dst_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        _SYNC_SIG[dst_path] = sig
        return True
    except PermissionError:
        if not HAS_ROOT:
            return False
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="xt_sync_", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
            exec_shell(f"mkdir -p {shlex.quote(dst_dir)} && cp {shlex.quote(tmp_path)} {shlex.quote(dst_path)} && chmod 666 {shlex.quote(dst_path)}")
            _SYNC_SIG[dst_path] = sig
            return True
        finally:
            if tmp_path and os.path.isfile(tmp_path):
                os.remove(tmp_path)

def _remove_file_quiet(path):
    _SYNC_SIG.pop(path, None)
    if os.path.isfile(path):
        try:
            os.remove(path)
        except Exception:
            exec_shell(f"rm -f {shlex.quote(path)}")

def _discover_delta_autoexec_dirs(packages):
    dirs = [
        DELTA_PRIMARY_AUTOEXEC,
        "/sdcard/Noka/Autoexecute",
        "/sdcard/Noka/Autoexec",
    ]
    roots = ["/sdcard/Android/data"]
    if HAS_ROOT and os.path.isdir("/data/media/0/Android/data"):
        roots.append("/data/media/0/Android/data")
    for item in packages or []:
        pkg = item["pkg"] if isinstance(item, dict) else str(item)
        if not pkg:
            continue
        for r in roots:
            for sub in (
                f"{r}/{pkg}/files/gloop/external/Autoexecute",
                f"{r}/{pkg}/files/Delta/Autoexecute",
                f"{r}/{pkg}/files/Noka/Autoexecute",
                f"{r}/{pkg}/files/Noka/Autoexec",
                f"{r}/{pkg}/files/Autoexecute",
                f"{r}/{pkg}/files/Autoexec",
            ):
                if os.path.isdir(sub) and sub not in dirs:
                    dirs.append(sub)
    return dirs

def sync_delta_autoexec(cfg, packages):
    use_headless = bool(cfg.get("headless_enabled", True))
    no_3d = "true" if bool(cfg.get("headless_no_3d", True)) else "false"
    fps_cap = max(4, min(60, int(cfg.get("headless_fps_cap", 10) or 10)))
    idle_cap = max(4, min(fps_cap, int(cfg.get("headless_idle_fps_cap", 5) or 5)))
    headless_lua = (
        HEADLESS_RAM_LUA_TEMPLATE
        .replace("__DISABLE_3D_RENDER__", no_3d)
        .replace("__TARGET_FPS_CAP__", str(fps_cap))
        .replace("__IDLE_FPS_CAP__", str(idle_cap))
    )

    user_script = ""
    if cfg.get("autoexec_enabled", True) and os.path.isfile(SCRIPT_PATH):
        with open(SCRIPT_PATH, "r", encoding="utf-8", errors="ignore") as f:
            user_script = f.read()

    for ae_dir in _discover_delta_autoexec_dirs(packages):
        try:
            os.makedirs(ae_dir, exist_ok=True)
        except Exception:
            exec_shell(f"mkdir -p {shlex.quote(ae_dir)}")

        user_dst = os.path.join(ae_dir, cfg.get("autoexec_filename", "xuantam_auto.lua"))
        if cfg.get("autoexec_enabled", True) and user_script.strip():
            _write_text_if_changed(user_dst, user_script)
        else:
            _remove_file_quiet(user_dst)

        afk_dst = os.path.join(ae_dir, ANTIAFK_FILENAME)
        if cfg.get("anti_afk", True):
            _write_text_if_changed(afk_dst, ANTIAFK_LUA)
        else:
            _remove_file_quiet(afk_dst)

        ov_dst = os.path.join(ae_dir, TAB_OVERLAY_FILENAME)
        if cfg.get("tab_name_overlay", True):
            _write_text_if_changed(ov_dst, TAB_OVERLAY_LUA)
        else:
            _remove_file_quiet(ov_dst)

        br_dst = os.path.join(ae_dir, CONSOLE_BRIDGE_FILENAME)
        if cfg.get("local_bridge", True):
            _write_text_if_changed(br_dst, CONSOLE_BRIDGE_LUA)
        else:
            _remove_file_quiet(br_dst)

        tr_dst = os.path.join(ae_dir, PS99_TRACKER_FILENAME)
        if cfg.get("ps99_tracker", True):
            _write_text_if_changed(tr_dst, PS99_TRACKER_LUA)
        else:
            _remove_file_quiet(tr_dst)

        hl_dst = os.path.join(ae_dir, HEADLESS_RAM_FILENAME)
        if use_headless:
            _write_text_if_changed(hl_dst, headless_lua)
        else:
            _remove_file_quiet(hl_dst)

    fflags = dict(HEADLESS_CLIENT_FFLAGS)
    fflags["DFIntTaskSchedulerTargetFps"] = str(max(5, idle_cap))
    fflags_txt = json.dumps(fflags, indent=2) + "\n"
    for cs_root in (DELTA_ROOT_DIR, "/sdcard/Noka"):
        if os.path.isdir(cs_root) or cs_root == DELTA_ROOT_DIR:
            cs_dst = os.path.join(cs_root, "ClientSettings", "ClientAppSettings.json")
            if use_headless:
                _write_text_if_changed(cs_dst, fflags_txt)
            else:
                _remove_file_quiet(cs_dst)

_KERNEL_TUNED = False
_DEDUP_DONE = False

def tune_kernel_and_dedup_root(packages, log_fn=None):
    global _KERNEL_TUNED, _DEDUP_DONE
    if not HAS_ROOT:
        return
    if not _KERNEL_TUNED:
        _KERNEL_TUNED = True
        self_pid = os.getpid()
        exec_shell(
            f"echo -500 > /proc/{self_pid}/oom_score_adj 2>/dev/null || true; "
            "echo 0 > /proc/sys/vm/page-cluster 2>/dev/null || true; "
            "echo 60 > /proc/sys/vm/swappiness 2>/dev/null || true; "
            "echo 200 > /proc/sys/vm/vfs_cache_pressure 2>/dev/null || true; "
            "echo 10 > /proc/sys/vm/dirty_ratio 2>/dev/null || true; "
            "echo 5 > /proc/sys/vm/dirty_background_ratio 2>/dev/null || true; "
            "echo 32768 > /proc/sys/vm/min_free_kbytes 2>/dev/null || true; "
            "echo 150 > /proc/sys/vm/watermark_scale_factor 2>/dev/null || true; "
            "settings put global window_animation_scale 0 2>/dev/null || true; "
            "settings put global transition_animation_scale 0 2>/dev/null || true; "
            "settings put global animator_duration_scale 0 2>/dev/null || true; "
            "am kill-all 2>/dev/null || true",
            timeout=10,
        )

    pkg_names = sorted({(it["pkg"] if isinstance(it, dict) else str(it)).strip() for it in (packages or []) if it})
    if len(pkg_names) >= 2 and not _DEDUP_DONE:
        _DEDUP_DONE = True
        py_dedup = (
            "import glob,os,stat,subprocess\n"
            f"PKGS={pkg_names!r}\n"
            "groups={}\n"
            "for pkg in PKGS:\n"
            "  for pat in [f'/data/app/{pkg}-*/lib/arm64/*.so', f'/data/app/~~*/{pkg}-*/lib/arm64/*.so']:\n"
            "    for fp in glob.glob(pat):\n"
            "      if not os.path.isfile(fp) or os.path.islink(fp): continue\n"
            "      st=os.stat(fp)\n"
            "      if st.st_size >= 1048576:\n"
            "        groups.setdefault((os.path.basename(fp), st.st_size, st.st_dev, st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode)), []).append((fp, st.st_ino))\n"
            "saved=0\n"
            "for key, items in groups.items():\n"
            "  if len(items) < 2 or len({i for _, i in items}) <= 1: continue\n"
            "  canon_fp, canon_ino = items[0]\n"
            "  for dst_fp, dst_ino in items[1:]:\n"
            "    if dst_ino == canon_ino: continue\n"
            "    tmp = dst_fp + '.xt_tmp'\n"
            "    try:\n"
            "      if os.path.exists(tmp): os.remove(tmp)\n"
            "      subprocess.check_call(['ln', canon_fp, tmp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
            "      os.replace(tmp, dst_fp)\n"
            "      saved += key[1]\n"
            "    except Exception:\n"
            "      if os.path.exists(tmp): os.remove(tmp)\n"
            "if saved > 0: print(f'SAVED_MB={saved/1048576.0:.1f}')\n"
        )
        t_lib = "/data/data/com.termux/files/usr/lib"
        py_c = f"env LD_LIBRARY_PATH={t_lib} {shlex.quote(sys.executable)}" if os.path.isdir(t_lib) else shlex.quote(sys.executable)
        out = run_shell(f"{py_c} -c {shlex.quote(py_dedup)} 2>/dev/null", timeout=35).strip()
        if "SAVED_MB=" in out and callable(log_fn):
            log_fn(f"Gộp .so trùng lặp: tiết kiệm {out.split('SAVED_MB=')[1]} MB RAM")

def compact_tab_root(pid_str, pkg_name="", user_id=0, target_mb=420):
    if not HAS_ROOT or not pid_str:
        return 0, 0
    pids = [p for p in str(pid_str).split() if p.isdigit()]
    if not pids:
        return 0, 0
    snap_before = _batch_proc_snapshot(pids, force=True)
    main_pid = pick_main_pid(pid_str, snap_before)
    rss_before = rss_from_batch(main_pid, snap_before)
    if pkg_name:
        base = get_data_dir(pkg_name, int(user_id))
        exec_shell(
            f"pkill -9 -f {shlex.quote(pkg_name + ':crashpad')} 2>/dev/null || true; "
            f"rm -rf {shlex.quote(base + '/cache')}/* {shlex.quote(base + '/code_cache')}/* "
            f"{shlex.quote(base + '/app_webview/Default/Cache')}/* {shlex.quote(base + '/app_webview/Default/Code Cache')}/* 2>/dev/null || true",
            timeout=5,
        )

    t_mb = max(180, min(950, int(target_mb or 420)))
    pids_space = " ".join(pids)
    cmd = (
        "cg_r=''; for c in /dev/memcg /sys/fs/cgroup/memory; do [ -f \"$c/memory.soft_limit_in_bytes\" ] && cg_r=\"$c\" && break; done; "
        "cpu_r=''; for c in /dev/cpuctl /sys/fs/cgroup/cpu; do [ -f \"$c/cpu.shares\" ] && cpu_r=\"$c\" && break; done; "
        "for p in %s; do "
        "  [ -d \"/proc/$p\" ] || continue; "
        "  echo 150 > \"/proc/$p/oom_score_adj\" 2>/dev/null || true; "
        "  renice -n 10 -p \"$p\" >/dev/null 2>&1 || true; "
        "  ionice -c 3 -p \"$p\" >/dev/null 2>&1 || true; "
        "  if [ -f \"/proc/$p/reclaim\" ]; then "
        "    echo file > \"/proc/$p/reclaim\" 2>/dev/null || true; "
        "  fi; "
        "  if [ -n \"$cg_r\" ]; then "
        "    cg=\"$cg_r/xt_tab_$p\"; mkdir -p \"$cg\" 2>/dev/null || true; "
        "    if [ -d \"$cg\" ]; then "
        "      echo \"$p\" > \"$cg/cgroup.procs\" 2>/dev/null || true; "
        "      echo \"%dM\" > \"$cg/memory.soft_limit_in_bytes\" 2>/dev/null || true; "
        "    fi; "
        "  fi; "
        "  if [ -n \"$cpu_r\" ]; then "
        "    cc=\"$cpu_r/xt_cpu_$p\"; mkdir -p \"$cc\" 2>/dev/null || true; "
        "    if [ -d \"$cc\" ]; then "
        "      echo \"$p\" > \"$cc/cgroup.procs\" 2>/dev/null || true; "
        "      echo 256 > \"$cc/cpu.shares\" 2>/dev/null || true; "
        "    fi; "
        "  fi; "
        "  for td in /proc/$p/task/*; do "
        "    [ -f \"$td/comm\" ] || continue; "
        "    tid=\"${td##*/}\"; "
        "    IFS= read -r cn < \"$td/comm\" 2>/dev/null || continue; "
        "    case \"$cn\" in "
        "      *FMOD*|*Audio*|*AAudio*|*OpenSL*|*Sound*|*Crashpad*|*Telemetry*|*Perfetto*) "
        "        chrt -i -p 0 \"$tid\" >/dev/null 2>&1 || true; renice -n 19 -p \"$tid\" >/dev/null 2>&1 || true ;; "
        "    esac; "
        "  done; "
        "done"
    ) % (pids_space, t_mb)
    exec_shell(cmd, timeout=10)
    snap_after = _batch_proc_snapshot(pids, force=True)
    rss_after = rss_from_batch(main_pid, snap_after)
    saved = max(0, rss_before - rss_after) if rss_before > 0 else 0
    return saved, rss_after

def read_local_bridge_telemetry(packages):
    bridge_dirs = [
        os.path.join(DELTA_WORKSPACE_DIR, OC_BRIDGE_SUBDIR),
        os.path.join("/sdcard/Noka/Workspace", OC_BRIDGE_SUBDIR),
    ]
    roots = ["/sdcard/Android/data"]
    if HAS_ROOT and os.path.isdir("/data/media/0/Android/data"):
        roots.append("/data/media/0/Android/data")
    for item in packages or []:
        pkg = item["pkg"] if isinstance(item, dict) else str(item)
        uid_u = int(item.get("user_id", 0)) if isinstance(item, dict) else 0
        if pkg:
            candidates = []
            for r in roots:
                candidates.extend([
                    f"{r}/{pkg}/files/Workspace/{OC_BRIDGE_SUBDIR}",
                    f"{r}/{pkg}/files/gloop/external/Workspace/{OC_BRIDGE_SUBDIR}",
                    f"{r}/{pkg}/files/Delta/Workspace/{OC_BRIDGE_SUBDIR}",
                    f"{r}/{pkg}/files/Noka/Workspace/{OC_BRIDGE_SUBDIR}",
                ])
            if HAS_ROOT:
                base = get_data_dir(pkg, uid_u)
                candidates.extend([
                    f"{base}/files/Workspace/{OC_BRIDGE_SUBDIR}",
                    f"{base}/files/Noka/Workspace/{OC_BRIDGE_SUBDIR}",
                    f"{base}/files/Delta/Workspace/{OC_BRIDGE_SUBDIR}",
                ])
            for p in candidates:
                if os.path.isdir(p) and p not in bridge_dirs:
                    bridge_dirs.append(p)

    by_uid = {}
    by_name = {}
    now = time.time()
    for bdir in bridge_dirs:
        if not os.path.isdir(bdir):
            continue
        try:
            entries = os.listdir(bdir)
        except Exception:
            continue
        for entry in entries:
            full_path = os.path.join(bdir, entry)
            if os.path.isfile(full_path) and entry.startswith("user_") and entry.endswith(".json"):
                try:
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                        hb = json.load(f)
                    if isinstance(hb, dict) and (now - float(hb.get("ts", 0))) < 180:
                        uname_k = str(hb.get("username") or "").strip().lower()
                        uid_k = str(hb.get("user_id") or "").strip()
                        if uname_k:
                            by_name.setdefault(uname_k, {})["hb"] = hb
                        if uid_k:
                            by_uid.setdefault(uid_k, {})["hb"] = hb
                except Exception:
                    pass
                continue

            if not os.path.isdir(full_path):
                continue
            info = by_uid.setdefault(entry, {})
            hb_file = os.path.join(full_path, "heartbeat.json")
            if os.path.isfile(hb_file):
                try:
                    with open(hb_file, "r", encoding="utf-8", errors="ignore") as f:
                        hb = json.load(f)
                    if isinstance(hb, dict) and (now - float(hb.get("ts", 0))) < 180:
                        info["hb"] = hb
                        uname_k = str(hb.get("username") or "").strip().lower()
                        if uname_k:
                            by_name.setdefault(uname_k, {})["hb"] = hb
                except Exception:
                    pass
            tel_file = os.path.join(full_path, "telemetry.json")
            if os.path.isfile(tel_file):
                try:
                    with open(tel_file, "r", encoding="utf-8", errors="ignore") as f:
                        tel = json.load(f)
                    if isinstance(tel, dict) and (now - float(tel.get("ts", 0))) < 300:
                        info["tel"] = tel
                        uname_k = str(tel.get("username") or "").strip().lower()
                        if uname_k:
                            by_name.setdefault(uname_k, {})["tel"] = tel
                except Exception:
                    pass
    return by_uid, by_name

def fmt_num(n):
    try:
        n = float(n)
    except Exception:
        return "0"
    if n >= 1e12:
        return f"{n/1e12:.2f}T"
    if n >= 1e9:
        return f"{n/1e9:.2f}B"
    if n >= 1e6:
        return f"{n/1e6:.2f}M"
    if n >= 1e3:
        return f"{n/1e3:.1f}K"
    return str(int(n))

class XuantamRejonEngine:
    def __init__(self):
        self.cfg = load_cfg()
        self.running = True
        self.stop_event = threading.Event()
        self.launch_lock = threading.Lock()
        self.compact_lock = threading.Lock()
        self.logs = []
        self.log_lock = threading.Lock()
        self.tab_states = {}
        self.last_launch_ts = {}
        self.offline_strikes = {}
        self.last_auto_compact_ts = time.time()

    def add_log(self, msg):
        ts = time.strftime("%H:%M:%S")
        with self.log_lock:
            self.logs.append(f"{C_DIM}[{ts}]{C_RESET} {msg}")
            if len(self.logs) > 7:
                self.logs.pop(0)

    def run_compact_all(self, reason="Auto [6]"):
        if not HAS_ROOT:
            return
        if not self.compact_lock.acquire(blocking=False):
            return
        try:
            self.last_auto_compact_ts = time.time()
            exec_shell("sync; echo 1 > /proc/sys/vm/drop_caches 2>/dev/null || true", timeout=4)
            target_mb = self.cfg.get("headless_memcg_target_mb", 420)
            pkgs = list(self.cfg.get("packages") or [])
            compacted_cnt = 0
            total_saved = 0
            for p_info in pkgs:
                if self.stop_event.is_set():
                    break
                pid = get_pkg_pid(p_info["pkg"], p_info.get("user_id", 0))
                if pid:
                    saved, rss_after = compact_tab_root(pid, p_info["pkg"], p_info.get("user_id", 0), target_mb)
                    compacted_cnt += 1
                    total_saved += saved
                    k = pkg_key(p_info["pkg"], p_info.get("user_id", 0))
                    if k in self.tab_states and rss_after > 0:
                        self.tab_states[k]["pss_mb"] = rss_after
            hp = get_system_health()
            if compacted_cnt > 0:
                self.add_log(
                    f"{C_GREEN}{reason}{C_RESET}: dọn {compacted_cnt} tab (-{total_saved}MB) │ RAM trống {hp['ram_avail_mb']}MB"
                )
        finally:
            self.compact_lock.release()

    def auto_compact_loop(self):
        self.stop_event.wait(12.0)
        if not self.stop_event.is_set() and self.cfg.get("auto_compact_enabled", True):
            self.run_compact_all("Auto [6] khởi động")

        while not self.stop_event.is_set():
            self.stop_event.wait(5.0)
            if self.stop_event.is_set():
                break
            interval = int(self.cfg.get("auto_compact_interval", 360) or 0)
            if interval <= 0:
                continue
            now = time.time()
            elapsed = now - self.last_auto_compact_ts
            if elapsed >= interval:
                self.run_compact_all(f"Auto [6] ({interval}s)")
                continue
            if elapsed >= 60:
                hp = get_system_health()
                if 0 < hp["ram_avail_mb"] < 450:
                    self.run_compact_all("Auto [6] khẩn cấp")

    def launch_tab(self, pkg, user_id=0, reason="Khởi chạy"):
        with self.launch_lock:
            k = pkg_key(pkg, user_id)
            uri = build_launch_uri(self.cfg.get("game_id"), self.cfg.get("private_server"))
            q_pkg = shlex.quote(pkg)
            q_uri = shlex.quote(uri)
            user_flag = f"--user {int(user_id)}" if int(user_id) != 0 else ""

            if get_pkg_pid(pkg, user_id):
                force_stop_pkg(pkg, user_id)
                r_delay = int(self.cfg.get("rejoin_delay", 6) or 6)
                if r_delay > 0:
                    time.sleep(min(r_delay, 10))

            exec_shell("logcat -c 2>/dev/null || true", timeout=2)
            rc = exec_shell(f"{ANDROID_AM} start {user_flag} -a android.intent.action.VIEW -d {q_uri} -p {q_pkg}")
            if rc != 0:
                exec_shell(f"{ANDROID_AM} start {user_flag} -a android.intent.action.VIEW -d {q_uri} {q_pkg}")

            self.last_launch_ts[k] = time.time()
            self.offline_strikes[k] = 0
            self.add_log(f"{C_CYAN}{reason}{C_RESET}: {pkg}")

    def sync_cookies_and_packages(self):
        self.cfg = load_cfg()
        pkgs = sync_packages_with_scan(self.cfg)
        cookies = read_cookies_file(COOKIES_PATH)
        if cookies and pkgs:
            self.add_log(f"Đang kiểm tra {len(cookies)} cookie...")
            verified = [v for v in (verify_cookie(c) for c in cookies) if v]
            accounts = []
            for idx, p_info in enumerate(pkgs):
                if idx < len(verified):
                    acc = verified[idx]
                    ok, msg = inject_cookie_to_pkg(p_info["pkg"], acc["cookie"], p_info["user_id"])
                    if ok:
                        accounts.append({
                            "pkg": p_info["pkg"],
                            "user_id": p_info["user_id"],
                            "uid": acc["uid"],
                            "username": acc["name"],
                            "cookie": acc["cookie"],
                        })
                        with _IDENT_LOCK:
                            _IDENT_CACHE[pkg_key(p_info["pkg"], p_info["user_id"])] = (time.time(), acc["uid"], acc["name"])
                        self.add_log(f"{C_GREEN}Nạp Cookie OK{C_RESET}: {acc['name']} -> {p_info['pkg']}")
                    else:
                        self.add_log(f"{C_RED}Lỗi nạp Cookie{C_RESET}: {p_info['pkg']} ({msg})")
            if accounts:
                self.cfg["accounts"] = accounts
        save_cfg(self.cfg)
        sync_delta_autoexec(self.cfg, pkgs)
        tune_kernel_and_dedup_root(pkgs, log_fn=self.add_log)
        self.add_log(f"{C_GREEN}Đồng bộ xong{C_RESET}: {len(pkgs)} clone | Màn đen + Anti-AFK v2.6")
        if self.cfg.get("auto_compact_enabled", True):
            self.run_compact_all("Auto [6] đồng bộ")

    def worker_loop(self):
        self.cfg = load_cfg()
        if self.cfg.get("auto_scan", True):
            sync_packages_with_scan(self.cfg)
            save_cfg(self.cfg)
        sync_delta_autoexec(self.cfg, self.cfg.get("packages", []))
        tune_kernel_and_dedup_root(self.cfg.get("packages", []), log_fn=self.add_log)
        self.add_log(f"{C_GREEN}{APP_NAME} {APP_VERSION} đã bật (Auto [6] mỗi {self.cfg.get('auto_compact_interval')}s){C_RESET}")

        while not self.stop_event.is_set():
            self.cfg = load_cfg()
            pkgs = [p for p in (self.cfg.get("packages") or []) if p.get("active", True)]
            max_tabs = int(self.cfg.get("max_tabs", 0) or 0)
            if max_tabs > 0:
                pkgs = pkgs[:max_tabs]

            now = time.time()
            acc_map = {pkg_key(a["pkg"], a.get("user_id", 0)): a for a in (self.cfg.get("accounts") or []) if a.get("pkg")}
            by_uid, by_name = read_local_bridge_telemetry(pkgs)

            for p_info in pkgs:
                k = pkg_key(p_info["pkg"], p_info["user_id"])
                if k not in acc_map:
                    uid, uname = read_pkg_identity_cached(p_info["pkg"], p_info["user_id"])
                    if uid or uname:
                        acc_map[k] = {"pkg": p_info["pkg"], "user_id": p_info["user_id"], "uid": uid, "username": uname}

            presence_map = check_presences_batch(list(acc_map.values()))

            pkg_pids = {}
            pid_to_key = {}
            for p_info in pkgs:
                k = pkg_key(p_info["pkg"], p_info["user_id"])
                pid = get_pkg_pid(p_info["pkg"], p_info["user_id"])
                pkg_pids[k] = pid
                for sp in str(pid or "").split():
                    if sp.isdigit():
                        pid_to_key[sp] = k

            snap = _batch_proc_snapshot(list(pid_to_key.keys())) if pid_to_key else {}
            logcat_errors = detect_disconnect_errors_batch(pid_to_key)
            launched_this_cycle = False
            wait_join = self.cfg.get("wait_join", LAUNCH_GRACE_SECONDS)
            max_strikes = int(self.cfg.get("offline_strikes", OFFLINE_STRIKES_TO_REJOIN) or OFFLINE_STRIKES_TO_REJOIN)

            for p_info in pkgs:
                if self.stop_event.is_set():
                    break
                pkg = p_info["pkg"]
                uid_user = int(p_info.get("user_id", 0))
                k = pkg_key(pkg, uid_user)
                acc = acc_map.get(k, {})
                rbx_uid = str(acc.get("uid") or "")
                rbx_name = str(acc.get("username") or "")

                pid = pkg_pids.get(k, "")
                main_pid = pick_main_pid(pid, snap) if pid else ""
                rss_mb = rss_from_batch(main_pid, snap) if main_pid else 0

                bridge_info = by_uid.get(rbx_uid) or by_name.get(rbx_name.lower()) or {}
                hb = bridge_info.get("hb", {})
                tel = bridge_info.get("tel", {})
                if not rbx_name and hb.get("username"):
                    rbx_name = str(hb["username"])

                in_game_hb = bool(hb) and (now - float(hb.get("ts", 0))) < 120 and not hb.get("error_code")
                in_game_api = (presence_map.get(rbx_uid) is True)
                in_game_udp = bool(main_pid) and udp_from_batch(main_pid, snap)
                is_online = bool(pid) and (in_game_hb or in_game_api or in_game_udp)

                err_code = hb.get("error_code") or logcat_errors.get(k) or ""
                in_grace = (now - self.last_launch_ts.get(k, 0)) < wait_join

                if not pid:
                    status_txt = "OFFLINE (Tắt)"
                elif err_code:
                    status_txt = f"ERR {err_code}"
                elif is_online:
                    status_txt = "IN-GAME"
                elif in_grace:
                    status_txt = "LOADING..."
                else:
                    status_txt = f"CHECK ({self.offline_strikes.get(k, 0)})"

                self.tab_states[k] = {
                    "pkg": pkg,
                    "user_id": uid_user,
                    "uid": rbx_uid,
                    "username": rbx_name or "Đang nhận...",
                    "pid": pid,
                    "pss_mb": rss_mb,
                    "status": status_txt,
                    "fps": hb.get("fps", ("UDP" if in_game_udp else "-")),
                    "gems": fmt_num(tel.get("gems", 0)) if tel else "-",
                }

                if not self.running:
                    continue

                if not pid:
                    if not launched_this_cycle:
                        self.launch_tab(pkg, uid_user, "Mở lại tab tắt")
                        launched_this_cycle = True
                    continue

                if in_grace:
                    continue

                if err_code:
                    if not launched_this_cycle:
                        self.launch_tab(pkg, uid_user, f"Rejoin lỗi {err_code}")
                        launched_this_cycle = True
                    continue

                if is_online:
                    self.offline_strikes[k] = 0
                else:
                    strikes = self.offline_strikes.get(k, 0) + 1
                    self.offline_strikes[k] = strikes
                    if strikes >= max_strikes and not launched_this_cycle:
                        self.launch_tab(pkg, uid_user, f"Rejoin ({strikes}/{max_strikes} strikes)")
                        launched_this_cycle = True

            self.stop_event.wait(self.cfg.get("delay", 30))

def read_key_nonblocking(timeout=2.5):
    if not HAS_TTY:
        time.sleep(timeout)
        return ""
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        rlist, _, _ = select.select([sys.stdin], [], [], timeout)
        if rlist:
            return sys.stdin.read(1)
        return ""
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

def prompt_input(label):
    sys.stdout.write(f"\n{C_CYAN}{C_BOLD}>> {label}{C_RESET}")
    sys.stdout.flush()
    try:
        return input().strip()
    except (EOFError, KeyboardInterrupt):
        return ""

def _pad(text, width):
    visible = re.sub(r"\033\[[0-9;]*m", "", text)
    extra = width - len(visible)
    return text + (" " * extra if extra > 0 else "")

ROW_W = 75

def render_tui(engine):
    cfg = engine.cfg
    sys_hp = get_system_health()
    root_badge = f"{C_GREEN}ROOT: OK{C_RESET}" if HAS_ROOT else f"{C_RED}NO ROOT{C_RESET}"
    run_badge = f"{C_GREEN}{C_BOLD}● CHẠY{C_RESET}" if engine.running else f"{C_YELLOW}{C_BOLD}■ DỪNG{C_RESET}"

    ac_int = int(cfg.get("auto_compact_interval", 360) or 0)
    if ac_int > 0:
        rem = max(0, int(ac_int - (time.time() - engine.last_auto_compact_ts)))
        ac_badge = f"{C_GREEN}Auto[6]: ON ({rem}s){C_RESET}"
    else:
        ac_badge = f"{C_RED}Auto[6]: OFF{C_RESET}"

    ps_link = cfg.get("private_server", "")
    target_str = f"VIP: {ps_link[:28]}..." if len(ps_link) > 28 else (f"VIP: {ps_link}" if ps_link else f"PlaceID: {cfg.get('game_id')}")

    lines = []
    lines.append("\033[H")
    lines.append(f"{C_CYAN}{C_BOLD}╔══════════════════════════════════════════════════════════════════════════╗{C_RESET}")
    lines.append(f"{C_CYAN}{C_BOLD}║  ⚡ {APP_NAME} ({APP_VERSION})      │  NO KEY • AUTO [6] ZRAM + AFK      ║{C_RESET}")
    lines.append(f"{C_CYAN}{C_BOLD}╠══════════════════════════════════════════════════════════════════════════╣{C_RESET}")
    lines.append(_pad(f"{C_CYAN}║{C_RESET} Rejoin: {run_badge} │ {root_badge} │ {ac_badge} │ FPS: {C_GREEN}{cfg.get('headless_idle_fps_cap')}f{C_RESET}", ROW_W) + f"{C_CYAN}║{C_RESET}")
    body = (
        f"{C_CYAN}║{C_RESET} CPU: {C_YELLOW}{sys_hp['cpu_pct']:>4.1f}%{C_RESET} │ "
        f"RAM: {C_YELLOW}{sys_hp['ram_used_mb']}/{sys_hp['ram_total_mb']}MB ({sys_hp['ram_pct']:.0f}%){C_RESET} │ "
        f"Swap Trống: {C_CYAN}{sys_hp['swap_free_mb']}MB{C_RESET}"
    )
    lines.append(_pad(body, ROW_W) + f"{C_CYAN}║{C_RESET}")
    body = (
        f"{C_CYAN}║{C_RESET} Mục tiêu: {C_WHITE}{target_str:<34}{C_RESET} │ Check: {C_WHITE}{cfg.get('delay')}s{C_RESET} │ "
        f"MemCG: {C_WHITE}{cfg.get('headless_memcg_target_mb')}MB{C_RESET}"
    )
    lines.append(_pad(body, ROW_W) + f"{C_CYAN}║{C_RESET}")
    lines.append(f"{C_CYAN}{C_BOLD}╠════╤══════════════════════╤══════════════════╤═══════════════╤═══════════╣{C_RESET}")
    lines.append(f"{C_CYAN}{C_BOLD}║ #  │ Gói / Clone          │ Tài khoản        │ Trạng thái    │ FPS / RAM ║{C_RESET}")
    lines.append(f"{C_CYAN}{C_BOLD}╠════╪══════════════════════╪══════════════════╪═══════════════╪═══════════╣{C_RESET}")

    pkgs = cfg.get("packages") or []
    if not pkgs:
        lines.append(f"{C_CYAN}║{C_RESET}    Chưa có gói Roblox nào. Nhấn phím {C_YELLOW}[2]{C_RESET} để quét Clone & nạp Cookie!          {C_CYAN}║{C_RESET}")
    else:
        for idx, p_info in enumerate(pkgs[:16], 1):
            k = pkg_key(p_info["pkg"], p_info.get("user_id", 0))
            st = engine.tab_states.get(k, {})
            short_pkg = p_info["pkg"].replace("com.roblox.", "rblx.")[:20]
            uname = str(st.get("username") or "Chờ nhận...")[:16]
            raw_status = str(st.get("status") or ("TẮT" if not p_info.get("active", True) else "CHỜ..."))[:13]
            if "IN-GAME" in raw_status:
                st_col = f"{C_GREEN}{raw_status:<13}{C_RESET}"
            elif "ERR" in raw_status or "OFFLINE" in raw_status:
                st_col = f"{C_RED}{raw_status:<13}{C_RESET}"
            else:
                st_col = f"{C_YELLOW}{raw_status:<13}{C_RESET}"
            fps_val = st.get("fps", "-")
            pss_val = f"{st.get('pss_mb', 0)}M" if st.get("pss_mb", 0) > 0 else "-"
            perf_str = f"{fps_val}f/{pss_val}"[:9]
            lines.append(
                f"{C_CYAN}║{C_RESET} {idx:<2} │ {short_pkg:<20} │ {uname:<16} │ {st_col} │ {perf_str:<9} {C_CYAN}║{C_RESET}"
            )

    lines.append(f"{C_CYAN}{C_BOLD}╠════╧══════════════════════╧══════════════════╧═══════════════╧═══════════╣{C_RESET}")
    lines.append(f"{C_CYAN}║{C_RESET} {C_BOLD}NHẬT KÝ HOẠT ĐỘNG NỘI BỘ:{C_RESET}                                                  {C_CYAN}║{C_RESET}")
    with engine.log_lock:
        recent_logs = list(engine.logs[-4:])
    if not recent_logs:
        lines.append(f"{C_CYAN}║{C_RESET}   {C_DIM}(Đang chờ sự kiện...){C_RESET}                                                   {C_CYAN}║{C_RESET}")
    else:
        for lg in recent_logs:
            lines.append(_pad(f"{C_CYAN}║{C_RESET}   {lg}", ROW_W) + f"{C_CYAN}║{C_RESET}")

    lines.append(f"{C_CYAN}{C_BOLD}╠══════════════════════════════════════════════════════════════════════════╣{C_RESET}")
    lines.append(f"{C_CYAN}║{C_RESET} {C_GREEN}[1]{C_RESET} Bật/Tắt Rejoin   {C_GREEN}[2]{C_RESET} Quét Clone & Cookie   {C_GREEN}[3]{C_RESET} Đổi Game ID / Link VIP   {C_CYAN}║{C_RESET}")
    lines.append(f"{C_CYAN}║{C_RESET} {C_GREEN}[4]{C_RESET} Sửa Script Lua   {C_GREEN}[5]{C_RESET} Bật/Tắt Màn Đen RAM   {C_GREEN}[6]{C_RESET} Ép Nén RAM Ngay        {C_CYAN}║{C_RESET}")
    lines.append(f"{C_CYAN}║{C_RESET} {C_GREEN}[7]{C_RESET} Mở Tất Cả Tab    {C_GREEN}[8]{C_RESET} Dừng Tất Cả Tab       {C_YELLOW}[9]{C_RESET} Cài Đặt   {C_RED}[0]{C_RESET} Thoát   {C_CYAN}║{C_RESET}")
    lines.append(f"{C_CYAN}{C_BOLD}╚══════════════════════════════════════════════════════════════════════════╝{C_RESET}")
    lines.append(f"{C_DIM}Thư mục dữ liệu nội bộ: {WORK_DIR}{C_RESET}\033[J")
    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()

def handle_menu_action(engine, key):
    if key == "1":
        engine.running = not engine.running
        state_msg = f"{C_GREEN}BẬT{C_RESET}" if engine.running else f"{C_YELLOW}TẠM DỪNG{C_RESET}"
        engine.add_log(f"Auto Rejoin: {state_msg}")
    elif key == "2":
        threading.Thread(target=engine.sync_cookies_and_packages, daemon=True).start()
    elif key == "3":
        gid = prompt_input(f"Nhập Place ID mới (hiện tại: {engine.cfg.get('game_id')} - Enter để giữ): ")
        vip = prompt_input("Nhập Link VIP / Share Link (nhập 'none' để xoá VIP, Enter để giữ): ")
        if gid:
            engine.cfg["game_id"] = gid
        if vip.lower() == "none":
            engine.cfg["private_server"] = ""
        elif vip:
            engine.cfg["private_server"] = vip
        save_cfg(engine.cfg)
        engine.add_log("Đã cập nhật Game ID / Link VIP")
    elif key == "4":
        print(f"\n{C_YELLOW}Dán nội dung Script Lua của bạn (gõ dòng chứa chữ END rồi nhấn Enter để lưu):{C_RESET}")
        buf = []
        while True:
            try:
                ln = input()
            except (EOFError, KeyboardInterrupt):
                break
            if ln.strip() == "END":
                break
            buf.append(ln)
        if buf:
            with open(SCRIPT_PATH, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(buf) + "\n")
            sync_delta_autoexec(engine.cfg, engine.cfg.get("packages", []))
            engine.add_log(f"Đã lưu & đồng bộ script.lua ({len(buf)} dòng)")
    elif key == "5":
        engine.cfg["headless_enabled"] = not bool(engine.cfg.get("headless_enabled", True))
        save_cfg(engine.cfg)
        sync_delta_autoexec(engine.cfg, engine.cfg.get("packages", []))
        st = "BẬT" if engine.cfg["headless_enabled"] else "TẮT"
        engine.add_log(f"Màn Đen Headless (No-3D + 5 FPS): {st}")
    elif key == "6":
        threading.Thread(target=engine.run_compact_all, args=("Thủ công [6]",), daemon=True).start()
    elif key == "7":
        def _launch_all():
            for p_info in (engine.cfg.get("packages") or []):
                if p_info.get("active", True):
                    engine.launch_tab(p_info["pkg"], p_info.get("user_id", 0), "Mở hàng loạt")
                    time.sleep(max(12, int(engine.cfg.get("stagger_delay", 22) or 22)))
        threading.Thread(target=_launch_all, daemon=True).start()
    elif key == "8":
        for p_info in (engine.cfg.get("packages") or []):
            force_stop_pkg(p_info["pkg"], p_info.get("user_id", 0))
        engine.add_log(f"{C_RED}Đã dừng toàn bộ tab Roblox{C_RESET}")
    elif key == "9":
        d_val = prompt_input(f"Chu kỳ kiểm tra Rejoin (giây) [hiện tại {engine.cfg.get('delay')}]: ")
        ac_val = prompt_input(f"Chu kỳ Auto [6] Dọn RAM (giây, 0=tắt) [hiện tại {engine.cfg.get('auto_compact_interval')}]: ")
        fps_val = prompt_input(f"FPS treo farm (4-30) [hiện tại {engine.cfg.get('headless_idle_fps_cap')}]: ")
        mem_val = prompt_input(f"Mục tiêu MemCG mỗi tab (MB) [hiện tại {engine.cfg.get('headless_memcg_target_mb')}]: ")
        max_val = prompt_input(f"Số tab tối đa (0 = không giới hạn) [hiện tại {engine.cfg.get('max_tabs')}]: ")
        if d_val.isdigit():
            engine.cfg["delay"] = max(8, int(d_val))
        if ac_val.isdigit():
            iv = int(ac_val)
            engine.cfg["auto_compact_interval"] = 0 if iv <= 0 else max(30, min(900, iv))
            engine.cfg["auto_compact_enabled"] = engine.cfg["auto_compact_interval"] > 0
        if fps_val.isdigit():
            engine.cfg["headless_idle_fps_cap"] = max(4, min(30, int(fps_val)))
        if mem_val.isdigit():
            engine.cfg["headless_memcg_target_mb"] = max(180, min(950, int(mem_val)))
        if max_val.isdigit():
            engine.cfg["max_tabs"] = max(0, int(max_val))
        save_cfg(engine.cfg)
        sync_delta_autoexec(engine.cfg, engine.cfg.get("packages", []))
        engine.add_log("Đã lưu cài đặt nâng cao")

def main():
    ensure_workspace_files()
    engine = XuantamRejonEngine()
    threading.Thread(target=engine.worker_loop, daemon=True).start()
    threading.Thread(target=engine.auto_compact_loop, daemon=True).start()

    try:
        while not engine.stop_event.is_set():
            render_tui(engine)
            key = read_key_nonblocking(timeout=2.5)
            if key == "0":
                engine.stop_event.set()
                break
            elif key in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
                handle_menu_action(engine, key)
    except KeyboardInterrupt:
        engine.stop_event.set()
    finally:
        print(f"\n{C_YELLOW}Đã thoát {APP_NAME}.{C_RESET}")

if __name__ == "__main__":
    main()
