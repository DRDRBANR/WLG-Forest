"""Blender 5.1 background script. Use -- draft or -- final followed by camera names."""
from pathlib import Path
import math,sys
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
QA=HERE.parents[1]/'Local'/'LoftQA'
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
final='final' in args
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=14 if final else 3
sc.cycles.use_denoising=True
sc.cycles.max_bounces=5
sc.cycles.diffuse_bounces=3
sc.cycles.sample_clamp_indirect=4
sc.render.resolution_percentage=100 if final else 50
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.08
sc.world=bpy.data.worlds.new('December')
sc.world.color=(.021,.029,.045)
def plan(p):
    x,y,z=p
    return Vector(((565-x)*.01,(y-450)*.01,z*.01))

def load_glb(path):
    existing=set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=True)
    return set(sc.objects)-existing

shell=load_glb(QA/'Layers.glb')
def prop(name,point,yaw=0):
    path=next((HERE.parent/'BlueHour').glob('0[12]_*/'+name+'.glb'))
    group=load_glb(path)
    parent=bpy.data.objects.new('Stage_'+name,None)
    sc.collection.objects.link(parent)
    for o in group:
        if o.parent is None: o.parent=parent
    parent.location=plan(point)
    parent.rotation_euler.z=-math.radians(yaw)
    return group
for v in (211,440): prop('Desk',(53,v,0),-180)
prop('Cup',(80.1,143.9,76.6),-180)
basket=prop('Basket',(134,583,0),180)
for o in basket:
    if 'log' in o.name.lower(): o.hide_render=True
prop('Portal',(1065,450,0))
prop('Mat',(1000,450,.2))
prop('Radio',(1033,560,98))
for mat in bpy.data.materials:
    if not mat.node_tree: continue
    shader=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if not shader: continue
    if mat.name=='M_Loft_Dusk': shader.inputs['Emission Strength'].default_value=1.8
    if mat.name=='M_Loft_Glaze':
        shader.inputs['Transmission Weight'].default_value=1
        shader.inputs['Metallic'].default_value=0
        shader.inputs['Roughness'].default_value=.06
        shader.inputs['IOR'].default_value=1.12
    if mat.name in ('M_Loft_Amber','M_Loft_Moon'):
        shader.inputs['Emission Strength'].default_value=5 if mat.name!='M_Loft_Moon' else 2
    if mat.name.startswith('M_Loft_'):
        tex=next((n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE'),None)
        if tex and mat.name not in ('M_Loft_Dusk','M_Loft_Crimson'):
            bump=mat.node_tree.nodes.new('ShaderNodeBump')
            bump.location=(-125,-360)
            bump.inputs['Distance'].default_value=.012 if 'Brick' in mat.name else .002
            bump.inputs['Strength'].default_value=.39
            mat.node_tree.links.new(tex.outputs['Color'],bump.inputs['Height'])
            mat.node_tree.links.new(bump.outputs['Normal'],shader.inputs['Normal'])

def aim(o,p):
    o.rotation_euler=(plan(p)-o.location).to_track_quat('-Z','Y').to_euler()

def light(name,pt,color,watts,size,target=None,width=None):
    data=bpy.data.lights.new(name,'AREA' if target else 'POINT')
    data.energy=watts
    data.color=color
    obj=bpy.data.objects.new(name,data)
    sc.collection.objects.link(obj)
    obj.location=plan(pt)
    if target:
        aim(obj,target)
        data.shape='RECTANGLE'
        data.size=size
        data.size_y=width or size
    else: data.shadow_soft_size=size
    return obj

warm=(1,.59,.325)
cool=(.376,.626,1.)
for y in (208,450):
    light('Winter light',(-8,y,153),cool,93,2,(327,y,118),1.2)
    light('Sky reflection',(70,y,176),cool,14,.46)
for y in (158,459,778): light('Pendant',(369,y,317),warm,24,.31)
light('Kitchen bounce',(395,775,247),warm,36,2.4,(407,884,125),.5)
for x in (350,466): light('Island light',(x,642,189),warm,17,.19)
for x in (302,364):
    light('WLG neon',(x,873,303),(1,.004,.024),3.2,.23)
light('WLG neon',(333,876,259),(1,.006,.03),2.3,.20)
for x in (262,523): light('Candles',(x,30,74),(1,.39,.102),1.2,.09)
light('Fire',(111,685,86),(1,.179,.034),13,.08)
light('Hearth wash',(172,735,238),warm,31,.89,(22,655,129),1.2)
light('Walnut',(821,149,257),warm,86,2.08,(827,20,115),1.02)
light('Entryway',(853,380,211),warm,63,1.3,(974,470,140))
light('Radio',(1026,551,169),warm,11,.22)
light('Hall',(725,445,177),warm,19,.45)
light('Bath',(909,734,202),(.8,.92,1),88,1.82,(885,748,10))
light('TV glow',(390,41,131),cool,18,1.9,(389,321,103),.9)
light('Sofa softbox',(362,176,302),(1,.74,.5),69,2.15,(373,327,68))
light('Ridge bounce',(456,430,266),(1,.72,.48),47,3.8,(420,435,486))
light('Partition',(543,470,232),warm,39,1.9,(640,355,128))
light('Northern gable',(386,137,251),warm,37,2.25,(398,0,205),.57)
light('Window side',(168,270,238),(1,.77,.62),34,1.8,(4,275,218),1.52)

cams={}
def camera(name,pos,target,fov=84):
    data=bpy.data.cameras.new(name)
    o=bpy.data.objects.new(name,data)
    sc.collection.objects.link(o)
    o.location=plan(pos)
    if target:
        aim(o,target)
        data.lens=18/math.tan(math.radians(fov/2))
    else:
        o.rotation_euler.z=math.pi
        data.type='ORTHO'
        data.ortho_scale=11.56
    cams[name]=o
camera('Loft',(595,132,216),(200,542,167),90)
camera('Desk',(213,211,163),(40,211,178),94)
camera('Hearth',(509,390,164),(136,608,149),88)
camera('Kitchen',(245,342,153),(360,814,157),80)
camera('Lounge',(580,57,156),(359,295,91),80)
camera('TV',(415,356,126),(445,23,131),91)
camera('Shelf',(594,192,154),(843,78,123),92)
camera('Window',(183,103,158),(89,336,191),92)
camera('Plan',(532.5,450,1500),None)
sc.camera=cams['Loft']
sc.render.resolution_x=1536
sc.render.resolution_y=864
if final:
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.color_type='TEXTURE'
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'Loft.blend'),compress=True)
for name,o in cams.items():
    if args[1:] and name not in args[1:]: continue
    sc.camera=o
    top=name=='Plan'
    for mesh in shell:
        if mesh.name.startswith(('04_Roof','05_Window_view')): mesh.hide_render=top
    sc.render.resolution_y=1320 if top else 864
    sc.render.filepath=str((HERE if final else QA)/(name+'.png'))
    bpy.ops.render.render(write_still=True)

