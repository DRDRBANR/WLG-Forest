"""Combine the three WLG placement lists and their GLB assets for Blender.
Run python3 -B Tools/export_full.py. No Blender or third-party modules needed.
"""
import json
import math
import struct
from collections import Counter

from check import read
from generate import ROOT, OUT, swap


def main():
    objects = []
    for layer in ('placements', 'details', 'festive'):
        objects.extend(json.loads((OUT / (layer + '.json')).read_text(encoding='utf-8'))['objects'])
    names = list(dict.fromkeys(o['mesh'] for o in objects))
    scene = dict(asset=dict(version='2.0', generator='WLG Forest full scene'),
                 scene=0, scenes=[dict(name='WLG Forest', nodes=list(range(len(objects))))],
                 nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[])
    blob = bytearray()
    expected = {}
    for name in names:
        path = OUT / 'Meshes' / (name + '.glb')
        doc, geometry = read(path)
        assert list(geometry) == [name] and len(doc['meshes']) == 1
        expected.update(geometry)
        # Keep the original position, normal and index bytes intact. Only the
        # buffer offsets and glTF references change in the combined document.
        start_view = len(scene['bufferViews'])
        start_acc = len(scene['accessors'])
        for view in doc['bufferViews']:
            view['byteOffset'] += len(blob)
            scene['bufferViews'].append(view)
        for acc in doc['accessors']:
            acc['bufferView'] += start_view
            scene['accessors'].append(acc)
        blob.extend(path.read_bytes()[-doc['buffers'][0]['byteLength']:])
        mesh = doc['meshes'][0]
        for prim in mesh['primitives']:
            prim['indices'] += start_acc
            prim['attributes'] = {k: v + start_acc for k, v in prim['attributes'].items()}
            mat = doc['materials'][prim['material']]
            if mat not in scene['materials']:
                scene['materials'].append(mat)
            prim['material'] = scene['materials'].index(mat)
        scene['meshes'].append(mesh)
    counts = Counter()
    for item in objects:
        name = item['mesh']
        counts[name] += 1
        label = name if counts[name] == 1 else '%s_%04d' % (name, counts[name])
        a = -math.radians(item['yaw']) / 2
        scene['nodes'].append(dict(name=label, mesh=names.index(name),
                                   translation=swap(item['p']), scale=swap(item['s']),
                                   rotation=[0, math.sin(a), 0, math.cos(a)]))
    scene['buffers'] = [dict(byteLength=len(blob))]
    meta = json.dumps(scene, separators=(',', ':'), allow_nan=False).encode()
    meta += b' ' * (-len(meta) % 4)
    header = struct.pack('<4sIII4s', b'glTF', 2, 28 + len(meta) + len(blob), len(meta), b'JSON')
    path = ROOT / 'Forest-Full.glb'
    path.write_bytes(header + meta + struct.pack('<I4s', len(blob), b'BIN\0') + blob)
    combined, actual = read(path)
    assert actual == expected and len(combined['nodes']) == len(objects)
    assert any(m['name'] == 'Lamp' and any(m['emissiveFactor']) for m in combined['materials'])
    print(path.name, len(actual), 'meshes,', len(objects), 'instances,',
          len(combined['materials']), 'materials,', path.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
