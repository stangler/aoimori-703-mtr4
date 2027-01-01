import os
import sys
import traceback
from collections import defaultdict
import bpy
import bmesh
from mathutils import Vector

DOOR_CENTERS_BLENDER = {
    "xp": [-7.305, 0.10, 7.295],
    "xn": [-7.315, 0.09, 7.285],
}
HALF_WIDTH = 0.645
Z_MIN, Z_MAX = 1.04, 3.06
X_OFFSET_EXT = 0.012


def parse_obj_summary(path):
    verts = []
    cur_obj = ""
    cur_mat = "NONE"
    counts = defaultdict(lambda: defaultdict(int))
    objs_seen = set()
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("o "):
                cur_obj = line[2:].strip()
                objs_seen.add(cur_obj)
            elif line.startswith("usemtl "):
                cur_mat = line[7:].strip()
            elif line.startswith("v "):
                p = line.split()
                if len(p) >= 4:
                    verts.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith("f "):
                counts[cur_obj][cur_mat] += 1
    return counts, objs_seen


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_mat_index(obj, mat_name):
    for i, slot in enumerate(obj.material_slots):
        if slot.material and slot.material.name == mat_name:
            return i
    return -1


def face_world_center(obj, f):
    return obj.matrix_world @ f.calc_center_median()


def bisect_plane_world(bm, mw, co, no):
    mw_inv = mw.inverted()
    co_l = mw_inv @ Vector(co)
    no_l = (mw_inv.transposed().to_3x3() @ Vector(no)).normalized()
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co_l, plane_no=no_l, clear_inner=False, clear_outer=False)


def total_area_world(obj, faces):
    mw = obj.matrix_world
    total = 0.0
    for f in faces:
        pts = [mw @ v.co for v in f.verts]
        if len(pts) >= 3:
            area = Vector((0, 0, 0))
            for i in range(1, len(pts) - 1):
                area += (pts[i] - pts[0]).cross(pts[i + 1] - pts[0])
            total += 0.5 * area.length
    return total


