"""Separate one-material meshes for a distant crowd of flying pixies.
Use as instanced meshes or Niagara mesh particles. The pivot stays at Root.
"""
from export import *
from glints import palette, rgb
def low(family,scale):
 clear()
 new('Root')
 a=rgb(palette[family][0])
 linear=np.where(a<.04045,a/12.92,((a+.055)/1.055)**2.4)
 m=mat('Wisp_'+family+'_Distant',palette[family][0],0,.91,'',tuple(linear*2.57))
 def mm(x):return vec(x)*scale*.001
 # Six-sided faceted volume with a bright core, a slim tail and a flame tip.
 w=1 if family!='Gold' else -1
 rings=vec([(0,0,.28,.12),(-.15,0,6.3,1.15),(.12,0,11.7,1.64),
            (.35,0,14.24,3.14),(.24,0,16.34,2.71),(-.63,w*.4,18.43,1.25),
            (-1.41,w*(1.57 if family=='Red' else .35),21.95,.052)])
 t=np.linspace(-pi,pi,7)[None,:]
 pts=rings[:,None,:3]+rings[:,None,3:4]*np.stack((np.cos(t)*.92,np.sin(t),0*t),-1)
 ns=unit(np.cross(np.stack([-.92*np.sin(t),np.cos(t),0*t],-1),np.gradient(pts,axis=0)))
 grid(m,mm(pts),ns,np.stack(np.meshgrid(np.linspace(0.,1.,7),np.linspace(0.,1.,len(rings))),axis=-1))
 for i in [0,-1]:disk(m,mm(pts[i,:-1].mean(0)),mm(pts[i,:-1]),Z*(1 if i else -1))
 # Tapered solid blades keep some of the wing profile in a 3/4 view.
 for sign in (-1,1):
  for small in [False,True]:
   top={'Red':18.84,'Gold':17.06,'Violet':20.48,'First':18.75}[family]
   end={'Red':9.36,'Gold':6.66,'Violet':5.31,'First':7.59}[family]
   a=vec([-.49,.7*sign,10.84])
   b=vec([-2.55,sign*8.35,end]) if small else vec([-4.15,sign*(10.03 if family=='Violet' else 11.),top])
   d=b-a;u=unit(np.cross(d,X))*(.63 if small else .90)
   centre=a+.61*d
   edge=mm([a,centre-u,b,centre+u])
   for k in (-1,1):disk(m,mm(centre+X*.32*k),edge,X*k)
 finish();fix(M)
def build(folder):
 folder.mkdir(exist_ok=False,parents=True)
 for key,family,scale in [('Ember1001','First',1.543),('EmberGold','Gold',.9465),('EmberViolet','Violet',.946),('BotRed','Red',1.119)]:
  low(family,scale)
  assert tris(M)==116
  export(folder/('SM_'+key+'_Far.glb'),mode='Single')
if __name__=='__main__':
 build(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent.parent/'RebuiltSwarm')
