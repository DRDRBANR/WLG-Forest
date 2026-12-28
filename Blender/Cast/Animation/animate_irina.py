"""Rebuild Irina's listening loop in Blender 5.1.

blender -b --factory-startup -t 2 -P animate_irina.py
Append -- --out PATH to use a separate output directory, or --preview PATH
to render a 24 fps PNG sequence. Run this in a fresh background session.
"""
import argparse
from math import cos, exp, radians, sin, sqrt, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = Path(__file__).resolve().parent
ASSET = HERE.parent / 'SK_WLG_Irina.glb'
CLIP = 'Irina_Listen'
LAST = 145  # Frame 145 repeats frame 1. Do not render the endpoint twice.
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def ease(t):
    t = min(1., max(0., t))
    return t*t*(3.-2.*t)


def track(frame, keys):
    """Monotone Hermite curve through timed poses with soft, still endpoints."""
    for i, ((a, x), (b, y)) in enumerate(zip(keys, keys[1:])):
        if frame <= b:
            t = (frame-a)/(b-a)
            def tangent(j):
                if j == 0 or j+1 == len(keys):
                    return 0.
                u, v = keys[j-1]
                k, p = keys[j]
                m, n = keys[j+1]
                left, right = (p-v)/(k-u), (n-p)/(m-k)
                return 0. if left*right <= 0. else 2.*left*right/(left+right)
            return x+(y-x)*ease(t)+(b-a)*t*(1.-t)*((1.-t)*tangent(i)-t*tangent(i+1))
    return keys[-1][1]


def vec(frame, poses):
    return Vector(track(frame, [(k[0], k[i]) for k in poses]) for i in (1, 2, 3))


def turn(yaw, nod, tilt):
    return (Quaternion(Z, radians(yaw)) @ Quaternion(Y, radians(tilt))
            @ Quaternion(X, radians(nod)))


def frame_rotation(direction, outside):
    axis = direction.normalized()
    lateral = outside.cross(axis).normalized()
    return Matrix((axis.cross(lateral), axis, lateral)).transposed().to_quaternion()


def expressions(mesh):
    """Sculpt the painted facial surface while leaving hair and headset rigid."""
    mesh.shape_key_add(name='Basis')
    blink, brows, smile = [mesh.shape_key_add(name=n) for n in ('Blink', 'Curious', 'Smile')]
    material = mesh.data.materials.find('M_Irina_Portrait')
    face = {i for p in mesh.data.polygons if p.material_index == material for i in p.vertices}
    assert material >= 0 and face, 'Irina portrait surface missing'
    for i in face:
        p = mesh.data.vertices[i].co
        if p.y > -.042:
            continue
        # Local co-ordinates of the face painting, in the original atlas pixels.
        x, y = abs(p.x)/.00039, 24.+(1.70-p.z)/.00039
        def soft(h, v, w, d):
            return exp(-((x-h)/w)**2-((y-v)/d)**2)
        brow = soft(110, 383, 91, 43)
        brows.data[i].co.z += (.0061 if p.x > 0 else .0045)*brow
        brows.data[i].co.y -= .0011*brow
        lip, cheek = soft(93, 678, 62, 42), soft(151, 565, 69, 65)
        smile.data[i].co.x += (.0025 if p.x > 0 else -.0025)*lip
        smile.data[i].co.z += .0044*lip + .0021*cheek
        smile.data[i].co.y -= .0017*cheek
        # Compress the painted eyes between the lids, keep the folds and
        # brows above them, and soften the raised cornea under the lid.
        line = 474.-.143*(x-114.)-.0013*(x-114.)**2
        distance = y-line
        edge = 64. if distance < 0 else 86.
        lid = ease((100.-abs(x-115.))/39.)*ease((edge-abs(distance))/(edge-44.))
        blink.data[i].co.z += .00039*distance*.967*lid
        blink.data[i].co.y += .0054*soft(112, 465, 49, 32)*lid
    for frame, value in [(1, 0.), (13, 0.), (15, 1.), (16, .95), (19, 0.),
                         (72, 0.), (74, 1.), (75, .90), (79, 0.),
                         (109, 0.), (111, 1.), (114, 0.), (LAST, 0.)]:
        blink.value = value
        blink.keyframe_insert('value', frame=frame)
    for key, poses in (
            (brows, [(1,.04), (12,.13), (22,.95), (37,.28), (54,.14), (63,.65),
                     (75,.05), (85,.26), (104,.48), (124,.02), (LAST,.04)]),
            (smile, [(1,.12), (26,.0), (57,.04), (69,.31), (88,1.), (102,.87),
                     (117,.52), (137,.12), (LAST,.12)])):
        for frame, value in poses:
            key.value = value
            key.keyframe_insert('value', frame=frame)
    mesh.data.shape_keys.animation_data.action.name = CLIP + '_Face'


