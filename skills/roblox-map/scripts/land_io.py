"""Shared loader for heightfield_to_mesh.py and verify_land_mesh.py.

Reads either heightfield format into ONE normalised record, so the mesh builder and
its verifier can never disagree about where the ground is:

  v2 (preferred)  <dir>/land_height.npy   world-Y per cell, NaN / below-sea = no land
                  <dir>/land_meta.json    cell size, origin x/z, sea level, biome map
                  <dir>/volumes.json      closed cave / tunnel volumes (optional)
  v1 (fallback)   <dir>/height.npy        SPEC-space height (lift NOT applied)
                  <dir>/material.npy, masks.npz, terrain.json (grid, tide, caves)

v1 heights are in spec space: world Y = h + lift (volume.lift, 8) and the voxel terrain
rendered ~2 studs ABOVE the heightfield, so every v1 prop was placed at h + 2 + lift.
The v1 loader therefore defaults to surface offset +2 so the mesh lands where the props
already stand. Both are arguments and both are written into the manifest.

Pure numpy (no scipy) so it runs inside Blender's Python too.
"""
import json
import math
import os
import struct
import zlib

import numpy as np

BIOMES = ["Ranch", "Meadow", "Reef", "Frost", "Grotto", "Sky"]
ALIASES = {
    "ranch": "Ranch", "hub": "Ranch", "spawn": "Ranch",
    "meadow": "Meadow", "moss": "Meadow",
    "reef": "Reef", "canyon": "Reef", "dustycanyon": "Reef", "dusty": "Reef", "dryreef": "Reef",
    "frost": "Frost", "frostpeak": "Frost", "ice": "Frost",
    "grotto": "Grotto", "glowgrotto": "Grotto", "glow": "Grotto",
    "sky": "Sky", "skyisles": "Sky", "skyisle": "Sky",
}
MAT_NORMAL, MAT_SAND, MAT_PATH = 0, 1, 2
SAND_NAMES = {"sand", "beach"}
PATH_NAMES = {"ground", "mud", "cobblestone", "woodplanks", "path", "dirt", "pavement"}


def biome_index(name):
    if name is None:
        return None
    key = "".join(ch for ch in str(name).lower() if ch.isalnum())
    for k, v in ALIASES.items():
        if key == k or key.startswith(k):
            return BIOMES.index(v)
    return None


def _first(d, *keys, default=None):
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def _load_grid(ref, base):
    """A per-cell map may be inline (nested list) or a file name (.npy / .npz key)."""
    if ref is None:
        return None
    if isinstance(ref, list):
        return np.asarray(ref)
    if isinstance(ref, dict) and "file" in ref:
        ref = ref["file"]
    p = ref if os.path.isabs(ref) else os.path.join(base, ref)
    if p.endswith(".npz"):
        z = np.load(p)
        return z[list(z.keys())[0]]
    return np.load(p)


def _biome_from_islands(X, Z, islands):
    """Nearest island by normalised ellipse distance. islands: {name: {center, radius}}."""
    best = np.full(X.shape, np.inf)
    out = np.zeros(X.shape, np.int16)
    for name, isl in islands.items():
        bi = biome_index(name)
        if bi is None:
            continue
        cx, cz = isl["center"]
        r = isl.get("radius", [300, 300])
        rx, rz = (r, r) if not isinstance(r, list) else r
        d = np.hypot((X - cx) / rx, (Z - cz) / rz)
        m = d < best
        best[m] = d[m]
        out[m] = bi
    return out


def _find_islands(terrain_dir, explicit):
    cands = [explicit] if explicit else []
    g = os.path.abspath(os.path.join(terrain_dir, "..", "..", ".."))
    cands.append(os.path.join(g, "design", "map.json"))
    for c in cands:
        if c and os.path.exists(c):
            d = json.load(open(c))
            if isinstance(d.get("islands"), dict):
                return d["islands"], c
    return None, None


