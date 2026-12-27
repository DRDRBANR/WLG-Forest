"""Small story props. Dimensions in metres, Blender axes. No runtime plug-ins."""
from base import *
cran=mat('Cranberry','a71e36',.08,.38)
sun=mat('Marigold','ffb725',.18,.34)
navy=mat('Midnight','103143',.26,.34)
linen=mat('Linen','ffedc5',0,.81)
fir=mat('Pine','124e42',.02,.61)
coral=mat('Citrus','fd6416',0,.43)
snow=mat('Snow','e5f3ff',0,.86)
lamp=mat('Spark','ffcf61',.04,.25,'',(1.3,.55,.09))
amethyst=mat('Amethyst','ab84ff',.1,.3,'',(.38,.09,1.3))
velvet=mat('Velvet','262146',0,.72)
glaze=mat('China','fff6e6',.06,.22)
glass=mat('ColdGlass','96d8de',.12,.14)
ALPHAS[glass]=.23
DOUBLE.add(glass)
DOUBLE.update([velvet,coral])
ink=mat('Ink','331d2d',.01,.75)
wool=mat('WinterKnit','88333e',0,.86)
wheat=mat('Pasta','f8c962',0,.46)
def roll(c,z,rs,n=32,origin=(0,0,0),D=Z,cap=True):
 tube(c,[vec(origin)+D*t for t in z],rs,n,cap)
def stripe(c,z,r,d=.002,p=(0,0,0),n=28):
 ring(c,vec(p)+Z*z,Z,r,d,n,7)
def oval(c,profiles,sides=20,sm=2):
 # z center_x center_y radius_x radius_y
 pr=spline(profiles,sm) if sm>1 else vec(profiles)
 z,x,y,a,b=[v[:,None] for v in pr.T]
 u=np.linspace(0,2*pi,sides+1)[None,:]
 p=np.stack([x+a*np.cos(u),y+b*np.sin(u),z+u*0],-1)
 t=np.stack([-a*np.sin(u),b*np.cos(u),z*0+0*u],-1)
 n=unit(np.cross(t,np.gradient(p,axis=0)))
 grid(c,p,n,np.stack([p[:,:,2]*0+u/2/pi,0*u+np.linspace(0,1,len(p))[:,None]],2))
 for k,d in [(0,-1),(-1,1)]:disk(c,vec((pr[k,1],pr[k,2],pr[k,0])),p[k,:-1],Z*d)
def star(c,v,r,eu=Y,ev=Z):
 pts=[vec(v)]+[v+(eu*sin(i*pi/5)+ev*cos(i*pi/5))*r*(.46 if i%2 else 1) for i in range(10)]
 pts=vec(pts);n=unit(np.cross(eu,ev));pts[0]+=n*.19*r
 emit(c,pts,np.tile(n,(11,1)),.5+np.stack([pts@eu,pts@ev],1)/r,[(0,k+1,1+(k+1)%10) for k in range(10)])
def Log():
 from firewood import raw_logs
 new('Root')
 v,faces,uvs,slots=raw_logs()[0]
 V=vec(v)
 for face,uv,slot in zip(faces,uvs,slots):
  p=V[face];n=unit(np.cross(p[1]-p[0],p[2]-p[0]))
  nn=unit(p*[0,1,1]) if slot==0 and abs(n[0])<.25 else np.tile(n,(len(p),1))
  emit([bark,end][slot],p-Z*V[:,2].min(),nn,vec(uv)*[1,-1]+[0,1],[(0,j,j+1) for j in range(1,len(p)-1)])
 hook('Hold',(0,0,.056),'Root');hook('Coals',(0,0,.118),'Root')
