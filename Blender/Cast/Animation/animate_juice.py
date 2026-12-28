"""Blender 5.1. Run in background with --factory-startup --python-exit-code 1.
Run build_cast.py first to regenerate the three rest meshes if needed.
Default writes the packed Blender scene and an animated glTF. -- test renders
a few blocking frames. Use Blender -b Juice.blend -a for the full sequence.
"""
import bpy
import math
import sys
import random
from mathutils import Vector, Quaternion, Euler, Matrix
from pathlib import Path
from math import sin, cos, pi, radians
OUT=Path(__file__).resolve().parent
CAST=OUT.parent
BLUE=CAST.parent/'BlueHour'
CACHE=CAST.parents[1]/'Local'/'JuiceAnim'
CACHE.mkdir(exist_ok=True,parents=True)
ARGS=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
FPS=24
END=144
V=Vector
rng=random.Random(3107)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='LS_Flipendo • За дверью'
sc.frame_start=1
sc.frame_end=END
sc.render.fps=FPS
sc.render.engine='CYCLES'
sc.cycles.device='CPU'
sc.cycles.samples=6
sc.cycles.use_denoising=True
sc.cycles.use_adaptive_sampling=False
sc.cycles.max_bounces=3
sc.cycles.diffuse_bounces=1
sc.cycles.glossy_bounces=1
sc.cycles.transparent_max_bounces=5
sc.cycles.sample_clamp_indirect=3.0
sc.cycles.use_animated_seed=False
sc.render.use_persistent_data=True
sc.render.resolution_percentage=100
sc.render.resolution_x=1280
sc.render.resolution_y=720
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.render.image_settings.compression=20
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.25
sc.render.film_transparent=False
world=bpy.data.worlds.new('Сумерки')
world.use_nodes=True
world.node_tree.nodes.get('Background').inputs[0].default_value=(.092,.153,.28,1)
world.node_tree.nodes.get('Background').inputs[1].default_value=.31
sc.world=world
def group(name):
    col=bpy.data.collections.new(name)
    sc.collection.children.link(col)
    return col
actor=group('01  Джус • скелет и костюм')
porch=group('02  Старая дверь WC')
room=group('03  Стримхата')
decor=group('04  Огоньки и ель')
rigs=group('05  Камера и свет')
effects=group('06  Цитрин')
def into(o,col):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)
    return o
def glb(path,col):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path),bone_heuristic='BLENDER',import_pack_images=True)
    for o in set(bpy.data.objects)-before:
        if o.type=='MESH' and o.name.startswith('Icosphere') and not o.data.materials:
            bpy.data.objects.remove(o,do_unlink=True)
            continue
        into(o,col)
        o.animation_data_clear()
def material(name,color,rough=.68,metal=0.,light=0.):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if light:
        p.inputs['Emission Color'].default_value=(*color,1)
        p.inputs['Emission Strength'].default_value=light
    m.diffuse_color=(*color,1)
    return m
def box(name,loc,dimensions,m,bevel=.004,col=room):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=into(bpy.context.object,col)
    o.name=name
    o.dimensions=dimensions
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        b=o.modifiers.new('Мягкая кромка','BEVEL')
        b.width=bevel
        b.segments=3
        b.harden_normals=True
    o.data.materials.append(m)
    return o
def bead(name,pos,r,m,col=decor):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=10,radius=r,location=pos)
    o=into(bpy.context.object,col)
    o.name=name
    o.data.materials.append(m)
    for p in o.data.polygons:p.use_smooth=True
    return o
def line(name,points,width,m,col=decor):
    path=bpy.data.curves.new(name,'CURVE')
    path.dimensions='3D'
    path.bevel_resolution=3
    path.bevel_depth=width
    path.resolution_u=4
    s=path.splines.new('POLY')
    s.points.add(len(points)-1)
    for p,x in zip(s.points,points):p.co=(*x,1)
    o=bpy.data.objects.new(name,path)
    col.objects.link(o)
    path.materials.append(m)
    return o
