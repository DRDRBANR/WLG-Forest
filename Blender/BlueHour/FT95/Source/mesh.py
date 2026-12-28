from pathlib import Path
import math, struct,json
from math import cos,sin,pi,sqrt
import numpy as np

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
yellow=mat('Dandelion','ffc600',.095,.32,'',(.11,.055,.0005))
ivory=mat('Ivory','ffedd1',.04,.46)
teal=mat('Jade','1e9688',.15,.42)
M={};P={};parent={};sockets={};lod=0
def new(name,p=(0,0,0),part=None):
 global current
 current=name
 M[name]={};P[name]=vec(p);parent[name]=part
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
def ski(s):
 y=.32*s
 path=[(-.887,y,.074),(-.787,y,.04),(-.54,y,.038),(.39,y,.038),(.62,y,.043),(.758,y,.062),(.88,y,.118),(.982,y,.216),(1.016,y,.322),(.991,y,.411),(.923,y,.454),(.844,y,.451),(.792,y,.41),(.797,y,.365),(.837,y,.352)]
 p=spline(path,2 if lod else 4)
 # flatten the long contact area
 p[:,2]=np.maximum(p[:,2],.038)
 tang=unit(np.gradient(p,axis=0));side=np.broadcast_to(Y,p.shape);up=np.cross(tang,side)
 def run(xz,mat):
  shape=vec(xz)
  for a,b in zip(shape, np.roll(shape,-1,axis=0)):
   aa,bb=b-a;n=unit(bb*side-aa*up)
   p1,p2=(p+side*u+up*v for u,v in [a,b])
   L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=-1))]
   u,v=np.meshgrid([0,1],L)
   grid(mat,np.stack((p1,p2),1),np.stack((n,n),1),np.stack((u,v),2))
  for i,d in [(0,-1),(-1,1)]:
   pts=[p[i]+u*side[i]+v*up[i] for u,v in shape]
   emit(mat,pts,np.tile(tang[i]*d,(len(pts),1)),shape*10+.5,[(0,j,j+1) for j in range(1,len(pts)-1)])
 if lod:run([(-.037,-.038),(.037,-.038),(.037,.031),(-.037,.031)],red);return
 run([(-.031,-.028),(.031,-.028),(.038,-.022),(.038,.024),(.031,.031),(-.031,.031),(-.038,.024),(-.038,-.022)],red)
 run([(-.033,-.038),(.033,-.038),(.036,-.028),(-.036,-.028)],steel)
 tube(gold,p+side*s*.0375+up*.005,.0033,6,basis=Y)
