"""Rebuild the four clean WLG 07 scenes. Use Blender background mode only.

blender --background --factory-startup --disable-autoexec --threads 1 --python-exit-code 1 --python Apply07.py

Input paths are relative to this script. The destination is a unique new
Generated07_* directory next to it. The original scenes are never saved over.
The script is specific to the Chatterers 06 rig and 07 50 fps GLB exports.
"""
import json
from pathlib import Path
import struct
import tempfile
import numpy as np

HERE = Path(__file__).resolve().parent
MODELS = ('Ember1001', 'EmberGold', 'EmberViolet', 'BotRed')
CLIPS = ('Hover', 'Guide', 'Gesture', 'Tow')
FPS = 50
# Change from glTF Y-up to Blender Z-up (in armature coordinates).
AXIS = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unit(q):
    n = np.linalg.norm(q, axis=-1, keepdims=True)
    require(np.all(n > 1e-8), 'Zero quaternion')
    return q / n


def qmul(a, b):
    # glTF stores xyzw. Convert to Blender wxyz only when writing curves.
    u, r, v, s = a[..., :3], a[..., 3:], b[..., :3], b[..., 3:]
    return np.concatenate([r*v + s*u + np.cross(u, v), r*s - (u*v).sum(axis=-1, keepdims=True)], axis=-1)


def qmat(q):
    x, y, z, w = np.moveaxis(unit(q), -1, 0)
    return np.stack([1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w),
                     2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w),
                     2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)], axis=-1).reshape(q.shape[:-1]+(3,3))


def load_motion(path, ident):
    blob = Path(path).read_bytes()
    magic, ver, length, size, kind = struct.unpack_from('<4sIII4s', blob)
    require(magic == b'glTF' and ver == 2 and length == len(blob) and kind == b'JSON', 'Invalid GLB')
    doc = json.loads(blob[20:20+size])
    off = 28+size

    def values(index):
        a = doc['accessors'][index]
        view = doc['bufferViews'][a['bufferView']]
        n = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[a['type']]
        require(a['componentType'] == 5126 and view.get('byteStride', n*4) == n*4, 'Expected packed float keys')
        start = off + view.get('byteOffset', 0) + a.get('byteOffset', 0)
        data = np.frombuffer(blob, '<f4', n*a['count'], start).reshape(-1,n).astype(float)
        require(np.isfinite(data).all(), 'Bad key data')
        return data

    nodes = doc['nodes']
    joint = set(doc['skins'][0]['joints'])
    parents = {c:i for i, n in enumerate(nodes) for c in n.get('children', [])}
    names = {i:nodes[i]['name'] for i in joint}
    require(len(set(names.values())) == 84 and set(names.values()) >= {'Float','Root','FX_Tow'}, 'Wrong 06 skeleton')
    require([names[i] for i in joint if parents.get(i) not in joint] == ['Root'], 'Unexpected root')
    graph = {names[i]:names.get(parents[i]) for i in joint}
    bind = {}
    for i, key in names.items():
        n = nodes[i]
        require('matrix' not in n, 'Expected decomposed joint transforms')
        pos = np.asarray(n.get('translation', [0.,0.,0.]), dtype=float)*100.0
        rot = unit(np.asarray(n.get('rotation', [0.,0.,0.,1.]), dtype=float))
        scale = np.asarray(n.get('scale', [1.,1.,1.]), dtype=float)
        require(np.max(np.abs(scale-1.0)) < 0.0001, 'Incorrect bind scaling')
        bind[key] = pos, rot, scale

    def to_blender(animated, frames):
        # Matrices below are in Blender armature space, cm, including all ancestors.
        out = {}
        def absolute(key):
            if key in out:
                return out[key]
            p, q, s = bind[key]
            m = np.zeros((frames,4,4))
            m[:,3,3] = 1.
            m[:,:3,3] = animated.get((key,'translation'), p)
            m[:,:3,:3] = qmat(animated.get((key,'rotation'), q)) * animated.get((key,'scale'), s)[...,None,:]
            if graph[key]:
                m = absolute(graph[key]) @ m
            else:
                m[:,:3,:] = AXIS @ m[:,:3,:]
            out[key] = m
            return m
        for key in bind:
            absolute(key)
        return out

    rest = to_blender({}, 1)
    motions = {}
    for anim in doc['animations']:
        label = anim['name']
        require(label in {c+'_'+ident for c in CLIPS} and label not in motions, 'Unexpected clip '+label)
        animated = {}
        frames = None
        for ch in anim['channels']:
            key = names[ch['target']['node']]
            prop = ch['target']['path']
            sampler = anim['samplers'][ch['sampler']]
            times, data = values(sampler['input'])[:,0], values(sampler['output'])
            frames = frames or len(times)
            require(sampler.get('interpolation', 'LINEAR') == 'LINEAR' and len(data)==len(times)==frames
                    and np.max(np.abs(times*FPS-np.arange(frames)))<0.0001, 'Expected dense 50 Hz curves')
            if prop == 'translation':
                data *= 100.0
            animated[key,prop] = data
        expected = to_blender(animated, frames)
        basis = {}
        for key, (p, q, s) in bind.items():
            # pose_basis = inverse(parent-space bind) * parent-space pose.
            # The root axis conversion cancels. Descendants, including Float,
            # are already in parent-local coordinates, not glTF world space.
            t = animated.get((key,'translation'), p[None,:])
            r = animated.get((key,'rotation'), q[None,:])
            scale = animated.get((key,'scale'), s[None,:])
            local = ((t-p) @ qmat(q))/s
            delta = unit(qmul(q*[-1.,-1.,-1.,1.], r))
            if delta[0,3]<0: delta *= -1.
            for f in range(1,len(delta)):
                if np.dot(delta[f],delta[f-1]) < 0: delta[f] *= -1.
            basis[key] = dict(location=local, rotation_quaternion=delta[:,[3,0,1,2]], scale=scale/s)
        motions[label] = frames, basis, expected
    require(len(motions)==4, 'Missing 07 action')
    return graph, rest, motions