def aim(o,t):
    o.rotation_euler=(V(t)-o.location).to_track_quat('-Z','Y').to_euler()
def lamp(name,pos,color,power,radius,point_at=None):
    ld=bpy.data.lights.new(name,'AREA' if point_at else 'POINT')
    o=bpy.data.objects.new(name,ld)
    rigs.objects.link(o)
    o.location=pos
    ld.energy=power
    ld.color=color
    if point_at:
        ld.shape='DISK'
        ld.size=radius
        aim(o,point_at)
    else:
        ld.shadow_soft_size=radius
    return o
def key(obj,prop,f,val):
    setattr(obj,prop,val)
    obj.keyframe_insert(data_path=prop,frame=f)
def axis_keys(o,axis,pairs):
    o.rotation_mode='QUATERNION'
    for f,ang in pairs:
        key(o,'rotation_quaternion',f,Quaternion(axis,radians(ang)))
def bone_angles(name,poses):
    b=arm.pose.bones[name]
    b.rotation_mode='QUATERNION'
    r=b.bone.matrix_local.to_quaternion()
    for f,x,y,z in poses:
        q=Euler(tuple(map(radians,(x,y,z))),'XYZ').to_quaternion()
        key(b,'rotation_quaternion',f,r.inverted()@q@r)
def named(o,name):
    if o.animation_data and o.animation_data.action:
        o.animation_data.action.name=name

glb(BLUE/'06_House'/'WC.glb',porch)
glb(CAST/'SK_WLG_Juice.glb',actor)
arm=next(o for o in actor.objects if o.type=='ARMATURE')
man=next(o for o in actor.objects if o.type=='MESH')
door=bpy.data.objects['Door']
front=bpy.data.objects['Root']
front.rotation_mode='XYZ'
front.rotation_euler.z=-pi/2
axis_keys(door,(0,0,1),[(1,0),(13,0),(20,-5),(29,-26),(42,-54),(49,-54.4),(60,-56),
                          (74,-56),(84,-62),(99,-79),(112,-82),(125,-81),(144,-81)])
axis_keys(bpy.data.objects['Lock'],(1,0,0),[(1,0),(5,0),(9,90),(144,90)])
axis_keys(bpy.data.objects['Handle'],(1,0,0),[(1,0),(8,0),(13,26),(19,26),(24,12),(30,0),(144,0)])
for f,s in [(1,1.),(11,1.),(14,.002),(144,.002)]:
    key(bpy.data.objects['ThresholdLight'],'scale',f,(s,s,s))
for obj in porch.objects:named(obj,'WC • '+obj.name)
for f,t in [(1,'Щелчок замка'),(13,'Ручка'),(31,'Просвет'),(47,'Выглядывает'),(63,'Ищет взглядом'),
            (77,'Заметил Дениса'),(97,'Палочка'),(112,'Замах'),(121,'Флипендо!'),(137,'Пауза')]:
    sc.timeline_markers.new(t,frame=f)

# Weight transfer, separate spine arcs and head leads. Pose axes are in
# Blender armature space, independent of the importer's edit-bone roll.
root=arm.pose.bones['root']
for f,x,y,z in [(1,-.068,.74,.03),(17,-.068,.74,.03),(30,-.025,.61,.02),(42,.049,.50,.032),
                (52,.043,.48,.03),(66,.054,.48,.029),(78,.046,.452,.036),(92,.045,.36,.025),
                (102,.019,.283,.031),(112,.024,.293,.038),(121,.019,.235,.027),(130,.018,.24,.029),
                (144,.018,.245,.031)]:
    key(root,'location',f,root.bone.matrix_local.to_quaternion().inverted()@V((x,y,z)))
