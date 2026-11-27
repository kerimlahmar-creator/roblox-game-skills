"""Verify heightfield_to_mesh.py output by RE-IMPORTING the exported GLBs (Blender, headless).

It exists because the land mesh replaces voxel terrain the map's reachability proofs were run
on: a mesh that is "close" is not good enough if a walkable cell moved. Every number here is
measured from the files on disk, never from the builder's memory.

  1. ray-samples the re-imported tiles (each placed at its manifest centre_roblox) straight
     down on 2,000+ points per set and compares with the heightfield:
       A  walkable cell centres                       (the contract, must be <= --tol)
       B  random points inside all-walkable quads     (bilinear reference, must be <= --tol)
       C  random points in any walkable cell footprint (informational: edges touch cliffs)
  2. welds the combined land and counts boundary edges by class (skirt bottom, cave mouth,
     anything else = HOLE) and non-manifold edges (> 2 faces)
  3. tris per tile from the imported meshes; tile origin == bbox centre check
  4. samples the atlas embedded in the combined GLB and lists which palette colours are
     present at the exact hex (the linear/sRGB trap ships a half-bright atlas silently)
  5. --render: eye-level views per biome + overview + inside each cave (EEVEE)

python3 verify_land_mesh.py --manifest work/meshes/LAND/manifest.json [--render]
"""
import argparse
import json
import math
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import bpy
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

if not IN_BLENDER and __name__ == "__main__":
    bl = os.environ.get("BLENDER") or "/Applications/Blender.app/Contents/MacOS/Blender"
    sys.exit(subprocess.call([bl, "--background", "--factory-startup", "--python",
                              os.path.abspath(__file__), "--"] + sys.argv[1:]))

import numpy as np  # noqa: E402
import land_io  # noqa: E402


def glb_image(path):
    data = open(path, "rb").read()
    assert data[:4] == b"glTF"
    off, js, binc = 12, None, None
    while off < len(data):
        ln, typ = struct.unpack("<II", data[off:off + 8])
        chunk = data[off + 8:off + 8 + ln]
        if typ == 0x4E4F534A:
            js = json.loads(chunk)
        elif typ == 0x004E4942:
            binc = chunk
        off += 8 + ln
    imgs = js.get("images", [])
    if not imgs:
        return None, js
    bv = js["bufferViews"][imgs[0]["bufferView"]]
    return binc[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]], js


def glb_paint_stats(path):
    """Inspect COLOR_0 in the exported glTF, not the Blender source material.

    2026-11-03: an unrecognised MixRGB graph silently emitted white COLOR_0
    and the real paint as COLOR_1; Roblox displayed an almost white landscape.
    """
    data = open(path, "rb").read()
    n, typ = struct.unpack("<II", data[12:20])
    js = json.loads(data[20:20+n])
    bin_start = 28+n
    missing, extra, count = [], [], 0
    lo, hi = np.ones(3), np.zeros(3)
    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "COLOR_0" not in attrs:
                missing.append(mesh.get("name", "unnamed"))
                continue
            extra.extend(k for k in attrs if k.startswith("COLOR_") and k != "COLOR_0")
            a = js["accessors"][attrs["COLOR_0"]]
            v = js["bufferViews"][a["bufferView"]]
            dtype = {5121:np.uint8,5123:np.uint16,5126:np.float32}[a["componentType"]]
            width = {"VEC3":3,"VEC4":4}[a["type"]]
            size = np.dtype(dtype).itemsize
            stride = v.get("byteStride", size*width)
            arr = np.ndarray((a["count"],width),dtype=dtype,buffer=data,
                             offset=bin_start+v.get("byteOffset",0)+a.get("byteOffset",0),
                             strides=(stride,size)).astype(float)[:,:3]
            if a.get("normalized"):
                arr /= np.iinfo(dtype).max
            lo = np.minimum(lo,arr.min(0)); hi = np.maximum(hi,arr.max(0)); count += len(arr)
    return {"missing_COLOR_0":missing,"extra_color_channels":sorted(set(extra)),
            "vertices":count,"min_linear_rgb":lo.round(5).tolist(),"max_linear_rgb":hi.round(5).tolist(),
            "PASS":bool(count and not missing and not extra and (hi-lo).max()>.05
                        and lo.min()>=0 and hi.max()<=1.0001)}


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before and o.type == "MESH"]