# Left wrist, elbow guide and hand direction in metres in Blender space.
# The free trajectories hand over to head space before the first contact.
WRIST = [(1,.268,-.103,.765), (13,.266,-.102,.766), (19,.285,-.092,.781),
         (26,.344,-.235,.911), (33,.389,-.302,1.174), (40,.34,-.213,1.353),
         (47,.266,-.119,1.413), (98,.266,-.119,1.413), (106,.334,-.215,1.336),
         (115,.383,-.299,1.06), (125,.318,-.166,.81), (133,.27,-.093,.762),
         (139,.263,-.102,.766), (LAST,.268,-.103,.765)]
GUIDE = [(1,.44,.74,-.1), (19,.56,.58,-.12), (27,1.,.22,-.39),
         (37,.95,-.35,-1.), (48,.66,-1.,-.88), (98,.66,-1.,-.88),
         (108,.97,-.21,-.85), (117,.92,.19,-.45), (132,.39,.78,-.1),
         (LAST,.44,.74,-.1)]
FINGERS = [(1,-.12,-.25,-.96), (19,-.18,-.21,-.95), (26,-.1,-.81,-.55),
           (32,-.18,-.94,.39), (40,-.28,-.04,.96), (46,-.19,.47,.86),
           (99,-.19,.47,.86), (106,-.35,-.06,.92), (114,-.29,-.9,.18),
           (120,-.15,-.68,-.72), (134,-.1,-.19,-.98), (LAST,-.12,-.25,-.96)]
HEAD = [(1,7,1.,-1.), (10,6,.1,-1.7), (16,-1,-2.5,-1.), (24,-14,-2.,2.8),
        (36,-10,1.,4.2), (48,-6,1.2,5.5), (56,-8,2.4,6.6),
        (66,-2,-1.,5.4), (71,2,-2.6,4.4), (77,5,7.3,3.8),
        (84,7,-1.8,3.1), (90,8,2.3,3.4), (96,9,.6,3.),
        (109,13,-1.,-.8), (120,10,.4,-2.5), (132,6,2.,-1.), (LAST,7,1.,-1.)]


