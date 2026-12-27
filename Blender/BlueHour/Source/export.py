"""Portable exporter. Rebuilds into a new directory. No Blender/Unreal dependency."""
from base import *
import importlib,sys
def sw(a):return A(a)[...,[0,2,1]]*[1,1,-1]
def td(k):return sw(P[k]-P.get(parent[k],np.zeros(3)))
def fix(mesh):
 for gs in mesh.values():
  for col,a in gs.items():
   e,d=(a[:,1:,:]-a[:,:1,:]).transpose(1,0,2)
   face=np.cross(e[:,:3],d[:,:3])
   bad=np.linalg.norm(a[:,:,3:6],axis=2)<.5
   if bad.any():a[:,:,3:6][bad]=np.repeat(unit(face)[:,None],3,1)[bad]
   f=np.einsum('ij,ikj->ik',face,a[:,:,3:6])<0
   if f.any():a[:,:,3:6][f]=np.repeat(unit(face)[:,None],3,1)[f]
   mask=abs(e[:,6]*d[:,7]-e[:,7]*d[:,6])<1.01e-11
   if mask.any():a[mask,:,6:]=[[0,0],[1,0],[0,1]]
def primitive(raw,org):
 a=raw[:,:,0:3].reshape(-1,3)
 p=sw(a-org);n=sw(raw[:,:,3:6].reshape(-1,3));uv=raw[:,:,6:].reshape(-1,2)
 e1,e2=(raw[:,1:,:]-raw[:,:1,:]).transpose(1,0,2)
 du=e1[:,6:];dv=e2[:,6:]
 det=(du[:,0]*dv[:,1]-dv[:,0]*du[:,1])[:,None]
 assert abs(det).min()>1e-11
 tan=sw((e1[:,:3]*dv[:,1:]-e2[:,:3]*du[:,1:])/det).repeat(3,0)
 bit=sw((e2[:,:3]*du[:,0:1]-e1[:,:3]*dv[:,0:1])/det).repeat(3,0)
 tan-=n*(n*tan).sum(1,keepdims=True)
 bad=np.linalg.norm(tan,axis=1)<1e-8
 if bad.any():tan[bad]=np.cross(n[bad],np.eye(3)[np.argmin(abs(n[bad]),axis=1)])
 tangent=unit(tan)
 sign=np.where((np.cross(n,tangent)*bit).sum(1,keepdims=True)<0,-1.,1.)
 # UV1 U is deposition, V is proximity to the runners (both in the rest pose)
 masks=np.c_[np.clip((n[:,1]-.12)/.88,0,1),np.clip((.38-a[:,2])/.32,0,1)]
 # Accumulate tangents across coincident vertices with identical UV, normals and handedness.
 unique,ids=np.unique(np.round(np.hstack((p,n,uv,masks,sign)),7),axis=0,return_inverse=True)
 ids=ids.flatten()
 h=np.zeros((len(unique),3));np.add.at(h,ids,tangent)
 short=np.linalg.norm(h,axis=1)<1e-5
 h[short]=np.cross(unique[short,3:6],np.eye(3)[np.argmin(abs(unique[short,3:6]),axis=1)])
 split=np.where((unit(h)[ids]*tangent).sum(1)<.01)[0]
 if len(split):
  unique=np.vstack([unique,unique[ids[split]]])
  ids[split]=np.arange(len(h),len(h)+len(split))
  h=np.vstack([h,tangent[split]])
 val=dict(POSITION=unique[:,:3],NORMAL=unique[:,3:6],TEXCOORD_0=unique[:,6:8],TEXCOORD_1=unique[:,8:10],TANGENT=np.c_[unit(h),unique[:,10]])
 return val,ids
