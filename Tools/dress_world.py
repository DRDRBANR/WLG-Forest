"""Generate the winter understory and the traces left by people and wildlife.

Run python3 -B Tools/dress_world.py after generating the main terrain.
Reads the main manifest without modifying it. All positions are in metres,
Z up, and the meshes use the same local axes as generate.py.
"""
from collections import Counter, defaultdict
from math import atan2, cos, sin, degrees, radians, tau, hypot, floor
import json
from random import Random

import generate as base
from generate import C, M, Mesh, OUT, dist, glb, ground, shore
from check import read

SEED = base.SEED + 82


def polar(p, angle, reach, dz=0.0):
    return p[0]+reach*cos(angle), p[1]+reach*sin(angle), p[2]+dz


def bulb(g, mat, p, a, b, h):
    # A small octahedral berry or a bent seed head.
    x,y,z = p
    rim = [(x+a,y,z),(x,y+b,z),(x-a,y,z),(x,y-b,z)]
    for i,pt in enumerate(rim):
        g.tri(mat,rim[i-1],pt,(x,y,z+h))
        g.tri(mat,pt,rim[i-1],(x,y,z-h))


def snowcap(g, p, a, b, h, n=8):
    x,y,z = p
    rim = [(x+a*cos(i*tau/n),y+b*sin(i*tau/n),z) for i in range(n)]
    crown = [(x+a*.74*cos(i*tau/n),y+b*.73*sin(i*tau/n),z+h*.77) for i in range(n)]
    for i in range(n):
        g.quad('FreshSnow',rim[i-1],rim[i],crown[i],crown[i-1])
        g.tri('FreshSnow',crown[i-1],crown[i],(x+a*.09,y+b*.14,z+h))
        g.tri('Powder',rim[i],rim[i-1],(x,y,z-.025))


def sapling(g, rng):
    g.rod('Bark',(0,0,-.17),(.024,0,1.44),.048,.013,5,False)
    for i,(h,r,n) in enumerate(((.44,.55,7),(.77,.49,6),(1.04,.34,5),(1.28,.24,5))):
        for j in range(n):
            angle = tau*j/n + i*2.35 + rng.uniform(-.13,.13)
            root = (.015,0,h+rng.uniform(-.05,.05))
            d = r*rng.uniform(.78,1.09)
            tip = polar(root,angle,d,-d*.61)
            mid = polar(root,angle,d*.54,-d*.29)
            a = polar(mid,angle-tau/4,.31*d,-.04)
            b = polar(mid,angle+tau/4,.37*d,-.03)
            loop = [root,a,tip,b]
            for k,pt in enumerate(loop):
                g.tri('FreshSnow',loop[k-1],pt,polar(mid,angle,-.05,.106))
                g.tri('PineNeedles',pt,loop[k-1],polar(mid,angle,.025,-.12))
    g.rod('PineNeedles',(.023,0,1.12),(.04,.04,1.53),.134,.015,5)
    g.rod('FreshSnow',(.025,0,1.28),(.04,.04,1.55),.102,.018,5)


def willow(g, rng):
    for i in range(7):
        a = i*tau/7+rng.uniform(-.22,.22)
        reach = rng.uniform(.38,.72)
        h = rng.uniform(.74,1.55)
        p = polar((0,0,-.17),a,.11)
        b = polar(p,a,reach*.52,h*.63)
        tip = polar(b,a+.21,reach*.48,h*.37+.17)
        g.rod('Osier',p,b,.024,.016,3,False)
        g.rod('Osier',b,tip,.017,.004,3,False)
        fork = polar(b,a-1.06,reach*.45,h*.24)
        g.rod('Osier',b,fork,.013,.004,3,False)
        bulb(g,'Powder',fork,.016,.018,.041)
        bulb(g,'Powder',tip,.016,.018,.055)


