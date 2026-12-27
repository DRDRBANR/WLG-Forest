"""WLG FT-95 | Blender 4.5. Run from Text Editor in a new, unsaved default scene.
Scene objects, two UV channels, one shared snowfall group, an animated cargo latch and packed images.
"""
import bpy
from mathutils import Vector
from pathlib import Path
editor = getattr(bpy.context.space_data, 'text', None)
src = Path(bpy.path.abspath(editor.filepath) if editor and editor.filepath else __file__).resolve().parent
kit = src.parent
out = kit / "WLG_FT95.blend"
scene = bpy.context.scene
if out.exists() or bpy.data.filepath or len(bpy.data.scenes) != 1 or any(o.name not in {'Cube','Camera','Light'} for o in scene.objects):
    raise RuntimeError("Start in an empty untitled default scene and choose a new output name.")
defaults = list(scene.objects)
scene.render.fps=24
bpy.ops.import_scene.gltf(filepath=str(kit / "Actors" / "FT95_Edit.glb"),import_pack_images=True)
parts=[o for o in scene.objects if o not in defaults and o.type=='MESH']
assert len(parts)==13, len(parts)
for o in defaults:
    bpy.data.objects.remove(o, do_unlink=True)
scene.name="FT95 | Winter"
scene.frame_start=0
scene.frame_end=144
scene.frame_set(144)
scene.unit_settings.system='METRIC'
for t,n in [(0,"START"),(8,"KICK"),(25,"STEER"),(52,"BRAKE"),(62,"OPEN"),(74,"LOGS"),(133,"LOCK")]:
    scene.timeline_markers.new(n, frame=t)
for o in scene.objects:
    if o.type=='EMPTY':
        o.empty_display_size=.032
        o.empty_display_type='ARROWS'
for o in parts:
    o.select_set(False)
for c in bpy.data.collections:
    if c.name=='Collection':
        c.name='01 | FT95'
# Shared material group. Use regular nodes so the .blend requires no scripts or drivers.
ng=bpy.data.node_groups.new('WLG • Snow on top','ShaderNodeTree')
ng.interface.new_socket(name="Paint",in_out='INPUT',socket_type='NodeSocketColor')
ng.interface.new_socket(name="Result",in_out='OUTPUT',socket_type='NodeSocketColor')
def add(g,k,x,y):
    a=g.nodes.new(k)
    a.location=(x,y)
    return a
ln=ng.links.new
inp=add(ng,'NodeGroupInput',-250,-170)
output=add(ng,'NodeGroupOutput',330,0)
uv=add(ng,'ShaderNodeUVMap',-830,90)
uv.uv_map=parts[0].data.uv_layers[1].name
split=add(ng,'ShaderNodeSeparateXYZ',-590,90)
snow=add(ng,'ShaderNodeValue',-580,-160)
snow.label="Snow • 0 … 1"
snow.outputs[0].default_value=0
mul=add(ng,'ShaderNodeMath',-300,90)
mul.operation='MULTIPLY'
mul.use_clamp=True
mix=add(ng,'ShaderNodeMixRGB',30,20)
mix.inputs[2].default_value=(.78,.87,1.,1.)
ln(uv.outputs[0],split.inputs[0])
ln(split.outputs[0],mul.inputs[0])
ln(snow.outputs[0],mul.inputs[1])
ln(mul.outputs[0],mix.inputs[0])
ln(inp.outputs[0],mix.inputs[1])
ln(mix.outputs[0],output.inputs[0])
for m in bpy.data.materials:
    if not m.use_nodes or not m.name.startswith("M_"):
        continue
    g=m.node_tree
    bs=next((k for k in g.nodes if k.type=='BSDF_PRINCIPLED'),None)
    if not bs:
        continue
    orig=bs.inputs['Base Color']
    m.diffuse_color=orig.default_value
    if m.name in ('M_Amber','M_Badge','M_Grip'):
        continue
    for n in list(g.nodes):
        if n.location.x<bs.location.x:
            n.location.x-=280
    fx=g.nodes.new('ShaderNodeGroup')
    fx.node_tree=ng
    fx.location=(bs.location.x-275,bs.location.y+20)
    fx.width=210
    fx.inputs[0].default_value=orig.default_value
    if orig.links:
        upstream=orig.links[0].from_socket
        g.links.new(upstream,fx.inputs[0])
    g.links.new(fx.outputs[0],orig)
# Separate render-only collection. The model stays at ground level.
rig=bpy.data.collections.new('02 | Studio')
scene.collection.children.link(rig)
def camera_light(kind,name,loc,power=0,size=0,col=(1,1,1)):
    if kind=='CAMERA':
        d=bpy.data.cameras.new(name)
        d.lens=64
    else:
        d=bpy.data.lights.new(name,kind)
        d.energy=power
        d.size=size
        d.color=col
    o=bpy.data.objects.new(name,d)
    rig.objects.link(o)
    o.location=loc
    o.rotation_euler=(Vector((.06,0,.35))-o.location).to_track_quat('-Z','Y').to_euler()
    return o
scene.camera=camera_light("CAMERA","FT95_Studio",(2.35,-3.35,2.1))
camera_light('AREA','Key',(1.4,-2.5,3.8),245,2.5,(1,.86,.7))
camera_light('AREA','Rim',(-1,2.1,2.3),285,2.4,(.68,.81,1))
camera_light('AREA','Fill',(-2.8,-1.7,1.3),95,2.7,(.78,.89,1))
rig.hide_viewport=True
scene.render.resolution_x=1800
scene.render.resolution_y=1180
scene.render.resolution_percentage=100
scene.render.engine='CYCLES'
scene.cycles.samples=32
scene.render.film_transparent=True
if not scene.world:
    scene.world=bpy.data.worlds.new("Winter Studio")
scene.world.color=(.24,.28,.35)
for o in list(bpy.context.selected_objects):
    o.select_set(False)
bpy.context.view_layer.objects.active=bpy.data.objects['Body']
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.overlay.show_overlays=False
            view.region_3d.view_distance=2.86
            view.region_3d.view_location=(.064,0,.375)
            view.region_3d.view_rotation=Vector((-2.35,3.35,-1.68)).to_track_quat('-Z','Y')
            if screen.name.startswith('Layout'):
                view.shading.type='MATERIAL'
bpy.ops.file.pack_all()
if bpy.context.window:
    bpy.context.window.workspace=bpy.data.workspaces.get('Layout') or bpy.context.window.workspace
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,check_existing=True)
