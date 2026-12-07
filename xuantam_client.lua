--!optimize 2
-- XUANTAM REJON Client Bridge + Tab Overlay + Headless RAM Optimizer (Offline Local Only)
if getgenv and getgenv().__XUANTAM_CLIENT_LOADED then return end
if getgenv then
    getgenv().__XUANTAM_CLIENT_LOADED = true
    getgenv().__XUANTAM_ACTIVE = true
end

-- ==========================================
-- 1. HEADLESS RAM & FPS OPTIMIZER + ANTI-AFK
-- ==========================================
local DISABLE_3D_RENDER = true
local TARGET_FPS_CAP = 12
local IDLE_FPS_CAP = 8
local bootClock = os.clock()

local FAST_FLAGS = {
    {"DFFlagDebugPauseVoxelizer", "DebugPauseVoxelizer", "true"},
    {"FFlagDebugSkyGray", "DebugSkyGray", "true"},
    {"DFIntDebugFRMQualityLevelOverride", "DebugFRMQualityLevelOverride", "1"},
    {"FIntFRMMinGrassDistance", "FRMMinGrassDistance", "0"},
    {"FIntFRMMaxGrassDistance", "FRMMaxGrassDistance", "0"},
    {"DFIntTaskSchedulerTargetFps", "TaskSchedulerTargetFps", "12"},
    {"FIntRenderLocalLightUpdatesMax", "RenderLocalLightUpdatesMax", "0"},
    {"FIntRenderMaxShadowAtlasUsageBeforeDownscale", "RenderMaxShadowAtlasUsageBeforeDownscale", "0"},
    {"FIntDebugForceMSAASamples", "DebugForceMSAASamples", "0"},
    {"FIntDebugTextureManagerSkipMips", "DebugTextureManagerSkipMips", "8"},
    {"FFlagRenderNoLowFrmBloom", "RenderNoLowFrmBloom", "true"},
    {"DFIntRenderTextureMipBias", "RenderTextureMipBias", "4"},
    {"FFlagRenderParticlesCapNonVisibleEmission", "RenderParticlesCapNonVisibleEmission", "true"},
}

if setfflag then
    for _, item in ipairs(FAST_FLAGS) do
        pcall(setfflag, item[2], item[3])
        pcall(setfflag, item[1], item[3])
    end
end

local function applyEngineCaps()
    local cap = ((os.clock() - bootClock) < 90) and TARGET_FPS_CAP or IDLE_FPS_CAP
    if setfpscap then pcall(setfpscap, cap) end
    pcall(function()
        settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
        settings().Rendering.MeshPartDetailLevel = Enum.MeshPartDetailLevel.Level01
    end)
    pcall(function()
        local ugs = UserSettings():GetService("UserGameSettings")
        ugs.MasterVolume = 0
        ugs.SavedQualityLevel = Enum.SavedQualitySetting.QualityLevel1
    end)
    pcall(function()
        game:GetService("RunService"):Set3dRenderingEnabled(not DISABLE_3D_RENDER)
    end)
    pcall(function()
        local lt = game:GetService("Lighting")
        lt.GlobalShadows = false
        lt.FogEnd = 9e9
        lt.Brightness = 0
        for _, c in ipairs(lt:GetChildren()) do
            if c:IsA("PostEffect") then c.Enabled = false end
        end
    end)
end

applyEngineCaps()