class Performance:
    """Solve in rest space and store ordinary editable quaternion pose keys."""
    def __init__(self, rig):
        self.rig = rig
        self.rest = {b.name: b.head_local.copy() for b in rig.data.bones}
        self.axes = {b.name: b.matrix_local.to_quaternion() for b in rig.data.bones}
        self.parent = {b.name: b.parent.name for b in rig.data.bones if b.parent}
        self.previous = {}

    def position(self, name):
        parent = self.parent[name]
        return self.at[parent] + self.ori[parent] @ (self.rest[name]-self.rest[parent])

    def pose(self, name, orientation):
        self.at[name] = self.position(name)
        self.ori[name] = orientation
        local = self.ori[self.parent[name]].inverted() @ orientation
        basis = self.axes[name]
        q = basis.inverted() @ local @ basis
        if name in self.previous and self.previous[name].dot(q) < 0:
            q.negate()
        self.previous[name] = q.copy()
        bone = self.rig.pose.bones[name]
        bone.rotation_mode = 'QUATERNION'
        bone.rotation_quaternion = q
        bone.keyframe_insert('rotation_quaternion', frame=self.frame, group=name)

    def relative(self, name, rotation):
        self.pose(name, self.ori[self.parent[name]] @ rotation)

    def arm(self, side, goal, pole, hand_axis, hand_normal, curl, press):
        upper, lower, hand = (n+'_'+side for n in ('upperarm','lowerarm','hand'))
        shoulder = self.position(upper)
        a = self.rest[lower]-self.rest[upper]
        b = self.rest[hand]-self.rest[lower]
        # A two-bone triangle keeps the forearm length fixed even when the
        # shoulder rolls forward. The guide keeps the elbow away from the ribs.
        ray = goal-shoulder
        axis = ray.normalized()
        length = min(ray.length, a.length+b.length-.0001)
        span = (length**2+a.length_squared-b.length_squared)/(2.*length)
        sideways = (pole-axis*axis.dot(pole)).normalized()
        elbow = shoulder+axis*span+sideways*sqrt(max(0.,a.length_squared-span**2))
        arm_rotation = a.rotation_difference(elbow-shoulder)
        self.pose(upper,arm_rotation)
        self.pose(lower,(arm_rotation@b).rotation_difference(shoulder+axis*length-elbow)@arm_rotation)

        sign = 1 if side == 'l' else -1
        rest_hand = frame_rotation(b,sign*X)
        self.pose(hand,frame_rotation(hand_axis,hand_normal)@rest_hand.inverted())
        bend, dorsal = rest_hand @ Z, rest_hand @ X
        for digit, name in enumerate(('index','middle','ring','pinky','thumb')):
            if digit != 4:
                root = name+'_metacarpal_'+side
                self.relative(root,Quaternion(bend,radians(curl*digit*.95)))
            for joint in range(3):
                key = name+'_%02d_'%(joint+1)+side
                if digit == 4:
                    angle = (6.,7.,6.)[joint]*curl-(6.,1.,-3.)[joint]*press
                    fan = (-8.,3.,1.)[joint]*press
                else:
                    angle = (8.,15.,7.)[joint]*curl*(.74+.17*digit)
                    angle += ((-3.,-4.,-3.,1.)[digit],-1.,2.)[joint]*press
                    fan = (2.9,1.,-1.6,-4.8)[digit]*press if joint == 0 else 0.
                self.relative(key,Quaternion(dorsal,radians(-sign*fan))@Quaternion(bend,radians(angle)))

    def key(self, frame):
        self.frame = frame
        self.at = {'pelvis': self.rest['pelvis']}
        self.ori = {'pelvis': Quaternion()}
        def value(*keys):
            return track(frame, keys)
        breath = sin(tau*2*(frame-1)/144.)
        raise_arm = value((1,0.), (17,0.), (33,.65), (47,1.), (60,.84), (91,.86),
                          (105,.97), (123,.1), (132,-.04), (145,0.))
        contact = value((1,0.), (38,0.), (48,1.), (97,1.), (108,0.), (145,0.))
        press = value((1,0.), (40,0.), (49,.94), (55,.75), (64,1.), (80,.89),
                      (93,.96), (101,.12), (108,0.), (145,0.))
        curl = value((1,.78), (17,.7), (25,1.14), (37,.31), (46,.0), (56,.11),
                     (65,.02), (82,.04), (93,.12), (105,.24), (118,.88),
                     (128,1.), (138,.72), (145,.78))
        body = value((1,-1.), (14,-.5), (34,-5.), (57,-3.), (84,1.6),
                     (105,2.), (127,-1.6), (145,-1.))
        for n, weight in enumerate((.11,.22,.28,.24,.15),1):
            self.relative('spine_%02d'%n,turn(body*weight,weight*(1.+.85*breath),
                                            -weight*1.65*raise_arm))
        gaze = vec(frame,HEAD)
        for name, weight in (('neck_01',.18),('neck_02',.27),('head',.55)):
            self.relative(name,turn(*(gaze*weight)))
        mouth = value((1,.15), (15,.18), (23,1.6), (32,.07), (70,.06),
                      (83,.95), (91,.35), (105,.78), (123,.07), (145,.15))
        self.relative('jaw',turn(0,mouth,0))
        self.relative('clavicle_l', turn(-7.*raise_arm,0,-8.*raise_arm-.72*breath))
        self.relative('clavicle_r', turn(-1.6*raise_arm,0,.72*breath-1.1*raise_arm))
        head = self.ori['head']
        cup = Vector((.2449-.008*press,-.074,1.413+.003*press))
        rest = self.at['head']+head@(cup-self.rest['head'])
        goal = vec(frame,WRIST).lerp(rest,contact)
        direction = vec(frame,FINGERS).lerp(head@Vector((-.20,.52,.83)),contact)
        outside = Vector((1.,-.18*raise_arm,0.)).lerp(head@X,contact)
        self.arm('l',goal,vec(frame,GUIDE),direction,outside,curl,press)
        self.arm('r',Vector((-.272-.022*raise_arm,-.098+.051*raise_arm,.766+.003*breath)),
                 Vector((-.51,.77,-.08)),Vector((.13,-.28+.11*raise_arm,-.95)),
                 -X,.87+.11*breath+.16*raise_arm,0.)


