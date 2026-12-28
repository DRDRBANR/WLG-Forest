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


def family(key):
    if key.startswith('Fir'):return 'TaigaFir'
    if key.startswith('Pine'):return 'TaigaPine'
    if key=='YoungFir':return 'TaigaYoung'
    return None


def canopy_materials():
    """One set of draw materials shared by all growth stages and both mesh LODs."""
    result={}
    for part in ('Bark','Needle','Snow','Tips'):
        mname='M_Taiga'+part
        path='/Game/WLG_Dusk/Materials/'+mname
        if LIB.does_asset_exist(path):
            previous=LIB.load_asset(path)
            if ue.MaterialEditingLibrary.has_material_usage(previous,ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES):
                result[part]=previous
                continue
        mat=make(mname)
        mat.set_editor_property('dithered_lod_transition',True)
        mat.set_editor_property('two_sided',part!='Bark')
        if part=='Needle':
            tex=texture('NeedleAtlas',srgb=True,compression_settings=TC.TC_BC7,
                        max_texture_size=4096,do_scale_mips_for_alpha_coverage=True,
                        alpha_coverage_thresholds=ue.Vector4(0.,0.,0.,.32))
            mat.set_editor_property('blend_mode',ue.BlendMode.BLEND_MASKED)
            mat.set_editor_property('opacity_mask_clip_value',.32)
            mat.set_editor_property('shading_model',ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
            base=node(mat,ue.MaterialExpressionTextureSample,-830,-295,texture=tex)
            connect(base,MP.MP_OPACITY_MASK,'A')
            tint=node(mat,ue.MaterialExpressionMultiply,-385,165,const_b=.24)
            link(base,'RGB',tint,'A')
            connect(tint,MP.MP_SUBSURFACE_COLOR)
        elif part=='Bark':
            base=node(mat,ue.MaterialExpressionTextureSample,-720,-230,texture=texture('TaigaTrunk',srgb=True))
            normal=texture('TaigaTrunk_N',srgb=False,compression_settings=TC.TC_NORMALMAP)
            connect(node(mat,ue.MaterialExpressionTextureSample,-720,235,texture=normal,
                         sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_NORMAL),MP.MP_NORMAL)
        elif part=='Tips':
            base=node(mat,ue.MaterialExpressionTextureSample,-780,-180,texture=texture('TaigaBud',srgb=True))
            # The blue-hour trees stay fully foliated underneath this close layer.
            # Fade only the freestanding needles, starting at their fine points.
            mat.set_editor_property('blend_mode',ue.BlendMode.BLEND_MASKED)
            fade=node(mat,ue.MaterialExpressionPerInstanceFadeAmount,-830,260)
            diff=node(mat,ue.MaterialExpressionSubtract,-425,260)
            uv=node(mat,ue.MaterialExpressionTextureCoordinate,-1180,455)
            v=node(mat,ue.MaterialExpressionComponentMask,-820,455,r=False,g=True,b=False,a=False)
            link(uv,'',v,'')
            link(fade,'',diff,'A')
            link(v,'',diff,'B')
            mat.set_editor_property('opacity_mask_clip_value',.012)
            connect(diff,MP.MP_OPACITY_MASK)
        else:
            base=node(mat,ue.MaterialExpressionConstant3Vector,-575,-140,constant=ue.LinearColor(.631,.726,.806,1.))
        connect(base,MP.MP_BASE_COLOR)
        connect(node(mat,ue.MaterialExpressionConstant,-320,0,r=.88),MP.MP_ROUGHNESS)
        connect(node(mat,ue.MaterialExpressionConstant,-320,-85,r=.13),MP.MP_SPECULAR)
        ue.MaterialEditingLibrary.set_base_material_usage(mat,ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES,True)
        result[part]=save(mat)
    return result


def conifer(key,palette):
    """Reuse the same detailed tree regardless of its original distance to a path."""
    tree=mesh(key)
    tips=mesh(key+'Tips')
    slots=['TaigaBark','TaigaNeedle','TaigaSnow']
    if EDITOR.get_lod_count(tree)<2:
        far=mesh(key+'Far')
        for part in (tree,far):
            if [str(m.material_slot_name) for m in part.static_materials]!=slots:
                raise RuntimeError('Unexpected conifer slots on '+part.get_name())
            for i,slot in enumerate(slots):
                part.set_material(i,palette[slot[5:]])
        if EDITOR.set_lod_from_static_mesh(tree,1,far,0,True)!=1:
            raise RuntimeError('Cannot attach the distant crown to '+key)
        if not EDITOR.set_lod_screen_sizes(tree,[1.,.145 if key=='TaigaYoung' else .285]):
            raise RuntimeError('Missing LOD transition for '+key)
        if not LIB.save_loaded_asset(far,False):raise RuntimeError('Cannot save '+far.get_name())
    for lod in (0,1):
        for i,slot in enumerate(slots):
            if EDITOR.get_lod_material_slot(tree,lod,i)!=i:
                raise RuntimeError('Wrong LOD slot on '+key)
    for i,slot in enumerate(slots):
        if tree.get_material(i)!=palette[slot[5:]]:tree.set_material(i,palette[slot[5:]])
    if tips.get_material(0)!=palette['Tips']:tips.set_material(0,palette['Tips'])
    for model in (tree,tips):
        if not LIB.save_loaded_asset(model,True):raise RuntimeError('Cannot save '+model.get_name())
    ue.log(f'WLG: {key} {tree.get_num_triangles(0)}/{tree.get_num_triangles(1)} {EDITOR.get_lod_screen_sizes(tree)}')
    return tree,tips


def decorated_spruce(palette):
    tree=mesh('TaigaFestive')
    bindings={'TaigaBark':'Bark','TaigaNeedle':'Needle','TaigaSnow':'Snow','PorchTips':'Tips'}
    for slot,part in bindings.items():
        i=tree.get_material_index(slot)
        if i<0:raise RuntimeError('Missing tree material '+slot)
        if tree.get_material(i)!=palette[part]:tree.set_material(i,palette[part])
    if not LIB.save_loaded_asset(tree,True):raise RuntimeError('Cannot save the porch spruce')
    return tree


def surfaces():
    # Keep one full panorama across the UV cut, including mipmaps.
    skytex=texture('BorealSkyColor',srgb=True,compression_settings=TC.TC_BC7,
                   lod_group=ue.TextureGroup.TEXTUREGROUP_SKYBOX,
                   max_texture_size=8192,filter=ue.TextureFilter.TF_TRILINEAR,
                   address_x=ue.TextureAddress.TA_WRAP,address_y=ue.TextureAddress.TA_CLAMP,
                   mip_gen_settings=ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    return {'SkyDome':D['sky'](skytex,'M_Night_'+name,doc['lights']['sky_gain']),
            'Ground':D['snow'](texture('Snow_'+name,srgb=True),'M_WindSnow_'+name),
            'Lake':ice()}


def build(story_models=None):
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
    props={'FrostReed','IceShards'}
    palette=canopy_materials()
    # Consolidate the additional needle layers to one HISM per species.
    crowns={}
    for k in list(groups):
        species=family(k)
        if not species:continue
        if species not in crowns:crowns[species]=conifer(species,palette)
        groups[species+'Tips'].extend(groups[k])
    models={'Ground':mesh('Land_'+name,True),'Lake':mesh('IceSurface',True),'SkyDome':mesh('BorealSky')}
    if story_models:
        models.update(story_models)
        models['Ground']=models.pop('Land_Story')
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
        elif k=='F_NewYearTree':
            models[k]=decorated_spruce(palette)
        elif k in props:
            models[k]=mesh(k)
        elif family(k):
            models[k]=crowns[family(k)][0]
        elif k.endswith('Tips') and k[:-4] in crowns:
            models[k]=crowns[k[:-4]][1]
        elif k=='Marker':
            models[k]=asset(ROOT.parent/'Data'/'Dusk'/'Tw_Marker.glb',ue.StaticMesh)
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
        if story_models and key in story_models:
            solid=key.startswith(('StoryBoulder','StoryFallen','StoryStump','StoryMillSign'))
            comp.set_collision_profile_name('BlockAll' if solid else 'NoCollision')
            comp.get_owner().set_actor_enable_collision(solid)
            if isinstance(comp,ue.InstancedStaticMeshComponent):
                comp.set_cull_distances(7300,9400)
        elif key in props or key=='SkyDome' or family(key) or key.startswith(('D_','F_','Taiga')):
            comp.set_collision_profile_name('NoCollision')
            comp.get_owner().set_actor_enable_collision(False)
        elif key in ('Ground','Lake'):
            comp.set_collision_profile_name('BlockAll')
            comp.set_editor_property('can_ever_affect_navigation',False)
        if key.endswith('Tips') or key in ('SkyDome','FrostReed','IceShards','Lake'):
            comp.set_cast_shadow(False)
        if isinstance(comp,ue.InstancedStaticMeshComponent):
            limits={'YoungFir':(49,67),'IceShards':(51,68),'FrostReed':(63,80)}
            if key.endswith('Tips'):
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
    ue.log(f'WLG: saved {LEVEL}, {len(doc["objects"])} placements')


if __name__=='__main__':build()
