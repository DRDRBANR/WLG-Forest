"""Down, contour vanes and folded primaries. Texture space is glTF, +Y follows increasing V."""
from base import *
def write_maps(prefix,base,h,rough,gain):
 def pack(f,a): Image.fromarray(np.uint8(np.clip(a*255+.5,0,255))).save(TEX/(prefix+f+'.png'))
 if base.ndim==2:base=np.repeat(base[...,None],3,axis=-1)
 Image.fromarray(np.uint8(np.clip(base*255+.5,0,255))).save(TEX/(prefix+'_Color.jpg'),quality=96,subsampling=0)
 du,dv=[(np.roll(h,1,axis=i)-np.roll(h,-1,axis=i))*gain for i in [1,0]]
 pack('_N',.5+.5*unit(np.stack([du,dv,np.ones_like(du)],-1)))
 pack('_ORM',np.stack((rough*0+1,rough,rough*0+1),-1))

def textures():
 rng=np.random.default_rng(2983)
 w=768;h=512
 v,u=(np.indices((h,w))+.5)/np.array([h,w])[:,None,None]
 def wave(u,v,k=20):
  return np.sin(2*pi*(k*u+np.sin(2*pi*(3*u+v))*.54+.14*np.sin(2*pi*(8*u+3*v))))
 # Tiny down tufts, offset courses. V climbs from the belly to the crown.
 t=2*pi
 noise=rng.standard_normal(u.shape)
 tufts=np.zeros_like(u);shade=np.zeros_like(u);grain=np.zeros_like(u)
 for j in range(-2,8):
  x=11*u+.47*(j%8)+.04*np.sin(t*(v*2+u*3+j/8))+.21*np.sin(t*(v*1+u*2))
  idx=np.floor(x);code=np.cos(t*((idx%11)*3/11+(j%8)*3/8))
  x=(x-idx)*2-1
  y=v*8-j-.12*code
  f=y-(.41*x*x+.155*abs(x))+.024*noise+.055*np.sin(x*14+code*7)
  fil=wave(x*.5+.14*x*y+.12*x*np.cos(t*u)+.002*noise,y*.11+code,21)
  mask=(np.clip(f*6+.6,0,1)*np.clip((1.84-y)*2,0,1)*np.clip((1-abs(x))*5,0,1))
  strength=.39*np.clip(1-abs(x)**1.2,0,1)+.52*np.exp(-abs(f)*3)
  val=(.64+strength*.7+.09*code+.09*fil-.19*np.exp(-((f+.012)*11)**2)+.12*np.exp(-((f-.13)*11)**2))
  tufts=tufts*(1-mask)+mask*(strength+.05*fil+.085*np.exp(-(x*17)**2))
  shade=shade*(1-mask)+mask*(val-.77)
  grain=grain*(1-mask)+mask*fil
 fil2=wave(u+.01*np.sin(t*(2*u+v))+.001*np.sin(t*(13*u+v*6)),v,151)
 bc=.775+shade*.8+.042*noise+.044*fil2
 write_maps('Plume_Down',bc,tufts+.017*noise+.032*fil2,.87-.16*grain+.032*noise,1.38)
 face=.856+shade*.47+.028*noise+.066*fil2
 Image.fromarray(np.uint8(np.clip(face*255+.5,0,255))).convert('RGB').save(TEX/'Plume_Small.jpg',quality=94)
 # An individual feather, mapped lengthwise from the quill towards the rounded end.
 w=384;h=768
 v,u=(np.indices((h,w))+.5)/np.array([h,w])[:,None,None]
 x=2*u-1;ab=abs(x);noise=rng.standard_normal(x.shape)
 t0=v-.23*ab-.024*x*x+.004*np.sin(18*x+11*v)+.0035*np.sin(37*v+6*x)
 rake=t0*94+.06*np.sin(20*v+15*x)+.026*noise+.17*np.sin(7*v-2*x)
 barbs=np.cos(2*pi*rake)+.3*np.sin(2*pi*rake*2)
 fray=np.clip((ab-.25)*1.38,0,1)*np.minimum(1,np.maximum(0,np.sin(2*pi*t0*14+.3*np.sin(17*x))-.83)*9)
 stem=np.exp(-sq(x/(.013+.026*(1-v))))
 tint=.82-.11*np.sin(4*v)+.06*np.cos(6*x+5*v)+.067*barbs+.19*ab**3+.023*noise-fray*.24+.4*stem
 tint+=.1*np.exp(-sq((v-.928)*21))
 height=.39*stem+.048*barbs+.013*noise-.18*fray+.12*(1-ab)
 rough=.8+.08*barbs-.16*stem+.023*noise
 write_maps('Plume_Vane',tint,height,rough,2.8)
 # Localised indigo speculum, two softly mottled ivory borders.
 mask=np.clip((v-.405)*94,0,1)*np.clip((.865-v)*110,0,1)
 ink=np.array([.104,.127,.149])
 patch=ink+mask[...,None]*(np.array([.132,.355,.616])+.13*np.cos(8*u[...,None]+2*v[...,None])*[.22,.46,.75])
 band=np.minimum(1,np.exp(-((v-.348)*24)**4)+np.exp(-((v-.93)*25)**4))
 patch=patch*(1-band[...,None])+band[...,None]*np.array([1.06,.993,.876])
 Image.fromarray(np.uint8(np.clip((patch*tint[...,None]+stem[...,None]*.07)*255+.5,0,255))).save(TEX/'Plume_Mirror.jpg',quality=96,subsampling=0)
 w=h=192
 grain=rng.standard_normal((h,w))
 write_maps('Plume_Bill',.956+.023*grain,grain*.044,.85+.047*grain,.94)
