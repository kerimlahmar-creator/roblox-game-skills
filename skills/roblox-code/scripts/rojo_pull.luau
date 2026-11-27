--[[
rojo_pull.luau - pull a running `rojo serve` tree into the open Studio place
WITHOUT the Rojo plugin's Connect button. Run it through the Studio MCP's
execute_luau (Edit DataModel). Set PORT first.

WHY (2026-11-25): the Mac's screen was locked, so the Rojo plugin's Connect
button could not be clicked (accessibility is blocked while locked), but the
MCP plugin can still reach http://localhost. This reads Rojo's own read API
(/api/rojo, /api/read/<id>) and rebuilds every Rojo-managed subtree from it.

It is a ONE-WAY, ONE-SHOT pull: disk stays the source of truth, nothing is
hand-edited in Studio. Re-run it after every disk edit (or connect the real
plugin once the screen is available - never both at once, see the
double-connection trap). Each managed top-level child (e.g.
ReplicatedStorage.Shared) is destroyed and rebuilt, so a stale module can
never survive. Service-level properties in the project file are applied.
]]

local PORT = 34872

local HttpService = game:GetService("HttpService")
local base = `http://localhost:{PORT}/api`

local info = HttpService:JSONDecode(HttpService:GetAsync(base .. "/rojo"))
local read = HttpService:JSONDecode(HttpService:GetAsync(`{base}/read/{info.rootInstanceId}`))
local instances = read.instances

local function decode(v)
	if type(v) ~= "table" then
		return v
	end
	local k, inner = next(v)
	if k == "Enum" then
		return inner
	end
	return inner
end

local function applyProps(inst, props)
	for name, value in props or {} do
		local ok, err = pcall(function()
			inst[name] = decode(value)
		end)
		if not ok and name ~= "Source" then
			warn(`[rojo_pull] {inst:GetFullName()}.{name}: {err}`)
		end
	end
end

local created = 0
local function build(id, parent)
	local node = instances[id]
	local inst = Instance.new(node.ClassName)
	inst.Name = node.Name
	applyProps(inst, node.Properties)
	for _, childId in node.Children do
		build(childId, inst)
	end
	inst.Parent = parent
	created += 1
	return inst
end

local root = instances[info.rootInstanceId]
for _, serviceId in root.Children do
	local snode = instances[serviceId]
	local service = game:GetService(snode.ClassName)
	applyProps(service, snode.Properties)
	for _, childId in snode.Children do
		local cnode = instances[childId]
		local existingChild = service:FindFirstChild(cnode.Name)
		-- StarterPlayer has nested service-like containers: recurse one level
		if cnode.ClassName == "StarterPlayerScripts" or cnode.ClassName == "StarterCharacterScripts" then
			local container = service:FindFirstChildOfClass(cnode.ClassName)
			for _, grandId in cnode.Children do
				local gnode = instances[grandId]
				local old = container:FindFirstChild(gnode.Name)
				if old then
					old:Destroy()
				end
				build(grandId, container)
			end
		else
			if existingChild then
				existingChild:Destroy()
			end
			build(childId, service)
		end
	end
end

return `pulled {created} instances from rojo session {info.sessionId}`
