import copy
import json
import os
import subprocess
import sys
import tempfile
import zipfile

DOOR_SIGN = 1

DOOR_CENTERS_OBJ = {
    "xp": [7.305, -0.10, -7.295],
    "xn": [7.315, -0.09, -7.285],
}

REMOVE_INT_MATS = {"stainless", "front_black", "yellow"}


def verify_mtl_map_kd(mtl_text):
    cur = None
    has_map = {}
    for line in mtl_text.splitlines():
        s = line.strip()
        if s.startswith("newmtl "):
            cur = s.split(None, 1)[1]
            has_map[cur] = False
        elif s.startswith("map_Kd ") and cur is not None:
            if s.split(None, 1)[1].strip() == "aoimori703-atlas.png":
                has_map[cur] = True
    missing = [k for k, v in has_map.items() if not v]
    return missing, len(has_map)


def build_interior_doors_obj(obj_text):
    lines = obj_text.splitlines()
    verts = []
    out = []
    cur_obj = ""
    cur_mat = "NONE"
    removed_faces = 0
    removed_mats = {}

    door_bands_obj = []
    for side_key, centers in DOOR_CENTERS_OBJ.items():
        ordered = sorted(enumerate(centers, start=1), key=lambda kv: kv[1])
        for dnum, cz in ordered:
            door_bands_obj.append((side_key, dnum, cz))

    def in_any_door_z(z):
        return any(abs(z - cz) <= 0.72 for _, _, cz in door_bands_obj)

    for line in lines:
        if line.startswith("o "):
            cur_obj = line[2:].strip()
            out.append(line)
        elif line.startswith("usemtl "):
            cur_mat = line[7:].strip()
            out.append(line)
        elif line.startswith("v "):
            p = line.split()
            if len(p) >= 4:
                verts.append((float(p[1]), float(p[2]), float(p[3])))
            out.append(line)
        elif line.startswith("f ") and cur_obj == "aoimori703_interior" and cur_mat in REMOVE_INT_MATS:
            zs, xs = [], []
            for tok in line.split()[1:]:
                vi = int(tok.split("/")[0])
                if 1 <= vi <= len(verts):
                    vx, _, vz = verts[vi - 1]
                    xs.append(vx)
                    zs.append(vz)
            if zs and xs and abs(sum(xs) / len(xs)) >= 1.15 and in_any_door_z(sum(zs) / len(zs)):
                removed_faces += 1
                removed_mats[cur_mat] = removed_mats.get(cur_mat, 0) + 1
                continue
            out.append(line)
        else:
            out.append(line)

    print(f"INTERIOR LEGACY REMOVED: faces={removed_faces}, mats={removed_mats}", flush=True)
    if removed_faces == 0:
        print("ERROR: no legacy interior door faces matched for removal.", flush=True)
        sys.exit(1)

    v_offset = len(verts)
    vert_lines = []
    face_blocks = []
    door_names = []

    def append_box_to_door(door_blocks, x0, x1, y0, y1, z0, z1, mat):
        nonlocal v_offset
        pts = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        for x, y, z in pts:
            vert_lines.append(f"v {x:.4f} {y:.4f} {z:.4f}")
        door_blocks.append(f"usemtl {mat}")
        quads = [
            (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
            (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5),
        ]
        for q in quads:
            idxs = " ".join(str(v_offset + i + 1) for i in q)
            door_blocks.append(f"f {idxs}")
        v_offset += 8

    for side_key, centers in DOOR_CENTERS_OBJ.items():
        is_xp = (side_key == "xp")
        ordered = sorted(enumerate(centers, start=1), key=lambda kv: kv[1])
        sx0, sx1 = (1.235, 1.245) if is_xp else (-1.245, -1.235)
        fx0, fx1 = (1.231, 1.235) if is_xp else (-1.235, -1.231)
        for dnum, cz in ordered:
            leaves = [
                ("a", cz - 0.625, cz, cz - 0.015, cz),
                ("b", cz, cz + 0.625, cz, cz + 0.015),
            ]
            for ltag, z0, z1, yz0, yz1 in leaves:
                dname = f"door_{side_key}_{dnum}_{ltag}_int"
                door_names.append(dname)
                blk = [f"o {dname}"]
                append_box_to_door(blk, sx0, sx1, 1.04, 2.22, z0, z1, "stainless")
                append_box_to_door(blk, sx0, sx1, 2.91, 2.99, z0, z1, "stainless")
                w0, w1 = (z0 + 0.08, z1 - 0.08)
                if w1 > w0:
                    append_box_to_door(blk, sx0, sx1, 2.22, 2.91, z0, w0, "stainless")
                    append_box_to_door(blk, sx0, sx1, 2.22, 2.91, w1, z1, "stainless")
                append_box_to_door(blk, fx0, fx1, 2.22, 2.26, z0 + 0.06, z1 - 0.06, "front_black")
                append_box_to_door(blk, fx0, fx1, 2.87, 2.91, z0 + 0.06, z1 - 0.06, "front_black")
                append_box_to_door(blk, fx0, fx1, 1.04, 2.99, yz0, yz1, "yellow")
                face_blocks.extend(blk)

    out.extend(vert_lines)
    out.extend(face_blocks)
    return "\n".join(out) + "\n", door_names


def update_properties_json(props_text, door_names):
    data = json.loads(props_text)
    parts = data.get("parts", [])
    base_part = parts[0] if parts else {"condition": "NORMAL", "type": "NORMAL", "renderStage": "EXTERIOR"}
    existing_names = {n for p in parts for n in p.get("names", [])}

    for name in door_names:
        if name in existing_names:
            continue
        p = copy.deepcopy(base_part)
        p["names"] = [name]
        p["condition"] = "NORMAL"
        p["type"] = "NORMAL"
        p["doorAnimationType"] = "STANDARD"
        p["doorXMultiplier"] = 0
        if name.endswith("_ext"):
            p["renderStage"] = "EXTERIOR"
        elif name.endswith("_int"): p["renderStage"] = "EXTERIOR"
        if "_a_" in name:
            p["doorZMultiplier"] = -10.5 * DOOR_SIGN
        elif "_b_" in name:
            p["doorZMultiplier"] = 10.5 * DOOR_SIGN
        parts.append(p)

    data["parts"] = parts
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def main():
    repo_root = os.path.dirname(os.path.abspath(__file__))
    v60_zip = os.path.join(repo_root, "dist", "aoimori703-pack-v60.zip")
    v66_zip = os.path.join(repo_root, "dist", "aoimori703-pack-v66.zip")
    blender_exe = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
    blender_script = os.path.join(repo_root, "blender-fix-v61.py")

    if not os.path.isfile(v60_zip):
        print(f"ERROR: v60 zip not found: {v60_zip}")
        sys.exit(1)
    if os.path.exists(v66_zip):
        print(f"ERROR: {v66_zip} already exists. Refusing to overwrite.")
        sys.exit(1)

    temp_dir = tempfile.mkdtemp(prefix="aoimori703_v66_")
    extract_dir = os.path.join(temp_dir, "v60")
    os.makedirs(extract_dir, exist_ok=True)
    with zipfile.ZipFile(v60_zip, "r") as zf:
        zf.extractall(extract_dir)

    obj_rel = "assets/mtr/aoimori703/aoimori703.obj"
    mtl_rel = "assets/mtr/aoimori703/aoimori703.mtl"
    props_rel = "assets/mtr/aoimori703/properties_81effc7f.json"

    in_obj = os.path.join(extract_dir, *obj_rel.split("/"))
    in_mtl = os.path.join(extract_dir, *mtl_rel.split("/"))
    in_props = os.path.join(extract_dir, *props_rel.split("/"))
    out_obj = os.path.join(temp_dir, "aoimori703_v66.obj")

    with open(in_mtl, "r", encoding="utf-8", errors="replace") as f:
        missing_mtl, total_mtl = verify_mtl_map_kd(f.read())
    if missing_mtl:
        print(f"ERROR: MTL missing map_Kd aoimori703-atlas.png: {missing_mtl}")
        sys.exit(1)
    print(f"MTL OK: all {total_mtl} materials have map_Kd aoimori703-atlas.png")

    cmd = [
        blender_exe,
        "--background",
        "--python-exit-code", "1",
        "--python", blender_script,
        "--",
        in_obj,
        out_obj,
    ]
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0 or not os.path.isfile(out_obj):
        print(f"ERROR: Blender failed (rc={res.returncode}, out_obj_exists={os.path.isfile(out_obj)})")
        sys.exit(res.returncode if res.returncode != 0 else 1)

    with open(out_obj, "r", encoding="utf-8", errors="replace") as f:
        obj_v64, _ = build_interior_doors_obj(f.read())

    obj_names = {l[2:].strip() for l in obj_v64.splitlines() if l.startswith("o ")}
    all_24_doors = [f"door_{s}_{n}_{l}_{t}" for s in ("xp", "xn") for n in (1, 2, 3) for l in ("a", "b") for t in ("ext", "int")]
    missing_obj = [n for n in all_24_doors if n not in obj_names]
    if missing_obj:
        print(f"ERROR: doors missing in OBJ o-lines: {missing_obj}")
        sys.exit(1)

    with open(in_props, "r", encoding="utf-8") as f:
        props_v64 = update_properties_json(f.read(), all_24_doors)

    props_data = json.loads(props_v64)
    prop_names = {n for p in props_data.get("parts", []) for n in p.get("names", [])}
    missing_prop = [n for n in all_24_doors if n not in prop_names]
    if missing_prop:
        print(f"ERROR: doors missing in properties JSON: {missing_prop}")
        sys.exit(1)

    with zipfile.ZipFile(v60_zip, "r") as zin, zipfile.ZipFile(v66_zip, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            norm = item.filename.replace("\\", "/")
            if norm == obj_rel:
                zout.writestr(item, obj_v64.encode("utf-8"))
            elif norm == props_rel:
                zout.writestr(item, props_v64.encode("utf-8"))
            else:
                zout.writestr(item, zin.read(item.filename))

    print(f"SUCCESS: created {v66_zip} (verified 24 doors in OBJ & properties)")


if __name__ == "__main__":
    main()
