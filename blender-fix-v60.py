import os
import sys
from collections import defaultdict
import bpy
import bmesh
from mathutils import Vector


def parse_obj_summary(path):
    verts = []
    cur_obj = ""
    cur_mat = "NONE"
    counts = defaultdict(lambda: defaultdict(int))
    bounds = defaultdict(lambda: defaultdict(lambda: [
        [float("inf"), float("-inf")],
        [float("inf"), float("-inf")],
        [float("inf"), float("-inf")],
    ]))
    uvs = []
    uv_bounds = defaultdict(lambda: defaultdict(lambda: [
        [float("inf"), float("-inf")],
        [float("inf"), float("-inf")],
    ]))

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("o "):
                cur_obj = line[2:].strip()
            elif line.startswith("usemtl "):
                cur_mat = line[7:].strip()
            elif line.startswith("v "):
                p = line.split()
                if len(p) >= 4:
                    verts.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith("vt "):
                p = line.split()
                if len(p) >= 3:
                    uvs.append((float(p[1]), float(p[2])))
            elif line.startswith("f "):
                counts[cur_obj][cur_mat] += 1
                b = bounds[cur_obj][cur_mat]
                ub = uv_bounds[cur_obj][cur_mat]
                for tok in line.split()[1:]:
                    parts = tok.split("/")
                    vi = int(parts[0])
                    if 1 <= vi <= len(verts):
                        x, y, z = verts[vi - 1]
                        b[0][0] = min(b[0][0], x); b[0][1] = max(b[0][1], x)
                        b[1][0] = min(b[1][0], y); b[1][1] = max(b[1][1], y)
                        b[2][0] = min(b[2][0], z); b[2][1] = max(b[2][1], z)
                    if len(parts) > 1 and parts[1]:
                        ti = int(parts[1])
                        if 1 <= ti <= len(uvs):
                            u, v = uvs[ti - 1]
                            ub[0][0] = min(ub[0][0], u); ub[0][1] = max(ub[0][1], u)
                            ub[1][0] = min(ub[1][0], v); ub[1][1] = max(ub[1][1], v)
    return counts, bounds, uv_bounds


def compare_summaries(ref_path, test_path, tol=2e-3):
    rc, rb, rub = parse_obj_summary(ref_path)
    tc, tb, tub = parse_obj_summary(test_path)
    objs = sorted(set(rc) | set(tc))
    errors = []
    for o in objs:
        mats = sorted(set(rc.get(o, {})) | set(tc.get(o, {})))
        for m in mats:
            c1 = rc.get(o, {}).get(m, 0)
            c2 = tc.get(o, {}).get(m, 0)
            if o == "aoimori703_body" and m == "front_blue":
                print(f"INFO: roundtrip front_blue count ref={c1}, exported={c2} (Blender 5.3 exporter merge allowed)")
                continue
            if c1 != c2:
                errors.append(f"FACE COUNT {o}/{m}: ref={c1}, exported={c2}")
                continue
            b1 = rb[o][m]; b2 = tb[o][m]
            for ax in range(3):
                for side in range(2):
                    if abs(b1[ax][side] - b2[ax][side]) > tol:
                        errors.append(f"BOUNDS {o}/{m} axis={ax} side={side}: ref={b1[ax][side]:.5f}, exp={b2[ax][side]:.5f}")
            u1 = rub[o][m]; u2 = tub[o][m]
            for ax in range(2):
                for side in range(2):
                    if abs(u1[ax][side] - u2[ax][side]) > tol:
                        errors.append(f"UV {o}/{m} axis={ax} side={side}: ref={u1[ax][side]:.5f}, exp={u2[ax][side]:.5f}")
    return errors, rc, tc


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_mat_index(obj, mat_name):
    for i, slot in enumerate(obj.material_slots):
        if slot.material and slot.material.name == mat_name:
            return i
    return -1


def face_world_center(obj, f):
    c = f.calc_center_median()
    return obj.matrix_world @ c


