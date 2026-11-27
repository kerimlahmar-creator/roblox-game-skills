--!strict
-- Opens and closes every page, and knows the name of none of them.
--
-- The UI declares its own behaviour through ATTRIBUTES that ui_build.py emits:
--
--   ScreenGui  UIKind      = "hud" | "page"     "page" starts hidden
--   ScreenGui  UIDevice    = "phone" | "pc" | "console"   (absent = every device)
--   ScreenGui  UIPage      = the page's name when it is built once per device
--   Button     OpensPage   = "<page name>"      toggles that page (UIPage or ScreenGui name)
--   Button     ClosesPage  = true               closes the page it lives in
--   Button     HoverScale, HoverRotate, HoverTime, HoverStyle, HoverDarken   hover feedback
--   Button     PressScale, PressTime                                         click pop
--   Button     Shine       = true               idle glare sweep
--   CanvasGroup OpenFade   = true               fades in after the window lands
--   ScreenGui  OpenStyle ("pop" | "slide" | "instant"), OpenFrom, OpenTime,
--              OpenOffset, OpenEasing, OpenFadeDelay, OpenFadeTime,
--              CloseStyle ("pop" | "instant"), CloseTime,
--              BackdropDim, BackdropBlur, BackdropTime,
--              ShineMin, ShineMax, ShineTime, ShineOpacity, ShineWidth
--
-- MOTION IS DATA. The numbers come from the theme's "motion" block. A page or
-- button without these attributes keeps the original default: a small Back pop
-- on open, a quick shrink on close, no hover tint, no shine.
--
-- ONE LAYOUT PER DEVICE. A page may ship as several ScreenGuis (Shop_phone,
-- Shop_pc, Shop_console), each sized for its own screen and input. This script
-- works out which device the player is on, DESTROYS every variant that is not
-- theirs and RENAMES the one that is to its plain page name ("Shop"), so game
-- code keeps doing playerGui:WaitForChild("Shop") and gets the right layout. A UI
-- built without UIDevice behaves exactly as before.
--
-- RESPONSIVENESS. Each CanvasFrame carries RefWidth/RefHeight and a UIScale named
-- "Scale". This script sizes the canvas to exactly RefWidth x RefHeight, centred,
-- and sets the scale to min(viewport / reference) - the viewport minus Roblox's
-- top-bar inset unless the ScreenGui ignores it - capped at 1.25 (1.5 on console,
-- so a TV page fills the screen). verify_ui.py models exactly this. Scaling a
-- full-screen canvas instead would grow it past the screen edges and push the page
-- off centre on any screen that is not 1280x720.
--
-- PREVIEW-ONLY CONTENT. Anything carrying the attribute PreviewOnly (the extra example rows
-- and cards a mockup needs) is destroyed when the screen is adopted.
--
-- OPENING FROM CODE. A BindableEvent named "Open" under this script opens a page by
-- name: PlayerScripts.UIController.Open:Fire("Shop").
--
-- SOUND. If the game has a ModuleScript named "Sfx" in ReplicatedStorage with
-- Sfx.play(role, parent, pitchVary) (the roblox-sfx skill emits one), a press plays
-- role "ui_click" and opening a page plays "ui_open". Without it the UI is silent;
-- a sound can never break a button.
--
-- ONE PAGE AT A TIME. Opening a page closes whatever else is open, because two
-- stacked modal windows over a HUD is how a UI stops being readable.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local player = Players.LocalPlayer
local gui = player:WaitForChild("PlayerGui")

local sfxModule: any = nil
local function playSfx(role: string, vary: number?)
	if sfxModule == nil then
		local m = game:GetService("ReplicatedStorage"):FindFirstChild("Sfx", true)
		local ok, mod = pcall(function()
			return m and m:IsA("ModuleScript") and require(m) or false
		end)
		sfxModule = ok and mod or false
	end
	if sfxModule and role ~= "" then
		pcall(sfxModule.play, role, nil, vary)
	end
