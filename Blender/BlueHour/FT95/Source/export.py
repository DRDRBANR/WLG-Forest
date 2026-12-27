from mesh import *
import base64,os,shutil
source=Path(__file__).resolve().parent
tex=source.parent.parent/'Source'/'Textures'
root=source.parent/'RebuiltFT95'
root.mkdir(exist_ok=False)
pkg=root/'FT95_Kit'
for name in ['Actors','Pieces','Textures','Blender','Unreal']:(pkg/name).mkdir(exist_ok=True,parents=True)
def sw(a):return A(a)[...,[0,2,1]]*[1,1,-1]
def td(k):return sw(P[k]-P.get(parent[k],np.zeros(3)))
def quat(a,d):
 h=math.radians(d)*.5
 return np.r_[sw(a)*sin(h),cos(h)]
def demo():
 D={}
 def ang(k,a,keys):D[k,'rotation']=[(t,quat(a,d)) for t,d in keys]
 ang('Steer',Z,[(0,0),(.6,0),(1.2,-22),(1.47,-22),(2.2,22),(2.45,22),(3,0),(6,0)])
 ang('Headlight',Y,[(0,0),(.26,0),(.4,7),(.67,-2),(.94,0),(2.48,0),(2.8,6),(3.1,0),(6,0)])
 ang('Kick',Y,[(0,0),(.15,0),(.36,99),(.44,98),(.72,-4),(.85,0),(6,0)])
 ang('Brake',Y,[(0,0),(1.88,0),(2.11,-25),(2.46,-25),(2.74,0),(6,0)])
 ang('Needle',X,[(0,0),(.28,0),(.52,-88),(.7,-51),(1.05,-67),(1.44,-94),(1.82,-71),(2.25,0),(6,0)])
 ang('WindKey',Y,[(0,0),(.23,0)]+[(.23+i*.18,i*90) for i in range(1,13)]+[(6,1080)])
 ang('FT95',Z,[(0,0),(.51,0),(.86,15),(1.4,-12),(1.83,18),(2.44,0),(6,0)])
 D['FT95','translation']=[(t,td('FT95')+[0,y,0]) for t,y in [(0,0),(.35,0),(.51,.037),(.68,0),(.78,.013),(.91,0),(6,0)]]
 ang('Latch',X,[(0,0),(2.47,0),(2.7,40),(3,103),(3.1,101),(5.10,101),(5.39,55),(5.55,0),(5.62,6),(5.74,0),(6,0)])
 for j in range(4):
  k='Log_%02d'%(j+1);t=3.10+(.31*(3-j))
  D[k,'scale']=[(0,[.0001]*3),(t,[.0001]*3),(t+.19,[1]*3),(6,[1]*3)]
  D[k,'translation']=[(a,td(k)+sw([x,0,h])) for a,x,h in [(0,-.24,.49),(t,-.24,.49),(t+.185,-.11,.547),(t+.34,-.03,.473),(t+.47,0,.34),(t+.575,0,.202),(t+.67,0,0),(t+.737,0,.033),(t+.82,0,0),(t+.87,0,.008),(t+.936,0,0),(6,0,0)]]
  ang(k,X,[(0,-270),(t,-270),(t+.22,-180),(t+.43,-90),(t+.67,0),(6,0)])
 return D
