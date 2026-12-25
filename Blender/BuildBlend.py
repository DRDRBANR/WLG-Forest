"""WLG forest layout for Blender 4.5 LTS.

Open THIS file in Blender's Scripting workspace, then choose Run Script.
A new scene opens in the current document. Save a copy under a new name.
For a standalone .blend next to this file use:
    blender --background --factory-startup --python BuildBlend.py
"""
from pathlib import Path
import json
import shutil
import tempfile

import bpy
from mathutils import Vector


def locate_script():
    space = getattr(bpy.context, "space_data", None)
    text = getattr(space, "text", None)
    for path in (getattr(text, "filepath", ""), globals().get("__file__", "")):
        if not path:
            continue
        file = Path(bpy.path.abspath(str(path))).expanduser().resolve()
        if file.is_file() and (file.parent.parent / "Forest.glb").is_file():
            return file
    raise FileNotFoundError(
        "Open Blender/BuildBlend.py from the extracted WLG_Forest folder. "
        "Keep Forest.glb and Data/placements.json in their original locations."
    )


def point(xyz):
    # Source Z-up to Blender Z-up via glTF Y-up.
    x, y, z = xyz
    return Vector((x, -y, z))


def group_for(obj):
    names = (obj.name.lower(), getattr(obj.data, "name", "").lower())
    for label, prefixes in (
        ("01 Landscape", ("ground", "lake", "ice", "terrain", "water", "path", "trail", "snow")),
        ("02 Buildings", ("cabin", "mill", "house", "shed", "chimney", "roof")),
        ("03 Firs", ("fir", "spruce")),
        ("04 Pines", ("pine",)),
        ("05 Rocks", ("boulder", "stone", "rock")),
        ("06 Details", ("marker", "sled", "logpile", "sign", "lamp", "post", "fence")),
    ):
        if any(name.startswith(prefixes) for name in names):
            return label
    return "07 Other"


def build(scene, glb, views):
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.display.shading.color_type = 'MATERIAL'

    layer = scene.view_layers[0]
    layer.active_layer_collection = layer.layer_collection
    status = bpy.ops.import_scene.gltf(filepath=str(glb))
    if 'FINISHED' not in status or not scene.objects:
        raise RuntimeError("Blender could not import Forest.glb into the new scene.")

    # Only objects belonging to the freshly created scene are regrouped.
    # Shared glTF meshes stay linked, even for thousands of tree instances.
    groups = {}

    def folder(label):
        if label not in groups:
            col = bpy.data.collections.new("WLG " + label)
            scene.collection.children.link(col)
            groups[label] = col
        return groups[label]

    imported = list(scene.objects)
    # Deselect once before relinking to avoid synchronizing the view layer per tree.
    bpy.ops.object.select_all(action='DESELECT')
    source_collections = [scene.collection, *scene.collection.children_recursive]
    for obj in imported:
        folder(group_for(obj)).objects.link(obj)
    for col in source_collections:
        for obj in list(col.objects):
            col.objects.unlink(obj)

    world = bpy.data.worlds.new("WLG Winter sky")
    world.use_nodes = True
    bg = next(node for node in world.node_tree.nodes if node.type == 'BACKGROUND')
    bg.inputs["Color"].default_value = (0.32, 0.47, 0.74, 1)
    bg.inputs["Strength"].default_value = 0.55
    scene.world = world
    lights = folder("08 Lighting")
    sun = bpy.data.lights.new("WLG Low sun", 'SUN')
    sun.energy = 2.2
    sun.angle = 0.10
    sun.color = (1.0, 0.82, 0.68)
    key = bpy.data.objects.new(sun.name, sun)
    lights.objects.link(key)
    key.location = (-35, 40, 75)
    key.rotation_euler = Vector((0.55, -0.75, -0.5)).to_track_quat('-Z', 'Y').to_euler()

    cameras = folder("09 Cameras")
    first = None
    for view in views:
        name = "WLG " + view["name"]
        data = bpy.data.cameras.new(name)
        data.lens = 24
        data.clip_start = 0.05
        data.clip_end = 5000
        camera = bpy.data.objects.new(name, data)
        cameras.objects.link(camera)
        camera.location = point(view["pos"])
        direction = point(view["target"]) - camera.location
        camera.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        if first is None or view["name"].casefold() == "porch":
            first = camera
    scene.camera = first
    layer.update()
    print(f"WLG | {len(imported)} imported objects, {len(views)} cameras. "
          "Use View > Cameras > Active Camera to see the starting view.")


def save_standalone(scene, out):
    # Write only our scene and its dependencies. The startup scene, UI and any
    # other open document data stay out of the exported Blender file.
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        staged = Path(tmp) / out.name
        bpy.data.libraries.write(str(staged), {scene}, fake_user=True, compress=True)
        with staged.open("rb") as source, out.open("xb") as dest:
            shutil.copyfileobj(source, dest)
    print("WLG | Saved", out)


def main():
    directory = locate_script().parent
    root = directory.parent
    out = directory / "WLG_Forest.blend"
    if bpy.app.background and out.exists():
        print("WLG | Already exists, keeping the previous file:", out)
        return
    views = json.loads((root / "Data" / "placements.json").read_text(encoding="utf-8"))["views"]
    if not views:
        raise ValueError("Missing camera views in Data/placements.json.")
    context = bpy.context
    if context.mode != 'OBJECT':
        raise RuntimeError("Switch to Object Mode before running BuildBlend.py.")
    original = context.scene
    window = context.window
    scene = bpy.data.scenes.new("WLG Winter forest")
    try:
        if window is not None:
            window.scene = scene
        with context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
            build(scene, root / "Forest.glb", views)
        if not out.exists():
            save_standalone(scene, out)
        if not bpy.app.background and window is not None:
            for a in window.screen.areas:
                if a.type == "VIEW_3D":
                    a.spaces.active.shading.color_type = "MATERIAL"
                    a.spaces.active.region_3d.view_perspective = "CAMERA"
    except Exception:
        if window is not None:
            window.scene = original
        raise


if __name__ == "__main__":
    main()
