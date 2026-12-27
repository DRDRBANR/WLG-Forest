"""Blue Hour 04 • Chater lights. Right-handed Z up, forward +X.
Drawing units are millimetres before the family-specific scale. All gradients
are original procedural colour/emission fields in glTF texture space.
"""
from base import *

# Core, edge, luminous filament, thin membrane, reflective glint, face tint.
palette={
 'First':('ffad27','e5680e','ffe8aa','fea335','fff2cf','ffce77'),
 'Gold':('ff9318','c7530c','ffdd70','ff8022','ffebbd','ffbd5f'),
 'Violet':('ac76ff','593ad8','c0caff','9575ff','ffeaff','dfc3ff'),
 'Red':('ff3024','b20728','ff8e55','fc2237','ffd78b','ff7755')}
def rgb(v):return vec(list(bytes.fromhex(v)))/255.
def blend(a,b,t):return a+(b-a)*t[...,None]
def gradients(family,force=False):
 """Spectral tint and emission textures. All surfaces retain the same UV set."""
 h,e,r,w,glow,skin=map(rgb,palette[family])
 files=['Pixie_'+family+'_'+s+'.png' for s in ('Face','Heart','Veil','Iris')]
 if not force and all((TEX/f).is_file() for f in files):return files
 rng=np.random.default_rng(2104+list(palette).index(family))
 def axes(x,y):return np.meshgrid((np.arange(x,dtype='f')+.5)/x,(np.arange(y,dtype='f')+.5)/y)
 def sat(x):return np.clip(x,0,1)
 def save_a(a,f):Image.fromarray(np.rint(255*sat(a)).astype('uint8')).save(TEX/f,compress_level=6)
 def pulse(x,y,a,b):return np.exp(-((u-x)/a)**2-((v-y)/b)**2)
 def bell(x,r):return np.exp(-(x/r)**2)
 def dust(a,k,x0,x1,y0,y1,size,col):
  H,W=a.shape[:2]
  for i in range(k):
   x,y=rng.uniform(x0,x1)*W,rng.uniform(y0,y1)*H
   rad=rng.uniform(*size)
   x1i,x2i=max(0,int(x-3*rad)),min(W,int(x+3*rad+1))
   y1i,y2i=max(0,int(y-3*rad)),min(H,int(y+3*rad+1))
   yy,xx=np.mgrid[y1i:y2i,x1i:x2i]
   alpha=(.87*bell(np.hypot(xx-x,yy-y),rad)+.18*bell(np.hypot(xx-x,yy-y),rad*2))*rng.uniform(.3,1.)
   a[y1i:y2i,x1i:x2i]=blend(a[y1i:y2i,x1i:x2i],col,alpha)
 u,v=axes(1024,512)
 # Keep the central face clean. The sides and the crown form a graded hot-to-cool edge.
 sky=blend(.75*e,h,.28+.70*pulse(.49,.54,.28,.36))
 face=blend(sky,skin,.94*pulse(.5,.319,.158,.218))
 face=blend(face,glow,.92*pulse(.5,.294,.108,.153))
 for side in (-1,1):
  x=.5+.097*side
  face=blend(face,rgb('fc4527' if family!='Violet' else 'fa5f90'),.6*pulse(x,.242,.046,.044))
  for dy in (.223,.237,.262):
   face=blend(face,glow,.56*pulse(x+rng.uniform(-.025,.025),dy,.0019,.0035))
  face=blend(face,e*.67,.28*pulse(.5+.066*side,.332,.032,.039))
 face=blend(face,e*.58,.26*pulse(.5,.169,.033,.019))
 # Layered sweeping lick patterns with a phase lead towards the tip.
 p=u+.058*np.sin(8*v+2.8*u)+.073*(v-.6)
 mask=sat((v-.35+.12*(1.-pulse(.5,.39,.167,.4)))*7)
 a=np.cos(2*pi*(9*p+.14*np.sin(2*pi*(5*p-1.91*v))))
 b=np.cos(2*pi*(19*p+.38*np.cos(44*p+3*v)))
 face*=1-mask[...,None]*(.062-.06*a+.056*b)[...,None]
 face=blend(face,r,(.68*bell(a-1,.082)+.27*bell(b-1,.045))*mask*bell(v-.706,.23))
 face=blend(face,r,.58*pulse(.5,.56,.081,.129))
 for m in range(2):
  dust(face,120,.15,.85,.43,.89,(.45,2.05),glow)
 save_a(face,files[0])
 # Folded bright tunic. The pilot's mark is centred on the back seam.
 u,v=axes(512,256)
 coat=blend(.74*e,h,.23+.67*pulse(.51,.51,.33,.43))
 coat=blend(coat,glow,.84*pulse(.5,.667,.17,.28))
 phi=2*pi*(10*u+.14*np.cos(7*v))
 waves=.09*np.sin(phi)+.055*np.cos(2*phi)
 coat*=1+(waves*bell(v-.22,.23))[...,None]
 for y in (.098,.153):
  coat=blend(coat,glow,.78*bell(v-y+.054*np.cos(phi),.009))
 coat=blend(coat,r,.55*bell(v-.167-.14*abs(np.sin(phi/2)),.026))
 coat=blend(coat,.51*e,.46*bell(v-.383-.046*np.cos(2*pi*u),.035))
 if family=='First':
  a=(u+.5)%1-.5
  for j in range(4):
   t=a-(j-1.5)*.060
   if j in (0,3):
    mark=(abs(t)<.006)&(abs(v-.41)<.062)
    mark|=(abs(t+.008)<.012)&(abs(v-.456-t*1.12)<.007)
   else:mark=abs(np.maximum(abs(t)/.014,abs(v-.41)/.055)-1)<.19
   coat[mark]=rgb('552013')
 dust(coat,115,0,1,.08,.32,(.6,1.6),glow)
 save_a(coat,files[1])
 # Thin wing films: a narrow iridescent band, veins dividing into irregular cells,
 # scalloped trailing margin and tiny points of hoarfrost. U runs root to tip.
 u,v=axes(768,384)
 irid=rgb({'First':'ffdeb8','Gold':'ffb980','Violet':'71eeff','Red':'ff5833'}[family])
 q=2*v-1;centre=-.36*np.sin(u*pi)
 gradient=sat(.29+.39*q+.44*np.sin(4*pi*u+q*2-.54*np.sin(7*q)))
 a=blend(e*.46,h*.93,gradient)
 a=blend(a,irid,.41*bell(u-.79+.089*np.sin(3*q),.08))
 margin=1-np.abs(q)
 # Cellular tracery concentrated near the edges so the hands remain visible.
 A=u*12+1.52*q-.42*np.sin(3.9*q+2*u)
 B=q*3.86+.48*np.sin(10*u+q)
 a0=np.floor(A);b0=np.floor(B)
 d1=np.ones_like(u)*100;d2=d1.copy()
 for i in (-1,0,1):
  for j in (-1,0,1):
   i0=a0+i;j0=b0+j
   du=A-i0-.5-.346*np.sin(i0*64.2+j0*23.87)
   dv=B-j0-.5-.39*np.sin(i0*37.74+j0*14.48)
   d=du**2+dv**2
   d2=np.minimum(d2,np.maximum(d1,d));d1=np.minimum(d1,d)
 veins=bell(np.sqrt(d2)-np.sqrt(d1),.056)
 a=blend(a,glow,(.10+.62*sat(1-margin*1.55)+.16*u)*veins*sat(u*4))
 for i in range(9):
  t=.12+.081*i
  v0=(u-t)/(.266-.06*t)
  mask=sat(38*v0)*sat((1.-v0)*36)
  v1=centre+(1.-centre)*v0**2
  v2=centre-(1.+centre)*np.maximum(v0,0)**1.55
  a=blend(a,irid,.36*mask*(bell(q-v1,.014)+bell(q-v2,.016)))
 edge=sat((.16-margin)*11)
 a=blend(a,glow,.63*bell(margin-.086-.030*np.sin(57*u+q),.016))
 a=blend(a,irid,.44*edge)
 nearline=.36*bell(q-centre,.091)
 a=blend(a,r,nearline)
 dust(a,630,.17,.96,.02,.98,(.28,1.1),glow)
 for bot,top in [(.04,.21),(.79,.98)]:dust(a,205,.28,.93,bot,top,(.68,2.68),glow)
 save_a(a,files[2])
 # Curved eye patch. V=0 lower lid. Coloured radial iris and reflected sky.
 u,v=axes(256,256)
 x=u*2-1;y=(v*2-1)*np.sqrt(sat(1-x*x))
 dist=np.hypot(x,y);theta=np.arctan2(y,x)
 spoke=.13*np.cos(34*theta+5*dist)+.079*np.cos(71*theta-8*dist)+.12*np.sin(18*theta)
 iris=blend(rgb('110d21'),e,.35*bell(dist-.65,.23))
 iris=blend(iris,skin,sat((.27-y*.52+spoke)*bell(dist-.76,.17)))
 iris=blend(iris,rgb('140f22'),sat((dist-.79)/.14))
 iris=blend(iris,rgb('100d1a'),sat((.56-dist)*15))
 iris=blend(iris,rgb('9ec4ed'),.50*bell(y-.58+.24*x*x,.16)*bell(x+.02,.57))
 iris=blend(iris,glow,.69*bell(dist-.81,.035)*sat(-y-.08))
 save_a(iris,files[3])
 return files

