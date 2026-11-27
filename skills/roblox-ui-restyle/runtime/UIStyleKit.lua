--!strict
-- Runtime helpers for a UI restyled by the roblox-ui-restyle skill. Put this ModuleScript in
-- ReplicatedStorage (next to UIBind, Icons, Sfx and SoundBank) and require it from the game's
-- own UI scripts. None of it knows what any button is FOR.
--
--   UIStyleKit.setIcon(node, "pets")         swap an item slot's / tile's icon by name (Icons)
--   UIStyleKit.viewModel(frame, model, sil)  show a 3D model in a slot / card (sil = black silhouette)
--   UIStyleKit.input(panel, opts)            turn a generated input panel into a real TextBox
--   UIStyleKit.search(page, onChange)        wire a generated header "Search" box
--   UIStyleKit.tabs(buttons, current)        paint category tabs: the active one green, others grey
--   UIStyleKit.rarity(card, colour | "rainbow")  the rarity-tile look: dark top into the colour
--   UIStyleKit.sound(role)                   play a UI sound by role (Sfx / SoundBank), never errors
local UIStyleKit = {}

local FONT = Font.new("rbxasset://fonts/families/GothamSSm.json", Enum.FontWeight.Heavy)
local GREEN = Color3.fromRGB(110, 220, 60)
local GREY = Color3.fromRGB(120, 120, 128)
local RAINBOW = ColorSequence.new({
	ColorSequenceKeypoint.new(0, Color3.fromHex("4497EE")),
	ColorSequenceKeypoint.new(0.33, Color3.fromHex("1537F5")),
	ColorSequenceKeypoint.new(0.66, Color3.fromHex("8523F5")),
	ColorSequenceKeypoint.new(1, Color3.fromHex("E030D6")),
})

local function sibling(name: string): any
	local m = script.Parent:FindFirstChild(name)
	if not m then
		return nil
	end
	local ok, mod = pcall(require, m)
	return ok and mod or nil
end

-- An icon by name. Generated icons are an ImageLabel, or a CanvasGroup (the black outline is
-- 8-16 tinted copies + the image): every ImageLabel inside draws the same picture.
function UIStyleKit.setIcon(node: Instance?, name: string)
	local Icons = sibling("Icons")
	local id = Icons and Icons[name]
	if not node or not id then
		return
	end
	local image = "rbxassetid://" .. tostring(id)
	if node:IsA("ImageLabel") then
		node.Image = image
	end
	for _, d in node:GetDescendants() do
		if d:IsA("ImageLabel") then
			d.Image = image
		end
	end
	if node:IsA("GuiObject") then
		node.Visible = true
	end
end

-- A 3D model in a frame, three-quarter view, framed on what is VISIBLE (an invisible root or
-- hitbox part made the bounding box huge and the model a dot). silhouette = solid black shape.
function UIStyleKit.viewModel(frame: GuiObject, model: Model, silhouette: boolean?): ViewportFrame
	local old = frame:FindFirstChild("View")
	if old then
		old:Destroy()
	end
	local vp = Instance.new("ViewportFrame")
	vp.Name = "View"
	vp.Size = UDim2.new(1, -6, 1, -6)
	vp.Position = UDim2.fromScale(0.5, 0.5)
	vp.AnchorPoint = Vector2.new(0.5, 0.5)
	vp.BackgroundTransparency = 1
	vp.ZIndex = frame.ZIndex + 1
	vp.Ambient = Color3.fromRGB(200, 200, 200)
	vp.LightColor = Color3.fromRGB(255, 255, 255)
	vp.LightDirection = Vector3.new(-1, -2, -1)
	if silhouette then
		vp.ImageColor3 = Color3.new(0, 0, 0)
		vp.ImageTransparency = 0.1
	end
	model.Parent = vp
	local lo: Vector3?, hi: Vector3?
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") and p.Transparency < 0.95 then
			local c, s = p.CFrame, p.Size / 2
			for _, dx in { -1, 1 } do
				for _, dy in { -1, 1 } do
					for _, dz in { -1, 1 } do
						local w = c:PointToWorldSpace(Vector3.new(s.X * dx, s.Y * dy, s.Z * dz))
						lo = if lo then lo:Min(w) else w
						hi = if hi then hi:Max(w) else w
					end
				end
			end
		end
	end
	local cf, size = model:GetBoundingBox()
	if lo and hi then
		cf = CFrame.new((lo + hi) / 2) * (cf - cf.Position)
		size = hi - lo
	end
	local cam = Instance.new("Camera")
	cam.FieldOfView = 30
	-- the box diagonal overstates a creature's outline; 0.8 fills the slot like RA2's art
	local dist = (size.Magnitude / 2) / math.tan(math.rad(cam.FieldOfView / 2)) * 0.8
	local dir = (cf.LookVector * 0.8 + cf.RightVector * 0.6 + Vector3.new(0, 0.45, 0)).Unit
	cam.CFrame = CFrame.lookAt(cf.Position + dir * dist, cf.Position)
	cam.Parent = vp
	vp.CurrentCamera = cam
	vp.Parent = frame
	local icon = frame:FindFirstChild("Icon")
	if icon and icon:IsA("GuiObject") then
		icon.Visible = false
	end
	return vp
