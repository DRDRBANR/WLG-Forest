from pathlib import Path
import math, struct,json
from math import cos,sin,pi,sqrt
import numpy as np
from PIL import Image
A=np.asarray
X,Y,Z=np.eye(3)
def vec(p):return np.array(p,dtype=float)
def unit(v):
 n=np.linalg.norm(v,axis=-1,keepdims=True)
 return v/np.maximum(n,1e-14)
def mat(name,c,m,r,image='',e=(0,0,0)):
 v=(vec(list(bytes.fromhex(c)))/255)
 v=np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
 mats[name]=(v,m,r,image,e)
 return name
mats={}
red=mat('Enamel','b72427',.38,.26)
wood=mat('Ash','ffffff',.0,.4,'Ash.jpg')
leather=mat('Saddle','ffffff',0,.52,'Saddle.jpg')
gold=mat('Brass','efb55c',.84,.26)
steel=mat('Nickel','b1bfd0',.86,.22)
iron=mat('Graphite','233443',.62,.35)
rub=mat('Grip','211d20',.08,.56)
light=mat('Amber','ffe79f',.03,.22,'',(1,.46,.115))
plate=mat('Badge','ffffff',.35,.27,'Tag.png')
bark=mat('Birch','ffffff',0,.81,'Bark.jpg')
end=mat('Cut','ffffff',0,.69,'End.jpg')
pink=mat('Rose','f47d92',.16,.33)
ivory=mat('Ivory','ffedd1',.04,.46)
teal=mat('Jade','1e9688',.15,.42)
M={};P={};parent={};sockets={};lod=0
def new(name,p=(0,0,0),part=None):
 global current
 current=name
 M[name]={};P[name]=vec(p);parent[name]=part
def resume(name):
 global current
 assert name in M
 current=name
def hook(name,p,part='Body'):sockets['FX_'+name]=(vec(p),part)
def emit(col,p,n,uv,ids):
 p=vec(p).reshape(-1,3);n=unit(vec(n).reshape(-1,3));uv=vec(uv).reshape(-1,2)
 ids=np.array(ids,dtype=int).reshape(-1,3)
 a,b,d=p[ids].transpose(1,0,2);cr=np.cross(b-a,d-a)
 ok=np.linalg.norm(cr,axis=1)>1.e-11
 rev=np.sum(cr*n[ids].sum(axis=1),axis=1)<0
 ids[rev]=ids[rev][:,[0,2,1]]
 ids=ids[ok]
 if len(ids):M[current].setdefault(col,[]).append(np.hstack([p,n,uv])[ids])
def grid(col,p,n,uv):
 sh=A(p).shape;r,s=sh[0],sh[1]
 b=(np.arange(r-1)[:,None]*s+np.arange(s-1)).reshape(-1,1)
 ids=(b+[0,s,s+1,0,s+1,1]).reshape(-1,3)
 emit(col,p,n,uv,ids)
def disk(col,C,ring,d):
 r=len(ring);a=np.arange(r)*2*pi/r
 pp=np.vstack((C,ring));n=np.tile(d,(r+1,1));uv=np.vstack(([.5,.5],np.stack((.5+.47*np.cos(a),.5+.47*np.sin(a)),1)))
 emit(col,pp,n,uv,[(0,j+1,(j+1)%r+1) for j in range(r)])
def ball(col,C,r,h=14,v=8):
 if lod:h,v=min(h,8),min(v,5)
 a,b=np.meshgrid(np.linspace(0,2*pi,h+1),np.linspace(-pi/2,pi/2,v+1))
 u=np.stack([np.cos(b)*np.cos(a),np.cos(b)*np.sin(a),np.sin(b)],-1)
 grid(col,vec(C)+u*r,u/r,np.stack([a/(2*pi),b/pi+.5],-1))