def set_action(rig, act):
    data = rig.animation_data_create()
    data.action = act
    if hasattr(act,'slots'):
        data.action_slot = act.slots[0]


def create_action(bpy, rig, label, keys):
    action = bpy.data.actions.new(label)
    action.use_fake_user = True
    if hasattr(action, 'slots'):
        slot = action.slots.new(rig.id_type, rig.name)
    if hasattr(action, 'fcurves'):
        curves = action.fcurves  # Blender 4.3–4.5 single-slot API
        legacy = True
    else:
        strip = action.layers.new('Motion').strips.new(type='KEYFRAME')
        curves = strip.channelbag(slot, ensure=True).fcurves
        legacy = False
    # A resting axis gets one constant key so no property leaks from another
    # action. All poses are complete even when the source track is sparse.
    for name, channels in keys.items():
        bone = rig.pose.bones[name]
        for prop, array in channels.items():
            for axis, vector in enumerate(array.T):
                path = bone.path_from_id(prop)
                if legacy:
                    curve = curves.new(path, index=axis, action_group=name)
                else:
                    curve = curves.new(path, index=axis)
                if np.ptp(vector)<1e-9:
                    vector = vector[:1]
                points = curve.keyframe_points
                points.add(len(vector))
                points.foreach_set('co', np.column_stack([np.arange(len(vector)),vector]).astype(np.float32).ravel())
                for point in points: point.interpolation = 'LINEAR'
                curve.update()
    return action


def check_scene(bpy, graph, rest, motions):
    rig = bpy.data.objects['Armature']
    scene = bpy.context.scene
    require(abs(scene.unit_settings.scale_length - 0.01)<1.e-7, 'Expected cm scene')
    require(set(rig.data.bones.keys())==set(graph), 'Unexpected Blender bones')
    for b in rig.data.bones:
        require((b.parent.name if b.parent else None)==graph[b.name], 'Parent mismatch '+b.name)
        require(np.max(abs(np.asarray(b.matrix_local)-rest[b.name][0])) < 0.0002, 'Bind mismatch '+b.name)
    require(set(bpy.data.actions.keys())==set(motions), 'Missing or stale Blender actions')
    for label,(n,keys,expected) in motions.items():
        act = bpy.data.actions[label]
        set_action(rig,act)
        for frame in sorted({0,1,n//4,n//2,3*n//4,n-1}):
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            for bone in rig.pose.bones:
                err = np.max(abs(np.asarray(bone.matrix)-expected[bone.name][frame]))
                require(err<0.0004,f'Pose mismatch {label} frame {frame} {bone.name} ({err})')
    return rig


def main():
    import bpy
    require(bpy.app.background,'Use background mode. This script opens four files.')
    require(bpy.app.version >= (4,3,0),'Requires Blender 4.3 or later')
    for ident in MODELS:
        require((HERE/'Source06'/f'WLG_{ident}_06.blend').is_file(), 'Missing source '+ident)
        require((HERE.parent/'GLB'/f'SK_{ident}.glb').is_file(), 'Missing GLB '+ident)
    destination = Path(tempfile.mkdtemp(prefix='Generated07_',dir=str(HERE)))
    print('WLG destination',destination,flush=True)
    for ident in MODELS:
        graph,rest,motions = load_motion(HERE.parent/'GLB'/f'SK_{ident}.glb',ident)
        src = HERE/'Source06'/f'WLG_{ident}_06.blend'
        require('FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False), 'Open failed')
        scene = bpy.context.scene
        rig = bpy.data.objects['Armature']
        rig.animation_data_clear()
        for old in list(bpy.data.actions):
            bpy.data.actions.remove(old,do_unlink=True)
        for pb in rig.pose.bones:
            pb.rotation_mode='QUATERNION'
            pb.matrix_basis.identity()
        scene.render.fps = FPS
        scene.render.fps_base = 1.
        scene.use_preview_range = False
        for label,(frames,keys,expected) in motions.items():
            create_action(bpy,rig,label,keys)
        check_scene(bpy,graph,rest,motions)
        selected = 'Tow_'+ident
        set_action(rig,bpy.data.actions[selected])
        scene.frame_start = 0
        scene.frame_end = motions[selected][0]-2  # first and last samples close the loop
        scene.frame_set(0)
        bpy.context.view_layer.update()
        target = destination/f'WLG_{ident}_07.blend'
        require(not target.exists(),'Output already exists')
        require('FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,check_existing=True),'Save failed')
        require('FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False),'Reopen failed')
        check_scene(bpy,graph,rest,motions)
        print('WLG 07 validated:',target,flush=True)
    print('WLG 07 SUCCESS', destination,flush=True)


if __name__ == '__main__':
    main()
