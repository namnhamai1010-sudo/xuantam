#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
  XUANTAM REJOIN v5.6 - Multi-Account Roblox Auto-Rejoin + Web Cloud Sync
  Platform   : Android / Redfinger Cloud Phone (Termux + Root)
  Default    : Pet Simulator 99 (Place ID: 8737899170)
  Fixes v5.6 :
    - Interactive Setup Menu FIRST (Never auto-launches tabs before setup)
    - Anti-Rejoin-Loop & Anti-Crash Shield (Purges stale heartbeat on launch,
      reuses /proc snapshot, lowers Roblox 3D memory footprint, LMKD guard)
    - Fixed PS99 Personal Leaderboard Scanner (Checks GetLocal, GetLocalData,
      GetPlayer, Get array entries by UserId, Save.LeaderboardContests & HUD)
    - Fixed PS99 Full Inventory + RAP + Asset IDs (Dot-call Types[cls].From,
      per-type caching, non-blocking yield, Pets/Items/Potions/Enchants/Misc)
================================================================================
"""

import os
import re
import sys
import time
import json
import glob
import uuid
import base64
import shutil
import random
import sqlite3
import zipfile
import threading
import subprocess
import urllib.error
import urllib.request
from urllib.parse import urlparse, parse_qs

try:
    import ssl as _ssl_mod
    HAS_WORKING_SSL = True
except Exception:
    _ssl_mod = None
    HAS_WORKING_SSL = False

try:
    import termios
except Exception:
    termios = None

# ==============================================================================
# CONSTANTS & DEFAULT CONFIGURATION (PET SIMULATOR 99 PRE-SET)
# ==============================================================================
APP_TITLE = "XUANTAM"
APP_VERSION = "v5.6"
PS99_PLACE_ID = "8737899170"
PS99_UNIVERSE_ID = 3317771874

DEFAULT_DISCORD_HWID_URL = (
    "https://discord.com/channels/1453032030328721438/1539179968737706024/1541511232480219288"
)

BASE_DIR = "/storage/emulated/0/Download/xuantam_rejoin"
if not os.path.exists("/storage/emulated/0/Download"):
    BASE_DIR = os.path.expanduser("~/xuantam_rejoin")

CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
PACKAGES_PATH = os.path.join(BASE_DIR, "packages.json")
COOKIES_POOL_PATH = "/storage/emulated/0/Download/cookies.txt"
CUSTOM_POOL_PATH = os.path.join(BASE_DIR, "custom_accounts.txt")

DEFAULT_CONFIG = {
    "default_place_id": PS99_PLACE_ID,
    "active_launch_uri": f"roblox://placeId={PS99_PLACE_ID}",
    "active_label": f"Pet Sim 99 ({PS99_PLACE_ID})",
    "active_vng_launch_uri": "",
    "active_vng_label": "",
    "check_executor_method": "auto",
    "change_accounts": False,
    "change_accounts_custom": False,
    "change_acc_face_id": False,
    "change_acc_captcha_lock": True,
    "check_ui_time": 180,
    "boot_grace_sec": 160,
    "boot_settle_sec": 60,
    "noka_auth_wait_sec": 4,
    "crash_cooldown_sec": 22,
    "auto_clear_cache_on_crash": True,
    "auto_block": False,
    "hold_delta_mode": "auto",
    "stagger_delay_sec": 40,
    "loop_interval_sec": 6,
    "sync_interval_sec": 18,
    "autoexec_audit_sec": 15,
    "auto_sync_packages": True,
    "ram_pause_threshold": 92.0,
    "ram_kill_threshold": 97.0,
    "heartbeat_timeout_sec": 135,
    "auto_deploy_lua": True,
    "mask_usernames": True,
    "auto_reset_hwid": False,
    "discord_token": "",
    "discord_hwid_url": DEFAULT_DISCORD_HWID_URL,
    "hwid_reset_cooldown_sec": 60,
    "web_sync_enabled": False,
    "web_panel_url": "",
    "web_api_key": "",
    "device_name": "",
    "web_sync_interval_sec": 12,
    "blocked_accounts": [],
    "used_cookies": []
}

# ANSI Color Palette
C_RESET  = "\033[0m"
C_BOLD   = "\033[1m"
C_DIM    = "\033[2m"
C_CYAN   = "\033[96m"
C_BLUE   = "\033[94m"
C_GREEN  = "\033[92m"
C_YELLOW = "\033[93m"
C_RED    = "\033[91m"
C_WHITE  = "\033[97m"
C_PURPLE = "\033[95m"

ASCII_BANNER = f"""{C_BOLD}{C_BLUE}
 ██╗  ██╗██╗   ██╗ █████╗ ███╗   ██╗████████╗ █████╗ ███╗   ███╗
 ╚██╗██╔╝██║   ██║██╔══██╗████╗  ██║╚══██╔══╝██╔══██╗████╗ ████║
  ╚███╔╝ ██║   ██║███████║██╔██╗ ██║   ██║   ███████║██╔████╔██║
  ██╔██╗ ██║   ██║██╔══██║██║╚██╗██║   ██║   ██╔══██║██║╚██╔╝██║
 ██╔╝ ██╗╚██████╔╝██║  ██║██║ ╚████║   ██║   ██║  ██║██║ ╚═╝ ██║
 ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝   ╚═╝  ╚═╝╚═╝     ╚═╝{C_RESET}"""

# ==============================================================================
# EMBEDDED LUA AUTOEXECUTE SUITE (FULL INVENTORY + RAP + PERSONAL RANK + LOW RAM)
# ==============================================================================
LUA_CONSOLE_BRIDGE = r"""-- Managed by XUANTAM REJOIN v5.6: Full PS99 Inventory + Personal Leaderboard + Heartbeat + Low-RAM
local BRIDGE_VER = 26
if getgenv and getgenv().__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER then return end
if getgenv then
    getgenv().__XUANTAM_CONSOLE_BRIDGE = true
    getgenv().__XUANTAM_CONSOLE_BRIDGE_VER = BRIDGE_VER
end

