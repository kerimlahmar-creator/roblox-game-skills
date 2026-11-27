"""Heightfield -> stylised, tiled land MESHES for Roblox (Blender, headless).

THE DEFECT THIS EXISTS FOR: voxel terrain reads rough next to stylised props; the user
asked for the land to be built in Blender. Smooth voxel terrain is lumpy at 4 studs, cannot
hold a bevelled cliff lip or a painted strata band, and sits next to toy-like props that have
both. This tool rebuilds the land as painted meshes WITHOUT moving the ground anybody walks on.

THE CONTRACT (why the map's reachability proofs survive):
  * a cell is WALKABLE when slope < 45 deg (central differences, as terrain.py measures it) and
    it is above the sea. Every fine vertex whose surrounding coarse cells are all walkable is
    LOCKED to the bilinear heightfield and never smoothed; simplification there is bounded by
    --max-error (default 0.12 studs) with an RTIN (Martini) error metric, not by an angle;
    non-walkable vertices use the looser --loose-error.
  * only non-walkable vertices are stylised: Taubin-smoothed (rounds cliff lips and feet,
    softens grid jaggies). Free vertices touching a locked one move at most --near-clamp.
  * steep faces are sliced into horizontal STRATA bands (cut points lie ON the original faces,
    so no height moves) and painted per biome; cliff tops wear a lip colour.

CLOSING: coastline edges get vertical skirts to below the sea; cave / tunnel volumes (capsule
chains: the FillBall-along-a-polyline shape the voxel build carved) cut a hole in the land
where the surface lies inside them and become separate INNER-SHELL meshes (normals inward).

PAINTED GROUND (2026-11-03): --painted-ground fixes the old per-face colour shards.
It samples one continuous world-space colour field into glTF vertex colours: broad
soft patches, blended path edges and slope transitions. The white cell of the same
atlas multiplies these colours, so the exported appearance remains engine-native.
Geometry is unchanged by painting; legacy atlas-only output stays the default.

COLOUR: one 64x64 palette atlas (8x8 cells of 8 px), each face's UVs collapsed to its cell
centre, Closest. Biome by cell, darker tone on slopes, strata by height, sand at the shoreline.
The same atlas file is used by every tile, so Studio needs ONE image id for the whole land.

TILES: square tiles (--tile studs, default 128) named Land_<ix>_<iz> (ix along +X, iz along
+Z, from the -X/-Z corner); a tile over --max-tris is split into quadrants (_q0.._q3: -x-z,
+x-z, -x+z, +x+z). Each tile GLB has its origin at its bbox centre; the manifest carries the
WORLD centre in Roblox axes (centre_roblox, Roblox = (bx, bz, -by)) and size_roblox. Tile
borders are kept at full resolution on both sides, so neighbouring tiles share every seam
vertex exactly (no cracks).

Run:
  python3 heightfield_to_mesh.py --terrain work/map/terrain --out work/meshes/LAND \
      --combined work/meshes/import/CluckRancher_Land.glb
  (re-executes itself under Blender: $BLENDER, else /Applications/Blender.app/...)
Then:  python3 verify_land_mesh.py --manifest work/meshes/LAND/manifest.json --render

Input formats: see land_io.py (v2 land_height.npy/land_meta.json/volumes.json preferred,
v1 height.npy/terrain.json fallback with lift + surface offset).
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

BLENDER_DEFAULT = "/Applications/Blender.app/Contents/MacOS/Blender"


def find_blender():
    for c in (os.environ.get("BLENDER"), BLENDER_DEFAULT, "blender"):
        if c and (os.path.exists(c) or c == "blender"):
            return c
    raise SystemExit("Blender not found: set BLENDER")


def reexec_in_blender(script, argv):
    cmd = [find_blender(), "--background", "--factory-startup", "--python", script, "--"] + argv
    print("[heightfield_to_mesh] running under Blender:", " ".join(cmd[:4]), "...")
    sys.exit(subprocess.call(cmd))


if not IN_BLENDER and __name__ == "__main__":
    reexec_in_blender(os.path.abspath(__file__), sys.argv[1:])

import numpy as np  # noqa: E402
import land_io  # noqa: E402

# --------------------------------------------------------------------------- palette
PAL = {  # sRGB hex, the shared names of work/meshes/B/_lib/blib.py so land matches props
    "leaf": "5CC23A", "leaf_dark": "3C982C", "leaf_light": "93DE52",
    "jungle_green": "3FAF3A", "jungle_dark": "2A8A35", "jungle_lime": "9AD94A",
    "soil": "6E4529", "soil_dark": "4E301C", "bark": "7A4E2D", "wood_dark": "8A5A33",
    "wood": "C98A4B", "wood_light": "E6BC82", "reef_tan": "DDA466",
    "reef_cream": "F2D3A0", "reef_orange": "E5843A", "reef_rust": "B5502C",
    "orange_rock": "E8843A", "orange_light": "F6A75C", "orange_dark": "C4652A",
    "snow": "F7FBFF", "frost": "A8D8F5", "frost_dark": "7DB8E0", "ice": "D9F3FF",
    "frost_chrome": "D8E8F4",
    "grotto": "6A45A8", "grotto_dark": "4A2E7A", "grotto_light": "8C6BC8", "violet": "B48CF0",
    "lavender": "B9A3E8",
    "rock": "9DA6B0", "rock_light": "C3CAD2", "rock_dark": "77808B", "white": "F4EFE6",
    "stone": "C2B8A8", "stone_light": "DCD4C6", "sand": "F2D3A0",
    "sea_floor": "5E9A9A", "paint_white": "FFFFFF",
}
# per biome: ground (flat), slope (22-45 deg, darker), sand (shore), path, lip (cliff top), strata
STYLE = {
    "Ranch": dict(ground="leaf", slope="leaf_dark", sand="reef_cream", path="stone_light", lip="leaf",
                  strata=["wood_light", "reef_tan", "wood", "reef_tan", "wood_light", "wood_dark"]),
    "Meadow": dict(ground="jungle_green", slope="jungle_dark", sand="reef_cream", path="wood",
                   lip="jungle_green", strata=["soil", "bark", "soil_dark", "wood_dark", "soil", "bark"]),
    "Reef": dict(ground="orange_rock", slope="orange_dark", sand="reef_cream", path="reef_tan",
                 lip="orange_light", strata=["reef_cream", "orange_light", "reef_orange", "reef_rust",
                                             "reef_tan", "orange_dark"]),
    "Frost": dict(ground="frost_chrome", slope="frost", sand="ice", path="frost_chrome", lip="snow",
                  strata=["frost_dark", "frost", "ice", "frost", "frost_dark", "frost_chrome"]),
    "Grotto": dict(ground="grotto", slope="grotto_dark", sand="lavender", path="grotto_light",
                   lip="grotto_light", strata=["grotto_dark", "grotto", "grotto_light", "grotto",
                                               "violet", "grotto_dark"]),
    "Sky": dict(ground="leaf", slope="leaf_dark", sand="stone_light", path="stone", lip="leaf_dark",
                strata=["rock_dark", "rock", "rock_light", "rock", "stone_light", "rock_dark"]),
}
PAL_KEYS = sorted(set([v for s in STYLE.values() for k, v in s.items() if k != "strata"]
                      + [c for s in STYLE.values() for c in s["strata"]] + ["sea_floor", "paint_white"]))
assert len(PAL_KEYS) <= 64, len(PAL_KEYS)
KEY_INDEX = {k: i for i, k in enumerate(PAL_KEYS)}
BAND_THICK = [4.0, 6.0, 3.5, 7.0, 5.0, 5.5, 3.0, 6.0]   # irregular strata, repeating


def cell_uv(i):
    cx, cy = i % 8, i // 8
    return ((cx * 8 + 4) / 64.0, (cy * 8 + 4) / 64.0)   # Blender UV (v up)


def write_atlas(path):
    img = np.zeros((64, 64, 3), np.uint8)  # rows bottom-first (Blender convention)
    for i, k in enumerate(PAL_KEYS):
        cx, cy = i % 8, i // 8
        h = PAL[k]
        img[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8] = [int(h[j:j + 2], 16) for j in (0, 2, 4)]
    land_io.write_png(path, img[::-1])  # PNG rows are top-first
    return {k: {"hex": "#" + PAL[k], "cell": i, "px_centre_top_left": [(i % 8) * 8 + 4, 63 - ((i // 8) * 8 + 4)]}
            for i, k in enumerate(PAL_KEYS)}


def band_levels(lo, hi):
    lv, y, k = [], lo + 0.013, 0
    while y < hi:
        lv.append(y)
        y += BAND_THICK[k % len(BAND_THICK)]
        k += 1
    return np.array(lv)


# --------------------------------------------------------------------------- grid ops
def nbr_mean8(a):
    p = np.pad(a, 1, mode="edge")
    s = (p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:] + p[1:-1, :-2] + p[1:-1, 2:]
         + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:])
    return s / 8.0


def dilate(m, n=1):
    m = m.copy()
    for _ in range(n):
        p = np.pad(m, 1, mode="constant")
        m = (p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
             | p[:-2, :-2] | p[:-2, 2:] | p[2:, :-2] | p[2:, 2:])
    return m


def maxfilter(a, n):
    out = a.copy()
    p = np.pad(a, n, mode="edge")
    for dz in range(-n, n + 1):
        for dx in range(-n, n + 1):
            out = np.maximum(out, p[n + dz:n + dz + a.shape[0], n + dx:n + dx + a.shape[1]])
    return out


def upsample(H, r, Fz, Fx):
    """Bilinear: fine vertex (a, b) at coarse position (a / r, b / r); exact on coarse vertices."""
    nz, nx = H.shape
    zc = np.minimum(np.arange(Fz) / r, nz - 1)
    xc = np.minimum(np.arange(Fx) / r, nx - 1)
    z0 = np.clip(np.floor(zc).astype(int), 0, nz - 2)
    x0 = np.clip(np.floor(xc).astype(int), 0, nx - 2)
    tz, tx = (zc - z0)[:, None], (xc - x0)[None, :]
    a = H[z0][:, x0] * (1 - tx) + H[z0][:, x0 + 1] * tx
    b = H[z0 + 1][:, x0] * (1 - tx) + H[z0 + 1][:, x0 + 1] * tx
    return a * (1 - tz) + b * tz


def seg_dist(P, A, B):
    AB = B - A
    L2 = max(float(AB @ AB), 1e-9)
    t = np.clip(((P - A) @ AB) / L2, 0, 1)
    return np.linalg.norm(P - (A + t[:, None] * AB), axis=1), t


# --------------------------------------------------------------------------- RTIN (global)
class GlobalRTIN:
    """Right-triangulated irregular network over the WHOLE fine grid (a Martini variant built
    level by level in numpy). One conforming mesh for the map, so tiles cut from it share every
    seam vertex with no T-junctions. Forcing a vertex (error = inf) pulls in every ancestor it
    needs; forcing the tile corners guarantees no triangle crosses a tile border."""

    def __init__(self, G):
        ts = G - 1
        assert ts & (ts - 1) == 0, "grid must be 2^k + 1"
        self.G = G
        a = np.array([0, ts * G + ts], np.int64)
        b = np.array([ts * G + ts, 0], np.int64)
        c = np.array([ts, ts * G], np.int64)
        self.levels = []
        while True:
            m = (a + b) // 2
            self.levels.append((a, b, m, c))
            ax, ay, bx, by = a[0] % G, a[0] // G, b[0] % G, b[0] // G
            if (ax == bx or ay == by) and abs(ax - bx) + abs(ay - by) <= 2:
                break
            a, b, c = np.concatenate([c, b]), np.concatenate([a, c]), np.concatenate([m, m])

    def errors(self, h, forced, weight):
        hf, wf = h.ravel(), weight.ravel()
        e = np.where(forced.ravel(), np.inf, 0.0)
        last = len(self.levels) - 1
        for k in range(last, -1, -1):
            a, b, m, c = self.levels[k]
            me = np.abs((hf[a] + hf[b]) / 2 - hf[m]) * wf[m]
            if k < last:
                me = np.maximum(me, np.maximum(e[(c + a) // 2], e[(b + c) // 2]))
            np.maximum.at(e, m, me)
        return e

    def mesh(self, e, max_error):
        out = []
        idx = np.arange(2)
        last = len(self.levels) - 1
        for k in range(len(self.levels)):
            a, b, m, c = self.levels[k]
            split = e[m[idx]] > max_error
            leaf = idx[~split]
            out.append(np.stack([a[leaf], b[leaf], c[leaf]], 1))
            sp = idx[split]
            if k == last:   # children are the unit triangles
                out.append(np.stack([c[sp], a[sp], m[sp]], 1))
                out.append(np.stack([b[sp], c[sp], m[sp]], 1))
                break
            n = len(a)
            idx = np.concatenate([sp, sp + n])   # child order matches __init__ concatenation
        return np.concatenate(out, 0)


# --------------------------------------------------------------------------- strata slicing
def slice_strata(P, T, gidkey, levels, tan_cut, vfree=None):
    """Split triangles along horizontal planes `levels`, cutting ONLY edges steeper than
    tan_cut. The rule is per-edge, so two tiles sharing an edge cut it identically. Cut
    points lie on the original faces: no vertex moves."""
    P = [tuple(p) for p in P]
    keymap = {}
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    Pa = np.array(P)
    out = []
    # prefilter: any edge eligible and crossing a level
    def elig(u, v):
        d = Pa[v] - Pa[u]
        hz = np.hypot(d[:, 0], d[:, 2])
        lo, hi = np.minimum(Pa[u, 1], Pa[v, 1]), np.maximum(Pa[u, 1], Pa[v, 1])
        n = np.searchsorted(levels, hi) - np.searchsorted(levels, lo, side="right")
        ok = (np.abs(d[:, 1]) > tan_cut * hz) & (n > 0)
        if vfree is not None:   # per-vertex flag: symmetric across tiles, so seams still agree
            ok &= vfree[u] | vfree[v]
        return ok
    e0, e1, e2 = elig(a, b), elig(b, c), elig(c, a)
    todo = e0 | e1 | e2
    keep = T[~todo].tolist()
    newP = list(P)

    def cut_point(u, v, li):
        ku, kv = gidkey[u], gidkey[v]
        key = (min(ku, kv), max(ku, kv), li)
        if key in keymap:
            return keymap[key]
        L = levels[li]
        pu, pv = newP[u], newP[v]
        t = (L - pu[1]) / (pv[1] - pu[1])
        q = (pu[0] + (pv[0] - pu[0]) * t, L, pu[2] + (pv[2] - pu[2]) * t)
        newP.append(q)
        keymap[key] = len(newP) - 1
        return keymap[key]

    for ti in np.nonzero(todo)[0]:
        tri = T[ti]
        flags = (e0[ti], e1[ti], e2[ti])
        loop = []   # (vertex index, y, level index or -1)
        for k in range(3):
            u, v = int(tri[k]), int(tri[(k + 1) % 3])
            loop.append((u, newP[u][1], -1))
            if flags[k]:
                yu, yw = newP[u][1], newP[v][1]
                lo_i = int(np.searchsorted(levels, min(yu, yw), side="right"))
                hi_i = int(np.searchsorted(levels, max(yu, yw)))
                rng = range(lo_i, hi_i) if yw > yu else range(hi_i - 1, lo_i - 1, -1)
                for li in rng:
                    loop.append((cut_point(u, v, li), levels[li], li))
        cnt = {}
        for _, _, li in loop:
            if li >= 0:
                cnt[li] = cnt.get(li, 0) + 1
        full = sorted(li for li, n in cnt.items() if n >= 2)
        bounds = [-1e18] + [levels[li] for li in full] + [1e18]
        for s in range(len(bounds) - 1):
            lo, hi = bounds[s], bounds[s + 1]
            poly = [vi for vi, y, li in loop if lo - 1e-7 <= y <= hi + 1e-7]
            if len(poly) < 3:
                continue
            out.extend(ear_convex(poly, newP))
    T2 = np.array(keep + out, np.int64).reshape(-1, 3)
    return np.array(newP, np.float64), T2


def ear_convex(poly, Pl):
    """Triangulate a convex polygon that carries collinear points (strata cut points on an
    edge), WITHOUT dropping any of them. Dropping one leaves a T-junction against the
    neighbouring face, i.e. a crack: the first version clipped the largest ear and left
    55k such cracks. Clip the smallest non-degenerate ear; if a collinear chain is left,
    re-fan the triangle that owns that edge across the chain."""
    poly = list(poly)
    res = []

    def area2(i, j, k):
        a, b, c = Pl[i], Pl[j], Pl[k]
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        return cx * cx + cy * cy + cz * cz
    while len(poly) > 3:
        n = len(poly)
        best, bi = None, -1
        for i in range(n):
            a = area2(poly[i - 1], poly[i], poly[(i + 1) % n])
            if a > 1e-12 and (best is None or a < best):
                best, bi = a, i
        if best is None:
            break
        res.append((poly[bi - 1], poly[bi], poly[(bi + 1) % n]))
        poly.pop(bi)
    if len(poly) == 3 and area2(*poly) > 1e-12:
        res.append(tuple(poly))
        return res
    if len(poly) >= 3:   # collinear leftover chain: re-fan its owner
        o = np.array(Pl[poly[0]])
        far = max(poly, key=lambda v: float(np.sum((np.array(Pl[v]) - o) ** 2)))
        o2 = np.array(Pl[far])
        ends = (far, max(poly, key=lambda v: float(np.sum((np.array(Pl[v]) - o2) ** 2))))
        for ti, tri in enumerate(res):
            if ends[0] in tri and ends[1] in tri:
                k = [v for v in tri if v not in ends][0]
                r = list(tri)
                while r[2] != k:
                    r = r[1:] + r[:1]
                ea, eb = r[0], r[1]
                pa = np.array(Pl[ea])
                chain = sorted(poly, key=lambda v: float(np.sum((np.array(Pl[v]) - pa) ** 2)))
                res.pop(ti)
                res.extend((chain[j], chain[j + 1], k) for j in range(len(chain) - 1))
                break
    return res


# --------------------------------------------------------------------------- colour
class Colourer:
    def __init__(self, rec, Hf_max, fine, walk):
        self.rec, self.Hf_max, self.fine, self.walk = rec, Hf_max, fine, walk

    def faces(self, P, T, cave=False, cave_biome=None):
        rec = self.rec
        A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
        cen = (A + B + C) / 3
        n = np.cross(B - A, C - A)
        nl = np.linalg.norm(n, axis=1) + 1e-12
        ny = n[:, 1] / nl
        slope = np.degrees(np.arccos(np.clip(np.abs(ny), 0, 1)))
        ci = np.clip(((cen[:, 0] - rec["x0"]) / rec["cell"]).astype(int), 0, rec["nx"] - 1)
        cj = np.clip(((cen[:, 2] - rec["z0"]) / rec["cell"]).astype(int), 0, rec["nz"] - 1)
        bio = rec["biome"][cj, ci] if cave_biome is None else np.full(len(T), cave_biome)
        mc = rec["matclass"][cj, ci]
        fx0, fz0, s = self.fine["x0"], self.fine["z0"], self.fine["s"]
        fi = np.clip(np.rint((cen[:, 0] - fx0) / s).astype(int), 0, self.Hf_max.shape[1] - 1)
        fj = np.clip(np.rint((cen[:, 2] - fz0) / s).astype(int), 0, self.Hf_max.shape[0] - 1)
        top = self.Hf_max[fj, fi]
        lv = self.fine["levels"]
        band = np.searchsorted(lv, cen[:, 1])
        out = np.zeros(len(T), np.int64)
        sea = rec["sea"]
        walkc = self.walk[cj, ci]
        topband = np.searchsorted(lv, top)
        for b, name in enumerate(land_io.BIOMES):
            m = bio == b
            if not m.any():
                continue
            st = STYLE[name]
            sl, cy, bd, tp, tb, mcm = slope[m], cen[m, 1], band[m], top[m], topband[m], mc[m]
            strata = np.array([KEY_INDEX[c] for c in st["strata"]])
            k = strata[bd % len(strata)]
            if cave:
                k[ny[m] > 0.55] = KEY_INDEX[st["slope"]]
                out[m] = k
                continue
            # ground: walkable cells (the gameplay surface) and flat-ish leftovers
            gnd = (walkc[m] & (sl <= 45)) | (sl <= 40)
            g = np.full(m.sum(), KEY_INDEX[st["ground"]])
            g[mcm == land_io.MAT_PATH] = KEY_INDEX[st["path"]]
            g[mcm == land_io.MAT_SAND] = KEY_INDEX[st["sand"]]
            g[sl > 28] = KEY_INDEX[st["slope"]]
            g[cy < sea + 1.4] = KEY_INDEX[st["sand"]]
            k[gnd] = g[gnd]
            # cliff: the band that holds the local top is the lip (follows the band line)
            lip = ~gnd & (bd == tb) & (cy > tp - 7.0)
            k[lip] = KEY_INDEX[st["lip"]]
            out[m] = k
        return out


# --------------------------------------------------------------------------- build
def build(args, force_split=frozenset()):
    t0 = time.time()
    rec = land_io.load(args.terrain, islands_path=args.islands, lift=args.lift,
                       surface_offset=args.surface_offset, fmt=args.format)
    print("[load] %s format, %dx%d cells of %.1f, sea %.2f, lift %.1f, offset %.1f, biome: %s"
          % (rec["format"], rec["nx"], rec["nz"], rec["cell"], rec["sea"], rec["lift"],
             rec["surface_offset"], rec["biome_source"]))
    for n in rec["notes"]:
        print("   note:", n)
    H, cell, r = rec["H"], rec["cell"], args.refine
    s = cell / r
    seg = int(round(args.tile / s))
    assert seg & (seg - 1) == 0, "--tile / (cell/refine) must be a power of two"
    walk = land_io.walkable_mask(rec, args.max_slope)
    nz, nx = H.shape
    Fz0, Fx0 = (nz - 1) * r + 1, (nx - 1) * r + 1
    span = 1 << int(math.ceil(math.log2(max(Fz0, Fx0) - 1)))
    ntz = ntx = span // seg
    Fz = Fx = span + 1
    Hc = np.pad(H, ((0, (Fz - Fz0) // r + 2), (0, (Fx - Fx0) // r + 2)), constant_values=rec["floor"])
    Wc = np.pad(walk, ((0, (Fz - Fz0) // r + 2), (0, (Fx - Fx0) // r + 2)), constant_values=False)
    Hf = upsample(Hc, r, Fz, Fx)
    fine = {"x0": rec["x0"] + cell / 2, "z0": rec["z0"] + cell / 2, "s": s}
    a = np.arange(Fz)[:, None]
    b = np.arange(Fx)[None, :]
    za, zb, xa, xb = a // r, (a + r - 1) // r, b // r, (b + r - 1) // r
    locked = Wc[za, xa] & Wc[za, xb] & Wc[zb, xa] & Wc[zb, xb]
    free = ~locked
    near = dilate(locked, 1) & free
    H0 = Hf.copy()
    # Taubin smoothing of the free (non-walkable) vertices only
    for it in range(args.smooth_iters):
        for lam in (0.5, -0.53):
            Hf = np.where(free, Hf + lam * (nbr_mean8(Hf) - Hf), Hf)
            Hf = np.where(near, np.clip(Hf, H0 - args.near_clamp, H0 + args.near_clamp), Hf)
    Hf[locked] = H0[locked]
    land = Hf > rec["sea"] - args.shelf
    FX = fine["x0"] + np.arange(Fx) * s
    FZ = fine["z0"] + np.arange(Fz) * s
    # caves: cut the surface where it lies inside a volume
    cut = np.zeros_like(land)
    vols = rec["volumes"]
    for v in vols:
        pts, rad = np.array(v["points"], float), np.array(v["radii"], float)
        lo, hi = pts.min(0) - rad.max() - 4, pts.max(0) + rad.max() + 4
        ix = np.nonzero((FX >= lo[0]) & (FX <= hi[0]))[0]
        iz = np.nonzero((FZ >= lo[2]) & (FZ <= hi[2]))[0]
        if not len(ix) or not len(iz):
            continue
        GX, GZ = np.meshgrid(FX[ix], FZ[iz])
        Q = np.stack([GX.ravel(), Hf[np.ix_(iz, ix)].ravel(), GZ.ravel()], 1)
        inside = np.zeros(len(Q), bool)
        for k in range(len(pts)):
            d = np.linalg.norm(Q - pts[k], axis=1)
            inside |= d < rad[k]
            if k + 1 < len(pts):
                dd, t = seg_dist(Q, pts[k], pts[k + 1])
                inside |= dd < rad[k] + (rad[k + 1] - rad[k]) * t
        sub = cut[np.ix_(iz, ix)]
        sub |= inside.reshape(GX.shape) & land[np.ix_(iz, ix)]
        cut[np.ix_(iz, ix)] = sub
        v["cut_vertices"] = int(inside.sum())
    print("[grid] fine %dx%d (s=%.2f), walkable cells %d, locked fine verts %d, free land %d, cave cut %d"
          % (Fx, Fz, s, int(walk.sum()), int(locked.sum()), int((free & land).sum()), int(cut.sum())))
    mouth = dilate(cut, 2)
    keepv = land & ~cut
    coast = dilate(land, 1) & dilate(~land, 1)
    # colour boundaries (path / sand / biome) at full resolution, or a colour edge follows
    # whatever giant planar triangle the RTIN left there (the Ranch ramps read as shards)
    cls = (rec["matclass"].astype(np.int32) * 16 + rec["biome"].astype(np.int32))
    clsc = np.pad(cls, ((0, Hc.shape[0] - cls.shape[0]), (0, Hc.shape[1] - cls.shape[1])), mode="edge")
    clsf = clsc[np.minimum(np.rint(a / r).astype(int), clsc.shape[0] - 1),
                np.minimum(np.rint(b / r).astype(int), clsc.shape[1] - 1)]
    pz = np.pad(clsf, 1, mode="edge")
    edge_c = ((pz[1:-1, 1:-1] != pz[:-2, 1:-1]) | (pz[1:-1, 1:-1] != pz[2:, 1:-1])
              | (pz[1:-1, 1:-1] != pz[1:-1, :-2]) | (pz[1:-1, 1:-1] != pz[1:-1, 2:]))
    forced_g = coast | dilate(cut, 1) | (edge_c & land)
    if args.painted_ground:
        # Flat geometry still needs samples to carry broad, continuous colour patches.
        spacing = max(1, int(round(args.paint_spacing / s)))
        paint_lattice = np.zeros_like(land)
        paint_lattice[::spacing, ::spacing] = True
        forced_g |= paint_lattice & land
    # free (non-walkable) vertices are judged against a looser error: their height is not a
    # gameplay contract, only a look. Locked vertices keep --max-error.
    weight_g = np.where(locked, 1.0, args.max_error / args.loose_error)
    # strata only above the waterline: under the slime sea nobody sees them
    levels = band_levels(rec["sea"] - 1.0, float(Hf.max()) + 10)
    fine["levels"] = levels
    Hf_max = maxfilter(Hf, 2)
    skirt_y = rec["sea"] - args.shelf - args.skirt_extra
    tan_cut = math.tan(math.radians(args.strata_edge_deg))

    def gid_pos(g):
        fz, fx = g // Fx, g % Fx
        return np.stack([FX[fx], Hf[fz, fx], FZ[fz]], 1)

    # ---- pass 1: one global RTIN, then cut into tiles (oversized tiles split into quadrants)
    G = Fz
    rt = GlobalRTIN(G)
    split_tiles = set(force_split)
    leaves = None
    for attempt in range(6):
        corners = np.zeros_like(land)
        cells = []   # (z0, x0, seg, name)

        def walk_tiles(z0, x0, sg, name):
            corners[z0:z0 + sg + 1:sg, x0:x0 + sg + 1:sg] = True
            if name in split_tiles and sg > args.min_tile_seg:
                h = sg // 2
                for q, (dz, dx) in enumerate(((0, 0), (0, h), (h, 0), (h, h))):
                    walk_tiles(z0 + dz, x0 + dx, h, name + "_q%d" % q)
            else:
                cells.append((z0, x0, sg, name))
        for tz in range(ntz):
            for tx in range(ntx):
                walk_tiles(tz * seg, tx * seg, seg, "Land_%d_%d" % (tx, tz))
        e = rt.errors(Hf, forced_g | corners, weight_g)
        Tg = rt.mesh(e, args.max_error)
        Tg = Tg[keepv.ravel()[Tg].all(1)]
        P = np.stack([np.tile(FX, Fz)[Tg], Hf.ravel()[Tg], np.repeat(FZ, Fx)[Tg]], 2)
        nrm = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        flip = nrm[:, 1] < 0
        Tg[flip] = Tg[flip][:, ::-1]
        cz = (Tg // Fx).mean(1)
        cx = (Tg % Fx).mean(1)
        # vectorised ownership: finest cell containing the centroid
        cell_arr = np.array([(z0, x0, sg) for z0, x0, sg, _ in cells])
        own_map = -np.ones((ntz * seg // args.min_tile_seg + 1, ntx * seg // args.min_tile_seg + 1), np.int64)
        ms = args.min_tile_seg
        for i, (z0, x0, sg) in enumerate(cell_arr):
            own_map[z0 // ms:(z0 + sg) // ms, x0 // ms:(x0 + sg) // ms] = i
        owner = own_map[(cz // ms).astype(int), (cx // ms).astype(int)]
        # estimate post-slicing counts per tile
        dy = P[:, :, 1].max(1) - P[:, :, 1].min(1)
        est_w = 1 + np.where(dy > 2 * s, dy / 3.5 * 2, 0)
        est = np.bincount(owner, weights=est_w, minlength=len(cells))
        over = [cells[i][3] for i in np.nonzero(est > args.max_tris * 0.85)[0]
                if cells[i][2] > args.min_tile_seg and cells[i][3] not in split_tiles]
        if not over:
            break
        split_tiles |= set(over)
    leaves = []
    for i, (z0, x0, sg, name) in enumerate(cells):
        sel = owner == i
        if sel.any():
            leaves.append({"name": name, "z0": z0, "x0": x0, "seg": sg, "gid": Tg[sel]})
    print("[pass1] global RTIN %d land tris, %d leaf tiles (%.1fs)" % (len(Tg), len(leaves), time.time() - t0))

    # ---- pass 2: global boundary edges -> skirts (coast) / nothing (cave mouth)
    E = np.concatenate([Tg[:, [0, 1]], Tg[:, [1, 2]], Tg[:, [2, 0]]])
    Es = np.sort(E, 1)
    key = Es[:, 0] * (Fz * Fx) + Es[:, 1]
    uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    bnd_key = set(uk[cnt == 1].tolist())
    stats = {"skirt_edges": 0, "mouth_edges": 0, "seam_edges": 0}
    for L in leaves:
        g = L["gid"]
        E = np.concatenate([g[:, [0, 1]], g[:, [1, 2]], g[:, [2, 0]]])
        Es = np.sort(E, 1)
        k = Es[:, 0] * (Fz * Fx) + Es[:, 1]
        uk2, inv2, cnt2 = np.unique(k, return_inverse=True, return_counts=True)
        tile_b = cnt2[inv2] == 1
        glob_b = np.isin(k, list(bnd_key)) if bnd_key else np.zeros(len(k), bool)
        L["bnd_dir"] = E[tile_b]
        L["bnd_tri"] = np.tile(np.arange(len(g)), 3)[tile_b]
        L["bnd_global"] = glob_b[tile_b]

    # ---- pass 3: per tile geometry, slicing, colour
    col = Colourer(rec, Hf_max, fine, walk)
    tiles = []
    stats = {"skirt_edges": 0, "mouth_edges": 0, "seam_edges": 0}
    for L in leaves:
        g = L["gid"]
        coast = L["bnd_global"]
        ed = L["bnd_dir"]
        fz, fx = ed // Fx, ed % Fx
        is_mouth = mouth[fz[:, 0], fx[:, 0]] | mouth[fz[:, 1], fx[:, 1]]
        sk = coast & ~is_mouth
        stats["skirt_edges"] += int(sk.sum())
        stats["mouth_edges"] += int((coast & is_mouth).sum())
        stats["seam_edges"] += int((~coast).sum())
        ug, inv = np.unique(g.ravel(), return_inverse=True)
        T = inv.reshape(-1, 3)
        P = gid_pos(ug)
        keys = list(ug.tolist())
        # skirts: bottom vertex per gid, key offset so it never collides with a surface gid
        BOFF = Fz * Fx
        bidx = {}
        Pl = [P]
        nextv = len(ug)
        lut = {int(k): i for i, k in enumerate(ug)}
        sk_tris = []
        for (u, v) in ed[sk]:
            iu, iv = lut[int(u)], lut[int(v)]
            for gg, ii in ((int(u), iu), (int(v), iv)):
                if gg not in bidx:
                    q = P[ii].copy()
                    q[1] = skirt_y
                    Pl.append(q[None])
                    bidx[gg] = nextv
                    keys.append(gg + BOFF)
                    nextv += 1
            bu, bv = bidx[int(u)], bidx[int(v)]
            # the triangle runs u->v with its interior on the left (seen from above, Y up);
            # the outward skirt face is (v, u, bu), (v, bu, bv) -- orientation fixed below.
            sk_tris.append((iv, iu, bu))
            sk_tris.append((iv, bu, bv))
        P = np.concatenate(Pl, 0)
        T_all = np.concatenate([T, np.array(sk_tris, np.int64).reshape(-1, 3)], 0)
        nsurf = len(T)
        # orient skirts outward: normal must point away from the owning triangle's centroid
        if sk_tris:
            St = T_all[nsurf:]
            own = np.repeat(L["bnd_tri"][sk], 2)
            oc = P[T[own]].mean(1)
            sc = P[St].mean(1)
            nn = np.cross(P[St[:, 1]] - P[St[:, 0]], P[St[:, 2]] - P[St[:, 0]])
            outv = sc - oc
            outv[:, 1] = 0
            bad = np.einsum("ij,ij->i", nn, outv) < 0
            St[bad] = St[bad][:, ::-1]
            T_all[nsurf:] = St
        gidkey = np.array(keys, np.int64)
        sg = gidkey % BOFF
        vfree = (gidkey >= BOFF) | free.ravel()[np.minimum(sg, Fz * Fx - 1)]
        P2, T2 = slice_strata(P, T_all, gidkey, levels, tan_cut, vfree)
        # drop degenerate
        A, B, C = P2[T2[:, 0]], P2[T2[:, 1]], P2[T2[:, 2]]
        ar = np.linalg.norm(np.cross(B - A, C - A), axis=1)
        T2 = T2[ar > 1e-9]
        used = np.unique(T2)
        remap = -np.ones(len(P2), np.int64)
        remap[used] = np.arange(len(used))
        P2, T2 = P2[used], remap[T2]
        ck = col.faces(P2, T2)
        tiles.append({"name": L["name"], "P": P2, "T": T2, "C": ck, "kind": "land"})
    print("[pass3] tiles built (%.1fs); skirt edges %d, seam edges %d, cave-mouth edges %d"
          % (time.time() - t0, stats["skirt_edges"], stats["seam_edges"], stats["mouth_edges"]))
    over = [t["name"] for t in tiles if len(t["T"]) > args.max_tris]
    if over:
        print("WARN tiles over budget after slicing:", over[:10])
    ctx = {"rec": rec, "fine": fine, "Hf": Hf, "FX": FX, "FZ": FZ, "col": col, "levels": levels,
           "stats": stats, "skirt_y": skirt_y, "walk": walk, "t0": t0}
    return tiles, ctx


# --------------------------------------------------------------------------- Blender side
def to_bl(P):
    """Roblox (x, y, z) -> Blender (x, -z, y). Roblox = (bx, bz, -by)."""
    return np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1)


def make_material(atlas_path, painted=False):
    img = bpy.data.images.load(atlas_path)
    img.colorspace_settings.name = "sRGB"
    mat = bpy.data.materials.new("LandAtlas")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    bsdf.inputs["Roughness"].default_value = 0.85
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    if painted:
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "LandPaint"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        nt.links.new(tex.outputs["Color"], mix.inputs[6])
        nt.links.new(vc.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def _smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def painted_field(rec):
    """Continuous sRGB field, sampled identically either side of a tile seam.

    2026-11-03 defect: per-face atlas choices made large triangles visible even
    on planar ranch ramps. Point colours interpolate independently of topology.
    """
    H, c = rec["H"], rec["cell"]
    def rgb(k):
        h = PAL[k]
        return np.array([int(h[i:i+2], 16) / 255 for i in (0, 2, 4)])
    field = np.zeros(H.shape + (3,), dtype=np.float32)
    for bi, name in enumerate(land_io.BIOMES):
        field[rec["biome"] == bi] = rgb(STYLE[name]["ground"])
    # A small pure-numpy blur softens path/material edges; it changes COLOUR only.
    path = (rec["matclass"] == land_io.MAT_PATH).astype(float)
    sand = (rec["matclass"] == land_io.MAT_SAND).astype(float)
    for _ in range(3):
        path, sand = nbr_mean8(path), nbr_mean8(sand)
    for bi, name in enumerate(land_io.BIOMES):
        m = rec["biome"] == bi
        st = STYLE[name]
        f = field[m]
        f = f * (1-path[m,None]) + rgb(st["path"]) * path[m,None]
        f = f * (1-sand[m,None]) + rgb(st["sand"]) * sand[m,None]
        field[m] = f
    return field


def sample_field(rec, field, P):
    fx = np.clip((P[:,0]-rec["x0"]) / rec["cell"] - .5, 0, rec["nx"]-1.0001)
    fz = np.clip((P[:,2]-rec["z0"]) / rec["cell"] - .5, 0, rec["nz"]-1.0001)
    i, j = fx.astype(int), fz.astype(int)
    tx, tz = fx-i, fz-j
    if field.ndim == 3:
        tx, tz = tx[:,None], tz[:,None]
    return ((field[j,i]*(1-tx)+field[j,i+1]*tx)*(1-tz)
            +(field[j+1,i]*(1-tx)+field[j+1,i+1]*tx)*tz)


def vertex_paint(P, ctx, cave=False, cave_biome=None):
    rec = ctx["rec"]
    rgb = sample_field(rec, ctx["paint"], P)
    slope = sample_field(rec, ctx["paint_slope"], P)
    x, y, z = P.T
    # Low-frequency variation is continuous across triangles and tile boundaries.
    patch = .5 + .25*np.sin(x/47 + .6*np.sin(z/91)) + .25*np.sin(z/61 + .4*np.cos(x/113))
    shade = .89 + .16*patch
    rgb = np.clip(rgb * shade[:,None], 0, 1)
    ci = np.clip(((x-rec["x0"])/rec["cell"]).astype(int),0,rec["nx"]-1)
    cj = np.clip(((z-rec["z0"])/rec["cell"]).astype(int),0,rec["nz"]-1)
    bio = rec["biome"][cj,ci] if cave_biome is None else np.full(len(P),cave_biome)
    bands = np.searchsorted(ctx["levels"], y)
    cliff = _smoothstep(32, 54, slope)
    # Exposed vertical skirts must also use rock, even below a walkable top.
    top = sample_field(rec, rec["H"], P)
    cliff = np.maximum(cliff, _smoothstep(1, 5, top-y))
    if cave:
        cliff[:] = 1
    for bi, name in enumerate(land_io.BIOMES):
        m = bio == bi
        if not m.any(): continue
        rock = np.array([[int(PAL[k][q:q+2],16)/255 for q in (0,2,4)] for k in STYLE[name]["strata"]])
        col = rock[bands[m] % len(rock)]
        # Keep strata distinguishable but soften their contrast into the rock body.
        col = col*.78 + rock.mean(0)*.22
        rgb[m] = rgb[m]*(1-cliff[m,None]) + col*cliff[m,None]
    # Blender FLOAT_COLOR is linear; glTF round-trip must not darken the palette.
    rgb = np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)
    return np.column_stack([rgb, np.ones(len(P))]).astype(np.float32)


def make_object(name, Pw, T, C, mat, centre, sharp_deg, paint=None):
    Pl = to_bl(Pw - centre)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(Pl))
    me.vertices.foreach_set("co", Pl.astype(np.float32).ravel())
    me.loops.add(len(T) * 3)
    me.loops.foreach_set("vertex_index", T.astype(np.int32).ravel())
    me.polygons.add(len(T))
    me.polygons.foreach_set("loop_start", (np.arange(len(T)) * 3).astype(np.int32))
    me.update(calc_edges=True)
    uv = me.uv_layers.new(name="UVMap")
    cu = np.array([cell_uv(int(i)) for i in range(64)], np.float32)
    uvs = np.repeat(cu[C if paint is None else np.full(len(C), KEY_INDEX["paint_white"])] , 3, axis=0)
    uv.data.foreach_set("uv", uvs.ravel())
    me.materials.append(mat)
    if paint is not None:
        attr = me.color_attributes.new(name="LandPaint", type="FLOAT_COLOR", domain="POINT")
        attr.data.foreach_set("color", paint.ravel())
        me.color_attributes.active_color = attr
    me.validate()
    for p in me.polygons:
        p.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    except Exception as e:  # noqa: BLE001
        print("WARN set_sharp_from_angle", e)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def cave_floor_tiles(vols):
    """Explicit, measured walkable strips at authored floor_path +0.10 studs.

    Voxel remesh/decimation is appropriate for an organic ceiling, not for the
    plane a player stands on. These mitered strips keep the authored 3D slope.
    """
    out = []
    for v in vols:
        if not v.get("floor_path"): continue
        pts = np.array(v["floor_path"],float)
        if len(pts)<2: continue
        # Drop coincident points to keep tangent/miter calculations well-defined.
        keep = np.r_[True,np.linalg.norm(np.diff(pts[:,[0,2]],axis=0),axis=1)>1e-5]
        pts = pts[keep]
        if len(pts)<2: continue
        dirs = np.diff(pts[:,[0,2]],axis=0)
        dirs /= np.linalg.norm(dirs,axis=1)[:,None]
        perp = np.column_stack([-dirs[:,1],dirs[:,0]])
        side = np.vstack([perp[0],perp[:-1]+perp[1:],perp[-1]])
        side /= np.linalg.norm(side,axis=1)[:,None]
        denom = np.r_[1,np.sum(side[1:-1]*perp[1:],axis=1),1]
        width = v.get("floor_width",8)/2
        side *= (width/np.maximum(denom,.5))[:,None]
        P = np.repeat(pts,2,axis=0)
        P[0::2,0] += side[:,0]; P[0::2,2] += side[:,1]
        P[1::2,0] -= side[:,0]; P[1::2,2] -= side[:,1]
        P[:,1] += .10
        F = []
        for j in range(len(pts)-1):
            a=2*j; F.extend([(a,a+1,a+2),(a+1,a+3,a+2)])
        F = np.array(F,np.int64)
        A,B,C=P[F[:,0]],P[F[:,1]],P[F[:,2]]
        flip=np.cross(B-A,C-A)[:,1]<0; F[flip]=F[flip][:,::-1]
        bi=land_io.biome_index(v.get("biome"))
        bi=0 if bi is None else bi
        colour=KEY_INDEX[STYLE[land_io.BIOMES[bi]]["slope"]]
        out.append({"name":"Cave_Floor_"+v["name"],"kind":"cave_floor","P":P,"T":F,
                    "C":np.full(len(F),colour,np.int64),"volumes":[v["name"]],
                    "biome":land_io.BIOMES[bi],"floor_path":pts.tolist(),"floor_width":width*2})
    return out


def build_caves(ctx, args, mat):
    """Inner-shell meshes for each connected group of volumes."""
    import bmesh
    from mathutils import Matrix, Vector
    rec, Hf, fine = ctx["rec"], ctx["Hf"], ctx["fine"]
    vols = rec["volumes"]
    if not vols:
        return []
    # group volumes that touch
    grp = list(range(len(vols)))

    def root(i):
        while grp[i] != i:
            i = grp[i]
        return i
    for i in range(len(vols)):
        for j in range(i + 1, len(vols)):
            pi, pj = np.array(vols[i]["points"]), np.array(vols[j]["points"])
            d = np.min(np.linalg.norm(pi[:, None] - pj[None], axis=2))
            if d < (max(vols[i]["radii"]) + max(vols[j]["radii"])):
                grp[root(j)] = root(i)
    groups = {}
    for i in range(len(vols)):
        groups.setdefault(root(i), []).append(i)
    out = []

    def surf(x, z):
        fx = np.clip((x - fine["x0"]) / fine["s"], 0, Hf.shape[1] - 1.001)
        fz = np.clip((z - fine["z0"]) / fine["s"], 0, Hf.shape[0] - 1.001)
        i0, j0 = fx.astype(int), fz.astype(int)
        tx, tz = fx - i0, fz - j0
        return (Hf[j0, i0] * (1 - tx) * (1 - tz) + Hf[j0, i0 + 1] * tx * (1 - tz)
                + Hf[j0 + 1, i0] * (1 - tx) * tz + Hf[j0 + 1, i0 + 1] * tx * tz)
    for gi, members in groups.items():
        names = [vols[i]["name"] for i in members]
        bm = bmesh.new()
        for i in members:
            v = vols[i]
            pts = [Vector((p[0], -p[2], p[1])) for p in v["points"]]
            for k, p in enumerate(pts):
                bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=v["radii"][k],
                                          matrix=Matrix.Translation(p))
                if k + 1 < len(pts):
                    q = pts[k + 1]
                    d = q - p
                    rot = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
                    m = Matrix.Translation((p + q) / 2) @ rot
                    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=v["radii"][k],
                                          radius2=v["radii"][k + 1], depth=d.length, matrix=m)
        me = bpy.data.meshes.new("cave_src")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("cave_src", me)
        bpy.context.scene.collection.objects.link(ob)
        rm = ob.modifiers.new("R", "REMESH")
        rm.mode = "VOXEL"
        rm.voxel_size = args.cave_voxel
        dm = ob.modifiers.new("D", "DECIMATE")
        dm.decimate_type = "COLLAPSE"
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        m2 = bpy.data.meshes.new_from_object(ev)
        ntri = sum(len(p.vertices) - 2 for p in m2.polygons)
        bpy.data.meshes.remove(m2)
        factor = 1.4
        for _ in range(6):
            dm.ratio = min(1.0, args.cave_tris * factor / max(ntri, 1))
            dg = bpy.context.evaluated_depsgraph_get()
            ev = ob.evaluated_get(dg)
            m2 = bpy.data.meshes.new_from_object(ev)
            bm = bmesh.new()
            bm.from_mesh(m2)
            bmesh.ops.triangulate(bm, faces=bm.faces)
            V = np.array([v.co[:] for v in bm.verts])
            F = np.array([[v.index for v in f.verts] for f in bm.faces])
            bm.free()
            bpy.data.meshes.remove(m2)
            Pw = np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1)  # back to Roblox
            cen = Pw[F].mean(1)
            keep = cen[:, 1] < surf(cen[:, 0], cen[:, 2]) + args.mouth_overlap
            if keep.sum() <= args.cave_tris:
                break
            factor *= 0.9 * args.cave_tris / keep.sum()
        bpy.data.objects.remove(ob)
        F = F[keep][:, ::-1]  # flip: inner shell, normals point into the cave
        used = np.unique(F)
        remap = -np.ones(len(Pw), np.int64)
        remap[used] = np.arange(len(used))
        Pw, F = Pw[used], remap[F]
        c0 = np.array(vols[members[0]]["points"][0])
        bname = vols[members[0]].get("biome")
        bi = land_io.biome_index(bname) if bname else None
        if bi is None:
            ci = int(np.clip((c0[0] - rec["x0"]) // rec["cell"], 0, rec["nx"] - 1))
            cj = int(np.clip((c0[2] - rec["z0"]) // rec["cell"], 0, rec["nz"] - 1))
            bi = int(rec["biome"][cj, ci])
        gk = np.arange(len(Pw), dtype=np.int64) + 10 ** 12
        Pw, F = slice_strata(Pw, F, gk, ctx["levels"], 0.25)
        A_, B_, C_ = Pw[F[:, 0]], Pw[F[:, 1]], Pw[F[:, 2]]
        F = F[np.linalg.norm(np.cross(B_ - A_, C_ - A_), axis=1) > 1e-9]
        C = ctx["col"].faces(Pw, F, cave=True, cave_biome=bi)
        out.append({"name": "Cave_" + "_".join(names), "P": Pw, "T": F, "C": C, "kind": "cave",
                    "volumes": names, "biome": land_io.BIOMES[bi]})
        print("[cave] %s: %d tris (biome %s)" % (out[-1]["name"], len(F), land_io.BIOMES[bi]))
    out += cave_floor_tiles(vols)
    # A connected cavern can cross several authored rooms. Partition only the
    # triangle list when necessary: no geometry changes, each imported mesh <=10k.
    pieces = []
    for t in out:
        if len(t["T"]) <= args.max_tris:
            pieces.append(t); continue
        order = np.argsort(t["P"][t["T"]].mean(1)[:,0],kind="stable")
        for k,start in enumerate(range(0,len(order),args.max_tris)):
            F=t["T"][order[start:start+args.max_tris]]
            used,inv=np.unique(F,return_inverse=True)
            p={**t,"name":t["name"]+"_p%d"%k,"P":t["P"][used],
               "T":inv.reshape(-1,3),"C":t["C"][order[start:start+args.max_tris]]}
            pieces.append(p)
    return pieces


def export_selected(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_yup=True, export_apply=True, export_materials="EXPORT",
                              export_normals=True, export_texcoords=True,
                              export_vertex_color="MATERIAL", export_all_vertex_colors=True)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--terrain", required=True, help="heightfield dir (v2 land_height.npy or v1 height.npy)")
    ap.add_argument("--out", required=True, help="output dir for tile GLBs, manifest, atlas")
    ap.add_argument("--combined", help="combined world-placed GLB path")
    ap.add_argument("--islands", help="design map json with islands{} (v1 biome fallback)")
    ap.add_argument("--format", default="auto", choices=["auto", "v1", "v2"])
    ap.add_argument("--lift", type=float, default=None, help="add to heights (v1 default: terrain lift 8; v2: 0)")
    ap.add_argument("--surface-offset", type=float, default=None,
                    help="added to heights only (v1 default 2: voxel terrain rendered 2 studs high and props sit there; v2 0)")
    ap.add_argument("--tile", type=float, default=128.0)
    ap.add_argument("--refine", type=int, default=2, help="fine vertices per coarse cell")
    ap.add_argument("--max-slope", type=float, default=45.0)
    ap.add_argument("--max-error", type=float, default=0.12, help="RTIN error on locked (walkable) ground")
    ap.add_argument("--loose-error", type=float, default=0.6, help="RTIN error on free (non-walkable) ground")
    ap.add_argument("--max-tris", type=int, default=10000)
    ap.add_argument("--min-tile-seg", type=int, default=16)
    ap.add_argument("--smooth-iters", type=int, default=3)
    ap.add_argument("--near-clamp", type=float, default=0.3)
    ap.add_argument("--shelf", type=float, default=6.0, help="land continues this far under the sea")
    ap.add_argument("--skirt-extra", type=float, default=4.0)
    ap.add_argument("--strata-edge-deg", type=float, default=30.0)
    ap.add_argument("--sharp-deg", type=float, default=55.0)
    ap.add_argument("--cave-voxel", type=float, default=1.6)
    ap.add_argument("--cave-tris", type=int, default=5500, help="before strata slicing (slicing adds ~40%%)")
    ap.add_argument("--mouth-overlap", type=float, default=1.0)
    ap.add_argument("--no-caves", action="store_true")
    ap.add_argument("--painted-ground", action="store_true", help="continuous world-space vertex paint, broad patches and blended paths")
    ap.add_argument("--paint-spacing", type=float, default=32.0, help="maximum sample-grid spacing for broad painted patches (studs)")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    force = set()
    for attempt in range(4):
        tiles, ctx = build(args, frozenset(force))
        over = [t["name"] for t in tiles if len(t["T"]) > args.max_tris]
        if not over:
            break
        print("[split] re-running with %d over-budget tiles split: %s" % (len(over), over[:8]))
        force |= set(over)
    atlas_path = os.path.abspath(os.path.join(args.out, "LandAtlas.png"))
    palette = write_atlas(atlas_path)
    mat = make_material(atlas_path, args.painted_ground)
    if args.painted_ground:
        ctx["paint"] = painted_field(ctx["rec"])
        ctx["paint_slope"] = land_io.slope_deg(ctx["rec"]["H"],ctx["rec"]["cell"])
    if not args.no_caves:
        tiles += build_caves(ctx, args, mat)
    rec = ctx["rec"]
    entries, objs = [], []
    for t in tiles:
        lo, hi = t["P"].min(0), t["P"].max(0)
        c = (lo + hi) / 2
        paint = vertex_paint(t["P"], ctx, cave=t["kind"] == "cave",
                             cave_biome=land_io.biome_index(t.get("biome"))) if args.painted_ground else None
        ob = make_object(t["name"], t["P"], t["T"], t["C"], mat, c, args.sharp_deg, paint)
        path = os.path.join(args.out, t["name"] + ".glb")
        export_selected(path, [ob])
        ob.location = tuple(to_bl(c[None])[0])
        objs.append(ob)
        used = np.unique(t["C"])
        entries.append({
            "name": t["name"], "kind": t["kind"], "path": os.path.relpath(path, os.getcwd()),
            "tris": int(len(t["T"])), "verts": int(len(t["P"])),
            "centre_roblox": [round(float(v), 4) for v in c],
            "size_roblox": [round(float(v), 4) for v in (hi - lo)],
            "bounds_roblox": {"min": [round(float(v), 4) for v in lo], "max": [round(float(v), 4) for v in hi]},
            "colours": [PAL_KEYS[i] for i in used],
            **({"volumes": t["volumes"], "biome": t["biome"]} if t["kind"] != "land" else {}),
            **({"floor_path":t["floor_path"],"floor_width":t["floor_width"]} if "floor_path" in t else {}),
        })
    if args.combined:
        os.makedirs(os.path.dirname(os.path.abspath(args.combined)), exist_ok=True)
        export_selected(args.combined, objs)
    land = [e for e in entries if e["kind"] == "land"]
    tr = [e["tris"] for e in land]
    man = {
        "generator": os.path.abspath(__file__),
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "heightfield": {"dir": rec["dir"], "format": rec["format"], "cell": rec["cell"],
                        "x0": rec["x0"], "z0": rec["z0"], "nx": rec["nx"], "nz": rec["nz"],
                        "sea_world": rec["sea"], "lift": rec["lift"], "surface_offset": rec["surface_offset"],
                        "biome_source": rec["biome_source"], "notes": rec["notes"],
                        "islands": args.islands},
        "axes": "Roblox = (blender_x, blender_z, -blender_y); centre_roblox / size_roblox are Roblox axes, studs. "
                "Each tile GLB has its origin at its bbox centre. Place each MeshPart at centre_roblox; "
                "Studio's importer rotates meshes 180 deg about Y, so set the CFrame from these numbers.",
        "params": {k: v for k, v in vars(args).items()},
        "atlas": os.path.relpath(atlas_path, os.getcwd()),
        "paint_note": ("glTF COLOR_0 carries world-space LandPaint; white atlas cell multiplies it. Keep Ignore Vertex Colors OFF in Studio." if args.painted_ground else "legacy per-face palette atlas"),
        "atlas_note": "ONE atlas shared by every tile and cave. It attaches to nothing on its own: "
                      "upload it as an Image and set TextureID (or a SurfaceAppearance ColorMap) on EVERY MeshPart.",
        "palette": palette,
        "ids": {"modelId": None, "meshIds": {}, "textureImageId": None,
                "note": "fill after upload: modelId (publish), meshId per tile (read in Studio, pass as STRING), image id of LandAtlas.png"},
        "collision_note": "Mesh collision is ON by default and hull-approximated. Set CollisionFidelity = "
                          "PreciseConvexDecomposition on land tiles and verify with ray/walk tests in Studio; "
                          "cave shells are concave inner surfaces and need the same or invisible collision parts.",
        "summary": {"land_tiles": len(land), "caves": len(entries) - len(land),
                    "tris_min": min(tr) if tr else 0, "tris_max": max(tr) if tr else 0,
                    "tris_total_land": int(sum(tr)),
                    "tris_total_caves": int(sum(e["tris"] for e in entries if e["kind"] != "land")),
                    "skirt_y": ctx["skirt_y"], **ctx["stats"]},
        "tiles": entries,
    }
    mp = os.path.join(args.out, "manifest.json")
    json.dump(man, open(mp, "w"), indent=1)
    print("[done] %d land tiles (tris min %d max %d total %d), %d caves, %.1fs -> %s"
          % (len(land), man["summary"]["tris_min"], man["summary"]["tris_max"],
             man["summary"]["tris_total_land"], man["summary"]["caves"], time.time() - ctx["t0"], mp))


if IN_BLENDER and __name__ == "__main__":
    av = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    main(av)
