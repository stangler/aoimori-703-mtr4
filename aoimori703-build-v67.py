"""v66のzipから v67 のzipを作る（内装ドアと内装の開口だけを直す。Blender不要）"""
import json
import os
import sys
import zipfile

ASSET = "assets/mtr/aoimori703/"
OBJ = ASSET + "aoimori703.obj"
MTL = ASSET + "aoimori703.mtl"
PROPS = ASSET + "properties_81effc7f.json"

DOOR_CENTERS = {1: [7.305, -0.10, -7.295], -1: [7.315, -0.09, -7.285]}  # OBJ z（キーはxの符号）
HALF = 0.645          # 開口の半幅
MOVE = 10.5           # 1/16m
UV = {"stainless": (0.67188, 0.4375), "front_black": (0.85938, 0.6875), "yellow": (0.85938, 0.4375)}


def fail(msg):
    print("ERROR:", msg)
    sys.exit(1)


def nearest_center(side, z):
    return min(DOOR_CENTERS[side], key=lambda c: abs(c - z))


def fix_obj(text):
    lines = text.splitlines()
    v_line, verts, objects = [], [], {}
    obj, mat, vt_count, vn_count = None, None, 0, 0
    for i, line in enumerate(lines):
        p = line.split()
        if not p:
            continue
        if p[0] == "v":
            v_line.append(i)
            verts.append([float(a) for a in p[1:4]])
        elif p[0] == "vt":
            vt_count += 1
        elif p[0] == "vn":
            vn_count += 1
        elif p[0] == "o":
            obj = p[1]
            objects[obj] = []
        elif p[0] == "usemtl":
            mat = p[1]
        elif p[0] == "f":
            objects[obj].append((i, mat, [int(t.split("/")[0]) - 1 for t in p[1:]]))

    int_names = [n for n in objects if n.startswith("door_") and n.endswith("_int")]
    if len(int_names) != 12:
        fail(f"内装ドアは12個の想定ですが {len(int_names)} 個です")

    changed = set()

    # 1) 内装ドアの外側の端を開口に合わせる
    for name in int_names:
        ids = {k for _, _, f in objects[name] for k in f}
        zs = [verts[k][2] for k in ids]
        side = 1 if verts[next(iter(ids))][0] > 0 else -1
        c = nearest_center(side, (min(zs) + max(zs)) / 2)
        for k in ids:
            d = verts[k][2] - c
            if abs(abs(d) - 0.625) < 0.002:
                verts[k][2] = c + (HALF if d > 0 else -HALF)
                changed.add(k)

    # 2) 古い固定ドアの破片（v66で消し残った面）を取り除く
    def is_leftover(m, f):
        xs = [abs(verts[k][0]) for k in f]
        ys = [verts[k][1] for k in f]
        if m == "stainless":
            return min(xs) > 1.15
        return m == "front_black" and min(xs) > 1.15 and min(ys) > 2.2 and max(ys) < 2.92

    removed = [i for i, m, f in objects["aoimori703_interior"] if is_leftover(m, f)]
    objects["aoimori703_interior"] = [t for t in objects["aoimori703_interior"] if t[0] not in removed]
    print(f"古いドアの破片を削除: {len(removed)} 面")

    # 3) 内装の固定部品（壁・座席・仕切り）のうち開口にかかる分を縮める
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for _, _, f in objects["aoimori703_interior"]:
        for k in f[1:]:
            parent[find(k)] = find(f[0])
    comps = {}
    for k in list(parent):
        comps.setdefault(find(k), []).append(k)

    wall_ids = {k for _, m, f in objects["aoimori703_interior"] if m == "silver" for k in f}
    clipped = 0
    for ids in comps.values():
        xs = [verts[k][0] for k in ids]
        ys = [verts[k][1] for k in ids]
        if min(ys) > 2.98 or max(ys) < 1.05:
            continue
        if min(xs) > 0.5 and max(xs) > 1.0:
            side = 1
        elif max(xs) < -0.5 and min(xs) < -1.0:
            side = -1
        else:
            continue
        for c in DOOR_CENTERS[side]:
            lo, hi = c - HALF, c + HALF
            z0 = min(verts[k][2] for k in ids)
            z1 = max(verts[k][2] for k in ids)
            if z1 <= lo + 0.001 or z0 >= hi - 0.001:
                # 開口に届かない壁は端まで伸ばす（隙間をふさぐ）
                if ids[0] in wall_ids:
                    edge = lo if 0.001 < lo - z1 <= 0.4 else hi if 0.001 < z0 - hi <= 0.4 else None
                    if edge is not None:
                        old = z1 if edge == lo else z0
                        for k in ids:
                            if abs(verts[k][2] - old) < 0.002:
                                verts[k][2] = edge
                        changed.update(ids)
                        clipped += 1
                continue
            if z1 - z0 <= 0.06:  # 仕切り板は開口のすぐ外へ移動
                shift = lo - z1 if (z0 + z1) / 2 < c else hi - z0
                for k in ids:
                    verts[k][2] += shift
            elif z0 < lo and z1 <= hi + 0.001:
                for k in ids:
                    if verts[k][2] > lo:
                        verts[k][2] = lo
            elif z1 > hi and z0 >= lo - 0.001:
                for k in ids:
                    if verts[k][2] < hi:
                        verts[k][2] = hi
            else:
                fail(f"想定外の形の内装部品があります z={z0:.3f}..{z1:.3f}")
            changed.update(ids)
            clipped += 1

    for k in changed:
        lines[v_line[k]] = "v %.4f %.4f %.4f" % tuple(verts[k])

    # 4) 内装ドアにUVと法線を付ける
    extra, n_id = [], vn_count
    mats = list(UV)
    for m in mats:
        extra.append("vt %.5f %.5f" % UV[m])
    for name in int_names:
        for i, m, f in objects[name]:
            a, b, c = (verts[k] for k in f[:3])
            u = [b[j] - a[j] for j in range(3)]
            w = [c[j] - a[j] for j in range(3)]
            n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
            length = sum(x * x for x in n) ** 0.5 or 1.0
            extra.append("vn %.4f %.4f %.4f" % tuple(x / length for x in n))
            n_id += 1
            t = vt_count + mats.index(m) + 1
            lines[i] = "f " + " ".join(f"{k + 1}/{t}/{n_id}" for k in f)
    for i in removed:
        lines[i] = "# removed"
    first = min(i for i, line in enumerate(lines) if line.startswith("o ") and line.endswith("_int"))
    lines[first:first] = extra

    # 扉ごとの開く向き（MTRはOBJを180度回して描くため、OBJのzとは符号が逆）
    direction = {}
    for name, faces in objects.items():
        if name.startswith("door_"):
            ids = {k for _, _, f in faces for k in f}
            z = sum(verts[k][2] for k in ids) / len(ids)
            side = 1 if verts[next(iter(ids))][0] > 0 else -1
            direction[name] = -MOVE if z > nearest_center(side, z) else MOVE

    print(f"内装の固定部品の調整: {clipped} 箇所")
    return "\n".join(lines) + "\n", direction