def copy_faces_to_new_object(src_obj, src_bm, src_uv_layer, faces, new_name, shift_x_world):
    mesh = bpy.data.meshes.new(new_name)
    obj = bpy.data.objects.new(new_name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = src_obj.matrix_world.copy()

    for slot in src_obj.material_slots:
        obj.data.materials.append(slot.material)

    bm = bmesh.new()
    uv_name = src_uv_layer.name if src_uv_layer is not None else "UVMap"
    dst_uv = bm.loops.layers.uv.new(uv_name)
    vmap = {}
    mw = src_obj.matrix_world
    mw_inv = obj.matrix_world.inverted()

    for f in faces:
        new_verts = []
        for v in f.verts:
            if v.index not in vmap:
                wp = mw @ v.co
                wp.x += shift_x_world
                nv = bm.verts.new(mw_inv @ wp)
                vmap[v.index] = nv
            new_verts.append(vmap[v.index])
        try:
            nf = bm.faces.new(new_verts)
        except ValueError:
            continue
        nf.material_index = f.material_index
        nf.smooth = f.smooth
        if src_uv_layer is not None:
            for l_src, l_dst in zip(f.loops, nf.loops):
                l_dst[dst_uv].uv = l_src[src_uv_layer].uv.copy()

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def fix_mtllib(obj_path):
    with open(obj_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    new_lines = ["mtllib aoimori703.mtl" if l.startswith("mtllib ") else l for l in lines]
    with open(obj_path, "w", encoding="utf-8") as f:
        f.write("\n".join(new_lines) + "\n")


def run_main():
    argv = sys.argv
    if "--" not in argv:
        print("ERROR: missing arguments after --", flush=True)
        return 1
    args = argv[argv.index("--") + 1:]
    if len(args) != 2:
        print("USAGE: blender --background --python blender-fix-v61.py -- <in_obj> <out_obj>", flush=True)
        return 1
    in_obj, out_obj = args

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
        print("ERROR: missing aoimori703_body or aoimori703_interior", flush=True)
        return 1

    red_idx = get_mat_index(body_obj, "red")
    silver_idx = get_mat_index(body_obj, "silver")
    fsilver_idx = get_mat_index(body_obj, "front_silver")
    side_idx = get_mat_index(body_obj, "side703mat")
    if min(red_idx, silver_idx, fsilver_idx, side_idx) < 0:
        print("ERROR: missing required material slot", flush=True)
        return 2

    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.faces.ensure_lookup_table()
    src_uv_layer = bm.loops.layers.uv.active

    cnt_red = sum(1 for f in bm.faces if f.material_index == red_idx)
    cnt_silver = sum(1 for f in bm.faces if f.material_index == silver_idx)
    cnt_fsilver = sum(1 for f in bm.faces if f.material_index == fsilver_idx)
    side_before = [f for f in bm.faces if f.material_index == side_idx]
    print(f"V60 BASELINE: red={cnt_red}, silver={cnt_silver}, front_silver={cnt_fsilver}, side703mat={len(side_before)}", flush=True)
    if cnt_red != 1264 or cnt_silver != 2996 or cnt_fsilver != 254 or len(side_before) != 82:
        print("ERROR: unexpected v60 baseline counts. Stopping without changes.", flush=True)
        return 3

    area_before = total_area_world(body_obj, side_before)

    mw = body_obj.matrix_world
    for side_key, centers in DOOR_CENTERS_BLENDER.items():
        for cy in centers:
            bisect_plane_world(bm, mw, (0.0, cy - HALF_WIDTH, 0.0), (0.0, 1.0, 0.0))
            bisect_plane_world(bm, mw, (0.0, cy, 0.0), (0.0, 1.0, 0.0))
            bisect_plane_world(bm, mw, (0.0, cy + HALF_WIDTH, 0.0), (0.0, 1.0, 0.0))
    bisect_plane_world(bm, mw, (0.0, 0.0, Z_MIN), (0.0, 0.0, 1.0))
    bisect_plane_world(bm, mw, (0.0, 0.0, Z_MAX), (0.0, 0.0, 1.0))

    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    for i, v in enumerate(bm.verts):
        v.index = i

    door_assignments = []
    faces_to_remove = []
    door_areas = []

    for side_key, centers in DOOR_CENTERS_BLENDER.items():
        is_xp = (side_key == "xp")
        ordered = sorted(enumerate(centers, start=1), key=lambda kv: -kv[1])
        for door_num, cy in ordered:
            leaf_a = []
            leaf_b = []
            for f in bm.faces:
                if f.material_index != side_idx:
                    continue
                c = face_world_center(body_obj, f)
                in_x = (c.x > 0.0) if is_xp else (c.x < 0.0)
                if not in_x:
                    continue
                if not (Z_MIN - 0.05 <= c.z <= Z_MAX + 0.05):
                    continue
                if (cy - HALF_WIDTH - 0.02) <= c.y < cy:
                    leaf_a.append(f)
                elif cy <= c.y <= (cy + HALF_WIDTH + 0.02):
                    leaf_b.append(f)
            print(f"DOOR {side_key}_{door_num} (cy={cy}): a={len(leaf_a)}, b={len(leaf_b)}", flush=True)
            if not leaf_a or not leaf_b:
                print(f"ERROR: empty door leaf at {side_key} door {door_num}", flush=True)
                return 4
            shift_x = X_OFFSET_EXT if is_xp else -X_OFFSET_EXT
            for leaf_tag, lfaces in [("a", leaf_a), ("b", leaf_b)]:
                obj_name = f"door_{side_key}_{door_num}_{leaf_tag}_ext"
                door_assignments.append((obj_name, lfaces, shift_x))
                faces_to_remove.extend(lfaces)
                door_areas.append(total_area_world(body_obj, lfaces))

    if len(door_assignments) != 12:
        print(f"ERROR: expected 12 exterior door leaves, got {len(door_assignments)}", flush=True)
        return 4

    for obj_name, lfaces, shift_x in door_assignments:
        copy_faces_to_new_object(body_obj, bm, src_uv_layer, lfaces, obj_name, shift_x)

    bmesh.ops.delete(bm, geom=list(set(faces_to_remove)), context="FACES")
    bm.normal_update()
    bm.to_mesh(body_obj.data)
    bm.free()
    body_obj.data.update()

    body_remain_side = [f for f in body_obj.data.polygons if f.material_index == side_idx]
    area_remain = sum(f.area for f in body_remain_side)
    area_doors = sum(door_areas)
    if abs((area_remain + area_doors) - area_before) > max(0.05, area_before * 0.02):
        print(f"ERROR: side703mat area mismatch: before={area_before:.4f}, remain+doors={area_remain+area_doors:.4f}", flush=True)
        return 4

    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.data.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_obj

    bpy.ops.wm.obj_export(
        filepath=out_obj,
        export_selected_objects=True,
        forward_axis="NEGATIVE_Z",
        up_axis="Y",
        export_materials=True,
        export_uv=True,
        export_normals=True,
        export_triangulated_mesh=False,
    )
    fix_mtllib(out_obj)

    counts, objs_seen = parse_obj_summary(out_obj)
    expected_names = {f"door_{s}_{n}_{l}_ext" for s in ("xp", "xn") for n in (1, 2, 3) for l in ("a", "b")}
    missing = sorted(expected_names - objs_seen)
    if missing:
        print(f"ERROR: missing door objects in exported OBJ: {missing}", flush=True)
        return 5

    print("BLENDER FIX v61 OK. Doors exported:", len(expected_names), flush=True)
    return 0


def main():
    try:
        rc = run_main()
    except Exception:
        traceback.print_exc()
        rc = 9
    if rc != 0:
        sys.exit(rc)


if __name__ == "__main__":
    main()