"""Run build_cabin.py, then Blender 5.1 with -- final [save-only]."""
from math import sin,pi,exp,radians
from pathlib import Path
import random,sys
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
QA=ROOT/'Local/CabinQA'
FINAL='final' in sys.argv
rng=random.Random(731)
rand=rng.uniform
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.render.threads_mode='FIXED'
scene.render.threads=4
scene.cycles.samples=12 if FINAL else 3
scene.cycles.use_denoising=True
scene.cycles.max_bounces=4
scene.cycles.diffuse_bounces=2
scene.cycles.sample_clamp_indirect=3
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=.28
scene.render.resolution_x=1536
scene.render.resolution_y=864
scene.render.resolution_percentage=100 if FINAL else 46
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.world=bpy.data.worlds.new('Polar dusk')
scene.world.color=(.083,.143,.361)

def import_glb(path):
    previous=set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=True)
    return set(scene.objects)-previous

def link(name,data=None,where=None):
    o=bpy.data.objects.new(name,data)
    (where or scene.collection).objects.link(o)
    return o

def aim(o,target):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()

def light(name,position,color,power,size,target=None):
    l=bpy.data.lights.new(name,'AREA' if target else 'POINT')
    l.color=color
    l.energy=power
    o=link(name,l,lights)
    o.location=position
    if target:
        aim(o,target)
        l.shape='DISK'
        l.size=size
    else:
        l.shadow_soft_size=size
    return o

def surface(m):
    return next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)

def material(name,color,rough=1):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    sh=surface(m)
    sh.inputs['Base Color'].default_value=(*color,1)
    sh.inputs['Roughness'].default_value=rough
    return m

def mesh(name,points,faces,mat,smooth=True):
    geo=bpy.data.meshes.new(name)
    geo.from_pydata(points,[],faces)
    geo.update()
    geo.materials.append(mat)
    if smooth: geo.polygons.foreach_set('use_smooth',[True]*len(faces))
    return link(name,geo,forest)

forest=bpy.data.collections.new('Winter clearing • presentation only')
lights=bpy.data.collections.new('Blue hour')
scene.collection.children.link(forest)
scene.collection.children.link(lights)
import_glb(QA/'Layers.glb')
sys.path.insert(0,str(HERE))
from interior import DOOR_HINGE, DOOR_YAW
leaf=link('Washroom • hinge')
existing_images=set(bpy.data.images)
door_materials=set()
for part in import_glb(HERE/'SM_WLG_CabinDoor.glb'):
    if not part.parent: part.parent=leaf
    for slot in part.material_slots:
        door_materials.add(slot.material)
        slot.material=bpy.data.materials[slot.material.name.replace('M_CabinDoor_','M_Cabin_')]
for unused in door_materials:
    if unused.users==0: bpy.data.materials.remove(unused)
for unused in set(bpy.data.images)-existing_images:
    if unused.users==0: bpy.data.images.remove(unused)
x,y,z=DOOR_HINGE
leaf.location=(.01*x,-.01*y,.01*z)
leaf.rotation_euler.z=radians(-DOOR_YAW)
actor=link('Juice • doorway')
for part in import_glb(HERE.parent/'Cast/SK_WLG_Juice.glb'):
    if not part.parent: part.parent=actor
actor.location=(-2.45,-1.08,0)
actor.rotation_euler.z=radians(100)
for m in bpy.data.materials:
    if not m.node_tree or not m.name.startswith('M_Cabin_'): continue
    sh=surface(m)
    if not sh: continue
    if m.name.endswith(('Amber','Crimson')):
        sh.inputs['Emission Strength'].default_value=9 if m.name.endswith('Amber') else 4
    if m.name.endswith('Pane'):
        # A soft reflection in the cold glass, with warm light behind it.
        sh.inputs['Alpha'].default_value=.31
        sh.inputs['Emission Color'].default_value=(1,.393,.082,1)
        sh.inputs['Emission Strength'].default_value=1.5
    tex=next((n for n in m.node_tree.nodes if n.type=='TEX_IMAGE'),None)
    if tex:
        bump=m.node_tree.nodes.new('ShaderNodeBump')
        bump.location=(-125,-360)
        bump.inputs['Distance'].default_value=.015 if m.name.endswith('Timber') else .002
        bump.inputs['Strength'].default_value=.4
        m.node_tree.links.new(tex.outputs['Color'],bump.inputs['Height'])
        m.node_tree.links.new(bump.outputs['Normal'],sh.inputs['Normal'])

def terrain(x,y):
    ground=-.185+.058*sin(x*1.6+y)*sin(y*2.7)+.031*sin(4*y+x*2)
    if x<5.8 and abs(y)<3.54: return -.255
    path=y+1.4*sin((x-6.5)*.51)
    ground+=.092*exp(-((abs(path)-1.5)/.43)**2)-.024*exp(-(path/.89)**2)
    if x<5.6:
        ground+=.18*exp(-((abs(y)-3.95)/.53)**2)
    return ground+.12*min(1,max(0,(abs(y)-4)*.25))*sin(x-.67*y)