task.spawn(function()
    local Players = game:GetService("Players")
    local HttpService = game:GetService("HttpService")
    local RunService = game:GetService("RunService")
    local GuiService = game:GetService("GuiService")
    local UserInputService = game:GetService("UserInputService")
    local CoreGui = nil
    pcall(function() CoreGui = game:GetService("CoreGui") end)
    local ReplicatedStorage = nil
    pcall(function() ReplicatedStorage = game:GetService("ReplicatedStorage") end)

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    if not writefile then return end

    -- Lightweight RAM & GPU saver (prevents Redfinger OOM crash without touching user scripts)
    pcall(function()
        local Lighting = game:GetService("Lighting")
        Lighting.GlobalShadows = false
        Lighting.FogEnd = 9e9
    end)
    pcall(function()
        settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
    end)
    pcall(function()
        local ugs = UserSettings():GetService("UserGameSettings")
        ugs.SavedQualityLevel = Enum.SavedQualitySetting.QualityLevel1
    end)

    local uid = tostring(lp.UserId)
    local myUserIdNum = tonumber(lp.UserId) or 0
    local rootDir = "oc_bridge"
    local acctDir = rootDir .. "/" .. uid
    local function ensureDirs()
        if makefolder then
            if not (isfolder and isfolder(rootDir)) then pcall(makefolder, rootDir) end
            if not (isfolder and isfolder(acctDir)) then pcall(makefolder, acctDir) end
        end
    end
    ensureDirs()
    local hbPath = acctDir .. "/heartbeat.json"
    local telPath = acctDir .. "/telemetry.json"

    local frames = 0
    local lastWin = os.clock()
    RunService.Heartbeat:Connect(function()
        frames = frames + 1
    end)

    local function detectDisconnect()
        local errCode = 0
        pcall(function()
            local ec = GuiService:GetErrorCode()
            if ec and ec.Value and ec.Value > 0 then errCode = ec.Value end
        end)
        if errCode > 0 then return tostring(errCode), true end

        local hasPrompt = false
        local promptCode = ""
        pcall(function()
            if not CoreGui then return end
            local rpq = CoreGui:FindFirstChild("RobloxPromptGui")
            local ov = rpq and rpq:FindFirstChild("promptOverlay")
            local ep = ov and ov:FindFirstChild("ErrorPrompt")
            if ep and (not ep:IsA("GuiObject") or ep.Visible) then
                hasPrompt = true
                for _, d in ipairs(ep:GetDescendants()) do
                    if d:IsA("TextLabel") and type(d.Text) == "string" and d.Text ~= "" then
                        local hit = string.match(d.Text, "Error Code:%s*(%d+)") or string.match(d.Text, "%((%d%d%d)%)")
                        if hit then promptCode = hit break end
                    end
                end
            end
        end)
        if hasPrompt then
            return (promptCode ~= "" and promptCode or "PROMPT"), true
        end
        return "", false
    end

    -- ==========================================================================
    -- PS99 PERSONAL LEADERBOARD SCANNER + RIGHT HUD
    -- ==========================================================================
    local env = (type(getgenv) == "function" and getgenv()) or _G
    local userCfg = type(env.LeaderboardConfig) == "table" and env.LeaderboardConfig or {}

    local function ParseStringList(val)
        local list = {}
        if type(val) == "string" then
            for part in val:gmatch("[^,]+") do
                local trimmed = part:match("^%s*(.-)%s*$")
                if trimmed ~= "" then table.insert(list, trimmed) end
            end
        elseif type(val) == "table" then
            for _, v in ipairs(val) do
                if type(v) == "string" then
                    local trimmed = v:match("^%s*(.-)%s*$")
                    if trimmed ~= "" then table.insert(list, trimmed) end
                end
            end
        end
        return list
    end

    local PREFERRED_KEYWORDS = ParseStringList(userCfg.PreferredKeyword or userCfg.PREFERRED_KEYWORDS)
    local EXCLUDED_BOARDS = {
        RAP = true,
        Power = true,
        Clans = true,
        BestPet = true,
        Achievements = true,
        Quests = true,
        MysteryStoreSales = true,
    }
    for _, extraExclude in ipairs(ParseStringList(userCfg.ExcludeBoards)) do
        EXCLUDED_BOARDS[extraExclude] = true
    end

    local COLOR_UP_HEX = "#3CE87A"
    local COLOR_DOWN_HEX = "#FF4D4F"
    local MAX_DISPLAY_ORDER = 2147483647
    local HUD_GUI_NAME = "Auto_Leaderboard_HUD"

    local function EscapeRichText(str)
        return tostring(str or "")
            :gsub("&", "&amp;")
            :gsub("<", "&lt;")
            :gsub(">", "&gt;")
    end

    local function FormatCommas(value, fallback)
        if type(value) ~= "number" or value ~= value or value == math.huge or value == -math.huge then
            return fallback or "0"
        end
        local digits = string.format("%.0f", math.floor(math.abs(value)))
        local formatted = (digits:reverse():gsub("(%d%d%d)", "%1,"):reverse():gsub("^,", ""))
        if value < 0 then return "-" .. formatted end
        return formatted
    end

    local function FormatDeltaBadge(delta)
        if type(delta) ~= "number" or delta == 0 then return "" end
        if delta > 0 then
            return string.format(' | <font color="%s"><b>↑ %s</b></font>', COLOR_UP_HEX, FormatCommas(delta))
        else
            return string.format(' | <font color="%s"><b>↓ %s</b></font>', COLOR_DOWN_HEX, FormatCommas(math.abs(delta)))
        end
    end

    local function SafeRequire(parent, ...)
        local cur = parent
        for _, name in ipairs({ ... }) do
            if not cur then return nil end
            cur = cur:FindFirstChild(name)
        end
        if not cur or not cur:IsA("ModuleScript") then return nil end
        local ok, mod = pcall(require, cur)
        return ok and mod or nil
    end

    local function GetVietnamTime()
        return os.date("!%H:%M:%S", os.time() + 7 * 3600)
    end

    local LeaderboardCmds = nil
    local SaveModule = nil
    local boardMetaCache = {}
    local boardContestFlag = {}
    local boardSourceHint = {}

    local function GetLibrary()
        return ReplicatedStorage and ReplicatedStorage:FindFirstChild("Library")
    end

    local function GetSaveData()
        if not SaveModule then
            local lib = GetLibrary()
            if lib then SaveModule = SafeRequire(lib, "Client", "Save") end
        end
        if SaveModule and type(SaveModule.Get) == "function" then
            local ok, d = pcall(SaveModule.Get)
            if ok and type(d) == "table" then return d end
        end
        return nil
    end

    local function GetLeaderboardCmds()
        if LeaderboardCmds then return LeaderboardCmds end
        local lib = GetLibrary()
        if lib then
            LeaderboardCmds = SafeRequire(lib, "Client", "LeaderboardCmds")
        end
        return LeaderboardCmds
    end

    local function CollectCandidateBoardIds()
        local ids = {}
        local seen = {}

        local function AddId(id, meta, isContest, sourceHint)
            if type(id) == "string" and id ~= "" and not seen[id] then
                seen[id] = true
                table.insert(ids, id)
            end
            if type(id) == "string" then
                if type(meta) == "table" and not boardMetaCache[id] then
                    boardMetaCache[id] = meta
                end
                if isContest then
                    boardContestFlag[id] = true
                end
                if type(sourceHint) == "string" and sourceHint ~= "" then
                    boardSourceHint[id] = sourceHint
                end
            end
        end

        local dirNames = { "LeaderboardContests", "LeaderboardsV2", "Leaderboards" }
        local lib = GetLibrary()
        local dir = lib and lib:FindFirstChild("Directory")
        if dir then
            for _, dName in ipairs(dirNames) do
                local isContest = (dName == "LeaderboardContests")
                local mod = SafeRequire(dir, dName)
                if type(mod) == "table" then
                    for k, v in pairs(mod) do
                        local bKey = type(k) == "string" and k or (type(v) == "table" and tostring(v.Id or v.BoardId or "")) or ""
                        if bKey ~= "" then AddId(bKey, v, isContest, dName) end
                    end
                end
            end
        end

        local rawDir = ReplicatedStorage and ReplicatedStorage:FindFirstChild("__DIRECTORY")
        if rawDir then
            for _, dName in ipairs(dirNames) do
                local isContest = (dName == "LeaderboardContests")
                local folder = rawDir:FindFirstChild(dName)
                if folder then
                    if folder:IsA("ModuleScript") then
                        local ok, mod = pcall(require, folder)
                        if ok and type(mod) == "table" then
                            for k, v in pairs(mod) do
                                AddId(k, v, isContest, folder:GetFullName())
                            end
                        end
                    else
                        for _, child in ipairs(folder:GetChildren()) do
                            if child:IsA("ModuleScript") then
                                local ok, mod = pcall(require, child)
                                AddId(child.Name, ok and mod or nil, isContest, child:GetFullName())
                            elseif child:IsA("Folder") then
                                for _, sub in ipairs(child:GetChildren()) do
                                    if sub:IsA("ModuleScript") then
                                        local ok, mod = pcall(require, sub)
                                        AddId(sub.Name, ok and mod or nil, isContest, sub:GetFullName())
                                    end
                                end
                            end
                        end
                    end
                end
            end
        end

        local cmds = GetLeaderboardCmds()
        if cmds and type(cmds.GetAll) == "function" then
            local okAll, allBoards = pcall(cmds.GetAll)
            if okAll and type(allBoards) == "table" then
                for k, v in pairs(allBoards) do
                    if type(k) == "string" then
                        AddId(k, type(v) == "table" and v or nil, false, nil)
                    elseif type(v) == "string" then
                        AddId(v, nil, false, nil)
                    elseif type(v) == "table" and (v.Id or v.BoardId or v.Name) then
                        AddId(tostring(v.Id or v.BoardId or v.Name), v, false, nil)
                    end
                end
            end
        end

        local saveData = GetSaveData()
        if type(saveData) == "table" then
            for _, sKey in ipairs({ "LeaderboardContests", "Leaderboards" }) do
                if type(saveData[sKey]) == "table" then
                    for k, v in pairs(saveData[sKey]) do
                        if type(k) == "string" then
                            AddId(k, type(v) == "table" and v or nil, sKey == "LeaderboardContests", sKey)
                        end
                    end
                end
            end
        end

        return ids
    end

    local function ParseRankNum(val)
        if type(val) == "number" then
            if val >= 1 and val == val and val < math.huge then return math.floor(val) end
        elseif type(val) == "string" then
            local clean = val:gsub("[,#%s]", "")
            local n = tonumber(clean)
            if n and n >= 1 and n < math.huge then return math.floor(n) end
        end
        return nil
    end

    local function ParseScoreNum(val)
        if type(val) == "number" then
            if val >= 0 and val == val and val < math.huge then return math.floor(val) end
        elseif type(val) == "string" then
            local clean = val:gsub("[,%s]", "")
            local n = tonumber(clean)
            if n and n >= 0 and n < math.huge then return math.floor(n) end
        end
        return 0
    end

    local function ExtractRankAndScoreFromObj(obj, depth)
        depth = depth or 0
        if type(obj) ~= "table" or depth > 2 then return nil, 0 end

        -- 1. Direct fields on LocalPlayer / MyData / Player / Root
        for _, subKey in ipairs({ "LocalPlayer", "MyData", "Player", "Personal", "Self" }) do
            if type(obj[subKey]) == "table" then
                local r = ParseRankNum(obj[subKey].GlobalRank or obj[subKey].Rank or obj[subKey].Position or obj[subKey].Placement)
                local s = ParseScoreNum(obj[subKey].Score or obj[subKey].Points or obj[subKey].Value)
                if r or s > 0 then return r, s end
            end
        end

        local directR = ParseRankNum(obj.GlobalRank or obj.MyRank or obj.Rank or obj.Position or obj.Placement)
        local directS = ParseScoreNum(obj.MyScore or obj.Score or obj.Points or obj.Value)
        if directR or directS > 0 then
            -- Verify it's not another player's row
            local rowUid = tonumber(obj.UserId or obj.PlayerId or obj.OwnerId or obj.User)
            if not rowUid or rowUid == myUserIdNum then
                return directR, directS
            end
        end

        -- 2. Array of top entries (PS99 LeaderboardCmds.Get returns array of {UserId, Score, Rank})
        for idx, entry in ipairs(obj) do
            if type(entry) == "table" then
                local eUid = tonumber(entry.UserId or entry.PlayerId or entry.Id or entry.User or entry.uid)
                local eName = tostring(entry.Username or entry.Name or "")
                if (eUid and eUid == myUserIdNum) or (eName ~= "" and eName == lp.Name) then
                    local r = ParseRankNum(entry.GlobalRank or entry.Rank or entry.Position or entry.Placement) or idx
                    local s = ParseScoreNum(entry.Score or entry.Points or entry.Value)
                    return r, s
                end
            end
        end

        -- 3. Nested list containers (Entries, Leaderboard, Top, List, Data)
        for _, listKey in ipairs({ "Entries", "Leaderboard", "Top", "List", "Data", "Players" }) do
            if type(obj[listKey]) == "table" then
                local r, s = ExtractRankAndScoreFromObj(obj[listKey], depth + 1)
                if r or s > 0 then return r, s end
            end
        end

        return nil, 0
    end

    local function QueryBoard(boardId)
        local cmds = GetLeaderboardCmds()
        local rank, score, rawState = nil, 0, nil

        if cmds then
            -- Try dedicated local-player query methods first
            for _, fnName in ipairs({ "GetLocal", "GetLocalData", "GetPersonal" }) do
                if type(cmds[fnName]) == "function" then
                    local okL, stL = pcall(cmds[fnName], boardId)
                    if okL and stL ~= nil then
                        if type(stL) == "number" then
                            local r = ParseRankNum(stL)
                            if r then rank = r end
                        elseif type(stL) == "table" then
                            rawState = stL
                            rank, score = ExtractRankAndScoreFromObj(stL, 0)
                        end
                        if rank or score > 0 then return rank, score, rawState end
                    end
                end
            end

            if type(cmds.GetPlayer) == "function" then
                local okP, stP = pcall(cmds.GetPlayer, boardId, myUserIdNum)
                if okP and type(stP) == "table" then
                    rawState = rawState or stP
                    rank, score = ExtractRankAndScoreFromObj(stP, 0)
                    if rank or score > 0 then return rank, score, rawState end
                end
            end

            if type(cmds.GetRank) == "function" then
                local okR, rVal = pcall(cmds.GetRank, boardId)
                if okR then rank = ParseRankNum(rVal) or rank end
            end
            if type(cmds.GetScore) == "function" then
                local okS, sVal = pcall(cmds.GetScore, boardId)
                if okS then score = math.max(score, ParseScoreNum(sVal)) end
            end
            if rank or score > 0 then return rank, score, rawState end

            -- Standard Get / GetData returning full leaderboard list
            for _, fnName in ipairs({ "Get", "GetData" }) do
                if type(cmds[fnName]) == "function" then
                    local okG, stG = pcall(cmds[fnName], boardId)
                    if okG and type(stG) == "table" then
                        rawState = rawState or stG
                        local r, s = ExtractRankAndScoreFromObj(stG, 0)
                        if r then rank = r end
                        if s > score then score = s end
                        if rank or score > 0 then return rank, score, rawState end
                    end
                end
            end
        end

        -- Check Save.Get() cached contest/leaderboard data
        local saveData = GetSaveData()
        if type(saveData) == "table" then
            for _, sKey in ipairs({ "LeaderboardContests", "Leaderboards" }) do
                local bucket = saveData[sKey]
                if type(bucket) == "table" and type(bucket[boardId]) == "table" then
                    local r, s = ExtractRankAndScoreFromObj(bucket[boardId], 0)
                    if r then rank = r end
                    if s > score then score = s end
                end
            end
        end

        return rank, score, rawState
    end

    local function ScanWorkspaceLeaderboardFallback()
        local bestR, bestS, bestName = nil, 0, nil
        pcall(function()
            local things = workspace:FindFirstChild("__THINGS")
            local lbFolder = things and things:FindFirstChild("Leaderboards")
            if not lbFolder then return end
            for _, model in ipairs(lbFolder:GetChildren()) do
                local bName = model.Name
                if not EXCLUDED_BOARDS[bName] then
                    for _, desc in ipairs(model:GetDescendants()) do
                        if desc:IsA("TextLabel") then
                            local txt = desc.Text or ""
                            -- Match local player's personal footer label e.g. "#142" or "Rank #142"
                            local par = desc.Parent
                            if par and (string.find(string.lower(par.Name), "local") or string.find(string.lower(par.Name), "your") or string.find(string.lower(par.Name), "player")) then
                                local m = string.match(txt, "#([%d,]+)")
                                if m then
                                    local r = ParseRankNum(m)
                                    if r and (not bestR or r < bestR) then
                                        bestR = r
                                        bestName = bName
                                    end
                                end
                            end
                        end
                    end
                end
            end
        end)
        return bestR, bestS, bestName
    end

    local function GetBoardTimestamps(meta, state)
        local startTs, endTs = 0, 0
        local function Scan(tbl)
            if type(tbl) ~= "table" then return end
            local s = tonumber(tbl.StartTime or tbl.StartTimestamp or tbl.StartsAt)
            if s and s > 1000000000 and s > startTs then startTs = s end
            local e = tonumber(tbl.EndTime or tbl.EndTimestamp or tbl.ExpireTime or tbl.EndsAt or tbl.FinishTime)
            if e and e > 1000000000 and e > endTs then endTs = e end
        end
        Scan(meta)
        Scan(state)
        if type(state) == "table" then
            Scan(state.Config)
            Scan(state.Metadata)
        end
        return startTs, endTs
    end

    local function IsPsxBoard(boardId, meta, state)
        local idLower = string.lower(tostring(boardId or ""))
        if string.find(idLower, "psx", 1, true) or string.find(idLower, "petsimx", 1, true) then
            return true
        end
        local hintLower = string.lower(tostring(boardSourceHint[boardId] or ""))
        if hintLower ~= "" and string.find(hintLower, "psx", 1, true) then
            return true
        end
        local function CheckTable(tbl)
            if type(tbl) ~= "table" then return false end
            if tbl.IsPSX == true or tbl.PSX == true then return true end
            for _, field in ipairs({ tbl.World, tbl.Game, tbl.Category, tbl.Group, tbl.Tag, tbl.Title, tbl.DisplayName }) do
                if type(field) == "string" then
                    local fl = string.lower(field)
                    if string.find(fl, "psx", 1, true) or string.find(fl, "pet simulator x", 1, true) then
                        return true
                    end
                end
            end
            return false
        end
        if CheckTable(meta) or CheckTable(state) then return true end
        if type(state) == "table" and (CheckTable(state.Config) or CheckTable(state.Metadata)) then
            return true
        end
        return false
    end

    local function IsBoardExpiredOrInactive(boardId, meta, state, hasMyRank)
        if EXCLUDED_BOARDS[boardId] then return true end
        if IsPsxBoard(boardId, meta, state) then return true end
        if hasMyRank then return false end

        local nowUnix = os.time()
        local function CheckFlags(tbl)
            if type(tbl) ~= "table" then return false end
            if tbl.Ended == true or tbl.Expired == true or tbl.Archived == true or tbl.Disabled == true or tbl.Hidden == true then
                return true
            end
            if tbl.Active == false or tbl.Enabled == false then
                return true
            end
            return false
        end
        if CheckFlags(meta) or CheckFlags(state) then return true end
        if type(state) == "table" and (CheckFlags(state.Config) or CheckFlags(state.Metadata)) then
            return true
        end

        local startTs, endTs = GetBoardTimestamps(meta, state)
        if endTs > 0 and endTs <= nowUnix then return true end
        if startTs > 0 and startTs > (nowUnix + 60) then return true end
        return false
    end

    local cachedBoardList = nil
    local lastListScan = 0
    local hudTracker = {}

    local function UpdateHudDeltas(b)
        local id = b and b.boardId
        if not id or id == "None" then return end
        local st = hudTracker[id]
        if not st then
            st = {
                lastRank = b.rank,
                rankDelta = 0,
                lastScore = (b.score and b.score > 0) and b.score or nil,
                scoreDelta = 0,
            }
            hudTracker[id] = st
        else
            if type(b.rank) == "number" then
                if type(st.lastRank) == "number" and b.rank ~= st.lastRank then
                    st.rankDelta = st.lastRank - b.rank
                end
                st.lastRank = b.rank
            end
            if type(b.score) == "number" and b.score > 0 then
                if type(st.lastScore) == "number" and b.score ~= st.lastScore then
                    st.scoreDelta = b.score - st.lastScore
                end
                st.lastScore = b.score
            end
        end
    end

    local function ScanPS99PersonalLeaderboards()
        if tonumber(game.GameId) ~= 3317771874 then
            return { boardId = "None", rank = nil, score = 0 }, {}
        end
        local now = os.clock()
        if not cachedBoardList or #cachedBoardList == 0 or (now - lastListScan) >= 15 then
            lastListScan = now
            cachedBoardList = CollectCandidateBoardIds()
        end

        local nowUnix = os.time()
        local validBoards = {}

        for idx, boardId in ipairs(cachedBoardList) do
            local meta = boardMetaCache[boardId]
            local rank, score, rawState = QueryBoard(boardId)
            local hasMyRank = (type(rank) == "number" and rank >= 1)

            if not IsBoardExpiredOrInactive(boardId, meta, rawState, hasMyRank) then
                local hasActivity = hasMyRank or (score > 0)
                local startTs, endTs = GetBoardTimestamps(meta, rawState)
                local isTimedActive = (endTs > nowUnix)
                local isContest = boardContestFlag[boardId] or (type(meta) == "table" and meta.Rewards ~= nil)
                local metaOrder = (type(meta) == "table" and tonumber(meta.Order or meta.Index)) or 0
                local dispName = (type(meta) == "table" and tostring(meta.DisplayName or meta.Title or boardId)) or boardId

                local priority = 1
                if hasMyRank then priority = priority + 25 end
                if isTimedActive then priority = priority + 8
                elseif isContest then priority = priority + 5 end
                if hasActivity then priority = priority + 2 end

                local idLower = string.lower(boardId)
                for _, kw in ipairs(PREFERRED_KEYWORDS) do
                    if kw ~= "" and string.find(idLower, string.lower(kw), 1, true) then
                        priority = priority + 20
                        break
                    end
                end

                table.insert(validBoards, {
                    boardId = boardId,
                    name = dispName,
                    rank = rank,
                    score = score,
                    priority = priority,
                    startTs = startTs,
                    endTs = endTs,
                    metaOrder = metaOrder,
                    order = idx,
                })
            end
        end

        if #validBoards == 0 or not validBoards[1].rank then
            local wsR, wsS, wsName = ScanWorkspaceLeaderboardFallback()
            if wsR and wsName then
                table.insert(validBoards, 1, {
                    boardId = wsName,
                    name = wsName,
                    rank = wsR,
                    score = wsS,
                    priority = 50,
                    startTs = 0,
                    endTs = 0,
                    metaOrder = 0,
                    order = 999,
                })
            end
        end

        table.sort(validBoards, function(a, b)
            if a.priority ~= b.priority then return a.priority > b.priority end
            if a.rank and b.rank and a.rank ~= b.rank then return a.rank < b.rank end
            if a.startTs ~= b.startTs then return a.startTs > b.startTs end
            if a.endTs ~= b.endTs then return a.endTs > b.endTs end
            if a.metaOrder ~= b.metaOrder then return a.metaOrder > b.metaOrder end
            return a.order > b.order
        end)

        local primary = validBoards[1] or { boardId = "None", name = "None", rank = nil, score = 0 }
        UpdateHudDeltas(primary)

        local exportList = {}
        for idx, vb in ipairs(validBoards) do
            UpdateHudDeltas(vb)
            local st = hudTracker[vb.boardId]
            local rkNum = type(vb.rank) == "number" and vb.rank or 0
            table.insert(exportList, {
                id = vb.boardId,
                name = vb.name or vb.boardId,
                rank = rkNum,
                rank_text = rkNum > 0 and ("#" .. FormatCommas(rkNum)) or "Unranked",
                rank_delta = st and st.rankDelta or 0,
                score = vb.score or 0,
                score_delta = st and st.scoreDelta or 0,
                is_latest = (idx == 1),
            })
        end

        return primary, exportList
    end

    local function CreateRightHud()
        if tonumber(game.GameId) ~= 3317771874 then return end
        local guiParent = nil
        if type(gethui) == "function" then
            local ok, hui = pcall(gethui)
            if ok and hui then guiParent = hui end
        end
        if not guiParent and CoreGui then guiParent = CoreGui end
        if not guiParent then
            guiParent = lp:FindFirstChild("PlayerGui") or lp:WaitForChild("PlayerGui", 15)
        end
        if not guiParent then return end

        local old = guiParent:FindFirstChild(HUD_GUI_NAME)
        if old then pcall(old.Destroy, old) end

        local W, H = 275, 114
        local sg = Instance.new("ScreenGui")
        sg.Name = HUD_GUI_NAME
        sg.ResetOnSpawn = false
        sg.DisplayOrder = MAX_DISPLAY_ORDER
        sg.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
        sg.IgnoreGuiInset = true
        sg.Parent = guiParent

        local frame = Instance.new("Frame")
        frame.Name = "LeaderboardBox"
        frame.Size = UDim2.new(0, W, 0, H)
        frame.Position = UDim2.new(1, -(W + 12), 0, 56)
        frame.BackgroundColor3 = Color3.fromRGB(16, 18, 22)
        frame.BackgroundTransparency = 0.15
        frame.BorderSizePixel = 0
        frame.Active = true
        frame.ZIndex = 100
        frame.Parent = sg

        local corner = Instance.new("UICorner")
        corner.CornerRadius = UDim.new(0, 10)
        corner.Parent = frame

        local stroke = Instance.new("UIStroke")
        stroke.Color = Color3.fromRGB(36, 196, 255)
        stroke.Thickness = 1.4
        stroke.Transparency = 0.1
        stroke.Parent = frame

        local title = Instance.new("TextLabel")
        title.Size = UDim2.new(1, -18, 0, 20)
        title.Position = UDim2.new(0, 10, 0, 5)
        title.BackgroundTransparency = 1
        title.Text = "AUTO LB PS99"
        title.Font = Enum.Font.GothamBold
        title.TextSize = 12
        title.TextColor3 = Color3.fromRGB(48, 208, 255)
        title.TextXAlignment = Enum.TextXAlignment.Left
        title.ZIndex = 101
        title.Parent = frame

        local body = Instance.new("TextLabel")
        body.Size = UDim2.new(1, -18, 1, -26)
        body.Position = UDim2.new(0, 10, 0, 25)
        body.BackgroundTransparency = 1
        body.RichText = true
        body.Text = "Đang quét BXH PS99..."
        body.Font = Enum.Font.GothamMedium
        body.TextSize = 11
        body.LineHeight = 1.18
        body.TextColor3 = Color3.fromRGB(242, 246, 250)
        body.TextXAlignment = Enum.TextXAlignment.Left
        body.TextYAlignment = Enum.TextYAlignment.Top
        body.TextWrapped = true
        body.ZIndex = 101
        body.Parent = frame

        local dragging = false
        local activeInput = nil
        local dragStart = Vector2.zero
        local startPos = frame.Position
        frame.InputBegan:Connect(function(input)
            if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
                dragging = true
                activeInput = input
                dragStart = Vector2.new(input.Position.X, input.Position.Y)
                startPos = frame.Position
            end
        end)
        UserInputService.InputChanged:Connect(function(input)
            if not dragging or input ~= activeInput then return end
            if input.UserInputType == Enum.UserInputType.MouseMovement or input.UserInputType == Enum.UserInputType.Touch then
                local delta = Vector2.new(input.Position.X, input.Position.Y) - dragStart
                frame.Position = UDim2.new(startPos.X.Scale, startPos.X.Offset + delta.X, startPos.Y.Scale, startPos.Y.Offset + delta.Y)
            end
        end)
        UserInputService.InputEnded:Connect(function(input)
            if input == activeInput then dragging = false; activeInput = nil end
        end)

        task.spawn(function()
            local lastText = ""
            while getgenv and getgenv().__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER and sg.Parent do
                local primary = ScanPS99PersonalLeaderboards()
                local st = hudTracker[primary.boardId]
                local rankStr = primary.rank and ("#" .. FormatCommas(primary.rank)) or "Unranked"
                local scoreStr = FormatCommas(primary.score)
                local rankDeltaBadge = st and FormatDeltaBadge(st.rankDelta) or ""
                local scoreDeltaBadge = st and FormatDeltaBadge(st.scoreDelta) or ""
                local nextText = table.concat({
                    "Tên: " .. EscapeRichText(lp.Name) .. " | " .. GetVietnamTime(),
                    "Board: " .. EscapeRichText(primary.boardId),
                    "Rank: " .. rankStr .. rankDeltaBadge,
                    "Score: " .. scoreStr .. scoreDeltaBadge,
                }, "\n")
                if nextText ~= lastText then
                    lastText = nextText
                    body.Text = nextText
                end
                task.wait(1.5)
            end
        end)
    end

    -- ==========================================================================
    -- FULL PS99 INVENTORY, PETS, ASSET IDs & ACCOUNT STATS SCANNER (CACHED + ZERO LAG)
    -- ==========================================================================
    local DIR_MAP = {
        Pet = "Pets",
        Egg = "Eggs",
        Misc = "Misc",
        Lootbox = "Lootboxes",
        Fruit = "Fruits",
        Toy = "Toys",
        Seed = "Seeds",
        Charm = "Charms",
        Box = "Boxes",
        Consumable = "Consumables",
        Boost = "Boosts",
        Potion = "Potions",
        Enchant = "Enchants",
        Ultimate = "Ultimates",
        Hoverboard = "Hoverboards",
        Booth = "Booths",
    }

    local function ExtractDigits(val)
        if not val then return "" end
        return tostring(val):gsub("%D", "")
    end

    local function ResolveAssetIcon(rawIcon, tn)
        if not rawIcon then return "" end
        if type(rawIcon) == "function" then
            local ok, res = pcall(rawIcon, tn or 1)
            if ok and res then return ExtractDigits(res) end
            return ""
        elseif type(rawIcon) == "table" then
            local pick = rawIcon[tn] or rawIcon[tostring(tn)] or rawIcon[1]
            return ExtractDigits(pick)
        end
        return ExtractDigits(rawIcon)
    end

    local gemHistory = {}
    local eggHistory = {}
    local itemMetaCache = {}

    local function ComputePerMin(histTable, curVal, nowTs)
        table.insert(histTable, { ts = nowTs, val = curVal })
        while #histTable > 2 and (nowTs - histTable[1].ts) > 120 do
            table.remove(histTable, 1)
        end
        if #histTable >= 2 then
            local oldest = histTable[1]
            local dt = nowTs - oldest.ts
            if dt >= 10 and curVal >= oldest.val then
                return math.floor(((curVal - oldest.val) / dt) * 60 + 0.5)
            end
        end
        return 0
    end

    local function WriteFullTelemetry()
        if tonumber(game.GameId) ~= 3317771874 then return end
        local lib = GetLibrary()
        if not lib then return end

        local saveData = GetSaveData()
        if type(saveData) ~= "table" or type(saveData.Inventory) ~= "table" then return end

        local Directory = SafeRequire(lib, "Directory")
        local CurrencyCmds = SafeRequire(lib, "Client", "CurrencyCmds")
        local ZoneCmds = SafeRequire(lib, "Client", "ZoneCmds")
        local PetCmds = SafeRequire(lib, "Client", "PetCmds")
        local RAPCmds = SafeRequire(lib, "Client", "RAPCmds")
        local AbstractItem = SafeRequire(lib, "Items", "AbstractItem")
        local Types = SafeRequire(lib, "Items", "Types")

        local inv = saveData.Inventory
        local nowTs = os.time()

        local gems = 0
        if CurrencyCmds and type(CurrencyCmds.Get) == "function" then
            local okG, gVal = pcall(CurrencyCmds.Get, "Diamonds")
            if okG and type(gVal) == "number" then gems = math.floor(gVal) end
        end
        if gems <= 0 and type(inv.Currency) == "table" then
            for _, cData in pairs(inv.Currency) do
                if type(cData) == "table" and tostring(cData.id) == "Diamonds" then
                    gems = math.floor(tonumber(cData._am or cData.am) or 0)
                    break
                end
            end
        end

        local eggsHatched = tonumber(saveData.EggsHatched or saveData.TotalEggsHatched) or 0
        local gemPerMin = ComputePerMin(gemHistory, gems, nowTs)
        local eggPerMin = ComputePerMin(eggHistory, eggsHatched, nowTs)

        local rankVal = math.floor(tonumber(saveData.Rank) or 0)
        local rebirthVal = math.floor(tonumber(saveData.Rebirths) or 0)

        local zoneNum = 0
        local zoneName = "-"
        if ZoneCmds and type(ZoneCmds.GetMaxOwnedZone) == "function" then
            local okZ, zId, zData = pcall(ZoneCmds.GetMaxOwnedZone)
            if okZ then
                if type(zData) == "table" then
                    zoneNum = math.floor(tonumber(zData.ZoneNumber or zData.Number) or 0)
                    zoneName = tostring(zData.ZoneName or zData.Name or zId or "-")
                elseif type(zId) == "string" then
                    zoneName = zId
                end
            end
        end

        local equippedCnt = 0
        if type(saveData.EquippedPets) == "table" then
            for _ in pairs(saveData.EquippedPets) do equippedCnt = equippedCnt + 1 end
        end
        local maxEquipped = equippedCnt
        if PetCmds and type(PetCmds.GetMaxEquipped) == "function" then
            local okM, mVal = pcall(PetCmds.GetMaxEquipped)
            if okM and type(mVal) == "number" then maxEquipped = math.floor(mVal) end
        end

        local aggMap = {}
        local hugeCnt = 0
        local titanicCnt = 0
        local gargantuanCnt = 0
        local totalInvRap = 0
        local stepCount = 0

        for clsName, bucket in pairs(inv) do
            if type(bucket) == "table" then
                local dirKey = DIR_MAP[clsName] or (clsName .. "s")
                local dirBucket = (type(Directory) == "table" and Directory[dirKey]) or nil

                for itemUid, itemData in pairs(bucket) do
                    stepCount = stepCount + 1
                    if stepCount % 80 == 0 then task.wait() end

                    if type(itemData) == "table" and itemData.id ~= nil then
                        local itemId = tostring(itemData.id)
                        if not (clsName == "Currency" and itemId == "Diamonds") then
                            local am = math.floor(tonumber(itemData._am or itemData.am) or 1)
                            if am > 0 then
                                local pt = math.floor(tonumber(itemData.pt) or 0)
                                local sh = (itemData.sh == true)
                                local tn = math.floor(tonumber(itemData.tn or itemData._tier or itemData.tier) or 0)
                                local akey = clsName .. "|" .. itemId .. "|" .. tostring(pt) .. "|" .. (sh and "1" or "0") .. "|" .. tostring(tn)

                                local cached = itemMetaCache[akey]
                                if not cached or (nowTs - cached.ts) > 180 then
                                    local dirEntry = (type(dirBucket) == "table" and dirBucket[itemId]) or nil
                                    local dispName = itemId
                                    local assetId = ""
                                    local isGarg, isTit, isHuge = false, false, false

                                    if type(dirEntry) == "table" then
                                        dispName = tostring(dirEntry.name or dirEntry.DisplayName or itemId)
                                        local rawThumb = (pt == 1 and dirEntry.goldenThumbnail) or dirEntry.thumbnail or dirEntry.icon or dirEntry.Icon
                                        assetId = ResolveAssetIcon(rawThumb, tn)
                                        isGarg = (dirEntry.gargantuan == true)
                                        isTit = (dirEntry.titanic == true)
                                        isHuge = (dirEntry.huge == true)
                                    end

                                    local itemObj = nil
                                    if type(Types) == "table" and type(Types[clsName]) == "table" and type(Types[clsName].From) == "function" then
                                        -- Dot-call Types[clsName].From(itemData) so itemData is passed cleanly
                                        local okF, fObj = pcall(Types[clsName].From, itemData)
                                        if okF and fObj then itemObj = fObj end
                                    end
                                    if not itemObj and AbstractItem and type(AbstractItem.Get) == "function" then
                                        local okA, absO = pcall(AbstractItem.Get, itemUid)
                                        if okA and absO then itemObj = absO end
                                    end

                                    if itemObj then
                                        if dispName == itemId and type(itemObj.GetName) == "function" then
                                            local okN, nm = pcall(itemObj.GetName, itemObj)
                                            if okN and type(nm) == "string" and nm ~= "" then dispName = nm end
                                        end
                                        if assetId == "" and type(itemObj.GetIcon) == "function" then
                                            local okI, ic = pcall(itemObj.GetIcon, itemObj)
                                            if okI and ic then assetId = ResolveAssetIcon(ic, tn) end
                                        end
                                    end

                                    local unitRap = 0
                                    if RAPCmds and type(RAPCmds.Get) == "function" then
                                        if itemObj then
                                            local okR, rVal = pcall(RAPCmds.Get, itemObj)
                                            if okR and type(rVal) == "number" and rVal > 0 then
                                                unitRap = math.floor(rVal)
                                            end
                                        end
                                        if unitRap <= 0 then
                                            local okR2, rVal2 = pcall(RAPCmds.Get, clsName, itemData)
                                            if okR2 and type(rVal2) == "number" and rVal2 > 0 then
                                                unitRap = math.floor(rVal2)
                                            end
                                        end
                                    end

                                    if clsName == "Pet" then
                                        local idLow = string.lower(itemId)
                                        isGarg = isGarg or (string.find(idLow, "^gargantuan ") ~= nil)
                                        isTit = isTit or (string.find(idLow, "^titanic ") ~= nil)
                                        isHuge = isHuge or (string.find(idLow, "^huge ") ~= nil)
                                    end

                                    cached = {
                                        name = dispName,
                                        asset_id = assetId,
                                        rap = unitRap,
                                        is_garg = isGarg,
                                        is_tit = isTit,
                                        is_huge = isHuge,
                                        ts = nowTs,
                                    }
                                    itemMetaCache[akey] = cached
                                end

                                if clsName == "Pet" then
                                    if cached.is_garg then gargantuanCnt = gargantuanCnt + am
                                    elseif cached.is_tit then titanicCnt = titanicCnt + am
                                    elseif cached.is_huge then hugeCnt = hugeCnt + am end
                                end

                                totalInvRap = totalInvRap + (cached.rap * am)

                                local rec = aggMap[akey]
                                if not rec then
                                    aggMap[akey] = {
                                        c = clsName,
                                        class = clsName,
                                        category = clsName,
                                        id = itemId,
                                        name = cached.name,
                                        pt = pt,
                                        sh = sh,
                                        tn = tn,
                                        am = am,
                                        amount = am,
                                        count = am,
                                        rap = cached.rap,
                                        asset_id = cached.asset_id,
                                    }
                                else
                                    rec.am = rec.am + am
                                    rec.amount = rec.am
                                    rec.count = rec.am
                                end
                            end
                        end
                    end
                end
            end
        end

        local itemsFlat = {}
        for _, rec in pairs(aggMap) do
            table.insert(itemsFlat, rec)
        end
        table.sort(itemsFlat, function(a, b)
            local va = (a.rap or 0) * (a.am or 1)
            local vb = (b.rap or 0) * (b.am or 1)
            if va ~= vb then return va > vb end
            return (a.am or 1) > (b.am or 1)
        end)
        if #itemsFlat > 250 then
            local trimmed = {}
            for i = 1, 250 do trimmed[i] = itemsFlat[i] end
            itemsFlat = trimmed
        end

        local primaryLb, allLbs = ScanPS99PersonalLeaderboards()
        local pSt = hudTracker[primaryLb.boardId]
        local pRank = type(primaryLb.rank) == "number" and primaryLb.rank or 0
        local pRankText = pRank > 0 and ("#" .. FormatCommas(pRank)) or "Unranked"
        local pBoardName = primaryLb.name or primaryLb.boardId or "None"

        local telPayload = {
            user_id = uid,
            username = lp.Name,
            rank = rankVal,
            rebirth = rebirthVal,
            zone_num = zoneNum,
            zone_name = zoneName,
            gems = gems,
            gem_per_min = gemPerMin,
            egg_per_min = eggPerMin,
            rap = totalInvRap,
            huge = hugeCnt,
            titanic = titanicCnt,
            gargantuan = gargantuanCnt,
            equipped = equippedCnt,
            max_equipped = maxEquipped,
            lb_rank = pRank,
            lb_rank_text = pRankText,
            lb_name = pBoardName,
            lb_score = primaryLb.score or 0,
            personal_lb = {
                board_id = primaryLb.boardId or "None",
                name = pBoardName,
                rank = pRank,
                rank_text = pRankText,
                rank_delta = pSt and pSt.rankDelta or 0,
                score = primaryLb.score or 0,
                score_delta = pSt and pSt.scoreDelta or 0,
            },
            leaderboards = allLbs,
            items_flat = itemsFlat,
            items = itemsFlat,
            ts = nowTs,
        }

        local okEnc, encStr = pcall(HttpService.JSONEncode, HttpService, telPayload)
        if okEnc and encStr then
            if not pcall(writefile, telPath, encStr) then
                ensureDirs()
                pcall(writefile, telPath, encStr)
            end
        end
    end

    local function WriteHeartbeat()
        local now = os.clock()
        local dt = math.max(now - lastWin, 0.5)
        local fps = math.floor((frames / dt) + 0.5)
        frames = 0
        lastWin = now

        local pingMs = 0
        pcall(function()
            if lp.GetNetworkPing then
                pingMs = math.floor(lp:GetNetworkPing() * 1000 + 0.5)
            end
        end)

        local gameLoaded = false
        pcall(function() gameLoaded = (game:IsLoaded() == true) end)
        local worldReady = gameLoaded
        if gameLoaded and tonumber(game.GameId) == 3317771874 then
            pcall(function()
                local lib = ReplicatedStorage and ReplicatedStorage:FindFirstChild("Library")
                if lib and lib:GetAttribute("IsLoaded") == true and lp:GetAttribute("__LOADED") == true then
                    worldReady = true
                else
                    worldReady = false
                end
            end)
        end

        local errStr, hasPrompt = detectDisconnect()
        local payload = {
            user_id = uid,
            username = lp.Name,
            game_id = game.GameId,
            place_id = game.PlaceId,
            job_id = game.JobId,
            fps = fps,
            ping_ms = pingMs,
            game_loaded = gameLoaded,
            world_ready = worldReady,
            error_prompt = hasPrompt,
            error_code = errStr,
            ts = os.time(),
        }
        local ok, enc = pcall(HttpService.JSONEncode, HttpService, payload)
        if ok and enc then
            if not pcall(writefile, hbPath, enc) then
                ensureDirs()
                pcall(writefile, hbPath, enc)
            end
        end
    end

    pcall(WriteHeartbeat)
    task.spawn(function()
        if not game:IsLoaded() then pcall(function() game.Loaded:Wait() end) end
        task.wait(4.0)
        pcall(CreateRightHud)
        while getgenv and getgenv().__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER do
            pcall(WriteFullTelemetry)
            task.wait(18.0)
        end
    end)

    while getgenv and getgenv().__XUANTAM_CONSOLE_BRIDGE_VER == BRIDGE_VER do
        task.wait(8.0)
        pcall(WriteHeartbeat)
    end
end)
"""

LUA_TABNAME = r"""-- Managed by XUANTAM REJOIN v5.6: High-Contrast Account Name Overlay
if getgenv and getgenv().__XUANTAM_TAB_OVERLAY then return end
if getgenv then getgenv().__XUANTAM_TAB_OVERLAY = true end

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
    lbl.Size = UDim2.new(0, 175, 0, 20)
    lbl.Position = UDim2.new(0.5, -87, 0, 2)
    lbl.BackgroundColor3 = Color3.fromRGB(10, 12, 16)
    lbl.BackgroundTransparency = 0.15
    lbl.BorderSizePixel = 0
    lbl.Font = Enum.Font.GothamBold
    lbl.TextSize = 11
    lbl.TextColor3 = Color3.fromRGB(255, 255, 255)
    lbl.TextTruncate = Enum.TextTruncate.AtEnd
    lbl.Text = "XUANTAM | " .. lp.Name
    lbl.Parent = sg

    local corner = Instance.new("UICorner")
    corner.CornerRadius = UDim.new(0, 5)
    corner.Parent = lbl
