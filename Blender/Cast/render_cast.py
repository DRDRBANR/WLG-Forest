"""Render the three real game meshes together and a portrait of Denis.
Use background Blender. Add -- test after the script for a small proof.
"""
import bpy
import sys
from pathlib import Path
from math import radians
from mathutils import Vector

HERE=Path(__file__).resolve().parent
TEMP=HERE.parents[1]/'Local'/'CastReview'
TEST='test' in sys.argv
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.device='CPU'
sc.cycles.samples=3 if TEST else 9
sc.cycles.max_bounces=2
sc.cycles.diffuse_bounces=1
sc.cycles.glossy_bounces=1
sc.cycles.use_denoising=True
sc.cycles.denoising_quality='FAST' if TEST else 'HIGH'
sc.cycles.denoising_prefilter='FAST'
sc.cycles.sample_clamp_indirect=2.5
sc.render.resolution_percentage=60 if TEST else 100
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.54
world=bpy.data.worlds.new('Frost')
world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.105,.161,.26,1.)
world.node_tree.nodes['Background'].inputs[1].default_value=.63
sc.world=world
actors={}
def aim(obj,p):
    obj.rotation_euler=(Vector(p)-obj.location).to_track_quat('-Z','Y').to_euler()
for name in ('Player','Juice','Irina'):
    old=set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(HERE/('SK_WLG_'+name+'.glb')),
                              bone_heuristic='BLENDER',disable_bone_shape=True)
    obj,=(o for o in set(sc.objects)-old if o.type=='ARMATURE')
    obj.rotation_mode='XYZ'
    actors[name]=obj
def place(name,xyz,yaw):
    obj=actors[name]
    obj.location=xyz
    obj.rotation_euler.z=radians(yaw)
def lamp(pos,energy,color,size,focus=(0,0,1.58)):
    bpy.ops.object.light_add(type='AREA',location=pos)
    o=bpy.context.object
    o.data.shape='DISK'
    o.data.energy=energy
    o.data.color=color
    o.data.size=size
    aim(o,focus)
lamp((-.94,-1.62,2.46),85,(1.,.763,.56),1.49)
lamp((1.12,-1.52,2.12),56,(.52,.715,1.),1.2)
lamp((1.08,.82,2.33),93,(1.,.51,.233),.94)
lamp((-1.15,.88,2.53),119,(.32,.62,1.),.96)
lamp((.15,-1.86,1.24),16,(1.,.74,.61),1.4)
bpy.ops.object.camera_add(location=(0,-6.2,1.64))
cam=sc.camera=bpy.context.object
cam.data.type='ORTHO'
def render(path,sx,sy,width,center):
    cam.location=(0,-6.2,center+.08)
    aim(cam,(0,0,center))
    cam.data.ortho_scale=width
    sc.render.resolution_x=sx
    sc.render.resolution_y=sy
    sc.render.filepath=str(TEMP/path.name if TEST else path)
    bpy.ops.render.render(write_still=True)
place('Juice',(-.494,.19,.006),16)
place('Player',(0,-.36,0),12)
place('Irina',(.478,.17,.065),-17)
render(HERE/'Animation'/'Portraits.png',1800,850,1.49,1.548)
place('Irina',(1.18,0,0),-14)
place('Juice',(-1.18,0,0),18)
place('Player',(0,-.08,0),7)
if not TEST:
    render(HERE/'WLG_Cast.png',1920,1160,3.54,.934)
place('Player',(0,-.3,0),21)
render(HERE/'Animation'/'Denis.png',1080,1080,.568,1.603)
