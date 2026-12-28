"""LS_Jaeger. Preview the actual seated game mesh, not a second costume.
Blender -b --factory-startup --python-exit-code 1 -P animate_ranger.py
Append -- test to render the blocking only. Frame 97 repeats frame 1.
"""
import bpy
import sys
import random
from pathlib import Path
from math import radians, pi, sin, cos, tau
from mathutils import Vector as V, Euler

HERE=Path(__file__).resolve().parent
TEMP=HERE.parents[2]/'Local'/'RangerPreview'
TEMP.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(HERE))
from ranger_lake import make_landscape
test='test' in sys.argv
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='Jaeger • У кромки озера'
sc.render.engine='CYCLES'
sc.cycles.device='CPU'
sc.cycles.samples=4 if test else 12
sc.cycles.max_bounces=2
sc.cycles.diffuse_bounces=1
sc.cycles.glossy_bounces=1
sc.cycles.use_denoising=True
sc.cycles.denoising_quality='FAST' if test else 'HIGH'
sc.cycles.denoising_prefilter='FAST'
sc.cycles.use_animated_seed=False
sc.cycles.sample_clamp_indirect=3.0
sc.render.use_persistent_data=True
sc.render.resolution_x=1600
sc.render.resolution_y=900
sc.render.resolution_percentage=60 if test else 100
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.render.fps=24
sc.frame_start,sc.frame_end=1,96
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.25
world=bpy.data.worlds.new('Синяя пора')
world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.105,.195,.377,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.44
sc.world=world
def group(name):
    col=bpy.data.collections.new(name)
    sc.collection.children.link(col)
    return col
def put(o,c):
    for old in list(o.users_collection):
        old.objects.unlink(o)
    c.objects.link(o)
    return o
def glb(path,col):
    before=set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(path),bone_heuristic='BLENDER',
                             disable_bone_shape=True,import_pack_images=True)
    for o in set(sc.objects)-before:
        o.animation_data_clear()
        put(o,col)
def orient(o,p):
    o.rotation_euler=(V(p)-o.location).to_track_quat('-Z','Y').to_euler()
def key(o,k,v,f):
    setattr(o,k,v)
    o.keyframe_insert(data_path=k,frame=f)
camp=group('01  Егерь • привал')
props=group('02  Манок • снаряжение')
lights=group('03  Свет и камера')
glb(HERE.parent/'SK_WLG_Ranger.glb',camp)
arm=next(o for o in camp.objects if o.type=='ARMATURE')
man=bpy.data.objects['SK_WLG_Ranger']
glb(HERE.parents[1]/'BlueHour'/'04_Lake'/'Call.glb',props)
call=next(o for o in props.objects if o.type=='MESH')
call.name='Манок • Call'
call.rotation_mode='XYZ'
call.rotation_euler.x=pi/2
call.location=(.95,-.24,.5936)
make_landscape(sc)
def lamp(name,eye,col,power,size,target=None):
    ld=bpy.data.lights.new(name,'AREA' if target else 'POINT')
    o=bpy.data.objects.new(name,ld)
    lights.objects.link(o)
    o.location=eye
    ld.energy=power
    ld.color=col
    if target:
        ld.shape='DISK'
        ld.size=size
        orient(o,target)
    else:
        ld.shadow_soft_size=size
    return ld
lamp('Свет неба',(-2.,-3.8,5.3),(.48,.66,1.),226.,4.7,(0,0,.98))
lamp('Снег за плечами',(-1.,1.4,2.77),(.35,.55,1.),117.,1.85,(0.,0.,1.2))
lamp('Фонарь у тропы',(-1.32,-1.86,1.94),(1.,.61,.34),49.,1.11,(0,0,1.12))
lamp('Дальний берег',(2.,4.,5.9),(.33,.51,1.),244.,4.1,(0,4,.34))
fire=lamp('Костёр • жар',(.68,.51,.51),(1.,.262,.042),64.,.27)
bounce=lamp('Костёр • отражение',(.59,-.34,.83),(1.,.39,.097),5.,.28)
for f in range(1,98,2):
    a=(f-1)*tau/96.
    pulse=1.+.118*sin(8*a)+.074*sin(17*a+2)+.052*cos(11*a-.8)
    key(fire,'energy',64.*pulse,f)
    key(bounce,'energy',8.8*pulse,f)