def body():
 new("Body")
 for s in (-1,1):
  ski(s)
  y=.32*s
  for x in (-.58,.53):
   for j in (-1,1):
    a=vec((x+j*.133,y,.073));b=vec((x+j*.022,y,.337))
    rod(red,a,b,.025)
    if not lod:
     rod(gold,a,a+(b-a)*.10,.028);rod(iron,b,b-(b-a)*.12,.029)
   box(iron,(x,y,.078),(.348,.065,.03),.005)
   if not lod:
    for t in [-.14,.14]:
     axle(gold,(x+t,y,.092),Z,.013,.014,6)
    axle(gold,(x,y+s*.117,.336),Y,.021,.009)
    axle(iron,(x,y+s*.124,.336),Y,.009,.009,6)
  # footboard
  box(iron,(.244,y,.286),(.395,.058,.045),.009)
  box(red,(.217,s*.395,.294),(.441,.088,.034),.008)
  if not lod:
   for x in np.linspace(.035,.395,12):box(rub,(x,.395*s,.314),(.012,.065,.007))
  # edge of deck & tie rails
  box(iron,(0,.316*s,.372),(1.605,.053,.037),.005)
  if not lod:
   tube(red,spline([(-.807,s*.306,.415),(-.79,s*.306,.504),(-.702,s*.306,.535),(-.387,s*.306,.535),(-.302,s*.306,.508),(-.287,s*.306,.42)]),.013,10,basis=Y)
   for x in [-.807,-.287]:
    axle(gold,(x,s*.306,.438),Z,.022,.021)
   for x in [-.58,.53]:axle(steel,(x,s*.398,.357),Z,.014,.013,6)
 # structural crossbars
 for x in [-.58,.53]:
  box(iron,(x,0,.341),(.108,.865,.057),.011)
 for i in range(-2,3):
  span=1.575-.026*abs(i)
  box(wood,(-.025,i*.151,.408),(span,.14,.044),.012,shift=.375+i*.16)
  if not lod:
   for x in [-.58,.53]:
    axle(gold,(x,i*.151,.431),Z,.011,.003,14)
    box(iron,(x,i*.151,.433),(.012,.002,.001))
 # curved red horizontal bridge between horns
 tube(red,[vec((.975,-.32,.208)),vec((.975,.32,.208))],.023,12)
 for s in [-1,1]:rod(iron,(.966,.28*s,.204),(.674,.242*s,.384),.014)
 if not lod:
  for s in [-1,1]:axle(gold,(.966,.266*s,.204),Y,.028,.027)
  ring(gold,(.99,0,.212),Y,.045,.009,24,8)
  # towing bridle, trimmed with ferrules
  for s in [-1,1]:
   tube(leather,spline([(.982,.213*s,.206),(.986,.187*s,.151),(1.012,.094*s,.122),(1.028,.00,.16)]),.011,9)
   axle(gold,(.981,.210*s,.202),Z,.015,.022,10)
 # saddle
 box(iron,(-.04,0,.446),(.449,.532,.035),.015)
 box(leather,(-.04,0,.487),(.462,.514,.074),.03)
 if not lod:
  for i in range(6):
   box(leather,(-.227+i*.075,0,.514),(.077,.493,.045),.019,shift=i*.135)
  for s in (-1,1):
   tube(gold,spline([(-.258,s*.238,.484),(-.232,s*.257,.484),(.145,s*.257,.484),(.175,s*.23,.484)]),.003,6)
   for i in range(3):axle(gold,(-.18+i*.143,s*.256,.472),Y,.007,.006,10)
 # rear cross rail
 tube(red,spline([(-.775,-.305,.505),(-.798,-.219,.55),(-.8,0,.55),(-.798,.219,.55),(-.775,.305,.505)]),.014,9,basis=X)
 # side badge
 for s in [-1,1]:
  y=s*.373
  box(gold,(-.471,y,.39),(.35,.018,.104),.006)
  if not lod:
   tag(vec((-.471,y+.0091*s,.39)),.344,.1,-s*X,Z)
  else:box(iron,(-.471,y+s*.01,.39),(.334,.006,.087))
 # steering base
 axle(iron,(.49,0,.438),Z,.098,.035,22)
 axle(gold,(.49,0,.46),Z,.076,.022,20)
 axle(iron,(.49,0,.485),Z,.054,.04,20)
 if not lod:
  for i in range(6):
   ang=2*pi*i/6
   axle(steel,(.49+.083*cos(ang),.083*sin(ang),.458),Z,.007,.009,6)
 if not lod:
  box(iron,(.589,-.242,.4345),(.179,.149,.009),.004)
  for s in [-1,1]:
   axle(gold,(.521,-.242+s*.058,.44),Z,.005,.004,8)
   # Permanent floor-side parts of the cargo lock
   for x in [-.679,-.407]:
    axle(iron,(x,s*.306,.536),X,.022,.052)
    if s==1:box(gold,(x,.306,.554),(.048,.038,.026),.006)
  prow_badge()
 # cargo bed
 for x in (-.68,-.414):
  box(leather,(x,0,.437),(.051,.52,.011),.005)
 # rigid pedal mount
 axle(iron,(.353,-.345,.4),Y,.038,.122,14)
 for name,pt in [('Rider',(-.045,0,.537)),('Duck_Empty',(-.558,0,.444)),('Duck_Loaded',(-.558,0,.573)),('Glow_1001',(-.16,.228,.558)),('Spray_L',(-.83,.32,.028)),('Spray_R',(-.83,-.32,.028)),('Tow',(1.033,0,.217)),('Magic',(-.535,0,.51)),('Lift_L',(0,.32,.1)),('Lift_R',(0,-.32,.1))]:hook(name,pt)
