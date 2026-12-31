"""CPU regression for the loft carry. Coordinates are UE centimetres from Floor()."""
from pathlib import Path
from itertools import product
from math import cos, sin, radians, tan, sqrt
import json
import re
import struct
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HEADER = (HERE/'WLGFirewood.h').read_text('utf-8')
# HallPose ends at (-236,181,.21), yaw +90. WLGMill attaches the cargo
# at (-54.5,0,45.1) with scale .56 in the chassis frame.
RACK = (-236.,126.5,45.31)
# The end return in architecture.lounge_divider extends 2.5 beyond the
# brickwork, so the passage starts at 450-233+2.5, not 450-233.
WALL = (-87,-169,0,-61,220,425)
SOLIDS = {
    'divider': WALL,
    'porcelain lamps and coat hooks': (-110,-113,45,-84,79,198),
    'reading sconce': (-65,152,127,-42,168,153),
    'bookshelves': (-433,390,0,-44,450,218),
    'return shelf': (-500,119,0,-438,443,218),
    'bathroom': (-500,-450,0,-157,-163,235),
    'TV': (-14,395,0,360,450,210),
    'sofa': (43,75,0,308,194,106),
    'Ira and pets': (89,107,0,258,205,158),
    'stream chair and Denis': (340,173,0,469,306,176),
    'spare chair': (392,-49,0,483,46,164),
    'desk': (460,-90,0,565,349,180),
    'Ranger': (41,-134,0,139,-26,182),
    'Juice': (171,-145,0,279,-40,182),
    'island': (47,-250,0,265,-134,120),
    'west pendant': (77,-214,192,121,-170,400),
    'east pendant': (193,-214,192,237,-170,400),
    'worktop': (48,-425,0,351,-350,110),
    'fireplace base': (417,-322,0,555,-146,70),
    'flue': (461,-254,140,504,-216,355),
    'basket': (402,-159,0,462,-107,46),
    'bar': (435,-392,0,549,-317,120),
    'ridge': (16,-450,350,48,450,415),
}


def knots():
    text = HEADER.split('{Pickup,Rack,')[1].split('{ThrowAt,')[0]
    rows = re.findall(r'\{([\d.]+),\{([^}]+)\},\{([^}]+)\}\}',text)
    points = [(11.82,RACK,(0.,0.,0.))]
    for t,p,v in rows:
        points.append((float(t),tuple(map(float,p.split(','))),tuple(map(float,v.split(',')))))
    points.append((16.71,(411.,-235.,82.),(59./.29,0.,490.*.29-5./.29)))
    return points


def route(t,points):
    if t<=points[0][0]:
        return RACK
    for (a,l,v),(b,r,w) in zip(points,points[1:]):
        if t<=b:
            u=(t-a)/(b-a)
            return tuple(x+(y-x)*u*u*(3-2*u)+(b-a)*u*(1-u)*((1-u)*i-u*j)
                         for x,y,i,j in zip(l,r,v,w))
    raise ValueError(t)


def ease(a,b,t):
    u=max(0.,min(1.,(t-a)/(b-a)))
    return u*u*(3.-2.*u)


def view(t,p):
    x,y,z=p
    if t<12.83:
        u=ease(11.18,12.83,t)
        return (-143+3*u,-28+63*u,112+131*u),(x,y,z+21),56+6*u
    if t<15.89:
        u=(t-12.83)/(15.89-12.83)
        a=radians(27.-132.*u*(2.-u))
        return (x+178*cos(a),y+178*sin(a),z+24+34*u),(x,y,z+25),66.
    u=ease(15.89,18.48,t)
    f=ease(16.42,17.21,t)
    aim=tuple(a+(b-a)*f for a,b in zip((x+13,y,z+14),(458,-235,91)))
    return (241+95*u,-309+45*u,138-30*u),aim,71-23*u


def occluded(eye,lo,hi,box):
    # Clip the entire pyramid from the eye to the occupied box, including
    # its two endpoints. A centre ray alone misses a rope clipping the edge.
    first,last=0.,1.
    for i,e in enumerate(eye):
        for d,q in ((hi[i]-e,box[i]-e),(e-lo[i],e-box[i+3])):
            if d>0: first=max(first,q/d)
            elif d<0: last=min(last,q/d)
            elif q>0: return False
            if first>last: return False
    return True


def dot(a,b):
    return sum(i*j for i,j in zip(a,b))


def unit(v):
    size=sqrt(dot(v,v))
    return tuple(i/size for i in v)


