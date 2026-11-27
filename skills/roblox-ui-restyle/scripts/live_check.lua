-- roblox-ui-restyle: the in-game checks. Run with execute_luau on the CLIENT datamodel during a
-- play test, AFTER the restyled UI is installed. Opens every page in turn (through the
-- UIController "Open" BindableEvent), checks it, closes it, and returns a report.
--
-- What it checks (each one was a real defect a user had to point out):
--   overlap   no visible text sits on another text or on an icon / 3D view (glyph boxes, not frames)
--   tabs      a window covers the HUD's top tab row COMPLETELY or not at all - never half
--   badge     a notification badge is ONE circle (no shadow circle peeking out under it)
--   layers    no button carries two glare / hover-shade layers (cloned list rows did)
--   icons     no icon is still a pending placeholder (an id the style never uploaded)
--
-- Edit TABS_NAME if the game's top tab row is named differently.
local TABS_NAME = "Tabs"

local player = game:GetService("Players").LocalPlayer
local pg = player:WaitForChild("PlayerGui")
local controller = player.PlayerScripts:FindFirstChild("UIController")
local open = controller and controller:FindFirstChild("Open")

local function shown(g)
	local p = g
	while p and not p:IsA("LayerCollector") do
		if p:IsA("GuiObject") and not p.Visible then
			return false
		end
		p = p.Parent
	end
	return p and p.Enabled
end

local function textRect(t)
	local b, ap, as = t.TextBounds, t.AbsolutePosition, t.AbsoluteSize
	local x = ap.X + (t.TextXAlignment == Enum.TextXAlignment.Left and 0
		or t.TextXAlignment == Enum.TextXAlignment.Right and as.X - b.X or (as.X - b.X) / 2)
	return x, ap.Y + (as.Y - b.Y) / 2, b.X, b.Y
end

local function items(root)
	local out = {}
	for _, g in root:GetDescendants() do
		if g:IsA("GuiObject") and shown(g) then
			if (g:IsA("TextLabel") or g:IsA("TextButton") or g:IsA("TextBox")) and g.Text ~= "" and g.TextTransparency < 1
				and not (g.Name == "Face" and g.Parent:IsA("TextLabel")) then
				local x, y, w, h = textRect(g)
				table.insert(out, { g, x, y, w, h })
			elseif g:GetAttribute("IconName") or g:IsA("ViewportFrame") then
				local img = g:IsA("CanvasGroup") and g:FindFirstChild("Image") or g
				table.insert(out, { g, img.AbsolutePosition.X, img.AbsolutePosition.Y, img.AbsoluteSize.X, img.AbsoluteSize.Y })
			end
		end
	end
	return out
end

local function overlaps(root, report, where)
	local list = items(root)
	local n = 0
	for i = 1, #list do
		for j = i + 1, #list do
			local a, b = list[i], list[j]
			if not a[1]:IsDescendantOf(b[1]) and not b[1]:IsDescendantOf(a[1]) then
				local ix = math.min(a[2] + a[4], b[2] + b[4]) - math.max(a[2], b[2])
				local iy = math.min(a[3] + a[5], b[3] + b[5]) - math.max(a[3], b[3])
				if ix > 1 and iy > 1 then
					n += 1
					if n <= 5 then
						table.insert(report, string.format("  [overlap] %s: %s x %s (%dx%d)", where, a[1].Name, b[1].Name, ix, iy))
					end
				end
			end
		end
	end
	return n
end

local function layers(root, report, where)
	local bad = 0
	for _, b in root:GetDescendants() do
		if b:IsA("GuiButton") then
			local shine, shade = 0, 0
			for _, c in b:GetChildren() do
				if c.Name == "Shine" then shine += 1 end
				if c.Name == "HoverShade" then shade += 1 end
			end
			if shine > 1 or shade > 1 then
				bad += 1
				if bad <= 3 then
					table.insert(report, "  [layers] " .. where .. ": " .. b:GetFullName():gsub("^.-PlayerGui%.", "") .. " has " .. shine .. " Shine / " .. shade .. " HoverShade")
				end
			end
		end
	end
	return bad
end

local report, fails = {}, 0
local hud
for _, g in pg:GetChildren() do
	if g:IsA("ScreenGui") and g.Enabled and g:GetAttribute("UIKind") == "hud" then
		hud = g
		break
	end
end
local tabs = hud and hud:FindFirstChild(TABS_NAME, true)

-- HUD on its own
fails += overlaps(pg, report, "HUD")

-- badges: one circle
for _, b in pg:GetDescendants() do
	if b.Name == "Badge" and b:FindFirstChild("Shadow") then
		fails += 1
		table.insert(report, "  [badge] " .. b:GetFullName():gsub("^.-PlayerGui%.", "") .. " has a Shadow circle (spec it with depth 0)")
	end
	if b:GetAttribute("PendingIcon") and b:GetAttribute("PendingIcon") ~= "" then
		fails += 1
		table.insert(report, "  [icons] " .. b.Name .. " still pending: '" .. tostring(b:GetAttribute("PendingIcon")) .. "' has no asset id")
	end
end

local pages = {}
for _, g in pg:GetChildren() do
	if g:IsA("ScreenGui") and g:GetAttribute("UIKind") == "page" and g:FindFirstChild("Window", true) then
		table.insert(pages, g)
	end
end
for _, g in pages do
	if open then
		open:Fire(g.Name)
	else
		g.Enabled = true
	end
	task.wait(0.8)
	local n = overlaps(g, report, g.Name) + layers(g, report, g.Name)
	if tabs and tabs:IsA("GuiObject") and tabs.Visible then
		local header = g:FindFirstChild("Header", true)
		local window = g:FindFirstChild("Window", true)
		local top = (header or window).AbsolutePosition.Y
		local tTop, tBot = tabs.AbsolutePosition.Y, tabs.AbsolutePosition.Y + tabs.AbsoluteSize.Y
		-- covers completely (header above the tab row's outline) or clears it completely
		local covers = top <= tTop - 4
		local clears = top >= tBot + 4
		if not covers and not clears then
			n += 1
			table.insert(report, string.format("  [tabs] %s: header top %d half-covers the tab row (%d..%d)", g.Name, top, tTop, tBot))
		end
	end
	fails += n
	table.insert(report, string.format("%s: %s", g.Name, n == 0 and "ok" or (n .. " problem(s)")))
	if open then
		open:Fire(g.Name)
	else
		g.Enabled = false
	end
	task.wait(0.3)
end
table.insert(report, 1, string.format("live_check: %d page(s), %s", #pages, fails == 0 and "PASS" or (fails .. " FAIL")))
return table.concat(report, "\n")