for name,strength in [('CampEmber',2.4),('CampFlame',3.3),('CampGold',7.)]:
    mat=bpy.data.materials['M_Ranger_'+name]
    p=mat.node_tree.nodes['Principled BSDF']
    p.inputs['Emission Strength'].default_value=strength
cam=bpy.data.objects.new('Встреча • общий план',bpy.data.cameras.new('Берег'))
lights.objects.link(cam)
sc.camera=cam
cam.location=(-1.05,-4.63,1.64)
orient(cam,(.37,0.,.704))
cam.data.lens=43.
cam.data.clip_start=.035
cam.data.dof.use_dof=True
cam.data.dof.aperture_fstop=4.8
cam.data.dof.focus_distance=(V((.15,-.16,1.07))-cam.location).length
close=cam.copy()
close.data=cam.data.copy()
lights.objects.link(close)
close.name='Встреча • портрет'
close.location=(-.68,-2.235,1.426)
orient(close,(.02,-.205,1.255))
close.data.lens=58.
close.data.dof.focus_distance=(V((0.,-.299,1.324))-close.location).length

# Independent, staggered banks of fine snow behind the seated silhouette.
# Each bank falls one full tile per take. An extra tile at each end keeps
# the wrap outside the camera frustum.
snow=group('05  Снег над водой')
ice=bpy.data.materials.new('Позёмка')
ice.use_nodes=True
shader=ice.node_tree.nodes['Principled BSDF']
shader.inputs['Base Color'].default_value=(.82,.91,1.,1.)
shader.inputs['Emission Color'].default_value=(.41,.63,1.,1.)
shader.inputs['Emission Strength'].default_value=.65
rng=random.Random(218)
for i in range(5):
    pts,tris=[],[]
    height=1.85+i*.18
    for j in range(46):
        x,y,z=rng.uniform(-4.3,4.3),rng.uniform(.74,4.2),rng.random()*height
        r=rng.uniform(.0028,.0076)
        for tile in range(-1,4):
            c=V((x,y,z+height*tile))
            first=len(pts)
            for d in [(1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0,0,1.27),(0,0,-1.27)]:
                pts.append(c+V(d)*r)
            for k in range(4):
                a,b=first+k,first+(k+1)%4
                tris.extend([(a,b,first+4),(b,a,first+5)])
    data=bpy.data.meshes.new('Снежинки')
    data.from_pydata(pts,[],tris)
    cloud=bpy.data.objects.new('Снег %d'%(i+1),data)
    snow.objects.link(cloud)
    data.materials.append(ice)
    cloud.visible_shadow=False
    for f in range(-7,106,8):
        t=(f-1)/96.
        key(cloud,'location',(.124*sin(t*tau+i),.076*cos(t*tau+2*i),-height*t),f)

def move(name,keys):
    b=arm.pose.bones[name]
    b.rotation_mode='QUATERNION'
    q=b.bone.matrix_local.to_quaternion()
    for f,x,y,z in keys:
        d=Euler(tuple(map(radians,(x,y,z))),'XYZ').to_quaternion()
        key(b,'rotation_quaternion',q.inverted()@d@q,f)
neck=[(1,6.,2.,14.),(9,7.,2.,14.),(21,2.5,-1.,-9.),(29,0.,-2.,-15.),
      (42,-1.,-3.,-17.),(50,5.,-1.,-16.),(57,-1.,-.6,-16.),
      (69,0.,.6,-14.),(79,2.,1.,-9.),(94,6.,2.,14.),(97,6.,2.,14.)]
for joint,factor in [('neck_01',.24),('neck_02',.27),('head',.49)]:
    move(joint,[(f,x*factor,y*factor,z*factor) for f,x,y,z in neck])
