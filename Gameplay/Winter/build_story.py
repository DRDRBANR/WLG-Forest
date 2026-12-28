"""Reproducible editor pass in a scratch copy. Never rebuild a user's working map."""
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
MAP = '/Game/WLG_Dusk/Maps/L_Story'
# Stable wlg.Story.Shot number, sequence, route node and optional condition.
# The retired studio slots 9 and 10 stay vacant in all future bakes.
CUES = [
    (1, 'Apartment', 'portal', 'intro'), (2, 'Dryer', 'dryer', ''), (3, 'Chatters', 'chatters', ''),
    (4, 'Jar', 'jar', ''), (5, 'Jaeger', 'jaeger', ''), (6, 'Sleds', 'sleds', ''),
    (7, 'SouthRidge', 'south_ridge', ''), (8, 'StreamHouse', 'stream_house', ''),
    (11, 'Raid', 'raid', ''), (12, 'Escape', 'escape', ''), (13, 'Fork', 'fork', 'preview'),
    (14, 'Blizzard', 'blizzard', 'storm'), (15, 'Lost', 'lost', 'preview'), (16, 'Radio', 'radio', 'call'),
    (17, 'Lights', 'lights', 'merge'), (18, 'Home', 'home', 'door'), (19, 'Finale', 'home', 'enter')
]


def layout():
    return json.loads((REPO/'Data/Boreal/Layout_Story.json').read_text(encoding='utf-8-sig'))


def run(key, *args):
    return runpy.run_path(str(HERE/('build_'+key+'.py')), run_name='winter')['build'](*args)


def staging():
    import unreal as ue
    rt = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if not (rt/'WLGStoryBake.uproject').is_file() or rt == REPO/'Unreal':
        raise RuntimeError('Open WLGStoryBake.uproject in a disposable copy.')
    if json.loads((rt.parent/'Data/Boreal/Layout.json').read_text(encoding='utf-8-sig')) != layout():
        raise RuntimeError('Copy Layout_Story.json to Layout.json in staging only.')
    return rt


def base():
    rt = staging()
    run('weather')
    run('swarm')
    run('chatter07')
    run('prints')
    forest = runpy.run_path(str(HERE/'build_landscape.py'))
    models = forest['meshes'](rt.parent/'Data/Boreal', layout())
    runpy.run_path(str(rt/'BuildBoreal.py'), run_name='winter')['build'](story_models=models)


def cues(doc, sequences):
    import unreal as ue
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    if set(sequences) != {key for _, key, _, _ in CUES}:
        raise ValueError('Mismatched mission and camera lists')
    for index, key, node, event in CUES:
        wp = doc['waypoints'][node]
        loc = ue.Vector(*(100*x for x in wp['p']))
        rot = ue.Rotator(yaw=wp['yaw'])
        if key == 'Radio':
            radio = doc['props']['radio']
            rot = ue.Rotator(yaw=radio['yaw']+180., pitch=-14.)
        a = actors.spawn_actor_from_class(ue.LevelSequenceActor, loc, rot)
        a.set_actor_label(f'WLG_{index:02d}_{key}')
        a.set_folder_path('WLG_Story/Missions')
        a.set_sequence(sequences[key])
        opts = a.get_editor_property('playback_settings')
        for k, v in [('auto_play',False), ('disable_movement_input',True), ('disable_look_at_input',True)]:
            opts.set_editor_property(k, v)
        a.set_editor_property('playback_settings',opts)
        tags = ['WLG_Cut', 'WLG_ID='+key, 'WLG_Index='+str(index),
                'WLG_Radius='+str(round(100*wp['radius']))]
        if event:
            tags.append('WLG_Event='+event)
        a.set_editor_property('tags', [ue.Name(t) for t in tags])
        if not a.get_sequence():
            raise RuntimeError('No sequence on '+a.get_actor_label())


def finish():
    import unreal as ue
    rt = staging()
    doc = layout()
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    saver = ue.EditorLoadingAndSavingUtils
    if saver.get_dirty_map_packages():
        raise RuntimeError('Save work before opening the staging map')
    world = saver.load_map(MAP)
    if not world or any(a.actor_has_tag('WLG_Cut') for a in actors.get_all_level_actors()):
        raise RuntimeError('A clean base L_Story is required.')
    materials = runpy.run_path(str(HERE/'story_surfaces.py'))['build'](rt.parent/'Data/Boreal/Snow_Story.png')
    labels = {a.get_actor_label():a for a in actors.get_all_level_actors()}
    for key,mat in materials.items():
        labels['WLG_'+key].get_component_by_class(ue.StaticMeshComponent).set_material(0,mat)
    c = labels['WLG_Ground'].get_component_by_class(ue.StaticMeshComponent)
    c.set_editor_property('component_tags', [ue.Name('WLG_SnowGround')])
    c.set_editor_property('receives_decals', True)
    meshes = run('meshes')
    run('props', doc, meshes)
    cues(doc, run('sequences', doc))
    actors.set_selected_level_actors([])
    if not saver.save_map(world, MAP):
        raise RuntimeError('Could not save L_Story')
    ue.log(f'WLG_STORY_SAVED models={len(meshes)} cuts={len(CUES)}')
