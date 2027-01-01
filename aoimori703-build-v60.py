import os
import subprocess
import sys
import tempfile
import zipfile


def verify_mtl_map_kd(mtl_text):
    cur = None
    has_map = {}
    for line in mtl_text.splitlines():
        s = line.strip()
        if s.startswith("newmtl "):
            cur = s.split(None, 1)[1]
            has_map[cur] = False
        elif s.startswith("map_Kd ") and cur is not None:
            val = s.split(None, 1)[1].strip()
            if val == "aoimori703-atlas.png":
                has_map[cur] = True
    missing = [k for k, v in has_map.items() if not v]
    return missing, len(has_map)


def main():
    repo_root = os.path.dirname(os.path.abspath(__file__))
    v59_zip = os.path.join(repo_root, "dist", "aoimori703-pack-v59.zip")
    v60_zip = os.path.join(repo_root, "dist", "aoimori703-pack-v60.zip")
    blender_exe = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
    blender_script = os.path.join(repo_root, "blender-fix-v60.py")

    if not os.path.isfile(v59_zip):
        print(f"ERROR: v59 zip not found: {v59_zip}")
        sys.exit(1)
    if os.path.exists(v60_zip):
        print(f"ERROR: {v60_zip} already exists. Refusing to overwrite existing version.")
        sys.exit(1)
    if not os.path.isfile(blender_exe):
        print(f"ERROR: blender.exe not found: {blender_exe}")
        sys.exit(1)
    if not os.path.isfile(blender_script):
        print(f"ERROR: blender script not found: {blender_script}")
        sys.exit(1)

    temp_dir = tempfile.mkdtemp(prefix="aoimori703_v60_")
    extract_dir = os.path.join(temp_dir, "v59")
    os.makedirs(extract_dir, exist_ok=True)

    with zipfile.ZipFile(v59_zip, "r") as zf:
        zf.extractall(extract_dir)

    obj_rel = "assets/mtr/aoimori703/aoimori703.obj"
    mtl_rel = "assets/mtr/aoimori703/aoimori703.mtl"
    in_obj = os.path.join(extract_dir, *obj_rel.split("/"))
    in_mtl = os.path.join(extract_dir, *mtl_rel.split("/"))
    roundtrip_obj = os.path.join(temp_dir, "roundtrip_check.obj")
    out_obj = os.path.join(temp_dir, "aoimori703_v60.obj")

    if not os.path.isfile(in_obj):
        print(f"ERROR: OBJ not found inside v59 zip: {obj_rel}")
        sys.exit(1)
    if not os.path.isfile(in_mtl):
        print(f"ERROR: MTL not found inside v59 zip: {mtl_rel}")
        sys.exit(1)

    # Verify MTL before doing anything / zipping
    with open(in_mtl, "r", encoding="utf-8", errors="replace") as f:
        missing, total = verify_mtl_map_kd(f.read())
    if missing:
        print(f"ERROR: MTL missing map_Kd aoimori703-atlas.png for: {missing}")
        sys.exit(1)
    print(f"MTL OK: all {total} materials have map_Kd aoimori703-atlas.png")

    # Run Blender background edit
    cmd = [
        blender_exe,
        "--background",
        "--python-exit-code", "1",
        "--python", blender_script,
        "--",
        in_obj,
        roundtrip_obj,
        out_obj,
    ]
    print("Running:", " ".join(cmd))
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        print(f"ERROR: Blender exited with code {res.returncode}. Zip will not be created.")
        sys.exit(res.returncode)

    if not os.path.isfile(out_obj):
        print("ERROR: Modified OBJ was not created.")
        sys.exit(1)

    # Build v60 zip by copying everything from v59 zip and replacing only aoimori703.obj
    with zipfile.ZipFile(v59_zip, "r") as zin, zipfile.ZipFile(v60_zip, "w", zipfile.ZIP_DEFLATED) as zout:
        replaced = False
        for item in zin.infolist():
            norm = item.filename.replace("\\", "/")
            if norm == obj_rel:
                with open(out_obj, "rb") as f:
                    zout.writestr(item, f.read())
                replaced = True
            else:
                zout.writestr(item, zin.read(item.filename))
        if not replaced:
            print(f"ERROR: {obj_rel} was not replaced in zip.")
            sys.exit(1)

    print(f"SUCCESS: created {v60_zip}")


if __name__ == "__main__":
    main()