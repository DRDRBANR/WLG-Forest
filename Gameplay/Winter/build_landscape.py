"""Bake the open Story route into a disposable WLGStoryBake copy, never the active editor."""
from collections import defaultdict
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
FOREST = '/Game/WLG_Story/Forest'


def stage():
    story = runpy.run_path(str(HERE/'build_story.py'))
    rt = story['staging']()
    return story, rt, rt.parent/'Data/Boreal'


def stone():
    import unreal as ue
    lib = ue.EditorAssetLibrary
    path = FOREST+'/M_Granite'
    if lib.does_asset_exist(path):
        return lib.load_asset(path)
    mat = ue.AssetToolsHelpers.get_asset_tools().create_asset('M_Granite', FOREST, ue.Material, ue.MaterialFactoryNew())
    graph = runpy.run_path(str(HERE/'story_surfaces.py'))['_Graph'](ue,mat)
    n = graph.node
    # Solid noise in world cm keeps the mineral veins continuous across UV seams.
    grains = n('Noise',-1040,0,scale=.31,levels=3,output_min=0.,output_max=1.)
    veins = n('Noise',-1040,-380,scale=.037,levels=3,output_min=0.,output_max=1.)
    dark = n('Constant3Vector',-850,-560,constant=ue.LinearColor(.043,.047,.051,1.))
    grey = n('Constant3Vector',-850,-740,constant=ue.LinearColor(.21,.233,.251,1.))
    swirls = n('LinearInterpolate',-540,-380,{'A':dark,'B':grey,'Alpha':veins})
    chips = n('LinearInterpolate',-510,30,{'Alpha':grains},const_a=.59,const_b=1.28)
    tint = n('Multiply',-220,-260,{'A':swirls,'B':chips})
    rough = n('LinearInterpolate',-220,50,{'Alpha':grains},const_a=.68,const_b=.93)
    ue.MaterialEditingLibrary.set_base_material_usage(mat,ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES,True)
    return graph.output(tint, n('Constant3Vector',-260,300,constant=ue.LinearColor(0,0,1,1)),
                        rough,n('Constant',-260,500,r=.28))


def sawn_boards(ue, name, rgb):
    """Stretch two scales of the shared relief along the board UVs."""
    lib=ue.EditorAssetLibrary
    folder=FOREST+'/StoryMillHall'
    key='M_Sawn_'+name
    if lib.does_asset_exist(folder+'/'+key):
        return lib.load_asset(folder+'/'+key)
    mat=ue.AssetToolsHelpers.get_asset_tools().create_asset(key,folder,ue.Material,ue.MaterialFactoryNew())
    graph=runpy.run_path(str(HERE/'story_surfaces.py'))['_Graph'](ue,mat)
    n=graph.node
    grain=lib.load_asset('/Game/WLG_Dusk/Imports/T_Sastrugi_N/T_Sastrugi_N')
    small=graph.sample(grain,-1310,-310,n('TextureCoordinate',-1540,-310,u_tiling=2.1,v_tiling=.41),'NORMAL')
    broad=graph.sample(grain,-1310,40,n('TextureCoordinate',-1540,40,u_tiling=.52,v_tiling=.20),'NORMAL')
    slope=n('LinearInterpolate',-970,-140,{'A':small,'B':broad},const_alpha=.57)
    streak=n('ComponentMask',-700,-240,{'':slope},r=True,g=False,b=False,a=False)
    tint=n('Constant3Vector',-680,-450,constant=ue.LinearColor(*rgb,1.))
    gain=n('Add',-470,-230,{'A':streak},const_b=1.)
    color=n('Multiply',-245,-320,{'A':tint,'B':gain})
    normal=n('LinearInterpolate',-460,65,{'A':slope,'B':n('Constant3Vector',-690,180,constant=ue.LinearColor(0,0,1,1))},const_alpha=.58)
    return graph.output(color,normal,n('Constant',-250,240,r=.79),n('Constant',-250,370,r=.31))


