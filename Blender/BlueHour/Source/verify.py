import json,pathlib,struct,collections
import numpy as np
def check(f):
 g=f.read_bytes();assert struct.unpack_from('<4sII',g)==(b'glTF',2,len(g))
 j=struct.unpack_from('<I',g,12)[0];doc=json.loads(g[20:20+j]);bin=g[28+j:]
 def ac(i):
  a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']];o=v['byteOffset']+a.get('byteOffset',0)
  t=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
  w={'VEC3':3,'VEC4':4,'VEC2':2,'SCALAR':1,'MAT4':16}[a['type']]
  data=np.ndarray((a['count'],w),dtype=t,buffer=bin,offset=o,strides=(v.get('byteStride',w*t.itemsize),t.itemsize))
  assert np.isfinite(data).all()
  return data
 nodes=doc['nodes'];world={}
 def visit(ix,par):
  assert ix not in world
  n=nodes[ix]
  M=np.eye(4);M[:3,3]=n.get('translation',(0,0,0));assert 'rotation' not in n and 'scale' not in n
  world[ix]=par@M
  for c in n.get('children',[]):visit(c,world[ix])
 for root in doc['scenes'][doc.get('scene',0)]['nodes']:visit(root,np.eye(4))
 assert len(world)==len(nodes)
 for a in doc.get('animations',[]):
  targets=set()
  for c in a['channels']:
   n=c['target']['node'];p=c['target']['path'];assert n in world and (n,p) not in targets;targets.add((n,p))
   s=a['samplers'][c['sampler']];t=ac(s['input']).ravel();o=ac(s['output'])
   assert (np.diff(t)>0).all() and t[0]>=0 and len(o)==len(t)
   if p=='rotation':assert np.max(abs(np.linalg.norm(o,axis=1)-1))<.0001
 for s in doc.get('skins',[]):
  ib=ac(s['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
  assert len(s['joints'])==len(ib)
  print('ib error',max(abs(world[ix]@b-np.eye(4)).max() for ix,b in zip(s['joints'],ib)))
 stats=collections.Counter();used=set()
 for m in doc['meshes']:
  for p in m['primitives']:
   a={k:ac(v) for k,v in p['attributes'].items()}
   x=a['POSITION'];n=a['NORMAL'];t=a['TANGENT'];u=a['TEXCOORD_0'];v=a['TEXCOORD_1'];i=ac(p['indices']).reshape(-1,3)
   assert max(i.ravel())<len(x) and all(len(q)==len(x) for q in a.values())
   stats['tris']+=len(i)
   if 'JOINTS_0' in a:
    w=a['WEIGHTS_0'];q=a['JOINTS_0']; assert (q<len(s['joints'])).all() and np.max(np.abs(w.sum(1)-1))<.0001;used.update(q[w>0].tolist())
   def acc(k,d):stats[k]+=int(np.sum(d))
   acc('bad norm',abs(np.linalg.norm(n,axis=1)-1)>.0001)
   acc('bad tan',abs(np.linalg.norm(t[:,:3],axis=1)-1)>.0001)
   acc('bad hand',abs(t[:,3])!=1);acc('not ortho',abs((n*t[:,:3]).sum(1))>.0001)
   e=x[i[:,1]]-x[i[:,0]];h=x[i[:,2]]-x[i[:,0]];cross=np.cross(e,h)
   acc('zero geo',np.linalg.norm(cross,axis=1)<1e-12)
   for z,c in enumerate([u,v]):
    acc(f'UV{z}oor',(c<0)|(c>1))
    b=c[i[:,1]]-c[i[:,0]];d=c[i[:,2]]-c[i[:,0]];det=b[:,0]*d[:,1]-b[:,1]*d[:,0]
    acc(f'UV{z}zero',abs(det)<1e-12)
    if not z:
     tt=(d[:,1,None]*e-b[:,1,None]*h)*np.sign(det)[:,None]
     acc('reverse tan',np.sum(tt[:,None,:]*t[i,:3],axis=2)<-1e-9)
     acc('reverse hand',(np.sum(cross[:,None,:]*n[i],axis=2)*det[:,None]*t[i,3])<-1e-15)
 print(f.name,len(world),len(used),dict(+stats))
if __name__=='__main__':
 import sys
 for p in sorted(pathlib.Path(sys.argv[1]).rglob('*.glb')):
  check(p)
