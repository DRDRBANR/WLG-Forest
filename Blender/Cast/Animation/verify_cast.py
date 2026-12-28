"""Run in a fresh Blender background session. Does not resave any scene.

blender -b --factory-startup --python-exit-code 1 -P verify_cast.py
"""
import json
from pathlib import Path
import struct

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
FPS = 24


def landmarks(scene, first, length):
    rig, = (o for o in scene.objects if o.type == 'ARMATURE')
    mesh, = (o for o in scene.objects if o.type == 'MESH' and o.name.startswith('SK_WLG_'))
    keys = mesh.data.shape_keys
    poses = []
    for frame in range(first, first + length):
        scene.frame_set(frame)
        row = {bone.name: rig.matrix_world @ bone.head for bone in rig.pose.bones}
        if keys:
            for k in keys.key_blocks[1:]:
                row['face.' + k.name] = Vector((k.value, 0, 0))
        for name in ('Door', 'Handle', 'Lock', 'PTT'):
            # Offset sample to include the object's rotation about its pivot.
            if name in scene.objects:
                row[name] = scene.objects[name].matrix_world @ Vector((.12, .05, .06))
        poses.append(row)
    return poses


def check(name, frames, joints, features):
    bpy.ops.wm.open_mainfile(filepath=str(HERE / (name + '.blend')))
    src = bpy.context.scene
    assert (src.render.fps, src.frame_start, src.frame_end) == (FPS, 1, frames)
    assert src.camera and all(i.packed_file for i in bpy.data.images if i.source == 'FILE')
    source = landmarks(src, 1, frames)
    for k in features:
        assert max((p[k] - source[0][k]).length for p in source) > .001, (name, k)
    path = HERE / (name + '.glb')
    raw = path.read_bytes()
    assert struct.unpack_from('<4sII', raw) == (b'glTF', 2, len(raw))
    size, tag = struct.unpack_from('<I4s', raw, 12)
    assert tag == b'JSON'
    data = json.loads(raw[20:20 + size])
    assert len(data['skins']) == 1 and len(data['skins'][0]['joints']) == joints
    assert all('bufferView' in img for img in data['images'])
    clip, = data['animations']
    times = [data['accessors'][s['input']] for s in clip['samplers']]
    assert abs(max(t['max'][0] for t in times) * FPS - frames) < .001
    # Looping takes start at time 0 and repeat pose 1 at the end.
    # The two single takes retain the timestamps of Blender frames 1..N.
    start = round(min(t['min'][0] for t in times) * FPS)
    loop = name in ('Irina', 'Ranger')
    assert start == (0 if loop else 1)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    target = bpy.context.scene
    target.render.fps = FPS
    bpy.ops.import_scene.gltf(filepath=str(path), bone_heuristic='BLENDER',
                              disable_bone_shape=True, import_pack_images=True)
    dst = landmarks(target, start, frames + int(loop))
    assert set(source[0]) == set(dst[0])
    if loop:
        source.append(source[0])
    errors = {k: max((p[k] - q[k]).length for p, q in zip(source, dst)) for k in source[0]}
    assert max(errors.values()) < .00001, (name, sorted(errors.items(), key=lambda e: -e[1])[:3])
    print(f'PASS {name} | {joints} bones | {frames} frames | max delta {max(errors.values()):.3g}')


if __name__ == '__main__':
    check('Juice', 144, 68, ('head', 'FX_Wand', 'Door', 'Handle', 'Lock', 'face.Blink', 'face.BrowUp'))
    check('Denis', 96, 67, ('head', 'hand_l', 'index_03_l', 'PTT', 'face.Blink', 'face.BrowUp', 'face.Read'))
    check('Irina', 144, 67, ('head', 'hand_l', 'face.Blink', 'face.Curious', 'face.Smile'))
    check('Ranger', 96, 70, ('head', 'face.Blink', 'face.Updraft', 'face.Breeze'))
