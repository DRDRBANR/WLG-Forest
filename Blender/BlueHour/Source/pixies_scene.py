"""One drag-and-drop GLB with the four close-up models and a shared 8 s loop.
The four individual production files keep their own original timing."""
from export import M, P, parent, sockets, CLIPS, clear, gen, sw, export
from pathlib import Path
import numpy as np
import sys

lineup = (
    ('Ember1001', (0, 50, 1), 5),
    ('EmberGold', (0, 13, 11), 6),
    ('EmberViolet', (0, -15, 3), 4),
    ('BotRed', (0, -47, 7), 10),
)

def make(path):
    if path.exists():
        raise FileExistsError(path)
    meshes, origins, links, hooks, motion = {}, {}, {}, {}, {}
    for name, pos, repeats in lineup:
        gen(name)
        delta = np.array(pos, dtype=float) * .001
        def id_for(node):
            return name + '_' + node if node else None
        for node, parts in M.items():
            for raw in parts.values():
                raw[:, :, :3] += delta
            meshes[id_for(node)] = parts
            origins[id_for(node)] = P[node] + delta
            links[id_for(node)] = id_for(parent[node])
        for anchor, (p,node) in sockets.items():
            hooks[id_for(anchor)] = (p + delta, id_for(node))
        period = max(seq[-1][0] for seq in CLIPS.values())
        for (node,kind),seq in CLIPS.items():
            assert abs(seq[-1][0]-period)<1e-5 and np.allclose(seq[0][1],seq[-1][1])
            offset = sw(delta) if kind == 'translation' and node == 'Root' else 0.
            keys = []
            for n in range(repeats):
                for t,v in seq[:-1]:
                    keys.append(((n+t/period)*8./repeats,np.asarray(v)+offset))
            keys.append((8.,keys[0][1]))
            motion[id_for(node),kind] = keys
    clear()
    M.update(meshes)
    P.update(origins)
    parent.update(links)
    sockets.update(hooks)
    CLIPS.update(motion)
    path.parent.mkdir(exist_ok=True,parents=True)
    export(path,animated=True,anchors=True)

if __name__ == '__main__':
    make(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'RebuiltPixies'/'WLG_Pixies_04.glb')
