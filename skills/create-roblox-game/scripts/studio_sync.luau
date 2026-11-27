--!nocheck
-- Studio side of studio_sync.py: pull every script in src/ into the open place,
-- delete mirrored scripts that left the disk, then report a checksum of EVERY
-- script in the game services back to the server (work/studio_sync.json), so
-- `studio_sync.py check` can prove Studio runs exactly what is on disk.
-- Served at /tool; run in EDIT mode through execute_luau (see `bootstrap`).
local HttpService = game:GetService("HttpService")

local ROOTS = { "ServerScriptService", "ReplicatedStorage", "StarterPlayer", "StarterGui", "ServerStorage", "Workspace", "ReplicatedFirst" }

local function fnv1a(text: string): number
	text = text:gsub("\r\n", "\n")
	local h = 2166136261
	for i = 1, #text do
		h = bit32.bxor(h, string.byte(text, i))
		h = (bit32.lshift(h, 24) + h * 403) % 4294967296
	end
	return h
end

local function pathOf(inst: Instance): string
	local parts = {}
	while inst and inst ~= game do
		table.insert(parts, 1, inst.Name)
		inst = inst.Parent
	end
	return table.concat(parts, "/")
end

return function(base: string)
	local manifest = HttpService:JSONDecode(HttpService:GetAsync(base .. "/manifest"))
	local wanted, created, updated, removed = {}, 0, 0, 0
	for _, m in manifest do
		wanted[m.path] = true
		local segs = string.split(m.path, "/")
		local parent: Instance = game:GetService(segs[1])
		for i = 2, #segs - 1 do
			local nxt = parent:FindFirstChild(segs[i])
			if not nxt then
				nxt = Instance.new("Folder")
				nxt.Name = segs[i]
				nxt.Parent = parent
			end
			parent = nxt
		end
		local name = segs[#segs]
		local s = parent:FindFirstChild(name)
		if s and s.ClassName ~= m.class then
			s:Destroy()
			s = nil
		end
		local text = HttpService:GetAsync(base .. "/file?p=" .. HttpService:UrlEncode(m.file))
		if not s then
			s = Instance.new(m.class)
			s.Name = name
			s:SetAttribute("Mirror", true)
			s.Source = text
			s.Parent = parent
			created += 1
		elseif s.Source ~= text then
			s.Source = text
			updated += 1
		end
	end
	local report = {}
	for _, rootName in ROOTS do
		for _, d in game:GetService(rootName):GetDescendants() do
			if d:IsA("LuaSourceContainer") then
				local p = pathOf(d)
				if d:GetAttribute("Mirror") and not wanted[p] then
					d:Destroy()
					removed += 1
				else
					table.insert(report, { path = p, class = d.ClassName, hash = fnv1a(d.Source), len = #d.Source })
				end
			end
		end
	end
	HttpService:PostAsync(base .. "/report/sync", HttpService:JSONEncode({ scripts = report, at = os.time() }))
	return string.format("synced %d scripts: %d created, %d updated, %d removed; reported %d", #manifest, created, updated, removed, #report)
end
