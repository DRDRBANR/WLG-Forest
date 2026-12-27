"""Generate editable, two-camera story boards in the open L_Story editor level.

build(layout) returns {episode: LevelSequence}. Save L_Story afterwards: the
camera cuts reference real level actors. Never rebuild over hand edits. The
regenerate switch is for retrying the generator in a disposable copy only.
"""
import math

FOLDER = '/Game/WLG_Story/Sequences'
LEVEL = '/Game/WLG_Dusk/Maps/L_Story'
FPS = 24
CUT = FPS * 3


def above(p, offset):
    return p[0], p[1], p[2] + offset


def slide(lens, start, end, target, finish=None):
    """Three positions with independent pans. All input is in layout metres."""
    def middle(a, b):
        return tuple((x + y) / 2 for x, y in zip(a, b))

    finish = target if finish is None else finish
    return lens, [(start, target), (middle(start, end), middle(target, finish)), (end, finish)]


def plan(doc):
    wp, props, paths = doc['waypoints'], doc['props'], doc['paths']

    def post(name, height, distance, start_side, end_side, eye, lens, push=.6, aim=(0., 0.)):
        prop = props[name]
        yaw = math.radians(prop['yaw'])
        dx, dy = math.cos(yaw), math.sin(yaw)
        x, y, z = prop['p']

        def point(d, side, h):
            return x + dx*d - dy*side, y + dy*d + dx*side, z + h

        return slide(lens, point(distance, start_side, eye),
                     point(distance - push, end_side, eye + .08), point(*aim, height))

    def road(name, first, last, lead, height, target_height, lens=24):
        event = wp[name]
        path = paths[event['path']]
        start, stop = event['index'] + first, event['index'] + last
        if start < 0 or stop + lead >= len(path):
            raise ValueError('Camera beyond path bounds for ' + name)
        return lens, [(above(path[i], height), above(path[i + lead], target_height))
                      for i in range(start, stop + 1)]

    fire = (3.5, 0, -59.4)
    door = (1.7, 3.7, -58.9)
    cards = (40.614, -.232, -59.13)
    wc = (43.8, 1.25, -58.9)
    raid = wp['raid']['p']
    orange = (raid[0]-1.06, raid[1]+2.66, raid[2]+.98)
    mill = (raid[0]+.4, raid[1], raid[2]+2.15)
    home = (*doc['cabin']['xy'], doc['cabin']['floor']+1.65)
    porch = wp['home']['p']
    lost = wp['lost']['p']
    # Pegs 6 and 1 on the bent fir. Their distinctive repeated silhouette
    # tells the viewer the path has looped, without pointing to the exit.
    def bent(x, y, z):
        angle = math.radians(-32.)
        c, s = math.cos(angle), math.sin(angle)
        return (lost[0]-2.2+c*x-s*y, lost[1]+1.8+s*x+c*y, lost[2]-.07+z)
    return {
        'Apartment': (
            slide(24, (-1.6, -1.7, -58.5), (.7, -.75, -58.95), fire),
            slide(27, (.3, -.9, -58.5), (1.1, 1, -58.48), door)),
        'Dryer': (
            post('dryer', .85, 4.1, 1.8, .25, 1.55, 24),
            post('dryer', .96, 2.3, -.7, -.25, 1.22, 38, .32)),
        'Chatters': (
            post('chatters', 1.25, 4.5, -1.8, -.3, 1.02, 26),
            post('chatters', 1.13, 1.59, -.09, .11, 1.18, 68, .26, (.595, .183))),
        'Jar': (
            post('jar', 1.1, 3.9, 1.4, .45, 1.68, 27),
            post('jar', 1.08, 1.45, -.67, -.39, 1.2, 52, .23, (.26, -.32))),
        'Jaeger': (
            post('jaeger', 1.3, 5.3, -2.4, -.5, 1.45, 25),
            post('jaeger', 1.42, 2.5, .61, .22, 1.36, 45, .52, (-.7, -.48))),
        'Sleds': (
            post('sleds', .5, 4.5, 1.9, -.2, .8, 26),
            road('sleds', 2, 13, 3, 1.1, .77, 21)),
        'SouthRidge': (
            road('south_ridge', -7, -3, 3, 2.2, .95, 25),
            post('south_ridge', .43, 2.12, .93, .54, .82, 51, .42, (.40, .12))),
        'StreamHouse': (
            post('stream_house', 1.7, 13.2, 3, .6, 2.65, 24, 2.8),
            post('stream_house', 1.7, 9.6, -1.6, -.2, 1.6, 31, 1.5)),
        'Cards': (
            slide(24, (37.45, -1.5, -58.45), (37.96, -.4, -58.57), cards),
            slide(44, (39.19, -.04, -58.77), (39.44, -.22, -58.91), cards)),
        'Flipendo': (
            slide(32, (40.8, -1.5, -58.6), (41.3, -.65, -58.7), wc),
            slide(23, (39.3, 1.1, -58.55), (39.65, .65, -58.72), wc, (42, .55, -57.7))),
        'Raid': (
            slide(23, (raid[0]-4.9, raid[1]-.6, raid[2]+1.85),
                  (raid[0]-2.8, raid[1]-.7, raid[2]+2.5), orange, mill),
            road('raid', -5, -2, 2, 1.1, 1.4, 26)),
        'Escape': (
            post('escape', .75, 4.8, -2, -.5, 1.28, 25),
            road('escape', 1, 7, 3, 1.32, .94, 22)),
        'Fork': (
            post('fork', 1.8, 5.3, .8, -.8, 1.36, 27),
            road('fork', 1, 4, 3, 1.65, 1.2)),
        'Blizzard': (
            road('blizzard', -3, 1, 3, 1.6, 1.35),
            road('blizzard', 9, 12, 3, .8, 1.45, 32)),
        # The maximum whiteout transmits just 2% of contrast at a metre.
        # Move the camera to the prop instead of dialing down the weather.
        'Lost': (
            slide(24, bent(.73,-.235,.98), bent(.66,-.13,1.015), bent(.279,-.152,1.024)),
            slide(35, bent(.75,-.443,.96), bent(.64,-.57,.984), bent(.33,-.521,1.008))),
        'Radio': (
            post('radio', .8, .70, -.24, -.04, .84, 31, .17),
            post('radio', .83, .59, .12, -.04, .81, 52, .08)),
        'Lights': (
            post('radio', .964, .56, .07, -.03, .94, 72, -.23, (.003, -.02)),
            post('radio', 1.42, 3.09, -.62, .68, 1.24, 21, -.75, (.18, 1.35))),
        'Home': (
            road('home', -10, -5, 4, 1.68, 1.1),
            slide(26, above(paths[1][-4], 1.65), above(porch, 1.46), home)),
        'Finale': (
            slide(33, (.1, 1.2, -58.8), (1.25, .6, -59.05), fire),
            slide(26, (1.7, -.3, -59.04), (-1.9, -1.3, -58.36), fire)),
    }