def materials(family):
 key='Wisp_'+family+'_'
 def light(n,col,intensity,t=''):
  base='ffffff' if t else col
  a=rgb(base)
  linear=np.where(a<.04045,a/12.92,((a+.055)/1.055)**2.4)
  return mat(key+n,base,0,.83,t,tuple(linear*intensity))
 a,b,c,d=gradients(family)
 h,e,r,w,g,_=palette[family]
 face=light('Face',h,.96,a)
 coat=light('Heart',h,1.18,b)
 limb=light('Thread',h,1.13)
 fire=light('Sun',g,2.82)
 edge=light('Vane',r,1.65)
 accent=light('Flame',e,.75)
 trim=light('Leaf',{'First':'a4450c','Gold':'993310','Violet':'5d3593','Red':'882032'}[family],.88)
 ink=mat('Wisp_Ink','170e1b',0,.85,'',(.004,.001,.003))
 iris_mat=light('Iris',h,.98,d)
 membrane=light('Veil',w,1.15,c)
 ALPHAS[membrane]=.41;DOUBLE.add(membrane)
 return face,coat,limb,fire,edge,accent,ink,membrane,trim,iris_mat

def pixie(family):
 hero=family=='First';purple=family=='Violet';red=family=='Red';gold=family=='Gold'
 face,coat,limb,fire,edge,accent,ink,membrane,trim,iris_mat=materials(family)
 scale={'First':1.543,'Gold':.9465,'Violet':.946,'Red':1.119}[family]
 cycle={'First':1.60,'Gold':1.28,'Violet':1.96,'Red':.8}[family]
 def mm(x):return vec(x)*(.001*scale)
 def orb(c,p,r,n=9,m=6):ball(c,mm(p),mm(r),n,m)
 def line(c,points,r,n=6,k=1,axis=None):
  p=vec(points)
  if k>1:
   if np.ndim(r):
    q=spline(np.column_stack((p,r)),k);p,r=q[:,:3],q[:,3].clip(.028)
   else:p=spline(p,k)
  tube(c,mm(p),mm(r),n,basis=axis)
 def glint(p,size,material=fire,star=True):
  if not star:return orb(material,p,[.75*size,size,1.34*size],5,2)
  y=np.arange(9)*pi/4
  ringp=vec(p)+np.stack([0*y,np.cos(y),np.sin(y)*1.56],-1)*size*np.where(np.arange(9)[:,None]%2,.31,1.)
  for sign in [-1,1]:disk(material,mm(vec(p)+X*sign*size*.32),mm(ringp[:-1]),sign*X)
 def vessel(c,knots,count=18,steps=2):
  # z, x shift, lateral sweep, forward radius, lateral radius
  path=spline(knots,steps);z,x,y,a,b=[i[:,None] for i in path.T]
  t=np.linspace(-pi,pi,count+1)[None,:]
  p=np.stack([x+a*np.cos(t),y+b*np.sin(t),z+0*t],axis=-1)
  normal=unit(np.cross(np.stack([-a*np.sin(t),b*np.cos(t),z*0+t*0],axis=-1),np.gradient(p,axis=0)))
  tex=np.stack([t/(2*pi)+.5+z*0,(z-z.min())/np.ptp(z)+t*0],-1)
  grid(c,mm(p),normal,tex)
  for j in (0,-1):disk(c,mm(p[j,:-1].mean(0)),mm(p[j,:-1]),Z*(1 if j else -1))
  return path
 def osc(k,axis,ts):spin(k,axis,[(t*cycle,v) for t,v in ts])
 new('Root')
 # Small belled coat with an irregular petalled hem. The heart doubles as FX origin.
 vessel(coat,[(6.44,-.31,0,.39,.61),(6.60,-.28,0,.89,1.46),(7.18,-.19,0,1.,1.36),
       (8.40,-.09,.02,.76,.87),(9.17,.04,.02,.73,.82),(10.36,.13,0,.90,1.12),
       (11.02,.13,0,.82,1.31),(11.47,.15,0,.65,.98),(11.81,.18,0,.47,.52),(12.41,.22,0,.39,.44)],14)
 for side in (-1,1):
  line(limb,[(.20,.26*side,9.46),(.20,.70*side,8.24),(.02,1.04*side,7.08),(-.26,1.80*side,6.23),(-.62,2.10*side,6.15)],
       [.09,.25,.40,.21,.035],7,2,X)
  line(edge,[(.36,.68*side,8.54),(.47,.93*side,7.56),(.19,1.45*side,6.68),(-.06,1.87*side,6.36)],
      [.038,.088,.066,.029],5,2,X)
 # Luminous mantle fan, with a fluted overlapping row of gold-edged scales.
 def blade(c,spine,width,up,camber=.08,n=8):
  q=spline(spine,3)
  f=np.linspace(0.,1.,len(q))
  off=unit(np.cross(np.gradient(q,axis=0),up))
  u=np.linspace(-1,1,5)
  ww=width*np.maximum(.032,np.sin(f*pi)**.74)
  g=q[:,None,:]+off[:,None,:]*ww[:,None,None]*u[None,:,None]+camber*up*(np.sin(f*pi)[:,None,None]*(1-u*u)[None,:,None])
  ns=unit(np.cross(np.gradient(g,axis=1),np.gradient(g,axis=0)))
  ns*=np.sign(np.sum(ns*up,axis=-1,keepdims=True)+.00001)
  grid(c,mm(g),ns,np.stack(np.meshgrid((u+1)*.5,f),axis=-1))
  DOUBLE.add(c)
  return g
 # Petals are warm at the core and cooler at the hem.
 for s in [-1,1]:
  for j in [1,0]:
   offset=j*.36
   def sweep(x,y,z):return [x-offset,(y+j*.47)*s,z+.25*j]
   g=blade(accent if j else limb,[sweep(.65,.05,8.57),sweep(.77,.41,7.87),sweep(.706,.74,7.16),sweep(.485,1.18,6.53),sweep(.365,1.56,6.17)],.37 if j else .416,X,.113)
   line(edge,g[:,s*2+2],.024,5,1,X)
   if not j:line(edge,g[2:-1,2],.021,4,1,X)
  # Mantle collar.
  g=blade(trim,[(.42,.083*s,11.83),(.66,.76*s,11.55),(.70,1.36*s,11.32),(.39,1.84*s,11.17),(.26,2.015*s,11.35)],.225,X,.16)
  line(edge,g[:,2],np.linspace(.06,.022,len(g)),5,1,X)
  line(limb,g[:,2-2*s],.047,5,1,X)
  line(edge,[(.54,.26*s,11.75),(.95,.32*s,11.17),(1.02,.25*s,10.94),(1.07,0,10.79)],.034,5,2,X)
  line(trim,[(.728,0,8.48),(.61,.657*s,8.66),(.21,.908*s,8.88),(-.312,.81*s,8.89),(-.786,.09*s,8.92)],.085,6,2,Z)
  line(edge,[(.81,0,8.47),(.68,.68*s,8.62),(.20,.99*s,8.86),(-.32,.908*s,8.89),(-.84,.05*s,8.91)],.031,5,2,Z)
 glint((.885,0,8.465),.155)
 # Pendant above the heart. Darker setting preserves the star after tonemapping.
 orb(trim,(1.019,0,10.28),(.14,.448,.561),12,6)
 for s in [-1,1]:
  line(edge,[(1.078,0.,10.988),(1.093,.378*s,10.53),(1.124,.478*s,10.28),(1.108,.36*s,9.969),(1.041,0.,9.572)],.04,5,2,X)
  orb(fire,(1.052,.564*s,10.26),.054,7,4)
 glint((1.217,0,10.292),.381 if hero else .322)
 glint((1.05,0,9.435),.082,edge)
 hook('Glow',mm([1.046,0,10.3]),'Root')
 if red:hook('Flyer',mm([.91,0,9.02]),'Root')
 if hero:hook('Pin',mm([1.1,0,10.28]),'Root')
 # Face and rising taper are one continuous volume.
 new('Head',mm((.18,0,12.1)),'Root')
 path=[(11.92,.18,0,.39,.55),(12.24,.30,0,1.43,1.66),(12.91,.36,0,2.27,2.56),
       (13.83,.34,0,2.80,3.04),(14.85,.245,0,2.98,3.18),(15.79,.012,0,2.83,3.04),
       (16.74,-.13,0,2.44,2.53),(17.55,-.30,.21,1.81,1.91)]
 tip={'First':[(-.65,.52,1.21),(-.93,.79,.82),(-1.35,.63,.47),(-1.64,.15,.22),(-1.85,-.17,.052)],
      'Gold':[(-.55,-.37,1.21),(-.8,-.8,.77),(-1.12,-.74,.45),(-1.54,-.38,.24),(-1.81,.35,.048)],
      'Violet':[(-.62,.87,1.28),(-.76,1.25,.79),(-1.13,1.03,.45),(-1.46,.28,.25),(-1.7,.11,.045)],
      'Red':[(-.57,.77,1.3),(-.96,1.27,.79),(-1.36,1.77,.47),(-1.7,1.88,.29),(-2.1,1.65,.045)]}[family]
 path+=list((z,x,y,r*.94,r) for z,(x,y,r) in zip((18.43,19.18,19.91,20.63,21.32),tip))
 rings=vessel(face,path,44,3)
 def front(y,z,offset=.022):
  x,dy,a,b=(np.interp(z,rings[:,0],v) for v in rings[:,1:].T)
  return [x+a*np.sqrt(np.maximum(0,1-((y-dy)/b)**2))+offset,y,z]
 # Two independently animated eyes. The eyelids retract towards the facial surface.
 for s in [-1,1]:
  yc=1.19*s;zc=14.81
  key='Eye_'+('L' if s==1 else 'R')
  new(key,mm(front(yc,zc,.05)),'Head')
  def iris(t,u):
   if red:
    y=yc+.661*s*t
    z=zc+.292*t+(.088 if s>0 else -.018)+.152*np.sin(pi*(t+1)*.5)+u*(.335 if u>0 else .456)*math.sqrt(max(0,1-t*t))-.127
    if u>0:z-=.10*u*(1-t*t)
   else:
    y=yc+.471*t
    z=zc+u*(.616 if not purple else .57)*math.sqrt(max(0,1-t*t))
   return vec(front(y,z,.048+.15*(1-t*t)*(1-u*u)))
  T=np.sin(np.linspace(-pi/2,pi/2,21));U=np.linspace(-1,1,11)
  lid=vec([[iris(i,j) for i in T] for j in U])
  norm=np.cross(np.gradient(lid,axis=1),np.gradient(lid,axis=0))* (s if red else 1)
  grid(iris_mat,mm(lid),norm,np.stack(np.meshgrid((T+1)/2,(U+1)/2),axis=-1))
  line(ink,lid[-1,:],.036+.041*np.cos(T*pi*.5),5,1,X)
  line(ink,lid[0,:],.028,5,1,X)
  centre=iris(-.197*(s if red else 1),.272 if red else .354)
  orb(fire,centre,[.061,.11,.114],10,5)
  orb(edge,iris(.30*(s if red else 1),-.394),[.04,.056,.061],6,4)
  if not red:orb(fire,iris(-.50,.088),[.033,.041,.046],6,3)
  # Local scale is in the exporter's Y-up coordinate system.
  t={'First':.51,'Gold':.24,'Violet':.67,'Red':.39}[family]
  if not red or s>0:
   f=.074/cycle
   anim=[(0,1),(t-f,1),(t-f*.5,.72),(t,.069),(t+.30*f,.058),(t+.87*f,.49),(t+1.44*f,1),(1,1)]
  else:anim=[(0,1),(t-.06,1),(t,.81),(t+.112,1),(1,1)]
  CLIPS[key,'scale']=[(v*cycle,[1.,y,1.]) for v,y in anim]
  move(key,[(v*cycle,mm([.07*(1-y)-.42*max(0,1-y/.37),0.,-.008*(1-y)])) for v,y in anim])
  if not red or s>0:
   # At closure the glints pass below the surface and a smiling arc takes over.
   lidname='Lid_'+('L' if s==1 else 'R')
   new(lidname,mm(front(yc,zc)),'Head')
   t0=np.linspace(-1,1,13)
   arc=[front(yc+s*i*(.59 if red else .497),zc+(.138*i if red else 0)+(.10-.176*i*i),-.247) for i in t0]
   line(ink,arc,.036+.054*(1-t0**2),7,1,X)
   move(lidname,[(v*cycle,mm([.348*min(1,max(0,(.62-y)/.39)),0.,0.])) for v,y in anim])
  resume('Head')
  for j,(ey,ez,r) in enumerate([(1.54,13.98,.067),(1.79,14.115,.065),(2.02,14.04,.045),(1.89,13.882,.035)]):
   pos=front(ey*s,ez,.038)
   if j==1:glint(pos,.103,edge)
   else:orb(edge,pos,[.05,r,r],7,4)
 if red:
  sm=[(-.96,13.79),(-.65,13.65),(-.21,13.588),(.28,13.616),(.70,13.79),(1.07,14.11),(1.14,14.27)]
 elif purple:
  sm=[(-.63,13.74),(-.37,13.56),(0,13.48),(.37,13.56),(.63,13.74)]
 else:sm=[(-.77,13.77),(-.55,13.53),(0,13.36),(.5,13.5),(.77,13.79)]
 line(ink,[front(a,b,.07) for a,b in sm],[.059]+[.124 if red else .11]*(len(sm)-2)+[.054],7,3,X)
 if red:
  line(ink,[front(y,z,.074) for y,z in ((.932,14.213),(1.12,14.166),(1.324,14.1))],[.035,.091,.033],6,3,X)
 if gold:
  # A tiny dark crescent behind the smile for the laughing guide.
  line(ink,[front(a,b,.073) for a,b in [(-.69,13.68),(0,13.58),(.66,13.69)]],[.05,.23,.047],7,4,X)
 # Thin sweeps in the flame. Lateral locks move separately from the head.
 for s in (-1,1):
  key='Flare_'+('L' if s==1 else 'R')
  new(key,mm((-.10,s*2.44,15.33)),'Head')
  a=1 if s==1 else -1
  h=1.27 if red else (.18 if not purple else -.15)
  line(limb,[(-.22,s*2.35,14.87),(-.19,s*2.58,15.7),(-.28,s*2.67,16.63),(-.55,s*2.40,17.54),(-.87,s*2.24,18.11+h*.46),(-1.33,s*(2.68 if red else 2.55),18.83+h+.48*a)],
      [.37,.56,.48,.35,.21,.031],9,3,X)
  line(edge,[(-.12,s*2.96,15.55),(-.14,s*3.19,16.62),(-.48,s*2.92,17.41),(-.72,s*2.86,18.15+.44*a)],
      [.029,.084,.053,.023],5,3,X)
  line(accent,[(.20,s*2.87,15.71),(.24,s*2.68,16.63),(.04,s*2.49,17.11),(-.37,s*2.23,17.65),(-.72,s*2.21,18.01+h*.24)],
      [.047,.174,.122,.079,.023],7,3,X)
  glint((-.80,s*2.97,18.68+.44*a),.105,edge)
  glint((-.82,s*3.14,19.18+.44*a),.061,fire,False)
  osc(key,X,[(0,0),(.17,6*s),(.38,-5*s),(.61,3*s),(.82,-4*s),(1,0)])
  resume('Head')
  # Raised flame filaments sit on the cheeks' outer edge, leaving the eyes clear.
  for j in range(2):
   yz=[(s*(2.94-.23*j),15.29+.19*j),(s*(2.40-.24*j),16.16+.18*j),
       (s*(1.49-.14*j),16.91+.275*j),(s*.81+.16,17.81+.244*j),
       (.40*s+tip[0][1],18.43),(.23*s+tip[1][1],19.18),(.166*s+tip[2][1],19.91)]
   coords=spline(yz,4)
   line(edge if j==0 else limb,[front(a,b,.028) for a,b in coords],
       .025+(.046 if j==0 else .065)*np.sin(np.linspace(0,pi,len(coords)))**1.8,5,1,X)
 new('Crown',mm([-1.77,tip[-1][1],21.24]),'Head')
 glint((-1.95,tip[-1][1]-.07,22.14),.232,fire)
 glint((-1.7,-1.21,20.47),.14,edge,False)
 glint((-1.72,1.19,20.96),.085,fire)
 move('Crown',[(v*cycle,mm((-.13*sin(2*pi*v),.21*sin(4*pi*v),.30*sin(pi*v)**2))) for v in np.linspace(0,1,17)])
 grow('Crown',[(t*cycle,r) for t,r in [(0,1),(.20,.81),(.46,1.11),(.72,.96),(1,1)]])
 osc('Head',X,[(0,0),(.22,-7 if red else 6),(.52,-1),(.73,5 if red else -4),(1,0)])
 # A scalloped cuff wraps the forearm or ankle. Each sepal sweeps
 # back over the limb, so gestures leave a clear palm silhouette.
 def calyx(center,d,r,axis=X):
  b=unit(np.cross(axis,d))
  a=unit(np.cross(d,b))
  def pt(t,x,y):return center+r*(t*d+x*a+y*b)
  line(trim,[pt(-.43,0,0),pt(-.10,0,0),pt(.15,0,0)],r*vec([1.22,1.27,1.1]),10,1,a)
  line(edge,[pt(-.17,0,0),pt(.013,0,0)],r*vec([1.29,1.20]),10,1,a)
  for k in range(5):
   q=k*2*pi/5
   u=cos(q)*a+sin(q)*b
   v=-sin(q)*a+cos(q)*b
   def petal(t,h):return center+r*(d*t+h*u+.17*t*v)
   line(edge if k%2 else accent,
        [petal(-.18,.82),petal(-.79,1.09),petal(-1.53,1.22),petal(-2.37 if k%2 else -1.96,1.34)],
        r*vec([.36,.43,.30,.085]),6,1,v)
  glint(pt(-.5,1.55,0),r*.46,fire)
 # Dimensions are offsets from the centreline, written for +Y, then mirrored.
 gestures={
 'First':(((.42,3.42,10.26),(.94,5.69,10.56)), ((.05,3.63,10.94),(.73,5.08,12.74))),
 'Violet':(((.06,3.32,10.18),(.45,5.08,8.63)), ((.59,3.07,9.79),(1.03,5.26,9.38))),
 'Gold':(((.08,3.41,11.41),(.52,4.77,13.22)), ((.17,3.45,10.83),(.49,5.64,10.96))),
 'Red':(((.56,3.58,9.52),(.88,2.06,8.34)), ((.31,3.30,10.56),(.99,4.34,12.41)))}
 for s,key in ((-1,'R'),(1,'L')):
  def mirror(a):return vec(a)*[1,s,1]
  shoulder=mirror((.08,1.14,11.07))
  elbow,wrist=map(mirror,gestures[family][int(s>0)])
  upper,lower,hand=['%s_%s'%(a,key) for a in ('Arm','Forearm','Hand')]
  new(upper,mm(shoulder),'Root')
  arm=elbow-shoulder
  fore=wrist-elbow
  elbow_tan=unit(unit(arm)+unit(fore))
  line(limb,[shoulder-.084*arm,shoulder+.12*arm,shoulder+.51*arm-Z*.083,
       elbow-unit(arm)*.48,elbow-elbow_tan*.15,elbow],
       [.332,.39,.314,.272,.266,.263],8,2,X)
  orb(limb,elbow,.265,9,5)
  new(lower,mm(elbow),upper)
  line(limb,[elbow,elbow+elbow_tan*.15,elbow+fore*.25,elbow+.58*fore,elbow+.88*fore,wrist],
     [.261,.273,.293,.241,.184,.177],8,2,X)
  calyx(wrist-.147*unit(fore),unit(fore),.201)
  new(hand,mm(wrist),lower)
  wave=(s>0) if not gold else s<0
  d=unit(fore+vec([.18,.14*s,.54]))
  resting=red and s<0
  if resting:d=unit([-.07,.94,-.12])
  perp=unit(np.cross(X,d))*s
  out=unit(np.cross(d,perp))*s
  end=wrist+d*.99
  # The palm, seen broadside, tapers naturally at the wrist and knuckles.
  def palm(t,w=0,z=0):return wrist+d*t+perp*w+out*z
  rings=vec([(-.12,.142,.126),(.022,.173,.154),(.21,.268,.165),
            (.38,.319,.155),(.526,.322,.129),(.596,.253,.091),(.622,.101,.047)])
  angle=np.linspace(0,2*pi,11)[None,:,None]
  offsets=rings[:,None,1:2]*np.cos(angle)*perp+rings[:,None,2:3]*np.sin(angle)*out
  palm_pts=wrist+rings[:,None,0:1]*d+offsets
  grad=unit(np.cross(np.gradient(palm_pts,axis=1),np.gradient(palm_pts,axis=0)))*s
  grid(edge,mm(palm_pts),grad,np.stack(np.meshgrid(np.linspace(0,1,11),np.linspace(0,1,len(rings))),axis=-1))
  for j,sign in [(0,-1),(-1,1)]:
   disk(edge,mm(palm(rings[j,0])),mm(palm_pts[j,:-1]),d*sign)
  # Four relaxed rays, with a shorter little finger and separately opposed thumb.
  for j,(start,spread,long) in enumerate(((.233,.244,.621),(.08,.056,.706),(-.078,-.119,.637),(-.228,-.285,.502))):
   length=long*(.76 if resting else (1. if wave else .93))
   shift=spread*(.60 if resting else (1. if wave else .79))
   bend=.24 if resting else (.086 if wave else .141)
   def digit(t):return palm(.46+length*t,start+shift*t,bend*t*t-.036*t+.015)
   line(edge,[digit(v) for v in (0,.21,.55,.83,.959,1.02)],
        vec([.097,.094,.076,.069,.051,.021])*(.88 if j==3 else 1.),6,1,out)
  line(edge,[palm(.14,.147,.018),palm(.237,.277,.045),palm(.362,.405,.113),
      palm(.512,.511,.127),palm(.616,.562,.157),palm(.66,.557,.181)],
      [.107,.114,.093,.084,.056,.025],7,1,out)
  if hero:
   # Separate steering sparks can reach the grips without stretching the arms.
   if s<0:hook('Knock',mm(end),hand)
   hit='Spark_'+key
   new(hit,mm(end+.81*d),hand)
   hook('Contact_'+key,mm(end+.81*d),hit)
   glint(end+.81*d,.19 if wave else .146,fire)
  osc(upper,X,[(0,0),(.18,6*s),(.44,-4*s),(.73,(-12 if not wave else 3)*s),(1,0)])
  angles=[(0,0),(.1,12),(.24,-7),(.35,11),(.48,-5),(.71,-9),(1,0)] if wave else [(0,0),(.4,6),(.74,-7),(1,0)]
  osc(lower,X,[(t,s*v) for t,v in angles])
  osc(hand,X,[(t,1.5*s*v) for t,v in angles])
  # Weightless stride. One bent knee, relaxed calf, pointed shoes.
  bent=(s>0) if hero or purple else (s<0)
  hip=mirror((-.17,.565,7.57))
  knee=mirror((1.17 if bent else .10,1.49 if bent else .80,4.64 if bent else 4.31))
  ankle=mirror((-1.22 if bent else -.42,2.42 if bent else 1.26,2.44 if bent else (.9445 if s<0 else .9292)))
  thigh,calf=['%s_%s'%(a,key) for a in ('Thigh','Shin')]
  new(thigh,mm(hip),'Root')
  line(limb,[hip,hip*.69+knee*.31+X*.079,knee*.67+hip*.33+X*.041,knee+Z*.28,knee],
      [.476,.461,.364,.318,.296],8,2,Y)
  orb(limb,knee,.298,9,5)
  new(calf,mm(knee),thigh)
  shin=ankle-knee
  line(limb,[knee,knee+.16*shin-X*.072,knee+.34*shin-X*.153,
         knee+.69*shin-X*.077,ankle-.13*shin,ankle],
      [.286,.323,.354,.248,.207,.184],8,2,Y)
  calyx(ankle-.175*unit(shin),unit(shin),.225)
  # Weightless little slippers with a gently lifted toe and a fine gilt vamp.
  def sole(x,y,z):return ankle+mirror((x,y,z))
  line(accent,[sole(0,0,.098),sole(-.042,.029,-.194),sole(.074,.118,-.422),
      sole(.40,.305,-.627),sole(.749,.515,-.734),sole(1.034,.689,-.717),
      sole(1.183,.775,-.598)],[.194,.258,.303,.275,.181,.093,.042],9,2,Y)
  line(edge,[sole(.176,0,-.017),sole(.25,.104,-.208),sole(.433,.28,-.337),
      sole(.72,.488,-.514),sole(1.013,.679,-.638),sole(1.176,.769,-.607)],
      [.043,.078,.101,.084,.052,.037],7,2,Y)
  line(edge,[sole(-.237,.009,-.093),sole(-.247,.108,-.343),sole(.075,.320,-.63),
      sole(.43,.487,-.823),sole(.835,.665,-.839),sole(1.162,.774,-.617)],
      [.023,.041,.057,.061,.049,.025],6,2,Y)
  glint(sole(.428,.252,-.249),.117,fire)
  osc(thigh,Y,[(0,0),(.24,(-8 if bent else 8)),(.52,0),(.81,(5 if bent else -5)),(1,0)])
  osc(calf,Y,[(0,0),(.34,12 if bent else -6),(.73,-9 if bent else 9),(1,0)])
 # The upper and lower cells are curved translucent leaves with a tapered leading
 # edge. Coordinates are written as a curved centre line and radii in mm.
 wings={
 'First':(((1,10.83,.09),(4.2,13.6,1.21),(7.45,16.26,2.03),(10.22,17.86,1.52),(11.65,18.75,.035)),
           ((1.06,10.63,.09),(3.97,10.26,.79),(6.97,9.08,1.58),(8.21,8.32,1.12),(8.96,7.59,.04))),
 'Gold':(((1,10.77,.09),(4.01,13.35,1.38),(7.18,15.36,1.84),(9.93,16.65,1.48),(11.07,17.06,.035)),
           ((1,10.54,.09),(3.71,10.17,.96),(6.21,8.55,1.61),(7.21,7.37,.90),(7.56,6.66,.04))),
 'Violet':(((1,10.77,.09),(3.53,13.57,1.02),(6.15,16.26,1.75),(8.80,18.8,1.31),(10.02,20.48,.035)),
           ((1,10.54,.09),(3.84,10.21,1.06),(6.22,9.06,1.61),(7.9,7.56,.93),(9.33,5.31,.04))),
 'Red':(((1,10.77,.09),(4.24,13.34,1.01),(7.03,15.51,1.56),(9.53,16.75,1.03),(11.05,18.84,.035)),
           ((1,10.38,.09),(3.89,10.53,.86),(6.22,9.62,1.39),(7.74,9.28,.77),(9.78,9.36,.04)))}
 for s,key in ((1,'L'),(-1,'R')):
  wing='Fin_'+key
  new(wing,mm([-.54,s*.64,10.86]),'Root')
  for small,curve in enumerate(wings[family]):
   path=spline(curve,6)
   normal=unit(np.gradient(path[:,:2],axis=0))
   nY,nZ=-normal[:,1],normal[:,0]
   def wing_at(t,q):
    f=np.linspace(0,1,len(path))
    u,v,w=[np.interp(t,f,x) for x in path.T]
    z=v+q*w*np.interp(t,f,nZ)
    y=s*(u+q*w*np.interp(t,f,nY))
    x=-.72-t*(2.34 if small else 3.75)+.31*(1-q*q)*np.sin(pi*t)-.15*q
    return np.stack((x,y,z),axis=-1)
   T,Q=np.meshgrid(np.linspace(0,1,25),np.linspace(-1,1,7),indexing='ij')
   surface=wing_at(T,Q)
   norm=unit(np.cross(np.gradient(surface,axis=0),np.gradient(surface,axis=1)))*s
   grid(membrane,mm(surface),norm,np.stack((T,(Q+1)/2),axis=-1))
   for sign in [-1,1]:
    T=np.linspace(0,1,25)
    rad=.033+.031*np.sin(T*pi)+.027*(1-T)
    line(limb if sign<0 else edge,wing_at(T,sign),rad*(.80 if small else .93),5,1,X)
   T=np.linspace(.02,.99,13)
   line(limb,wing_at(T,-.36*np.sin(T*pi)),np.linspace(.067,.027,len(T)),4,1,X)
   for offset,stop,side in [(.12,.64,1),(.33,.83,1),(.51,.91,-1)]:
    if small and offset==.12:continue
    T=np.linspace(offset,stop,7);q=np.linspace(0,1,len(T))**1.62
    line(edge,wing_at(T,(-.36*np.sin(T*pi))*(1-q)+q*side),np.linspace(.033,.022,len(T)),4,1,X)
   for t,q,size in [(.637,.33,.153),(.704,.58,.077),(.802,.17,.092),(.83,-.57,.18)]:
    if small and t<.79:continue
    glint(wing_at(t,q)+X*.10,size*.80 if small else size,edge,False)
   glint(wing_at(.998,0),.141 if small else .219,fire)
   line(limb,[(-.48,s*.48,10.89),wing_at(.061,.22),wing_at(.21,.33)],[.15,.117,.048],6,2,X)
  # Keep sparkle density low. A distinct silhouette even with post-processing off.
  for y,z,r in [(7.24,18.78,.15),(10.46,13.40,.208),(10.92,14.23,.091),(6.17,6.06,.143)]:
   glint((-1.7,y*s,z+(.54 if s==1 else -.84)),r,edge,r>.14)
  beats=4 if hero else (5 if purple else (4 if red else 4))
  samples=np.arange(beats*8+1)/(beats*8)
  spin(wing,Z,[(cycle*t,s*(18*sin(2*pi*beats*t)+5*(1-cos(2*pi*beats*t)))) for t in samples])
 ts=np.linspace(0,1,25)
 move('Root',[(t*cycle,mm((.73*(cos(2*pi*t)-1),(.68 if red else 1.17)*sin(t*2*pi),2.07*sin(t*pi)**2+.17*sin(t*4*pi)))) for t in ts])
 spin('Root',X,[(cycle*t,(9 if red else 4.2)*sin(t*2*pi)) for t in ts])
def Ember1001():pixie('First')
def EmberGold():pixie('Gold')
def EmberViolet():pixie('Violet')
def BotRed():pixie('Red')