trunk=[(1,2,-2,-7),(18,2,-2,-7),(31,6,6,-6),(44,12,16,0),(52,10,14,2),(66,11,15,2),
       (75,8,12,0),(86,5,8,3),(101,1,1,7),(111,-2,-2,4),(121,7,3,14),(129,5,2,10),(144,3,1,9)]
for i,factor in enumerate([.08,.14,.24,.31,.23],1):
    bone_angles('spine_%02d'%i,[(f,x*factor,y*factor,z*factor) for f,x,y,z in trunk])
neck=[(1,3,0,-12),(18,4,0,-12),(30,2,4,-5),(43,-9,4,-14),(51,-11,2,-17),
      (58,-9,1,-17),(64,-10,-6,9),(72,-11,-5,13),(78,-8,-3,-5),(83,-12,-4,-7),
      (94,-4,-5,-12),(104,-2,-4,-12),(112,5,1,-12),(120,-11,-4,-21),(127,-8,-3,-18),(144,-5,-2,-17)]
for name,a in [('neck_01',.18),('neck_02',.30),('head',.52)]:
    bone_angles(name,[(f,x*a,y*a,z*a) for f,x,y,z in neck])
bone_angles('jaw',[(1,0,0,0),(52,0,0,0),(62,3,0,0),(74,0,0,0),(103,0,0,0),
                   (109,5,0,0),(113,2,0,0),(117,7,0,0),(120,3,0,0),(124,7,0,0),(130,0,0,0),(144,0,0,0)])
bone_angles('upperarm_r',[(1,12,-4,12),(24,10,-4,14),(44,11,-4,13),(72,12,-6,14),
                          (83,8,-3,15),(99,-5,-5,10),(110,-1,2,-1),(120,-27,-3,10),
                          (128,-20,-2,9),(144,-8,-4,9)])
bone_angles('lowerarm_r',[(1,20,2,24),(26,16,1,24),(52,19,3,20),(75,17,4,22),
                          (87,6,2,19),(99,-14,1,15),(111,-36,-3,18),(120,31,9,21),
                          (129,21,6,18),(144,8,6,15)])
bone_angles('hand_r',[(1,-16,8,0),(45,-16,10,-2),(72,-15,8,0),(86,-8,14,0),
                      (99,12,7,-4),(110,8,0,-8),(114,17,4,-3),(120,-39,18,4),(128,-24,14,2),(144,-14,11,0)])
bone_angles('upperarm_l',[(1,-11,7,-15),(25,-20,10,-20),(42,-7,14,-16),(70,-6,11,-16),
                          (94,8,13,-8),(112,-3,12,-12),(122,7,14,-9),(144,2,13,-12)])
bone_angles('lowerarm_l',[(1,-26,4,-30),(18,-39,8,-38),(35,-30,6,-21),(55,-15,5,-12),
                          (87,-13,4,-8),(113,-26,7,-12),(126,-5,4,-9),(144,-14,6,-10)])
bone_angles('hand_l',[(1,-9,0,8),(20,13,6,14),(46,-9,0,3),(105,-5,3,6),(123,-8,0,3),(144,-3,2,3)])
for i,finger in enumerate(('index','middle','ring','pinky')):
    for j in (1,2,3):
        bone_angles(f'{finger}_{j:02}_l',[(1,0,4+i*2,0),(17,0,16+i*2,2),(32,0,3+i,1),
                                          (101,0,6+i*1.5,1),(123,0,11+i*2,3),(144,0,5+i,1)])
for side,sg in [('l',1),('r',-1)]:
    bone_angles('thigh_'+side,[(1,-4*sg,0,0),(19,0,0,0),(37,10*sg,0,0),(51,3*sg,0,0),(79,2*sg,0,0),
                               (94,-9*sg,0,0),(105,0,0,0),(117,-6*sg,0,0),(133,0,0,0),(144,0,0,0)])
    bone_angles('calf_'+side,[(1,0,0,0),(22,-7+sg*5,0,0),(39,0,0,0),(79,0,0,0),(91,-6-sg*5,0,0),
                              (102,0,0,0),(124,-2,0,0),(144,0,0,0)])