def Peg():
 new('Root')
 axle(steel,(0,0,.035),Y,.0041,.014)
 for y in np.linspace(-.006,.006,6):ring(gold,(0,y,.035),Y,.0044,.00115,16,5)
 for s in [-1,1]:
  k='Jaw_'+('A' if s==-1 else 'B')
  new(k,(0,0,.035),'Root')
  ps=[(s*x,0,z) for x,z in [( .0028,.002),(.003,.011),(.008,.015),(.008,.021),(.005,.024),(.005,.033),(.007,.039),(.004,.052),(.011,.078)]]
  for a,b in zip(ps,ps[1:]):bar(sun,a,b,.012,.005,.00055)
  tube(steel,[(0,.005*s,.035),(.008*s,.005*s,.048),(.008*s,-.005*s,.048)],.00085,7)
  spin(k,Y,[(0,0),(.21,-s*10),(.45,-s*10),(.55,0)])
 hook('Grip',(0,0,.064),'Root');hook('Jaw',(0,0,.008),'Root')
def _net(f=1,small=False):
 new('Root')
 # handle +Z, basket mouth in YZ and bag trailing in -X
 roll(wood,[0,.02,.1,.49,.59,.63],np.array([.017,.02,.018,.014,.017,.021])*f,16)
 # Scale at end, no nonuniform deformation
 axle(navy,(0,0,.114),Z,.021,.191)
 for i in range(0,13,4 if small else 1):stripe(leather,.034+.013*i,.021,.0029,n=8 if small else 14)
 for z in (.016,.205,.52,.618):axle(gold,(0,0,z),Z,.022,.012)
 for s in [-1,1]:tube(teal,spline([(0,0,.58),(0,.035*s,.63),(0,.11*s,.663)],3),.011,9)
 ring(teal,(0,0,.806),X,.189,.011,22 if small else 44,6 if small else 10)
 ring(gold,(.009,0,.806),X,.19,.0025,22 if small else 44,5)
 new('Bag',(0,0,.806),'Root')
 def pos(q,t):
  a=t+q*pi*.79;r=.185*(1-.985*q**1.7)
  return (-.242*q,r*cos(a),.806-.10*q*q+r*sin(a))
 count=9 if small else 16
 for s in (-1,1):
  for t in np.arange(count)*2*pi/count:
   path=[pos(q,t+(s-1)*q*pi*.79) for q in np.linspace(0,1,8 if small else 16)]
   tube(linen,path,.002 if small else .0014,4 if small else 5,False,basis=Y)
 for t in ([] if small else np.arange(count)*2*pi/count):
  ring(leather,pos(0,t),[0,-sin(t),cos(t)],.014,.0024,9,5)
 ball(gold,(-.243,0,.705),.008)
 hook('Hang',(0,0,.991),'Root');hook('Catch',(-.115,0,.78),'Bag');hook('Grip',(0,0,.135),'Root')
 spin('Bag',Y,[(0,0),(.18,22),(.32,-15),(.55,0)])
def Net():_net(1)
def _scale(s,shift=0):
 shift=vec(shift)
 for k in M:
  for a in M[k].values():
   for ar in a:ar[:,:,:3]=ar[:,:,:3]*s+shift
  P[k]=P[k]*s+shift
 for k,(p,v) in sockets.items():sockets[k]=(p*s+shift,v)
 for (k,c),arr in CLIPS.items():
  if c=='translation':CLIPS[k,c]=[(t,v*s) for t,v in arr]
def DuckNet():
 _net(small=True);_scale(.44)
from canning import Jar
from fieldradio import Radio