def controls():
 new("Steer",(.49,0,.47),"Body")
 axle(red,(.49,0,.626),Z,.032,.272,18)
 for h in (.551,.728):axle(gold,(.49,0,h),Z,.036,.023,16)
 t=[(.355,-.361,.791),(.39,-.206,.791),(.459,-.151,.754),(.49,-.072,.748),(.49,.072,.748),(.459,.151,.754),(.39,.206,.791),(.355,.361,.791)]
 tube(steel,spline(t,2 if lod else 4),.017,10,basis=Z)
 for s in [-1,1]:
  a=vec((.39,s*.207,.791));b=vec((.355,s*.361,.791))
  d=unit(b-a)
  rod(rub,a,b,.026,16)
  for pt in (a,b):axle(gold,pt,d,.029,.016,16)
  if not lod:
   for f in np.linspace(.115,.895,10):
    axle(rub,a+(b-a)*f,d,.0278,.006,10)
   axle(iron,(.49,s*.063,.75),Y,.029,.036)
  hook('Hand_'+('L' if s>0 else 'R'),(a+b)/2,'Steer')
 # headlight yoke
 for s in [-1,1]:
  bar(iron,(.49,s*.03,.639),(.597,s*.112,.643),.021,.031,.004)
  axle(gold,(.597,s*.116,.643),Y,.023,.013,12)
 new("Headlight",(.597,0,.643),"Steer")
 C=P['Headlight']
 tube(iron,[C+q*X for q in (-.078,-.069,-.041,-.005,.046)], [.033,.065,.097,.108,.103],24)
 axle(gold,C+.041*X,X,.109,.032,32)
 if not lod:
  ring(steel,C+.058*X,X,.093,.0068,32)
  axle(iron,C+.06*X,X,.088,.008,32)
 ball(light,C+.059*X,(.018,.084,.084),26,9)
 if not lod:
  for z in [-.054,-.02,.02,.054]:
   w=sqrt(.093**2-z*z)
   tube(iron,spline([C+[.062,-w,z],C+[.08,-w*.75,z],C+[.083,0,z],C+[.08,w*.75,z],C+[.062,w,z]]),.0025,6)
 hook('Beam',C+.091*X,'Headlight')
 # player facing instruments
 axle(iron,(.43,0,.679),X,.055,.076,20)
 axle(gold,(.395,0,.679),X,.057,.014,22)
 axle(rub,(.387,0,.679),X,.05,.006,22)
 if not lod:
  for th in np.linspace(-2.2,2.2,12):
   d=Y*sin(th)+Z*cos(th)
   a=vec((.382,0,.679))
   rod(ivory,a+d*.034,a+d*.044,.0018,6)
  new('Needle',(.378,0,.679),'Headlight')
  rod(red,(.378,0,.679),(.378,-.031,.699),.003,7)
  axle(gold,(.378,0,.679),X,.008,.009)
 new("Kick",(.353,-.398,.4),"Body")
 a=P['Kick'];b=vec((.291,-.397,.55))
 axle(steel,a,Y,.029,.043)
 axle(gold,a-.023*Y,Y,.019,.008,8)
 bar(steel,a,b,.02,.023,.006)
 axle(rub,b-.016*Y,Y,.023,.086,14)
 if not lod:
  for s in np.linspace(-.049,.011,5):axle(iron,b+s*Y,Y,.025,.006)
 new('Brake',(-.723,0,.126),'Body')
 axle(iron,P['Brake'],Y,.017,.644)
 for s in [-1,1]:
  pt=vec((-.723,s*.238,.126))
  bar(steel,pt,pt-.125*X-.045*Z,.044,.019,.003)
  box(iron,pt-.124*X-.048*Z,(.027,.088,.042),.005)
  rod(iron,(-.723,s*.32,.126),(-.725,s*.32,.08),.018)
def latch():
 new('Latch',(-.543,-.306,.535),'Body')
 axle(gold,P['Latch'],X,.011,.352,10)
 for x in (-.679,-.407):
  axle(gold,(x,-.306,.535),X,.024,.026)
  bar(iron,(x,-.305,.531),(x,-.305,.568),.03,.026,.004)
  box(leather,(x,0,.572),(.046,.644,.014),.005)
  for t in [-.019,.019]:rod(gold,(x+t,-.289,.579),(x+t,.3,.579),.0014,5)
  for y in [-.304,.306]:
   box(gold,(x,y,.58),(.05,.037,.006),.002)
   axle(iron,(x,y,.584),Z,.006,.005,6)
 rod(gold,(-.679,.304,.573),(-.407,.304,.573),.0075)
 box(red,(-.543,.307,.576),(.113,.023,.024),.006)