def _volumes_norm(raw, lift=0.0):
    """Normalise cave volumes to capsule chains {name, radius, points[[x,y,z]]} in world Y.

    Accepts: {"volumes": [...]}, a bare list, or v1 "caves". Each entry may be a chain
    (points + radius, the FillBall-along-a-polyline shape the voxel build carved), or a
    sphere / ellipsoid (center + radius) which becomes a one-point chain."""
    if raw is None:
        return []
    items = raw.get("volumes", raw.get("caves", [])) if isinstance(raw, dict) else raw
    out = []
    for i, v in enumerate(items):
        name = v.get("name", "Volume%d" % i)
        if "points" in v:
            r = v.get("radius", 8)
            pts = [[float(p[0]), float(p[1]) + lift, float(p[2])] for p in v["points"]]
            radii = v.get("radii") or [float(r if not isinstance(r, list) else max(r))] * len(pts)
        elif "center" in v or "centre" in v:
            c = v.get("center", v.get("centre"))
            r = v.get("radius", 8)
            r = float(max(r) if isinstance(r, list) else r)
            pts, radii = [[c[0], c[1] + lift, c[2]]], [r]
        else:
            print("WARN volume %s has no points/center, skipped: keys %s" % (name, list(v)))
            continue
        row = {"name": name, "points": pts, "radii": [float(x) for x in radii],
               "biome": v.get("biome"), "kind": v.get("kind", v.get("type", "tube"))}
        # 2026-11-03: a cave is a separate floor below the heightfield's roof.
        # Keep the authored 3D walking path; losing it made verification sample
        # only roofs while the actual cave floor remained unmeasured.
        if v.get("floor_path"):
            row["floor_path"] = [[float(p[0]),float(p[1])+lift,float(p[2])] for p in v["floor_path"]]
            row["floor_width"] = float(v.get("floor_width",8))
        for key in ("portals","portal_open_length","minimum_clear_width","minimum_clear_height"):
            if key in v: row[key] = v[key]
        out.append(row)
    return out