def _mitt(s):
 new('Root')
 oval(wool,[(.011,0,0,.027,.039),(.06,0,0,.037,.048),(.123,0,0,.04,.055),(.165,0,0,.033,.048),(.19,0,0,.023,.032),(.201,0,0,.004,.007)])
 oval(linen,[(0,0,0,.034,.046),(.006,0,0,.037,.05),(.043,0,0,.037,.05),(.046,0,0,.034,.046)],20,1)
 for t in np.linspace(0,2*pi,26,endpoint=False):rod(linen,(.036*cos(t),.049*sin(t),.004),(.036*cos(t),.049*sin(t),.043),.0028,7)
 for t in np.arange(6)*pi/3:
  q=vec((.041,0,.118));d=vec((-.004,.033*sin(t),.033*cos(t)))
  rod(linen,q,q+d,.002,6)
  for i in [-1,1]:rod(linen,q+.53*d,q+.70*d+i*.28*np.cross(X,d),.0016,6)
 for z in (.074,.159):
  for v in range(-2,3):ball(sun,(.036-.0025*abs(v),.014*v,z),.0029,8,5)
 new('Thumb',(-.013,.04*s,.072),'Root')
 tube(wool,spline([(-.006,.026*s,.064),(-.021,.047*s,.084),(-.033,.065*s,.123)],4),np.linspace(.025,.018,9),14)
 ball(wool,(-.033,.065*s,.123),(.0186,.0186,.02))
 spin('Thumb',X,[(0,0),(.42,s*30),(.8,0)])
 hook('Peg',(.038,0,.024),'Root');hook('Palm',(-.041,0,.13),'Root');hook('Wrist',(0,0,0),'Root')
def MittenR():_mitt(1)
def MittenL():_mitt(-1)
def Pocket():
 new('Root')
 box(fir,(0,0,.084),(.021,.162,.168),.009)
 box(teal,(.017,0,.071),(.024,.151,.137),.01)
 for y in np.linspace(-.061,.061,12):rod(linen,(.03,y,.012),(.03,y+.006,.012),.0008,5)
 for s in (-1,1):
  for z in np.linspace(.02,.114,9):rod(linen,(.029,s*.066,z),(.029,s*.066,z+.006),.0008,5)
 new('Flap',(.014,0,.159),'Root')
 box(leather,(.028,0,.136),(.015,.157,.056),.007)
 axle(gold,(.036,0,.124),X,.009,.006,16)
 spin('Flap',Y,[(0,0),(.4,-112),(.8,-112),(1.1,0)])
 hook('Card',(.014,0,.142),'Root');hook('Glow',(.024,0,.16),'Root')
def Ad():
 # mount is the top-edge pin. The pair of logs under plaid are raised relief.
 new('Root')
 axle(gold,(.004,0,-.006),X,.007,.01)
 new('Paper',(0,0,-.006),'Root')
 box(linen,(-.002,0,-.209),(.004,.31,.418),.0014)
 for s in (-1,1):
  box(cran,(.0005,.147*s,-.209),(.001,.003,.4))
  box(cran,(.0005,0,-.209+s*.199),(.001,.29,.003))
 badge('ОДИНОКИЕ ПОЛЕНЬЯ',(.001,0,-.055),.274,.064,Y,Z,'#942e27','#ffefcc',False)
 badge('в 300 метрах от вас',(.001,0,-.098),.265,.042,Y,Z,'#372539','#ffefcc',False)
 for s in [-1,1]:
  rod(bark,(.003,s*.043,-.27),(.009,s*.044,-.177),.033,16)
  axle(end,(.01,s*.044,-.176),Z,.033,.004,16)
  for t in [-1,1]:ball(ink,(.04,s*.044+.011*t,-.202),(.003,.004,.006),8,5)
  ball(cran,(.041,s*.044,-.213),(.003,.006,.003),9,5)
 box('Plaid',(.028,0,-.258),(.035,.21,.062),.012)
 for s in [-1,1]:
  ball(cran,(.024,s*.011,-.14),(.004,.013,.012),12,7)
  bar(cran,(.024,0,-.161),(.024,s*.014,-.138),.011,.008,.001,X)
 badge('хотят согреться',(.001,0,-.313),.243,.041,Y,Z,'#372539','#ffefcc',False)
 new('Button',(.006,0,-.365),'Paper')
 box(cran,(.006,0,-.365),(.011,.248,.055),.005)
 badge('Показать без коры',(.012,0,-.365),.241,.052,Y,Z,'#fff7dd','#a71e36')
 move('Button',[(0,(0,0,0)),(.18,(-.005,0,0)),(.26,(0,0,0))])
 hook('Copy',(0,0,-.2),'Root')