def prow_badge():
 # Raised enamel and cast metal on a tilted bracket at the front of the deck.
 # All outlines are in millimetres in the plane of the badge.
 out=unit(X+.48*Z)
 up=np.cross(out,Y)
 def p(y,z,d):return vec((.793,0,.413))+.001*(out*d+Y*y+up*z)
 def medal(col,outline,back,front,bevel=1.5):
  # A rolled edge around a flat face. Outlines are star shaped about their mean.
  loop=vec(outline)
  centre=loop.mean(0)
  size=np.linalg.norm(loop-centre,axis=1).min()
  inset=centre+(loop-centre)*(1-min(.28,bevel/size))
  layers=[(inset,back),(loop,back+bevel),(loop,front-bevel),(inset,front)]
  for (uv,d),(st,e) in zip(layers,layers[1:]):
   for i in range(len(loop)):
    a,b,c,f=p(*uv[i-1],d),p(*uv[i],d),p(*st[i],e),p(*st[i-1],e)
    n=unit(np.cross(b-a,c-a))
    if n@(a-p(*centre,d))<0:n=-n
    emit(col,[a,b,c,f],[n]*4,[[0,0],[1,0],[1,1],[0,1]],[[0,1,2],[0,2,3]])
  for d,sign in [(back,-1),(front,1)]:
   r=len(loop)
   emit(col,[p(*centre,d)]+[p(*v,d) for v in inset],[out*sign]*(r+1),
        np.vstack((centre,inset))/360+.5,[(0,i+1,(i+1)%r+1) for i in range(r)])
 # Short outriggers and three swept metal vanes on either side.
 for s in (-1,1):
  bar(iron,(.727,.084*s,.403),p(84*s,0,0),.022,.023,.003)
  shape=vec([(31,27),(173,48),(162,19),(136,14),(128,-4),(105,-9),
             (94,-24),(35,-32)])*[s,1]
  medal(iron,shape,-6,3)
  for j in range(3):
   y=167-29*j
   z=43-24*j
   blade=vec([(40,22-j*18),(y,z),(y-8,z-17),(39,10-j*18)])*[s,1]
   medal(gold if j==0 else steel,blade,2,8,1.3)
  axle(gold,p(69*s,2,9),out,.005,.006,10)
  axle(rub,p(69*s,2,12),out,.002,.001,6)
 # Large rounded cranium, flared cheekbones and a narrower toothed jaw.
 profile=[(0,68),(23,65),(43,55),(55,39),(59,19),(56,1),(50,-10),
          (53,-22),(46,-31),(31,-34),(28,-52),(19,-60),(0,-62)]
 skull=vec(profile+[(-y,z) for y,z in profile[-2:0:-1]])
 medal(iron,skull*1.12,-6,10,3)
 medal(gold,skull*1.055,8,14,1.6)
 medal(ivory,skull,12,24,4)
 for s in (-1,1):
  socket=vec([(7,10),(19,15),(35,22),(43,21),(46,12),(43,0),
              (35,-8),(20,-11),(10,-7),(6,2)])*[s,1]
  medal(iron,socket,23,26,.8)
  medal(rub,socket*.90+[s*2,.4],25,27,.45)
 medal(rub,[(-3,-8),(-11,-22),(-9,-27),(0,-24),(9,-27),(11,-22),(3,-8)],23,27,.8)
 medal(rub,[(-28,-33),(28,-33),(25,-50),(17,-57),(-17,-57),(-25,-50)],23,26,1)
 for i in [-2,-1,0,1,2]:
  box(ivory,p(10*i,-44+abs(i),27),(.006,.008,.022-.003*abs(i)),.0016,[out,Y,up])

