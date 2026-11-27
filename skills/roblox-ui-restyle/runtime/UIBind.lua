-- Helpers for binding the generated UI (ui/build, made by ui/gen_specs.py) to live data.
-- Controllers find nodes BY NAME, so the names here must match the spec; ui/gen_specs.py runs
-- verify_labels.py to prove every "<unbound>" label is named by some controller.
local UIBind = {}

-- First descendant with this name (the generated tree nests Face/Shadow wrappers).
function UIBind.find(root: Instance, name: string): any
	return root:FindFirstChild(name, true)
end

function UIBind.need(root: Instance, name: string): any
	local node = root:FindFirstChild(name, true)
	if not node then
		error(("[UI] %s has no %q - rebuild ui/ and re-sync"):format(root:GetFullName(), name))
	end
	return node
end

-- A button's caption lives in its "Label" child (the wrapper's own Text renders behind the face).
function UIBind.setText(button: Instance, text: string)
	local label = button:FindFirstChild("Label")
	if label then
		label.Text = text
	elseif button:IsA("TextLabel") then
		button.Text = text
	end
end

local WHITE = Color3.new(1, 1, 1)
local NAVY = Color3.fromRGB(18, 22, 58)

-- Recolour a generated panel, button or frame. Its colour is carried by a UIGradient over a white
-- background (top-lit, bottom = the base colour), and a panel's shadow is a darker, bluer copy.
-- style "rarity" paints the RA2 rarity-tile look matched in Figma: near-black at the top fading to
-- the colour at the bottom. A face's inner "Lip" (the raise-animals style) follows the colour.
function UIBind.paint(node: Instance, colour: Color3, style: string?)
	local face = node:FindFirstChild("Face") or node
	local gradient = face:FindFirstChildOfClass("UIGradient")
	if gradient then
		gradient.Color = if style == "rarity"
			then ColorSequence.new(colour, colour:Lerp(Color3.new(0, 0, 0), 0.88))
			else ColorSequence.new(colour, colour:Lerp(WHITE, 0.22))
	end
	local lip = face:FindFirstChild("Lip")
	if lip and lip:IsA("Frame") then
		lip.BackgroundColor3 = colour:Lerp(Color3.new(0, 0, 0), 0.38)
	end
	local shadow = node:FindFirstChild("Shadow")
	if shadow then
		shadow.BackgroundColor3 = colour:Lerp(NAVY, 0.45)
	end
end

function UIBind.clock(seconds: number): string
	seconds = math.max(0, math.floor(seconds))
	if seconds >= 3600 then
		return string.format("%dh %02dm", seconds // 3600, seconds % 3600 // 60)
	end
	return string.format("%d:%02d", seconds // 60, seconds % 60)
end

-- A page body's example rows become templates and the body becomes a scrolling list.
-- Returns { fill = function(templateName, items, build), templates = {...} }.
-- container: the frame whose children are the templates (default the page's "Body").
function UIBind.list(page: Instance, templateNames: { string }, container: string?)
	local body = UIBind.need(page, container or "Body")
	local layout = body:FindFirstChildWhichIsA("UIGridStyleLayout")
	local scroll = Instance.new("ScrollingFrame")
	scroll.Name = "List"
	scroll.Size = UDim2.fromScale(1, 1)
	scroll.BackgroundTransparency = 1
	scroll.BorderSizePixel = 0
	scroll.ScrollBarThickness = 8
	scroll.ScrollingDirection = Enum.ScrollingDirection.Y
	scroll.VerticalScrollBarInset = Enum.ScrollBarInset.ScrollBar
	scroll.AutomaticCanvasSize = Enum.AutomaticSize.Y
	scroll.CanvasSize = UDim2.new()
	-- Room for the strokes and the 6px drop shadow, which a scrolling frame would clip.
	local pad = Instance.new("UIPadding")
	pad.PaddingTop = UDim.new(0, 4)
	pad.PaddingBottom = UDim.new(0, 12)
	pad.PaddingLeft = UDim.new(0, 4)
	pad.PaddingRight = UDim.new(0, 4)
	pad.Parent = scroll
	if layout then
		-- The generated layout centres vertically, which in a scrolling list pushes the first rows
		-- above the top edge once the content overflows. Lists start at the top.
		layout.VerticalAlignment = Enum.VerticalAlignment.Top
		layout.Parent = scroll
	end

	local templates = {}
	for _, name in templateNames do
		local first = body:FindFirstChild(name)
		if first then
			templates[name] = first:Clone()
		end
	end
	for _, child in body:GetChildren() do
		if templates[child.Name] then
			child:Destroy()
		elseif child:IsA("GuiObject") then
			child.Parent = scroll -- fixed content such as an "Empty" message
		end
	end
	scroll.Parent = body

	local made = {}
	local self = { scroll = scroll, templates = templates }

	-- Rebuilds the list. entries = { { template = "Row", data = ... }, ... } in display order;
	-- build(clone, data, i) fills one clone.
	function self.fill(entries, build)
		for _, c in made do
			c:Destroy()
		end
		table.clear(made)
		for i, e in entries do
			local c = templates[e.template]:Clone()
			c.LayoutOrder = i + 10
			build(c, e.data, i)
			c.Parent = scroll
			table.insert(made, c)
		end
	end
	return self
end

return UIBind