end)
"""

# Headless script intentionally excluded so user's existing headless setup remains intact
LUA_SCRIPTS_MAP = {
    "xuantam_console_bridge.lua": LUA_CONSOLE_BRIDGE,
    "xuantam_tabname.lua": LUA_TABNAME,
}

# ==============================================================================
# HTTP CLIENT HELPER (SSL + CURL FALLBACK FOR ANDROID TERMUX)
# ==============================================================================
def _curl_http_json(method, url, headers, body_str=None, timeout=12):
    curl_bin = None
    for cand in ("/data/data/com.termux/files/usr/bin/curl", "/system/bin/curl", "curl"):
        if cand == "curl" or os.path.isfile(cand):
            curl_bin = cand
            break
    if not curl_bin:
        return 0, {}, "curl not available"
    cmd = [curl_bin, "-sS", "-k", "-m", str(timeout), "-X", method, "-w", "\n%{http_code}"]
    for k, v in headers.items():
        cmd.extend(["-H", f"{k}: {v}"])
    if body_str is not None:
        cmd.extend(["--data-raw", body_str])
    cmd.append(url)
    rc, out, err = run_cmd(cmd, timeout=timeout + 3)
    if rc != 0 or "\n" not in out:
        return 0, {}, err or f"curl rc={rc}"
    raw_body, code_str = out.rsplit("\n", 1)
    try:
        status = int(code_str.strip())
    except Exception:
        status = 0
    try:
        data = json.loads(raw_body) if raw_body.strip() else {}
    except Exception:
        data = {"raw": raw_body[:200]}
    return status, data, ""


def generic_http_json(method, url, headers, payload=None, timeout=12):
    body_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False) if payload is not None else None
    if not HAS_WORKING_SSL and url.lower().startswith("https://"):
        return _curl_http_json(method, url, headers, body_str=body_str, timeout=timeout)
    body = body_str.encode("utf-8") if body_str is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.getcode()
            raw = resp.read().decode("utf-8", errors="ignore")
            data = json.loads(raw) if raw.strip() else {}
            return status, data, ""
    except urllib.error.HTTPError as e:
        raw = ""
        try:
            raw = e.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        try:
            data = json.loads(raw) if raw.strip() else {}
        except Exception:
            data = {"raw": raw[:200]}
        return e.code, data, str(e)
    except Exception as e:
        err_low = str(e).lower()
        if "ssl" in err_low or "x509" in err_low or "certificate" in err_low:
            return _curl_http_json(method, url, headers, body_str=body_str, timeout=timeout)
        return 0, {}, str(e)


# ==============================================================================
# DISCORD LUARMOR AUTO RESET HWID ENGINE
# ==============================================================================
DISCORD_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _build_super_properties():
    props = {
        "os": "Windows",
        "browser": "Chrome",
        "device": "",
        "system_locale": "en-US",
        "browser_user_agent": DISCORD_USER_AGENT,
        "browser_version": "131.0.0.0",
        "os_version": "10",
        "referrer": "",
        "referring_domain": "",
        "referrer_current": "",
        "referring_domain_current": "",
        "release_channel": "stable",
        "client_build_number": 346892,
        "client_event_source": None,
    }
    return base64.b64encode(json.dumps(props, separators=(",", ":")).encode("utf-8")).decode("ascii")


_SUPER_PROPS_B64 = _build_super_properties()


def clean_discord_token(raw_token):
    tok = (raw_token or "").strip().strip('"').strip("'")
    if tok.lower().startswith("bearer "):
        tok = tok[7:].strip()
    return tok


def mask_token(tok):
    t = clean_discord_token(tok)
    if not t:
        return "Chưa nhập"
    if len(t) <= 12:
        return "***" + t[-3:]
    return t[:6] + "..." + t[-4:]


def parse_discord_message_url(url):
    s = (url or "").strip()
    m = re.search(
        r"(?:discord(?:app)?\.com)/channels/(@me|\d{15,22})/(\d{15,22})/(\d{15,22})",
        s,
        re.I,
    )
    if not m:
        return None, None, None
    return m.group(1), m.group(2), m.group(3)


def _discord_headers(token, referer_url="https://discord.com/channels/@me"):
    return {
        "Authorization": clean_discord_token(token),
        "Content-Type": "application/json",
        "Accept": "*/*",
        "User-Agent": DISCORD_USER_AGENT,
        "X-Super-Properties": _SUPER_PROPS_B64,
        "X-Discord-Locale": "en-US",
        "Origin": "https://discord.com",
        "Referer": referer_url,
    }


def _discord_http_json(method, url, token, payload=None, referer_url="https://discord.com/channels/@me", timeout=12):
    headers = _discord_headers(token, referer_url=referer_url)
    return generic_http_json(method, url, headers, payload=payload, timeout=timeout)


def validate_discord_token(token):
    tok = clean_discord_token(token)
    if not tok:
        return False, "Token trống"
    code, data, err = _discord_http_json("GET", "https://discord.com/api/v9/users/@me", tok)
    if code == 200 and isinstance(data, dict) and data.get("id"):
        uname = data.get("username", "unknown")
        uid = data.get("id", "")
        return True, f"{uname} (ID: {uid})"
    msg = data.get("message", err) if isinstance(data, dict) else err
    return False, f"HTTP {code}: {msg}"


def find_reset_hwid_button(message_obj):
    if not isinstance(message_obj, dict):
        return None, None
    fallback_btn = None
    for row in message_obj.get("components", []) or []:
        for comp in row.get("components", []) or []:
            if comp.get("type") != 2:
                continue
            cid = comp.get("custom_id")
            if not cid:
                continue
            lbl = str(comp.get("label") or "").strip()
            low_lbl = lbl.lower()
            low_cid = str(cid).lower()
            if "reset hwid" in low_lbl or "reset_hwid" in low_cid or "resethwid" in low_cid:
                return cid, lbl or "Reset HWID"
            if fallback_btn is None and ("hwid" in low_lbl or "hwid" in low_cid):
                fallback_btn = (cid, lbl or "HWID")
    return fallback_btn if fallback_btn else (None, None)


def trigger_discord_hwid_reset(token, message_url):
    tok = clean_discord_token(token)
    if not tok:
        return False, "Chưa nhập Discord token."

    guild_id, channel_id, message_id = parse_discord_message_url(message_url)
    if not channel_id or not message_id:
        return False, f"Link tin nhắn Discord không hợp lệ: {message_url}"

    referer = f"https://discord.com/channels/{guild_id}/{channel_id}"
    fetch_url = f"https://discord.com/api/v9/channels/{channel_id}/messages?around={message_id}&limit=5"
    code, msgs, err = _discord_http_json("GET", fetch_url, tok, referer_url=referer)
    if code != 200 or not isinstance(msgs, list):
        detail = msgs.get("message", err) if isinstance(msgs, dict) else err
        return False, f"Lỗi lấy tin nhắn (HTTP {code}: {detail})"

    target_msg = None
    for m in msgs:
        if isinstance(m, dict) and str(m.get("id")) == str(message_id):
            target_msg = m
            break
    if not target_msg:
        return False, f"Không tìm thấy tin nhắn {message_id} trong kênh {channel_id}."

    app_id = str(
        target_msg.get("application_id")
        or (target_msg.get("author") or {}).get("id")
        or ""
    )
    if not app_id:
        return False, "Không xác định được application_id của bot."

    custom_id, btn_label = find_reset_hwid_button(target_msg)
    if not custom_id:
        return False, f"Không tìm thấy nút 'Reset HWID' trên tin nhắn {message_id}."

    nonce = str(((int(time.time() * 1000) - 1420070400000) << 22) | random.randint(0, 0x3FFFFF))
    payload = {
        "type": 3,
        "nonce": nonce,
        "guild_id": None if guild_id == "@me" else str(guild_id),
        "channel_id": str(channel_id),
        "message_flags": int(target_msg.get("flags", 0)),
        "message_id": str(message_id),
        "application_id": app_id,
        "session_id": uuid.uuid4().hex,
        "data": {
            "component_type": 2,
            "custom_id": custom_id,
        },
    }
    post_code, post_data, post_err = _discord_http_json(
        "POST",
        "https://discord.com/api/v9/interactions",
        tok,
        payload=payload,
        referer_url=referer,
    )
    if post_code in (200, 204):
        return True, f"Đã bấm '{btn_label}' OK (HTTP {post_code})"
    if post_code == 429 and isinstance(post_data, dict):
        wait_s = post_data.get("retry_after", "?")
        return False, f"Discord giới hạn tốc độ (429), đợi {wait_s}s"
    detail = post_data.get("message", post_err) if isinstance(post_data, dict) else post_err
    return False, f"Bấm nút thất bại (HTTP {post_code}: {detail})"


class HwidResetWorker:
    def __init__(self, cfg, log_cb):
        self.cfg = cfg
        self.log_cb = log_cb
        self._lock = threading.Lock()
        self._pending_reason = ""
        self._last_attempt_at = 0.0
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def request_reset(self, reason):
        if not self.cfg.get("auto_reset_hwid"):
            return
        if not clean_discord_token(self.cfg.get("discord_token", "")):
            return
        with self._lock:
            self._pending_reason = reason

    def stop(self):
        self._running = False

    def _loop(self):
        while self._running:
            reason = ""
            now = time.time()
            cooldown = max(15, int(self.cfg.get("hwid_reset_cooldown_sec", 60)))
            with self._lock:
                if self._pending_reason and (now - self._last_attempt_at) >= cooldown:
                    reason = self._pending_reason
                    self._pending_reason = ""
                    self._last_attempt_at = now
            if reason:
                ok, msg = trigger_discord_hwid_reset(
                    self.cfg.get("discord_token", ""),
                    self.cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL),
                )
                prefix = "[HWID ✓]" if ok else "[HWID !]"
                self.log_cb(f"{prefix} ({reason}) {msg}")
            time.sleep(1.0)


# ==============================================================================
# ULTRA-LIGHTWEIGHT SYSTEM MONITOR (/proc DIRECT READ -> ~0.10% CPU)
# ==============================================================================
class SystemMonitor:
    def __init__(self):
        self._prev_proc_ticks = None
        self._prev_sys_ticks = None
        self._ncpu = max(1, os.cpu_count() or 1)
        self._last_cpu = 0.10
        self._last_ram = 1.2
        self.sys_ram_pct = 50.0

    def get_cpu_ram(self):
        try:
            with open("/proc/self/stat", "r") as f:
                s_line = f.read()
            after_comm = s_line.rsplit(")", 1)[1].split()
            proc_ticks = float(after_comm[11]) + float(after_comm[12])

            with open("/proc/stat", "r") as f:
                c_line = f.readline()
            if c_line.startswith("cpu "):
                sys_ticks = sum(float(x) for x in c_line.split()[1:8])
                if self._prev_proc_ticks is not None and self._prev_sys_ticks is not None:
                    d_proc = proc_ticks - self._prev_proc_ticks
                    d_sys = sys_ticks - self._prev_sys_ticks
                    if d_sys > 0:
                        per_core = d_sys / float(self._ncpu)
                        usage = max(0.01, min(100.0, (d_proc / max(1.0, per_core)) * 100.0))
                        self._last_cpu = round(usage, 2)
                self._prev_proc_ticks = proc_ticks
                self._prev_sys_ticks = sys_ticks
        except Exception:
            pass

        try:
            mem_total = 0.0
            mem_avail = 0.0
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        mem_total = float(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        mem_avail = float(line.split()[1])
                    if mem_total > 0 and mem_avail > 0:
                        break
            vm_rss = 0.0
            with open("/proc/self/status", "r") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        vm_rss = float(line.split()[1])
                        break
            if mem_total > 0:
                if vm_rss > 0:
                    self._last_ram = round(max(0.1, min(100.0, (vm_rss / mem_total) * 100.0)), 1)
                if mem_avail > 0:
                    self.sys_ram_pct = round(max(1.0, min(100.0, ((mem_total - mem_avail) / mem_total) * 100.0)), 1)
        except Exception:
            pass

        return self._last_cpu, self._last_ram


# ==============================================================================
# ATOMIC FILE, ROOT OOM SHIELD & SYSTEM HELPERS
# ==============================================================================
def ensure_dirs():
    try:
        os.makedirs(BASE_DIR, exist_ok=True)
    except Exception:
        pass


def atomic_write_json(path, data):
    ensure_dirs()
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass


def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(default, dict) and isinstance(data, dict):
            merged = dict(default)
            merged.update(data)
            return merged
        return data
    except Exception:
        return default


class _CRLFStreamWrapper:
    def __init__(self, stream):
        self._stream = stream

    def write(self, data):
        if not data:
            return 0
        if isinstance(data, str) and "\n" in data:
            data = data.replace("\r\n", "\n").replace("\n", "\r\n")
        return self._stream.write(data)

    def flush(self):
        return self._stream.flush()

    def isatty(self):
        return getattr(self._stream, "isatty", lambda: False)()

    def fileno(self):
        return self._stream.fileno()

    def __getattr__(self, name):
        return getattr(self._stream, name)


def restore_tty_mode():
    if termios is None:
        return
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            if not getattr(stream, "isatty", lambda: False)():
                continue
            fd = stream.fileno()
            attrs = termios.tcgetattr(fd)
            attrs[1] |= (termios.OPOST | termios.ONLCR)
            attrs[3] |= (termios.ICANON | termios.ECHO | termios.ISIG)
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
        except Exception:
            pass


def install_tty_guard():
    restore_tty_mode()
    try:
        if getattr(sys.stdout, "isatty", lambda: False)() and not isinstance(sys.stdout, _CRLFStreamWrapper):
            sys.stdout = _CRLFStreamWrapper(sys.stdout)
        if getattr(sys.stderr, "isatty", lambda: False)() and not isinstance(sys.stderr, _CRLFStreamWrapper):
            sys.stderr = _CRLFStreamWrapper(sys.stderr)
    except Exception:
        pass


def get_term_cols(default=56):
    try:
        cols = shutil.get_terminal_size((default, 24)).columns
        return max(44, cols)
    except Exception:
        return default


def run_cmd(cmd, timeout=10):
    try:
        res = subprocess.run(
            cmd,
            shell=isinstance(cmd, str),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout
        )
        return res.returncode, (res.stdout or "").strip(), (res.stderr or "").strip()
    except Exception as e:
        return -1, "", str(e)


def is_root():
    try:
        return os.geteuid() == 0
    except Exception:
        return False


def protect_termux_from_oom():
    if not is_root():
        return
    for pid_str in [str(os.getpid()), str(os.getppid())]:
        try:
            with open(f"/proc/{pid_str}/oom_score_adj", "w") as f:
                f.write("-1000")
        except Exception:
            pass
    try:
        for pid_str in os.listdir("/proc"):
            if not pid_str.isdigit():
                continue
            try:
                with open(f"/proc/{pid_str}/cmdline", "rb") as f:
                    raw = f.read().replace(b"\x00", b"").decode("utf-8", errors="ignore")
                if "com.termux" in raw:
                    with open(f"/proc/{pid_str}/oom_score_adj", "w") as f:
                        f.write("-1000")
            except Exception:
                continue
    except Exception:
        pass

    run_cmd(["settings", "put", "global", "settings_enable_monitor_phantom_procs", "false"], timeout=4)
    run_cmd(["device_config", "put", "activity_manager", "max_phantom_processes", "2147483647"], timeout=4)

    # Tune Android VM memory reclamation to reduce multi-tab OOM kills
    for sysctl_path, val in (
        ("/proc/sys/vm/swappiness", "100"),
        ("/proc/sys/vm/vfs_cache_pressure", "200"),
    ):
        try:
            with open(sysctl_path, "w") as f:
                f.write(val)
        except Exception:
            pass

    try:
        with open("/sys/power/wake_lock", "w") as f:
            f.write("xuantam_rejoin_guard")
    except Exception:
        pass


def shield_running_roblox_pids(pids_dict):
    if not is_root() or not pids_dict:
        return
    for _, pid in pids_dict.items():
        try:
            with open(f"/proc/{pid}/oom_score_adj", "w") as f:
                f.write("-300")
        except Exception:
            pass


def relieve_system_memory():
    if not is_root():
        return
    try:
        os.sync()
        with open("/proc/sys/vm/drop_caches", "w") as f:
            f.write("1")
    except Exception:
        pass


def clear_package_transient_cache(pkg):
    data_dir = get_pkg_data_dir(pkg)
    for sub in [
        "cache",
        "code_cache",
        "app_webview/Default/GPUCache",
        "app_webview/Default/Code Cache",
        "app_webview/Default/DawnCache",
    ]:
        cpath = f"{data_dir}/{sub}"
        if os.path.isdir(cpath):
            try:
                shutil.rmtree(cpath, ignore_errors=True)
            except Exception:
                pass


def clear_screen():
    restore_tty_mode()
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def mask_name(name, enabled=True):
    if not name or name == "Unknown":
        return "Unknown"
    if not enabled:
        return name
    if len(name) <= 4:
        return "***" + name[-1:]
    return "***" + name[-4:]


def get_device_identity():
    model = ""
    android_id = ""
    _, out_m, _ = run_cmd(["getprop", "ro.product.model"], timeout=3)
    if out_m:
        model = out_m.strip()
    _, out_id, _ = run_cmd(["settings", "get", "secure", "android_id"], timeout=3)
    if out_id and out_id.lower() != "null":
        android_id = out_id.strip()
    default_name = model or "Redfinger-1"
    if android_id and len(android_id) >= 4:
        default_name = f"{default_name}-{android_id[-4:]}"
    return default_name, model or "Android Cloud", android_id


# ==============================================================================
# AUTOEXECUTE SELF-HEALING AUDITOR & BRIDGE READER (DELTA + NOKA)
# ==============================================================================
STORAGE_ROOTS = [
    "/storage/emulated/0",
    "/sdcard",
    "/data/media/0",
]

EXECUTOR_NAMES = [
    "Delta", "delta", "Noka", "noka", "NokaDelta", "Noka Delta", "NokaPremium",
    "Codex", "codex", "Fluxus", "fluxus",
    "Arceus X", "ArceusX", "Hydrogen", "Krnl", "VegaX", "Ronix", "Cryptic"
]

AUTOEXEC_SUBNAMES = ["Autoexecute", "autoexec", "AutoExec"]

_CACHED_BRIDGE_ROOTS = []
_CACHED_BRIDGE_TS = 0.0


def _discover_autoexecute_dirs(known_pkgs=None):
    found = []

    def _add(path):
        if path and path not in found:
            found.append(path)

    for sroot in STORAGE_ROOTS:
        if not os.path.isdir(sroot):
            continue
        for ex in EXECUTOR_NAMES:
            ex_dir = os.path.join(sroot, ex)
            if os.path.isdir(ex_dir):
                matched_sub = False
                for sub in AUTOEXEC_SUBNAMES:
                    cand = os.path.join(ex_dir, sub)
                    if os.path.isdir(cand):
                        _add(cand)
                        matched_sub = True
                if not matched_sub:
                    _add(os.path.join(ex_dir, "Autoexecute"))
        for pat in (
            f"{sroot}/*Delta*/Autoexecute",
            f"{sroot}/*delta*/autoexec",
            f"{sroot}/*Noka*/Autoexecute",
            f"{sroot}/*noka*/autoexec",
            f"{sroot}/*Codex*/Autoexecute",
            f"{sroot}/*Fluxus*/Autoexecute",
            f"{sroot}/*Arceus*/Autoexecute",
        ):
            for hit in glob.glob(pat):
                _add(hit)

    for default_delta in ("/storage/emulated/0/Delta/Autoexecute", "/data/media/0/Delta/Autoexecute"):
        parent = os.path.dirname(os.path.dirname(default_delta))
        if os.path.isdir(parent):
            _add(default_delta)

    if known_pkgs:
        for p in known_pkgs:
            ddir = get_pkg_data_dir(p)
            for pat in (
                f"{ddir}/files/*/Autoexecute",
                f"{ddir}/files/*/autoexec",
                f"{ddir}/files/Delta/Autoexecute",
                f"{ddir}/files/Noka/Autoexecute",
                f"{ddir}/app_delta/Autoexecute",
            ):
                for hit in glob.glob(pat):
                    _add(hit)
            for ex_sub in ("Delta", "Noka"):
                if os.path.isdir(f"{ddir}/files/{ex_sub}"):
                    _add(f"{ddir}/files/{ex_sub}/Autoexecute")
            for sroot in STORAGE_ROOTS:
                ext_pkg = f"{sroot}/Android/data/{p}/files"
                if os.path.isdir(ext_pkg):
                    for hit in glob.glob(f"{ext_pkg}/*/Autoexecute") + glob.glob(f"{ext_pkg}/*/autoexec"):
                        _add(hit)
                    for ex_sub in ("Delta", "Noka"):
                        if os.path.isdir(f"{ext_pkg}/{ex_sub}"):
                            _add(f"{ext_pkg}/{ex_sub}/Autoexecute")

    return found


def verify_and_repair_autoexecute(known_pkgs=None, force_rewrite=False):
    target_dirs = _discover_autoexecute_dirs(known_pkgs)
    dirs_checked = 0
    files_repaired = 0
    files_ok = 0

    media_uid, media_gid = None, None
    try:
        st = os.stat("/data/media/0")
        media_uid, media_gid = st.st_uid, st.st_gid
    except Exception:
        try:
            st = os.stat("/storage/emulated/0")
            media_uid, media_gid = st.st_uid, st.st_gid
        except Exception:
            pass

    for d in target_dirs:
        try:
            if not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
            if media_uid is not None and media_gid is not None:
                try:
                    os.chown(os.path.dirname(d), media_uid, media_gid)
                    os.chmod(os.path.dirname(d), 0o777)
                    os.chown(d, media_uid, media_gid)
                    os.chmod(d, 0o777)
                except Exception:
                    pass
        except Exception:
            continue

        if not os.path.isdir(d):
            continue
        dirs_checked += 1

        for fname, content in LUA_SCRIPTS_MAP.items():
            fpath = os.path.join(d, fname)
            need_write = force_rewrite
            if not need_write:
                if not os.path.isfile(fpath):
                    need_write = True
                else:
                    try:
                        with open(fpath, "r", encoding="utf-8", errors="ignore") as rf:
                            existing = rf.read()
                        if existing != content:
                            need_write = True
                    except Exception:
                        need_write = True

            if need_write:
                try:
                    tmp_f = fpath + ".tmp"
                    with open(tmp_f, "w", encoding="utf-8") as wf:
                        wf.write(content)
                    os.replace(tmp_f, fpath)
                    if media_uid is not None and media_gid is not None:
                        try:
                            os.chown(fpath, media_uid, media_gid)
                            os.chmod(fpath, 0o666)
                        except Exception:
                            pass
                    files_repaired += 1
                except Exception:
                    try:
                        with open(fpath, "w", encoding="utf-8") as wf:
                            wf.write(content)
                        files_repaired += 1
                    except Exception:
                        pass
            else:
                files_ok += 1

    return dirs_checked, files_repaired, files_ok


def deploy_lua_scripts(known_pkgs=None):
    _, repaired, ok = verify_and_repair_autoexecute(known_pkgs=known_pkgs, force_rewrite=True)
    return repaired + ok


def _get_bridge_roots(known_pkgs=None):
    global _CACHED_BRIDGE_ROOTS, _CACHED_BRIDGE_TS
    now = time.time()
    if not _CACHED_BRIDGE_ROOTS or (now - _CACHED_BRIDGE_TS) > 25.0:
        roots = []
        for sroot in STORAGE_ROOTS:
            for ex in EXECUTOR_NAMES:
                cand = os.path.join(sroot, ex, "Workspace", "oc_bridge")
                if cand not in roots:
                    roots.append(cand)
            for extra in glob.glob(f"{sroot}/*/Workspace/oc_bridge") + glob.glob(f"{sroot}/*/workspace/oc_bridge"):
                if extra not in roots:
                    roots.append(extra)
        if known_pkgs:
            for p in known_pkgs:
                ddir = get_pkg_data_dir(p)
                for pkg_ws in glob.glob(f"{ddir}/files/*/Workspace/oc_bridge") + glob.glob(f"{ddir}/files/*/workspace/oc_bridge"):
                    if pkg_ws not in roots:
                        roots.append(pkg_ws)
                for sroot in STORAGE_ROOTS:
                    for ext_ws in glob.glob(f"{sroot}/Android/data/{p}/files/*/Workspace/oc_bridge"):
                        if ext_ws not in roots:
                            roots.append(ext_ws)
        _CACHED_BRIDGE_ROOTS = roots
        _CACHED_BRIDGE_TS = now
    return _CACHED_BRIDGE_ROOTS


def purge_stale_heartbeat_for_uid(uid, known_pkgs=None):
    """Deletes old heartbeat.json before relaunching a tab so stale disconnects never trigger an instant loop."""
    if not uid:
        return
    for root in _get_bridge_roots(known_pkgs):
        hb_file = os.path.join(root, str(uid), "heartbeat.json")
        if os.path.isfile(hb_file):
            try:
                os.remove(hb_file)
            except Exception:
                pass


def read_all_heartbeats(known_pkgs=None):
    hb_by_uid = {}
    hb_by_user = {}
    for root in _get_bridge_roots(known_pkgs):
        if not os.path.isdir(root):
            continue
        try:
            for sub in os.listdir(root):
                hb_file = os.path.join(root, sub, "heartbeat.json")
                if not os.path.isfile(hb_file):
                    continue
                try:
                    with open(hb_file, "r", encoding="utf-8") as f:
                        obj = json.load(f)
                    if isinstance(obj, dict):
                        uid = str(obj.get("user_id", ""))
                        uname = str(obj.get("username", "")).lower()
                        ts = int(obj.get("ts", 0))
                        if uid:
                            prev = hb_by_uid.get(uid)
                            if not prev or ts >= int(prev.get("ts", 0)):
                                hb_by_uid[uid] = obj
                        if uname:
                            prev_u = hb_by_user.get(uname)
                            if not prev_u or ts >= int(prev_u.get("ts", 0)):
                                hb_by_user[uname] = obj
                except Exception:
                    continue
        except Exception:
            continue
    return hb_by_uid, hb_by_user


def read_all_telemetry(known_pkgs=None):
    tel_by_uid = {}
    tel_by_user = {}
    for root in _get_bridge_roots(known_pkgs):
        if not os.path.isdir(root):
            continue
        try:
            for sub in os.listdir(root):
                tel_file = os.path.join(root, sub, "telemetry.json")
                if not os.path.isfile(tel_file):
                    continue
                try:
                    with open(tel_file, "r", encoding="utf-8") as f:
                        obj = json.load(f)
                    if isinstance(obj, dict):
                        uid = str(obj.get("user_id", sub))
                        uname = str(obj.get("username", "")).lower()
                        ts = int(obj.get("ts", 0))
                        if uid:
                            prev = tel_by_uid.get(uid)
                            if not prev or ts >= int(prev.get("ts", 0)):
                                tel_by_uid[uid] = obj
                        if uname:
                            prev_u = tel_by_user.get(uname)
                            if not prev_u or ts >= int(prev_u.get("ts", 0)):
                                tel_by_user[uname] = obj
                except Exception:
                    continue
        except Exception:
            continue
    return tel_by_uid, tel_by_user


# ==============================================================================
# WEB CLOUD SYNC ENGINE (API KEY LINKED WITH WEB PANEL)
# ==============================================================================
def normalize_web_url(raw_url):
    u = (raw_url or "").strip().rstrip("/")
    if not u:
        return ""
    if not u.startswith("http://") and not u.startswith("https://"):
        u = "http://" + u
    return u


def ping_web_panel(web_url, api_key):
    base = normalize_web_url(web_url)
    key = (api_key or "").strip()
    if not base:
        return False, "Chưa nhập Link Web Panel!"
    if not key:
        return False, "Chưa nhập API Key!"
    code, data, err = generic_http_json(
        "GET",
        f"{base}/api/client/ping",
        {"X-API-Key": key, "Accept": "application/json"},
        timeout=10,
    )
    if code == 200 and isinstance(data, dict) and data.get("ok"):
        owner = data.get("owner", "?")
        accs = data.get("accounts_count", 0)
        devs = data.get("devices_count", 0)
        return True, f"Kết nối OK! Chủ sở hữu: {owner} ({accs} acc, {devs} máy)"
    if code == 401:
        return False, "Sai API Key (HTTP 401)! Hãy copy lại Key từ web."
    detail = data.get("error", err) if isinstance(data, dict) else err
    return False, f"Lỗi kết nối (HTTP {code}): {detail}"


class WebCloudSyncWorker:
    def __init__(self, cfg, sys_mon, get_snapshot_cb, log_cb):
        self.cfg = cfg
        self.sys_mon = sys_mon
        self.get_snapshot_cb = get_snapshot_cb
        self.log_cb = log_cb
        self._running = True
        self._active = False
        self.last_sync_ok = False
        self.last_sync_ts = 0.0
        self.last_sync_msg = "Chưa đồng bộ"
        self.last_synced_accs = 0
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def set_active(self, active):
        self._active = bool(active)

    def stop(self):
        self._running = False

    def push_now(self):
        base = normalize_web_url(self.cfg.get("web_panel_url", ""))
        key = (self.cfg.get("web_api_key") or "").strip()
        if not base or not key:
            self.last_sync_ok = False
            self.last_sync_msg = "Thiếu Web URL hoặc API Key"
            return False, self.last_sync_msg

        snap = self.get_snapshot_cb()
        if not snap:
            return False, "Chưa có dữ liệu tab"

        def_dev_name, dev_model, android_id = get_device_identity()
        dev_name = (self.cfg.get("device_name") or "").strip() or def_dev_name

        payload = {
            "device_name": dev_name,
            "device_model": dev_model,
            "android_id": android_id,
            "sys_ram_pct": float(self.sys_mon.sys_ram_pct),
            "tabs": snap.get("tabs", []),
            "accounts": snap.get("accounts", {}),
        }
        code, data, err = generic_http_json(
            "POST",
            f"{base}/api/client/report",
            {
                "X-API-Key": key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            payload=payload,
            timeout=15,
        )
        self.last_sync_ts = time.time()
        if code == 200 and isinstance(data, dict) and data.get("ok"):
            upd = int(data.get("updated", len(payload["accounts"])))
            self.last_sync_ok = True
            self.last_synced_accs = upd
            self.last_sync_msg = f"OK ({upd} acc · {len(payload['tabs'])} tab)"
            return True, self.last_sync_msg
        detail = data.get("error", err) if isinstance(data, dict) else err
        self.last_sync_ok = False
        self.last_sync_msg = f"HTTP {code}: {detail}"
        return False, self.last_sync_msg

    def _loop(self):
        time.sleep(2.0)
        while self._running:
            interval = max(6, int(self.cfg.get("web_sync_interval_sec", 12)))
            if self._active and self.cfg.get("web_sync_enabled") and (self.cfg.get("web_api_key") or "").strip():
                try:
                    self.push_now()
                except Exception as e:
                    self.last_sync_ok = False
                    self.last_sync_msg = str(e)[:40]
            time.sleep(interval)


# ==============================================================================
# ANDROID PACKAGE, PROCESS, COOKIE & ACCOUNT HELPERS (NOKA PREMIUM + CLONES + VNG)
# ==============================================================================
KNOWN_EXECUTOR_CLONE_HINTS = (
    "roblox", "rblx", "robiox", "vnggames", "delta", "codex", "fluxus", "arceus",
    "krnl", "hydrogen", "vegax", "trigon", "evon", "cryptic", "ronix",
    "alysse", "appleware"
)

SYSTEM_PKG_PREFIXES = (
    "com.android.", "com.google.", "android", "com.redfinger.",
    "com.termux", "com.qualcomm.", "com.sec.", "com.miui.",
    "com.huawei.", "com.oppo.", "com.vivo.", "org.lineageos.",
    "com.mediatek.", "com.samsung.", "com.osp.", "com.wssyncmldm",
    "com.facebook.", "com.whatsapp", "com.instagram.", "org.chromium.",
    "com.opera.", "com.UCMobile", "com.zing.", "com.garena."
)

_ROBLOX_MANIFEST_SIGS = (
    b"com.roblox.client",
    b"com.roblox.client.vnggames",
    b"ActivityProtocolLaunch",
    "com.roblox.client".encode("utf-16le"),
    "com.roblox.client.vnggames".encode("utf-16le"),
    "ActivityProtocolLaunch".encode("utf-16le"),
)

_ENGINE_SO_HINTS = (
    "libroblox.so",
    "libdelta",
    "libcodex",
    "libfluxus",
    "libarceus",
    "libhydrogen",
    "libronix",
    "libcryptic",
)


def ensure_system_path():
    cur_path = os.environ.get("PATH", "")
    extra_bins = ["/system/bin", "/system/xbin", "/vendor/bin", "/sbin", "/su/bin", "/magisk/.core/bin"]
    parts = [p for p in cur_path.split(":") if p]
    for b in extra_bins:
        if b not in parts and os.path.isdir(b):
            parts.append(b)
    os.environ["PATH"] = ":".join(parts)


def get_pkg_data_dir(pkg):
    p0 = f"/data/data/{pkg}"
    if os.path.isdir(p0):
        return p0
    for hit in sorted(glob.glob(f"/data/user/*/{pkg}")):
        if os.path.isdir(hit):
            return hit
    return p0


def get_pkg_user_id(pkg):
    if os.path.isdir(f"/data/data/{pkg}"):
        return "0"
    for hit in sorted(glob.glob(f"/data/user/*/{pkg}")):
        parts = hit.split("/")
        if len(parts) >= 4 and parts[3].isdigit():
            return parts[3]
    return "0"


_VNG_PKG_CACHE = {}


def is_vng_package(pkg):
    if not pkg:
        return False
    low = pkg.lower()
    if "vng" in low:
        return True
    if pkg in _VNG_PKG_CACHE:
        return _VNG_PKG_CACHE[pkg]
    ddir = get_pkg_data_dir(pkg)
    detected = False
    if os.path.isfile(f"{ddir}/shared_prefs/com.roblox.client.vnggames_preferences.xml"):
        detected = True
    else:
        for sp in glob.glob(f"{ddir}/shared_prefs/*.xml")[:6]:
            if "vng" in os.path.basename(sp).lower():
                detected = True
                break
            try:
                with open(sp, "r", encoding="utf-8", errors="ignore") as f:
                    chunk = f.read(16384).lower()
                if "vnggames" in chunk or "roblox.vn" in chunk:
                    detected = True
                    break
            except Exception:
                continue
    _VNG_PKG_CACHE[pkg] = detected
    return detected


def _read_packages_xml_codepaths():
    mapping = {}
    xml_path = "/data/system/packages.xml"
    if not os.path.isfile(xml_path):
        return mapping
    try:
        with open(xml_path, "rb") as f:
            head = f.read(16)
            if head.startswith(b"ABX"):
                return mapping
            f.seek(0)
            txt = f.read().decode("utf-8", errors="ignore")
        for m in re.finditer(r'<package\b([^>]+)>', txt):
            attrs = m.group(1)
            mn = re.search(r'\bname="([^"]+)"', attrs)
            mc = re.search(r'\bcodePath="([^"]+)"', attrs)
            if mn and mc:
                mapping[mn.group(1)] = mc.group(1)
    except Exception:
        pass
    return mapping


def _index_data_app_dirs():
    idx = {}
    for pattern in ("/data/app/*", "/data/app/*/*"):
        for d in glob.glob(pattern):
            if not os.path.isdir(d):
                continue
            bname = os.path.basename(d)
            if bname.startswith("~~") or bname.startswith("vmdl"):
                continue
            pkg_part = bname.split("-", 1)[0].strip()
            if "." in pkg_part and pkg_part not in idx:
                idx[pkg_part] = d
    return idx


_APK_ENGINE_CACHE = {}


def _apk_has_roblox_engine(apk_or_dir):
    if not apk_or_dir:
        return False
    check_dirs = []
    apk_files = []
    if os.path.isfile(apk_or_dir):
        apk_files.append(apk_or_dir)
        check_dirs.append(os.path.dirname(apk_or_dir))
    elif os.path.isdir(apk_or_dir):
        check_dirs.append(apk_or_dir)

    for d in check_dirs:
        for lib_hit in glob.glob(os.path.join(d, "lib", "*", "*.so")):
            low_so = os.path.basename(lib_hit).lower()
            if any(h in low_so for h in _ENGINE_SO_HINTS):
                return True
        for zf in sorted(glob.glob(os.path.join(d, "*.apk"))):
            if zf not in apk_files:
                apk_files.append(zf)

    for zpath in apk_files[:4]:
        try:
            st_m = os.path.getmtime(zpath)
            cache_key = (zpath, st_m)
            if cache_key in _APK_ENGINE_CACHE:
                if _APK_ENGINE_CACHE[cache_key]:
                    return True
                continue

            found_in_zip = False
            with zipfile.ZipFile(zpath, "r") as zf:
                names = zf.namelist()
                for nm in names:
                    low_nm = nm.lower()
                    if low_nm.startswith("lib/") and any(h in low_nm for h in _ENGINE_SO_HINTS):
                        found_in_zip = True
                        break
                    if "extracontent" in low_nm and ("roblox" in low_nm or "avatar" in low_nm):
                        found_in_zip = True
                        break
                if not found_in_zip and "AndroidManifest.xml" in names:
                    raw_m = zf.read("AndroidManifest.xml")[:262144]
                    if any(sig in raw_m for sig in _ROBLOX_MANIFEST_SIGS):
                        if b"com.noka" not in raw_m and "com.noka".encode("utf-16le") not in raw_m:
                            found_in_zip = True

            _APK_ENGINE_CACHE[cache_key] = found_in_zip
            if found_in_zip:
                return True
        except Exception:
            continue

    return False


def discover_roblox_packages():
    candidates = {}
    xml_paths = _read_packages_xml_codepaths()
    app_dirs = _index_data_app_dirs()

    for pkg, cp in xml_paths.items():
        candidates[pkg] = cp
    for pkg, cp in app_dirs.items():
        candidates.setdefault(pkg, cp)

    pkg_list_file = "/data/system/packages.list"
    if os.path.isfile(pkg_list_file):
        try:
            with open(pkg_list_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    parts = line.strip().split()
                    if parts and "." in parts[0]:
                        candidates.setdefault(parts[0], "")
        except Exception:
            pass

    for pm_cmd in (["pm", "list", "packages", "-3", "-f"], ["su", "2000", "pm", "list", "packages", "-3", "-f"]):
        rc, out, _ = run_cmd(pm_cmd, timeout=8)
        if rc == 0 and out:
            for line in out.splitlines():
                line = line.strip()
                if not line.startswith("package:"):
                    continue
                rest = line[8:]
                if "=" in rest:
                    apk_p, pkg_n = rest.rsplit("=", 1)
                    candidates[pkg_n.strip()] = apk_p.strip()
                else:
                    candidates.setdefault(rest.strip(), "")
            break

    detected = []
    for pkg, code_path in sorted(candidates.items()):
        if not pkg or pkg.startswith(SYSTEM_PKG_PREFIXES):
            continue
        low = pkg.lower()
        if low in ("com.noka", "com.noka.app", "com.noka.installer", "com.nokapremium"):
            continue

        ddir = get_pkg_data_dir(pkg)
        if not os.path.isdir(ddir) and not code_path:
            continue

        has_rbx_data = (
            os.path.isdir(f"{ddir}/app_webview")
            or os.path.isfile(f"{ddir}/shared_prefs/com.roblox.client_preferences.xml")
            or os.path.isfile(f"{ddir}/shared_prefs/com.roblox.client.vnggames_preferences.xml")
        )
        has_hint = any(h in low for h in KNOWN_EXECUTOR_CLONE_HINTS)

        if has_rbx_data:
            detected.append(pkg)
            continue

        cp_to_check = code_path or app_dirs.get(pkg, "")
        if cp_to_check and _apk_has_roblox_engine(cp_to_check):
            detected.append(pkg)
            continue

        if has_hint and os.path.isdir(ddir):
            detected.append(pkg)

    return sorted(set(detected))


def get_running_roblox_processes(known_pkgs):
    running = {}
    pkg_set = set(known_pkgs or [])
    if not pkg_set:
        return running
    try:
        for pid_str in os.listdir("/proc"):
            if not pid_str.isdigit():
                continue
            try:
                with open(f"/proc/{pid_str}/cmdline", "rb") as f:
                    cmd = f.read().split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
                if cmd in pkg_set and ":" not in cmd:
                    ram_mb = 0
                    try:
                        with open(f"/proc/{pid_str}/status", "r") as sf:
                            for line in sf:
                                if line.startswith("VmRSS:"):
                                    ram_mb = int(float(line.split()[1]) / 1024.0)
                                    break
                    except Exception:
                        pass
                    running[cmd] = (int(pid_str), ram_mb)
            except Exception:
                continue
    except Exception:
        pass
    return running


def extract_account_info_from_pkg(pkg):
    ddir = get_pkg_data_dir(pkg)
    uid = ""
    uname = ""
    cookie = ""

    for sp in glob.glob(f"{ddir}/shared_prefs/*.xml"):
        try:
            with open(sp, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read()
            if not uid:
                m_uid = re.search(r'name="(?:userId|UserId|user_id)"[^>]*>(\d{5,20})<', txt)
                if not m_uid:
                    m_uid = re.search(r'name="(?:userId|UserId|user_id)"\s+value="(\d{5,20})"', txt)
                if m_uid:
                    uid = m_uid.group(1)
            if not uname:
                m_un = re.search(r'name="(?:username|Username|userName)"[^>]*>([^<]{2,32})<', txt)
                if m_un and not m_un.group(1).startswith("{"):
                    uname = m_un.group(1).strip()
        except Exception:
            continue

    for db_rel in ("app_webview/Default/Cookies", "app_webview/Cookies"):
        db_path = f"{ddir}/{db_rel}"
        if not os.path.isfile(db_path):
            continue
        tmp_db = f"/tmp/xt_ck_{os.getpid()}_{random.randint(1000,9999)}.db"
        try:
            shutil.copy2(db_path, tmp_db)
            conn = sqlite3.connect(tmp_db)
            cur = conn.cursor()
            cur.execute("SELECT value FROM cookies WHERE name='.ROBLOSECURITY' LIMIT 1")
            row = cur.fetchone()
            if row and row[0]:
                val = row[0]
                if isinstance(val, bytes):
                    val = val.decode("utf-8", errors="ignore")
                if "_|WARNING:-DO-NOT-SHARE-THIS" in val:
                    cookie = val[val.index("_|WARNING:-DO-NOT-SHARE-THIS"):]
                else:
                    cookie = val
            conn.close()
        except Exception:
            pass
        finally:
            try:
                if os.path.exists(tmp_db):
                    os.remove(tmp_db)
            except Exception:
                pass
        if cookie:
            break

    if not uid or not uname:
        for app_st in glob.glob(f"{ddir}/files/appData/LocalStorage/appStorage.json"):
            try:
                with open(app_st, "r", encoding="utf-8", errors="ignore") as f:
                    st_obj = json.load(f)
                if isinstance(st_obj, dict):
                    if not uid and st_obj.get("UserId"):
                        uid = str(st_obj["UserId"])
                    if not uname and st_obj.get("Username"):
                        uname = str(st_obj["Username"])
            except Exception:
                pass

    return uid, uname, cookie


def inject_cookie_into_pkg(pkg, cookie_str):
    ddir = get_pkg_data_dir(pkg)
    ck = cookie_str.strip()
    if not ck:
        return False
    db_path = f"{ddir}/app_webview/Default/Cookies"
    if not os.path.isfile(db_path):
        db_path = f"{ddir}/app_webview/Cookies"
    if not os.path.isfile(db_path):
        return False
    try:
        st = os.stat(ddir)
        p_uid, p_gid = st.st_uid, st.st_gid
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("UPDATE cookies SET value=?, encrypted_value=X'' WHERE name='.ROBLOSECURITY'", (ck,))
        if cur.rowcount == 0:
            now_webkit = int((time.time() + 11644473600) * 1000000)
            exp_webkit = now_webkit + (365 * 86400 * 1000000)
            cur.execute(
                """INSERT INTO cookies (creation_utc, host_key, name, value, path, expires_utc, is_secure, is_httponly, last_access_utc, has_expires, is_persistent, priority, samesite, source_scheme)
                   VALUES (?, '.roblox.com', '.ROBLOSECURITY', ?, '/', ?, 1, 1, ?, 1, 1, 1, 0, 2)""",
                (now_webkit, ck, exp_webkit, now_webkit),
            )
        conn.commit()
        conn.close()
        os.chown(db_path, p_uid, p_gid)
        return True
    except Exception:
        return False


def parse_vip_or_place_input(raw_input):
    s = (raw_input or "").strip()
    if not s:
        return f"roblox://placeId={PS99_PLACE_ID}", f"Pet Sim 99 ({PS99_PLACE_ID})"
    if s.isdigit():
        return f"roblox://placeId={s}", f"Place {s}"
    if s.startswith("roblox://"):
        return s, s[:36]

    parsed = urlparse(s)
    qs = parse_qs(parsed.query)
    if "code" in qs and qs["code"]:
        code = qs["code"][0]
        return f"roblox://navigation/share_links?code={code}&type=Server", f"ShareLink ({code[:8]}...)"
    if "privateServerLinkCode" in qs and qs["privateServerLinkCode"]:
        lc = qs["privateServerLinkCode"][0]
        m_pid = re.search(r"/games/(\d+)", parsed.path or "")
        pid = m_pid.group(1) if m_pid else PS99_PLACE_ID
        return f"roblox://placeId={pid}&linkCode={lc}", f"VIP {pid} ({lc[:8]}...)"
    m_game = re.search(r"/games/(\d+)", parsed.path or "")
    if m_game:
        pid = m_game.group(1)
        return f"roblox://placeId={pid}", f"Place {pid}"
    return f"roblox://placeId={PS99_PLACE_ID}", f"Pet Sim 99 ({PS99_PLACE_ID})"


def launch_roblox_package(pkg, uri, noka_wait_sec=4):
    user_id = get_pkg_user_id(pkg)
    low = pkg.lower()

    if "noka" in low and noka_wait_sec > 0:
        run_cmd(["monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], timeout=6)
        time.sleep(min(8, max(2, int(noka_wait_sec))))

    cmd = [
        "am", "start",
        "--user", user_id,
        "-a", "android.intent.action.VIEW",
        "-d", uri,
        "-p", pkg,
    ]
    rc, _, _ = run_cmd(cmd, timeout=8)
    if rc != 0:
        run_cmd(["monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], timeout=6)

    for _ in range(8):
        time.sleep(1.0)
        procs = get_running_roblox_processes([pkg])
        if pkg in procs:
            return True
    return False


def stop_roblox_package(pkg):
    user_id = get_pkg_user_id(pkg)
    run_cmd(["am", "force-stop", "--user", user_id, pkg], timeout=6)


# ==============================================================================
# MAIN ENGINE & INTERACTIVE TERMINAL UI (MENU-FIRST DESIGN)
# ==============================================================================
class XuantamRejoinManager:
    def __init__(self):
        ensure_dirs()
        self.cfg = load_json(CONFIG_PATH, DEFAULT_CONFIG)
        self.pkg_store = load_json(PACKAGES_PATH, {"packages": {}})
        self.sys_mon = SystemMonitor()
        self.logs = []
        self._state_lock = threading.Lock()
        self._latest_snapshot = {"tabs": [], "accounts": {}}

        self.tab_runtime = {}
        self.last_launch_global = 0.0
        self.last_sync_at = 0.0
        self.last_audit_at = 0.0
        self.monitoring_active = False

        self.hwid_worker = HwidResetWorker(self.cfg, self.add_log)
        self.web_worker = WebCloudSyncWorker(
            self.cfg,
            self.sys_mon,
            self.get_latest_snapshot,
            self.add_log,
        )

    def save_all(self):
        atomic_write_json(CONFIG_PATH, self.cfg)
        atomic_write_json(PACKAGES_PATH, self.pkg_store)

    def add_log(self, msg):
        ts = time.strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        self.logs.append(line)
        if len(self.logs) > 8:
            self.logs = self.logs[-8:]

    def get_latest_snapshot(self):
        with self._state_lock:
            return json.loads(json.dumps(self._latest_snapshot))

    def sync_packages(self, initial=False):
        installed = discover_roblox_packages()
        stored_map = self.pkg_store.setdefault("packages", {})

        if self.cfg.get("auto_sync_packages", True) or initial:
            for old_pkg in list(stored_map.keys()):
                if old_pkg not in installed:
                    del stored_map[old_pkg]
                    self.tab_runtime.pop(old_pkg, None)
                    self.add_log(f"Đã gỡ package đã xóa: {old_pkg}")

            for pkg in installed:
                if pkg not in stored_map:
                    ed = "VNG" if is_vng_package(pkg) else "QT"
                    stored_map[pkg] = {
                        "package": pkg,
                        "edition": ed,
                        "enabled": True,
                        "username": "Unknown",
                        "user_id": "",
                    }
                    self.add_log(f"Phát hiện app mới ({ed}): {pkg}")

        for pkg, info in stored_map.items():
            uid, uname, _ = extract_account_info_from_pkg(pkg)
            if uid:
                info["user_id"] = uid
            if uname:
                info["username"] = uname
            if "edition" not in info:
                info["edition"] = "VNG" if is_vng_package(pkg) else "QT"

        self.save_all()
        return list(stored_map.keys())

    def rotate_account_from_pool(self, pkg):
        pool_file = CUSTOM_POOL_PATH if self.cfg.get("change_accounts_custom") else COOKIES_POOL_PATH
        if not os.path.isfile(pool_file):
            return False
        used = set(self.cfg.get("used_cookies") or [])
        try:
            with open(pool_file, "r", encoding="utf-8", errors="ignore") as f:
                lines = [ln.strip() for ln in f if ln.strip()]
            for ln in lines:
                ck = ln.split(":")[-1] if "_|WARNING:" in ln else ln
                if ck not in used and "_|WARNING:" in ck:
                    if inject_cookie_into_pkg(pkg, ck):
                        used.add(ck)
                        self.cfg["used_cookies"] = list(used)[-500:]
                        self.save_all()
                        self.add_log(f"Đã đổi cookie mới cho {pkg}")
                        return True
        except Exception:
            pass
        return False

    def collect_passive_snapshot(self):
        """Reads running tabs & Lua bridge data without launching or stopping any apps."""
        stored_map = self.pkg_store.get("packages", {})
        all_pkgs = list(stored_map.keys())
        running_procs = get_running_roblox_processes(all_pkgs)
        hb_by_uid, hb_by_user = read_all_heartbeats(known_pkgs=all_pkgs)
        tel_by_uid, tel_by_user = read_all_telemetry(known_pkgs=all_pkgs)

        snapshot_tabs = []
        snapshot_accounts = {}

        for pkg, info in stored_map.items():
            ed = info.get("edition", "QT")
            uid = str(info.get("user_id") or "")
            uname = str(info.get("username") or "Unknown")
            hb = hb_by_uid.get(uid) or hb_by_user.get(uname.lower())
            tel = tel_by_uid.get(uid) or tel_by_user.get(uname.lower())
            if hb:
                if hb.get("user_id"):
                    uid = str(hb["user_id"])
                    info["user_id"] = uid
                if hb.get("username"):
                    uname = str(hb["username"])
                    info["username"] = uname
            is_run = pkg in running_procs
            ram_mb = running_procs[pkg][1] if is_run else 0
            fps = int(hb.get("fps") or 0) if hb else 0
            ping_ms = int(hb.get("ping_ms") or 0) if hb else 0
            w_ready = bool(hb.get("world_ready")) if hb else False

            snapshot_tabs.append({
                "package": pkg,
                "edition": ed,
                "username": uname,
                "user_id": uid,
                "status": "Joined" if w_ready else ("Running" if is_run else "Idle"),
                "running": is_run,
                "fps": fps,
                "ping_ms": ping_ms,
                "ram_mb": ram_mb,
                "world_ready": w_ready,
            })
            acc_key = uid if uid else pkg
            if tel or hb or is_run:
                snapshot_accounts[acc_key] = {
                    "heartbeat": hb or {
                        "user_id": acc_key,
                        "username": uname,
                        "fps": fps,
                        "ping_ms": ping_ms,
                        "ram_mb": ram_mb,
                    },
                    "tab_info": {
                        "package": pkg,
                        "edition": ed,
                        "username": uname,
                        "ram_mb": ram_mb,
                    },
                    "telemetry": tel or {
                        "user_id": acc_key,
                        "username": uname,
                    },
                }

        with self._state_lock:
            self._latest_snapshot = {
                "tabs": snapshot_tabs,
                "accounts": snapshot_accounts,
            }

    def monitor_tick(self):
        now = time.time()
        self.sys_mon.get_cpu_ram()

        if (now - self.last_sync_at) >= int(self.cfg.get("sync_interval_sec", 18)):
            self.last_sync_at = now
            self.sync_packages(initial=False)

        stored_map = self.pkg_store.get("packages", {})
        all_pkgs = list(stored_map.keys())

        if self.cfg.get("auto_deploy_lua", True) and (now - self.last_audit_at) >= int(self.cfg.get("autoexec_audit_sec", 15)):
            self.last_audit_at = now
            _, repaired, _ = verify_and_repair_autoexecute(known_pkgs=all_pkgs, force_rewrite=False)
            if repaired > 0:
                self.add_log(f"Autoexec: Đã tự khôi phục {repaired} file bridge")

        running_procs = get_running_roblox_processes(all_pkgs)
        shield_running_roblox_pids({p: info[0] for p, info in running_procs.items()})

        hb_by_uid, hb_by_user = read_all_heartbeats(known_pkgs=all_pkgs)
        tel_by_uid, tel_by_user = read_all_telemetry(known_pkgs=all_pkgs)

        any_booting = False
        boot_settle_sec = int(self.cfg.get("boot_settle_sec", 60))
        for pkg, info in stored_map.items():
            if not info.get("enabled", True):
                continue
            rt = self.tab_runtime.get(pkg)
            if rt and pkg in running_procs:
                elapsed = now - rt.get("launched_at", 0)
                if elapsed < boot_settle_sec and not rt.get("world_ready", False):
                    any_booting = True
                    break

        snapshot_tabs = []
        snapshot_accounts = {}

        for pkg, info in stored_map.items():
            rt = self.tab_runtime.setdefault(pkg, {
                "launched_at": 0.0,
                "cooldown_until": 0.0,
                "last_hb_ts": 0,
                "status": "Idle",
                "fps": 0,
                "ping_ms": 0,
                "ram_mb": 0,
                "world_ready": False,
                "crashes": 0,
            })

            enabled = info.get("enabled", True)
            ed = info.get("edition", "QT")
            uid = str(info.get("user_id") or "")
            uname = str(info.get("username") or "Unknown")

            hb = hb_by_uid.get(uid) or hb_by_user.get(uname.lower())
            tel = tel_by_uid.get(uid) or tel_by_user.get(uname.lower())

            launched_at = rt.get("launched_at", 0.0)
            fresh_hb = False
            if hb:
                hb_ts = int(hb.get("ts") or 0)
                # Only trust heartbeat written AFTER this tab was launched
                if launched_at <= 0 or hb_ts >= int(launched_at) - 2:
                    fresh_hb = True
                    if hb.get("user_id"):
                        uid = str(hb["user_id"])
                        info["user_id"] = uid
                    if hb.get("username"):
                        uname = str(hb["username"])
                        info["username"] = uname
                    rt["fps"] = int(hb.get("fps") or 0)
                    rt["ping_ms"] = int(hb.get("ping_ms") or 0)
                    rt["world_ready"] = bool(hb.get("world_ready"))
                    rt["last_hb_ts"] = hb_ts

            is_proc_running = pkg in running_procs
            if is_proc_running:
                _, ram_mb = running_procs[pkg]
                rt["ram_mb"] = ram_mb
            else:
                rt["ram_mb"] = 0
                rt["fps"] = 0
                rt["world_ready"] = False

            if not enabled:
                rt["status"] = "Disabled"
            elif is_proc_running:
                elapsed_boot = now - launched_at if launched_at > 0 else 999
                hb_age = now - rt.get("last_hb_ts", 0) if rt.get("last_hb_ts", 0) > 0 else 9999

                if fresh_hb and hb.get("error_prompt") and hb_age < 35:
                    err_c = hb.get("error_code") or "ERR"
                    rt["status"] = f"Disconnected ({err_c})"
                    self.add_log(f"{mask_name(uname, self.cfg.get('mask_usernames'))} mất kết nối ({err_c}) -> Rejoin")
                    stop_roblox_package(pkg)
                    purge_stale_heartbeat_for_uid(uid, known_pkgs=all_pkgs)
                    rt["last_hb_ts"] = 0
                    rt["world_ready"] = False
                    rt["launched_at"] = 0.0
                    rt["cooldown_until"] = now + int(self.cfg.get("crash_cooldown_sec", 22))
                    self.hwid_worker.request_reset(f"Disconnect {err_c}")
                    is_proc_running = False
                elif rt["world_ready"] and hb_age <= int(self.cfg.get("heartbeat_timeout_sec", 135)):
                    rt["status"] = "Joined"
                elif elapsed_boot < int(self.cfg.get("boot_grace_sec", 160)):
                    rt["status"] = "Booting"
                elif hb_age > int(self.cfg.get("heartbeat_timeout_sec", 135)):
                    rt["status"] = "Frozen -> Restart"
                    self.add_log(f"{mask_name(uname, self.cfg.get('mask_usernames'))} treo heartbeat > {hb_age:.0f}s -> Khởi động lại")
                    stop_roblox_package(pkg)
                    purge_stale_heartbeat_for_uid(uid, known_pkgs=all_pkgs)
                    if self.cfg.get("auto_clear_cache_on_crash", True):
                        clear_package_transient_cache(pkg)
                    rt["last_hb_ts"] = 0
                    rt["world_ready"] = False
                    rt["launched_at"] = 0.0
                    rt["cooldown_until"] = now + int(self.cfg.get("crash_cooldown_sec", 22))
                    self.hwid_worker.request_reset("Tab Frozen")
                    is_proc_running = False
                else:
                    rt["status"] = "Loading"
            else:
                if launched_at > 0 and (now - launched_at) > 15 and rt.get("cooldown_until", 0) < now:
                    rt["crashes"] += 1
                    rt["cooldown_until"] = now + int(self.cfg.get("crash_cooldown_sec", 22))
                    purge_stale_heartbeat_for_uid(uid, known_pkgs=all_pkgs)
                    if self.cfg.get("auto_clear_cache_on_crash", True):
                        clear_package_transient_cache(pkg)
                    self.add_log(f"{mask_name(uname, self.cfg.get('mask_usernames'))} bị thoát/crash -> Đợi {self.cfg.get('crash_cooldown_sec')}s")
                    self.hwid_worker.request_reset("Tab Crash")
                    rt["launched_at"] = 0.0

                if now < rt.get("cooldown_until", 0):
                    rem = int(rt["cooldown_until"] - now)
                    rt["status"] = f"Cooldown ({rem}s)"
                elif self.sys_mon.sys_ram_pct >= float(self.cfg.get("ram_pause_threshold", 92.0)):
                    rt["status"] = f"RAM High ({self.sys_mon.sys_ram_pct:.0f}%)"
                    relieve_system_memory()
                elif any_booting:
                    rt["status"] = "Waiting Boot"
                elif (now - self.last_launch_global) < int(self.cfg.get("stagger_delay_sec", 40)):
                    rem = int(self.cfg.get("stagger_delay_sec", 40) - (now - self.last_launch_global))
                    rt["status"] = f"Queue ({rem}s)"
                else:
                    blocked_list = set(self.cfg.get("blocked_accounts") or [])
                    if (self.cfg.get("auto_block") and uname in blocked_list) or self.cfg.get("change_accounts") or self.cfg.get("change_accounts_custom"):
                        self.rotate_account_from_pool(pkg)

                    uri = self.cfg.get("active_vng_launch_uri") if (ed == "VNG" and self.cfg.get("active_vng_launch_uri")) else self.cfg.get("active_launch_uri")
                    purge_stale_heartbeat_for_uid(uid, known_pkgs=all_pkgs)
                    rt["last_hb_ts"] = 0
                    rt["world_ready"] = False
                    rt["status"] = "Launching..."
                    rt["launched_at"] = time.time()
                    self.last_launch_global = rt["launched_at"]
                    any_booting = True
                    self.hwid_worker.request_reset(f"Launch {pkg}")
                    self.add_log(f"Mở [{ed}] {mask_name(uname, self.cfg.get('mask_usernames'))} ({pkg})")
                    if launch_roblox_package(pkg, uri, noka_wait_sec=self.cfg.get("noka_auth_wait_sec", 4)):
                        is_proc_running = True
                    rt["status"] = "Booting"

            tab_entry = {
                "package": pkg,
                "edition": ed,
                "username": uname,
                "user_id": uid,
                "status": rt["status"],
                "running": bool(is_proc_running),
                "fps": rt["fps"],
                "ping_ms": rt["ping_ms"],
                "ram_mb": rt["ram_mb"],
                "world_ready": rt["world_ready"],
            }
            snapshot_tabs.append(tab_entry)

            acc_key = uid if uid else pkg
            if tel or hb or is_proc_running:
                snapshot_accounts[acc_key] = {
                    "heartbeat": hb or {
                        "user_id": acc_key,
                        "username": uname,
                        "fps": rt["fps"],
                        "ping_ms": rt["ping_ms"],
                        "ram_mb": rt["ram_mb"],
                    },
                    "tab_info": {
                        "package": pkg,
                        "edition": ed,
                        "username": uname,
                        "ram_mb": rt["ram_mb"],
                    },
                    "telemetry": tel or {
                        "user_id": acc_key,
                        "username": uname,
                    },
                }

        with self._state_lock:
            self._latest_snapshot = {
                "tabs": snapshot_tabs,
                "accounts": snapshot_accounts,
            }

    # --------------------------------------------------------------------------
    # RUNNING DASHBOARD (ONLY SHOWN AFTER USER PRESSES 1 TO START)
    # --------------------------------------------------------------------------
    def render_running_dashboard(self):
        clear_screen()
        cols = get_term_cols()
        cpu, ram = self.sys_mon.get_cpu_ram()
        sys_ram = self.sys_mon.sys_ram_pct

        print(ASCII_BANNER)
        print(f"{C_BOLD}{C_CYAN}  {APP_TITLE} REJOIN {APP_VERSION}{C_RESET} | {C_GREEN}● ĐANG CHẠY{C_RESET} | {C_WHITE}{self.cfg.get('active_label')}{C_RESET}")
        print(f"{C_DIM}  CPU: {cpu:.2f}% | Tool RAM: {ram:.1f}% | Sys RAM: {sys_ram:.1f}% | Root: {'YES' if is_root() else 'NO'}{C_RESET}")

        web_on = self.cfg.get("web_sync_enabled") and bool((self.cfg.get("web_api_key") or "").strip())
        web_tag = f"{C_GREEN}ON ({self.web_worker.last_sync_msg}){C_RESET}" if web_on else f"{C_DIM}OFF{C_RESET}"
        hwid_tag = f"{C_GREEN}ON{C_RESET}" if self.cfg.get("auto_reset_hwid") else f"{C_DIM}OFF{C_RESET}"
        print(f"  Web Cloud Sync: {web_tag} | Auto Reset HWID: {hwid_tag}")
        print(f"{C_BLUE}{'─' * min(cols, 68)}{C_RESET}")

        stored_map = self.pkg_store.get("packages", {})
        if not stored_map:
            print(f"{C_YELLOW}  [!] Không tìm thấy app Roblox / Noka Clone nào.{C_RESET}")
        else:
            print(f"{C_BOLD}  {'#':<2} {'Bản':<3} {'Tài khoản':<14} {'Trạng thái':<18} {'RAM/FPS':<11}{C_RESET}")
            for idx, (pkg, info) in enumerate(stored_map.items(), 1):
                rt = self.tab_runtime.get(pkg, {})
                ed = info.get("edition", "QT")
                uname = mask_name(info.get("username", "Unknown"), self.cfg.get("mask_usernames", True))
                st = rt.get("status", "Idle")
                ram_mb = rt.get("ram_mb", 0)
                fps = rt.get("fps", 0)

                st_col = C_GREEN if st == "Joined" else (C_YELLOW if "Boot" in st or "Queue" in st or "Wait" in st else C_RED)
                print(f"  {idx:<2} {ed:<3} {uname:<14} {st_col}{st:<18}{C_RESET} {ram_mb}MB/{fps}f")

        print(f"{C_BLUE}{'─' * min(cols, 68)}{C_RESET}")
        if self.logs:
            for lg in self.logs[-5:]:
                print(f"{C_DIM}  {lg}{C_RESET}")
            print(f"{C_BLUE}{'─' * min(cols, 68)}{C_RESET}")
        print(f"{C_BOLD}{C_YELLOW}  [M + Enter] Tạm dừng & Quay lại Menu Cài Đặt | [Q + Enter] Thoát{C_RESET}")

    def run_monitor_loop(self):
        self.monitoring_active = True
        self.web_worker.set_active(True)
        cmd_queue = []

        def _stdin_reader():
            while self.monitoring_active:
                try:
                    line = sys.stdin.readline()
                    if line:
                        cmd_queue.append(line.strip().lower())
                except Exception:
                    time.sleep(0.5)

        t_in = threading.Thread(target=_stdin_reader, daemon=True)
        t_in.start()

        try:
            while self.monitoring_active:
                self.monitor_tick()
                self.render_running_dashboard()

                sleep_steps = max(1, int(self.cfg.get("loop_interval_sec", 6)))
                for _ in range(sleep_steps * 2):
                    if cmd_queue:
                        cmd = cmd_queue.pop(0)
                        if cmd == "m":
                            self.monitoring_active = False
                            self.web_worker.set_active(False)
                            return "menu"
                        elif cmd == "q":
                            self.monitoring_active = False
                            self.web_worker.set_active(False)
                            return "quit"
                    time.sleep(0.5)
        except KeyboardInterrupt:
            self.monitoring_active = False
            self.web_worker.set_active(False)
            return "menu"
        return "menu"

    # --------------------------------------------------------------------------
    # INTERACTIVE CONFIGURATION SUB-MENUS
    # --------------------------------------------------------------------------
    def handle_web_sync_menu(self):
        while True:
            clear_screen()
            def_dev, _, _ = get_device_identity()
            cur_dev = (self.cfg.get("device_name") or "").strip() or def_dev
            cur_url = normalize_web_url(self.cfg.get("web_panel_url", "")) or "Chưa nhập"
            cur_key = (self.cfg.get("web_api_key") or "").strip()
            masked_key = (cur_key[:8] + "..." + cur_key[-4:]) if len(cur_key) > 12 else (cur_key or "Chưa nhập")
            enabled = bool(self.cfg.get("web_sync_enabled"))

            print(f"{C_BOLD}{C_CYAN}=== CÀI ĐẶT WEB CLOUD SYNC (API KEY) ==={C_RESET}")
            print(f"  1. Trạng thái đồng bộ : {C_GREEN + 'ĐANG BẬT (ON)' if enabled else C_RED + 'ĐANG TẮT (OFF)'}{C_RESET}")
            print(f"  2. Nhập API Key Web   : {C_CYAN}{masked_key}{C_RESET}")
            print(f"  3. Nhập Link Web      : {C_WHITE}{cur_url}{C_RESET}")
            print(f"  4. Đặt tên thiết bị   : {C_WHITE}{cur_dev}{C_RESET}")
            print(f"  5. Chu kỳ đồng bộ     : {C_WHITE}{self.cfg.get('web_sync_interval_sec', 12)} giây{C_RESET}")
            print(f"  6. {C_GREEN}Test kết nối & Đồng bộ ngay lập tức{C_RESET}")
            print(f"  0. Quay lại Menu chính")
            print(f"{C_DIM}  Trạng thái gần nhất: {self.web_worker.last_sync_msg}{C_RESET}")

            ch = input(f"\n{C_BOLD}Chọn mục (0-6): {C_RESET}").strip()
            if ch == "0":
                break
            elif ch == "1":
                self.cfg["web_sync_enabled"] = not enabled
                self.save_all()
            elif ch == "2":
                new_k = input("Dán API Key từ web (vd: xt_...): ").strip()
                if new_k:
                    self.cfg["web_api_key"] = new_k
                    self.cfg["web_sync_enabled"] = True
                    self.save_all()
                    print(f"{C_GREEN}✓ Đã lưu API Key và tự bật Web Sync!{C_RESET}")
                    time.sleep(0.8)
            elif ch == "3":
                new_u = input("Nhập Link Web (vd: https://nxuantam.pythonanywhere.com): ").strip()
                if new_u:
                    self.cfg["web_panel_url"] = normalize_web_url(new_u)
                    self.save_all()
                    print(f"{C_GREEN}✓ Đã lưu Link Web: {self.cfg['web_panel_url']}{C_RESET}")
                    time.sleep(0.8)
            elif ch == "4":
                new_d = input("Nhập tên máy (vd: Redfinger-1): ").strip()
                if new_d:
                    self.cfg["device_name"] = new_d
                    self.save_all()
            elif ch == "5":
                sec = input("Nhập số giây đồng bộ (tối thiểu 6, mặc định 12): ").strip()
                if sec.isdigit() and int(sec) >= 6:
                    self.cfg["web_sync_interval_sec"] = int(sec)
                    self.save_all()
            elif ch == "6":
                print(f"{C_YELLOW}Đang kiểm tra kết nối tới Web Panel...{C_RESET}")
                ok_p, msg_p = ping_web_panel(self.cfg.get("web_panel_url", ""), self.cfg.get("web_api_key", ""))
                print(f"  Ping: {C_GREEN if ok_p else C_RED}{msg_p}{C_RESET}")
                if ok_p:
                    self.collect_passive_snapshot()
                    ok_s, msg_s = self.web_worker.push_now()
                    print(f"  Sync: {C_GREEN if ok_s else C_RED}{msg_s}{C_RESET}")
                input("\nNhấn Enter để tiếp tục...")

    def handle_discord_hwid_menu(self):
        while True:
            clear_screen()
            en = bool(self.cfg.get("auto_reset_hwid"))
            tok = mask_token(self.cfg.get("discord_token", ""))
            url = self.cfg.get("discord_hwid_url", DEFAULT_DISCORD_HWID_URL)
            print(f"{C_BOLD}{C_CYAN}=== DISCORD AUTO RESET HWID / AUTO KEY ==={C_RESET}")
            print(f"  1. Tự động Reset HWID : {C_GREEN + 'ON' if en else C_RED + 'OFF'}{C_RESET}")
            print(f"  2. Nhập Discord Token : {C_WHITE}{tok}{C_RESET}")
            print(f"  3. Link Tin Nhắn HWID : {C_DIM}{url[:50]}...{C_RESET}")
            print(f"  4. Test Token & Bấm Reset HWID ngay")
            print(f"  0. Quay lại Menu chính")
            ch = input(f"\n{C_BOLD}Chọn (0-4): {C_RESET}").strip()
            if ch == "0":
                break
            elif ch == "1":
                self.cfg["auto_reset_hwid"] = not en
                self.save_all()
            elif ch == "2":
                t = input("Dán Discord Token: ").strip()
                if t:
                    self.cfg["discord_token"] = clean_discord_token(t)
                    self.save_all()
            elif ch == "3":
                u = input("Dán URL tin nhắn Discord có nút Reset HWID: ").strip()
                if u:
                    self.cfg["discord_hwid_url"] = u
                    self.save_all()
            elif ch == "4":
                ok_t, msg_t = validate_discord_token(self.cfg.get("discord_token", ""))
                print(f"  Token: {C_GREEN if ok_t else C_RED}{msg_t}{C_RESET}")
                if ok_t:
                    ok_r, msg_r = trigger_discord_hwid_reset(self.cfg.get("discord_token", ""), self.cfg.get("discord_hwid_url", ""))
                    print(f"  Reset: {C_GREEN if ok_r else C_RED}{msg_r}{C_RESET}")
                input("\nNhấn Enter để tiếp tục...")

    def handle_packages_menu(self):
        while True:
            clear_screen()
            stored_map = self.pkg_store.get("packages", {})
            pkg_list = list(stored_map.items())
            print(f"{C_BOLD}{C_CYAN}=== QUẢN LÝ DANH SÁCH APP / TAB ROBLOX ({len(pkg_list)}) ==={C_RESET}")
            if not pkg_list:
                print(f"{C_YELLOW}  Chưa tìm thấy app Roblox nào.{C_RESET}")
            else:
                for idx, (pkg, info) in enumerate(pkg_list, 1):
                    st = f"{C_GREEN}ON {C_RESET}" if info.get("enabled", True) else f"{C_RED}OFF{C_RESET}"
                    ed = info.get("edition", "QT")
                    un = info.get("username", "Unknown")
                    print(f"  {idx}. [{st}] [{ed}] {un} ({pkg})")
            print(f"\n  Nhập số thứ tự (1-{len(pkg_list)}) để Bật/Tắt tab đó")
            print(f"  R. Quét lại danh sách app trên máy")
            print(f"  A. Bật tất cả | D. Tắt tất cả")
            print(f"  0. Quay lại Menu chính")

            ch = input(f"\n{C_BOLD}Chọn: {C_RESET}").strip().lower()
            if ch == "0":
                break
            elif ch == "r":
                self.sync_packages(initial=True)
            elif ch == "a":
                for _, info in pkg_list:
                    info["enabled"] = True
                self.save_all()
            elif ch == "d":
                for _, info in pkg_list:
                    info["enabled"] = False
                self.save_all()
            elif ch.isdigit():
                i = int(ch) - 1
                if 0 <= i < len(pkg_list):
                    _, info = pkg_list[i]
                    info["enabled"] = not info.get("enabled", True)
                    self.save_all()

    def handle_account_rotation_menu(self):
        while True:
            clear_screen()
            print(f"{C_BOLD}{C_CYAN}=== ĐỔI TÀI KHOẢN & CHỐNG BLOCK ==={C_RESET}")
            print(f"  1. Change Accounts (cookies.txt)     : {'ON' if self.cfg.get('change_accounts') else 'OFF'}")
            print(f"  2. Custom Accounts (custom_accounts) : {'ON' if self.cfg.get('change_accounts_custom') else 'OFF'}")
            print(f"  3. Auto Block Account                : {'ON' if self.cfg.get('auto_block') else 'OFF'}")
            print(f"  0. Quay lại Menu chính")
            ch = input(f"\n{C_BOLD}Chọn (0-3): {C_RESET}").strip()
            if ch == "0":
                break
            elif ch == "1":
                self.cfg["change_accounts"] = not self.cfg.get("change_accounts", False)
                self.save_all()
            elif ch == "2":
                self.cfg["change_accounts_custom"] = not self.cfg.get("change_accounts_custom", False)
                self.save_all()
            elif ch == "3":
                self.cfg["auto_block"] = not self.cfg.get("auto_block", False)
                self.save_all()

    def handle_timing_crash_menu(self):
        while True:
            clear_screen()
            print(f"{C_BOLD}{C_CYAN}=== CÀI ĐẶT THỜI GIAN & CHỐNG CRASH ĐA TAB ==={C_RESET}")
            print(f"  1. Giãn cách mở từng tab (Stagger) : {self.cfg.get('stagger_delay_sec')} giây")
            print(f"  2. Thời gian chờ khởi động (Boot)   : {self.cfg.get('boot_grace_sec')} giây")
            print(f"  3. Nghỉ sau khi crash (Cooldown)    : {self.cfg.get('crash_cooldown_sec')} giây")
            print(f"  4. Giới hạn RAM tạm dừng mở tab     : {self.cfg.get('ram_pause_threshold')}%")
            print(f"  5. Tự xóa cache khi crash           : {'ON' if self.cfg.get('auto_clear_cache_on_crash') else 'OFF'}")
            print(f"  0. Quay lại Menu chính")
            ch = input(f"\n{C_BOLD}Chọn (0-5): {C_RESET}").strip()
            if ch == "0":
                break
            elif ch == "1":
                v = input("Giãn cách mở tab (giây, mặc định 40): ").strip()
                if v.isdigit() and int(v) >= 5:
                    self.cfg["stagger_delay_sec"] = int(v)
                    self.save_all()
            elif ch == "2":
                v = input("Thời gian chờ boot (giây, mặc định 160): ").strip()
                if v.isdigit() and int(v) >= 30:
                    self.cfg["boot_grace_sec"] = int(v)
                    self.save_all()
            elif ch == "3":
                v = input("Thời gian nghỉ sau crash (giây, mặc định 22): ").strip()
                if v.isdigit() and int(v) >= 5:
                    self.cfg["crash_cooldown_sec"] = int(v)
                    self.save_all()
            elif ch == "4":
                v = input("Ngưỡng RAM % tạm dừng mở thêm tab (mặc định 92): ").strip()
                if v.isdigit() and 50 <= int(v) <= 99:
                    self.cfg["ram_pause_threshold"] = float(v)
                    self.save_all()
            elif ch == "5":
                self.cfg["auto_clear_cache_on_crash"] = not self.cfg.get("auto_clear_cache_on_crash", True)
                self.save_all()

    # --------------------------------------------------------------------------
    # MAIN MENU (OPENS IMMEDIATELY ON LAUNCH — NO AUTO-RUN)
    # --------------------------------------------------------------------------
    def run(self):
        ensure_system_path()
        install_tty_guard()
        protect_termux_from_oom()
        pkgs = self.sync_packages(initial=True)
        if self.cfg.get("auto_deploy_lua", True):
            deploy_lua_scripts(known_pkgs=pkgs)

        while True:
            clear_screen()
            cols = get_term_cols()
            stored_map = self.pkg_store.get("packages", {})
            enabled_cnt = sum(1 for v in stored_map.values() if v.get("enabled", True))
            total_cnt = len(stored_map)

            web_on = self.cfg.get("web_sync_enabled") and bool((self.cfg.get("web_api_key") or "").strip())
            web_status = f"{C_GREEN}ON{C_RESET}" if web_on else f"{C_RED}OFF{C_RESET}"
            hwid_status = f"{C_GREEN}ON{C_RESET}" if self.cfg.get("auto_reset_hwid") else f"{C_RED}OFF{C_RESET}"
            vng_lbl = self.cfg.get("active_vng_label") or "Dùng chung QT"

            print(ASCII_BANNER)
            print(f"{C_BOLD}{C_CYAN}  {APP_TITLE} REJOIN {APP_VERSION}{C_RESET} | {C_YELLOW}CHẾ ĐỘ CÀI ĐẶT (CHƯA CHẠY){C_RESET}")
            print(f"{C_DIM}  App phát hiện: {enabled_cnt}/{total_cnt} tab bật | Root: {'YES' if is_root() else 'NO'}{C_RESET}")
            print(f"{C_BLUE}{'─' * min(cols, 66)}{C_RESET}")
            print(f"  {C_GREEN}{C_BOLD}1. ▶ BẮT ĐẦU CHẠY AUTO-REJOIN (Start){C_RESET}")
            print(f"  2. Link VIP / Place ID (QT)   : {C_WHITE}{self.cfg.get('active_label')}{C_RESET}")
            print(f"  3. Link VIP Server riêng VNG  : {C_WHITE}{vng_lbl}{C_RESET}")
            print(f"  4. {C_CYAN}Web Cloud Sync (API Key)   : [{web_status}{C_CYAN}] ({self.web_worker.last_sync_msg}){C_RESET}")
            print(f"  5. Auto Reset HWID Discord    : [{hwid_status}] ({mask_token(self.cfg.get('discord_token', ''))})")
            print(f"  6. Quản lý App / Tab Roblox   : {C_WHITE}{enabled_cnt}/{total_cnt} tab đang bật{C_RESET}")
            print(f"  7. Đổi tài khoản (Cookie Pool): {'ON' if (self.cfg.get('change_accounts') or self.cfg.get('change_accounts_custom')) else 'OFF'}")
            print(f"  8. Thời gian & Chống Crash    : Stagger {self.cfg.get('stagger_delay_sec')}s | RAM {self.cfg.get('ram_pause_threshold')}%")
            print(f"  9. Cài lại file Autoexecute (Bridge Kho Pet + Rank BXH)")
            print(f" 10. Ẩn tên tài khoản (***hps1): {'ON' if self.cfg.get('mask_usernames') else 'OFF'}")
            print(f" 11. Dừng toàn bộ tab Roblox đang chạy (Force Stop All)")
            print(f"  0. Thoát Tool")
            print(f"{C_BLUE}{'─' * min(cols, 66)}{C_RESET}")

            try:
                ch = input(f"{C_BOLD}Nhập lựa chọn của bạn: {C_RESET}").strip()
            except (KeyboardInterrupt, EOFError):
                break

            if ch == "1":
                res = self.run_monitor_loop()
                if res == "quit":
                    break
            elif ch == "2":
                raw = input("Nhập Place ID hoặc Link VIP Server QT (Enter = PS99 8737899170): ").strip()
                uri, lbl = parse_vip_or_place_input(raw)
                self.cfg["active_launch_uri"] = uri
                self.cfg["active_label"] = lbl
                self.save_all()
            elif ch == "3":
                raw = input("Nhập Link VIP Server VNG (Enter để xóa dùng chung QT): ").strip()
                if not raw:
                    self.cfg["active_vng_launch_uri"] = ""
                    self.cfg["active_vng_label"] = ""
                else:
                    uri, lbl = parse_vip_or_place_input(raw)
                    self.cfg["active_vng_launch_uri"] = uri
                    self.cfg["active_vng_label"] = lbl
                self.save_all()
            elif ch == "4":
                self.handle_web_sync_menu()
            elif ch == "5":
                self.handle_discord_hwid_menu()
            elif ch == "6":
                self.handle_packages_menu()
            elif ch == "7":
                self.handle_account_rotation_menu()
            elif ch == "8":
                self.handle_timing_crash_menu()
            elif ch == "9":
                cnt = deploy_lua_scripts(known_pkgs=list(stored_map.keys()))
                print(f"{C_GREEN}✓ Đã cài/cập nhật {cnt} file script vào Autoexecute.{C_RESET}")
                time.sleep(1.0)
            elif ch == "10":
                self.cfg["mask_usernames"] = not self.cfg.get("mask_usernames", True)
                self.save_all()
            elif ch == "11":
                for pkg in list(stored_map.keys()):
                    stop_roblox_package(pkg)
                print(f"{C_YELLOW}✓ Đã dừng toàn bộ tab Roblox.{C_RESET}")
                time.sleep(1.0)
            elif ch == "0":
                break

        self.hwid_worker.stop()
        self.web_worker.stop()
        restore_tty_mode()
        print(f"\n{C_YELLOW}Đã thoát XUANTAM REJOIN.{C_RESET}")


if __name__ == "__main__":
    app = XuantamRejoinManager()
    app.run()
