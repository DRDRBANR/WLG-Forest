"""Structural and layout tests for the generated GLBs. This is not an engine test."""
import sys, math as m, json, struct
from pathlib import Path
from generate import ROOT, OUT, GO, BACK, dist, ground, shore
from collections import Counter

def read(path):
    raw=path.read_bytes()
    sig,v,size,js,typ=struct.unpack_from('<4sIII4s',raw)
    assert (sig,v,size,typ)==(b'glTF',2,len(raw),b'JSON')
    model=json.loads(raw[20:20+js])
    n,kind=struct.unpack_from('<I4s',raw,20+js)
    blob=raw[28+js:]
    assert kind==b'BIN\x00' and len(blob)==n==model['buffers'][0]['byteLength']
    for w in model['bufferViews']:
        assert 0<=w['byteOffset']<=n-w['byteLength'] and w['byteOffset']%4==0
    def get(a):
        v=model['accessors'][a]
        w=model['bufferViews'][v['bufferView']]
        fmt={(5126,'VEC3'):'<3f',(5125,'SCALAR'):'<I'}[v['componentType'],v['type']]
        assert v['count']*struct.calcsize(fmt)==w['byteLength']
        return memoryview(blob)[w['byteOffset']:w['byteOffset']+w['byteLength']]
    meshes={}
    for mesh in model['meshes']:
        items=[]
        for p in mesh['primitives']:
            a=p['attributes']
            pos=get(a['POSITION']);nor=get(a['NORMAL']);idx=get(p['indices'])
            mn=[m.inf]*3;mx=[-m.inf]*3
            assert len(pos)==len(nor)==len(idx)*3 and len(idx)%12==0
            assert all(i==j for i,(j,) in enumerate(struct.iter_unpack('<I',idx)))
            for pt,no in zip(struct.iter_unpack('<3f',pos),struct.iter_unpack('<3f',nor)):
                assert abs(m.hypot(*no)-1)<1e-5
                for j,q in enumerate(pt):
                    assert m.isfinite(q)
                    mn[j]=min(mn[j],q);mx[j]=max(mx[j],q)
            acc=model['accessors'][a['POSITION']]
            assert mn==acc['min'] and mx==acc['max']
            items.append((model['materials'][p['material']]['name'],bytes(pos),bytes(nor)))
        meshes[mesh['name']]=items
    return model,meshes

def main():
    data=json.loads((OUT/'placements.json').read_text())
    model,meshes=read(ROOT/'Forest.glb')
    assert len(model['nodes'])==len(data['objects'])==len(model['scenes'][0]['nodes'])
    for k,item in meshes.items():
        doc,one=read(OUT/'Meshes'/(k+'.glb'))
        assert one=={k:item} and len(doc['nodes'])==1
    counts=Counter(o['mesh'] for o in data['objects'])
    for o,node in zip(data['objects'],model['nodes']):
        assert o['mesh']==model['meshes'][node['mesh']]['name']
        x,y,z=o['p'];assert node['translation']==[x,z,y] and abs(ground(x,y)-z)<.002
        assert node['scale']==[o['s'][i] for i in [0,2,1]] and min(node['scale'])>0
        assert abs(sum(j*j for j in node['rotation'])-1)<1e-8
        if o['mesh'].startswith(('Pine','Fir')):
            assert dist(x,y)>4.19 and shore(x,y)>1.069
        if o['mesh']=='Marker':assert dist(x,y)>2.77
    assert GO[-1]==BACK[0] and BACK[-1]==GO[0]
    slopes=[]
    for route in [GO,BACK]:
        p=[(u+(x-u)*i/16,v+(y-v)*i/16) for (u,v),(x,y) in zip(route,route[1:]) for i in range(16)]+[route[-1]]
        assert min(shore(*a) for a in p)>1.03
        slopes.append(max(100*abs(ground(*a)-ground(*b))/m.dist(a,b) for a,b in zip(p,p[1:])))
    print('OK: GLB buffers and placements, %d mesh assets, %d objects, %d trees.'%(len(meshes),len(model['nodes']),sum(n for k,n in counts.items() if k.startswith(('Pine','Fir')))))
    print('Paths in metres:',data['legs_m'],'Max sampled grade (%):',[round(g,2) for g in slopes])
    print('Triangles before culling:',sum(counts[k]*sum(len(p)//36 for _,p,_ in parts) for k,parts in meshes.items()))
if __name__=='__main__':main()
