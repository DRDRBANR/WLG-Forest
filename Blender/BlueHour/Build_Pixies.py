"""WLG • Чатерсы 04. Blender 4.5 LTS.

Откройте новую сцену General. В рабочей области Scripting выберите
Open → Build_Pixies.py → Run Script. Скрипт лежит рядом с Manifest.json.
Или запустите Blender с --factory-startup -P /path/to/Build_Pixies.py.
Файл WLG_Pixies_04.blend создаётся один раз. Исходные GLB не меняются.
"""
import json
import math
import re
import struct
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

FPS = 50
LINEUP = (
    ('Ember1001', 'Тихий 1001', 0.0, 9.0),
    ('EmberGold', 'Проводник', 10.0, 4.0),
    ('EmberViolet', 'Фиолетовый', 4.2, -4.0),
    ('BotRed', 'Проказник', 6.5, -9.0),
)

text = getattr(bpy.context.space_data, 'text', None)
script_path = bpy.path.abspath(text.filepath) if text and text.filepath else __file__
ROOT = Path(script_path).resolve().parent
OUT = ROOT / 'WLG_Pixies_04.blend'
LOG = ROOT / 'Pixies_Build.log'


def log(message):
    print('[WLG]', message, flush=True)
    with LOG.open('a', encoding='utf-8') as stream:
        stream.write(str(message) + '\n')


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def new_general(scene):
    # Restrict the operation to a new, empty or unchanged General startup scene.
    check(not bpy.data.is_saved and not bpy.data.filepath and len(bpy.data.scenes) == 1
          and bpy.context.mode == 'OBJECT' and not bpy.data.actions,
          'Нужна новая несохранённая сцена General без анимаций.')
    objects = {o.name: o for o in bpy.data.objects}
    if not objects:
        return []
    check(set(objects) == {'Cube', 'Camera', 'Light'} and len(scene.objects) == 3
          and objects['Camera'].type == 'CAMERA' and objects['Light'].type == 'LIGHT'
          and all(not o.modifiers and not o.constraints and not o.parent for o in objects.values()),
          'В сцене есть другие объекты. Откройте новую сцену General.')
    cube = objects['Cube']
    check(cube.type == 'MESH' and len(cube.data.vertices) == 8 and len(cube.data.polygons) == 6
          and cube.location.length < 1e-6 and (cube.scale - Vector((1, 1, 1))).length < 1e-6
          and all(abs(abs(c) - 1) < 1e-6 for v in cube.data.vertices for c in v.co)
          and all(abs(v) < 1e-6 for v in cube.rotation_euler),
          'Куб изменён. Откройте новую сцену General.')
    return list(objects.values())


def read_glb(path):
    data = path.read_bytes()
    magic, version, length, size, kind = struct.unpack_from('<4sIII4s', data)
    check((magic, version, length, kind) == (b'glTF', 2, len(data), b'JSON'), path.name)
    doc = json.loads(data[20:20 + size])
    check(len(doc.get('animations', [])) == 1 and not doc.get('skins'), path.name)
    check(not any('uri' in item for k in ('buffers', 'images') for item in doc.get(k, [])),
          'Ожидался автономный GLB с упакованными текстурами.')
    return doc


def set_cycles(action, doc, nodes, period):
    """Use every action slot, including eyelids, rather than just the first legacy slot."""
    expected = {}
    for c in doc['animations'][0]['channels']:
        target = c['target']
        name = doc['nodes'][target['node']]['name']
        expected[name] = expected.get(name, 0) + (4 if target['path'] == 'rotation' else 3)
    count = 0
    for name, components in expected.items():
        obj = nodes[name]
        ad = obj.animation_data
        check(ad and ad.action == action and ad.action_slot, f'Нет анимации {obj.name}')
        curves = []
        for layer in action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                if bag:
                    curves.extend(bag.fcurves)
        check(len(curves) == components, f'Неполная анимация {obj.name}')
        for f in curves:
            keys = f.keyframe_points
            check(len(keys) > 1 and abs(keys[0].co.x) < .001 and abs(keys[-1].co.x - period) < .001,
                  f'Неверный период {obj.name} {f.data_path}')
            check(abs(keys[0].co.y - keys[-1].co.y) < .0001, f'Разрыв цикла {obj.name}')
            # Stabilize fractional float32 end times so every repeat stays in phase.
            keys[0].co.x, keys[-1].co.x = 0.0, float(period)
            f.update()
            mod = f.modifiers.new('CYCLES')
            mod.mode_before = mod.mode_after = 'REPEAT'
            count += 1
    return count


