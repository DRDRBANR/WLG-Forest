"""Generate a new playable level from the last Tools/boreal.py layout in UE 5.9."""
from collections import defaultdict
import json
from pathlib import Path
import re
import runpy
import unreal as ue

ROOT=Path(__file__).resolve().parent
DATA=ROOT.parent/'Data'/'Boreal'
doc=json.loads((DATA/'Layout.json').read_text(encoding='utf-8-sig'))
name=doc['level']
if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,23}',name):
    raise ValueError('Invalid level ID')
D=runpy.run_path(str(ROOT/'BuildDusk.py'),run_name='wlg_dusk_shared')
SH=D['SH']
asset,spawn,populate,vec=(D[k] for k in ('asset','spawn','populate','vec'))
make,node,link,connect,save=(D[k] for k in ('new_material','node','link','connect','save_material'))
LIB,SAVE,ACTORS=(D[k] for k in ('LIB','SAVE','ACTORS'))
EDITOR=ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
LEVEL='/Game/WLG_Dusk/Maps/L_'+name
MP=ue.MaterialProperty
TC=ue.TextureCompressionSettings

def mesh(key,solid=False):
    obj=asset(DATA/(key+'.glb'),ue.StaticMesh)
    # Retain exact UVs at the pole fans, needle tips and walkable surfaces on DX11 too.
    settings=EDITOR.get_nanite_settings(obj)
    if settings.get_editor_property('enabled'):
        settings.set_editor_property('enabled',False)
        EDITOR.set_nanite_settings(obj,settings)
    if key=='BorealSky':
        bs=EDITOR.get_lod_build_settings(obj,0)
        if not bs.get_editor_property('use_full_precision_u_vs'):
            bs.set_editor_property('use_full_precision_u_vs',True)
            EDITOR.set_lod_build_settings(obj,0,bs)
    if solid:
        SH['ground_collision'](obj,True)
    elif EDITOR.get_simple_collision_count(obj) or EDITOR.get_convex_collision_count(obj):
        if not EDITOR.remove_collisions(obj):raise RuntimeError('Unexpected hull on '+key)
    if not LIB.save_loaded_asset(obj,True):raise RuntimeError('Failed to save '+key)
    return obj


def texture(key,**values):
    tex=asset(DATA/(key+'.png'),ue.Texture2D)
    for k,v in values.items():
        if tex.get_editor_property(k)!=v:
            tex.set_editor_property(k,v)
    if not LIB.save_loaded_asset(tex,True):raise RuntimeError('Could not write '+key)
    return tex


def ice():
    mat=make('M_Frozen_'+name)
    color=texture('IceColor',srgb=True)
    grain=texture('IceDetail_N',compression_settings=TC.TC_NORMALMAP,srgb=False)
    rough=texture('IceRoughness',compression_settings=TC.TC_MASKS,srgb=False)
    sm=ue.MaterialSamplerType
    connect(node(mat,ue.MaterialExpressionTextureSample,-510,-410,texture=color),MP.MP_BASE_COLOR)
    connect(node(mat,ue.MaterialExpressionTextureSample,-510,-50,texture=grain,
                 sampler_type=sm.SAMPLERTYPE_NORMAL),MP.MP_NORMAL)
    connect(node(mat,ue.MaterialExpressionTextureSample,-510,285,texture=rough,
                 sampler_type=sm.SAMPLERTYPE_MASKS),MP.MP_ROUGHNESS,'R')
    connect(node(mat,ue.MaterialExpressionConstant,-285,80,r=.32),MP.MP_SPECULAR)
    return save(mat)


def bank():
    mat=make('M_Drift_'+name)
    base=node(mat,ue.MaterialExpressionConstant3Vector,-450,-180,constant=ue.LinearColor(.713,.752,.791,1))
    connect(base,MP.MP_BASE_COLOR)
    connect(node(mat,ue.MaterialExpressionConstant,-290,0,r=.95),MP.MP_ROUGHNESS)
    connect(node(mat,ue.MaterialExpressionConstant,-290,160,r=.16),MP.MP_SPECULAR)
    return save(mat)


