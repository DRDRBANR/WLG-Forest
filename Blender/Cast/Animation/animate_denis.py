"""Build the Denis reaction shot in Blender 5.1, with no external add-ons.

blender --background --factory-startup --threads 2 --python animate_denis.py
Optional arguments after -- are 'test', 'render', or 'frames=1,29,60,92'.
Full build writes Denis.blend and Denis.glb beside this script.
"""
from pathlib import Path
from math import sin, cos, radians, sqrt, pi
import sys
import bpy
from mathutils import Vector, Matrix, Quaternion

OUT = Path(__file__).resolve().parent
PROJECT = OUT.parents[2]
TEMP = PROJECT / 'Local' / 'DenisAnim'
TEMP.mkdir(parents=True, exist_ok=True)
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
TEST = 'test' in ARGS
FPS, LENGTH = 24, 96
V = Vector
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
I = Quaternion()

def q(axis, degrees):
    return Quaternion(axis, radians(degrees))

def attitude(yaw, nod, tilt=0):
    return q(Z,yaw) @ q(X,nod) @ q(Y,tilt)

def basis(x,y,z):
    return Matrix((x,y,z)).transposed().to_quaternion()

def ramp(f, start, end):
    v=max(0.,min(1.,(f-start)/(end-start)))
    return v*v*(3.-2.*v)

def axes(along, outward):
    along=along.normalized()
    normal=(outward-along*outward.dot(along)).normalized()
    return basis(normal,along,normal.cross(along))

def point(obj, target):
    obj.rotation_euler=(V(target)-obj.location).to_track_quat('-Z','Y').to_euler()

bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='Denis · The call'
sc.render.fps=FPS
sc.frame_start,sc.frame_end=1,LENGTH
sc.render.engine='CYCLES'
sc.cycles.device='CPU'
sc.cycles.samples=36
sc.cycles.use_denoising=True
sc.cycles.max_bounces=3
sc.cycles.diffuse_bounces=1
sc.cycles.glossy_bounces=2
sc.cycles.use_light_tree=True
sc.render.threads_mode='FIXED'
sc.render.threads=2
sc.render.resolution_percentage=100
sc.render.resolution_x,sc.render.resolution_y=1440,1080
sc.render.image_settings.file_format='PNG'
sc.render.use_persistent_data=True
sc.render.filepath='//Denis_frames/'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.25
bpy.context.preferences.filepaths.save_version=0

def collection(name):
    result=bpy.data.collections.new(name)
    sc.collection.children.link(result)
    return result

cast=collection('01  ·  Denis')
prop=collection('02  ·  Field receiver')
setpieces=collection('03  ·  Cabin')
lamps=collection('04  ·  Light and camera')
def assign(o,coll):
    for src in list(o.users_collection):
        src.objects.unlink(o)
    coll.objects.link(o)
    return o

def load(path, coll):
    before=set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(path),bone_heuristic='BLENDER')
    for ob in set(sc.objects)-before:
        # glTF uses a temporary unit sphere to represent attachment empties.
        if ob.type=='MESH' and ob.name.startswith('Icosphere') and not ob.data.materials:
            bpy.data.objects.remove(ob,do_unlink=True)
            continue
        assign(ob,coll)

load(OUT.parent/'SK_WLG_Player.glb', cast)
load(PROJECT/'Blender'/'BlueHour'/'02_Edge'/'Radio.glb',prop)
rig=next(o for o in cast.objects if o.type=='ARMATURE')
rig.name='Denis'
rig.data.display_type='OCTAHEDRAL'
radio=next(o for o in prop.objects if o.name=='Root')
radio.name='Radio · WLG 04'
button=next(o for o in prop.objects if o.name=='PTT')
button0=button.location.copy()
rb=rig.data.bones
pb=rig.pose.bones
rest={b.name:b.head_local.copy() for b in rb}
local={b.name:b.matrix_local.to_quaternion() for b in rb}
armspan=(rest['hand_l']-rest['lowerarm_l']).normalized()
palm_basis=axes(armspan, X)
back,along,thumb=palm_basis@X,palm_basis@Y,-(palm_basis@Z)
# Receiver faces the player. Its battery clip sits between the distal pads.
seat=rest['hand_l']-.050*back+.079*along-.050*thumb
prop0=Matrix.Translation(seat) @ basis(-along,-back,thumb).to_matrix().to_4x4()
radio.parent=rig
radio.parent_type='BONE'
radio.parent_bone='hand_l'
parent0=rb['hand_l'].matrix_local @ Matrix.Translation(Y*rb['hand_l'].length)
radio.matrix_parent_inverse=Matrix.Identity(4)
radio.matrix_basis=parent0.inverted() @ prop0
for ob in prop.objects:
    if ob.type=='EMPTY':
        ob.empty_display_size=.01
        ob.hide_set(True)