named(arm,'Juice • Из-за двери • 24 fps')

# Animate only the front of the portrait. Rims and scar stay rigid on the head.
face_slot=next(i for i,m in enumerate(man.data.materials) if m.name=='M_Juice_Portrait')
front_ids={i for p in man.data.polygons if p.material_index==face_slot for i in p.vertices}
base=man.shape_key_add(name='Basis')
blink=man.shape_key_add(name='Blink')
arch=man.shape_key_add(name='BrowUp')
def soft_edge(d,r0,r1):
    a=min(1.,max(0.,(r1-abs(d))/(r1-r0)))
    return a*a*(3.-2.*a)
for i in front_ids:
    x,y,z=base.data[i].co
    if y>-.063:continue
    dx=abs(x)-.045
    dz=z-1.6484
    seal=soft_edge(dx,.016,.029)*soft_edge(dz,.009,.023)
    blink.data[i].co.z-=seal*(dz+.002)*.963
    blink.data[i].co.y+=seal*.0018
    arch.data[i].co.z+=soft_edge(dx,.022,.04)*soft_edge(dz-.024,.008,.02)*(.006 if x>0 else .002)
for f,val in [(1,0.),(57,0.),(59,1.),(62,0.),(94,0.),(96,1.),(99,0.),(118,0.),(121,.45),(125,0.),(144,0.)]:
    key(blink,'value',f,val)
for f,val in [(1,0.),(43,.24),(53,.1),(66,.82),(75,.72),(81,1.),(92,.11),(108,.4),(118,.0),(133,.54),(144,.44)]:
    key(arch,'value',f,val)
named(man.data.shape_keys,'Джус • Взгляд')


wood=material('Обшивка • табачный дуб',(.137,.053,.025))
carved=material('Фаска • карамель',(.292,.108,.043))
lacquer=material('Морёная ель',(.023,.063,.078))
dark=material('Тени • сосна',(.009,.013,.024))
tile=[material('Фаянс '+str(i),(.048+.009*i,.132+.018*i,.196+.015*i),.27) for i in range(3)]
chalk=material('Светлая эмаль',(.72,.72,.61),.38)
red=material('Ягоды',(.39,.016,.018),.28)
pine=material('Еловые ветви',(.012,.097,.049))
copper=bpy.data.materials['M_Brass']
box('Межплиточные швы',(0,1.51,1.25),(3,.08,2.54),dark)
for j in range(5,14):
    for k in range(-4,5):
        box('Плитка',(.337*k+.1685*(j%2),1.46,.17*j),(.332,.042,.165),rng.choice(tile),.006)
box('Матовый пол',(0,0,-.055),(5,5,.11),wood)
for s in (-1,1):
    box('Стена',(s*1.52,.025,1.35),(2.01,.073,2.7),lacquer)
    for j in range(12):
        box('Бревно',(s*1.52,-.027,.12+j*.238),(1.99,.076,.236),wood,.015)
    for i in range(4):
        box('Бусина',(s*.678,-.077,.81+i*.427),(.022,.035,.43),carved,.006)
    box('Стена за дверью',(s*1.44,.78,1.2),(.07,1.46,2.56),lacquer)
box('Перемычка',(0,0,2.58),(2.8,.24,.82),wood)
# A little bathroom shelf, a brass pipe and folded guest towels.
line('Горячая вода',[(.62,1.27,.20),(.62,1.27,1.98),(.60,1.27,2.),(.13,1.27,2.)],.014,copper,room)
box('Полка',(.46,1.295,1.285),(.69,.235,.034),wood,.009)
for i in range(3):
    box('Полотенце',(.43+sin(i)*.023,1.30,1.335+.054*i),(.29,.181,.057),chalk if i!=1 else lacquer,.02)