def surfaces():
    # Keep one full panorama across the UV cut, including mipmaps.
    skytex=texture('BorealSkyColor',srgb=True,compression_settings=TC.TC_BC7,
                   lod_group=ue.TextureGroup.TEXTUREGROUP_SKYBOX,
                   max_texture_size=8192,filter=ue.TextureFilter.TF_TRILINEAR,
                   address_x=ue.TextureAddress.TA_WRAP,address_y=ue.TextureAddress.TA_CLAMP,
                   mip_gen_settings=ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    return {'SkyDome':D['sky'](skytex,'M_Night_'+name,doc['lights']['sky_gain']),
            'Ground':D['snow'](texture('Snow_'+name,srgb=True),'M_WindSnow_'+name),
            'Lake':ice(),'SnowBank':bank()}


def build():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=ROOT:
        raise RuntimeError('Execute from the project that contains this script.')
    if LIB.does_asset_exist(LEVEL) or (ROOT/('Content/'+LEVEL[6:]+'.umap')).is_file():
        raise RuntimeError('Map exists. Choose a new level ID in the recipe and regenerate.')
    if SAVE.get_dirty_map_packages():
        raise RuntimeError('Save your current level first.')
    groups=defaultdict(list)
    for q in doc['objects']:
        groups[q['mesh']].append((vec(q['p'],100),ue.Rotator(yaw=q['yaw']),vec(q['s'])))
    if any(len(groups[k])!=1 for k in ('Ground','Lake','Cabin','Mill')):
        raise RuntimeError('Missing unique landmarks.')
    groups['SkyDome']=[(ue.Vector(),ue.Rotator(),ue.Vector(1,1,1))]
    props={'BoughA','BoughB','YoungFir','FrostReed','IceShards','SnowBank'}
    models={'Ground':mesh('Land_'+name,True),'Lake':mesh('IceSurface',True),'SkyDome':mesh('BorealSky')}
    for k in groups:
        if k in models:continue
        if k in ('Cabin','Mill'):
            # Preserve the old map's meshes. Block the actual wall and porch, not their convex hull.
            dst='/Game/WLG_Dusk/Imports/SM_Walkable'+k
            if LIB.does_asset_exist(dst):
                models[k]=LIB.load_asset(dst)
            else:
                models[k]=LIB.duplicate_asset(SH['get_mesh'](k).get_path_name(),dst)
            SH['ground_collision'](models[k],True)
        elif k in props:
            models[k]=mesh(k)
        elif k.startswith(('Fir','Pine')) or k in ('D_Sapling','Marker'):
            key='FirDistant' if k=='D_Sapling' else k
            folder=ROOT.parent/'Data'/('Dusk' if k=='Marker' else 'Meshes')
            models[k]=asset(folder/('Tw_'+key+'.glb'),ue.StaticMesh)
        else:
            models[k]=SH['get_mesh'](k)
    mats=surfaces()
    emit={k:LIB.load_asset('/Game/WLG_Dusk/Materials/M_'+k) for k in ('Window','Lantern','Bulb')}
    if not all(emit.values()):raise RuntimeError('Missing base Dusk emissive materials.')
    world=SAVE.new_blank_map(False)
    if not world: raise RuntimeError('Cannot open empty map')
    for key,group in groups.items():
        comp=populate(key,models[key],group)
        if key in mats:comp.set_material(0,mats[key])
        if key in props or key=='SkyDome' or key.startswith(('D_','F_','Pine','Fir')):
            comp.set_collision_profile_name('NoCollision')
            comp.get_owner().set_actor_enable_collision(False)
        elif key in ('Ground','Lake'):
            comp.set_collision_profile_name('BlockAll')
            comp.set_editor_property('can_ever_affect_navigation',False)
        if key in ('SkyDome','BoughA','BoughB','YoungFir','FrostReed','IceShards','Lake'):
            comp.set_cast_shadow(False)
        if isinstance(comp,ue.InstancedStaticMeshComponent):
            limits={'YoungFir':(25,34),'SnowBank':(64,84),'IceShards':(51,68),'FrostReed':(63,80)}
            if key.startswith('Bough'):
                end=doc['needle_range']
                comp.set_cull_distances(int((end-4)*100),int(end*100))
            elif key in limits:
                lo,hi=limits[key]
                comp.set_cull_distances(lo*100,hi*100)
            elif key.startswith(('Pine','Fir')):
                comp.set_cull_distances(15800,20100)
        for i,slot in enumerate(comp.get_material_slot_names()):
            mat=comp.get_material(i)
            if 'lamp' in (str(slot)+(mat.get_name() if mat else '')).lower():
                comp.set_material(i,emit['Lantern' if key=='Marker' else 'Window' if key in ('Cabin','Mill') else 'Bulb'])
    D['add_limits']()
    SH['trunks'](groups)
    start=vec(doc['start'],100)
    spawn(ue.PlayerStart,'Start',start,ue.Rotator(yaw=doc['start_yaw']))
    D['lights'](groups,doc)
    ACTORS.set_selected_level_actors([])
    ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(
        start+ue.Vector(0,0,42),ue.Rotator(pitch=6,yaw=doc['start_yaw']))
    if not SAVE.save_map(world,LEVEL):raise RuntimeError('Cannot save '+LEVEL)
    # UE marks the new bank material for instancing when it renders the first group.
    if not LIB.save_loaded_asset(mats['SnowBank'],True):
        raise RuntimeError('Cannot save instanced snow material for '+LEVEL)
    ue.log(f'WLG: saved {LEVEL}, {len(doc["objects"])} placements')


if __name__=='__main__':build()