def reeds(g, rng):
    # Triangular folded blades, readable from both sides with opaque materials.
    for i in range(11):
        a = i*tau/11+rng.uniform(-.24,.24)
        h = rng.uniform(.16,.52)
        foot = polar((0,0,-.081),a,rng.uniform(.024,.146))
        elbow = polar(foot,a,.106,.08+h*.64)
        left = polar(elbow,a-tau/4,.024)
        right = polar(elbow,a+tau/4,.024)
        tip = polar(elbow,a,.13,h*.27 if i%2 else -.056)
        for side in (-1,1):
            u,v = (left,right) if side==1 else (right,left)
            g.tri('Straw',foot,u,v)
            g.tri('Straw',u,tip,v)
    for i in range(3):
        a = i*2.44
        p = polar((0,0,-.07),a,.085)
        q = polar(p,a,.1,.76-.086*i)
        g.rod('Straw',p,q,.009,.006,3,False)
        bulb(g,'Ochre',q,.019,.016,.087)


def rowan(g, rng):
    # Small groups of winter fruit suspended just below the twigs.
    root = (.018,-.015,.44)
    g.rod('Bark',(0,0,-.18),root,.036,.023,4,False)
    for j in range(5):
        a = j*2.4
        p = polar(root,a,rng.uniform(.18,.36),rng.uniform(.24,.56))
        q = polar(p,a+.23,rng.uniform(.156,.26),.274)
        g.rod('Bark',root,p,.021,.013,4,False)
        g.rod('Bark',p,q,.014,.006,3,False)
        g.rod('Bark',p,polar(p,a+1.1,.19,.19),.012,.003,3,False)
        for k in range(4):
            fruit = polar(q,k*1.57,.034,-.047 if k%2 else -.026)
            bulb(g,'Haw',fruit,.034,.032,.039)
        bulb(g,'FreshSnow',q,.073,.064,.03)


def stump(g, rng):
    # Fluted sides, exposed cut end, double growth ring and off-centre snow.
    n=11
    rim = [rng.uniform(.238,.283) for i in range(n)]
    def ring(r,z):
        return [polar((0,0,z),i*tau/n,r*rim[i]) for i in range(n)]
    p,q,r = ring(1.43,-.14),ring(1.04,.192),ring(1,.52)
    for i in range(n):
        g.quad('Bark',p[i-1],p[i],q[i],q[i-1])
        g.quad('Bark',q[i-1],q[i],r[i],r[i-1])
        if i%2:
            g.rod('Bark',q[i],polar(p[i],i*tau/n,.22,.11),.089,.042,4,False)
    for radius,mat in ((.89,'Bark'),(.73,'EndGrain'),(.685,'Bark'),(.45,'EndGrain'),(.405,'Bark')):
        s=ring(radius,.52)
        for i in range(n):
            g.quad(mat,r[i-1],r[i],s[i],s[i-1])
        r=s
    for i in range(n):
        g.tri('EndGrain',r[i-1],r[i],(0,0,.52))
    snowcap(g,(-.107,.046,.517),.207,.229,.124,9)


def fallen(g, rng):
    g.rod('Bark',(-1.26,0,.119),(1.22,0,.119),.233,.147,9)
    for sign,x,r in ((-1,-1.26,.19),(1,1.22,.114)):
        g.rod('EndGrain',(x,0,.119),(x+sign*.007,0,.119),r,r,9)
    for i in range(4):
        x = -.92+.552*i
        side = 1 if i%2 else -1
        q = (x+.18,side*.33,.342+rng.uniform(0,.134))
        g.rod('Bark',(x,0,.12),q,.073,.032,5)
    # A long, slightly sagging mantle, with a tighter section at its broken end.
    rows=[]
    for x,r,z in ((-1.24,.163,.372),(-.91,.222,.45),(-.32,.206,.417),(.32,.168,.401),(.94,.14,.368),(1.17,.102,.32)):
        rows.append([(x,-r,.182),(x,-r*.81,z-.054),(x,.02,z),(x,r*.72,z-.049),(x,r,.18)])
    for p,q in zip(rows,rows[1:]):
        for i in range(4):
            g.quad('FreshSnow',p[i],q[i],q[i+1],p[i+1])
    for row in (rows[0],rows[-1][::-1]):
        for i in range(1,4):
            g.tri('FreshSnow',row[0],row[i],row[i+1])