end

-- A generated input panel (plan row "input": {name, hint}) -> a real TextBox laid over it.
-- The "<name>Hint" label stays as the placeholder and hides while there is text.
function UIStyleKit.input(panel: GuiObject, opts: { onChanged: ((string) -> ())?, onSubmit: ((string) -> ())?, maxSize: number? }?): TextBox
	local o = opts or {}
	local hint = panel:FindFirstChild(panel.Name .. "Hint", true) or panel:FindFirstChild("SearchHint", true)
	local box = Instance.new("TextBox")
	box.Name = panel.Name .. "Box"
	box.Size = UDim2.new(1, -12, 1, -6)
	box.Position = UDim2.fromScale(0.5, 0.5)
	box.AnchorPoint = Vector2.new(0.5, 0.5)
	box.BackgroundTransparency = 1
	box.FontFace = FONT
	box.TextScaled = true
	box.TextXAlignment = if hint and hint:IsA("TextLabel") then hint.TextXAlignment else Enum.TextXAlignment.Center
	box.TextColor3 = Color3.new(1, 1, 1)
	box.PlaceholderText = ""
	box.Text = ""
	box.ClearTextOnFocus = false
	box.ZIndex = (if hint and hint:IsA("GuiObject") then hint.ZIndex else panel.ZIndex) + 2
	local cap = Instance.new("UITextSizeConstraint")
	cap.MaxTextSize = o.maxSize or 22
	cap.Parent = box
	box.Parent = panel:FindFirstChild("Face") or panel
	box:GetPropertyChangedSignal("Text"):Connect(function()
		if hint and hint:IsA("GuiObject") then
			hint.Visible = box.Text == ""
		end
		if o.onChanged then
			o.onChanged(box.Text)
		end
	end)
	box.FocusLost:Connect(function(enter)
		if enter and o.onSubmit then
			o.onSubmit(box.Text)
		end
	end)
	return box
end

-- The header search box of a grid page (plan grid "search": true).
function UIStyleKit.search(page: Instance, onChange: (string) -> ()): TextBox?
	local panel = page:FindFirstChild("Search", true)
	if not panel then
		return nil
	end
	return UIStyleKit.input(panel :: GuiObject, {
		onChanged = function(text)
			onChange(string.lower(text))
		end,
	})
end

-- Recolour a generated surface the way UIBind.paint does (gradient over a white face).
local function paint(node: Instance, top: Color3, bottom: Color3)
	local face = node:FindFirstChild("Face") or node
	local g = face:FindFirstChildOfClass("UIGradient")
	if g then
		g.Color = ColorSequence.new(top, bottom)
	end
	local lip = face:FindFirstChild("Lip")
	if lip and lip:IsA("Frame") then
		lip.BackgroundColor3 = bottom:Lerp(Color3.new(0, 0, 0), 0.38)
	end
end

-- Category tabs: buttons = { name = button }, current = the active name.
function UIStyleKit.tabs(buttons: { [string]: GuiObject }, current: string)
	for name, b in buttons do
		local c = if name == current then GREEN else GREY
		paint(b, c, c:Lerp(Color3.new(1, 1, 1), 0.22))
	end
end

-- The rarity-tile look (RA2): near-black at the top into the colour at the bottom. The
-- generated gradient's first keypoint is the BOTTOM (Rotation -90). "rainbow" = top tier.
function UIStyleKit.rarity(card: Instance, colour: Color3 | string)
	local face = card:FindFirstChild("Face") or card
	local g = face:FindFirstChildOfClass("UIGradient")
	if not g then
		return
	end
	if colour == "rainbow" then
		g.Color = RAINBOW
		g.Rotation = 0
		return
	end
	local c = colour :: Color3
	g.Color = ColorSequence.new(c, c:Lerp(Color3.new(0, 0, 0), 0.88))
	local lip = face:FindFirstChild("Lip")
	if lip and lip:IsA("Frame") then
		lip.BackgroundColor3 = c:Lerp(Color3.new(0, 0, 0), 0.38)
	end
end

-- Show a page's empty state (plan "empty") when a list has nothing in it.
function UIStyleKit.empty(page: Instance, isEmpty: boolean, frameName: string?)
	local f = page:FindFirstChild(frameName or "EmptyState", true)
	if f and f:IsA("GuiObject") then
		f.Visible = isEmpty
	end
end

function UIStyleKit.sound(role: string, vary: number?)
	local Sfx = sibling("Sfx")
	if Sfx then
		pcall(Sfx.play, role, nil, vary)
	end
end

return UIStyleKit