def Journal():
 new('Root')
 box(fir,(0,0,.151),(.022,.218,.302),.01)
 box(linen,(.012,0,.151),(.009,.203,.282),.003)
 for j in range(10):ring(gold,(.014,-.099,.044+j*.024),Z,.014,.0021,11,5)
 badge('ТИШЕ ВОДЫ',(.0166,.005,.233),.167,.044,Y,Z,'#ffecbb','#315343')
 for i,txt in enumerate(['Уйти с берега','незамеченным.','Для начала трижды','подать утиный сигнал.']):
  z=.18-i*.024-(.012 if i>1 else 0)
  badge(txt,(.0166,.005,z),.165,.024,Y,Z,'#243b33','#ffedc5',False)
 for i in [-1,0,1]:
  ring(cran,(.017,.005+i*.032,.045),X,.009,.0013,16,5)
 hook('Stamp',(.018,.005,.045),'Root')
def _card(word):
 new('Root')
 box(linen,(0,0,0),(.002,.127,.078),.001)
 badge('КТО Я?',(-.0011,0,0),.125,.076,-Y,Z,'#ffcf81','#91313a')
 if word:badge(word,(.0011,0,0),.124,.075,Y,Z,'#193d43','#ffedc5')
 else:
  for s in [-1,1]:star(gold,vec((.00105,s*.051,.025*s)),.006)
 spin('Root',Z,[(0,180),(.32,180),(.55,70),(.73,-8),(.88,0)])
 hook('Forehead',(-.003,0,0),'Root')
def CardNet():_card('САЧОК')
def CardDryer():_card('СУШИЛКА')
def CardBlank():_card('')
def Note():
 new('Root')
 box(linen,(0,0,0),(.001,.064,.03),.0004)
 badge('СВОЙ',(.0006,0,0),.062,.029,Y,Z,'#a32829','#fff0d6')
def Postcard():
 new('Root')
 box(linen,(0,0,0),(.002,.165,.112),.0008)
 badge('Угадай, кто я?',(-.0011,0,0),.163,.11,-Y,Z,'#ffefcc','#183649')
 box(navy,(.00136,0,0),(.0006,.158,.104))
 # tiny relief — glove trail, paired streams, forest and the lit window
 path=spline([(0,-.066,-.016),(0,-.045,.012),(0,-.02,.022),(0,.014,-.01),(0,.034,.02),(0,.016,.025),(0,.016,.008),(0,.06,.02)],6)
 for i,q in enumerate(path):
  if i%2==0:ball(lamp if i<32 else amethyst,q+X*.0022,.0014,7,5)
 for y,z in [(-.063,.017),(-.015,-.019),(.043,-.015),(-.046,.026),(.001,.025)]:
  for d in range(3):roll(teal,[0,.012],[.009-.001*d,.0005],7,vec((.0018,y,z+d*.005)),Z)
 for s in [-1,1]:
  box(cran,(.002,.058+.007*s,.027),(.002,.009,.013))
  bar(linen,(.003,.058,.044),(.003,.058+s*.015,.033),.002,.002,0,X)
 box(lamp,(.003,.058,.027),(.002,.008,.012))
 badge('Мой первый зритель',(.002,0,-.037),.15,.023,Y,Z,'#ffdf95','#103143',False)
 spin('Root',Z,[(0,180),(.6,180),(1.2,0)])
def _mini(gen,scale):
 gen()
 # One-piece tabletop tokens, unified scale. Preserve material slots.
 pack={}; arr=np.concatenate([a for gs in M.values() for g in gs.values() for a in g])
 xyz=arr[:,:,:3].reshape(-1,3)
 c=(xyz.max(0)+xyz.min(0))/2;c[2]=xyz[:,2].min()
 for gs in M.values():
  for col,g in gs.items():
   for a in g:a[:,:,:3]=(a[:,:,:3]-c)*scale+Z*.009
   pack.setdefault(col,[]).extend(g)
 clear();new('Root')
 M['Root'].update(pack)
 roll(navy,[0,.003,.007,.009],[.046,.048,.048,.045],30)
 stripe(gold,.006,.047,.0013)
 hook('Pick',(0,0,.005),'Root')