def spline(pts,n=3):
 p=vec([pts[0]]+list(pts)+[pts[-1]])
 t=np.arange(n)[:,None]/n
 return np.vstack([.5*((2*v)+(-u+w)*t+(2*u-5*v+4*w-z)*t*t+(-u+3*v-3*w+z)*t*t*t) for u,v,w,z in zip(p,p[1:],p[2:],p[3:])]+[p[-1]])
def tube(col,path,r,h=12,cap=True,basis=None):
 p=vec(path)
 if lod:h=min(h,7)
 D=unit(np.gradient(p,axis=0))
 if basis is None:basis=np.eye(3)[np.argmin(np.max(abs(D),0))]
 B=unit(np.cross(D,basis));U=unit(np.cross(B,D))
 a=np.linspace(0,2*pi,h+1)[None,:,None]
 rr=vec(r)
 if rr.ndim==0:rr=rr*np.ones(len(p))
 n=U[:,None]*np.cos(a)+B[:,None]*np.sin(a)
 L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=-1))]
 surf=p[:,None]+n*rr[:,None,None]
 slope=np.gradient(rr)/np.maximum(np.gradient(L),1e-7)
 n=unit(n-D[:,None]*slope[:,None,None])
 u,v=np.meshgrid(np.linspace(0,1,h+1),L/max(.08,rr.max()*pi*2))
 grid(col,surf,n,np.stack([u,v],-1))
 if cap:
  for i,s in [(0,-1),(-1,1)]:disk(col,p[i],surf[i,:-1],s*D[i])
def rod(col,a,b,r,h=12):tube(col,[a,b],r,h)
def axle(col,C,vecd,r,w,h=12):
 C=vec(C);d=unit(vec(vecd))*w/2;rod(col,C-d,C+d,r,h)
def ring(col,C,axis,r,wire,h=20,n=7,start=0,stop=2*pi):
 ax=unit(vec(axis));i=unit(np.cross(ax,np.eye(3)[np.argmin(abs(ax))]));j=np.cross(ax,i)
 t=np.linspace(start,stop,h+1)
 # periodic tangent at the seam via symmetric first and last chords
 tube(col,C+r*(np.cos(t[:,None])*i+np.sin(t[:,None])*j),wire,n,False,basis=ax)
def box(col,c,dim,b=0,axes=None,shift=0):
 c=vec(c);d=vec(dim)*.5
 if lod:b=0
 if b<=1e-6:b=0
 b=min(b,d.min()*.88);rim=d-b
 axes=np.eye(3) if axes is None else vec(axes)
 for i in range(3):
  j,k=[v for v in range(3) if v!=i]
  def steps(q):return [-d[q],-rim[q],rim[q],d[q]] if b else [-d[q],d[q]]
  u,v=np.meshgrid(steps(j),steps(k))
  for sg in (-1,1):
   p=np.zeros((*u.shape,3))
   p[:,:,i]=d[i]*sg;p[:,:,j]=u;p[:,:,k]=v
   if b:
    low=p.clip(-rim,rim);normal=unit(p-low);p=low+b*normal
   else:normal=p*0;normal[:,:,i]=sg
   q=p@axes+c
   uv=np.stack([u,v],-1)*[.64,1.3]+[.51,shift+.2]
   grid(col,q,normal@axes,uv)
def bar(col,a,b,w,h,r=0,B=Y):
 d=unit(vec(b)-a);v=unit(np.cross(d,B));u=unit(np.cross(v,d))
 box(col,(vec(a)+b)*.5,(np.linalg.norm(vec(b)-a),w,h),r,[d,u,v])