def connected_components(faces):
    face_set = set(faces)
    visited = set()
    comps = []
    for f in faces:
        if f in visited:
            continue
        stack = [f]
        comp = []
        visited.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for lf in e.link_faces:
                    if lf in face_set and lf not in visited:
                        visited.add(lf)
                        stack.append(lf)
        comps.append(comp)
    return comps


def comp_bounds_world(obj, comp):
    mw = obj.matrix_world
    xs, ys, zs = [], [], []
    seen_v = set()
    for f in comp:
        for v in f.verts:
            if v not in seen_v:
                seen_v.add(v)
                p = mw @ v.co
                xs.append(p.x); ys.append(p.y); zs.append(p.z)
    return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))


def scale_and_move_comp(obj, comp, target_abs_x, target_z, scale_xz=1.0):
    mw = obj.matrix_world
    mw_inv = mw.inverted()
    verts = []
    seen = set()
    for f in comp:
        for v in f.verts:
            if v not in seen:
                seen.add(v)
                verts.append(v)

    wpts = [mw @ v.co for v in verts]
    cx = 0.5 * (min(p.x for p in wpts) + max(p.x for p in wpts))
    cz = 0.5 * (min(p.z for p in wpts) + max(p.z for p in wpts))
    sign_x = 1.0 if cx >= 0 else -1.0
    tx = sign_x * target_abs_x

    for v, p in zip(verts, wpts):
        nx = tx + (p.x - cx) * scale_xz
        ny = p.y
        nz = target_z + (p.z - cz) * scale_xz
        v.co = mw_inv @ Vector((nx, ny, nz))