class Writer:
 def __init__(self):
  self.doc={'asset':{'version':'2.0','generator':'WLG Blue Hour / 01'},'scene':0,'scenes':[{'nodes':[]}],'nodes':[],'meshes':[],'materials':[],'bufferViews':[],'accessors':[]}
  self.data=bytearray();self.ma={};self.maps={}
 def view(self,raw,target=None):
  views=self.doc['bufferViews']
  views.append(dict(buffer=0,byteOffset=len(self.data),byteLength=len(raw)))
  if target:views[-1]['target']=target
  self.data+=raw;self.data+=bytes(-len(self.data)%4);return len(views)-1
 def acc(self,arr,dtype='<f4',target=None,bounds=False):
  ar=np.ascontiguousarray(arr,dtype=dtype)
  assert np.isfinite(ar).all()
  typ={1:'SCALAR',2:'VEC2',3:'VEC3',4:'VEC4',16:'MAT4'}[1 if ar.ndim==1 else ar.shape[1]]
  a=dict(bufferView=self.view(ar.tobytes(),target),componentType={'<u2':5123,'<u4':5125,'<f4':5126}[dtype],type=typ,count=len(ar))
  if bounds:
   a['min']=ar.reshape(len(ar),-1).min(0).tolist();a['max']=ar.reshape(len(ar),-1).max(0).tolist()
  out=self.doc['accessors'];out.append(a);return len(out)-1
 def material(self,name):
  if name in self.ma:return self.ma[name]
  c,m,r,im,e=mats[name]
  props=dict(baseColorFactor=[*c.tolist(),1],roughnessFactor=r,metallicFactor=m)
  def tex(path, suffix):
   if path not in self.maps:
    images=self.doc.setdefault('images',[]);texs=self.doc.setdefault('textures',[])
    i=len(images)
    images.append(dict(name='T_BH_'+name+'_'+suffix,bufferView=self.view((TEX/path).read_bytes()),mimeType='image/jpeg' if path.lower().endswith(('.jpg','.jpeg')) else 'image/png'))
    texs.append(dict(source=i));self.maps[path]=i
   return {'index':self.maps[path]}
  if im:props['baseColorTexture']=tex(im,'BC')
  vals=dict(name='M_'+name,pbrMetallicRoughness=props)
  def extend(ext,**values):
   if ext not in self.doc.setdefault('extensionsUsed',[]):self.doc['extensionsUsed'].append(ext)
   vals.setdefault('extensions',{})[ext]=values
  if name in NORMALS:
   path,strength=NORMALS[name]
   vals['normalTexture']=dict(**tex(path,'N'),scale=strength)
  if name in ORM:
   props['metallicRoughnessTexture']=tex(ORM[name],'ORM')
   vals['occlusionTexture']=tex(ORM[name],'ORM')
  if name in SHEEN:
   col,rough=SHEEN[name]
   extend('KHR_materials_sheen',sheenColorFactor=list(col),sheenRoughnessFactor=rough)
  if name in GLASS:
   transmission,ior=GLASS[name]
   extend('KHR_materials_transmission',transmissionFactor=transmission)
   extend('KHR_materials_ior',ior=ior)
   vals['extras']={'fallbackOpacity':ALPHAS.get(name,.14)}
  elif name in ALPHAS:
   vals['alphaMode']='BLEND';props['baseColorFactor'][3]=ALPHAS[name]
  if name in DOUBLE:vals['doubleSided']=True
  if sum(e):
   if im and name.startswith('Wisp_'):
    vals['emissiveTexture']=tex(im,'BC')
   power=max(1.,max(e))
   vals['emissiveFactor']=[x/power for x in e]
   if power>1:
    ext='KHR_materials_emissive_strength'
    if ext not in self.doc.setdefault('extensionsUsed',[]):self.doc['extensionsUsed'].append(ext)
    extend(ext,emissiveStrength=power)
  self.ma[name]=len(self.doc['materials']);self.doc['materials'].append(vals)
  return self.ma[name]
 def mesh(self,name,groups):
  prims=[]
  for mat,pack in groups.items():
   off=0;inds=[];chunks=[]
   for val,ids in pack:
    inds.append(ids+off);chunks.append(val);off+=len(val['POSITION'])
   attrs={k:self.acc(np.vstack([v[k] for v in chunks]),'<u2' if k=='JOINTS_0' else '<f4',34962,k=='POSITION') for k in chunks[0]}
   prims.append(dict(attributes=attrs,indices=self.acc(np.concatenate(inds),'<u2' if off<65535 else '<u4',34963),material=self.material(mat),mode=4))
  out=self.doc['meshes'];out.append(dict(name=name,primitives=prims));return len(out)-1
 def anim(self,index,clips):
  anim=self.doc.setdefault('animations',[])
  for name,channels in clips.items():
   sam=[];ch=[]
   for (k,path),arr in channels.items():
    ts,v=zip(*arr)
    ch.append(dict(sampler=len(sam),target=dict(node=index[k],path=path)))
    sam.append(dict(input=self.acc(ts,bounds=True),output=self.acc(v),interpolation='LINEAR'))
   anim.append(dict(name=name,channels=ch,samplers=sam))
 def save(self,p):
  self.doc['buffers']=[dict(byteLength=len(self.data))]
  j=json.dumps(self.doc,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
  j+=b' '*(-len(j)%4)
  p.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(j)+len(self.data),len(j),0x4e4f534a)+j+struct.pack('<II',len(self.data),0x004e4942)+self.data)