def tag(C,w,h,eu,ev):
 u=vec(eu);v=vec(ev)
 n=np.cross(u,v)
 pts=[C+u*i*w/2+v*j*h/2 for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 emit(plate,pts,np.tile(n,(4,1)),[[0,1],[1,1],[1,0],[0,0]],[[0,1,2],[0,2,3]])
from PIL import ImageDraw, ImageFont
from hashlib import sha256
import os
TEX=Path(__file__).resolve().parent/'Textures'
CLIPS={}; ALPHAS={}; DOUBLE=set()
def clear():
 M.clear();P.clear();parent.clear();sockets.clear();CLIPS.clear()
def finish():
 for k,gs in M.items():
  if not gs:raise ValueError('empty object '+k)
  for m in gs:
   assert m in mats,m
   if isinstance(gs[m],list):gs[m]=np.concatenate(gs[m])
def spin(name,axis,keys):
 a=unit(vec(axis))
 CLIPS[name,'rotation']=[(t,np.r_[np.array([a[0],a[2],-a[1]])*sin(math.radians(v)*.5),cos(math.radians(v)*.5)]) for t,v in keys]
def move(name,keys):
 t0=P[name]-P.get(parent[name],0)
 CLIPS[name,'translation']=[(t,(t0+v)[[0,2,1]]*[1,1,-1]) for t,v in keys]
def grow(name,keys):
 CLIPS[name,'scale']=[(t,[v]*3) for t,v in keys]
def labelpic(text,w,h,fg='#ffe5a0',bg='#122e36',border=True):
 key='Sign_'+sha256(repr((text,round(w/h,2),fg,bg,border)).encode()).hexdigest()[:10]
 name=key+'.png'
 if not (TEX/name).exists():
  f=next((x for x in [os.getenv('WLG_FONT'),'/System/Library/Fonts/Supplemental/Arial Bold.ttf','C:/Windows/Fonts/arialbd.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if x and Path(x).exists()),'DejaVuSans.ttf')
  W=1024 if len(text)>12 else 512
  H=max(64,min(896,round(W*h/w)))
  img=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(img)
  if border:d.rounded_rectangle((5,5,W-6,H-6),radius=min(18,H//7),outline=fg,width=max(2,min(W,H)//50))
  font=ImageFont.truetype(f,80)
  l,b,r,t=d.multiline_textbbox((0,0),text,font=font,align='center')
  fs=int(80*min((H-20)*.87/(t-b+1),W*.89/(r-l+1)))
  font=ImageFont.truetype(f,max(fs,8))
  l,b,r,t=d.multiline_textbbox((0,0),text,font=font,align='center')
  d.multiline_text(((W-r-l)*.5,(H-b-t)*.5),text,font=font,fill=fg,align='center')
  img.save(TEX/name)
 return mat(key,'ffffff',.08,.56,name)
def panel(col,C,w,h,eu=Y,ev=Z):
 u=vec(eu);v=vec(ev);n=unit(np.cross(u,v))
 pts=[vec(C)+u*i*w/2+v*j*h/2 for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 emit(col,pts,np.tile(n,(4,1)),[[0,1],[1,1],[1,0],[0,0]],[[0,1,2],[0,2,3]])
def badge(text,C,w,h,eu=Y,ev=Z,*args,**kwargs):
 panel(labelpic(text,w,h,*args,**kwargs),C,w,h,eu,ev)
mat('Plaid','ffffff',0,.8,'Plaid.png')
def render_input(path):
 with open(path,'wb') as f:
  f.write(struct.pack('<II',tris(M),len(mats)))
  for name,(c,m,r,file,e) in mats.items():
   f.write(struct.pack('<8f',*c,m,r,*e))
   if file:
    a=Image.open(TEX/file).convert('RGB');f.write(struct.pack('<II',*a.size));f.write(a.tobytes())
   else:f.write(bytes(8))
  for k,gs in M.items():
   for m,g in gs.items():
    i=list(mats).index(m)
    for v in np.asarray(g,dtype='<f4'):
     f.write(struct.pack('<I',i));f.write(v.tobytes())
def tris(parts):return sum(len(g) for k in parts for g in M[k].values())

# Optional GLTF surface maps. BC is the image supplied to mat().
NORMALS={};ORM={};SHEEN={};GLASS={}