# All quaternions below are deformations in armature space. Convert each
# to the corresponding rest-bone local coordinates before setting keys.
previous={}
def pose(f):
    cur={}
    def solve(name, orientation=None):
        if name in cur:return cur[name]
        parent=rb[name].parent
        if parent:
            base,origin=solve(parent.name)
            p=origin+base@(rest[name]-rest[parent.name])
        else:
            base,p=I,rest[name]
        if orientation is None:
            cur[name]=(base,p)
        else:
            chan=local[name]
            delta=chan.inverted() @ base.inverted() @ orientation @ chan
            delta.normalize()
            if name in previous and previous[name].dot(delta)<0:delta.negate()
            previous[name]=delta.copy()
            bone=pb[name]
            bone.rotation_mode='QUATERNION'
            bone.rotation_quaternion=delta
            bone.keyframe_insert(data_path='rotation_quaternion',frame=f,group=name)
            cur[name]=(orientation,p)
        return cur[name]

    a=lambda lo,hi:ramp(f,lo,hi)
    breathe=sin(f*pi/39.-.66)
    reach=a(7,31)+.052*(a(19,31)-a(31,40))
    inspect=a(26,42)-a(50,60)
    front=a(6,29)
    headturn=a(52,63)
    answer=a(55,69)
    pivot=a(58,76)
    relax=a(67,92)
    startle=a(51,58)-a(58,68)
    lift=reach-.114*answer-.28*relax
    pause=a(34,40)-a(42,48)
    sway=sin(f*pi/51.)
    chestyaw=-3.6-2.8*front+18.*pivot+2.9*startle
    chestnod=1.1+3.4*front+1.5*inspect-3.85*answer+.37*breathe
    chesttilt=.2+.59*sway-1.4*inspect+1.1*pivot
    for i,share in enumerate((.11,.29,.51,.76,1.),1):
        chest=attitude(chestyaw*share,chestnod*share,chesttilt*share)
        solve(f'spine_{i:02d}',chest)
    yaw=-7.+24.*a(4,23)-3.*inspect+42.*headturn-5.8*a(63,72)+2.2*a(75,90)
    nod=3.+18.*a(8,24)+4.8*inspect+1.3*pause-23.*headturn-4.*startle+1.8*relax+.46*breathe
    roll=-2.3-2.9*inspect+4.4*startle+5.*answer-2.1*relax
    # Distribute the turn so the chin clears the upper fold of the scarf.
    for name,p in (('neck_01',.23),('neck_02',.58),('head',1.)):
        solve(name,attitude(chestyaw+(yaw-chestyaw)*p,chestnod+(nod-chestnod)*p,
                            chesttilt+(roll-chesttilt)*p))
    solve('clavicle_l', chest @ q(Y,-3.6*lift-1.2*startle) @ q(Z,-5.7*lift))
    solve('clavicle_r', chest @ q(Y,1.3*startle-.85*lift))
    # Solve shoulder, elbow and wrist analytically. The pole keeps the
    # elbow clear of the coat even when the head turns over the receiver.
    shoulder=solve('clavicle_l')[1]+cur['clavicle_l'][0]@(rest['upperarm_l']-rest['clavicle_l'])
    wrist=V((.311-.041*lift+.014*answer+.0021*sway,
             -.245-.183*lift-.012*inspect+.019*relax+.0021*breathe,
              1.027+.332*lift+.008*inspect+.016*startle+.003*breathe))
    arm=wrist-shoulder
    length=arm.length
    v=arm.normalized()
    pole=V((.62,.36,-1.))
    pole=(pole-v*v.dot(pole)).normalized()
    A=rest['lowerarm_l']-rest['upperarm_l']
    B=rest['hand_l']-rest['lowerarm_l']
    assert abs(A.length-B.length)<length<A.length+B.length
    s=(A.length_squared-B.length_squared+length*length)/(2.*length)
    elbow=shoulder+s*v+sqrt(A.length_squared-s*s)*pole
    R=A.rotation_difference(elbow-shoulder)
    solve('upperarm_l',R)
    # Radio leans gradually toward the eyes as it comes off the belt.
    guide=q(Z,-17.-4.8*lift+7.4*answer) @ q(X,15.-15.*lift-2.1*inspect+1.7*pause) @ q(Y,3.8+1.6*lift-1.8*answer)
    grip=axes(guide@(-Y),guide@X)
    fore=axes(wrist-elbow,guide@X) @ palm_basis.inverted()
    solve('lowerarm_l',fore)
    hand=grip @ palm_basis.inverted()
    check=solve('hand_l',hand)[1]
    assert (check-wrist).length<1.e-5
    # Opposed thumb. Each phalanx has its own curl, distributed around
    # the antenna end of the belt clip and the lower battery housing.
    squeeze=.47+.27*lift+.31*startle+.18*pause-.13*relax+.03*breathe
    angles=((40.,66.,91.),(39.,72.,97.),(39.,84.,105.),(28.,67.,88.))
    for j,digit in enumerate(('index','middle','ring','pinky')):
        keys=[digit+f'_{i:02d}_l' for i in range(1,4)]
        vectors=[rest[keys[i+1]]-rest[keys[i]] for i in range(2)]
        vectors.append(-1.12*back+(.22*(7.55,8.22,7.71,6.4)[j])*along+
                       .01*(3.33,1.13,-1.07,-3.11)[j]*thumb)
        for k,key in enumerate(keys):
            turn=angles[j][k]+(squeeze-.5)*(1.7+2.8*k)
            spread=(.045,.012,-.028,-.083)[j]/(k+1)
            desired=q(thumb,-turn)@along+thumb*spread
            solve(key,hand @ vectors[k].rotation_difference(desired))
    def vec(x,y,z):return x*back+y*along+z*thumb
    for i,(v,w) in enumerate((
        ((-1.33,1.60,.98),(-1.83,1.39,.14)),
        ((-.71,1.61,.49),(-1.69,.55,-.33)),
        ((-.66,2.01,-.31),(-2.01,.18,-.46-.18*pause)))):
        solve(f'thumb_{i+1:02d}_l',hand @ vec(*v).rotation_difference(vec(*w)))
    # Secondary action on the free hand. The elbow, palm and fingers lag
    # the shoulder turn by a few frames, then settle with the breathing.
    lag=a(61,81)
    side=attitude(chestyaw, chestnod, chesttilt)
    swing=side @ q(Y,4.7+2.2*lift-6.1*startle) @ q(X,3.-3.3*lag+.71*breathe)
    solve('upperarm_r',swing)
    free=swing @ q(X,-7.-3.*lift-8.*startle+3.*relax)
    solve('lowerarm_r',free)
    palm=free @ q(Y,3.1-2.*lag)
    solve('hand_r',palm)
    for j,digit in enumerate(('index','middle','ring','pinky','thumb')):
        for k in range(1,4):
            curl=(4.3+1.1*j+3.1*lift+6.6*startle-2.8*relax+.47*breathe)*k
            solve(f'{digit}_{k:02d}_r',palm @ q(Y,-curl*(.43 if j==4 else 1.)))
    button.location=button0+Y*(.00085*pause)
    button.keyframe_insert(data_path='location',frame=f)