def world_tris(objs):
    Vs, Fs, base = [], [], 0
    for o in objs:
        me = o.data
        V = np.zeros(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3).astype(np.float64)
        M = np.array(o.matrix_world)
        V = V @ M[:3, :3].T + M[:3, 3]
        me.calc_loop_triangles()
        F = np.zeros(len(me.loop_triangles) * 3, np.int64)
        me.loop_triangles.foreach_get("vertices", F)
        Vs.append(V)
        Fs.append(F.reshape(-1, 3) + base)
        base += len(V)
    V = np.concatenate(Vs) if Vs else np.zeros((0, 3))
    F = np.concatenate(Fs) if Fs else np.zeros((0, 3), np.int64)
    return np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1), F   # Roblox axes


def stats(err):
    a = np.abs(err)
    return {"n": int(len(a)), "max": round(float(a.max()), 4), "mean": round(float(a.mean()), 4),
            "p99": round(float(np.percentile(a, 99)), 4), "over_0.3": int((a > 0.3).sum())}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--combined", default=None)
    ap.add_argument("--samples", type=int, default=3000)
    ap.add_argument("--tol", type=float, default=0.3)
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--res", type=int, default=1100)
    args = ap.parse_args(argv)
    man = json.load(open(args.manifest))
    out_dir = os.path.dirname(os.path.abspath(args.manifest))
    hf = man["heightfield"]
    rec = land_io.load(hf["dir"], islands_path=hf.get("islands"), lift=hf["lift"],
                       surface_offset=hf["surface_offset"], fmt=hf["format"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    rep = {"heightfield": hf["dir"], "format": hf["format"], "tiles": {}, "checks": {}}
    land_objs, cave_objs, origin_bad = [], [], []
    for t in man["tiles"]:
        p = t["path"] if os.path.isabs(t["path"]) else os.path.join(os.getcwd(), t["path"])
        obs = import_glb(p)
        tris = 0
        bbs = []
        for o in obs:
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
            bb = np.array([list(v) for v in o.bound_box])
            c = (bb.min(0) + bb.max(0)) / 2
            bbs.append(bb)
            if np.abs(c).max() > 0.01:
                origin_bad.append((t["name"], c.round(3).tolist()))
            cr = t["centre_roblox"]
            o.location = (cr[0], -cr[2], cr[1])
        bpy.context.view_layer.update()
        bb = np.concatenate(bbs)
        size = bb.max(0) - bb.min(0)
        meas = [round(float(size[0]), 3), round(float(size[2]), 3), round(float(size[1]), 3)]  # Roblox x,y,z
        rep["tiles"][t["name"]] = {"tris_imported": tris, "tris_manifest": t["tris"], "bounds_studs": meas,
                                   "size_delta": round(float(np.abs(np.array(meas) - np.array(t["size_roblox"])).max()), 4)}
        (land_objs if t["kind"] == "land" else cave_objs).extend(obs)
    V, F = world_tris(land_objs)
    print("[import] land %d tris from %d objects, caves %d objects" % (len(F), len(land_objs), len(cave_objs)))
    # also check manifest size against measured bbox per object
    bvh = BVHTree.FromPolygons([Vector((v[0], -v[2], v[1])) for v in V], F.tolist())

    def ray_y(x, z):
        out = np.full(len(x), np.nan)
        for i in range(len(x)):
            hit = bvh.ray_cast(Vector((x[i], -z[i], 3000.0)), Vector((0, 0, -1)))
            if hit[0] is not None:
                out[i] = hit[0].z
        return out
    # A roof heightfield cannot prove the tunnel below it. Reimported inner
    # shells and explicit floor strips are sampled from inside the actual cave.
    cave_contracts = [v for v in rec["volumes"] if v.get("floor_path")]
    cave_pass = True
    if cave_contracts:
        CV, CF = world_tris(cave_objs)
        cbvh = BVHTree.FromPolygons([Vector((v[0],-v[2],v[1])) for v in CV],CF.tolist())
        def cast_world(point, direction, distance=3000):
            q=Vector((point[0],-point[2],point[1]))
            d=Vector((direction[0],-direction[2],direction[1]))
            hits=[tree.ray_cast(q,d,distance) for tree in (bvh,cbvh)]
            return min((hit[3] for hit in hits if hit[0] is not None),default=None)
        errors, misses, head_bad, width_bad, ceilings, n = [],[],[],[],[],0
        for v in cave_contracts:
            pts=np.array(v["floor_path"],float)
            portal_indices=v.get("portals",[0,len(pts)-1])
            portals=pts[np.clip(portal_indices,0,len(pts)-1)]
            for j in range(len(pts)-1):
                a,b=pts[j],pts[j+1]
                length=np.linalg.norm(b-a)
                tangent=b[[0,2]]-a[[0,2]]
                tangent/=max(np.linalg.norm(tangent),1e-8)
                side=np.array([-tangent[1],0,tangent[0]])
                for t in np.linspace(0,1,max(2,int(np.ceil(length/4))+1)):
                    q=a+(b-a)*t
                    # Capsule remesh floors can drift; centre and avatar-width
                    # offsets must stand on the exact authored floor ribbons.
                    for lateral in (-1.5,0,1.5):
                        p=q+side*lateral
                        dist=cast_world(p+[0,4,0],[0,-1,0],8)
                        n+=1
                        if dist is None: misses.append([v["name"],j,round(float(t),3)])
                        else: errors.append(4-dist-.10)
                    if np.linalg.norm(portals[:,[0,2]]-q[[0,2]],axis=1).min()<float(v.get("portal_open_length",14)):
                        continue # open mouths intentionally have no enclosed roof
                    dist=cast_world(q+[0,.4,0],[0,1,0],100)
                    if dist is None:
                        ceilings.append([v["name"],j,round(float(t),3)])
                    elif dist+.4 < v.get("minimum_clear_height",14)-.3:
                        head_bad.append([v["name"],j,round(float(dist+.4),3)])
                    for sign in (-1,1):
                        dist=cast_world(q+[0,3.5,0],side*sign,v.get("minimum_clear_width",12)/2)
                        if dist is not None:
                            width_bad.append([v["name"],j,round(float(dist),3)])
        err=np.abs(errors)
        cave_pass=bool(len(err) and err.max()<=args.tol and not misses and not head_bad and not width_bad and not ceilings)
        rep["checks"]["cave_floors"]={"samples":n,"max_error":round(float(err.max()),4) if len(err) else None,
            "mean_error":round(float(err.mean()),4) if len(err) else None,
            "misses":len(misses),"headroom_failures":len(head_bad),"width_failures":len(width_bad),
            "missing_ceiling":len(ceilings),"examples":{"misses":misses[:8],"headroom":head_bad[:8],"width":width_bad[:8],"ceiling":ceilings[:8]},
            "PASS":cave_pass}
    rng = np.random.default_rng(7)
    walk = land_io.walkable_mask(rec)
    H, cell = rec["H"], rec["cell"]
    xs = rec["x0"] + (np.arange(rec["nx"]) + 0.5) * cell
    zs = rec["z0"] + (np.arange(rec["nz"]) + 0.5) * cell
    # cave-mouth exclusion: cells whose surface lies inside a volume were cut on purpose
    def in_volume(x, y, z, pad=0.0):
        inside = np.zeros(len(x), bool)
        Q = np.stack([x, y, z], 1)
        for v in rec["volumes"]:
            pts, rad = np.array(v["points"]), np.array(v["radii"])
            for k in range(len(pts)):
                inside |= np.linalg.norm(Q - pts[k], axis=1) < rad[k] + pad
                if k + 1 < len(pts):
                    AB = pts[k + 1] - pts[k]
                    t = np.clip(((Q - pts[k]) @ AB) / (AB @ AB), 0, 1)
                    inside |= np.linalg.norm(Q - (pts[k] + t[:, None] * AB), axis=1) < rad[k] + pad
        return inside
    # A: walkable cell centres
    jz, ix = np.nonzero(walk)
    sel = rng.choice(len(jz), min(args.samples, len(jz)), replace=False)
    jz, ix = jz[sel], ix[sel]
    x, z, ref = xs[ix], zs[jz], H[jz, ix]
    mouthA = in_volume(x, ref, z, pad=4.0)
    y = ray_y(x, z)
    ok = ~mouthA & np.isfinite(y)
    rep["checks"]["A_walkable_centres"] = {**stats(y[ok] - ref[ok]), "misses": int((~np.isfinite(y) & ~mouthA).sum()),
                                           "excluded_cave_mouth": int(mouthA.sum())}
    # B: all-walkable quads
    q = walk[:-1, :-1] & walk[1:, :-1] & walk[:-1, 1:] & walk[1:, 1:]
    qz, qx = np.nonzero(q)
    sel = rng.choice(len(qz), min(args.samples, len(qz)), replace=False)
    tx, tz = rng.random(len(sel)), rng.random(len(sel))
    x = xs[qx[sel]] + tx * cell
    z = zs[qz[sel]] + tz * cell
    ref = land_io.bilinear(rec, x, z)
    mouthB = in_volume(x, ref, z, pad=4.0)
    y = ray_y(x, z)
    ok = ~mouthB & np.isfinite(y)
    rep["checks"]["B_walkable_quads_bilinear"] = {**stats(y[ok] - ref[ok]),
                                                  "misses": int((~np.isfinite(y) & ~mouthB).sum()),
                                                  "excluded_cave_mouth": int(mouthB.sum()),
                                                  # where the worst samples are, so a failure can be located
                                                  "worst": [[round(float(x[ok][k]),1),round(float(ref[ok][k]),2),round(float(z[ok][k]),1),round(float((y[ok]-ref[ok])[k]),3)]
                                                            for k in np.argsort(-np.abs(y[ok]-ref[ok]))[:6]]}
    # C: footprints (informational)
    jz, ix = np.nonzero(walk)
    sel = rng.choice(len(jz), min(args.samples, len(jz)), replace=False)
    x = xs[ix[sel]] + (rng.random(len(sel)) - 0.5) * cell
    z = zs[jz[sel]] + (rng.random(len(sel)) - 0.5) * cell
    ref = land_io.bilinear(rec, x, z)
    mouthC = in_volume(x, ref, z, pad=4.0)
    y = ray_y(x, z)
    ok = ~mouthC & np.isfinite(y)
    e = y[ok] - ref[ok]
    rep["checks"]["C_walkable_footprints_info"] = {**stats(e), "misses": int((~np.isfinite(y) & ~mouthC).sum())}
    # topology on welded land
    # weld by DISTANCE (bmesh remove_doubles), not by rounding: float32 coordinates near
    # 1,400 studs straddle any rounding grid and showed up as 780 fake "holes"
    import bmesh
    bm = bmesh.new()
    vs = [bm.verts.new((float(v[0]), float(v[1]), float(v[2]))) for v in V]
    for f in F:
        try:
            bm.faces.new((vs[f[0]], vs[f[1]], vs[f[2]]))
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.003)
    bm.verts.index_update()
    uk = np.array([v.co[:] for v in bm.verts])
    Fw = np.array([[v.index for v in f.verts] for f in bm.faces if len(f.verts) == 3])
    good = np.ones(len(Fw), bool)
    ndeg = len(F) - len(Fw)
    bm.free()
    E = np.sort(np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]), 1)
    ek, cnt = np.unique(E[:, 0] * len(uk) + E[:, 1], return_counts=True)
    bnd = ek[cnt == 1]
    a, b = bnd // len(uk), bnd % len(uk)
    Vu = uk
    sky = man["summary"]["skirt_y"]
    bottom = (np.abs(Vu[a, 1] - sky) < 0.01) & (np.abs(Vu[b, 1] - sky) < 0.01)
    mid = (Vu[a] + Vu[b]) / 2
    mouth = in_volume(mid[:, 0], mid[:, 1], mid[:, 2], pad=8.0)
    hole = ~bottom & ~mouth
    rep["checks"]["topology"] = {
        "welded_verts": int(len(uk)), "tris": int(len(Fw)), "collapsed_after_weld": int(ndeg),
        "boundary_edges": int(len(bnd)), "skirt_bottom_edges": int(bottom.sum()),
        "cave_mouth_edges": int((mouth & ~bottom).sum()), "HOLE_edges": int(hole.sum()),
        "non_manifold_edges": int((cnt > 2).sum()),
        "hole_examples": mid[hole][:8].round(1).tolist()}
    nrm = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-12
    rep["checks"]["topology"]["faces_facing_down_pct"] = round(float((nrm[:, 1] < -0.2).mean() * 100), 3)
    # tiles
    tr = [v["tris_imported"] for k, v in rep["tiles"].items() if not k.startswith("Cave_")]
    rep["checks"]["tiles"] = {"land_tiles": len(tr), "tris_min": int(min(tr)), "tris_max": int(max(tr)),
                              "tris_total": int(sum(tr)), "over_10000": [k for k, v in rep["tiles"].items()
                                                                        if v["tris_imported"] > 10000],
                              "manifest_mismatch": [k for k, v in rep["tiles"].items()
                                                    if v["tris_imported"] != v["tris_manifest"]],
                              "origin_not_bbox_centre": origin_bad[:10]}
    # atlas
    comb = args.combined or os.path.join(os.getcwd(), "work/meshes/import/CluckRancher_Land.glb")
    at = {}
    for label, path in (("combined", comb), ("first_tile", man["tiles"][0]["path"])):
        if not os.path.exists(path):
            at[label] = "missing " + path
            continue
        png, js = glb_image(path)
        if png is None:
            at[label] = "NO IMAGE EMBEDDED"
            continue
        img = land_io.read_png_rgb(png)
        present, wrong = [], []
        for k, v in man["palette"].items():
            px, py = v["px_centre_top_left"]
            got = "#%02X%02X%02X" % tuple(int(c) for c in img[py, px])
            (present if got.upper() == v["hex"].upper() else wrong).append(k if got.upper() == v["hex"].upper()
                                                                           else "%s want %s got %s" % (k, v["hex"], got))
        samp = js["samplers"][0] if js.get("samplers") else {}
        at[label] = {"size": list(img.shape[:2]), "exact": len(present), "of": len(man["palette"]),
                     "wrong": wrong, "sampler": samp}
    rep["checks"]["atlas"] = at
    if man.get("params", {}).get("painted_ground"):
        rep["checks"]["vertex_paint"] = glb_paint_stats(comb)
    A, B = rep["checks"]["A_walkable_centres"], rep["checks"]["B_walkable_quads_bilinear"]
    rep["PASS"] = bool(A["max"] <= args.tol and B["max"] <= args.tol and A["misses"] == 0 and B["misses"] == 0
                       and rep["checks"]["topology"]["HOLE_edges"] == 0
                       and rep["checks"]["topology"]["non_manifold_edges"] == 0
                       and not rep["checks"]["tiles"]["over_10000"]
                       and rep["checks"].get("vertex_paint", {"PASS":True})["PASS"] and cave_pass)
    # write MEASURED bounds + verified back into the manifest (never hand-typed)
    for t in man["tiles"]:
        m = rep["tiles"][t["name"]]
        t["bounds_studs"] = m["bounds_studs"]
        t["tier"] = "code (heightfield_to_mesh.py)"
        t["verified"] = bool(rep["PASS"] and m["tris_imported"] == t["tris"] and m["size_delta"] < 0.01)
    man["verify"] = {"report": "verify_report.json", "PASS": rep["PASS"]}
    json.dump(man, open(args.manifest, "w"), indent=1)
    rep["checks"]["tiles"]["max_size_delta_vs_manifest"] = max(v["size_delta"] for v in rep["tiles"].values())
    if args.render:
        rep["renders"] = render_views(rec, land_objs, cave_objs, out_dir, args.res, man)
    rp = os.path.join(out_dir, "verify_report.json")
    json.dump(rep, open(rp, "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k != "tiles"}, indent=1))
    print("[verify] report ->", rp)


# --------------------------------------------------------------------------- renders
def setup_scene(res):
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    sc.render.resolution_x, sc.render.resolution_y = res, int(res * 9 / 16)
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.36, 0.66, 0.98, 1)
    bg.inputs[1].default_value = 0.9
    sd = bpy.data.lights.new("sun", "SUN")
    sd.energy = 3.6
    sd.angle = math.radians(3)
    so = bpy.data.objects.new("sun", sd)
    so.rotation_euler = (math.radians(48), math.radians(12), math.radians(35))
    sc.collection.objects.link(so)
    try:
        sc.eevee.use_shadows = True
    except Exception:  # noqa: BLE001
        pass


def add_sea(rec):
    me = bpy.data.meshes.new("sea")
    s = 2400
    y = rec["sea"]
    me.from_pydata([(-s, -s, y), (s, -s, y), (s, s, y), (-s, s, y)], [], [(0, 1, 2, 3)])
    mat = bpy.data.materials.new("sea")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.10, 0.55, 0.62, 1)
    b.inputs["Roughness"].default_value = 0.25
    me.materials.append(mat)
    ob = bpy.data.objects.new("sea", me)
    bpy.context.scene.collection.objects.link(ob)