move('spine_03',[(f,-.79*(1.-cos(tau*(f-1)/96.)),0.,0.) for f in range(1,98,8)])
# Compensate breathing upstream of the elbows to keep the hands at rest.
for side in ('l','r'):
    move('upperarm_'+side,[(f,.17*(1.-cos(tau*(f-1)/96.)),0.,0.) for f in range(1,98,8)])
arm.animation_data.action.name='Ranger • Встреча'
def vertex_set(material):
    ix=man.data.materials.find('M_Ranger_'+material)
    assert ix>=0,material
    return {i for p in man.data.polygons if p.material_index==ix for i in p.vertices}
base=man.shape_key_add(name='Basis')
blink=man.shape_key_add(name='Blink')
def taper(d,inner,outer):
    k=min(1.,max(0.,(outer-abs(d))/(outer-inner)))
    return k*k*(3.-2.*k)
for i in vertex_set('Portrait'):
    x,y,z=base.data[i].co
    if y>-.292:continue
    dz=z-1.3587
    a=taper(abs(x)-.0466,.018,.032)*taper(dz,.009,.021)
    blink.data[i].co.z-=a*(dz+.0017)*.967
    blink.data[i].co.y+=a*.0018
for f,v in [(1,0.),(14,0.),(16,1.),(19,0.),(46,0.),(49,1.),(52,0.),(83,0.),(85,1.),(88,0.),(97,0.)]:
    key(blink,'value',v,f)
flames=set().union(*(vertex_set(k) for k in ('CampEmber','CampFlame','CampGold')))
for axis in range(2):
    flicker=man.shape_key_add(name=('Updraft','Breeze')[axis])
    for i in flames:
        x,y,z=base.data[i].co
        a=min(1.,max(0.,(z-.13)*1.8))**1.19
        if axis==0:
            flicker.data[i].co.x+=.10*a*sin(x*21.+y*4.+z*8.)
            flicker.data[i].co.z+=.13*a
        else:
            flicker.data[i].co.x-=.12*a
            flicker.data[i].co.z-=.105*a*(1.+.32*cos(x*17.+y*12.))
    for f in range(1,98,2):
        u=(f-1)*tau/96.
        key(flicker,'value',.5+.32*sin(u*(7+axis*4))+.16*cos(u*(17-axis)),f)
man.data.shape_keys.animation_data.action.name='Ranger • Веки и костёр'
for f,label in [(1,'Греется'),(12,'Слышит шаги'),(29,'Встреча'),(50,'Кивок'),(71,'Слушает'),(89,'Обратно к огню')]:
    sc.timeline_markers.new(label,frame=f)
sc.frame_set(34)
sc.render.filepath='//Frames/Ranger_'
if test:
    for label,eye in [('shore',cam),('portrait',close)]:
        sc.camera=eye
        sc.render.filepath=str(TEMP/(label+'.png'))
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=arm
    arm.select_set(True)
    arm.data.display_type='STICK'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_perspective='CAMERA'
            space.overlay.show_overlays=False
            space.shading.color_type='TEXTURE'
    for mat in bpy.data.materials:
        if mat.node_tree:
            nodes=mat.node_tree.nodes
            for n in nodes:
                if n.type=='TEX_IMAGE' and n.image and n.image.colorspace_settings.name=='sRGB':
                    nodes.active=n
                    break
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'Ranger.blend'),compress=True)
    sc.frame_end=97
    sc.frame_set(1)
    man.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(HERE/'Ranger.glb'),export_format='GLB',use_selection=True,
        export_animations=True,export_frame_range=True,export_animation_mode='ACTIVE_ACTIONS',
        export_nla_strips_merged_animation_name='Ranger_Welcome',export_anim_slide_to_zero=True,
        export_force_sampling=True,export_skins=True,export_yup=True,export_cameras=False,
        export_lights=False,export_morph=True,export_morph_animation=True,
        export_morph_normal=False,export_try_sparse_sk=True,export_try_omit_sparse_sk=True)