def MiniDryer():
 from hearth import Dryer
 _mini(Dryer,.064)
def MiniNet():_mini(lambda:_net(small=True),.118)
def MiniJar():_mini(lambda: Jar(mini=True),.52)
def Plate():
 new('Root')
 roll(glaze,[.002,.005,.012,.02,.026,.027],[.062,.084,.099,.12,.13,.1305],40,cap=False)
 # Concentric profile returns down to the centre of the dish.
 t=np.linspace(0,2*pi,41)[None,:]
 p=np.array([[.1305,.027],[.126,.029],[.101,.019],[.09,.015],[.081,.011],[.055,.009],[.0001,.008]])
 surf=np.stack([p[:,0,None]*np.cos(t),p[:,0,None]*np.sin(t),p[:,1,None]+t*0],2)
 grad=np.gradient(surf,axis=0)
 grid(glaze,surf,unit(np.cross(np.stack([-np.sin(t)+grad[:,:,0]*0,np.cos(t)+grad[:,:,0]*0,grad[:,:,0]*0],2),grad)),surf[:,:,:2]*3+.5)
 stripe(gold,.027,.129,.0016,n=44);stripe(teal,.026,.12,.002,n=44)
 axle(glaze,(0,0,.003),Z,.063,.003,32)
 for j in range(4):
  t=np.linspace(.44+j*.2,3.8+j*.27,17);r=.044+j*.006
  tube(cran,np.c_[r*np.cos(t),r*np.sin(t),t*0+.01+j*.00025],.0018+j*.00024,6,basis=Z)
 for i in range(5):ball(fir,(.025*cos(i),.031*sin(i),.011),(.005,.003,.0009),7,4)
 hook('Pasta',(.07,0,.019),'Root')
def ForkTool():
 new('Root')
 bar(steel,(0,-.088,.005),(0,.042,.005),.014,.006,.002,X)
 box(teal,(0,-.041,.006),(.013,.1,.009),.004)
 box(gold,(0,.005,.006),(.014,.007,.009),.003)
 box(steel,(0,.046,.006),(.027,.025,.004),.0018)
 for x in [-.011,-.0037,.0037,.011]:
  tube(steel,[(x,.054,.006),(x,.074,.009),(x,.102,.017)], [.0028,.0023,.0007],8)
 hook('Catch',(0,.087,.015),'Root');hook('Hand',(0,-.043,.006),'Root')
 spin('Root',X,[(0,0),(.53,0),(.77,24),(1,8),(1.6,4)])
 # Reach outside the hem first. FX_Catch meets the tip at t=0.8 s in the Table frame.
 move('Root',[(0,(0,0,0)),(.24,(0,0,0)),(.4,(.111,-.032,.094)),(.55,(.236,-.127,.075)),(.72,(.316,-.254,-.119)),(.80,(.32835273,-.27311638,-.1791059)),(.93,(.343,-.293,-.128)),(1.13,(.302,-.239,.028)),(1.39,(.173,-.206,.173)),(1.6,(.127,-.187,.202))])
def Pasta():
 new('Root')
 p=spline([(-.05,-.055,0),(-.052,-.015,.002),(-.017,.007,.001),(.024,.018,.01),(.052,.049,.004),(.082,.069,-.01),(.095,.088,-.03),(.096,.08,-.058),(.11,.072,-.085)],5)
 tube(wheat,p,.0037,10,basis=X)
 hook('Tip',p[-1],'Root')
 move('Root',[(0,(0,0,0)),(.19,(.018,0,.013)),(.5,(.095,0,.024)),(.8,(.155,0,-.019)),(1.05,(.18,.019,-.094)),(1.6,(.241,.017,-.37))])
 spin('Root',Y,[(0,0),(.53,8),(.8,35),(1.6,66)])
