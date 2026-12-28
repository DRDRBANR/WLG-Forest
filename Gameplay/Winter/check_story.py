"""Read-only validation in UE: execute in a reopened L_Story before distributing the map."""
import csv
from pathlib import Path
import runpy
import unreal as ue

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def require(test, message):
    if not test:
        raise RuntimeError('WLG Story check: '+message)


def check(world):
    recipe = runpy.run_path(str(HERE/'build_story.py'), run_name='check')
    props = runpy.run_path(str(HERE/'build_props.py'), run_name='check')
    require(world.get_name() == 'L_Story', 'Open L_Story')
    runpy.run_path(str(HERE/'build_meshes.py'))['check_instance_materials']()
    actors = ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
    labels = {a.get_actor_label():a for a in actors}
    require(labels['WLG_Ground'].static_mesh_component.component_has_tag('WLG_SnowGround'), 'Footprint surface')
    for asset in ('Tracks/M_WLG_Boot','Materials/M_WLGSnowfall'):
        require(ue.EditorAssetLibrary.load_asset('/Game/WLG_Story/'+asset), asset)
    # The shipped level still serializes the 44 props and three lights of the
    # former underground studio. New bakes omit that entire group.
    legacy = [a for a in actors if a.actor_has_tag('WLG_Cards')]
    require(len(legacy) in (0, 47), 'Incomplete legacy studio set')
    for label in ('WLG_09_Cards','WLG_10_Flipendo'):
        require((label in labels) == bool(legacy), 'Unexpected legacy cue '+label)
    names = {a.static_mesh_component.static_mesh.get_name() for a in actors
             if a.actor_has_tag('WLG_Story') and not a.actor_has_tag('WLG_Cards')
             and isinstance(a,ue.StaticMeshActor)}
    with (REPO/'Blender/BlueHour/Models.tsv').open(encoding='utf-8-sig') as f:
        registry = {'SM_WLG_'+Path(r['GLB']).stem for r in csv.DictReader(f, delimiter='\t')}
    retired = {'SM_WLG_'+k for k in props['RETIRED']}
    require(registry-names == retired, 'Unexpected props '+str((registry-names)^retired))
    require('WLG_StoryMillSign' in labels and 'WLG_D_Waypost' not in labels, 'Single sign')
    require('WLG_Home_Portal' in labels, 'Missing final door')
    doc = recipe['layout']()
    items, lamps = props['plan'](doc)
    for key, material in (('Ground','M_ForestPowder'), ('Lake','M_DeepIce')):
        c = labels['WLG_'+key].get_component_by_class(ue.StaticMeshComponent)
        require(c.get_material(0).get_name()==material, 'Story surface '+key)
    for key, number in doc['counts'].items():
        if not key.startswith('Story'):
            continue
        a = labels['WLG_'+key]
        c = a.get_component_by_class(ue.StaticMeshComponent)
        require(c.static_mesh.get_name()==key, 'Forest model '+key)
        if number>1:
            require(c.get_instance_count()==number, 'Forest placement count '+key)
        if key.startswith('StoryThicket'):
            slots = {c.get_material(i).get_name() for i in range(len(c.get_material_slot_names()))}
            require(slots=={'M_TaigaBark','M_TaigaNeedle','M_TaigaSnow'}, 'Duck cover materials '+key)
            for i,row in enumerate(o for o in doc['objects'] if o['mesh']==key):
                pose = c.get_instance_transform(i,world_space=True)
                p = pose.translation
                require(max(abs(a-100*b) for a,b in zip((p.x,p.y,p.z),row['p']))<.1,
                        'Displaced duck cover '+key)
        solid = key.startswith(('StoryBoulder','StoryStump','StoryFallen','StoryMillSign'))
        require(a.get_actor_enable_collision()==solid, 'Forest collision '+key)
    home = labels['WLG_Home_Portal']
    require(home.actor_has_tag('WLG_Home') and not home.get_actor_enable_collision(),
            'Final door must leave collision to the movable leaf')
    p = home.get_actor_location()
    require(max(abs(a-b*100) for a,b in zip((p.x,p.y,p.z),doc['waypoints']['home']['p']))<.1,
            'Door and home cue must coincide')
    require(sum(a.actor_has_tag('WLG_Merge') for a in actors) == sum(v.merge for v in items), 'Violet swarm')
    # Older maps either kept the cat with the rack, or placed a complete
    # vestibule in the snow. New maps keep the cat separate, with no hallway.
    hallway = 'WLG_Threshold_PortalFrame' in labels
    halls = [a for a in actors if a.actor_has_tag('WLG_Threshold')]
    require(len(halls) == (16 if hallway else 0) and all(a.get_editor_property('hidden') for a in halls),
            'Legacy vestibule')
    count = sum(a.actor_has_tag('WLG_Story') for a in actors)
    require(count == len(items)+len(lamps)+len(halls)+len(legacy), 'Prop/light count')
    cabin = labels.get('WLG_StreamHouse_WalkableCabin')
    require(cabin and cabin.actor_has_tag('WLG_StreamHouse') and
            cabin.static_mesh_component.static_mesh.get_name() == 'SM_WalkableCabin', 'Cabin anchor')
    for stage, parts in (('Apartment', ('Portal', 'Hearth', 'Mat')), ('Dryer', ('Dryer', 'Radio', 'Net'))):
        for part in parts:
            source = labels.get('WLG_'+stage+'_'+part)
            require(source and source.actor_has_tag('WLG_'+stage) and
                    source.static_mesh_component.static_mesh.get_name() == 'SM_WLG_'+part, 'Entrance source '+part)
    if 'WLG_Finale_Cat' in labels:
        for stage in ('Dryer', 'Finale'):
            group = [a for a in actors if a.actor_has_tag('WLG_'+stage)]
            require(group and all(a.get_editor_property('hidden') for a in group), 'Initial visibility '+stage)
        require(labels['WLG_Finale_Cat'].get_actor_location().z < -4500 and 'WLG_Dryer_Cat' not in labels, 'Finale cat')
        require(labels['WLG_Dryer_Dryer'].actor_has_tag('WLG_Prop=Dryer'), 'Missing rack focus')
    else:
        cat = labels.get('WLG_Dryer_Cat')
        require(not hallway and cat and cat.actor_has_tag('WLG_Dryer'), 'Legacy cat')
    if hallway:
        for part in ('PortalLeaf','PortalFrame'):
            require(labels['WLG_Threshold_'+part].actor_has_tag('WLG_Prop='+part), 'Missing '+part)
        leaf = labels['WLG_Threshold_PortalLeaf']
        require(leaf.static_mesh_component.get_editor_property('mobility') == ue.ComponentMobility.MOVABLE, 'Door mobility')
        walls = [a for a in actors if a.actor_has_tag('WLG_JambWall')]
        require(len(walls)==5 and all(not a.get_actor_enable_collision() for a in walls), 'Exit collision')
    for i, name, node, event in recipe['CUES']:
        a = labels[f'WLG_{i:02d}_{name}']
        require(a.actor_has_tag('WLG_Cut') and a.actor_has_tag('WLG_Index='+str(i)), name)
        require(not event or a.actor_has_tag('WLG_Event='+event), 'Cue '+name)
        seq = a.get_sequence()
        require(seq and seq.get_name() == 'LS_'+name, 'Sequence '+name)
        cuts = [t for t in seq.get_tracks() if isinstance(t,ue.MovieSceneCameraCutTrack)]
        require(len(cuts)==1 and len(cuts[0].get_sections())==2, 'Cuts '+name)
        targets = set()
        for binding in seq.get_bindings():
            found = seq.locate_bound_objects(binding,world)
            require(len(found)==1 and isinstance(found[0],ue.CineCameraActor), 'Broken camera '+name)
            targets.add(found[0].get_actor_label())
        require(targets=={'WLG_Cam_'+name+'_A', 'WLG_Cam_'+name+'_B'}, 'Camera pair '+name)
    ue.log(f'WLG_STORY_PASS models={len(registry)} placed={len(items)} lights={len(lamps)} '
           f'cues={len(recipe["CUES"])} legacy_studio={len(legacy)}')


if __name__ == '__main__':
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    check(world)
    runpy.run_path(str(REPO/'Unreal/CheckDusk.py'),run_name='check')['check'](world)