end

-- warm the sounds at boot so the first click is not silent
task.spawn(function()
	playSfx("", nil) -- resolves the module only (an unknown role plays nothing)
	if sfxModule and sfxModule.preload then
		pcall(sfxModule.preload)
	end
end)

local OPEN_TIME = 0.16
local CLOSE_TIME = 0.12
local OPEN_FROM = 0.85

-- ------------------------------------------------------------------- device

local function detectDevice(): string
	if GuiService:IsTenFootInterface() then
		return "console"
	end
	if UserInputService.TouchEnabled and not UserInputService.MouseEnabled then
		return "phone"
	end
	return "pc"
end

local DEVICE = detectDevice()
local SCALE_CAP = if DEVICE == "console" then 1.5 else 1.25

local function reducedMotion(): boolean
	local ok, value = pcall(function()
		return (GuiService :: any).ReducedMotionEnabled
	end)
	return ok and value == true
end

local function forThisDevice(screen: ScreenGui): boolean
	local d = screen:GetAttribute("UIDevice")
	return typeof(d) ~= "string" or d == DEVICE
end

local function num(inst: Instance, key: string, default: number): number
	local v = inst:GetAttribute(key)
	return if typeof(v) == "number" then v else default
end

local function easing(name: any, default: Enum.EasingStyle?): Enum.EasingStyle
	local ok, style = pcall(function()
		return (Enum.EasingStyle :: any)[name]
	end)
	return if ok and style then style else (default or Enum.EasingStyle.Quad)
end

-- ------------------------------------------------------------------- scaling

local function scaleScreen(screen: ScreenGui)
	local canvas = screen:FindFirstChild("CanvasFrame")
	local camera = workspace.CurrentCamera
	if not canvas or not canvas:IsA("GuiObject") or not camera then
		return
	end
	local scale = canvas:FindFirstChild("Scale") or screen:FindFirstChildOfClass("UIScale")
	local rw, rh = canvas:GetAttribute("RefWidth"), canvas:GetAttribute("RefHeight")
	if not scale or not scale:IsA("UIScale") or typeof(rw) ~= "number" or typeof(rh) ~= "number" then
		return
	end
	local vp = camera.ViewportSize
	local inset = if screen.IgnoreGuiInset then 0 else GuiService:GetGuiInset().Y
	if scale.Parent == canvas then
		canvas.Size = UDim2.fromOffset(rw, rh)
	end
	scale.Scale = math.min(SCALE_CAP, vp.X / rw, (vp.Y - inset) / rh)
end

local function screens(): { ScreenGui }
	local out = {}
	for _, child in ipairs(gui:GetChildren()) do
		if child:IsA("ScreenGui") and child:GetAttribute("UIKind") ~= nil then
			table.insert(out, child)
		end
	end
	return out
end

-- ------------------------------------------------------------------- backdrop

-- The 3D world dims and blurs behind an open window, the HUD does not: post
-- effects on the CAMERA only touch the world, so the UI stays at full brightness.
local blur: BlurEffect? = nil
local tint: ColorCorrectionEffect? = nil

