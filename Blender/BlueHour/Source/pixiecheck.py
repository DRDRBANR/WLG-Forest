"""Audit the rigid skinned and node-based GLB for each WLG light.
Usage: python3 -B pixiecheck.py [path_to_BlueHour]. No generated source or manifest required.
"""
import json, math, struct, sys
from pathlib import Path

import numpy as np

IDS = ('Ember1001','EmberGold','EmberViolet','BotRed')
TOL = 3e-7  # metres. Position data quantised independently at 1e-7 metre intervals.


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sample(keys, t, quat):
    times, values = keys
    j = np.searchsorted(times, t, side='right')
    if j == 0 or j == len(times):
        return values[j-1 if j else 0]
    a, b = values[j-1], values[j]
    k = (t-times[j-1]) / (times[j]-times[j-1])
    if quat:
        c = a @ b
        if c < 0:
            b, c = -b, -c
        if c < .999999:
            w = math.acos(c)
            return (a*math.sin((1.-k)*w) + b*math.sin(k*w))/math.sin(w)
    return a*(1.-k) + b*k


def transform(tr, q, scale):
    x, y, z, w = q / np.linalg.norm(q)
    skew = np.array([[0,-z,y],[z,0,-x],[-y,x,0.]])
    m = np.eye(4)
    m[:3,:3] = (np.eye(3) + 2*w*skew + 2*skew@skew)*scale
    m[:3,3] = tr
    return m


class Asset:
    def __init__(self, path, skin):
        raw = path.read_bytes()
        require(struct.unpack_from('<4sII',raw)==(b'glTF',2,len(raw)), 'GLB header')
        end = 20 + struct.unpack_from('<I',raw,12)[0]
        d = json.loads(raw[20:end])
        json.dumps(d, allow_nan=False)
        self.nodes = d['nodes']
        self.roots = d['scenes'][d['scene']]['nodes']
        self.materials = {m['name']:m for m in d['materials']}
        arrays = []
        for a in d['accessors']:
            v = d['bufferViews'][a['bufferView']]
            offset = end+8+v.get('byteOffset',0)+a.get('byteOffset',0)
            dtype = np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
            n = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
            arr = np.ndarray((a['count'],n),dtype=dtype,buffer=raw,offset=offset,
                             strides=(v.get('byteStride',dtype.itemsize*n),dtype.itemsize))
            require(np.isfinite(arr).all(), f'nonfinite accessor {len(arrays)}')
            arrays.append(arr.astype(float) if dtype.kind=='f' else arr)
        self.clips = {}
        for clip in d['animations']:
            name = clip['name'].replace('A_SK_', 'A_', 1)
            require(name not in self.clips, 'duplicate clip')
            self.clips[name] = channels = {}
            for c in clip['channels']:
                i, prop = c['target']['node'], c['target']['path']
                key = (self.nodes[i]['name'], prop)
                s = clip['samplers'][c['sampler']]
                ts, vals = arrays[s['input']].ravel(), arrays[s['output']]
                require(s.get('interpolation','LINEAR')=='LINEAR', f'{key} interpolation')
                require(key not in channels and len(ts)==len(vals) and ts[0]>=0 and
                        np.all(np.diff(ts)>0), f'{key} time stamps')
                if prop=='rotation':
                    require(np.max(abs(np.linalg.norm(vals,axis=1)-1))<1e-5, f'{key} quaternion')
                channels[key] = ts, vals
        require(self.clips and all(self.clips.values()), 'missing animation')
        self.bind, self.geom = {}, {}
        if skin:
            rig, = d['skins']
            joints = np.array(rig['joints'])
            inv = arrays[rig['inverseBindMatrices']].reshape(-1,4,4).transpose(0,2,1)
            self.bind = dict(zip(joints, inv, strict=True))
            rest = self.world({},0)
            for j,ib in self.bind.items():
                require(abs(rest[j]@ib-np.eye(4)).max()<TOL, f'bad bind {j}')
        for i,node in enumerate(self.nodes):
            if 'mesh' not in node or node['name'].startswith('FX_'):
                continue
            require((node.get('skin')==0)==skin, 'missing or extra skin')
            for pr in d['meshes'][node['mesh']]['primitives']:
                attrs = {k:arrays[v] for k,v in pr['attributes'].items()}
                idx = arrays[pr['indices']].reshape(-1,3)
                require(pr.get('mode',4)==4 and idx.max()<len(attrs['POSITION']), 'indices')
                material = d['materials'][pr['material']]['name']
                if skin:
                    weights = attrs['WEIGHTS_0']
                    require(np.all(weights==[1,0,0,0]), 'expected rigid skin')
                    by_triangle = joints[attrs['JOINTS_0'][idx,0]]
                    require(np.all(by_triangle==by_triangle[:,:1]), 'mixed triangle')
                    parts = by_triangle[:,0]
                else:
                    parts = np.full(len(idx),i)
                for j in np.unique(parts):
                    tag = self.nodes[j]['name'],material
                    require(tag not in self.geom, f'duplicate primitive {tag}')
                    tri = idx[parts==j].ravel()
                    self.geom[tag] = (j,attrs['POSITION'][tri],
                                      np.hstack([attrs[k][tri] for k in ('NORMAL','TEXCOORD_0','TEXCOORD_1')]))
        self.order = sorted(self.geom)
        require(self.order, 'empty model')

    def world(self, channels, t):
        world = {}
        def visit(i, parent):
            require(i not in world, 'repeated node')
            node = self.nodes[i]
            def attr(key, default):
                channel = channels.get((node['name'], key))
                return sample(channel,t,key=='rotation') if channel else np.asarray(node.get(key,default))
            world[i] = parent @ transform(attr('translation',[0,0,0]),attr('rotation',[0,0,0,1]),attr('scale',[1,1,1]))
            for child in node.get('children',[]):
                visit(child,world[i])
        for i in self.roots:
            visit(i,np.eye(4))
        require(len(world)==len(self.nodes), 'unreachable nodes')
        return world

    def frame(self, channels, t):
        world = self.world(channels,t)
        xyz = []
        for key in self.order:
            j,p,_ = self.geom[key]
            m = world[j]@self.bind[j] if self.bind else world[j]
            # Avoid spurious BLAS overflow warnings for thin arrays on Apple Silicon.
            transformed = np.einsum('ij,kj->ik', p, m[:3,:3]) + m[:3,3]
            require(np.isfinite(transformed).all(), f'{key}: non-finite world positions')
            xyz.append(transformed)
        return np.vstack(xyz)