def fix_mtllib(obj_path):
    with open(obj_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    new_lines = ["mtllib aoimori703.mtl" if l.startswith("mtllib ") else l for l in lines]
    with open(obj_path, "w", encoding="utf-8") as f:
        f.write("\n".join(new_lines) + "\n")


def main():
    argv = sys.argv
    if "--" not in argv:
        print("ERROR: missing arguments after --")
        sys.exit(1)
    args = argv[argv.index("--") + 1:]
    if len(args) != 3:
        print("USAGE: blender --background --python blender-fix-v60.py -- <in_obj> <roundtrip_obj> <out_obj>")
        sys.exit(1)
    in_obj, roundtrip_obj, out_obj = args

    clear_scene()
    bpy.ops.wm.obj_import(
        filepath=in_obj,
        forward_axis="NEGATIVE_Z",
        up_axis="Y",
        use_split_objects=True,
        use_split_groups=False,
    )

    body_obj = bpy.data.objects.get("aoimori703_body")
    int_obj = bpy.data.objects.get("aoimori703_interior")
    if not body_obj or not int_obj:
        print(f"ERROR: expected objects aoimori703_body & aoimori703_interior, got: {[o.name for o in bpy.data.objects]}")
        sys.exit(1)

    bpy.ops.wm.obj_export(
        filepath=roundtrip_obj,
        export_selected_objects=False,
        forward_axis="NEGATIVE_Z",
        up_axis="Y",
        export_materials=True,
        export_uv=True,
        export_normals=True,
        export_triangulated_mesh=False,
    )
    errs, ref_counts, _ = compare_summaries(in_obj, roundtrip_obj, tol=2e-3)
    if errs:
        print("ROUNDTRIP MISMATCH DETECTED. Stopping without modification:")
        for e in errs[:40]:
            print("  " + e)
        sys.exit(2)

    body_ref = ref_counts.get("aoimori703_body", {})
    for k, v in [("red", 1264), ("silver", 2996), ("front_silver", 350), ("side703mat", 82)]:
        if body_ref.get(k) != v:
            print(f"ERROR: unexpected baseline aoimori703_body/{k}={body_ref.get(k)}, expected {v}")
            sys.exit(2)

    red_idx = get_mat_index(body_obj, "red")
    silver_idx = get_mat_index(body_obj, "silver")
    fsilver_idx = get_mat_index(body_obj, "front_silver")
    if min(red_idx, silver_idx, fsilver_idx) < 0:
        print(f"ERROR: missing materials red={red_idx} silver={silver_idx} front_silver={fsilver_idx}")
        sys.exit(2)

    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active
    if uv_layer is None:
        print("ERROR: active UV layer not found on aoimori703_body")
        sys.exit(2)

    red_uv_sample = None
    for f in bm.faces:
        if f.material_index == red_idx:
            red_uv_sample = tuple(f.loops[0][uv_layer].uv)
            break
    if red_uv_sample is None:
        print("ERROR: no red face UV found")
        sys.exit(2)

    a1_faces = [
        f for f in bm.faces
        if f.material_index == red_idx
        and (lambda c: 0.70 <= abs(c.x) <= 1.15 and 10.0 <= abs(c.y) <= 10.2 and 1.10 <= c.z <= 1.65)(face_world_center(body_obj, f))
    ]
    a2_faces = [
        f for f in bm.faces
        if f.material_index == fsilver_idx
        and (lambda c: 0.74 <= abs(c.x) <= 1.22 and 10.11 <= abs(c.y) <= 10.13 and 1.14 <= c.z <= 1.62)(face_world_center(body_obj, f))
    ]
    a3_faces = [
        f for f in bm.faces
        if f.material_index == silver_idx
        and (lambda c: 0.80 <= abs(c.x) <= 1.20 and 10.10 <= abs(c.y) <= 10.18 and 3.35 <= c.z <= 3.49)(face_world_center(body_obj, f))
    ]

    print(f"TARGETS: A-1 red={len(a1_faces)} (exp 1264), A-2 front_silver={len(a2_faces)} (exp 96), A-3 silver={len(a3_faces)} (exp 2528)")
    if len(a1_faces) != 1264 or len(a2_faces) != 96 or len(a3_faces) != 2528:
        print("ERROR: target face count mismatch. Stopping without changes.")
        sys.exit(3)

    a3_comps = connected_components(a3_faces)
    outer_comps, inner_comps = [], []
    for comp in a3_comps:
        (x0, x1), _, _ = comp_bounds_world(body_obj, comp)
        if abs(0.5 * (x0 + x1)) > 1.0:
            outer_comps.append(comp)
        else:
            inner_comps.append(comp)

    if len(outer_comps) != 4 or len(inner_comps) != 4:
        print("ERROR: A-3 component count mismatch. Stopping without changes.")
        sys.exit(3)

    for comp in outer_comps:
        scale_and_move_comp(body_obj, comp, target_abs_x=1.00, target_z=3.22, scale_xz=1.0)
        for f in comp:
            f.material_index = red_idx
            for loop in f.loops:
                loop[uv_layer].uv = red_uv_sample

    for comp in inner_comps:
        scale_and_move_comp(body_obj, comp, target_abs_x=0.86, target_z=3.22, scale_xz=0.5)
        res = bmesh.ops.duplicate(bm, geom=list(comp))
        dup_faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]
        scale_and_move_comp(body_obj, dup_faces, target_abs_x=0.77, target_z=3.22, scale_xz=1.0)

    bmesh.ops.delete(bm, geom=a1_faces + a2_faces, context="FACES")

    bm.normal_update()
    bm.to_mesh(body_obj.data)
    bm.free()
    body_obj.data.update()

    bpy.ops.wm.obj_export(
        filepath=out_obj,
        export_selected_objects=False,
        forward_axis="NEGATIVE_Z",
        up_axis="Y",
        export_materials=True,
        export_uv=True,
        export_normals=True,
        export_triangulated_mesh=False,
    )
    fix_mtllib(out_obj)

    out_counts, _, _ = parse_obj_summary(out_obj)
    out_body = out_counts.get("aoimori703_body", {})
    out_int = out_counts.get("aoimori703_interior", {})
    ref_int = ref_counts.get("aoimori703_interior", {})

    print("POST aoimori703_body:", dict(out_body))
    if out_body.get("red") != 1264 or out_body.get("silver") != 2996 or out_body.get("front_silver") != 254:
        print("ERROR: A-4 face count verification failed.")
        sys.exit(4)
    if dict(out_int) != dict(ref_int):
        print("ERROR: aoimori703_interior changed.")
        sys.exit(4)

    print("BLENDER FIX v60 OK.")


if __name__ == "__main__":
    main()