def fence(g, rng):
    for side in (-1,1):
        p = (1.61*side,0,1.096)
        g.rod('Bark',(p[0]-.05*side,0,-.245),p,.115,.098,7)
        g.rod('RedPaint',(p[0],0,.916),(p[0],0,.985),.11,.105,7,False)
        snowcap(g,(p[0],0,1.085),.132,.132,.093,7)
    for z in (.37,.774):
        g.box('Timber',(0,-.12,z),(3.535,.087,.17))
        g.box('FreshSnow',(0,-.12,z+.12),(3.56,.127,.097))
        for side in (-1,1):
            g.rod('Bark',(1.61*side,-.16,z),(1.61*side,-.18,z),.023,.022,5)


def hare(g, rng):
    # One bound. Two long hind impressions ahead of two small offset front feet.
    # A sculpted lip dissolves below the ground around a slightly darker inset.
    for x,y,a,b in ((.087,-.071,.084,.041),(.109,.063,.087,.04),
                    (-.078,.014,.045,.032),(-.188,-.032,.048,.03)):
        def ring(r,h):
            return [(x+a*r*cos(i*tau/7),y+b*r*sin(i*tau/7),h) for i in range(7)]
        outer,edge,inner=ring(1.46,-.023),ring(1.12,.025),ring(.81,.021)
        for i in range(7):
            g.quad('Powder',outer[i-1],outer[i],edge[i],edge[i-1])
            g.quad('FreshSnow',edge[i-1],edge[i],inner[i],inner[i-1])
            g.tri('Track',inner[i-1],inner[i],(x,y,.013))


def waypost(g, rng):
    g.rod('Bark',(0,0,-.18),(0,0,1.83),.086,.072,7)
    snowcap(g,(0,0,1.82),.11,.11,.08,7)
    g.box('Timber',(0,0,1.47),(1.14,.167,.276))
    g.box('FreshSnow',(0,0,1.636),(1.177,.194,.074))
    g.rod('RedPaint',(0,0,.976),(0,0,1.08),.09,.086,7,False)
    for side in (-1,1):
        y = side*.084
        g.box('RedPaint',(-.045,y,1.47),(.55,.009,.082))
        top,tip,btm=(.19,y,1.589),(.464,y,1.47),(.19,y,1.351)
        g.tri('RedPaint',top if side==1 else btm,tip,btm if side==1 else top)
        for x in (-.494,.497):
            g.rod('Bark',(x,y,1.47),(x,y+.013*side,1.47),.019,.016,5)


MODELS = {
    'D_Sapling': sapling, 'D_Willow': willow, 'D_Reeds': reeds,
    'D_Rowan': rowan, 'D_Stump': stump, 'D_Fallen': fallen,
    'D_Fence': fence, 'D_Hare': hare, 'D_Waypost': waypost,
}
PALETTE = dict(Osier='8a4940', Straw='c39a68', Ochre='915c3a',
               Haw='dc3923', Track='7293af')


def make_meshes():
    meshes = {}
    for i,(name,model) in enumerate(MODELS.items()):
        g=Mesh()
        model(g,Random(SEED+i))
        meshes[name]=g
    return meshes


def radius(g):
    return max(hypot(x,y) for triangles in g.f.values() for tri in triangles
               for x,y,z in tri)


def ring_xy(x,y,r):
    for i in range(12):
        yield (x+r*cos(tau*i/12),y+r*sin(tau*i/12))