def fix_props(text, direction):
    data = json.loads(text)
    done = 0
    for part in data["parts"]:
        name = part["names"][0]
        if name in direction:
            part["doorZMultiplier"] = direction[name]
            part["renderStage"] = "INTERIOR" if name.endswith("_int") else "EXTERIOR"
            done += 1
    if done != 24:
        fail(f"ドア部品は24個の想定ですが {done} 個です")
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(root, "dist", "aoimori703-pack-v66.zip")
    dst = os.path.join(root, "dist", "aoimori703-pack-v67.zip")
    if len(sys.argv) == 3:
        src, dst = sys.argv[1], sys.argv[2]
    if not os.path.isfile(src):
        fail(f"v66のzipがありません: {src}")
    if os.path.exists(dst):
        fail(f"すでに存在するため上書きしません: {dst}")

    with zipfile.ZipFile(src) as zin:
        mtl = zin.read(MTL).decode("utf-8")
        if mtl.count("newmtl ") != mtl.count("map_Kd aoimori703-atlas.png"):
            fail("MTLの map_Kd が不足しています")
        obj, direction = fix_obj(zin.read(OBJ).decode("utf-8"))
        props = fix_props(zin.read(PROPS).decode("utf-8"), direction)
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename == OBJ:
                    zout.writestr(item, obj.encode("utf-8"))
                elif item.filename == PROPS:
                    zout.writestr(item, props.encode("utf-8"))
                else:
                    zout.writestr(item, zin.read(item.filename))
    print("作成しました:", dst)


if __name__ == "__main__":
    main()