def load(terrain_dir, islands_path=None, lift=None, surface_offset=None, fmt="auto"):
    """Return the normalised heightfield record (all heights WORLD Y, studs)."""
    v2 = os.path.join(terrain_dir, "land_height.npy")
    use_v2 = fmt == "v2" or (fmt == "auto" and os.path.exists(v2))
    rec = {"dir": os.path.abspath(terrain_dir), "notes": []}
    if use_v2:
        meta = json.load(open(os.path.join(terrain_dir, "land_meta.json")))
        files = meta.get("files", {}) if isinstance(meta.get("files"), dict) else {}
        hp = os.path.join(terrain_dir, files.get("height", "land_height.npy"))
        H = np.load(hp).astype(np.float64)
        grid = meta.get("grid", meta)
        cell = float(_first(grid, "cell", "cell_size", "cellSize", "voxel", "res", default=4.0))
        org = _first(grid, "origin_x0_z0", "origin", "origin_xz", default=None)
        if org is not None:
            ox, oz = float(org[0]), float(org[-1])
        else:
            ox = float(_first(grid, "x0", "origin_x", "originX"))
            oz = float(_first(grid, "z0", "origin_z", "originZ"))
        conv = str(_first(grid, "origin_is", "originIs", "origin_at", default="corner")).lower()
        if conv.startswith("cent"):
            ox, oz = ox - cell / 2, oz - cell / 2
        rec["notes"].append("v2 origin read as cell %s" % ("centre" if conv.startswith("cent") else "corner"))
        sea = float(_first(meta, "water_surface_world_y", "sea_level", "seaLevel", "sea", "water_level", default=0.0))
        lift_v = 0.0 if lift is None else float(lift)
        off = 0.0 if surface_offset is None else float(surface_offset)
        # biome map: file + legend (dict index->name, 0 = open sea) or list
        bref = files.get("biome") or _first(meta, "biome", "biome_map", "biomeMap", "biome_file")
        names = _first(meta, "biome_names", "biomeNames", "legend", "biome_legend", "biomes")
        B = _load_grid(bref, terrain_dir) if isinstance(bref, (str, dict)) else None
        if B is None and os.path.exists(os.path.join(terrain_dir, "land_biome.npy")):
            B = np.load(os.path.join(terrain_dir, "land_biome.npy"))
        mref = files.get("material") or _first(meta, "material", "material_map", "material_file")
        M = _load_grid(mref, terrain_dir) if isinstance(mref, (str, dict)) else None
        mn = _first(meta, "material_names", "materials", default=[])
        if isinstance(mn, dict):
            mnames = [""] * (max(int(k) for k in mn) + 1)
            for k2, v2 in mn.items():
                mnames[int(k2)] = v2
        else:
            mnames = mn
        # inland water surfaces: per-cell world Y grid (NaN = none), or a list of {y, mask}
        wref = files.get("water") or _first(meta, "water_y", "water", "water_file", "water_mask")
        W = None
        if isinstance(wref, (str, dict)):
            W = _load_grid(wref, terrain_dir).astype(np.float64)
            if W.dtype == bool or np.nanmax(W) <= 1.0 and "mask" in str(wref):
                W = np.where(W > 0, sea, np.nan)
        surfs = _first(meta, "water_surfaces", "waterSurfaces", "lakes")
        if isinstance(surfs, list):
            W = np.full(H.shape, np.nan) if W is None else W
            for wsf in surfs:
                if not isinstance(wsf, dict) or "y" not in wsf:
                    continue
                mk = wsf.get("mask") or wsf.get("file")
                if mk is not None:
                    m = _load_grid(mk, terrain_dir).astype(bool)
                    W[m] = np.fmax(W[m], float(wsf["y"]))
        rec["water_y"] = W
        if W is None:
            rec["notes"].append("v2: no inland water surfaces listed (lake/river beds = plain land)")
        vol_raw = None
        vp = os.path.join(terrain_dir, "volumes.json")
        if os.path.exists(vp):
            vol_raw = json.load(open(vp))
        else:
            rec["notes"].append("v2: volumes.json missing - no caves")
        rec["format"] = "v2"
        rec["meta_keys"] = sorted(meta.keys())
        rec["land_rule"] = meta.get("land_rule")
    else:
        t = json.load(open(os.path.join(terrain_dir, "terrain.json")))
        H = np.load(os.path.join(terrain_dir, "height.npy")).astype(np.float64)
        g = t["grid"]
        cell, ox, oz = float(g["voxel"]), float(g["x0"]), float(g["z0"])
        lift_v = float(t.get("lift", 8.0) if lift is None else lift)
        off = 2.0 if surface_offset is None else float(surface_offset)
        sea = float(t["tide"]["high"])
        M = np.load(os.path.join(terrain_dir, "material.npy"))
        mnames = t.get("materials", [])
        B, names = None, None
        vol_raw = {"caves": t.get("caves", [])}
        mk = os.path.join(terrain_dir, "masks.npz")
        rec["path_mask"] = np.load(mk)["path"] if os.path.exists(mk) else None
        rec["format"] = "v1"
        rec["notes"].append("v1: world Y = h + lift %.1f + surface offset %.1f (props were placed at h+2+lift)"
                            % (lift_v, off))
    nz, nx = H.shape
    xs = ox + (np.arange(nx) + 0.5) * cell
    zs = oz + (np.arange(nz) + 0.5) * cell
    X, Z = np.meshgrid(xs, zs)
    sea_w = sea + lift_v
    nan = ~np.isfinite(H)
    Hw = H + lift_v + off
    floor = sea_w - 30.0
    Hw[nan] = floor
    Hw = np.maximum(Hw, floor)  # "a value below the sea" for no land: clamp to a common floor
    # biome
    if B is not None:
        B = np.asarray(B)
        if B.dtype.kind in "US":
            Bi = np.vectorize(lambda s: biome_index(s) if biome_index(s) is not None else 0)(B)
        elif names:
            if isinstance(names, dict):
                nl = [None] * (max(int(k) for k in names) + 1)
                for k2, v2 in names.items():
                    nl[int(k2)] = v2
                names = nl
            lut = np.array([biome_index(n) if biome_index(n) is not None else 0 for n in names] + [0])
            Bi = lut[np.clip(B.astype(int), 0, len(lut) - 1)]
        else:
            Bi = np.clip(B.astype(int), 0, len(BIOMES) - 1)
            rec["notes"].append("WARN biome map has no legend; read as indices into %s" % BIOMES)
        rec["biome_source"] = "heightfield biome map"
        if rec["format"] == "v2":
            rec["landmask"] = np.asarray(B) > 0   # biome 0 = open sea floor
    else:
        isl, src = _find_islands(terrain_dir, islands_path)
        if isl is None:
            raise SystemExit("no biome map in the heightfield and no islands json (pass --islands design/map.json)")
        Bi = _biome_from_islands(X, Z, isl)
        rec["biome_source"] = "nearest island ellipse from %s" % src
    # material class
    mc = np.zeros(H.shape, np.int8)
    if M is not None and len(mnames):
        lut = np.zeros(max(256, len(mnames) + 1), np.int8)
        for i, n in enumerate(mnames):
            k = str(n).lower()
            lut[i] = MAT_SAND if k in SAND_NAMES else MAT_PATH if k in PATH_NAMES else MAT_NORMAL
        mc = lut[np.clip(M.astype(int), 0, len(lut) - 1)]
    if rec.get("path_mask") is not None:
        mc[rec["path_mask"].astype(bool)] = MAT_PATH
    if rec.get("landmask") is None:
        rec["landmask"] = Hw > sea_w - 6.0
    rec.setdefault("water_y", None)
    rec.update(H=Hw, cell=cell, x0=ox, z0=oz, nx=nx, nz=nz, sea=sea_w, floor=floor,
               lift=lift_v, surface_offset=off, biome=Bi.astype(np.int16), matclass=mc,
               volumes=_volumes_norm(vol_raw, lift=lift_v))
    return rec