class Terrain:
    """Conservative bounds in a spatial hash keep all detail off the walking lane."""
    def __init__(self,src,meshes):
        self.items=[]
        self.radii={k:radius(g) for k,g in meshes.items()}
        self.grid=defaultdict(list)
        for obj in src['objects']:
            k=obj['mesh']
            if k in ('Cabin','Mill','Ground'):
                continue
            r={'Marker':.52,'Sled':1.26,'Boulder':1.57,'LogPile':2.35}.get(k,1.94)
            self.reserve(*obj['p'][:2],r*max(obj['s'][:2]))

    @staticmethod
    def cell(x,y):
        return floor(x/6),floor(y/6)

    def reserve(self,x,y,r):
        self.grid[self.cell(x,y)].append((x,y,r))

    def clear(self,name,x,y,r,scale):
        if dist(x,y)<1.9+r or shore(x,y)<1.043+.045*r:
            return False
        for (u,v),a,b in ((C,6.45,4.76),(M,8.79,5.55)):
            if abs(x-u)<a+r and abs(y-v)<b+r:
                return False
        i,j=self.cell(x,y)
        for a in range(i-1,i+2):
            for b in range(j-1,j+2):
                for u,v,other in self.grid.get((a,b),()):
                    if (u-x)**2+(v-y)**2 < (r+other+.07)**2:
                        return False
        # The lowest objects require especially flat ground to stay anchored.
        tolerances={'D_Hare':.010,'D_Fallen':.107,'D_Reeds':.115,
                    'D_Stump':.159,'D_Fence':.178,'D_Sapling':.222}
        limit=tolerances.get(name,.294)*scale
        z=ground(x,y)
        for u,v in ring_xy(x,y,r):
            if abs(ground(u,v)-z)>limit or shore(u,v)<1.041:
                return False
        return True

    def place(self,name,x,y,yaw,scale=1.):
        x,y,scale=round(x,4),round(y,4),round(scale,4)
        r=self.radii[name]*scale
        if not self.clear(name,x,y,r,scale):
            return False
        self.reserve(x,y,r)
        self.items.append(dict(mesh=name,p=[x,y,round(ground(x,y),4)],
                               yaw=round(yaw%360,3),s=[scale]*3))
        return True


def route_samples(path,spacing=2.1):
    """Sample by distance along the curve, including its local tangent."""
    d=spacing*.5
    for (x,y,_),(u,v,_) in zip(path,path[1:]):
        length=hypot(u-x,v-y)
        while d<length:
            yield x+(u-x)*d/length,y+(v-y)*d/length,atan2(v-y,u-x)
            d+=spacing
        d-=length


def edge_pos(sample,offset):
    x,y,a=sample
    return x-offset*sin(a),y+offset*cos(a)


