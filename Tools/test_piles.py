"""CPU checks for the installed layout, actual land triangles and outdoor timber."""
from pathlib import Path
import math
import re
import struct
import unittest
from functools import lru_cache

from build_piles import DATA, ROOT, N, STACKS, SLOTS, MILL, STORY, plan, ground, local, world, meshdata
from check import read

HERE=Path(__file__).resolve().parent
GLB=HERE/'StoryPiles.glb' if (HERE/'StoryPiles.glb').is_file() else DATA/'StoryPiles.glb'


def xy_bounds(xyz):
    return min(x for x,y,z in xyz),min(y for x,y,z in xyz),max(x for x,y,z in xyz),max(y for x,y,z in xyz)


def offset(x,y,box):
    a,b,c,d=box
    return math.hypot(max(0,a-x,x-c),max(0,b-y,y-d))


@lru_cache(maxsize=None)
def radius(name):
    if name.startswith('Fir'):name='TaigaFir'
    if name.startswith('Pine'):name='TaigaPine'
    if name=='YoungFir':name='TaigaYoung'
    variants=('','Tips','Far') if name.startswith('Taiga') else ('',)
    # Includes the full windblown crown and the extra detail layer, even
    # though many branches pass well above the shoulder of a log pile.
    return max(math.hypot(x,y) for variant in variants
               for pos,_ in meshdata(DATA/(name+variant+'.glb'))
               for x,z,y in struct.iter_unpack('<fff',pos))


def section(side,t):
    """The bark contour between consecutive actual GLB rings at x=t."""
    xs,rings=side
    k=next((k for k in range(len(xs)-1) if xs[k+1]>=t),len(xs)-2)
    a,b=xs[k:k+2]
    u=(t-a)/(b-a)
    return [(v*(1-u)+w*u,p*(1-u)+q*u) for (v,p),(w,q) in zip(rings[a],rings[b])]


def support(contour,oy,oz,dy,dz):
    for (a,b),(c,d) in zip(contour,contour[1:]+contour[:1]):
        det=dy*(d-b)-dz*(c-a)
        if abs(det)<1e-8:continue
        pos=((a-oy)*(d-b)-(b-oz)*(c-a))/det
        u=((a-oy)*dz-(b-oz)*dy)/det
        if pos>0 and -.00001<u<1.00001:return pos
    raise AssertionError("Open contour")


class PileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc,models=read(GLB)
        assert tuple(models)==('StoryPiles',)
        cls.materials=tuple(slot for slot,p,n in models['StoryPiles'])
        cls.triangles=sum(len(v)//36 for _,v,n in models['StoryPiles'])
        cls.vertices=[(x,y,z) for _,v,n in models['StoryPiles'] for x,z,y in struct.iter_unpack('<fff',v)]
        cls.stacks=plan()
        cls.boxes=[xy_bounds([p for p in cls.vertices if abs(p[0]-x)<2. and abs(p[1]-y)<1.4])
                   for x,y,*_ in STACKS]
        # Match the smooth bark (not the sawn caps) to its source centreline.
        _,v,n=models['StoryPiles'][0]
        body={(x,y,z) for (x,z,y),(nx,nz,ny) in zip(struct.iter_unpack('<fff',v),struct.iter_unpack('<fff',n))
              if abs(nx)<.1}
        cls.contours={}
        for stack in cls.stacks:
            for row in stack:
                for log in row:
                    cx,cy,cz,r,h=log
                    rings={}
                    for x,y,z in body:
                        if abs(x-cx)>h+1e-5 or abs(math.hypot(y-cy,z-cz)-r)>.01:continue
                        if abs((x-cx+h)/(2*h)*6 - round((x-cx+h)/(2*h)*6))>.00001:continue
                        rings.setdefault(x,set()).add((y,z))
                    if len(rings)!=7 or any(len(row)!=N for row in rings.values()):
                        raise AssertionError((log,[len(r) for r in rings.values()]))
                    cls.contours[log]=(sorted(rings),{x:sorted(ring,key=lambda pt:math.atan2(pt[1]-cz,pt[0]-cy))
                                                        for x,ring in rings.items()})

    def test_round_timber(self):
        self.assertEqual(MILL['p'],[81.,53.,6.8])
        self.assertEqual(MILL['yaw'],-90.)
        self.assertEqual(STORY['counts']['LogPile'],3)
        self.assertEqual(self.materials,SLOTS)
        self.assertEqual(len(self.contours),44)
        self.assertLess(self.triangles,62000)
        self.assertTrue(all(any(offset(x,y,box)<1.e-6 for box in self.boxes) for x,y,z in self.vertices))

    def test_terrain(self):
        # The lowest vertex on every 24-sided section is at 270 degrees.
        # The lower edge and Land_Story triangles are affine between each
        # grid or diagonal crossing. Check their endpoints and crossings.
        burial=[]
        for stack in self.stacks:
            for log in stack[0]:
                xs,rings=self.contours[log]
                low=[min(rings[x],key=lambda pt:pt[1]) for x in xs]
                for x0,x1,(y0,z0),(y1,z1) in zip(xs,xs[1:],low,low[1:]):
                    a,b=world(x0,y0)
                    c,d=world(x1,y1)
                    ts={0.,1.}
                    for u,v in ((a,c),(b,d),(a+b,c+d)):
                        if u==v:continue
                        for j in range(math.ceil(min(u,v)),math.floor(max(u,v))+1):
                            ts.add((j-u)/(v-u))
                    for f in ts:
                        x=x0+(x1-x0)*f
                        y=y0+(y1-y0)*f
                        z=z0+(z1-z0)*f
                        burial.append(ground(x,y)-z)
        print('Ground support: %d edge points, %.1f..%.1f cm under snow' %
              (len(burial),100*min(burial),100*max(burial)))
        self.assertGreater(min(burial),.015)
        self.assertLess(max(burial),.080)

    def test_support(self):
        # Each upper log must touch both neighbours at one or more points.
        contacts=[]
        for stack in self.stacks:
            for lower,upper in zip(stack,stack[1:]):
                for k,log in enumerate(upper):
                    x,y,z,r,h=log
                    for mate in lower[k:k+2]:
                        a,b,c,s,l=mate
                        d=math.hypot(b-y,c-z)
                        dy,dz=(b-y)/d,(c-z)/d
                        left=max(x-h,a-l)+.001
                        right=min(x+h,a+l)-.001
                        actual=[]
                        for j in range(19):
                            t=left+(right-left)*j/18
                            m=support(section(self.contours[log],t),y,z,dy,dz)
                            n=support(section(self.contours[mate],t),b,c,-dy,-dz)
                            actual.append(m+n-d)
                        contacts.append(max(actual))
        print('Stack support: %d end-to-end contacts, %.2f..%.2f cm overlap' %
              (len(contacts),100*min(contacts),100*max(contacts)))
        self.assertEqual(len(contacts),56)
        self.assertGreater(min(contacts),0)
        self.assertLess(max(contacts),.025)

    def test_growth(self):
        for box in self.boxes:
            clear=[]
            for item in STORY['objects']:
                key=item['mesh']
                x,y=local(*item['p'][:2])
                if key.startswith(('Pine','Fir','YoungFir','StoryWillow','StoryRowan','StoryThicket',
                                   'StoryStump','StoryFallen','StoryBoulder','StoryReed','StorySedge','StoryCattail')):
                    clear.append((offset(x,y,box)-max(item['s'][:2])*radius(key),key))
                if key=='D_Fence':
                    a=math.radians(item['yaw']-MILL['yaw'])
                    ca,sa=math.cos(a),math.sin(a)
                    fence=xy_bounds([(x+u*ca-v*sa,y+u*sa+v*ca,z)
                                     for pos,ind in meshdata(ROOT/'Data/Meshes/D_Fence.glb')
                                     for u,z,v in struct.iter_unpack('<fff',pos)])
                    self.assertTrue(box[3]<fence[1]-.88 or box[1]>fence[3]+.88)
            dist,key=min(clear)
            print('Closest growth: %.1f cm to %s' % (dist*100,key))
            self.assertGreater(dist,.60)
        # Maintain access along either side of the barn and between piles.
        extent=max(abs(y) for pos,ind in meshdata(DATA/'StoryMillHall.glb')
                   for x,z,y in struct.iter_unpack('<fff',pos) if z<=2.1)
        for box in self.boxes:
            self.assertGreater(min(abs(box[1]),abs(box[3]))-extent,.90)
        self.assertGreater(self.boxes[0][0]-self.boxes[1][2],1.2)

    def test_registration(self):
        cpp=(ROOT/'Gameplay/Winter/WLGMill.h').read_text('utf-8')
        self.assertIn('InstallPiles(World);',cpp)
        self.assertIn('TInlineComponentArray<UStaticMeshComponent*> Pieces(*It);',cpp)
        self.assertIn('GetFName()!=TEXT("LogPile")',cpp)
        self.assertIn('C->SetHiddenInGame(Saved.WasHidden)',cpp)
        self.assertIn('C->SetCollisionEnabled(Saved.Mode)',cpp)
        self.assertIn('if (!Piles->IsRegistered()) return;',cpp)
        contacts=re.findall(r'WLGContact::Box\(Piles,\{([^}]+)\},\{([^}]+)\}',cpp)
        self.assertEqual(len(contacts),3)
        for (xyz,half),(a,b,c,d) in zip(contacts,self.boxes):
            x,y,z=map(float,xyz.split(','))
            u,v,w=map(float,half.split(','))
            self.assertLess(z-w,0.)
            for actual,desired in zip((x-u,y-v,x+u,y+v),(a,b,c,d)):
                self.assertLess(abs(actual-desired*100),10.)


if __name__=='__main__':
    unittest.main()
