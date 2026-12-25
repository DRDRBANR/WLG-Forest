"""WLG Forest 0.1. Python >= 3.9. No dependencies or network. Metres, Z up.
Rebuilds generated GLB, mesh library and placement manifest beside this script.
All shapes below are original procedural models. No commercial content needed.
"""
from pathlib import Path
import math as m, json, struct, random
from collections import defaultdict
from functools import lru_cache

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'Data'
SEED=20261231
C=(-114,-38)
M=(108,46)
STEP=2
W,H=192,160
COLORS={
 'Powder':'c2d5eb','PackedSnow':'90afcb','Ice':'497e9a','Rime':'93bacc',
 'Bark':'533a32','PineNeedles':'183e3c','SilverFir':'245058','FreshSnow':'e0edfa',
 'RoofWood':'372937','Timber':'804d36','EndGrain':'b57a50','Frame':'392628',
 'Stone':'546174','Lamp':'ffb74c','RedPaint':'c84435','Metal':'263142'}
def clamp(t): return min(1,max(0,t))
def smooth(a,b,t):
    v=clamp((t-a)/(b-a))
    return v*v*(3-2*v)
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def unit(v):
    l=m.sqrt(dot(v,v)); return tuple(x/l for x in v)
def cross(u,v):return (u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
def curve(points,n=7):
    p=[points[0]]+points+[points[-1]]
    out=[]
    for a,b,c,d in zip(p,p[1:],p[2:],p[3:]):
        for i in range(n):
            t=i/n
            out.append(tuple(round((2*v+(-u+w)*t+(2*u-5*v+4*w-j)*t*t+(-u+3*v-3*w+j)*t**3)*.5,4) for u,v,w,j in zip(a,b,c,d)))
    return out+[points[-1]]
GO=curve([(-106,-38),(-89,-39),(-72,-29),(-76,-7),(-90,12),(-81,29),(-60,30),(-44,21),(-26,30),(-18,50),(5,58),(23,77),(47,71),(52,56),(73,48),(94,46),(100,46)])
BACK=curve([(100,46),(83,34),(79,12),(96,-8),(89,-31),(66,-39),(48,-30),(31,-38),(14,-51),(-4,-53),(-29,-44),(-48,-53),(-70,-68),(-89,-61),(-99,-46),(-106,-38)])
# Index exact centreline segments in expanding neighbourhoods.
cells=defaultdict(list)
for path in GO,BACK:
    for (x,y),(xx,yy) in zip(path,path[1:]):
        dx=xx-x;dy=yy-y
        for i in range(m.floor((min(x,xx)-15)/16),m.floor((max(x,xx)+15)/16)+1):
            for j in range(m.floor((min(y,yy)-15)/16),m.floor((max(y,yy)+15)/16)+1):
                cells[i,j].append((x,y,dx,dy,1/(dx*dx+dy*dy)))
def dist(x,y):
    best=225.
    for a,b,dx,dy,inv in cells.get((m.floor(x/16),m.floor(y/16)),()):
        u=x-a;v=y-b;t=clamp((u*dx+v*dy)*inv)
        best=min(best,(u-t*dx)**2+(v-t*dy)**2)
    return best**.5
def shore(x,y):
    return m.hypot((x-2)/48,(y+4)/34)+.052*m.sin(.116*x+.092*y)+.034*m.cos(.108*x-.143*y)
@lru_cache(None)
def elevation(x,y):
    d=dist(x,y)
    far=smooth(99,178,m.hypot(.89*x,1.26*y))
    z=2.1+.94*m.sin(.046*x-.019*y)+.83*m.cos(.074*y+.028*x)
    z+=9*smooth(34,106,x)*smooth(-50,39,y)
    z+=smooth(2,14,d)*(.65+.44*m.cos(x*.17)+.52*m.sin(y*.15-x*.13)+.18*m.sin(y*.45+x*.23))
    z+=far*(11+7*m.cos(.061*x+.053*y)+4*m.cos(.11*x-.055*y)+2*m.sin(.19*x))
    z*=smooth(1,1.6,shore(x,y))
    for (xx,yy),h in ((C,2.4),(M,10.6)):
        z=h+(z-h)*smooth(11,28,m.hypot(x-xx,y-yy))
    return round(z,5)
def ground(x,y):
    a=STEP*m.floor(x/STEP); b=STEP*m.floor(y/STEP)
    u=(x-a)/STEP;v=(y-b)/STEP
    return (elevation(a,b)*(1-u-v)+elevation(a+STEP,b)*u+elevation(a,b+STEP)*v if u+v<=1 else
        elevation(a+STEP,b+STEP)*(u+v-1)+elevation(a+STEP,b)*(1-v)+elevation(a,b+STEP)*(1-u))
def landscape(g):
    for i in range(-W,W,STEP):
        for j in range(-H,H,STEP):
            a,b,c,d=[(x,y,elevation(x,y)) for x,y in [(i,j),(i+STEP,j),(i+STEP,j+STEP),(i,j+STEP)]]
            for f in [(a,b,d),(b,c,d)]:
                x,y=[sum(v)/3 for v in list(zip(*f))[:2]]
                k=shore(x,y)
                mat='Ice' if k<.962 else 'Rime' if k<1.035 else 'PackedSnow' if dist(x,y)<1.78 else 'Powder'
                g.tri(mat,*f)
class Mesh:
    def __init__(self):self.f=defaultdict(list)
    def tri(self,k,a,b,c):self.f[k].append((a,b,c))
    def quad(self,k,a,b,c,d):self.tri(k,a,b,c);self.tri(k,a,c,d)
    def box(self,k,o,size,tilt=0):
        c,s=m.cos(tilt),m.sin(tilt)
        p=[(o[0]+u*size[0]/2,o[1]+(v*c*size[1]-w*s*size[2])/2,o[2]+(w*c*size[2]+v*s*size[1])/2) for w in (-1,1) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        for i in range(4):self.quad(k,p[i],p[(i+1)%4],p[(i+1)%4+4],p[i+4])
        self.quad(k,p[3],p[2],p[1],p[0]);self.quad(k,*p[4:])
    def rod(self,k,p,q,r,R=None,n=7,caps=True):
        if R is None:R=r
        v=unit(sub(q,p));t=unit(cross(v,(0,0,1) if abs(v[2])<.9 else (0,1,0)));b=cross(v,t)
        def ring(o,r):
            return [tuple(o[j]+r*(t[j]*m.cos(i*m.tau/n)+b[j]*m.sin(i*m.tau/n)) for j in range(3)) for i in range(n)]
        lo,hi=ring(p,r),ring(q,R)
        for i in range(n):
            self.quad(k,lo[i-1],lo[i],hi[i],hi[i-1])
            if caps:self.tri(k,hi[i-1],hi[i],q);self.tri(k,lo[i],lo[i-1],p)
def evergreen(g,kind,seed):
    r=random.Random(seed); pine=kind.startswith('Pine');far='Distant' in kind
    h=r.uniform(12.8,16.3) if pine else r.uniform(9.8,13.8)
    width=r.uniform(1.63,2.25)
    g.rod('Bark',(0,0,-.55),(0,0,h*.975),h*.015,.035,6,False)
    levels=6 if far else (8 if pine else 10)
    bottom=.36 if pine else .106
    for i in range(levels):
        v=i/(levels-1)
        z=h*(bottom+(.90-bottom)*v)
        radius=width*(1-.79*v**1.8 if pine else 1-.76*v)*r.uniform(.86,1.1)
        dz=(h-z) if i==levels-1 else h*(1-bottom)/levels*1.98
        k='PineNeedles' if seed%2 else 'SilverFir'
        n=6 if far else 12
        phase=r.uniform(0,m.tau);cx=r.uniform(-.11,.11);cy=r.uniform(-.1,.1)
        # Narrow skirts plus individual boughs. Build five cross sections per
        # whorl so there are real gaps, snow above and dark needles below.
        count=(5 if pine else 6) if far else (8 if pine else 10)
        for j in range(count):
            angle=phase+m.tau*(j+r.uniform(-.17,.17))/count
            dx,dy=m.cos(angle),m.sin(angle)
            length=radius*r.uniform(.77,1.27)
            base=z+min(.62*dz,.81*length)+r.uniform(-.13,.14)
            drop=length*r.uniform(.12,.48) if pine else length*r.uniform(.31,.67)
            if i>=levels-2:drop=.30*length
            wide=length*m.pi/count*r.uniform(.66,1.18)
            def point(q,w,t):
                return (dx*q*length-dy*wide*w,dy*q*length+dx*wide*w,base-q*drop+t)
            root=point(.01,0,.03)
            l=point(.56,1,-.06)
            tip=point(1,0,-.09 if pine else -.14)
            rt=point(.56,-1,-.06)
            up=point(.42,0,.22 if pine else .27)
            down=point(.62,0,-.23)
            loop=[root,rt,tip,l]
            for a,b in zip(loop,loop[1:]+loop[:1]):
                g.tri('FreshSnow',a,b,up)
                g.tri(k,b,a,down)
            if not far:
                for direction in [-1,1]:
                    inner=point(.38,.48*direction,0)
                    outer=point(.83,1.24*direction,-.24)
                    end=point(.91,.18*direction,-.18)
                    high=point(.67,.62*direction,.01)
                    low=point(.75,.58*direction,-.31)
                    ring=[inner,end,outer] if direction==1 else [inner,outer,end]
                    for a,b in zip(ring,ring[1:]+ring[:1]):
                        g.tri('FreshSnow',a,b,high)
                        g.tri(k,b,a,low)
        # A compact green core closes the gaps around the trunk.
        radius*=.62 if pine else .74
        pts=[];snow=[];mid=[]
        for j in range(n):
            a=phase+j*m.tau/n
            d=radius*r.uniform(.8,1.18)*(.68 if j%2 else 1.)
            zz=z+r.uniform(-.22,.12)+(.19 if j%2 else 0)
            x=d*m.cos(a);y=d*m.sin(a)
            pts.append((cx+x,cy+y,zz))
            snow.append((cx+x*1.025,cy+y*1.025,zz+.12+r.random()*.14))
            mid.append((cx+.58*x,cy+.58*y,z+dz*.46+r.uniform(-.12,.12)))
        apex=(cx*.3,cy*.3,z+dz)
        for j in range(n):
            g.tri(k,pts[j],pts[j-1],(0,0,z+.19))
            g.quad(k,pts[j-1],pts[j],snow[j],snow[j-1])
            if far:g.tri('FreshSnow',snow[j-1],snow[j],apex)
            else:
                g.quad('FreshSnow',snow[j-1],snow[j],mid[j],mid[j-1])
                g.tri('FreshSnow',mid[j-1],mid[j],apex)
def hut(g,mill):
    a,b=(7.1,4.6) if mill else (4.7,3.8)
    h=4.8 if mill else 3.35
    g.box('Stone',(0,0,-.04),(2*a+.22,2*b+.2,.65))
    g.box('Timber',(0,0,h/2),(2*a,2*b,h))
    for i in (-1,1):
        for j in (-1,1):g.box('Frame',(i*a,j*b,h/2),(.27,.27,h+.08))
        g.tri('Timber',(i*a,-i*b,h),(i*a,i*b,h),(i*a,0,h+.58*b))
        for t in range(1,int(h/.32)):
            g.box('Bark',(0,i*b,.32*t),(2*a+.4,.04,.034))
            g.box('Bark',(i*a,0,.32*t),(.04,2*b+.4,.034))
        for j in [-1,0,1]:
            x=j*.63*a
            g.box('Frame',(x,i*(b+.07),1.85),(1.72,.14,1.57))
            g.box('Lamp',(x,i*(b+.15),1.85),(1.48,.04,1.31))
            g.box('Frame',(x,i*(b+.19),1.85),(.072,.055,1.31))
            g.box('Frame',(x,i*(b+.19),1.85),(1.48,.055,.075))
            g.box('FreshSnow',(x,i*(b+.2),1.07),(1.9,.37,.11))
        tilt=-i*m.atan(.58)
        for z,mt in [(.02,'RoofWood'),(.28,'FreshSnow')]:
            g.box(mt,(0,i*(b+.78)/2,h+.58*(b-.78)/2+z),(a*2+1.6,(b+.78)*m.sqrt(1+.58**2)+.18,.27),tilt)
    for i in [-1,1]:
        g.box('Frame',(a+.06,2.35*i,1.86),(.14,1.27,1.55))
        g.box('Lamp',(a+.14,2.35*i,1.86),(.05,1.05,1.28))
        g.box('Frame',(a+.19,2.35*i,1.86),(.06,.074,1.28))
        g.box('Frame',(a+.19,2.35*i,1.86),(.06,1.05,.08))
    g.box('Frame',(a+.1,0,1.4),(.18,1.64,2.47))
    g.box('RedPaint',(a+.22,0,1.37),(.1,1.36,2.28))
    g.box('Lamp',(a+.29,0,1.94),(.06,.86,.54))
    g.box('Timber',(a+.75,0,.11),(1.45,3,.34))
    g.box('Stone',(-a*.51,b*.42,h+b*.43),(.77,.85,b*.79))
    g.box('Frame',(-a*.51,b*.42,h+b*.83),(.97,1,.19))
    if mill:
        g.box('Bark',(a+.27,0,2.06),(.23,4.88,4.08))
        for i in range(-4,5):g.box('Frame',(a+.41,i*.53,2.1),(.1,.078,4.1))
        g.rod('Stone',(-4.3,-2.8,h),(-4.3,-2.8,h+6.9),.61,.39,10)
        g.rod('RedPaint',(-4.3,-2.8,h+6.16),(-4.3,-2.8,h+6.69),.55,.55,10)
def props(mesh):
    g=mesh['Marker']
    g.box('Bark',(0,0,.97),(.14,.14,2.45))
    g.box('RedPaint',(0,0,1.77),(.17,.17,.22))
    g.box('Frame',(0,0,2.22),(.43,.43,.14))
    g.box('Lamp',(0,0,2.43),(.315,.315,.35))
    g.box('Metal',(0,0,2.65),(.49,.49,.11))
    g.box('FreshSnow',(0,0,2.74),(.5,.5,.12))
    g=mesh['LogPile']
    for j in range(4):
        for i in range(6-j):
            y=(i-(5-j)/2)*.41;z=.22+j*.36
            g.rod('Bark',(-1.85,y,z),(1.85,y,z),.207,n=9)
            g.rod('EndGrain',(-1.87,y,z),(1.87,y,z),.183,n=9)
    g.box('FreshSnow',(0,0,1.56),(3.8,1.3,.14))
    # The house starts with an empty sled. All firewood is across the lake.
    g=mesh['Sled']
    for side in (-1,1):
        y=.32*side
        g.box('RedPaint',(0,y,.045),(1.72,.062,.09))
        g.rod('RedPaint',(.83,y,.045),(1.04,y,.26),.046,n=7)
        g.rod('RedPaint',(1.04,y,.26),(.92,y,.37),.046,n=7)
        for x in (-.58,.58):g.box('Frame',(x,y,.2),(.065,.065,.30))
    for x in (-.58,.58):g.box('Bark',(x,0,.33),(.11,.88,.06))
    for i in range(-2,3):g.box('EndGrain',(0,i*.16,.395),(1.68,.138,.07))
    g.rod('RedPaint',(.92,-.32,.37),(.92,.32,.37),.043,n=7)
    g=mesh['Boulder']
    g.rod('Stone',(0,0,-.6),(.2,0,.58),1.29,.89,n=7)
    g.rod('FreshSnow',(.2,0,.55),(.24,.07,.87),.97,.59,n=7)
def layout():
    rng=random.Random(SEED);objects=[]
    def place(name,x,y,yaw=0,s=1,zoff=0):
        xyz=[x,y,ground(x,y)+zoff]
        objects.append(dict(mesh=name,p=[round(q,4) for q in xyz],yaw=round(yaw,3),s=[round(q,4) for q in (s if isinstance(s,tuple) else (s,s,s))]))
    place('Ground',0,0)
    place('Cabin',*C);place('Mill',*M,180)
    for x,y in [(98,51),(103,53),(99,41)]:place('LogPile',x,y,90)
    place("Sled",-107.4,-35.1,-13)
    for path in (GO,BACK):
        run=6;side=1
        for (u,v),(x,y) in zip(path,path[1:]):
            length=m.hypot(x-u,y-v);run+=length
            if run<24:continue
            px=x+side*(y-v)/length*3.32;py=y-side*(x-u)/length*3.32
            if dist(px,py)<2.78 or min(m.dist((px,py),M),m.dist((px,py),C))<10:continue
            place('Marker',px,py);side=-side;run=0
    markers=[q['p'][:2] for q in objects if q['mesh']=='Marker']
    # Noise patches group trees of a species. Trunks use hard exclusion radii.
    grid=defaultdict(list)
    for _ in range(22000):
        x=rng.uniform(-W+2,W-2);y=rng.uniform(-H+2,H-2)
        d=dist(x,y)
        if d<4.2 or shore(x,y)<1.07 or m.dist(C,(x,y))<13 or m.dist(M,(x,y))<15:continue
        if any(m.dist((x,y),p)<2.3 for p in markers):continue
        patch=.5+.24*m.sin(.069*x+.076*y)+.19*m.cos(.172*x-.088*y)+.13*m.sin(.11*x+.21*y)
        if rng.random()>.19+.7*patch: continue
        i,j=m.floor(x/7),m.floor(y/7)
        scale=rng.uniform(.63,1.18) if rng.random()>.11 else rng.uniform(.26,.55)
        rad=(2.18+.8*(1-patch))*scale**.55
        if any((u-x)**2+(v-y)**2 < (rad+rr)**2 for ii in range(i-1,i+2) for jj in range(j-1,j+2) for u,v,rr in grid[ii,jj]):continue
        grid[i,j].append((x,y,rad))
        pine=(.56*m.sin(x*.087-y*.071)+.43*m.cos(.083*y+.025*x)+rng.uniform(-.45,.45))>.25
        far=d>13.7 and shore(x,y)>1.34 and min(m.dist(C,(x,y)),m.dist(M,(x,y)))>22
        kind=('Pine' if pine else 'Fir')+('Distant' if far else rng.choice('AB'))
        place(kind,x,y,rng.uniform(0,360),(scale,scale,scale*rng.uniform(.88,1.12)))
    for _ in range(180):
        x=rng.uniform(-145,145);y=rng.uniform(-109,109);s=rng.uniform(.3,1.22)
        if min(m.dist(C,(x,y)),m.dist(M,(x,y)))<13 or dist(x,y)<4.4 or shore(x,y)<1.05:continue
        if any(m.dist((x,y),p)<2.4 for p in markers):continue
        place('Boulder',x,y,rng.uniform(0,360),(s,s*rng.uniform(.7,1.3),s*.8))
    def view(name,x,y,z,X,Y,Z):
        return dict(name=name,pos=[x,y,round(ground(x,y)+z,3)],target=[X,Y,round(ground(X,Y)+Z,3)])
    views=[view('Porch',-90,-39,1.85,-114,-38,3.8),view('BlueIce',-43,23,2,35,-17,5),view('Mill',84,34,2.3,108,46,3.9),view('Overview',0,-125,301,0,0,0)]
    points=[[[x,y,round(ground(x,y),4)] for x,y in p] for p in (GO,BACK)]
    legs=[round(sum(m.dist(u,v) for u,v in zip(p,p[1:])),1) for p in points]
    return dict(seed=SEED,version='0.1',units='metres',axes='Z up, UE XYZ; Blender X,-Y,Z',size=[2*W,2*H],start=[-106,-38,3.8],start_yaw=-5,views=views,legs_m=legs,paths=points,objects=objects)
def linear(h):
    a=[int(h[i:i+2],16)/255 for i in [0,2,4]]
    return [round(v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4,6) for v in a]
def swap(p):return (p[0],p[2],p[1])
def glb(path,models,objs):
    b=bytearray();views=[];access=[];mats=[];meshes=[];nodes=[];names=list(models)
    doc={'asset':{'version':'2.0','generator':'WLG Forest 0.1'},'scene':0,'scenes':[{'nodes':list(range(len(objs)))}],
        'nodes':nodes,'meshes':meshes,'accessors':access,'bufferViews':views,'materials':mats}
    def add(data,target,component,typ,n,**kw):
        views.append(dict(buffer=0,byteOffset=len(b),byteLength=len(data),target=target))
        b.extend(data);b.extend(bytes(-len(b)%4))
        access.append(dict(bufferView=len(views)-1,componentType=component,type=typ,count=n,**kw));return len(access)-1
    used=list(dict.fromkeys(k for model in models.values() for k in model.f))
    for k in used:
        mat={'name':k,'pbrMetallicRoughness':dict(baseColorFactor=linear(COLORS[k])+[1.0],metallicFactor=.03,roughnessFactor=.22 if k=='Ice' else .89)}
        if k=='Lamp':mat['emissiveFactor']=[1,.39,.066]
        mats.append(mat)
    for name,g in models.items():
        prim=[]
        for k,faces in g.f.items():
            pos=bytearray();norm=bytearray();N=len(faces)*3
            lo=[1e6]*3;hi=[-1e6]*3
            for a,c,d in faces:
                n=swap(unit(cross(sub(c,a),sub(d,a))))
                norm.extend(struct.pack('<3f',*n)*3)
                for v in (a,d,c):
                    p=swap(v)
                    for j in range(3):lo[j]=min(lo[j],p[j]);hi[j]=max(hi[j],p[j])
                    pos.extend(struct.pack('<3f',*p))
            def f32(v):return list(struct.unpack('<3f',struct.pack('<3f',*v)))
            p=add(pos,34962,5126,'VEC3',N,min=f32(lo),max=f32(hi));n=add(norm,34962,5126,'VEC3',N)
            idx=add(struct.pack('<%dI'%N,*range(N)),34963,5125,'SCALAR',N)
            prim.append(dict(attributes=dict(POSITION=p,NORMAL=n),indices=idx,material=used.index(k),mode=4))
        meshes.append(dict(name=name,primitives=prim))
    counts=defaultdict(int)
    for q in objs:
        k=q['mesh'];counts[k]+=1;ang=-m.radians(q['yaw'])/2
        nodes.append(dict(name=k if counts[k]==1 else '%s_%04d'%(k,counts[k]),mesh=names.index(k),translation=swap(q['p']),scale=swap(q['s']),rotation=[0,m.sin(ang),0,m.cos(ang)]))
    doc['buffers']=[dict(byteLength=len(b))]
    meta=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    meta+=b' '*(-len(meta)%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(b),len(meta),b'JSON')+meta+struct.pack('<I4s',len(b),b'BIN\0')+b)
def main():
    (OUT/'Meshes').mkdir(parents=True,exist_ok=True)
    asset=defaultdict(Mesh)
    landscape(asset['Ground'])
    hut(asset['Cabin'],False);hut(asset['Mill'],True);props(asset)
    for i,k in enumerate(['FirA','FirB','PineA','PineB','FirDistant','PineDistant']):evergreen(asset[k],k,SEED+i)
    data=layout()
    (OUT/'placements.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    for key,g in asset.items():
        glb(OUT/'Meshes'/(key+'.glb'),{key:g},[dict(mesh=key,p=[0]*3,yaw=0,s=[1]*3)])
    glb(ROOT/'Forest.glb',asset,data['objects'])
    for k,g in asset.items():
        print(k,sum(q['mesh']==k for q in data['objects']),sum(len(f) for f in g.f.values()),'tri/mesh')
    print('Route lengths (m)',data['legs_m'])
if __name__=='__main__':main()