def export(name,mode='Assembly',parts=None,animated=False,anchors=False):
 if parts is None:parts=list(M)
 w=Writer();d=w.doc;nodes=d['nodes'];roots=d['scenes'][0]['nodes'];groups={}
 idx={k:i for i,k in enumerate(parts)}
 for k in parts:
  if mode in ('Assembly','Skin'):
   n=dict(name=k,translation=td(k).tolist());nodes.append(n)
   if parent[k] is None:roots.append(idx[k])
   else:nodes[idx[parent[k]]].setdefault('children',[]).append(idx[k])
  for m,g in M[k].items():
   origin=P[k] if mode in ('Assembly','Single') else np.zeros(3)
   at,ii=primitive(g,origin)
   if mode=='Skin':
    ln=len(at['POSITION']);at['JOINTS_0']=np.tile([idx[k],0,0,0],(ln,1));at['WEIGHTS_0']=np.tile([1,0,0,0],(ln,1))
   groups.setdefault(m,[]).append((at,ii))
  if mode=='Assembly':
   n['mesh']=w.mesh(k,groups);groups={}
 if mode!='Assembly':
  n=dict(name=name.stem,mesh=w.mesh(name.stem,groups))
  if mode=='Skin':
   mm=np.tile(np.eye(4),(len(parts),1,1))
   for j,k in enumerate(parts):mm[j,3,:3]=-sw(P[k])
   d['skins']=[dict(name='Rig_'+name.stem,skeleton=0,joints=list(range(len(parts))),inverseBindMatrices=w.acc(mm.reshape(-1,16)))]
   n['skin']=0
  roots.append(len(nodes));nodes.append(n)
 if anchors:
  for s,(v,k) in sockets.items():
   if k in idx:
    nodes[idx[k]].setdefault('children',[]).append(len(nodes))
    nodes.append(dict(name=s,translation=sw(v-P[k]).tolist()))
 if animated:w.anim(idx,{'A_'+name.stem:CLIPS})
 w.save(name)
def cm(p):return (A(p)*[100,-100,100]).round(5).tolist()
SRC=Path(__file__).parent.resolve()
def plan():
 return [x.split('\t') for x in (SRC/'plan.tsv').read_text(encoding='utf-8').splitlines() if x.strip()]
def gen(i):
 clear()
 for module in ('hearth','outdoors','animals','props'):
  m=importlib.import_module(module)
  if hasattr(m,i):getattr(m,i)();break
 else:raise KeyError(i)
 finish();fix(M)
 assert all(p is None or list(M).index(p)<list(M).index(k) for k,p in parent.items())
 assert all(k in M for v,k in sockets.values())
 assert all(k in M for k,c in CLIPS)
def save(row,folder):
 g,i,title,use=row
 gen(i)
 path=Path(g)/(i+'.glb')
 (folder/g).mkdir(parents=True,exist_ok=True)
 export(folder/path,animated=bool(CLIPS),anchors=True)
 sk=None
 if CLIPS:
  (folder/'Skeletal').mkdir(exist_ok=True,parents=True)
  sk='Skeletal/SK_'+i+'.glb'
  export(folder/sk,mode='Skin',animated=True)
 pts=np.vstack([a.reshape(-1,8)[:,:3] for gs in M.values() for a in gs.values()])
 matsUsed=sorted(set(col for gs in M.values() for col in gs))
 return dict(id=i,title=title,group=g,use=use,path=path.as_posix(),sk=sk,triangles=tris(M),size_cm=np.round(np.ptp(pts,axis=0)*100,3).tolist(),duration=max((round(float(q[-1][0]),4) for q in CLIPS.values()),default=0),slots=['M_'+k for k in matsUsed],nodes=[dict(id=k,parent=parent[k],xyz_cm=cm(P[k]-P.get(parent[k],0))) for k in M],sockets=[dict(id=k,parent=v,xyz_cm=cm(p-P[v])) for k,(p,v) in sockets.items()])
if __name__=='__main__':
 root=Path(sys.argv[1]) if len(sys.argv)>1 else SRC.parent/'Rebuilt'
 root.mkdir(exist_ok=False,parents=True)
 items=[save(row,root) for row in plan()]
 (root/'Manifest.json').write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding='utf-8')