def animate(rig):
    acting = Performance(rig)
    keys = set(range(1,LAST+1,3))
    for sequence in (WRIST,GUIDE,FINGERS,HEAD):
        keys.update(p[0] for p in sequence)
    for frame in sorted(keys):
        acting.key(frame)
    rig.animation_data.action.name = CLIP


def studio(scene):
    collection = bpy.data.collections.new('Studio')
    scene.collection.children.link(collection)
    def place(name, data, location, target=None):
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        obj.location = location
        if target is not None:
            obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
        return obj

    camera = place('Listening',bpy.data.cameras.new('Portrait'),(.66,-1.86,1.484),(.041,-.045,1.316))
    camera.data.lens = 67
    camera.data.dof.use_dof = False
    scene.camera = camera
    scene.world = bpy.data.worlds.new('Cool fill')
    scene.world.color = (.19,.23,.37)
    for name,pos,color,power,size in [
            ('Softbox',(-1.31,-1.63,2.59),(1.,.815,.702),89.,1.34),
            ('Bounce',(1.32,-1.49,1.72),(.68,.77,1.),38.,1.1),
            ('Lavender',(1.08,.67,2.24),(.64,.42,1.),95.,.85),
            ('Hair light',(-1.,.44,2.21),(1.,.61,.39),51.,.68)]:
        data = bpy.data.lights.new(name,'AREA')
        data.color,data.energy,data.shape,data.size = color,power,'DISK',size
        place(name,data,pos,(0.,0.,1.36))
    # A softly graded studio sweep behind the character, outside the export.
    plane = bpy.data.meshes.new('Studio sweep')
    plane.from_pydata([(-2.,0.,-2.),(2.,0.,-2.),(2.,0.,2.),(-2.,0.,2.)],[],[(0,1,2,3)])
    backdrop = place('Twilight',plane,(-.05,.95,1.48))
    mat = bpy.data.materials.new('Indigo')
    nodes,links = mat.node_tree.nodes,mat.node_tree.links
    coords = nodes.new('ShaderNodeTexCoord')
    flat = nodes.new('ShaderNodeVectorMath')
    flat.operation = 'MULTIPLY'
    flat.inputs[1].default_value = (1.,0.,1.)
    length = nodes.new('ShaderNodeVectorMath')
    length.operation = 'DISTANCE'
    length.inputs[1].default_value = (.446,0.,.51)
    gradient = nodes.new('ShaderNodeValToRGB')
    ramp = gradient.color_ramp
    ramp.elements[0].color = (.197,.156,.323,1.)
    ramp.elements[1].position = .285
    ramp.elements[1].color = (.013,.018,.062,1.)
    glow = nodes.new('ShaderNodeEmission')
    output = nodes.get('Material Output')
    nodes.remove(nodes.get('Principled BSDF'))
    for offset,node in enumerate((coords,flat,length,gradient,glow,output)):
        node.location = (offset*270-800, 40)
    links.new(coords.outputs['Generated'],flat.inputs[0])
    links.new(flat.outputs[0],length.inputs[0])
    links.new(length.outputs['Value'],gradient.inputs[0])
    links.new(gradient.outputs[0],glow.inputs[0])
    links.new(glow.outputs[0],output.inputs[0])
    backdrop.data.materials.append(mat)
    backdrop.visible_shadow = False
    scene.render.engine = 'CYCLES'
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 2
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 32
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_use_gpu = False
    scene.render.resolution_x = scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.overlay.show_overlays = False
                space.shading.color_type = 'TEXTURE'
                space.region_3d.view_perspective = 'CAMERA'
                space.region_3d.view_camera_zoom = 7.