def meshes(data, doc):
    import unreal as ue
    lib, mel = ue.EditorAssetLibrary, ue.MaterialEditingLibrary
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    tools = ue.AssetToolsHelpers.get_asset_tools()
    usage = ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    if not lib.does_directory_exist(FOREST):
        lib.make_directory(FOREST)
    shared = {key:lib.load_asset('/Game/WLG_Dusk/Materials/M_'+key)
              for key in ('TaigaBark','TaigaNeedle','TaigaSnow')}
    shared.update(Stone=stone())
    result = {}
    terrain = ['Land_Story'] if 'Ground' in doc['counts'] else []
    # These four parts share the original mill transform. Gameplay assembles
    # them so the moving lock and cargo never get baked into the building.
    mill = ['StoryMillHall','StoryMillGrille','StoryMillLock','StoryMillLogs'] if 'Mill' in doc['counts'] else []
    for key in terrain + mill + [k for k in doc['counts'] if k.startswith('Story')]:
        folder = FOREST+'/'+key
        if not lib.does_directory_exist(folder):
            task = ue.AssetImportTask()
            for field,value in dict(filename=str(data/(key+'.glb')),destination_path=folder,
                                    automated=True,replace_existing=False,save=True).items():
                task.set_editor_property(field,value)
            tools.import_asset_tasks([task])
        assets = [lib.load_asset(path) for path in lib.list_assets(folder,True,False)]
        mesh, = [a for a in assets if isinstance(a,ue.StaticMesh)]
        settings = editor.get_nanite_settings(mesh) if editor else mesh.get_editor_property('nanite_settings')
        if settings.get_editor_property('enabled'):
            settings.set_editor_property('enabled',False)
            if editor:
                editor.set_nanite_settings(mesh,settings,True)
            else:
                mesh.set_editor_property('nanite_settings',settings)
        solid = key.startswith(('StoryBoulder','StoryStump','StoryFallen','StoryMillSign','StoryMillHall','Land_'))
        if editor and (editor.get_simple_collision_count(mesh) or editor.get_convex_collision_count(mesh)):
            editor.remove_collisions(mesh)
        if solid:
            mesh.modify()
            mesh.get_editor_property('body_setup').set_editor_property(
                'collision_trace_flag',ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        for i,slot in enumerate(mesh.static_materials):
            name = str(slot.material_slot_name)
            if name in shared:
                mesh.set_material(i,shared[name])
            if name == 'Lamp' and key == 'StoryMillHall':
                mesh.set_material(i,lib.load_asset('/Game/WLG_Dusk/Materials/M_Window'))
            timber={'Larch':(.39,.166,.064),'RoughPine':(.29,.103,.038),
                    'Weathered':(.186,.075,.034),'Pitch':(.078,.033,.019)}
            if key=='StoryMillHall' and name in timber:
                mesh.set_material(i,sawn_boards(ue,name,timber[name]))
            mat = mesh.get_material(i)
            if not mat:
                raise RuntimeError(f'Missing {name} on {key}')
            if doc['counts'].get(key,0)>1 and not mel.has_material_usage(mat,usage):
                if not mat.get_path_name().startswith(FOREST+'/'):
                    raise RuntimeError('Missing instancing support on '+mat.get_name())
                mel.set_material_usage_override(mat,usage,True,True)
            if name in ('Haw','Anvil','Plated','Brass','Wrought','Ochre'):
                for p in mel.get_scalar_parameter_names(mat.get_base_material()):
                    if 'roughness' in str(p).lower():
                        mel.set_material_instance_scalar_parameter_value(mat,p,.36)
                    if name!='Haw' and 'metallic' in str(p).lower():
                        mel.set_material_instance_scalar_parameter_value(mat,p,.62)
            if mat.get_path_name().startswith(FOREST+'/') and not lib.save_loaded_asset(mat,True):
                raise RuntimeError('Cannot save '+name)
        if not lib.save_loaded_asset(mesh,False):
            raise RuntimeError('Cannot save '+key)
        result[key] = mesh
        ue.log('WLG_FOREST_MODEL '+key+' '+str(mesh.get_num_triangles(0)))
    return result


def prepare():
    story,rt,data = stage()
    meshes(data,story['layout']())


def build():
    """Update stock Story geometry, cue positions and linked cameras together."""
    import unreal as ue
    story,rt,data = stage()
    doc = story['layout']()
    lib = ue.EditorAssetLibrary
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    saver = ue.EditorLoadingAndSavingUtils
    if saver.get_dirty_map_packages():
        raise RuntimeError('Save work before opening the staging level.')
    dusk = runpy.run_path(str(rt/'BuildDusk.py'),run_name='wlg_dusk_shared')
    shared = dusk['SH']
    models = meshes(data,doc)
    surface = runpy.run_path(str(HERE/'story_surfaces.py'))
    root = surface['DEST']
    if lib.does_asset_exist(root+'/M_DeepIce'):
        materials = {k:lib.load_asset(root+'/'+v) for k,v in [('Ground','M_ForestPowder'),('Lake','M_DeepIce')]}
    else:
        materials = surface['build'](data/'Snow_Story.png')
    world = saver.load_map(story['MAP'])
    if not world:
        raise RuntimeError('Missing base L_Story')
    labels = {a.get_actor_label():a for a in actors.get_all_level_actors()}
    groups = defaultdict(list)
    vec = shared['vec']
    for row in doc['objects']:
        key = row['mesh']
        pose = (vec(row['p'],100),ue.Rotator(yaw=row['yaw']),vec(row['s']))
        groups[key].append(pose)
        for kind,name in (('Fir','Fir'),('Pine','Pine'),('YoungFir','Young')):
            if key.startswith(kind):
                groups['Taiga'+name+'Tips'].append(pose)
    for label,a in labels.items():
        key = label.removeprefix('WLG_')
        if (a.actor_has_tag('WLG_Story') or a.actor_has_tag('WLG_Cut') or
            key.startswith('Path_') or key in ('D_Waypost','FrostReed','Boulder','D_Stump',
             'D_Rowan','D_Willow','D_Fallen','TrunkCollision') or key.startswith('Story')):
            if not actors.destroy_actor(a):
                raise RuntimeError('Cannot clear staging actor '+label)
    for key,group in groups.items():
        if key.startswith('Story'):
            comp = shared['populate'](key,models[key],group)
            solid = key.startswith(('StoryBoulder','StoryFallen','StoryStump','StoryMillSign'))
            comp.set_collision_profile_name('BlockAll' if solid else 'NoCollision')
            comp.get_owner().set_actor_enable_collision(solid)
            if isinstance(comp,ue.InstancedStaticMeshComponent):
                comp.set_cull_distances(7300,9400)
            continue
        actor = labels['WLG_'+key]
        comp = actor.get_component_by_class(ue.StaticMeshComponent)
        actor.modify()
        comp.modify()
        if isinstance(comp,ue.InstancedStaticMeshComponent):
            comp.clear_instances()
            comp.add_instances([ue.Transform(location=p,rotation=r,scale=s) for p,r,s in group],False,True,False)
            if comp.get_instance_count()!=len(group):
                raise RuntimeError('Incomplete instances '+key)
        elif len(group)==1:
            p,r,s = group[0]
            actor.set_actor_transform(ue.Transform(location=p,rotation=r,scale=s),False,True)
        else:
            raise RuntimeError('Expected instancing '+key)
        if key=='Ground':
            comp.set_static_mesh(models['Land_Story'])
            comp.set_collision_profile_name('BlockAll')
            comp.set_editor_property('component_tags',[ue.Name('WLG_SnowGround')])
            comp.set_editor_property('receives_decals',True)
        if key in materials:
            comp.set_material(0,materials[key])
    shared['trunks'](groups)
    for i,(p,_,_) in enumerate(groups['Marker'],1):
        dusk['point']('Path_%02d'%i,p+ue.Vector(0,0,216),doc['lights']['trail_cd'],532,(1.,.419,.136))
    p,r,_ = groups['Mill'][0]
    labels['WLG_MillYard'].set_actor_location(p+r.get_forward_vector()*880+ue.Vector(0,0,300),False,True)
    props = runpy.run_path(str(HERE/'build_props.py'))
    models = {k:lib.load_asset(f'/Game/WLG_Story/Props/{k}/SM_WLG_{k}/StaticMeshes/SM_WLG_{k}')
              for k in {p.name for p in props['plan'](doc)[0]}-{'Cube','WalkableCabin'}}
    props['build'](doc,models)
    seq = runpy.run_path(str(HERE/'build_sequences.py'))
    story['cues'](doc,seq['build'](doc,regenerate=True))
    actors.set_selected_level_actors([])
    if not saver.save_map(world,story['MAP']):
        raise RuntimeError('Could not save Story')
    ue.log('WLG_FOREST_SAVED '+str(doc['counts']))