def keysets():
 allk=demo();out={'A_FT95_Showcase':allk}
 for name,ids,begin,fin in [('Start',['Kick','Needle','WindKey','FT95','Headlight'],0,2.46),('Drive',['Steer','Brake','Headlight','Needle'],0,3.1),('Firewood',['Latch','Log_01','Log_02','Log_03','Log_04'],2.47,6)]:
  sub={}
  for (k,p),values in allk.items():
   if k not in ids:continue
   sel=[(t-begin,v) for t,v in values if begin<=t<=fin]
   if sel[0][0]>.0001:sel.insert(0,(0,values[0][1]))
   if sel[-1][0]<fin-begin-.0001:sel.append((fin-begin,values[-1][1]))
   sub[k,p]=sel
  out['A_FT95_'+name]=sub
 return out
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
  self.doc={'asset':{'version':'2.0','generator':'WLG • FT95 Snow Works / 01'},'scene':0,'scenes':[{'nodes':[]}],'nodes':[],'meshes':[],'materials':[],'bufferViews':[],'accessors':[]}
  self.data=bytearray();self.ma={}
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
  if im:
   images=self.doc.setdefault('images',[]);texs=self.doc.setdefault('textures',[])
   i=len(images);images.append(dict(name='T_FT95_'+name+'_BC',bufferView=self.view((tex/im).read_bytes()),mimeType='image/jpeg' if im.endswith('.jpg') else 'image/png'))
   texs.append(dict(source=i));props['baseColorTexture']={'index':i}
  vals=dict(name='M_'+name,pbrMetallicRoughness=props)
  if sum(e):vals['emissiveFactor']=list(e)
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
   d['skins']=[dict(name='Rig_FT95',skeleton=0,joints=list(range(len(parts))),inverseBindMatrices=w.acc(mm.reshape(-1,16)))]
   n['skin']=0
  roots.append(len(nodes));nodes.append(n)
 if anchors:
  for s,(v,k) in sockets.items():
   if k in idx:
    nodes[idx[k]].setdefault('children',[]).append(len(nodes))
    nodes.append(dict(name=s,translation=sw(v-P[k]).tolist()))
 if animated:w.anim(idx,keysets())
 w.save(name)
def cm(p):return (A(p)*[100,-100,100]).round(5).tolist()
def make():
 build()
 export(pkg/'Actors/FT95_Edit.glb',animated=True,anchors=True)
 export(pkg/'Actors/SK_FT95.glb',mode='Skin',animated=True)
 export(pkg/'Actors/SM_FT95_Empty.glb',mode='Static',parts=[k for k in M if not k.startswith('Log_')])
 export(pkg/'Actors/SM_FT95_Loaded.glb',mode='Static')
 for k in M:export(pkg/'Pieces'/('SM_'+k+'.glb'),mode='Single',parts=[k])
 data={'format':'WLG_FT95.1','units':'centimetres, relative to parent. X forward, Y right, Z up','parts':[dict(name=k,parent=parent[k],file='Pieces/SM_'+k+'.glb',location=cm(P[k]-P.get(parent[k],0)),triangles=tris([k]),slots=list('M_'+mat for mat in M[k])) for k in M],'anchors':[dict(name=s,parent=k,location=cm(v-P[k])) for s,(v,k) in sockets.items()],'clips':{}}
 for name,channels in keysets().items():
  data['clips'][name]=[]
  for (k,path),arr in channels.items():
   def toUE(v):
    x,y,z=v[:3]
    if path=='rotation':return [-x,-z,-y,v[3]]
    if path=='translation':return [x*100,z*100,y*100]
    return [x,z,y]
   data['clips'][name].append(dict(part=k,channel=path,keys=[[round(t,5),*np.round(toUE(v),7).tolist()] for t,v in arr]))
 (pkg/'FT95.json').write_text(json.dumps(data,indent=2,ensure_ascii=False))
 for f in tex.glob('*'):shutil.copyfile(f,pkg/'Textures'/f.name)
 build(True)
 # Small, empty scenery prop with four simple shared slots. No image dependencies.
 for k,gs in M.items():
  b={}
  for m,g in gs.items():
   m={rub:iron,steel:iron,gold:iron,leather:wood}.get(m,m)
   b.setdefault(m,[]).append(g)
  M[k]={m:np.concatenate(v) for m,v in b.items()}
 mats[wood]=(vec([.38,.157,.052]),0,.5,'',(0,0,0))
 export(pkg/'Actors/Sled.glb',mode='Static')
 glb=(pkg/'Actors/FT95_Edit.glb').read_bytes()
 page=(source/'viewer.tpl.html').read_text(encoding='utf-8').replace('__GLB_BASE64__',base64.b64encode(glb).decode())
 (root/'WLG_FT95.html').write_text(page,encoding='utf-8')
if __name__=='__main__':make()