local function backdrop(page: ScreenGui, on: boolean)
	local dim = num(page, "BackdropDim", 0)
	local size = num(page, "BackdropBlur", 0)
	if dim <= 0 and size <= 0 then
		return
	end
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	if not blur or not blur.Parent then
		local b = Instance.new("BlurEffect")
		b.Name = "UIBackdropBlur"
		b.Size = 0
		b.Parent = camera
		blur = b
	end
	if not tint or not tint.Parent then
		local t = Instance.new("ColorCorrectionEffect")
		t.Name = "UIBackdropTint"
		t.Parent = camera
		tint = t
	end
	local info = TweenInfo.new(num(page, "BackdropTime", 0.2), Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	local level = 1 - dim
	TweenService:Create(blur :: BlurEffect, info, { Size = if on then size else 0 }):Play()
	TweenService:Create(tint :: ColorCorrectionEffect, info, {
		TintColor = if on then Color3.new(level, level, level) else Color3.new(1, 1, 1),
	}):Play()
end

-- ------------------------------------------------------------------- pages

local openPage: ScreenGui? = nil
local homePosition: { [GuiObject]: UDim2 } = {}

local function pages(): { ScreenGui }
	local out = {}
	for _, s in ipairs(screens()) do
		if s:GetAttribute("UIKind") == "page" then
			table.insert(out, s)
		end
	end
	return out
end

-- The window inside a page, which is the thing that moves and scales rather than
-- the ScreenGui, since a ScreenGui has no size of its own.
local function windowOf(page: ScreenGui): GuiObject?
	local canvas = page:FindFirstChild("CanvasFrame")
	if not canvas then
		return nil
	end
	for _, child in ipairs(canvas:GetChildren()) do
		if child:IsA("GuiObject") then
			return child
		end
	end
	return nil
end

local function pageScale(window: GuiObject): UIScale
	local scale = window:FindFirstChild("PageScale")
	if not scale then
		local s = Instance.new("UIScale")
		s.Name = "PageScale"
		s.Parent = window
		scale = s
	end
	return scale :: UIScale
end

local function fadeGroups(window: GuiObject): { CanvasGroup }
	local out = {}
	for _, d in ipairs(window:GetDescendants()) do
		if d:IsA("CanvasGroup") and d:GetAttribute("OpenFade") == true then
			table.insert(out, d)
		end
	end
	return out
end

local function close(page: ScreenGui?)
	if not page or not page.Enabled then
		return
	end
	local window = windowOf(page)
	backdrop(page, false)
	local style = page:GetAttribute("CloseStyle")
	if window and style ~= "instant" and page:GetAttribute("OpenStyle") ~= "instant" and not reducedMotion() then
		local tween = TweenService:Create(
			pageScale(window),
			TweenInfo.new(num(page, "CloseTime", CLOSE_TIME), Enum.EasingStyle.Quad, Enum.EasingDirection.In),
			{ Scale = 0.85 }
		)
		tween.Completed:Connect(function()
			if openPage ~= page then
				page.Enabled = false
			end
		end)
		tween:Play()
	else
		-- Measured: popular games close windows in ONE frame; only the backdrop eases.
		page.Enabled = false
	end
	if openPage == page then
		openPage = nil
	end
end

local function selectFirstButton(window: GuiObject)
	-- A gamepad needs a selected object or it can do nothing in the window.
	if DEVICE ~= "console" and UserInputService:GetLastInputType().Name:sub(1, 7) ~= "Gamepad" then
		return
	end
	for _, d in ipairs(window:GetDescendants()) do
		if d:IsA("GuiButton") and d:GetAttribute("ClosesPage") ~= true and d.Visible then
			GuiService.SelectedObject = d
			return
		end
	end
end

local function open(page: ScreenGui)
	if openPage and openPage ~= page then
		close(openPage)
	end
	local window = windowOf(page)
	openPage = page
	playSfx("ui_open", 0.04)
	scaleScreen(page)
	backdrop(page, true)
	local style = page:GetAttribute("OpenStyle")
	if not window or style == "instant" or reducedMotion() then
		-- Measured: many popular games open menus with no tween at all. Instant reads as responsive, not as unfinished.
		if window then
			pageScale(window).Scale = 1
			for _, g in ipairs(fadeGroups(window)) do
				g.GroupTransparency = 0
			end
		end
		page.Enabled = true
		if window then
			selectFirstButton(window)
		end
		return
	end
	local w = window :: GuiObject
	local time = num(page, "OpenTime", OPEN_TIME)
	local ease = easing(page:GetAttribute("OpenEasing"), Enum.EasingStyle.Back)
	if style == "slide" then
		-- The window rises into place from OpenOffset px below with a small
		-- overshoot, at full size and full opacity; marked groups (the header)
		-- fade in once it has nearly landed.
		local home = homePosition[w] or w.Position
		homePosition[w] = home
		pageScale(w).Scale = 1
		w.Position = home + UDim2.fromOffset(0, num(page, "OpenOffset", 40))
		local groups = fadeGroups(w)
		for _, g in ipairs(groups) do
			g.GroupTransparency = 1
		end
		page.Enabled = true
		TweenService:Create(w, TweenInfo.new(time, ease, Enum.EasingDirection.Out), { Position = home }):Play()
		local fadeInfo = TweenInfo.new(
			num(page, "OpenFadeTime", 0.16),
			Enum.EasingStyle.Quad,
			Enum.EasingDirection.Out,
			0,
			false,
			num(page, "OpenFadeDelay", 0)
		)
		for _, g in ipairs(groups) do
			TweenService:Create(g, fadeInfo, { GroupTransparency = 0 }):Play()
		end
	else
		-- Back easing is the standard Roblox "pop". Small overshoot, not a bounce.
		pageScale(w).Scale = num(page, "OpenFrom", OPEN_FROM)
		page.Enabled = true
		TweenService:Create(pageScale(w), TweenInfo.new(time, ease, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	end
	selectFirstButton(w)
end

local function findPage(name: string): ScreenGui?
	for _, s in ipairs(pages()) do
		if forThisDevice(s) and (s:GetAttribute("UIPage") == name or s.Name == name) then
			return s
		end
	end
	return nil
end

local function toggle(name: string)
	local page = findPage(name)
	if not page then
		-- Loud, because a renamed page failing silently is the exact bug this
		-- attribute-driven design exists to avoid.
		warn(("[UI] no %s page named %q to open"):format(DEVICE, name))
		return
	end
	if page.Enabled and openPage == page then
		close(page)
	else
		open(page)
	end
end

local function pageOf(instance: Instance): ScreenGui?
	local node: Instance? = instance
	while node do
		if node:IsA("ScreenGui") then
			return node
		end
		node = node.Parent
	end
	return nil
end

-- ------------------------------------------------------------------- buttons

-- An overlay the size of the button, rounded like its face. Used for the hover
-- tint (black, over everything so text and icon darken too) and the shine.
local function overlay(button: GuiButton, name: string, z: number): Frame
	-- a button cloned from a wired template (list rows, Index cards) already carries the
	-- layer: replace it, or every clone stacked a second glare and hover shade
	local old = button:FindFirstChild(name)
	if old then
		old:Destroy()
	end
	local f = Instance.new("Frame")
	f.Name = name
	f.Size = UDim2.fromScale(1, 1)
	f.BorderSizePixel = 0
	f.Active = false
	f.ZIndex = button.ZIndex + z
	local face = button:FindFirstChild("Face")
	local corner = (face and face:FindFirstChildOfClass("UICorner")) or button:FindFirstChildOfClass("UICorner")
	if corner then
		corner:Clone().Parent = f
	end
	f.Parent = button
	return f
end

-- The glare: a white band drawn with a UIGradient transparency step on an UNROTATED
-- overlay (a rotated child is not clipped by ClipsDescendants), swept across by tweening
-- the gradient's Offset. One per button, built on first use; returns the sweep function.
local glares: { [GuiButton]: (number?) -> () } = {}
local function glareOf(button: GuiButton): ((number?) -> ())?
	if glares[button] then
		return glares[button]
	end
	local screen = pageOf(button)
	if not screen or reducedMotion() then
		return nil
	end
	local width = num(screen, "ShineWidth", 0.18)
	local opacity = num(screen, "ShineOpacity", 0.55)
	local f = overlay(button, "Shine", 10)
	f.BackgroundColor3 = Color3.new(1, 1, 1)
	f.BackgroundTransparency = 0
	f.ClipsDescendants = true
	local g = Instance.new("UIGradient")
	g.Rotation = 25
	local a, b = 0.5 - width / 2, 0.5 + width / 2
	g.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(a, 1),
		NumberSequenceKeypoint.new(0.5, 1 - opacity),
		NumberSequenceKeypoint.new(b, 1),
		NumberSequenceKeypoint.new(1, 1),
	})
	g.Offset = Vector2.new(-1, 0)
	g.Parent = f
	local base = num(screen, "ShineTime", 0.25)
	local function sweep(time: number?)
		g.Offset = Vector2.new(-1, 0)
		TweenService:Create(g, TweenInfo.new(time or base, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
			{ Offset = Vector2.new(1, 0) }):Play()
	end
	glares[button] = sweep
	return sweep
end

-- Idle glare: each Shine button sweeps on its own random clock, so the HUD twinkles.
local function wireShine(button: GuiButton)
	if button:GetAttribute("Shine") ~= true then
		return
	end
	local sweep = glareOf(button)
	local screen = pageOf(button)
	if not sweep or not screen then
		return
	end
	local lo, hi = num(screen, "ShineMin", 2), num(screen, "ShineMax", 5)
	task.spawn(function()
		local rng = Random.new()
		task.wait(rng:NextNumber(0, hi))
		while button.Parent do
			if screen.Enabled and button.Visible then
				sweep()
			end
			task.wait(rng:NextNumber(lo, hi))
		end
	end)
end

-- Neighbour push (HoverPush): while a button is hovered, the other buttons with the
-- same parent slide a few px away from it. Layouts own each button's Position, so the
-- push moves the buttons' CONTENT (their direct GuiObject children) instead.
local homes: { [GuiObject]: UDim2 } = {}
local pushInfo = TweenInfo.new(0.18, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
local function pushNeighbours(button: GuiButton, amount: number)
	local parent = button.Parent
	if not parent then
		return
	end
	local centre = button.AbsolutePosition + button.AbsoluteSize / 2
	for _, other in ipairs(parent:GetChildren()) do
		if other ~= button and other:IsA("GuiButton") and other.Visible then
			local d = (other.AbsolutePosition + other.AbsoluteSize / 2) - centre
			local dir = if d.Magnitude > 0 then d.Unit else Vector2.zero
			local push = dir * amount
			for _, c in ipairs(other:GetChildren()) do
				if c:IsA("GuiObject") then
					homes[c] = homes[c] or c.Position
					local h = homes[c]
					TweenService:Create(c, pushInfo, { Position = h + UDim2.fromOffset(push.X, push.Y) }):Play()
				end
			end
		end
	end
end

-- Hover and press feedback, read from attributes. Scale lives on a UIScale named
-- MotionScale so it never fights the page's PageScale or a layout's sizing;
-- rotation is the button's own Rotation, restored to whatever it started at.
local function wireMotion(button: GuiButton)
	local hoverScale = button:GetAttribute("HoverScale")
	local pressScale = button:GetAttribute("PressScale")
	local darken = button:GetAttribute("HoverDarken")
	if typeof(hoverScale) ~= "number" and typeof(pressScale) ~= "number" and typeof(darken) ~= "number" then
		return
	end
	local scale = button:FindFirstChild("MotionScale") :: UIScale?
	if not scale then
		local s = Instance.new("UIScale")
		s.Name = "MotionScale"
		s.Parent = button
		scale = s
	end
	local ms = scale :: UIScale
	local baseRotation = button.Rotation
	local hoverRotate = button:GetAttribute("HoverRotate")
	local info = TweenInfo.new(
		num(button, "HoverTime", 0.1),
		easing(button:GetAttribute("HoverStyle")),
		Enum.EasingDirection.Out
	)
	local pressInfo = TweenInfo.new(num(button, "PressTime", 0.07), Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	local shade: Frame? = nil
	if typeof(darken) == "number" and darken > 0 then
		local f = overlay(button, "HoverShade", 20)
		f.BackgroundColor3 = Color3.new(0, 0, 0)
		f.BackgroundTransparency = 1
		shade = f
	end
	local hovered = false

	local baseZ = button.ZIndex
	local function rest()
		button.ZIndex = if hovered then baseZ + 5 else baseZ
		local target = if hovered and typeof(hoverScale) == "number" then hoverScale else 1
		local rot = if hovered and typeof(hoverRotate) == "number" then baseRotation + hoverRotate else baseRotation
		TweenService:Create(ms, info, { Scale = target }):Play()
		TweenService:Create(button, info, { Rotation = rot }):Play()
		if shade then
			local d = darken :: number
			TweenService:Create(shade, info, { BackgroundTransparency = if hovered then 1 - d else 1 }):Play()
		end
	end
	local push = num(button, "HoverPush", 0)
	-- ICON POP: every icon in the button (an ImageLabel carrying IconName) pops up with a
	-- bounce and does a quick wiggle on hover, and settles back when the pointer leaves.
	-- an icon is the ImageLabel or (outlined icons) the CanvasGroup carrying IconName
	local icons: { { img: GuiObject, scale: UIScale } } = {}
	for _, d in ipairs(button:GetDescendants()) do
		if (d:IsA("ImageLabel") or d:IsA("CanvasGroup")) and d:GetAttribute("IconName") ~= nil then
			local sc = d:FindFirstChild("IconScale") or Instance.new("UIScale")
			sc.Name = "IconScale"
			sc.Parent = d
			table.insert(icons, { img = d, scale = sc :: UIScale })
		end
	end
	local popIn = TweenInfo.new(0.22, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
	local settle = TweenInfo.new(0.14, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	local function iconPop(on: boolean)
		for _, it in icons do
			TweenService:Create(it.scale, if on then popIn else settle, { Scale = if on then 1.2 else 1 }):Play()
			if on then
				it.img.Rotation = 0
				local wiggle = TweenService:Create(it.img, TweenInfo.new(0.08, Enum.EasingStyle.Sine,
					Enum.EasingDirection.InOut, 3, true), { Rotation = 10 })
				wiggle.Completed:Connect(function()
					TweenService:Create(it.img, settle, { Rotation = 0 }):Play()
				end)
				wiggle:Play()
			else
				TweenService:Create(it.img, settle, { Rotation = 0 }):Play()
			end
		end
	end
	local function enter()
		hovered = true
		rest()
		iconPop(true)
		if button:GetAttribute("HoverGlare") == true then
			local sweep = glareOf(button)
			if sweep then
				sweep(0.35)
			end
		end
		if push > 0 then
			pushNeighbours(button, push)
		end
	end
	local function leave()
		hovered = false
		rest()
		iconPop(false)
		if push > 0 then
			pushNeighbours(button, 0)
		end
	end
	button.MouseEnter:Connect(enter)
	button.MouseLeave:Connect(leave)
	button.SelectionGained:Connect(enter)
	button.SelectionLost:Connect(leave)
	button.MouseButton1Down:Connect(function()
		playSfx("ui_click", 0.06)
		if typeof(pressScale) == "number" then
			TweenService:Create(ms, pressInfo, { Scale = pressScale }):Play()
		end
		-- Measured: a darkening hover CLEARS on press, it does not deepen.
		if shade then
			TweenService:Create(shade, pressInfo, { BackgroundTransparency = 1 }):Play()
		end
	end)
	button.MouseButton1Up:Connect(function()
		if typeof(pressScale) == "number" then
			rest()
		end
	end)
end

-- The idle glare: a white band, drawn with a UIGradient transparency step on an
-- UNROTATED overlay (a rotated child is not clipped by ClipsDescendants), swept
-- across by tweening the gradient's Offset. Each button runs its own loop with a
-- random gap, so the HUD twinkles instead of pulsing in lockstep.
local function wire(button: GuiButton)
	wireMotion(button)
	wireShine(button)
	local opens = button:GetAttribute("OpensPage")
	if typeof(opens) == "string" then
		button.Activated:Connect(function()
			toggle(opens)
		end)
	end
	if button:GetAttribute("ClosesPage") == true then
		button.Activated:Connect(function()
			close(pageOf(button))
		end)
	end
end

-- ------------------------------------------------------------------- boot

-- SHADOW TEXT (theme textShadow): a label is a black shadow copy with its coloured text
-- in a "Face" child. Game code writes .Text / .TextColor3 / .TextTransparency on the named
-- label; mirror them onto the face and keep the shadow itself black.
local SHADOW = Color3.new(0, 0, 0)
local function wireShadow(label: TextLabel)
	if label:GetAttribute("ShadowText") ~= true then
		return
	end
	local face = label:FindFirstChild("Face")
	if not face or not face:IsA("TextLabel") then
		return
	end
	local busy = false
	local function sync()
		if busy then
			return
		end
		busy = true
		face.Text = label.Text
		face.TextTransparency = label.TextTransparency
		if label.TextColor3 ~= SHADOW then
			face.TextColor3 = label.TextColor3
			label.TextColor3 = SHADOW
		end
		busy = false
	end
	label:GetPropertyChangedSignal("Text"):Connect(sync)
	label:GetPropertyChangedSignal("TextColor3"):Connect(sync)
	label:GetPropertyChangedSignal("TextTransparency"):Connect(sync)
	sync()
end

local function adopt(screen: ScreenGui)
	if screen:GetAttribute("UIKind") == nil then
		return
	end
	if not forThisDevice(screen) then
		-- Another device's layout: never shown, never wired, and gone, so a lookup
		-- by name can only ever find the player's own variant.
		screen:Destroy()
		return
	end
	local plain = screen:GetAttribute("UIPage")
	if typeof(plain) == "string" and screen:GetAttribute("UIDevice") ~= nil then
		screen.Name = plain
	end
	if screen:GetAttribute("UIKind") == "page" then
		screen.Enabled = false
	end
	scaleScreen(screen)
	-- Example rows/cards that only exist so the mockup shows a filled page (PreviewOnly):
	-- the game clones its ONE template, so the extra copies go before anything sees them.
	for _, d in ipairs(screen:GetDescendants()) do
		if d:GetAttribute("PreviewOnly") then
			d:Destroy()
		end
	end
	for _, d in ipairs(screen:GetDescendants()) do
		if d:IsA("GuiButton") then
			wire(d)
		elseif d:IsA("TextLabel") then
			wireShadow(d)
		end
	end
	screen.DescendantAdded:Connect(function(d)
		if d:IsA("GuiButton") then
			wire(d)
		elseif d:IsA("TextLabel") then
			task.defer(wireShadow, d) -- clones arrive before their Face child
		end
	end)
end

for _, s in ipairs(screens()) do
	adopt(s)
end
gui.ChildAdded:Connect(function(child)
	if child:IsA("ScreenGui") then
		RunService.Heartbeat:Wait() -- attributes arrive with the instance; let its children land
		adopt(child)
	end
end)

local function rescaleAll()
	for _, s in ipairs(screens()) do
		if forThisDevice(s) then
			scaleScreen(s)
		end
	end
end
local camera = workspace.CurrentCamera
if camera then
	camera:GetPropertyChangedSignal("ViewportSize"):Connect(rescaleAll)
end

local openEvent = Instance.new("BindableEvent")
openEvent.Name = "Open"
openEvent.Event:Connect(function(name: string)
	local page = findPage(name)
	if page and not (page.Enabled and openPage == page) then
		open(page)
	end
end)
openEvent.Parent = script

-- Escape (keyboard) and B (gamepad) close the top page. UserInputService, not
-- ContextActionService, so the default Roblox menu still opens when nothing of
-- ours is up.
UserInputService.InputBegan:Connect(function(input, processed)
	if processed or not openPage then
		return
	end
	if input.KeyCode == Enum.KeyCode.Escape or input.KeyCode == Enum.KeyCode.ButtonB then
		close(openPage)
	end
end)

print(("[UI] ready: %s, %d pages"):format(DEVICE, #pages()))