def margins(eye,aim,fov,bodies):
    forward=unit(tuple(a-e for a,e in zip(aim,eye)))
    right=unit((-forward[1],forward[0],0.))
    up=(-right[1]*forward[2],right[0]*forward[2],forward[0]*right[1]-forward[1]*right[0])
    h=tan(radians(.5*fov))
    # HomeFinale widens the horizontal FOV above 16:9.
    for centre,radius in bodies:
        delta=tuple(p-e for p,e in zip(centre,eye))
        depth=dot(delta,forward)
        for axis,slope in ((right,h),(up,h*9/16)):
            yield (slope*depth-abs(dot(delta,axis)))/sqrt(1+slope*slope)-radius


class FirewoodRoute(unittest.TestCase):
    def test_authored_load(self):
        # GLB accessor bounds include the bark, end grain and all six cord loops.
        with (ROOT/'Data/Boreal/StoryMillLogs.glb').open('rb') as f:
            self.assertEqual(f.read(4),b'glTF')
            f.seek(12)
            length=struct.unpack('<I',f.read(4))[0]
            f.seek(20)
            doc=json.loads(f.read(length))
        limits=[doc['accessors'][p['attributes']['POSITION']] for p in doc['meshes'][0]['primitives']]
        extent=[56*max(max(abs(a['min'][i]),abs(a['max'][i])) for a in limits) for i in (0,2,1)]
        self.assertTrue(22<extent[0]<22.3 and extent[1]<13.4 and extent[2]<23.2)
        self.assertIn('Pickup=11.82, ThrowAt=16.71, Land=17.00',HEADER)
        self.assertIn('FVector(-143.,-28.,112.),FVector(-140.,35.,243.)',HEADER)
        self.assertIn('FMath::DegreesToRadians(27.-132.*U*(2.-U))',HEADER)
        self.assertIn('178.*FMath::Cos(A),178.*FMath::Sin(A),24.+34.*U',HEADER)
        self.assertIn('FVector(-54.5,0.,45.1),FVector(.56)',(HERE/'WLGMill.h').read_text('utf-8'))
        plan=(ROOT/'Blender/Loft/architecture.py').read_text('utf-8')
        self.assertIn('for h,side in ((628,-1),(650,1)):',plan)
        self.assertIn('for v in (233,615):',plan)
        self.assertIn('Wall(565.-628.,450.-290.,145.)',(HERE/'WLGLoft.h').read_text('utf-8'))

    def test_corridor_and_camera(self):
        points=knots()
        previous=RACK
        for ms in range(11180,16711):
            t=ms*.001
            x,y,z=p=route(t,points)
            self.assertLess(sum((i-j)**2 for i,j in zip(p,previous)),.4**2,t)
            dx,dy=x-previous[0],y-previous[1]
            previous=p
            # At yaw 90 the long side runs along Y. Include the 3.2 and
            # 4.1 degree pitch/roll excursions, plus the cord under the logs.
            lo=[x-16,y-24,z-4]
            hi=[x+16,y+24,z+26]
            bodies=[(corner,0.) for corner in product(*zip(lo,hi))]
            gather=1-ease(10.47,11.67,t)
            swing=ease(16.14,16.71,t)
            for i in range(4):
                s=1 if i%2 else -1
                end=-1 if i<2 else 1
                angle=t*4.31+i*2.39
                side=((21+8*gather)*s+2*cos(angle),end*(23+10*gather)+2*sin(angle),42+3*sin(angle)+14*gather)
                toss=(-18+11*s,end*(33+3*s),21+s*9)
                chest=tuple(k+a+(b-a)*swing for k,a,b in zip(p,side,toss))
                # Include wing tips and both grips. Each cord segment stays
                # inside the convex hull of a carrier and its two load knots.
                bodies.append((chest,12.))
                for j,q in enumerate(chest):
                    lo[j]=min(lo[j],q-12)
                    hi[j]=max(hi[j],q+12)
            eye,aim,fov=view(t,p)
            if 11.83<t<15.91:
                # The cut and the orbit must not reverse the screen direction.
                self.assertLess(dx*(eye[1]-y)-dy*(eye[0]-x),0,t)
            for key,box in SOLIDS.items():
                if occluded(eye,lo,hi,box):
                    self.fail((key,t,eye,lo,hi))
            if lo[0]<=WALL[3] and hi[0]>=WALL[0]:
                self.assertGreater(lo[1],WALL[4]+25,t)
            if z<58:  # Rise clear of the FT95 seat before travelling forward.
                self.assertLess(y+22.5,153.9,t)
            for q in (hi,eye):
                self.assertLess(q[2]+22,300+.1875*(565-q[0]),t)
            self.assertGreater(min(margins(eye,aim,fov,bodies)),0,t)


if __name__=='__main__':
    unittest.main()
