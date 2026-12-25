from pathlib import Path
import math, json,base64,gzip,struct
from collections import defaultdict
here=Path(__file__).resolve().parent
root=here.parents[1]
data=root/'Data'
world=json.loads((data/'placements.json').read_text(encoding='utf-8'))
objects=world['objects']+sum([json.loads((data/(x+'.json')).read_text(encoding='utf-8'))['objects'] for x in ('details','festive')],[])
models=defaultdict(list)
for row in objects:
    models[row['mesh']].append(row)
blob=bytearray()
meshes=[]
lights=[]
glows=[]
def add(buf):
    blob.extend(b'\0'*(-len(blob)%4))
    off=len(blob);blob.extend(buf);return off
def glb(key):
    raw=(data/'Meshes'/(key+'.glb')).read_bytes()
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    def values(i,fmt):
        a=doc['accessors'][i]; v=doc['bufferViews'][a['bufferView']]
        k=size+28+v.get('byteOffset',0)+a.get('byteOffset',0)
        return list(struct.iter_unpack(fmt,raw[k:k+a['count']*struct.calcsize(fmt)]))
    lookup={}; pos=[]; indices=[]; spans=[]
    for prim in doc['meshes'][0]['primitives']:
        mat=doc['materials'][prim['material']]
        rgb=[round(x**(1/2.2)*255) for x in mat['pbrMetallicRoughness']['baseColorFactor'][:3]]
        name=mat['name']
        typ=1 if name=='Lamp' else 2 if name=='Ice' else 3 if name in ['Powder','Rime','PackedSnow','FreshSnow'] else 4 if name in ['Gilt','Cranberry','Ribbon'] else 5 if name in ('PineNeedles','SilverFir') else 0
        points=values(prim['attributes']['POSITION'],'<fff')
        ii=[k for k, in values(prim['indices'],'<I')]
        links=defaultdict(set)
        for k in ii:
            x,z,y=points[k]
            item=(x,y,z,*rgb,typ)
            if item not in lookup:
                lookup[item]=len(pos);pos.append(item)
            indices.append(lookup[item])
        if typ==1:
            for t in range(0,len(ii),3):
                pts=[points[n] for n in ii[t:t+3]]
                for p in pts:links[p].update(pts)
            while links:
                start=next(iter(links));queue=[start];vertices=[]
                while queue:
                    v=queue.pop()
                    if v not in links:continue
                    vertices.append(v);queue.extend(links.pop(v))
                lo,hi=[[op(seq) for seq in zip(*vertices)] for op in (min,max)]
                x,z,y=[(l+h)*.5 for l,h in zip(lo,hi)]
                scale=max(h-l for l,h in zip(lo,hi))
                spans.append((x,y,z,scale))
    lo,hi=[[op(seq) for seq in list(zip(*pos))[:3]] for op in (min,max)]
    delta=[(h-l) or 1 for l,h in zip(lo,hi)]
    assert len(pos)<65536
    packed=bytearray()
    for x,y,z,*col in pos:
        packed.extend(struct.pack('<HHHBBBB',*(round((k-l)/dl*65535) for k,l,dl in zip((x,y,z),lo,delta)),*col))
    iv=add(packed)
    ie=add(struct.pack('<%dH'%len(indices),*indices))
    ins=bytearray()
    for row in models[key]:
        px,py,pz=row['p']; a=math.radians(row['yaw']); c,s=math.cos(a),math.sin(a)
        ins.extend(struct.pack('<8f',px,py,pz,c,s,*row['s']))
        for x,y,z,r in spans:
            if key=='Mill' and x>7.33 and abs(y)<.1:continue
            u,v=px+x*c-y*s,py+x*s+y*c
            glows.append([round(u,3),round(v,3),round(pz+z,3),round(r,3)])
            if key=='Marker':
                lights.append([u,v,pz+z,1])
            elif key in ('Cabin','Mill'):
                dx,dy=(x/math.hypot(x,y),y/math.hypot(x,y))
                lights.append([u+(c*dx-s*dy)*.64,v+(s*dx+c*dy)*.64,pz+z,1.3])
        if key=='F_NewYearTree': lights.append([px+.44,py+.15,pz+1.6,.9])
    ip=add(ins)
    meshes.append(dict(k=key,l=lo,d=delta,v=iv,n=len(pos),e=ie,t=len(indices),i=ip,m=len(models[key])))
    return len(indices)//3*len(models[key])
count=sum(glb(k) for k in models)
meta={"meshes":meshes,"light":lights,"glow":glows,"start":world['start'],"views":world['views']}
code=(here/'template.html').read_text(encoding='utf-8').replace('__META__',json.dumps(meta,separators=(',',':'))).replace('__DATA__',base64.b64encode(gzip.compress(blob,compresslevel=7,mtime=0)).decode())
out=root/'WLG-Winter-Walk.html'
out.write_text(code, encoding='utf-8')
print(len(objects),len(meshes),len(lights),len(glows),count,len(blob),len(code))