def audit(folder, name):
    def locate(filename):
        candidates = list(folder.rglob(filename+'.glb'))
        require(len(candidates)==1, f'{filename}: {len(candidates)} matches')
        return candidates[0]
    a,b = Asset(locate(name),False),Asset(locate('SK_'+name),True)
    require(a.order==b.order and a.materials==b.materials, 'mismatched parts/materials')
    for tag in a.order:
        require(np.array_equal(a.geom[tag][2],b.geom[tag][2]), f'normal/UV mismatch {tag}')
    require(a.clips.keys()==b.clips.keys(), 'clip names')
    error = 0
    def check_frame(ka,kb,t):
        nonlocal error
        v,w = a.frame(ka,t),b.frame(kb,t)
        require(v.shape==w.shape, 'triangle count')
        delta = np.linalg.norm(v-w,axis=1).max()
        require(delta<TOL, f'geometry mismatch {delta*1000:g} mm at {t:g}s')
        error = max(error,delta)
        return v
    rest = check_frame({},{},0.)
    for clip,ka in a.clips.items():
        kb = b.clips[clip]
        require(ka.keys()==kb.keys(), 'channel targets')
        times = set()
        for key,(ts,values) in ka.items():
            other,vals = kb[key]
            require(np.array_equal(ts,other) and np.array_equal(values,vals), f'key mismatch {key}')
            times.update(ts)
            closed = abs(values[-1]-values[0]).max()
            if key[1]=='rotation':
                closed = min(closed,abs(values[-1]+values[0]).max())
            require(closed<TOL, f'open loop {key}, delta={closed:g}')
        period = max(times)
        phases = set(np.linspace(0.,period,33))
        require(len(phases)==33, 'empty time span')
        bounds = []
        for t in sorted(times|phases):
            v = check_frame(ka,kb,t)
            if t in phases:
                bounds.append(np.stack([v.min(0),v.max(0)]))
            if t==0:
                start = v
            if t==period:
                require(abs(v-start).max()<TOL, 'open cycle')
        # glTF Y-up -> game forward/right/up in millimetres.
        lo,hi = np.min(bounds,0)[0],np.max(bounds,0)[1]
        fmt = lambda x: ','.join(f'{v*1000:.2f}' for v in x[[0,2,1]])
        print(f'{clip}: {len(rest)//3} tri, {len(ka)} channels, {sum(len(v[0]) for v in ka.values())} keys, '
              f'{period:.3f}s loop, 33-phase AABB mm [{fmt(lo)}]..[{fmt(hi)}], max |Δ| {error*1e6:.3f} μm')


if __name__=='__main__':
    folder = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
    failed = 0
    for name in IDS:
        try:
            audit(folder,name)
        except Exception as exc:
            print(f'{name}: FAIL {type(exc).__name__}: {exc}',file=sys.stderr)
            failed += 1
    sys.exit(int(failed>0))
