"""Find pieces of a model that float free of the rest: a stall's tarp hovering over its
poles, a roof not touching its walls, an eye off the head.

    Blender --background --python floating_parts.py -- --glb a.glb [b.glb ...] [--tol 0.06] [--out report.json]

THE DEFECT THIS EXISTS FOR (2026-10-28, Cluck Rancher). A procedurally authored
EggExchange shipped with its striped tarp not connected to its poles. Every gate
passed - tris, bounds, palette, orientation - because none of them asks whether the
parts of a model TOUCH. A player saw it in one look.

Method: split every mesh object into loose islands and join two islands when their
SURFACES come within --tol (a BVH nearest-point test from every vertex of one to the
other's triangles, both ways). Any group not joined to the largest group is FLOATING,
reported with its gap. The first version joined islands by overlapping bounding
boxes and PASSED the broken EggExchange: the tarp's box overlapped the poles' boxes
while the surfaces were apart. Surface distance is the constraint itself.
"""
import bpy, bmesh, sys, json, argparse
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--glb", nargs="+", required=True)
ap.add_argument("--tol", type=float, default=0.06)
ap.add_argument("--out")
a = ap.parse_args(argv)


def islands(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.verts.ensure_lookup_table()
    seen, out = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, idx = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            idx.append(x.index)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        ids = set(idx)
        remap = {i: k for k, i in enumerate(idx)}
        pts = [bm.verts[i].co.copy() for i in idx]
        tris = [[remap[v.index] for v in f.verts] for f in bm.faces if f.verts[0].index in ids]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        out.append({"obj": obj.name, "lo": lo, "hi": hi, "n": len(pts), "pts": pts,
                    "bvh": BVHTree.FromPolygons(pts, tris) if tris else None})
    bm.free()
    return out


def surface_gap(p, q, cap):
    # smallest vertex-to-surface distance either way, but only if the grown boxes are near
    if gap(p, q).length > cap:
        return gap(p, q).length
    best = 1e9
    for a_, b_ in ((p, q), (q, p)):
        if b_["bvh"] is None:
            continue
        for v in a_["pts"]:
            hit = b_["bvh"].find_nearest(v, best)
            if hit[0] is not None and hit[3] < best:
                best = hit[3]
                if best <= 1e-4:
                    return best
    return best


def gap(p, q):
    d = [max(0.0, max(p["lo"][i] - q["hi"][i], q["lo"][i] - p["hi"][i])) for i in range(3)]
    return Vector(d)


report = {}
for f in a.glb:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f)
    isl = []
    for o in bpy.data.objects:
        if o.type == "MESH":
            isl += islands(o)
    n = len(isl)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            if surface_gap(isl[i], isl[j], a.tol) <= a.tol:
                parent[find(i)] = find(j)
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    main = max(groups.values(), key=lambda g: sum(isl[i]["n"] for i in g))
    floating = []
    for g in groups.values():
        if g is main:
            continue
        best, bv = 1e9, None
        for i in g:
            for j in main:
                d = surface_gap(isl[i], isl[j], 1e9 if len(main) * len(g) < 400 else 2.0)
                if d < best:
                    best, bv = d, gap(isl[i], isl[j])
        lo = Vector((min(isl[i]["lo"][k] for i in g) for k in range(3)))
        hi = Vector((max(isl[i]["hi"][k] for i in g) for k in range(3)))
        floating.append({"objects": sorted({isl[i]["obj"] for i in g}), "islands": len(g),
                         "gap": round(best, 3), "gap_xyz_blender": [round(c, 3) for c in bv],
                         "box_lo": [round(c, 2) for c in lo], "box_hi": [round(c, 2) for c in hi]})
    name = f.rsplit("/", 1)[-1].replace(".glb", "")
    report[name] = {"islands": n, "groups": len(groups), "floating": floating}
    print(("FLOAT " if floating else "OK    ") + name + f"  islands={n}" + "".join(f"\n      gap {x['gap']} {x['objects']} box {x['box_lo']}..{x['box_hi']}" for x in floating))
if a.out:
    json.dump(report, open(a.out, "w"), indent=1)