def shoot(path, eye, target, lens=24):
    from mathutils import Vector
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("c")
    cd.lens = lens
    cd.clip_start, cd.clip_end = 0.5, 6000
    co = bpy.data.objects.new("c", cd)
    sc.collection.objects.link(co)
    e = Vector((eye[0], -eye[2], eye[1]))
    t = Vector((target[0], -target[2], target[1]))
    co.location = e
    co.rotation_euler = (t - e).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co)


def render_views(rec, land_objs, cave_objs, out_dir, res, man):
    setup_scene(res)
    add_sea(rec)
    H, cell = rec["H"], rec["cell"]
    walk = land_io.walkable_mask(rec)
    steep = (land_io.slope_deg(H, cell) > 50) & (H > rec["sea"] + 4)
    xs = rec["x0"] + (np.arange(rec["nx"]) + 0.5) * cell
    zs = rec["z0"] + (np.arange(rec["nz"]) + 0.5) * cell
    rng = np.random.default_rng(3)
    shots = []
    sz, sx = np.nonzero(steep)
    for bi, name in enumerate(land_io.BIOMES):
        cz, cx = np.nonzero(walk & (rec["biome"] == bi))
        if not len(cz):
            continue
        pick = rng.choice(len(cz), min(400, len(cz)), replace=False)
        best, bs = None, -1
        sb = rec["biome"][sz, sx] == bi
        Sx, Sz = xs[sx[sb]], zs[sz[sb]]
        for p in pick:
            x0, z0 = xs[cx[p]], zs[cz[p]]
            d = np.hypot(Sx - x0, Sz - z0)
            m = (d > 25) & (d < 90)
            ang = np.arctan2(Sz[m] - z0, Sx[m] - x0)
            sc = np.bincount(((ang + np.pi) / (2 * np.pi) * 16).astype(int) % 16, minlength=16).max() if m.any() else 0
            if sc > bs:
                bs, best = sc, (x0, z0, m)
        if best is None:
            continue
        x0, z0, m = best
        # aim at the densest 22.5-degree sector of cliff, not the mean of all (that pointed at sea)
        ang = np.arctan2(Sz[m] - z0, Sx[m] - x0)
        sec = ((ang + np.pi) / (2 * np.pi) * 16).astype(int) % 16
        top = np.bincount(sec, minlength=16).argmax()
        tx, tz = Sx[m][sec == top].mean(), Sz[m][sec == top].mean()
        ix, iz = int((x0 - rec["x0"]) // cell), int((z0 - rec["z0"]) // cell)
        eye = (x0, H[iz, ix] + 6.0, z0)
        jx, jz = int((tx - rec["x0"]) // cell), int((tz - rec["z0"]) // cell)
        tgt = (tx, max(H[jz, jx] * 0.5 + eye[1] * 0.5, eye[1]), tz)
        p = os.path.join(out_dir, "render_%s.png" % name)
        shoot(p, eye, tgt)
        shots.append({"biome": name, "path": p, "eye": [round(v, 1) for v in eye],
                      "target": [round(float(v), 1) for v in tgt]})
    p = os.path.join(out_dir, "render_overview.png")
    shoot(p, (0, 1500, 1700), (0, 0, -100), lens=30)
    shots.append({"biome": "overview", "path": p})
    for v in rec["volumes"]:
        pts = np.array(v["points"])
        if len(pts) < 2:
            continue
        a, b = pts[0], pts[1]
        e = a + (b - a) * 0.35
        e[1] = e[1] - v["radii"][0] + 5.5
        t = b.copy()
        t[1] = e[1]
        p = os.path.join(out_dir, "render_cave_%s.png" % v["name"])
        shoot(p, tuple(e), tuple(t), lens=18)
        shots.append({"biome": "cave " + v["name"], "path": p})
    return shots


if IN_BLENDER and __name__ == "__main__":
    av = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    main(av)
