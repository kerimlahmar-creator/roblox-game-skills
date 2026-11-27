#!/usr/bin/env python3
"""Emit ONE Luau snippet that writes chosen src/ files into Studio, for the MCP's execute_luau.

    python3 mcp_push.py --dir <game> src/ServerScriptService/Services/WorldService.luau ... > push.lua

THE DEFECT THIS EXISTS FOR (2026-11-04, Cluck Rancher). Studio's MCP began refusing HttpService
calls to localhost from execute_luau ("domain localhost:34880 is not in the Assistant HTTP
allowlist"), so studio_sync.py's bootstrap (which PULLS src/ over HTTP) stopped working. This
pushes instead: each file's text goes inside a Luau long-bracket string at a level that cannot
collide with its contents; the snippet creates missing Folders/ModuleScripts/Scripts by the same
path rules as studio_sync.py (kind from the suffix: .server.luau Script, .client.luau LocalScript,
.luau ModuleScript) and returns {path = new length} so the write is measured, not assumed.
Keep one push under ~150k characters (split across calls otherwise).
"""
import argparse, os, re, sys

KINDS = [(".server.luau", "Script"), (".client.luau", "LocalScript"), (".luau", "ModuleScript")]


def bracket(text: str) -> str:
    n = 0
    while ("]" + "=" * n + "]") in text:
        n += 1
    eq = "=" * n
    return "[" + eq + "[\n" + text + "]" + eq + "]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=".")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    out = ["local R = {}", "local function put(parts, cls, src)",
           "  local node = game:GetService(parts[1])",
           "  for i = 2, #parts - 1 do local c = node:FindFirstChild(parts[i]) if not c then c = Instance.new('Folder') c.Name = parts[i] c.Parent = node end node = c end",
           "  local s = node:FindFirstChild(parts[#parts])",
           "  if s and s.ClassName ~= cls then s:Destroy() s = nil end",
           "  if not s then s = Instance.new(cls) s.Name = parts[#parts] s.Parent = node end",
           "  s.Source = src R[table.concat(parts, '.')] = #s.Source",
           "end"]
    for f in a.files:
        p = os.path.relpath(os.path.join(a.dir, f) if not os.path.isabs(f) else f, os.path.join(a.dir, "src"))
        cls = name = None
        for suf, c in KINDS:
            if p.endswith(suf):
                cls, name = c, p[: -len(suf)]
                break
        if not cls:
            sys.exit("not a .luau file: " + f)
        parts = name.split(os.sep)
        text = open(os.path.join(a.dir, "src", p), encoding="utf-8").read().replace("\r\n", "\n")
        out.append("put({%s}, '%s', %s)" % (", ".join("'%s'" % x for x in parts), cls, bracket(text)))
    out.append("return R")
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