def import_one(scene, order, row, entry, y):
    ident, title, lift_mm, yaw = entry
    path = ROOT / row['path']
    doc = read_glb(path)
    period = round(FPS * row['duration'])
    old_objects = set(bpy.data.objects)
    old_actions = set(bpy.data.actions)
    old_images = set(bpy.data.images)
    log(f'Импорт {row["path"]}')
    result = bpy.ops.import_scene.gltf(
        filepath=str(path), import_pack_images=True, import_shading='NORMALS',
        import_scene_as_collection=False, import_select_created_objects=False,
        import_scene_extras=False, merge_vertices=False)
    check('FINISHED' in result, f'Ошибка импорта {ident}')
    batch = set(bpy.data.objects) - old_objects
    nodes = {re.sub(r'\.\d{3}$', '', o.name): o for o in batch}
    check(len(nodes) == len(batch) and set(nodes) == {n['name'] for n in doc['nodes']},
          f'Изменились узлы {ident}')
    meshes = [o for o in batch if o.type == 'MESH']
    check(sum(len(o.data.polygons) for o in meshes) == row['triangles'], f'Треугольники {ident}')
    check(all(len(o.data.uv_layers) >= 2 for o in meshes), f'Развёртка {ident}')
    actions = set(bpy.data.actions) - old_actions
    check(len(actions) == 1, f'Ожидался один клип {ident}')
    action = actions.pop()
    action.name = f'A_{ident}'
    action.use_fake_user = True
    curves = set_cycles(action, doc, nodes, period)
    images = set(bpy.data.images) - old_images
    check(len(images) >= len(doc.get('images', ())) > 0, f'Нет текстур {ident}')
    for image in images:
        if not image.packed_file:
            image.pack()
        check(image.packed_file and image.packed_file.size > 0, f'Пустая текстура {image.name}')

    group = bpy.data.collections.new(f'{order:02d}  {title}')
    scene.collection.children.link(group)
    group['WLG_GLTF'] = row['path']
    group['WLG_period_frames'] = period
    stand = bpy.data.objects.new(f'{ident} • Положение', None)
    group.objects.link(stand)
    stand.empty_display_size = .001
    stand.location = (0.0, y, lift_mm / 1000.0)
    stand.rotation_euler.z = math.radians(yaw)
    for name, obj in sorted(nodes.items()):
        old = list(obj.users_collection)
        group.objects.link(obj)
        for collection in old:
            collection.objects.unlink(obj)
        obj.name = ident + '.' + name
        obj['WLG_node'] = name
        if obj.type == 'MESH':
            obj.data.name = obj.name
        elif obj.type == 'EMPTY':
            obj.empty_display_size = .0004
            obj.empty_display_type = 'PLAIN_AXES'
    nodes['Root'].parent = stand

    def pose(frame):
        scene.frame_set(frame)
        return [nodes[wing].matrix_basis.to_quaternion().copy() for wing in ('Fin_L', 'Fin_R')]

    # Verify wing motion on the actual Blender dependency graph, including frame wrapping.
    first, second, repeated = pose(0), pose(2), pose(period + 2)
    for a, b, c in zip(first, second, repeated):
        check(abs(a.dot(b)) < .99999 and abs(b.dot(c)) > .99999, f'Проверка взмаха {ident}')
    scene.frame_set(0)
    check(nodes['Head'].matrix_world.translation.z > nodes['Root'].matrix_world.translation.z,
          f'Проверьте оси {ident}')
    scene.timeline_markers.new(ident, frame=period)
    log(f'{ident} OK · {len(meshes)} мешей · {len(images)} текстур упаковано · '
        f'{curves} кривых · период {period} кадров · взмах и повтор проверены')
    return nodes['Root'], period


