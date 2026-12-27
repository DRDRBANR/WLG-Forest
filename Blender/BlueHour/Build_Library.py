"""Blender 4.5 / Scripting. Run in a new, unsaved General file. Never edits the game scene."""
from pathlib import Path
import bpy, json, re
from mathutils import Vector
text=getattr(bpy.context.space_data,'text',None)
root=Path(bpy.path.abspath(text.filepath) if text and text.filepath else __file__).resolve().parent
out=root/'WLG_BlueHour.blend'
scene=bpy.context.scene
if out.exists() or bpy.data.filepath or len(bpy.data.scenes)!=1 or any(o.name not in {'Cube','Camera','Light'} for o in bpy.data.objects):
    raise RuntimeError("Run in a new, unsaved default General file. Destination must not exist.")
defaults=list(scene.objects)
items=json.loads((root/'Manifest.json').read_text(encoding='utf-8'))
catalogs=[s.split(':')[0] for s in (root/'blender_assets.cats.txt').read_text(encoding='utf-8').splitlines() if s.count(':')==2]
assert len(catalogs)==10 and len(items)==62
assert all((root/m['path']).is_file() and (root/m['preview']).is_file() for m in items)
scene.render.fps=24
scene.unit_settings.system='METRIC'
scene.frame_start=0
scene.frame_end=60
scene.name='WLG • Blue Hour'
check=[]
def actual(n):
    return re.sub(r'\.\d{3}$','',n)
kept={}
for i,m in enumerate(items,1):
    before=set(bpy.data.objects)
    actions=set(bpy.data.actions)
    result=bpy.ops.import_scene.gltf(filepath=str(root/m['path']),import_pack_images=True,import_scene_as_collection=False)
    if 'FINISHED' not in result: raise RuntimeError('Import failed '+m['id'])
    batch=sorted(set(bpy.data.objects)-before,key=lambda o:o.name)
    meshes=[o for o in batch if o.type=='MESH']
    assert len(meshes)==len(m['nodes']), (m['id'],len(meshes))
    assert all(len(o.data.uv_layers)>=2 for o in meshes)
    assert sum(len(o.data.polygons) for o in meshes)==m['triangles'],m['id']
    assert len(batch)==len(m['nodes'])+len(m['sockets'])
    c=bpy.data.collections.new(f"{i:02}  {m['id']}")
    c.use_fake_user=True
    c['WLG_ID']=m['id']
    c['WLG_GLTF']=m['path']
    c['WLG_seconds']=m['duration']
    c['WLG_title']=m['title']
    c.asset_mark()
    a=c.asset_data
    a.description=m['title']+' • '+m['use']
    a.author='WLG'
    a.catalog_id=catalogs[int(m['group'][:2])-1]
    for tag in ['WLG',m['chapter'],m['title'],'Animated' if m['sk'] else 'Static']:
        a.tags.new(tag[:27])
    if m['id']=='Duck':scene.collection.children.link(c)
    for o in batch:
        if o.select_get():o.select_set(False)
        old=list(o.users_collection)
        c.objects.link(o)
        for k in old:k.objects.unlink(o)
        name=actual(o.name)
        o['WLG_node']=name
        o.name=m['id']+'.'+name
        if o.type=='MESH':
            o.data.name=o.name
            for j,mat in enumerate(o.data.materials):
                if not mat:continue
                key=actual(mat.name)
                if key in kept:o.data.materials[j]=kept[key]
                else:kept[key]=mat
        elif o.type=='EMPTY':
            o.empty_display_type='ARROWS'
            o.empty_display_size=max(.003,min(.06,max(m['size_cm'])*.0004))
    created=set(bpy.data.actions)-actions
    if m['clips'] and not created:raise RuntimeError('Missing action '+m['id'])
    for action in created:action.use_fake_user=True
    try:
        with bpy.context.temp_override(id=c):
            bpy.ops.ed.lib_id_load_custom_preview(filepath=str(root/m['preview']))
    except RuntimeError as err: print(m['id'],err)
    check.append((m['id'],len(meshes),len(batch)-len(meshes),len(created),bool(c.preview and c.preview.image_size[0])))
    bpy.context.view_layer.objects.active=None
    scene.frame_set(0)
for o in defaults:bpy.data.objects.remove(o,do_unlink=True)
for k in list(scene.collection.children):
    if not k.objects and not k.children:scene.collection.children.unlink(k)
# Per-material amount input, shared shader logic. No drivers or add-ons needed on load.
ng=bpy.data.node_groups.new('WLG • Snow','ShaderNodeTree')
for title,kind in [('Paint','NodeSocketColor'),('Snow','NodeSocketFloat'),('Ice','NodeSocketColor')]:
    socket=ng.interface.new_socket(name=title,in_out='INPUT',socket_type=kind)
    if title=='Snow':
        socket.default_value=0.
        socket.min_value=0.
        socket.max_value=1.
    if title=='Ice':socket.default_value=(.78,.87,1.,1.)
ng.interface.new_socket(name='Color',in_out='OUTPUT',socket_type='NodeSocketColor')
def add(kind,x,y):
    n=ng.nodes.new(kind)
    n.location=(x,y)
    return n
inp=add('NodeGroupInput',-390,-130)
output=add('NodeGroupOutput',330,0)
uv=add('ShaderNodeUVMap',-825,115)
uv.uv_map=meshes[0].data.uv_layers[1].name
split=add('ShaderNodeSeparateXYZ',-590,115)
mul=add('ShaderNodeMath',-180,120)
mul.operation='MULTIPLY'
mul.use_clamp=True
mix=add('ShaderNodeMixRGB',60,20)
ln=ng.links.new
ln(uv.outputs[0],split.inputs[0])
ln(split.outputs[0],mul.inputs[0])
ln(inp.outputs['Snow'],mul.inputs[1])
ln(mul.outputs[0],mix.inputs[0])
ln(inp.outputs['Paint'],mix.inputs[1])
ln(inp.outputs['Ice'],mix.inputs[2])
ln(mix.outputs[0],output.inputs[0])
for mat in kept.values():
    if not mat.use_nodes:continue
    g=mat.node_tree
    bs=next((k for k in g.nodes if k.type=='BSDF_PRINCIPLED'),None)
    if not bs:continue
    orig=bs.inputs['Base Color']
    mat.diffuse_color=orig.default_value
    for n in list(g.nodes):
        if n.location.x<bs.location.x:n.location.x-=300
    fx=g.nodes.new('ShaderNodeGroup')
    fx.node_tree=ng
    fx.location=(bs.location.x-275,bs.location.y+20)
    fx.width=210
    fx.inputs[0].default_value=orig.default_value
    if orig.links:
        upstream=orig.links[0].from_socket
        g.links.new(upstream,fx.inputs[0])
    g.links.new(fx.outputs[0],orig)
scene.frame_set(0)
bpy.context.view_layer.update()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.overlay.show_overlays=False
            view.region_3d.view_distance=.82
            view.region_3d.view_location=(0,0,.205)
            view.region_3d.view_rotation=Vector((-1.12,1.53,-.42)).to_track_quat('-Z','Y')
            if screen.name.startswith('Layout'):
                view.shading.type='MATERIAL'
bpy.ops.file.pack_all()
(root/'BlenderCheck.tsv').write_text('Model\tMeshes\tFX\tActions\tPreview\n'+''.join('\t'.join(map(str,row))+'\n' for row in check),encoding='utf-8')
if bpy.context.window:bpy.context.window.workspace=bpy.data.workspaces.get('Layout') or bpy.context.window.workspace
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,check_existing=True)