def mascot():
 # A crouching clockwork snow hare with hinged ears, a red neckerchief
 # and a visible key. Keep the original jump, hand-off and motor pivots.
 new('FT95',(.588,-.242,.439),'Body')
 def q(x,y,z):return P['FT95']+.001*vec((x,y,z))
 def shape(col,centre,radii,axis=Z,h=14,v=8):
  axis=unit(axis)
  across=unit(np.cross(axis,X))
  basis=vec([np.cross(across,axis),across,axis])
  a,b=np.meshgrid(np.linspace(0,2*pi,h+1),np.linspace(-pi/2,pi/2,v+1))
  u=np.stack([np.cos(b)*np.cos(a),np.cos(b)*np.sin(a),np.sin(b)],-1)
  grid(col,q(*centre)+.001*(u*radii)@basis,(u/radii)@basis,np.stack([a/(2*pi),b/pi+.5],-1))
 for s in (-1,1):
  y=s*39
  bar(teal,q(-81,y,6),q(77,y,6),.036,.012,.003)
  bar(teal,q(75,y,6),q(98,y,19),.035,.011,.003)
  shape(yellow,(-30,y,26),(38,19,15))
  shape(yellow,(49,y,25),(27,16,14))
  shape(ivory,(66,y,23),(14,15,10),h=10,v=6)
 shape(yellow,(-16,0,67),(65,49,46),h=18,v=12)
 shape(ivory,(-85,0,77),(21,20,21))
 for s in (-1,1):
  shape(yellow,(-38,40*s,57),(37,23,37))
  shape(yellow,(33,37*s,50),(15,14,27),(-.39,.12*s,1))
  axle(iron,q(-4,49*s,64),Y,.014,.006,16)
  axle(gold,q(-4,53*s,64),Y,.010,.005,16)
  axle(rub,q(-4,56*s,64),Y,.004,.002,6)
 # Scarf tails point back along the deck.
 ring(red,q(22,0,81),unit(X+.64*Z),.043,.009,22,8)
 for z,dy in [(108,-8),(90,6)]:
  tail=spline([q(17,-47,80),q(-8,-63,92),q(-35,-66+dy,z-1),q(-58,-69+dy,z+5)],2)
  tube(red,tail,[.0065,.006,.006,.006,.0055,.005,.003],8,basis=Y)
 shape(red,(15,-46,82),(12,11,12),h=10,v=6)
 shape(yellow,(52,0,94),(50,56,48),h=20,v=12)
 for s in (-1,1):
  ear=unit(vec((-.45 if s<0 else -.72,s*.30,1)))
  base=vec((42,s*22,126))
  tip=base+ear*(54 if s<0 else 49)
  shape(yellow,tip,(14,19,59),ear,14,10)
  noseward=unit(X-ear*ear[0])
  shape(gold,tip+noseward*10+ear*3,(5,11,45),ear,12,8)
  shape(yellow,base,(17,17,14),h=12,v=7)
  axle(steel,q(*base)+s*.016*Y,Y,.008,.004,12)
  axle(iron,q(*base)+s*.019*Y,Y,.004,.002,6)
  # Large bright eyes readable against the blue-hour forest.
  shape(ivory,(91,23*s,103),(11,14,19),(-.14,s*.14,1))
  shape(rub,(99,22*s,103),(7,8,13),(-.14,s*.14,1),12,8)
  shape(ivory,(105,21*s,109),(2.6,3,3),h=8,v=5)
  shape(ivory,(96,12*s,82),(12,16,11),h=12,v=7)
  box(ivory,q(102,5*s,72),(.008,.009,.014),.0014)
 shape(rub,(108,0,91),(7,10,6),h=10,v=7)
 new('WindKey',q(0,-45,60),'FT95')
 rod(gold,q(0,-34,60),q(0,-79,60),.0045,10)
 for s in (-1,1):ring(gold,q(12*s,-79,60),Y,.012,.0032,16,6)
 hook('Motor',q(-45,0,40),'FT95')
def logs():
 from firewood import raw_logs
 for j,(verts,faces,uvs,slots) in enumerate(raw_logs()):
  name='Log_%02d'%(j+1);center=vec((-.544+(.006 if j%2==0 else -.006),(j-1.5)*.128,.501+(.001 if j==2 else 0)))
  new(name,center,'Body')
  V=vec(verts)
  for face,uv,slot in zip(faces,uvs,slots):
   v=V[face]
   n=unit(np.cross(v[1]-v[0],v[2]-v[0]))
   if slot==0 and abs(n[0])<.25:
    normals=unit(v*[0,1,1])
   else:normals=np.tile(n,(len(v),1))
   emit([bark,end][slot],v+center,normals,vec(uv)*[1,-1]+[0,1],[(0,t,t+1) for t in range(1,len(face)-1)])
def build(small=False):
 global lod
 lod=small;M.clear();P.clear();sockets.clear();parent.clear()
 body();controls()
 if not lod:mascot();logs();latch()
 for k,gs in M.items():
  for m in gs:gs[m]=np.concatenate(gs[m])
def tris(parts):return sum(len(g) for k in parts for g in M[k].values())