def presentation(scene, width):
    stage = bpy.data.collections.new('05  Камера')
    scene.collection.children.link(stage)
    lens = bpy.data.cameras.new('WLG • Общий план')
    lens.type = 'ORTHO'
    lens.ortho_scale = width * 1.16
    lens.clip_start, lens.clip_end = .0001, 4.0
    camera = bpy.data.objects.new('WLG • Камера', lens)
    stage.objects.link(camera)
    camera.location = (.25, 0, .023)
    target = Vector((0, 0, .0195))
    quat = (target - camera.location).to_track_quat('-Z', 'Y')
    camera.rotation_euler = quat.to_euler()
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = 2160, 1080
    scene.render.resolution_percentage = 100
    world = bpy.data.worlds.new('Синий час')
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.0035, .0125, .032, 1)
    scene.world = world
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = 0.2
    # Keep the original working space active if launched by the text editor.
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != 'VIEW_3D':
                continue
            view = area.spaces.active
            view.clip_start, view.clip_end = .0001, 4.0
            view.overlay.show_overlays = False
            v = view.region_3d
            if v:
                v.view_location, v.view_distance = target, width * 1.03
                v.view_rotation = quat
                v.view_perspective = 'ORTHO'
            if screen.name.startswith('Layout'):
                view.shading.type = 'MATERIAL'
                view.shading.use_scene_world = True
                view.shading.use_scene_lights = True


def run():
    check(not OUT.exists(), f'Файл уже существует, перезапись отменена. {OUT.name}')
    scene = bpy.context.scene
    defaults = new_general(scene)
    models = {m['id']: m for m in json.loads((ROOT / 'Manifest.json').read_text(encoding='utf-8'))}
    rows = [models[entry[0]] for entry in LINEUP]
    for row in rows:
        read_glb(ROOT / row['path'])
    scene.name = 'WLG • Чатерсы 04'
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = 'MILLIMETERS'
    scene.render.fps, scene.render.fps_base = FPS, 1.0
    scene.frame_start = 0
    scene.frame_set(0)
    scene.sync_mode = 'NONE'
    widths = [m['size_cm'][1] / 100.0 for m in rows]
    gap = .009
    total = sum(widths) + gap * (len(rows) - 1)
    y = -total * .5
    periods = []
    roots = []
    for i, (row, entry, width) in enumerate(zip(rows, LINEUP, widths), 1):
        root_obj, period = import_one(scene, i, row, entry, y + width * .5)
        roots.append(root_obj)
        periods.append(period)
        y += width + gap
    # Each original period is preserved. The timeline wraps at their first common boundary.
    scene.frame_end = math.lcm(*periods) - 1
    scene.frame_set(0)
    for obj in defaults:
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in tuple(scene.collection.children):
        if not col.objects and not col.children:
            scene.collection.children.unlink(col)
    presentation(scene, total)
    bpy.context.view_layer.update()
    for obj in scene.objects:
        if obj.select_get():
            obj.select_set(False)
    roots[0].select_set(True)
    bpy.context.view_layer.objects.active = roots[0]
    check(not OUT.exists(), 'Файл назначения занят.')
    result = bpy.ops.wm.save_as_mainfile(filepath=str(OUT), check_existing=True,
                                        compress=True, relative_remap=False)
    check('FINISHED' in result and OUT.is_file() and OUT.stat().st_size > 0, 'Сохранение не завершено.')
    log(f'ГОТОВО · {OUT.name} · {OUT.stat().st_size} байт · {FPS} кадров/с')


try:
    log('Blender ' + bpy.app.version_string + ' · Чатерсы 04')
    run()
except Exception:
    log(traceback.format_exc())
    raise
