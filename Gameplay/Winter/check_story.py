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
    actors = ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
    labels = {a.get_actor_label():a for a in actors}
    require(labels['WLG_Ground'].static_mesh_component.component_has_tag('WLG_SnowGround'), 'Footprint surface')
    for asset in ('Tracks/M_WLG_Boot','Materials/M_WLGSnowfall'):
        require(ue.EditorAssetLibrary.load_asset('/Game/WLG_Story/'+asset), asset)
    names = {a.static_mesh_component.static_mesh.get_name() for a in actors
             if a.actor_has_tag('WLG_Story') and isinstance(a,ue.StaticMeshActor)}
    with (REPO/'Blender/BlueHour/Models.tsv').open(encoding='utf-8-sig') as f:
        registry = {'SM_WLG_'+Path(r['GLB']).stem for r in csv.DictReader(f, delimiter='\t')}
    require(not registry - names, 'Missing props '+str(registry-names))
    items, lamps = props['plan'](recipe['layout']())
    require(sum(a.actor_has_tag('WLG_Story') for a in actors) == len(items)+len(lamps), 'Prop/light count')
    require(sum(a.actor_has_tag('WLG_Merge') for a in actors) == sum(v.merge for v in items), 'Violet swarm')
    for i, (name, node, event) in enumerate(recipe['CUES'], 1):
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
    ue.log(f'WLG_STORY_PASS models={len(registry)} placed={len(items)} lights={len(lamps)} cues={i}')


if __name__ == '__main__':
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    check(world)
    runpy.run_path(str(REPO/'Unreal/CheckDusk.py'),run_name='check')['check'](world)
