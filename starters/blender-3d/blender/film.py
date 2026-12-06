"""Чистая студийная 3D-сцена на Blender Python (bpy).

Режимы запуска:
  Пробные кадры:  STILLS="1.5,3.5" blender --factory-startup -b -P blender/film.py
  Полный рендер:  WORKER_ID=0 WORKERS=3 blender --factory-startup -b -P blender/film.py
"""
import math
import os
import sys
from pathlib import Path
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "script"))
import timeline as tl

E = os.environ.get
W, H = 1280, 720
FPS = tl.FPS
TOTAL = tl.TOTAL_FRAMES


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def make_mat(name, color, roughness=0.45, metallic=0.0, emission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission > 0:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    return m


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    # EEVEE Next (Blender 4.2+) с мягким fallback
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = engine
            break
        except Exception:
            pass

    sc.render.resolution_x = W
    sc.render.resolution_y = H
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 94
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = int(E("SPP", "16"))

    sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.1

    # Мир: глубокий петрол вместо чёрной пустоты
    world = bpy.data.worlds.new("StudioWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.025, 0.095, 0.125, 1.0)
    bg.inputs["Strength"].default_value = 0.65

    # Пол-стол
    bpy.ops.mesh.primitive_plane_add(size=36, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.data.materials.append(make_mat("Floor", (0.04, 0.14, 0.18), roughness=0.58))

    # Пример композиции: подиум + золотой монумент + кольца (замени на свой мир!)
    mat_cream = make_mat("Cream", (0.86, 0.82, 0.74), roughness=0.52)
    mat_gold = make_mat("Gold", (0.94, 0.72, 0.28), roughness=0.25, metallic=0.88)
    mat_glow = make_mat("Glow", (1.0, 0.76, 0.30), roughness=0.2, emission=4.5)

    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=2.1, depth=0.32, location=(0, 0, 0.16))
    ped = bpy.context.active_object
    ped.data.materials.append(mat_cream)
    bev = ped.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.04
    bev.segments = 3

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.95, location=(0, 0, 1.65))
    hero = bpy.context.active_object
    hero.name = "Hero"
    hero.data.materials.append(mat_gold)

    bpy.ops.mesh.primitive_torus_add(major_radius=1.55, minor_radius=0.055, location=(0, 0, 1.65))
    ring = bpy.context.active_object
    ring.name = "Ring"
    ring.data.materials.append(mat_glow)

    # 3-точечный студийный свет
    def add_area(name, loc, rot_deg, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    add_area("Key", (4.8, -5.2, 5.8), (48, 0, 42), 340, 3.8, (1.0, 0.92, 0.80))
    add_area("Fill", (-5.5, -3.0, 3.2), (65, 0, -58), 95, 5.0, (0.62, 0.85, 1.0))
    add_area("Rim", (0.0, 5.2, 4.4), (125, 0, 0), 220, 3.2, (1.0, 0.82, 0.52))

    # Камера
    cd = bpy.data.cameras.new("Cam")
    cd.lens = 48
    cam = bpy.data.objects.new("Cam", cd)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam, hero, ring


def aim_camera(cam, eye, target):
    cam.location = Vector(eye)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def set_time(t: float, cam, hero, ring):
    p = smoothstep(t / tl.DUR)
    ang = math.radians(-24 + 48 * p)
    rad = 8.4 - 0.9 * p
    aim_camera(cam, (math.sin(ang) * rad, -math.cos(ang) * rad, 3.25 + 0.35 * p), (0.0, 0.0, 1.45))
    hero.rotation_euler = (0.25 * math.sin(t * 1.1), 0.18 * math.cos(t * 0.9), t * 0.75)
    hero.location.z = 1.65 + 0.14 * math.sin(t * 1.8)
    ring.rotation_euler = (math.radians(66), t * 0.9, math.radians(20) + t * 0.5)


def main():
    sc, cam, hero, ring = setup_scene()
    stills = E("STILLS", "").strip()
    if stills:
        out_dir = ROOT / "render" / "stills"
        out_dir.mkdir(parents=True, exist_ok=True)
        for s in stills.split(","):
            t = float(s.strip())
            set_time(t, cam, hero, ring)
            dst = out_dir / f"t{t:06.2f}.jpg"
            sc.render.filepath = str(dst)
            bpy.ops.render.render(write_still=True)
            print(f"STILL OK: {dst}", flush=True)
        return

    out_dir = Path(E("OUT", str(ROOT / "render" / "frames")))
    out_dir.mkdir(parents=True, exist_ok=True)
    worker_id = int(E("WORKER_ID", "0"))
    workers = int(E("WORKERS", "1"))

    for f in range(TOTAL):
        if f % workers != worker_id:
            continue
        dst = out_dir / f"{f:05d}.jpg"
        if dst.exists() and dst.stat().st_size > 0:
            continue
        set_time(f / FPS, cam, hero, ring)
        sc.render.filepath = str(dst)
        bpy.ops.render.render(write_still=True)
        if f % 12 == 0:
            print(f"[w{worker_id}] frame {f}/{TOTAL}", flush=True)


if __name__ == "__main__":
    main()