for i in (0,1):
    box('Флакон',(i*.103+.14,1.285,1.381),(.086,.09,.157),red if i else chalk,.022)
    box('Крышка',(i*.103+.14,1.285,1.48),(.037,.037,.041),copper,.008)
for z in [1.73,1.88]:
    line('Полотенцесушитель',[(.62,1.28,z),(.11,1.28,z)],.011,copper,room)
box('Сложенное полотенце',(.246,1.257,1.71),(.19,.035,.372),lacquer,.01)
for z in [1.548,1.568]:
    box('Полоска',(.246,1.237,z),(.188,.006,.007),chalk,.002)
# Lights are self-luminous geometry, on fixed wiring around the frame.
frost=material('Холодная лампа',(.16,.71,1.),.29,0,5.)
honey=material('Медовая лампа',(1.,.32,.052),.31,0,9.)
for s in (-1,1):
    def strand(t):
        return (s*(.712+.044*sin(t*9)), -.145+.024*sin(t*11),.91+t*1.35)
    line('Гирлянда',[strand(i/90) for i in range(91)],.006,dark)
    for i in range(10):
        xyz=V(strand(.04+.1*i))
        bead('Маленький патрон',xyz,.015,copper)
        bead('Иней' if i%3==0 else 'Мёд',xyz+V((.015*s,-.013,-.024)),.02,frost if i%3==0 else honey)
    for f in [1.13,1.81]:
        lamp('Гирлянда',(s*.71,-.20,f),(1.,.39,.10),.53,.08)
def sag(t):
    return (.82*t,-.206,2.06+.20*t*t)
line('Растяжка',[sag(i/50) for i in range(-50,51)],.005,dark)
for k in range(-7,8):
    p=V(sag(k/7))
    bead('Патрон',p,.012,dark)
    bead('Свет',p+V((.0,-.004,-.024)),.022,honey if k%4 else frost)
sc.camera=bpy.data.objects.new('Камера • взгляд Дениса',bpy.data.cameras.new('Стримхата'))
cam=sc.camera
rigs.objects.link(cam)
cam.data.clip_start=.035
cam.data.clip_end=30.
cam.data.dof.use_dof=True
cam.data.dof.aperture_fstop=5.6
def dolly(f,eye,target,lens):
    cam.location=eye
    aim(cam,target)
    cam.keyframe_insert(data_path='location',frame=f)
    cam.keyframe_insert(data_path='rotation_euler',frame=f)
    key(cam.data,'lens',f,lens)
    key(cam.data.dof,'focus_distance',f,(V(eye)-V(target)).length)
dolly(1,(-.19,-2.61,1.395),(.0,0,1.42),46)
dolly(19,(-.155,-2.49,1.42),(.01,0,1.44),47)
dolly(42,(.085,-1.69,1.54),(.16,.18,1.57),55)
dolly(56,(.155,-1.48,1.56),(.18,.19,1.585),59)
dolly(76,(.175,-1.42,1.574),(.18,.192,1.585),60)
dolly(95,(.23,-1.635,1.558),(.055,.105,1.547),56)
dolly(111,(.259,-1.719,1.518),(.01,.08,1.521),54)
dolly(121,(.25,-1.686,1.512),(.026,.06,1.546),55)
dolly(129,(.237,-1.745,1.511),(.014,.085,1.52),54)
dolly(144,(.224,-1.722,1.51),(.012,.085,1.52),55)
named(cam,'Наезд на Джуса')
lamp('Тёплый ключ',(.34,-1.19,2.08),(1.,.68,.44),49,.86,(.16,.22,1.61))
lamp('Синий контур',(-.34,.86,2.23),(.25,.55,1.),63,.7,(.0,.2,1.48))
lamp('Стол',(-1.27,-1.4,1.85),(1.,.50,.24),39,.99,(0.,0.,1.4))
lamp('Снег за окном',(1.31,-.92,1.83),(.2,.52,1.),33,.8,(0.,.04,1.42))
lamp('Ночник',(-.56,1.064,1.766),(.09,.43,.98),4.4,.37)
# The little crystal is part of the skinned mesh. The lamp follows the
# evaluated tip, rather than a second hand-animated path.
tip_slot=next(i for i,m in enumerate(man.data.materials) if m.name=='M_Juice_Citrine')
wand_group=man.vertex_groups['FX_Wand'].index
vs={i for p in man.data.polygons if p.material_index==tip_slot for i in p.vertices
    if any(g.group==wand_group and g.weight>.5 for g in man.data.vertices[i].groups)}
