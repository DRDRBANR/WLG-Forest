"""Collect the three shots as editable scenes in a local Blender review file.

Use Blender -b --factory-startup --python-exit-code 1 -P assemble_cast.py.
The individual shots remain the sources for the GLB exports.
"""
from pathlib import Path
import bpy

HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[2] / 'Local' / 'CastReview'
REVIEW.mkdir(exist_ok=True, parents=True)
DEST = REVIEW / 'WLG_Cast_v2.blend'
scenes = [('Juice', '01  Джус  •  У двери WC', 62, 144),
          ('Denis', '02  Денис  •  Вызов', 31, 96),
          ('Irina', '03  Ирина Табула  •  Ответ', 62, 144)]


def collect():
    bpy.ops.wm.open_mainfile(filepath=str(HERE / 'Juice.blend'))
    hero = bpy.context.scene
    for name, label, frame, last in scenes:
        if name == 'Juice':
            scene = hero
        else:
            with bpy.data.libraries.load(str(HERE / (name + '.blend')), link=False) as (src, dst):
                assert len(src.scenes) == 1
                dst.scenes = src.scenes[:]
            scene, = dst.scenes
        scene.name = label
        scene.use_fake_user = True
        scene.render.filepath = '//Frames/' + name + '_'
        scene.frame_set(frame)
        assert scene.camera and scene.frame_end == last
        print(label, scene.camera.name, len(scene.objects))
    # Workbench uses the active image of each material in Texture mode.
    for mat in bpy.data.materials:
        if mat.node_tree:
            nodes = mat.node_tree.nodes
            for n in nodes:
                if n.type == 'TEX_IMAGE' and n.image and n.image.colorspace_settings.name == 'sRGB':
                    nodes.active = n
                    break
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.use_local_camera = False
            space.region_3d.view_perspective = 'CAMERA'
            space.overlay.show_overlays = False
            space.shading.type = 'SOLID'
            space.shading.color_type = 'TEXTURE'
            space.shading.studio_light = 'paint.sl'
            space.shading.show_cavity = True
            space.shading.cavity_type = 'WORLD'
            space.shading.show_shadows = True
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(DEST), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(DEST))
    assert not bpy.data.libraries and len(bpy.data.scenes) == 3
    assert all(i.packed_file for i in bpy.data.images if i.source == 'FILE')
    assert bpy.context.scene.name == scenes[0][1]
    win = bpy.context.window
    for name, label, frame, last in reversed(scenes):
        scene = bpy.data.scenes[label]
        win.scene = scene
        assert win.scene.camera in scene.objects.values()
        rig, = (o for o in scene.objects if o.type == 'ARMATURE')
        positions = []
        for f in (1, frame, last):
            scene.frame_set(f)
            positions.append(rig.pose.bones['head'].head.copy())
        assert (positions[0] - positions[1]).length > .001
        print('PASS', name, 'length', last, 'hero frame', frame)
    print('Independent review file:', DEST)


if __name__ == '__main__':
    collect()
