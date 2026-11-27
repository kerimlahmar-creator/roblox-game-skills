#!/usr/bin/env python3
"""Serve a game's `src/` mirror to Roblox Studio over localhost, with no Rojo.

    python3 studio_sync.py serve  --dir <game> [--port 34880]
    python3 studio_sync.py check  --dir <game>        # gate: Studio == disk, specs green
    python3 studio_sync.py bootstrap                   # print the one-line Luau that syncs

The bootstrap turns HttpService.HttpEnabled on only for the sync and restores
it, so the place never ships with HTTP enabled by accident.

THE DEFECT THIS EXISTS FOR (2026-10-25, Cluck Rancher). The user ruled out
rojo/wally/lune/selene/stylua and asked for code built "directly in Studio" with
a mirror of every script kept in `src/`. Writing each script into Studio through
`execute_luau`/`multi_edit` AND into `src/` by hand is two copies typed twice:
they drift the first time one edit lands and the other does not, and nothing
notices (the same silent-drift failure verify_sync.py was written for under
Rojo). So the mirror is made the source and Studio PULLS it: this server lists
`src/` and serves each file; the Luau sync module (studio_sync.luau, served at
/tool) creates or updates every script and deletes managed scripts that left
the disk, then POSTs back a checksum of every Source it now holds. `check`
compares that report to the disk, so "Studio runs what is on disk" is a
measured fact, not an assumption.

Layout of `src/` mirrors the DataModel: src/<Service>/<Folder>/<Name>.<kind>.luau
where kind is `server` (Script), `client` (LocalScript) or absent (ModuleScript).
`src/StarterPlayer/StarterPlayerScripts/...` works as expected.

Spec results: the in-Studio spec runner POSTs to /report/specs; `check` requires
every spec passing AND at least one recorded failing run per spec file (a spec
never seen red is not known to be a check).
"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
KINDS = {".server.luau": "Script", ".client.luau": "LocalScript", ".luau": "ModuleScript"}


def fnv1a(text: str) -> int:
    """32-bit FNV-1a over UTF-8 bytes; the Luau side computes the same."""
    h = 2166136261
    for b in text.replace("\r\n", "\n").encode("utf-8"):
        h ^= b
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def manifest(src: Path) -> list[dict]:
    out = []
    for f in sorted(src.rglob("*.luau")):
        rel = f.relative_to(src)
        name = rel.name
        for suf, cls in KINDS.items():
            if name.endswith(suf):
                inst = name[: -len(suf)]
                break
        parts = list(rel.parts[:-1]) + [inst]
        text = f.read_text(encoding="utf-8")
        out.append({"path": "/".join(parts), "class": cls, "file": str(rel), "hash": fnv1a(text), "len": len(text)})
    return out


def serve(root: Path, port: int) -> None:
    src, work = root / "src", root / "work"
    work.mkdir(exist_ok=True)

    class H(BaseHTTPRequestHandler):
        def _send(self, code: int, body: str, ctype: str = "text/plain") -> None:
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path == "/manifest":
                return self._send(200, json.dumps(manifest(src)), "application/json")
            if u.path == "/file":
                p = (src / parse_qs(u.query)["p"][0]).resolve()
                if src.resolve() not in p.parents or not p.exists():
                    return self._send(404, "no such file")
                return self._send(200, p.read_text(encoding="utf-8"))
            if u.path == "/tool":
                return self._send(200, (HERE / "studio_sync.luau").read_text(encoding="utf-8"))
            return self._send(404, "unknown")

        def do_POST(self):
            u = urlparse(self.path)
            if not u.path.startswith("/report/"):
                return self._send(404, "unknown")
            name = u.path.rsplit("/", 1)[1]
            if not name.replace("_", "").isalnum():
                return self._send(400, "bad name")
            body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
            json.loads(body)  # must be JSON
            (work / f"studio_{name}.json").write_text(body, encoding="utf-8")
            if name == "specs":
                # A red run is remembered per spec file, so `check` can demand that
                # every spec has been SEEN failing at least once.
                rep = json.loads(body)
                prov_f = work / "studio_specs_proven.json"
                prov = set(json.loads(prov_f.read_text())) if prov_f.exists() else set()
                prov |= {f["file"] for f in rep.get("failures", [])}
                prov_f.write_text(json.dumps(sorted(prov)), encoding="utf-8")
            print(f"report {name}: {len(body)} bytes", flush=True)
            return self._send(200, "ok")

        def log_message(self, *a):
            pass

    print(f"serving {src} on http://localhost:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


def check(root: Path) -> int:
    problems: list[str] = []
    disk = {m["path"]: m for m in manifest(root / "src")}
    if not disk:
        problems.append("src/ has no .luau files")
    rep_f = root / "work" / "studio_sync.json"
    if not rep_f.exists():
        problems.append("no work/studio_sync.json - Studio never reported a sync")
    else:
        rep = json.loads(rep_f.read_text())
        studio = {s["path"]: s for s in rep.get("scripts", [])}
        for p, m in disk.items():
            s = studio.get(p)
            if not s:
                problems.append(f"in src/ but not in Studio: {p}")
            elif s["hash"] != m["hash"] or s["class"] != m["class"]:
                problems.append(f"Studio differs from disk: {p} (studio {s['class']} {s['hash']} len {s.get('len')}, disk {m['class']} {m['hash']} len {m['len']})")
        for p in studio:
            if p not in disk:
                problems.append(f"in Studio but not in src/: {p}")
    spec_f = root / "work" / "studio_specs.json"
    if not spec_f.exists():
        problems.append("no work/studio_specs.json - the in-Studio specs never ran")
    else:
        sp = json.loads(spec_f.read_text())
        if sp.get("total", 0) == 0:
            problems.append("specs report 0 tests")
        if sp.get("failed", 1) != 0:
            problems.append(f"specs failing: {sp.get('failures')}")
        prov_f = root / "work" / "studio_specs_proven.json"
        seen_red = set(json.loads(prov_f.read_text())) if prov_f.exists() else set()
        for f in sp.get("files", []):
            if f not in seen_red:
                problems.append(f"spec {f} was never seen failing (break it once, run, restore)")
    for p in problems:
        print(f"  FAIL  {p}")
    if not problems:
        print(f"  PASS  {len(disk)} scripts identical in Studio and src/; specs green")
    return 1 if problems else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["serve", "check", "bootstrap"])
    ap.add_argument("--dir", default=".")
    ap.add_argument("--port", type=int, default=34880)
    a = ap.parse_args()
    root = Path(a.dir).expanduser().resolve()
    if a.cmd == "serve":
        serve(root, a.port)
        return 0
    if a.cmd == "check":
        return check(root)
    print(
        'local H=game:GetService("HttpService") local was=H.HttpEnabled H.HttpEnabled=true '
        'local m=Instance.new("ModuleScript") '
        f'local ok,r=pcall(function() m.Source=H:GetAsync("http://localhost:{a.port}/tool") return require(m)("http://localhost:{a.port}") end) '
        'H.HttpEnabled=was return ok and r or error(r)'
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