def keys(shot, start):
    """Location XYZ in cm, roll / pitch / yaw in degrees. Unwrap at north."""
    _, poses = shot
    prev = None
    for i, (eye, aim) in enumerate(poses):
        x, y, z = (b-a for a, b in zip(eye, aim))
        pitch = math.degrees(math.atan2(z, math.hypot(x, y)))
        yaw = math.degrees(math.atan2(y, x))
        if prev is not None:
            yaw = prev + math.remainder(yaw-prev, 360)
        prev = yaw
        frame = start + round((CUT-1)*i/(len(poses)-1))
        yield frame, (eye[0]*100, eye[1]*100, eye[2]*100, 0., pitch, yaw)


def build(doc, regenerate=False):
    import unreal as ue
    lib = ue.EditorAssetLibrary
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if world.get_path_name().split('.')[0] != LEVEL:
        raise RuntimeError('Open ' + LEVEL + ' before creating camera bindings')
    scenes = plan(doc)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    cams = {a.get_actor_label(): a for a in actors.get_all_level_actors()
            if isinstance(a, ue.CineCameraActor)}
    tools = ue.AssetToolsHelpers.get_asset_tools()
    results = {}
    if not regenerate and any(lib.does_asset_exist(FOLDER + '/LS_' + name) for name in scenes):
        raise RuntimeError('Preserving existing sequences. Run on a clean copy of L_Story.')
    for episode, shots in scenes.items():
        name = 'LS_' + episode
        path = FOLDER + '/' + name
        if regenerate and lib.does_asset_exist(path):
            seq = lib.load_asset(path)
            if not isinstance(seq, ue.LevelSequence):
                raise TypeError(path)
            for track in seq.get_tracks():
                seq.remove_track(track)
            for binding in seq.get_bindings():
                binding.remove()
        else:
            seq = tools.create_asset(name, FOLDER, ue.LevelSequence, ue.LevelSequenceFactoryNew())
        if not seq:
            raise RuntimeError('Cannot create ' + path)
        seq.set_display_rate(ue.FrameRate(FPS, 1))
        seq.set_playback_range(0, CUT*2)
        seq.set_work_range(0., 6.)
        seq.set_view_range(0., 6.)
        cuts = seq.add_track(ue.MovieSceneCameraCutTrack)
        for i, shot in enumerate(shots):
            start = i*CUT
            samples = list(keys(shot, start))
            x, y, z, _, pitch, yaw = samples[0][1]
            location, rotation = ue.Vector(x, y, z), ue.Rotator(pitch=pitch, yaw=yaw)
            label = 'WLG_Cam_' + episode + ('_A' if i == 0 else '_B')
            cam = cams.get(label)
            if cam is None:
                cam = actors.spawn_actor_from_class(ue.CineCameraActor, location, rotation)
                cam.set_actor_label(label)
                cam.set_folder_path('WLG_Story/Cameras/' + episode)
            elif regenerate:
                cam.set_actor_location_and_rotation(location, rotation, False, True)
            else:
                raise RuntimeError('Existing camera ' + label)
            if cam.get_actor_label() != label:
                raise RuntimeError('Camera label mismatch for ' + label)
            lens = cam.get_cine_camera_component()
            lens.set_editor_property('current_focal_length', float(shot[0]))
            focus = ue.CameraFocusSettings()
            focus.set_editor_property('focus_method', ue.CameraFocusMethod.DISABLE)
            lens.set_editor_property('focus_settings', focus)
            binding = seq.add_possessable(cam)
            section = binding.add_track(ue.MovieScene3DTransformTrack).add_section()
            section.set_range(start, start + CUT)
            channels = section.get_channels_by_type(ue.MovieSceneScriptingDoubleChannel)
            if len(channels) != 9:
                raise RuntimeError('Expected nine transform channels in ' + path)
            for frame, values in samples:
                for channel, value in zip(channels, values):
                    channel.add_key(ue.FrameNumber(frame), value)
            cut = cuts.add_section()
            cut.set_range(start, start + CUT)
            cut.set_camera_binding_id(seq.get_binding_id(binding))
        if len(cuts.get_sections()) != 2 or len(seq.get_bindings()) != 2:
            raise RuntimeError('Incomplete camera cuts in ' + path)
        if not lib.save_loaded_asset(seq, False):
            raise RuntimeError('Cannot save ' + path)
        results[episode] = seq
    ue.log('WLG: %d editable sequences with two cameras each' % len(results))
    return results