for f in sorted(set(range(1,97,3))|{31,42,52,54,56,58,60,62,63,65,68,72,96}):
    pose(f)
rig.animation_data.action.name='Denis · The call'
button.animation_data.action.name='PTT · Push to talk'
# The fitted portrait uses separate left/right landmarks. Only the front
# face is affected, even though the cropped hair uses the same albedo.
actor=bpy.data.objects['SK_WLG_Player']
slot=actor.data.materials.find('M_Player_Portrait')
assert slot>=0
front_ids={i for p in actor.data.polygons if p.material_index==slot for i in p.vertices}
base=actor.shape_key_add(name='Basis')
blink=actor.shape_key_add(name='Blink')
brow=actor.shape_key_add(name='BrowUp')
look=actor.shape_key_add(name='Read')
def weight(x,r0,r1):
    a=min(1.,max(0.,(r1-abs(x))/(r1-r0)))
    return a*a*(3.-2.*a)
for i in front_ids:
    x,y,z=base.data[i].co
    if y>-.063:continue
    dx=abs(x)-.0476
    dz=z-(1.6508 if x>0 else 1.6536)
    eye=weight(dx,.019,.032)*weight(dz,.009,.021)
    blink.data[i].co.z-=eye*(dz+.0023)*.959
    blink.data[i].co.y+=eye*.0015
    brow.data[i].co.z+=weight(dx,.023,.045)*weight(dz-.024,.008,.021)*(.008 if x>0 else .004)
    look.data[i].co.z-=weight(dx,.009,.024)*weight(dz,.005,.014)*.0029
    look.data[i].co.x+=weight(dx,.008,.023)*weight(dz,.005,.014)*.0023