def sq(x):return x*x
def pbr(name,tint,pattern='Down',shine=.87,scale=.75,sheen=(.095,.081,.062),img=None):
 p='Plume_'+pattern
 name=mat('Plume_'+name,tint,0,shine,img or p+'_Color.jpg')
 NORMALS[name]=(p+'_N.png',scale);ORM[name]=p+'_ORM.png'
 if sheen:SHEEN[name]=(list(sheen),.72)
 return name
flank=pbr('Oat','f4dfc0')
chest=pbr('Chestnut','955638',scale=.86)
crown=pbr('Mallard','167261',shine=.78,scale=.48,sheen=(.023,.16,.126),img='Plume_Small.jpg')
broad=pbr('Buff','d1b494')
ochre=pbr('Ochre','dab898','Vane')
sand=pbr('Sand','edd3b5','Vane')
smoke=pbr('Umber','7e6452','Vane')
ink=pbr('Raven','423c3e','Vane')
trim=pbr('Ivory','fff5e1','Vane')
indigo=pbr('Indigo','ffffff','Vane',.65,.74,(.035,.087,.198),'Plume_Mirror.jpg')
bill=pbr('Amber','ffa431','Bill',.61,.77,None)
foot=pbr('Feet','db7c2e','Bill',.79,.65,None)
def down(key,tile):
 for v in M[key].values():
  for g in v:g[:,:,6:8]*=tile

def vane(c,a,b,width,bow,normal,tilt=0.,bend=0.,fat=1.,n=8):
 # An asymmetric, cambered cross section with feather-thin edges. Profile space in mm.
 a=vec(a);b=vec(b);fwd=unit(b-a)
 e=unit(np.cross(normal,fwd));nrm=unit(np.cross(fwd,e))
 e,nrm=e*cos(tilt)+nrm*sin(tilt),nrm*cos(tilt)-e*sin(tilt)
 t=vec([0,.12,.32,.56,.76,.88,.95,.987,1])[:,None,None]
 ds=vec([.21,.68,.91,1,.942,.798,.575,.318,.084])[:,None,None]
 phi=np.linspace(0,2*pi,n+1)[None,:,None]
 u=np.cos(phi);l=np.sin(phi)
 center=a+(b-a)*t+np.sin(pi*t)*(nrm*bow+e*bend)
 surface=center+ds*(e*(u*width*(1+.13*u))+nrm*(l*fat*(width*.155+.42)-.159*width*u*u))
 deriv=np.gradient(surface,axis=0)
 # Analytic tangent along the edge, a consistent smooth frame across the seam.
 side=ds*((-l*width*(1+.26*u))*e+nrm*(u*fat*(.155*width+.42)+.318*width*u*l))
 N=unit(np.cross(side,deriv))
 uv=np.concatenate((.5+.483*u+t*0,.016+.97*t+u*0),axis=2)
 grid(c,surface*.001,N,uv)
 for i,sign in ((0,-1),(-1,1)):
  rim=surface[i,:-1]*.001;disk(c,rim.mean(0),rim,sign*fwd)
def tail():
 for j in range(-4,5):
  q=abs(j)
  vane(ink if q<=1 else (trim if q==2 else smoke),(-105,j*9,137-q*4),(-229+q*8,j*15.2,179-q*5),13.8,5-q*1.1,Z,j*.11,0,1.26)
def wing(s):
 # All vanes overlap from the elbow to the wing tip, including the white margins of the speculum.
 def pl(c,a,b,width,bow,tilt=.24,bend=2.6):
  vane(c,(a[0],a[1]*s,a[2]),(b[0],b[1]*s,b[2]),width,bow,s*Y,s*tilt,s*bend)
 for j in range(7):
  pl([smoke,ink,ink,ink,ink,smoke,smoke][j],(-26+2*j,106,85+12*j),
      (-153-9*j+max(0,j-4)*14,90+j*2,65+j*12.6),13,18,.28,-3.)
 for j in range(6):
  pl(indigo,(-15+j*5,125-j*1.5,92+13.3*j),(-145-j*5,112+j*2,65+j*14),14.1,14,.32,1.)
 for j in range(7):
  pl([ochre,ochre,smoke,ochre,ochre,ochre,smoke][j],(15+3*j,112-j*2.8,84+15.3*j),(-76-7*j,137-j*1.5,63+15.9*j),15.7,16,.28,2.7)
 for j in range(6):
  pl([sand,ochre,sand,sand,ochre,sand][j],(41+2*j,106-2.3*j,105+15.2*j),(-44-9*j,143-j*.72,72+16.4*j),16,15,.25,2.1)
 for j in range(5):
  pl([ochre,sand,sand,ochre,ochre][j],(59-j,93-j*3.3,128+13.8*j),(-14-11*j,143-1.3*j,91+j*17),16.8,13,.29,1.9)
if __name__=='__main__':textures()