def main(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    bpy.ops.import_scene.gltf(filepath=str(ASSET),bone_heuristic='BLENDER',
                              disable_bone_shape=True,import_pack_images=True)
    scene = bpy.context.scene
    rig = bpy.data.objects['Rig_Irina']
    mesh = bpy.data.objects['SK_WLG_Irina']
    scene.name = CLIP
    scene.frame_start,scene.frame_end,scene.render.fps = 1,LAST-1,24
    scene.render.fps_base = 1.
    for frame,label in [(1,'Idle'),(14,'Hear'),(25,'Reach'),(48,'Touch'),
                        (62,'Listen'),(77,'Nod'),(88,'Smile'),(98,'Release'),(131,'Settle')]:
        scene.timeline_markers.new(label,frame=frame)
    animate(rig)
    expressions(mesh)
    studio(scene)
    rig.data.display_type = 'STICK'
    bpy.ops.object.select_all(action='DESELECT')
    for obj in (rig, mesh):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    scene.frame_set(62)
    dest = args.out.resolve()
    dest.mkdir(parents=True,exist_ok=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/'Irina.blend'),compress=True)
    if not args.no_export:
        scene.frame_end = LAST
        scene.frame_set(1)
        bpy.ops.export_scene.gltf(filepath=str(dest/'Irina.glb'), export_format='GLB',
            use_selection=True, export_animations=True, export_animation_mode='ACTIVE_ACTIONS',
            export_nla_strips_merged_animation_name=CLIP,export_frame_range=True,
            export_force_sampling=True,export_anim_slide_to_zero=True,
            export_morph=True,export_morph_normal=False,export_morph_animation=True,
            export_try_sparse_sk=True,export_try_omit_sparse_sk=True)
    if args.preview:
        dest = args.preview.resolve()
        dest.mkdir(parents=True,exist_ok=True)
        scene.frame_end = LAST-1
        scene.render.resolution_x = scene.render.resolution_y = args.width
        scene.cycles.samples = args.samples
        scene.cycles.max_bounces = 0
        scene.cycles.denoising_quality = 'FAST'
        scene.render.use_persistent_data = True
        for frame in args.frames or range(1,LAST):
            scene.frame_set(frame)
            scene.render.filepath = str(dest/f'Irina_{frame:04}.png')
            bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=HERE)
    parser.add_argument('--no-export',action='store_true')
    parser.add_argument('--preview',type=Path)
    parser.add_argument('--width',type=int,default=600)
    parser.add_argument('--samples',type=int,default=4)
    parser.add_argument('--frames',type=int,nargs='+')
    main(parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []))
