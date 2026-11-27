"""Judge an EXTERNALLY generated model (Claude Design, any web generator) for Roblox use.

Written 2026-11-04 for the Football Dynasty voxel test. A generator's preview proves
nothing about what lands in Roblox: format, triangle count, colours and whether the
limbs are separate parts are only visible in the exported file. This prints a
verdict, not an artifact, so no render needs to be read to decide.

Run headless:
    blender -b -P check_external_model.py -- <file.glb|.gltf|.fbx|.obj> [--json out.json]

Checks:
  - format imports at all
  - total triangles (Roblox MeshPart limit 20,000 per mesh; budget 6,000 for a character)
  - per-object triangles, and which R15 part names are present / missing
  - colour source: vertex colours, material base colours, or image textures
  - bounding box (height, feet on Y=0 after Blender's Z-up import)
  - parts that overlap each other heavily (a limb that cannot rotate cleanly)
"""

import json
import sys

import bpy

R15 = [
    "Head", "UpperTorso", "LowerTorso",
    "LeftUpperArm", "LeftLowerArm", "LeftHand",
    "RightUpperArm", "RightLowerArm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot",
    "RightUpperLeg", "RightLowerLeg", "RightFoot",
]
MESH_TRI_LIMIT = 20000
CHARACTER_BUDGET = 6000


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("usage: blender -b -P check_external_model.py -- <model> [--json out]")
    out = argv[argv.index("--json") + 1] if "--json" in argv else None
    return argv[0], out


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    low = path.lower()
    if low.endswith((".glb", ".gltf")):
        bpy.ops.import_scene.gltf(filepath=path)
    elif low.endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=path)
    elif low.endswith(".obj"):
        bpy.ops.wm.obj_import(filepath=path)
    else:
        raise SystemExit(f"unsupported format: {path}")


def tris(obj):
    me = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    obj.to_mesh_clear()
    return n


def world_box(obj):
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if not pts:
        return None
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return lo, hi


def overlap(a, b):
    vol = 1.0
    for i in range(3):
        d = min(a[1][i], b[1][i]) - max(a[0][i], b[0][i])
        if d <= 0:
            return 0.0
        vol *= d
    va = 1.0
    for i in range(3):
        va *= max(a[1][i] - a[0][i], 1e-6)
    return vol / va


def match_r15(name):
    flat = name.replace("_", "").replace(" ", "").replace(".", "").lower()
    for r in R15:
        if r.lower() in flat:
            return r
    return None


def main():
    path, out = args()
    load(path)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    rep = {"file": path, "objects": [], "problems": [], "notes": []}
    if not meshes:
        rep["problems"].append("no mesh objects imported")
    total = 0
    boxes = {}
    colour = set()
    for o in meshes:
        t = tris(o)
        total += t
        r = match_r15(o.name) or match_r15(o.parent.name if o.parent else "")
        b = world_box(o)
        boxes[o.name] = b
        me = o.data
        if me.color_attributes:
            colour.add("vertex colours")
        for m in me.materials:
            if not m:
                continue
            if m.use_nodes:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        colour.add("image texture")
                    if n.type == "BSDF_PRINCIPLED":
                        colour.add("material colour")
        rep["objects"].append({"name": o.name, "tris": t, "r15": r, "materials": len(me.materials)})
        if t > MESH_TRI_LIMIT:
            rep["problems"].append(f"{o.name}: {t} tris > Roblox per-mesh limit {MESH_TRI_LIMIT}")
    rep["total_tris"] = total
    rep["mesh_count"] = len(meshes)
    rep["colour_source"] = sorted(colour) or ["none found"]
    found = {x["r15"] for x in rep["objects"] if x["r15"]}
    rep["r15_found"] = sorted(found)
    rep["r15_missing"] = [r for r in R15 if r not in found]
    allb = [b for b in boxes.values() if b]
    if allb:
        lo = [min(b[0][i] for b in allb) for i in range(3)]
        hi = [max(b[1][i] for b in allb) for i in range(3)]
        rep["size_xyz"] = [round(hi[i] - lo[i], 3) for i in range(3)]
        rep["min_z"] = round(lo[2], 3)
    names = [n for n, b in boxes.items() if b]
    bad = []
    for i, a in enumerate(names):
        for c in names[i + 1:]:
            f = max(overlap(boxes[a], boxes[c]), overlap(boxes[c], boxes[a]))
            if f > 0.5:
                bad.append(f"{a} / {c} ({f:.0%})")
    rep["heavy_overlaps"] = bad
    if total > CHARACTER_BUDGET:
        rep["notes"].append(f"{total} tris is over the {CHARACTER_BUDGET} character budget; decimate or merge cubes")
    if len(found) < len(R15):
        rep["notes"].append(f"{len(found)}/15 R15 parts named; missing parts need splitting by hand")
    if "none found" in rep["colour_source"]:
        rep["problems"].append("no colour data: model would import grey")
    ok = not rep["problems"] and len(found) == 15 and total <= CHARACTER_BUDGET and not bad
    rep["verdict"] = "PASS" if ok else ("LOOK - " + "; ".join(rep["problems"] + rep["notes"] + (["overlapping parts"] if bad else [])))
    print(json.dumps(rep, indent=1))
    if out:
        with open(out, "w") as fh:
            json.dump(rep, fh, indent=1)


main()