def layout(src,meshes):
    t=Terrain(src,meshes)
    r=Random(SEED)
    route=[s for leg in src['paths'] for s in route_samples(leg)]

    # Two short runs of fencing on the flanks, open toward both walking routes.
    for cx,cy,dy in ((*C,8.0),(*M,9.1)):
        for side in (-1,1):
            for i in (-1,0,1):
                t.place('D_Fence',cx+3.68*i,cy+side*dy,90+90*side)

    # Curve tangent and an inward cant keep the red chevron visible on approach.
    for leg in src['paths']:
        samples=list(route_samples(leg,1.))
        for i,side in zip((34,107,184,258),(1,-1,-1,1)):
            for sample in samples[i:i+15]:
                if t.place('D_Waypost',*edge_pos(sample,side*2.93),
                           degrees(sample[2])-side*19):
                    break
    # Rabbit tracks run with the trail for a few bounds, then curl into the trees.
    # Commit each sequence together, so there are no isolated floating prints.
    trails=0
    for _ in range(2000):
        if trails>=12:
            break
        sample=r.choice(route)
        x,y=edge_pos(sample,r.choice((-1,1))*r.uniform(2.42,4.6))
        if any(o['mesh']=='D_Hare' and hypot(x-o['p'][0],y-o['p'][1])<19
               for o in t.items):
            continue
        a=sample[2]+r.uniform(-.7,.7)
        turn=r.choice((-1,1))*r.uniform(.035,.157)
        scale=round(r.uniform(.86,1.13),4)
        prints=[]
        for i in range(r.randint(5,9)):
            if not t.clear('D_Hare',round(x,4),round(y,4),
                           t.radii['D_Hare']*scale,scale):
                break
            prints.append((x,y,degrees(a),scale))
            stride=scale*r.uniform(.747,.97)
            x+=cos(a)*stride
            y+=sin(a)*stride
            a+=turn
        if len(prints)>=4:
            for args in prints:
                if not t.place('D_Hare',*args):
                    raise ValueError('Footprints overlap')
            trails+=1

    # Sheltered, level ground around the sawmill and the cottage.
    for center,prop,goal in ((M,'D_Stump',11),(C,'D_Rowan',5),(M,'D_Fallen',3)):
        for _ in range(180):
            a=r.random()*tau
            d=r.uniform(7,14)
            if t.place(prop,center[0]+d*cos(a),center[1]+d*sin(a),
                       r.uniform(-20,20),r.uniform(.79,1.12)):
                goal-=1
                if goal==0:
                    break

    # Driftwood follows the shore or the nearby curve of a path.
    for _ in range(550):
        sample=r.choice(route)
        x,y=edge_pos(sample,r.choice((-1,1))*r.uniform(3.82,10.))
        if (dist(x,y)<9.4 and t.place('D_Fallen',x,y,
                degrees(sample[2])+r.uniform(-42,42),r.uniform(.75,1.12))):
            if sum(o['mesh']=='D_Fallen' for o in t.items)>=43:
                break

    # Riparian clumps. Vary reed heights within the same thicket.
    for _ in range(240):
        a=r.uniform(0,tau)
        reach=r.uniform(1.015,1.176)
        x,y=2+48*reach*cos(a),-4+34*reach*sin(a)
        if not (1.061<shore(x,y)<1.154):
            continue
        if t.place('D_Willow',x,y,r.uniform(0,360),r.uniform(.63,1.28)):
            for j in range(6):
                u,v,_=polar((x,y,0),r.random()*tau,r.uniform(.81,2.4))
                if shore(u,v)<1.178:
                    t.place('D_Reeds',u,v,r.uniform(0,360),r.uniform(.57,1.22))

    # Group undergrowth in patches and leave generous intervals of open snow.
    patches=[('D_Rowan',57,2.98,5.64,.72,1.13),
             ('D_Stump',58,3.83,9.,.61,1.27),
             ('D_Sapling',137,3.74,11.9,.45,1.29),
             ('D_Reeds',226,2.52,6.4,.53,1.16)]
    for name,target,low,high,smin,smax in patches:
        n=0
        for _ in range(420):
            sample=r.choice(route)
            x,y=edge_pos(sample,r.choice((-1,1))*r.uniform(low,high))
            if shore(x,y)<1.08 or dist(x,y)<2.35:
                continue
            count=r.randint(2,5) if name in ('D_Sapling','D_Reeds') else 1
            for i in range(count):
                u,v,_=polar((x,y,0),r.random()*tau,r.uniform(.46,2.6) if i else 0)
                if t.place(name,u,v,r.uniform(0,360),r.uniform(smin,smax)):
                    n+=1
                if n==target:
                    break
            if n==target:
                break
    return t.items


def verify_placements(src,meshes,items):
    """Recheck the rounded manifest and per-mesh budget before publishing it."""
    check=Terrain(src,meshes)
    for o in items:
        x,y,z=o['p']
        s=o['s'][0]
        if abs(ground(x,y)-z)>.0001 or not check.place(o['mesh'],x,y,o['yaw'],s):
            raise ValueError('Bad placement: '+str(o))
    count=Counter(o['mesh'] for o in items)
    total=0
    for name,mesh in meshes.items():
        n=sum(len(q) for q in mesh.f.values())
        print('%12s: %4d x %3d = %6d triangles' % (name,count[name],n,count[name]*n))
        total+=count[name]*n
        if count[name]<2:
            raise ValueError('Missing instances: '+name)
    if total>180000:
        raise ValueError('Detail triangle budget exceeded')
    print(len(items),'instances,',total,'triangles before culling')


def main():
    src=json.loads((OUT/'placements.json').read_text(encoding='utf-8-sig'))
    if src['seed']!=base.SEED or src['units']!='metres':
        raise ValueError('The main placement file must match generate.py')
    meshes=make_meshes()
    items=layout(src,meshes)
    verify_placements(src,meshes,items)
    base.COLORS.update(PALETTE)
    for name,mesh in meshes.items():
        path=OUT/'Meshes'/(name+'.glb')
        glb(path,{name:mesh},[dict(mesh=name,p=[0]*3,yaw=0,s=[1]*3)])
        doc,models=read(path)
        if set(models)!={name} or len(doc['nodes'])!=1:
            raise ValueError('Invalid GLB: '+str(path))
    (OUT/'details.json').write_text(json.dumps(dict(objects=items),
                                   separators=(',',':'),allow_nan=False),encoding='utf-8')


if __name__=='__main__':
    main()