center=sum((man.data.vertices[i].co for i in vs),V())/len(vs)
assert center.z>1.6 and center.x<-.2,center
wand=arm.data.bones['FX_Wand']
spark=lamp('Цитрин • отблеск',center,(1.,.342,.038),.08,.054)
def follow(o):
    o.parent=arm
    o.parent_type='BONE'
    o.parent_bone=wand.name
    o.matrix_parent_inverse=(arm.matrix_world@wand.matrix_local@Matrix.Translation((0,wand.length,0))).inverted()
follow(spark)
for f,p in [(1,.06),(91,.09),(100,.68),(109,.4),(116,1.7),(120,8.),(124,3.),(131,.31),(144,.12)]:
    key(spark.data,'energy',f,p)
gem=man.data.materials[tip_slot].node_tree.nodes.get('Principled BSDF')
for f,p in [(1,.78),(95,.86),(102,2.4),(113,3.8),(120,15.),(126,4.),(134,1.1),(144,.85)]:
    key(gem.inputs['Emission Strength'],'default_value',f,p)
for i in range(20):
    a=2*pi*rng.random()
    dz=rng.uniform(-.45,1.25)
    r=rng.uniform(.035,.145)
    o=bead('Искра',center,.0036 if i%4 else .005,honey,effects)
    follow(o)
    f=rng.randint(106,122)
    home=center+V((r*cos(a)*.12,r*sin(a)*.12,.01))
    far=center+V((r*cos(a),r*sin(a),r*dz))
    key(o,'location',f,home)
    key(o,'location',f+14,far)
    for dt,k in [(0,.001),(4,1.05),(14,.001)]:
        key(o,'scale',f+dt,(k,k,k))
# Open on the hero pose when the file is opened for inspection.
sc.frame_set(62)
sc.render.filepath='//Frames/Juice_'
def render(f,mode):
    sc.frame_set(f)
    bpy.context.view_layer.update()
    h=arm.pose.bones['head']
    print('POSE',f,'head',tuple(round(x,3) for x in h.head),'tip',tuple(round(x,3) for x in spark.matrix_world.translation))
    sc.render.filepath=str(CACHE/(mode+'_%03d.png'%f))
    bpy.ops.render.render(write_still=True)
if 'test' in ARGS:
    sc.render.resolution_percentage=60
    sc.cycles.samples=3
    for f in (list(map(int,ARGS[1:])) or [62,1,39,99,120]):
        render(f,'test')
else:
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=arm
    arm.select_set(True)
    for a in bpy.context.screen.areas:
        if a.type=='VIEW_3D':
            a.spaces.active.region_3d.view_perspective='CAMERA'
            a.spaces.active.overlay.show_overlays=False
            a.spaces.active.shading.color_type='TEXTURE'
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Juice.blend'),compress=True)
    sc.frame_set(1)
    sc.name='Juice_Peek'
    for obj in [man,arm,*porch.objects]:obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/'Juice.glb'),export_format='GLB',use_selection=True,
        export_animations=True,export_frame_range=True,export_animation_mode='SCENE',export_force_sampling=True,
        export_skins=True,export_yup=True,export_cameras=False,export_lights=False,
        export_anim_scene_split_object=False,export_morph=True,export_morph_animation=True,
        export_try_sparse_sk=True,export_morph_normal=False)