for target,keys in [
    (blink,[(1,0),(8,0),(10,1),(13,0),(53,0),(55,1),(58,0),(83,0),(85,1),(89,0),(96,0)]),
    (brow,[(1,.06),(22,.16),(31,.22),(42,.0),(51,.04),(57,1.),(71,.59),(96,.41)]),
    (look,[(1,0),(5,0),(15,1),(47,1),(53,0),(96,0)])]:
    for frame,value in keys:
        target.value=value
        target.keyframe_insert(data_path='value',frame=frame)
actor.data.shape_keys.animation_data.action.name='Denis · The door'
for frame,label in ((1,'Static'),(8,'Receiver up'),(30,'Read'),(40,'PTT'),(52,'At the door'),(63,'Look up'),(78,'Listen')):
    sc.timeline_markers.new(label,frame=frame)
sc.frame_set(31)
bpy.context.view_layer.update()

# A shallow practical set. The thin line of warm light through the right
# jamb makes the change in Denis' attention readable before the cut.
world=bpy.data.worlds.new('Blue hour')
sc.world=world
world.use_nodes=True
world.node_tree.nodes.get('Background').inputs[0].default_value=(.24,.39,.65,1)
world.node_tree.nodes.get('Background').inputs[1].default_value=.31
def material(name,col,strength=0):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*col,1)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*col,1)
    bs.inputs['Roughness'].default_value=.73
    if strength:
        bs.inputs['Emission Color'].default_value=(*col,1)
        bs.inputs['Emission Strength'].default_value=strength
    return m

w1=material('Timber · Ink',(.061,.083,.118))
w2=material('Timber · Pine',(.051,.067,.095))
trim=material('Casing',(.022,.031,.045))
amber=material('Hall light',(1.,.51,.158),3.7)
sky=material('Frosted glass',(.083,.225,.42),.72)
shadow=material('Bight',(.032,.039,.043))
wood=material('Post',(.093,.048,.036))
steel=material('Antique brass',(.35,.17,.047))
steel.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=.74
def box(name,loc,dimensions,mat,bevel=.004):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    ob=assign(bpy.context.object,setpieces)
    ob.name=name
    ob.data.materials.append(mat)
    ob.dimensions=dimensions
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        b=ob.modifiers.new('Planed edges','BEVEL')
        b.width=bevel
        b.segments=2
    return ob
box('Floor',(0,0,-.076),(8.,9.,.12),wood)
box('Boards · backing',(0,1.58,1.4),(5.,.075,3.),shadow)
for b in range(13):
    box('Boards',(0,1.50,.123+b*.233),(5.,.124,.230),w1 if b%2==0 else w2,.012)
box('Window · blue hour',(-1.22,1.365,1.52),(1.24,.048,1.37),sky)
for x in (-1.84,-1.23,-.60):
    box('Window · stile',(x,1.28,1.52),(.071,.155,1.45),trim)
for z in (.824,1.67,2.218):
    box('Window · muntin',(-1.22,1.28,z),(1.30,.16,.054 if z>1 else .096),trim)
box('Window · sill',(-1.22,1.20,.809),(1.53,.31,.06),w2)
box('Door · jamb',(.7,1.105,1.20),(.104,.205,2.42),wood,.011)
box('Door · reveal',(.783,1.135,1.2),(.031,.158,2.40),trim,.002)
box('Door · light through gap',(.846,1.137,1.2),(.109,.015,2.40),amber,.002)
box('Door · panel',(1.449,1.064,1.215),(1.146,.10,2.43),wood,.011)
for x in (.90,.95,1.32):
    box('Door · casing',(x,.99,1.215),(.035,.06,2.43),w2,.006)