snow=material('Drift snow',(.666,.787,.957),.9)
noise=snow.node_tree.nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value=1900
noise.inputs['Detail'].default_value=4
bump=snow.node_tree.nodes.new('ShaderNodeBump')
bump.inputs['Distance'].default_value=.035
bump.inputs['Strength'].default_value=.23
noise.location=(-730,-327)
bump.location=(-342,-327)
snow.node_tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
snow.node_tree.links.new(bump.outputs['Normal'],surface(snow).inputs['Normal'])
v,f=[],[]
n=200
for i in range(n):
    for j in range(n):
        x,y=i*.19-20,j*.19-18
        v.append((x,y,terrain(x,y)))
        k=i*n+j
        if i and j: f.append((k-n-1,k-1,k,k-n))
mesh('Footpath',v,f,snow)

# The framing forest uses the same Twilight spruce and silver pine meshes as the game.
trees={}
def place(key,x,y,size,angle=None):
    if key not in trees:
        models=import_glb(ROOT/'Data/Meshes'/(key+'.glb'))
        template=next(o for o in models if o.type=='MESH')
        trees[key]=template.data
        for o in models:bpy.data.objects.remove(o,do_unlink=True)
    obj=link(key,trees[key],forest)
    obj.location=(x,y,terrain(x,y)-.035)
    obj.rotation_euler.z=angle if angle is not None else rand(0,2*pi)
    obj.scale=(size,size,size)
    return obj

for i in range(4):
    for j in range(21):
        x=-7.65-4*i+rand(-.8,.8)
        y=-19+j*2.35+rand(-1,1)
        place(rng.choice(('Tw_FirA','Tw_FirB','Tw_PineA','Tw_PineB')),x,y,rand(.46,1.27))
for i in range(4):
    for j in range(8):
        x=-5.4+j*2.15+rand(-.9,.9)
        y=6.9+i*3.1+rand(-1.1,1.1)
        place(rng.choice(('Tw_FirA','Tw_PineA')),x,y,rand(.49,1.03))
for x,y,s in [(-5.3,-5.7,.74),(-1.8,-7.2,1.1),(3,-7.9,.62),(6.5,-8.25,.85),
              (7.4,3.8,.57),(5,5.1,.69),(2.7,-5.3,.175),(6.3,3.12,.18)]:
    place('Tw_FirA',x,y,s)
place('D_Stump',7.31,2.07,1.05)
for x,y in [(-4,-5.25),(1.2,-4.58),(6.1,-3.3),(5.15,3.8),(7.7,2.7),(3.3,-5.6)]:
    place('D_Rowan',x,y,rand(.53,1.05))
for x,y in [(7.6,2.93),(-2.2,-4.65),(1.4,-5.6),(4.6,-4.33),(6.2,-3.93)]:
    place('D_Sapling',x,y,rand(.63,.97))

warm=(1,.52,.201)
for d in (-1,1):
    light('Porch lantern',(5.45,1.93*d,2.14),warm,89,.18)
    light('Window reflection',(4.61,2.17*d,1.56),warm,39,1.1,(4.,2.17*d,1.4))
    light('Window seat',(.6,2.7*d,1.67),warm,71,1.43,(.6,3.8*d,1.5))
    light('Spill on snow',(.6,3.7*d,1.49),warm,67,1.34,(.61,4.2*d,.05))
light('Welcome',(3.53,-.42,1.82),warm,74,.91,(5.2,.03,.24))
light('Ceiling',(1.01,0,2.03),warm,103,.42)
light('Fire',(-2.63,1.1,.58),(1,.19,.018),22,.2)
light('Sconce',(-2.03,-.61,1.95),warm,42,.22)
light('Reading',(-.95,2.92,.92),warm,21,.24)
light('Brass',(.91,-3.1,1.),warm,19,.25)
light('Washroom',(-3.23,-1.19,1.64),warm,16,.22)
light('Moon',(-3.6,-4.2,12),(.39,.58,1.),1730,7,(1,0,0))
light('Edge',(8,4,9),(.45,.67,1.),1250,6,(5,0,2))
light('Distance',(-8,3,7),(.315,.646,1.),1250,9,(-14,6,3))
light('Porch bounce',(7.1,-1.4,1.74),(1,.56,.27),56,2.4,(4.5,0,2))

crystal=material('Snow crystals',(.8,.87,1.))
sh=surface(crystal)
sh.inputs['Emission Color'].default_value=(.42,.64,1,1)
sh.inputs['Emission Strength'].default_value=.6
v,f=[],[]
for i in range(1800):
    x,y,z=rand(-7,12),rand(-11,11),rand(0,7)
    if abs(x)<4.4 and abs(y)<3.55:continue
    r=rand(.004,.016) if x<7 else rand(.002,.009)
    k=len(v)
    v.extend(((x,y-r,z),(x+r,y,z),(x,y+r,z),(x-r,y,z),(x,y,z+r),(x,y,z-r)))
    for a in range(4):
        f.extend(((k+a,k+(a+1)%4,k+4),(k+(a+1)%4,k+a,k+5)))
mesh('Flurries',v,f,crystal)

data=bpy.data.cameras.new('Porch')
camera=link('Porch',data)
camera.location=(14.6,-6.8,2.24)
aim(camera,(1.27,.1,1.83))
data.lens=34.5
scene.camera=camera
scene.render.filepath=str(QA/('Cabin.png' if FINAL else 'CabinDraft.png'))
if FINAL:
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.color_type='TEXTURE'
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'Cabin.blend'),compress=True)
if 'save-only' not in sys.argv:
    bpy.ops.render.render(write_still=True)
