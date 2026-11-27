-- roblox-ui-restyle: read the game's EXISTING UI and the names its scripts depend on.
-- Run with execute_luau on the EDIT datamodel. Read-only: it changes nothing.
-- Returns JSON; save it verbatim as inventory.json and run propose_plan.py on it.
--
--   guis[]      every ScreenGui in StarterGui (and SurfaceGui-free): a pruned tree of the
--               GuiObjects that matter - buttons, labels, images, frames with layouts,
--               scrolling frames - with their position on a 1280x720 screen, text, image,
--               visibility, and the layout kind (list / grid) of their children.
--   names{}     every quoted name the game's Scripts/LocalScripts/ModuleScripts look up
--               (WaitForChild / FindFirstChild / need / find / ["X"] / .X after a gui path).
--               These MUST survive the restyle: they become the instance names in the plan.
--   scripts[]   which scripts mention UI at all, so you know what to read next.
local HttpService = game:GetService("HttpService")
local StarterGui = game:GetService("StarterGui")

local W, H = 1280, 720
local MAX_NODES = 2500
-- A big UI overflows one tool result: set ONLY to a ScreenGui name and run once per gui.
local ONLY: string? = nil
local count = 0

local function udim(u: UDim2, pw, ph)
	return u.X.Scale * pw + u.X.Offset, u.Y.Scale * ph + u.Y.Offset
end

local function node(inst, pw, ph, px, py, depth)
	if count > MAX_NODES or depth > 14 then
		return nil
	end
	if not inst:IsA("GuiObject") and not inst:IsA("LayerCollector") then
		return nil
	end
	count += 1
	local n = { name = inst.Name, class = inst.ClassName }
	local x, y, w, h = 0, 0, pw, ph
	if inst:IsA("GuiObject") then
		w, h = udim(inst.Size, pw, ph)
		local ox, oy = udim(inst.Position, pw, ph)
		x = px + ox - inst.AnchorPoint.X * w
		y = py + oy - inst.AnchorPoint.Y * h
		n.rect = { math.floor(x), math.floor(y), math.floor(w), math.floor(h) }
		if not inst.Visible then
			n.hidden = true
		end
		if inst:IsA("TextLabel") or inst:IsA("TextButton") or inst:IsA("TextBox") then
			n.text = string.sub(inst.Text, 1, 60)
		end
		if inst:IsA("ImageLabel") or inst:IsA("ImageButton") then
			n.image = inst.Image
		end
		if inst:IsA("GuiButton") then
			n.button = true
		end
	else
		n.enabled = inst.Enabled
		n.rect = { 0, 0, W, H }
	end
	for _, c in inst:GetChildren() do
		if c:IsA("UIListLayout") then
			n.layout = c.FillDirection == Enum.FillDirection.Horizontal and "row" or "list"
		elseif c:IsA("UIGridLayout") then
			n.layout = "grid"
		end
	end
	local kids = {}
	for _, c in inst:GetChildren() do
		local k = node(c, w, h, x, y, depth + 1)
		if k then
			table.insert(kids, k)
		end
	end
	if #kids > 0 then
		n.children = kids
	end
	return n
end

local guis = {}
for _, g in StarterGui:GetChildren() do
	if g:IsA("ScreenGui") and (ONLY == nil or g.Name == ONLY) then
		table.insert(guis, node(g, W, H, 0, 0, 0))
	end
end

-- Names the scripts depend on.
local names, scripts = {}, {}
local PATTERNS = {
	'WaitForChild%(%s*"([%w_]+)"', 'FindFirstChild%(%s*"([%w_]+)"', 'FindFirstChild%(%s*"([%w_]+)",%s*true',
	'need%(%s*[%w_%.]+%s*,%s*"([%w_]+)"', 'find%(%s*[%w_%.]+%s*,%s*"([%w_]+)"', '%[%s*"([%w_]+)"%s*%]',
}
local UI_HINT = { "PlayerGui", "ScreenGui", "TextLabel", "TextButton", "Activated", "MouseButton1Click", "StarterGui" }
for _, s in game:GetDescendants() do
	if s:IsA("LuaSourceContainer") and not s:IsDescendantOf(game:GetService("CoreGui")) then
		local ok, src = pcall(function()
			return s.Source
		end)
		if ok and src then
			local ui = false
			for _, h in UI_HINT do
				if string.find(src, h, 1, true) then
					ui = true
					break
				end
			end
			if ui then
				table.insert(scripts, s:GetFullName())
				for _, p in PATTERNS do
					for name in string.gmatch(src, p) do
						names[name] = (names[name] or 0) + 1
					end
				end
			end
		end
	end
end

return HttpService:JSONEncode({ guis = guis, names = names, scripts = scripts, truncated = count > MAX_NODES })