box('Door · escutcheon',(.983,.952,1.175),(.052,.048,.146),steel)
box('Door · handle',(1.049,.896,1.168),(.169,.063,.029),steel,.012)
def area(name,loc,target,w,color,size,h=None):
    data=bpy.data.lights.new(name,'AREA')
    data.energy=w
    data.color=color
    data.shape='RECTANGLE' if h else 'DISK'
    data.size=size
    if h:data.size_y=h
    o=bpy.data.objects.new(name,data)
    lamps.objects.link(o)
    o.location=loc
    point(o,target)
    return o
area('Window · softbox',(-1.23,-1.28,2.41),(0,0,1.42),63,(.57,.79,1.),1.48)
area('Hall · key',(1.24,-.82,1.94),(0,0,1.46),51,(1.,.685,.424),.92,1.28)
area('Hall · kick',(.72,.60,1.85),(0,0,1.32),52,(1.,.51,.183),.3,1.1)
area('Window · rim',(-.87,.49,2.19),(0,-.11,1.46),37,(.29,.62,1.),.61,.91)
area('Catchlight',(-.15,-1.17,2.56),(0,-.08,1.68),13,(.88,.97,1.),.84,.13)
cam=bpy.data.objects.new('Camera · Receiver',bpy.data.cameras.new('55 mm'))
lamps.objects.link(cam)
sc.camera=cam
cam.data.lens=65.
cam.data.dof.use_dof=True
cam.data.dof.aperture_fstop=6.3
cam.data.dof.aperture_blades=8
for frame,position,aim in (
        (1,(.32,-2.712,1.534),(.089,-.09,1.398)),
        (31,(.275,-2.39,1.551),(.079,-.128,1.474)),
        (53,(.252,-2.31,1.578),(.082,-.129,1.479)),
        (70,(.232,-2.33,1.565),(.109,-.120,1.482)),
        (96,(.214,-2.39,1.556),(.117,-.11,1.47))):
    cam.location=position
    point(cam,aim)
    cam.data.dof.focus_distance=(V((.048,-.202,1.608))-cam.location).length
    cam.keyframe_insert(data_path='location',frame=frame)
    cam.keyframe_insert(data_path='rotation_euler',frame=frame)
    cam.data.keyframe_insert(data_path='dof.focus_distance',frame=frame)
for o in lamps.objects:o.hide_set(True)
for area_ui in bpy.context.screen.areas:
    if area_ui.type=='VIEW_3D':
        space=area_ui.spaces.active
        space.overlay.show_overlays=False
        space.region_3d.view_perspective='CAMERA'
        space.shading.color_type='TEXTURE'
        space.shading.studio_light='paint.sl'
        space.shading.show_shadows=True
        space.shading.show_cavity=True
        space.shading.cavity_type='WORLD'

sc.frame_set(31)
def select_cast():
    bpy.ops.object.select_all(action='DESELECT')
    for ob in list(cast.objects)+list(prop.objects):
        ob.select_set(True)
    bpy.context.view_layer.objects.active=rig
if not TEST:
    select_cast()
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Denis.blend'))
    bpy.ops.export_scene.gltf(
        filepath=str(OUT/'Denis.glb'),export_format='GLB',use_selection=True,
        export_animations=True, export_frame_range=True,export_force_sampling=True,
        export_animation_mode='SCENE', export_anim_scene_split_object=False,
        export_skins=True,export_cameras=False,export_lights=False,export_yup=True,
        export_morph=True,export_morph_animation=True,export_morph_normal=False,export_try_sparse_sk=True)
if TEST or 'render' in ARGS:
    sc.cycles.samples=3
    sc.cycles.max_bounces=1
    sc.cycles.use_denoising=True
    sc.cycles.denoising_quality='FAST'
    sc.cycles.denoising_prefilter='FAST'
    sc.render.threads=3
    sc.render.resolution_x,sc.render.resolution_y=640,480
    picks=next((x for x in ARGS if x.startswith('frames=')),'frames=1,32,63,92')
    frames=range(1,LENGTH+1) if 'render' in ARGS else (int(x) for x in picks[7:].split(','))
    for i in frames:
        sc.frame_set(i)
        sc.render.filepath=str(TEMP / 'portrait' / f'denis{i:03d}.png')
        bpy.ops.render.render(write_still=True)