def Robe():
 # Double-sided fitted cloak shell, with a bias-cut hem and an open front.
 new('Root')

 def sweep(a,b,base,col,offset,subdiv=56):
  t=np.linspace(a,b,subdiv+1)[None,:];p=vec(base)
  z,r,depth=[v[:,None] for v in p.T]
  k=(1.34-z)/1.34;radius=r+(np.cos(14*t)*.018+np.sin(9*t)*.008)*k+offset
  surf=np.stack([depth*radius*np.cos(t),radius*np.sin(t),z+.025*k*np.sin(7*t)],2)
  u=np.gradient(surf,axis=1);v=np.gradient(surf,axis=0)
  grid(col,surf,unit(np.cross(u,v)),np.stack([t+z*0,z+t*0],2))
  return surf
 base=[(.01,.44,.74),(.053,.44,.74),(.29,.393,.74),(.76,.284,.756),(.99,.215,.78),(1.17,.23,.72),(1.28,.302,.67),(1.34,.229,.69),(1.38,.114,.99)]
 for s in (-1,1):
  limits=(.24,pi) if s==1 else (pi,2*pi-.24)
  w=sweep(*limits,base,velvet,0,45)
  v=sweep(*limits,base,coral,-.009,45)
  q=w[:,0 if s==1 else -1]
  tube(gold,q,.008,8,basis=Y)
  tube(coral,w[0],.014,8,basis=Z);tube(gold,w[1],.005,6,basis=Z)
  for j in [4,8,12,16,20,24,28,32,36,40]:
   t=limits[0]+(limits[1]-limits[0])*j/45
   n=unit(vec((cos(t),.74*sin(t),.19)))
   star(gold,w[2,j]+n*.012,.029,unit(np.cross(Z,n)),unit(np.cross(n,np.cross(Z,n))))
 # Structured lapels and two hanging bell sleeves with metal-star cuffs
 for s in [-1,1]:
  resume("Root")
  tube(coral,spline([(.119,.06*s,1.37),(.178,.131*s,1.28),(.174,.089*s,1.19),(.169,.047*s,1.08)],4),.032,12,basis=Y)
  tube(gold,spline([(.151,.06*s,1.37),(.211,.131*s,1.28),(.207,.089*s,1.19),(.202,.047*s,1.08)],4),.003,7,basis=Y)
  ball(gold,(.185,s*.052,1.093),.017)
  new('Sleeve_'+('L' if s==1 else 'R'),(0,.224*s,1.253),'Root')
  start=vec((0,.224*s,1.253));axis=unit(vec((.245,.34*s,-.644)))
  tube(velvet,[start+t*axis for t in [-.016,.025,.085,.31,.53,.632]],[.065,.104,.111,.084,.103,.119],22,False)
  for t,r,c in [(.627,.015,coral),(.594,.007,gold),(.526,.003,gold)]:
   ring(c,start+axis*t,axis,.115 if t>.55 else .103,r,22,6)
  axle(coral,start+.607*axis,axis,.11,.015,20)
  star(gold,start+.547*axis+X*.108,.039)
  hand='L' if s==1 else 'R'
  hook('Cuff_'+hand,start+.634*axis,'Sleeve_'+hand)
  if s<0:spin('Sleeve_R',Y,[(0,0),(.5,-66),(.69,-54),(1.05,0)])
 new('Clasp',(.187,0,1.093),'Root')
 ring(gold,(.187,0,1.093),X,.046,.006,18,6)
 star(sun,vec((.19,0,1.093)),.048);ball(coral,(.20,0,1.093),.013)
 hook('Collar',(0,0,1.38),'Root')