def slope_deg(H, cell):
    gz, gx = np.gradient(H, cell)
    return np.degrees(np.arctan(np.hypot(gx, gz)))


def water_level(rec):
    """Per-cell water surface: the sea everywhere, raised to any inland water surface."""
    w = np.full(rec["H"].shape, rec["sea"])
    if rec.get("water_y") is not None:
        w = np.fmax(w, rec["water_y"])
    return w


def walkable_mask(rec, max_slope=45.0):
    """THE gameplay contract: slope < max_slope (central differences, the way terrain.py
    measures it), island land, and above the water (sea or an inland water surface)."""
    return ((slope_deg(rec["H"], rec["cell"]) < max_slope) & rec["landmask"]
            & (rec["H"] > water_level(rec)))


def bilinear(rec, x, z):
    """Heightfield surface at world (x, z): bilinear between cell centres."""
    c = rec["cell"]
    fx = (np.asarray(x) - rec["x0"]) / c - 0.5
    fz = (np.asarray(z) - rec["z0"]) / c - 0.5
    i0 = np.clip(np.floor(fx).astype(int), 0, rec["nx"] - 2)
    j0 = np.clip(np.floor(fz).astype(int), 0, rec["nz"] - 2)
    tx, tz = np.clip(fx - i0, 0, 1), np.clip(fz - j0, 0, 1)
    H = rec["H"]
    return (H[j0, i0] * (1 - tx) * (1 - tz) + H[j0, i0 + 1] * tx * (1 - tz)
            + H[j0 + 1, i0] * (1 - tx) * tz + H[j0 + 1, i0 + 1] * tx * tz)


# ------------------------------------------------------------------ png (no PIL in Blender)
def write_png(path, rgb_rows_top_first):
    a = np.asarray(rgb_rows_top_first, np.uint8)
    h, w, _ = a.shape
    raw = b"".join(b"\x00" + a[y].tobytes() for y in range(h))

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def read_png_rgb(data):
    """Minimal PNG reader (8-bit RGB/RGBA, filters 0-4) for checking the exported atlas."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    p, idat, w = 8, b"", 0
    while p < len(data):
        n = struct.unpack(">I", data[p:p + 4])[0]
        t = data[p + 4:p + 8]
        d = data[p + 8:p + 8 + n]
        if t == b"IHDR":
            w, h, bd, ct = struct.unpack(">IIBB", d[:10])
        elif t == b"IDAT":
            idat += d
        p += 12 + n
    ch = {2: 3, 6: 4}[ct]
    raw = zlib.decompress(idat)
    stride = w * ch
    out = np.zeros((h, stride), np.int32)
    prev = np.zeros(stride, np.int32)
    i = 0
    for y in range(h):
        f = raw[i]
        line = np.frombuffer(raw[i + 1:i + 1 + stride], np.uint8).astype(np.int32)
        i += 1 + stride
        cur = np.zeros(stride, np.int32)
        for x in range(stride):
            a = cur[x - ch] if x >= ch else 0
            b = prev[x]
            c = prev[x - ch] if x >= ch else 0
            if f == 0:
                v = line[x]
            elif f == 1:
                v = line[x] + a
            elif f == 2:
                v = line[x] + b
            elif f == 3:
                v = line[x] + (a + b) // 2
            else:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                v = line[x] + pr
            cur[x] = v & 255
        out[y] = cur
        prev = cur
    return out.reshape(h, w, ch)[:, :, :3].astype(np.uint8)