-- ==========================================
-- 2. LOCAL HEARTBEAT BRIDGE & TAB NAME UI
-- ==========================================
task.spawn(function()
    local Players = game:GetService("Players")
    local HttpService = game:GetService("HttpService")
    local RunService = game:GetService("RunService")
    local Stats = game:GetService("Stats")
    local GuiService = game:GetService("GuiService")
    local CoreGui = nil
    pcall(function() CoreGui = game:GetService("CoreGui") end)

    local lp = Players.LocalPlayer
    while not lp do
        Players.PlayerAdded:Wait()
        lp = Players.LocalPlayer
    end

    -- Anti-AFK (chống kick 20 phút)
    pcall(function()
        local vu = game:GetService("VirtualUser")
        if vu then
            lp.Idled:Connect(function()
                pcall(function()
                    vu:CaptureController()
                    vu:ClickButton2(Vector2.zero)
                end)
            end)
        end
    end)

    -- Hiển thị tên tài khoản trên đầu mỗi tab
    pcall(function()
        local parentGui = (gethui and gethui()) or CoreGui
        if parentGui then
            local old = parentGui:FindFirstChild("XuanTamTabLabel")
            if old then old:Destroy() end

            local sg = Instance.new("ScreenGui")
            sg.Name = "XuanTamTabLabel"
            sg.ResetOnSpawn = false
            sg.IgnoreGuiInset = true
            sg.DisplayOrder = 999999
            sg.Parent = parentGui

            local lbl = Instance.new("TextLabel")
            lbl.Name = "AccountName"
            lbl.Size = UDim2.new(0, 190, 0, 20)
            lbl.Position = UDim2.new(0.5, -95, 0, 2)
            lbl.BackgroundColor3 = Color3.fromRGB(16, 20, 28)
            lbl.BackgroundTransparency = 0.2
            lbl.BorderSizePixel = 0
            lbl.Font = Enum.Font.GothamBold
            lbl.TextSize = 11
            lbl.TextColor3 = Color3.fromRGB(110, 240, 170)
            lbl.Text = "XUANTAM | " .. lp.Name
            lbl.Parent = sg

            local corner = Instance.new("UICorner")
            corner.CornerRadius = UDim.new(0, 5)
            corner.Parent = lbl
        end
    end)

    -- Nền tối tiết kiệm GPU khi tắt 3D render
    pcall(function()
        local pg = lp:FindFirstChildOfClass("PlayerGui") or lp:WaitForChild("PlayerGui", 5)
        if pg and DISABLE_3D_RENDER and not pg:FindFirstChild("XuanTamNo3dBackdrop") then
            local sg = Instance.new("ScreenGui")
            sg.Name = "XuanTamNo3dBackdrop"
            sg.DisplayOrder = -2147483648
            sg.IgnoreGuiInset = true
            sg.ResetOnSpawn = false
            local fr = Instance.new("Frame")
            fr.Size = UDim2.fromScale(1, 1)
            fr.BorderSizePixel = 0
            fr.BackgroundColor3 = Color3.fromRGB(10, 12, 16)
            fr.Parent = sg
            sg.Parent = pg
        end
    end)

    -- Tắt bớt hiệu ứng / particle khi spawn mới
    workspace.DescendantAdded:Connect(function(inst)
        pcall(function()
            if inst:IsA("ParticleEmitter") or inst:IsA("Trail") or inst:IsA("Beam") or inst:IsA("Highlight") then
                inst.Enabled = false
            elseif inst:IsA("Decal") or inst:IsA("Texture") then
                inst.Transparency = 1
            elseif inst:IsA("Sound") and inst.Looped then
                inst.Volume = 0
                inst:Stop()
            end
        end)
    end)

    if not writefile then return end

    local uid = tostring(lp.UserId)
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

    local frames = 0
    local winStart = os.clock()
    RunService.Heartbeat:Connect(function()
        frames += 1
    end)

    local function detectDisconnect()
        local codeStr = ""
        local hasPrompt = false
        pcall(function()
            local ec = GuiService:GetErrorCode()
            if ec and ec.Value and ec.Value > 0 then
                codeStr = tostring(ec.Value)
                hasPrompt = true
            end
        end)
        if not hasPrompt and CoreGui then
            pcall(function()
                local rpq = CoreGui:FindFirstChild("RobloxPromptGui")
                local ov = rpq and rpq:FindFirstChild("promptOverlay")
                local ep = ov and ov:FindFirstChild("ErrorPrompt")
                if ep and ep.Visible then
                    hasPrompt = true
                    for _, d in ipairs(ep:GetDescendants()) do
                        if d:IsA("TextLabel") and d.Text ~= "" then
                            local hit = string.match(d.Text, "Error Code:%s*(%d+)") or string.match(d.Text, "%((%d%d%d)%)")
                            if hit then codeStr = hit break end
                        end
                    end
                    if codeStr == "" then codeStr = "PROMPT" end
                end
            end)
        end
        return codeStr, hasPrompt
    end

    local function writeHeartbeat()
        local now = os.clock()
        local dt = math.max(now - winStart, 0.1)
        local fps = math.floor((frames / dt) + 0.5)
        frames = 0
        winStart = now

        local pingMs = nil
        pcall(function()
            local p = lp:GetNetworkPing()
            if type(p) == "number" and p > 0 then
                pingMs = math.floor(p * 1000 + 0.5)
            end
        end)

        local errCode, hasPrompt = detectDisconnect()
        local hb = {
            user_id = uid,
            username = lp.Name,
            place_id = game.PlaceId,
            job_id = game.JobId,
            fps = fps,
            ping_ms = pingMs,
            game_loaded = game:IsLoaded(),
            error_prompt = hasPrompt,
            error_code = errCode,
            ts = os.time(),
        }
        local ok, enc = pcall(HttpService.JSONEncode, HttpService, hb)
        if ok and enc then
            if not pcall(writefile, hbPath, enc) then
                ensureDirs()
                pcall(writefile, hbPath, enc)
            end
        end
    end

    pcall(function()
        GuiService.ErrorMessageChanged:Connect(writeHeartbeat)
    end)

    writeHeartbeat()
    while true do
        task.wait(5.0)
        applyEngineCaps()
        writeHeartbeat()
    end
end)