def Wand():
 new('Root')
 roll(leather,[0,.012,.034,.059,.092,.102,.127,.148,.327,.365],[.009,.015,.013,.012,.011,.014,.013,.008,.004,.003],18)
 for z,r in [(.01,.015),(.023,.014),(.099,.014),(.126,.013),(.149,.009),(.326,.005),(.36,.004)]:stripe(gold,z,r,.0018,n=18)
 for s in [0,pi]:
  t=np.linspace(0,1,55);r=.0128-t*.001
  tube(gold,np.c_[r*np.cos(t*pi*6+s),r*np.sin(t*pi*6+s),.029+t*.063],.0012,5,basis=Z)
 ring(gold,(0,0,.379),X,.0165,.0021,24,7)
 for s in (-1,1):star(gold,vec((.001,.018*s,.38)),.006)
 new('Citrine',(0,0,.379),'Root')
 roll(lamp,[.365,.374,.381,.394],[.0005,.008,.009,.0005],6)
 spin('Citrine',Z,[(0,0),(.27,110),(.6,235),(.88,360)])
 hook('Cast',(0,0,.395),'Root');hook('Grip',(0,0,.067),'Root')
def _fruit():
 r=np.random.default_rng(16);a=r.normal(size=(512,512));z,x=np.mgrid[:512,:512];v=a*4-12*(a>1.3)+np.sin(z*.34+x*.15)*3
 return np.stack((244+v*.54,102+v,9+v*.32),2).clip(0,255).astype('uint8')
def Orange():
 new('Root')
 if not (TEX/'BitterOrange.png').exists():Image.fromarray(_fruit()).save(TEX/'BitterOrange.png')
 c=mat('BitterOrange','ffffff',.0,.52,'BitterOrange.png')
 a,b=np.meshgrid(np.linspace(0,2*pi,41),np.linspace(-pi/2,pi/2,27))
 r=1.04*(1-.018*np.cos(a*11)*np.sin(b)**4)
 u=np.stack([np.cos(b)*np.cos(a),np.cos(b)*np.sin(a),np.sin(b)],2)
 p=(u*r[:,:,None])*[1,1,.965];p[:,:,2]-=.114*np.sin(b)**13
 n=unit(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
 n[0]=-Z;n[-1]=Z
 grid(c,p,n,np.stack([a/(2*pi)*3,b/pi*2],2))
 axle(fir,(0,0,.985),Z,.061,.16)
 roll(fir,[.88,.922,.972],[.156,.136,.047],9)
 for s in [-1,1]:
  u=np.linspace(0,1,15)[:,None];v=np.linspace(-1,1,9)[None,:];w=.174*np.sin(pi*u)*v
  surf=np.stack([w+u*(.21 if s==1 else -.25),.57*s*u-w*.45,.989+.15*np.sin(pi*u)-.062*v*v*np.sin(pi*u)-.078*u],-1)
  grid(fir,surf,unit(np.cross(np.gradient(surf,axis=1),np.gradient(surf,axis=0)))*s,np.stack([0*w+u,w],-1))
  tube(teal,surf[:,4]+Z*.005,.008,7)
 DOUBLE.add(fir)
 hook('Trail',(0,0,.87),'Root');hook('Impact',(0,0,-.91),'Root')
 spin('Root',Y,[(0,0),(.24,105),(.5,235),(.73,335),(.95,360)])
def Heart():
 new('Root')
 pattern=['.##..##.','########','########','.######.','..####..','...##...']
 for j,row in enumerate(pattern):
  for i,t in enumerate(row):
   if t=='#':
    p=(0,(i-3.5)*.009,(2.5-j)*.009)
    box(velvet,p,(.009,.009,.009))
    box(linen if (i,j) in [(1,1),(2,1)] else amethyst,(.004,*p[1:]),(.005,.0085,.0085))
 grow('Root',[(0,1),(.12,1.15),(.22,.96),(.32,1.13),(.44,1),(.85,1)])
 hook('Spark',(0,0,0),'Root')
def Snowball():
 new('Root')
 rng=np.random.default_rng(667)
 ball(snow,(0,0,0),(.054,.055,.052),22,14)
 for i in range(48):
  d=unit(rng.normal(size=3));ball(snow,.044*d,rng.uniform(.008,.011),7,5)
 hook('Puff',(0,0,0),'Root')
 spin('Root',Y,[(0,0),(.24,106),(.39,201),(.61,312),(.78,360)])
