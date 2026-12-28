"""Open sawmill, sliding grille and removable cargo for L_Story. Metres, +X faces the road."""
from math import atan, cos, hypot, pi, sin, sqrt
from pathlib import Path
from random import Random

from crown import Crown, write
from generate import Mesh, cross, sub, unit
from story_woodland import cut

PALETTE = dict(TaigaBark='643e28', TaigaSnow='d5e0ef', EndGrain='d2a775', Latewood='ac7849',
               RoughPine='945332', Larch='ad7042', Weathered='77432b', Pitch='492c22',
               Anvil='35404b', Wrought='58606a', Plated='94a5aa', Ochre='d48831',
               Keyhole='191816', Brass='f4b745', Coal='24222a', Lamp='ffbd66',
               Granite='666473', Cord='eed296', Rust='984b2c')
NAMES = ('StoryMillHall','StoryMillGrille','StoryMillLock','StoryMillLogs')
WOOD = ('RoughPine','Larch','Weathered')
TILT = atan(.58)


class Mill(Mesh):
    def __init__(self):
        super().__init__()
        self.round = Crown()
        self.round.faces = {name: [] for name in PALETTE}
        self.r = Random(830)

    def save(self, path, key):
        for slot, faces in self.f.items():
            for a,b,c in faces:
                n = unit(cross(sub(b,a), sub(c,a)))
                # UVs along the longest edge of each board. Keep knots and
                # grain at timber scale, including the end walls of the barn.
                i,j = sorted(range(3),key=lambda d:abs(n[d]))[:2]
                if max(p[i] for p in (a,b,c))-min(p[i] for p in (a,b,c)) > max(p[j] for p in (a,b,c))-min(p[j] for p in (a,b,c)):
                    i,j = j,i
                self.round.faces[slot].append(tuple((p,n,(p[i]*1.45,-p[j]*.35)) for p in (a,b,c)))
        slots = [k for k in PALETTE if self.round.faces[k]]
        write(key,self.round,path/(key+'.glb'),slots,[PALETTE[k] for k in slots])

    def beam(self, material, a, b, width, depth=None):
        axis = unit(sub(b,a))
        side = unit(cross(axis,(0,0,1) if abs(axis[2])<.98 else (0,1,0)))
        v = cross(axis,side)
        w,h = width/2,(depth or width)/2
        e = min(.012,w*.24,h*.24)
        ends = []
        for p in (a,b):
            ends.append([tuple(x+y*s+z*t for x,y,z in zip(p,side,v)) for s,t in
                         ((-w+e,-h),(w-e,-h),(w,-h+e),(w,h-e),(w-e,h),(-w+e,h),(-w,h-e),(-w,-h+e))])
        for i in range(8):
            self.quad(material, ends[0][i-1],ends[0][i],ends[1][i],ends[1][i-1])
            self.tri(material, a,ends[0][i],ends[0][i-1])
            self.tri(material, b,ends[1][i-1],ends[1][i])

    def log(self,x,y,z,r,length):
        # The bark lip projects slightly past the cut. Inset rings have their
        # own normals so firewood catches the light inside the dark shed.
        rows = []
        for j in range(4):
            t = j/3
            row = []
            for i in range(17):
                a = pi*i/8
                radius = r*(1+.035*sin(5*a+2*y)+.024*cos(3*a+z)-.055*t)
                p = (x+(t-.5)*length,y+cos(a)*radius,z+sin(a)*radius)
                row.append((p,(0,cos(a),sin(a)),(i/16,-length*t/1.53)))
            rows.append(row)
        self.round.strip('TaigaBark',rows)
        cut(self.round,(x+length*.5-.005,y+r*.092*sin(24*z),z+r*.11*cos(37*y)),
            (1,0,0),rows[-1],1,'Latewood')
        for a,b in zip(rows[0],rows[0][1:]):
            self.tri('EndGrain',(x-length*.5,y,z),b[0],a[0])

    def fixture(self,x,y,z):
        self.rod('Anvil',(x,y,z+.23),(x,y,z+.61),.012,n=8)
        self.rod('Anvil',(x,y,z+.17),(x,y,z+.32),.25,.06,n=24)
        self.rod('Lamp',(x,y,z-.03),(x,y,z+.18),.095,.12,n=16)
        self.rod('Wrought',(x,y,z-.06),(x,y,z-.03),.105,.113,n=16)
        for i in range(8):
            a = i*pi/4
            self.rod('Anvil',(x+.106*cos(a),y+.106*sin(a),z-.03),
                     (x+.129*cos(a),y+.129*sin(a),z+.17),.007,n=6)


def hall(g):
    # Flush sill, continuous deck under the floorboards. No lip at the entrance.
    g.box('Pitch',(0,0,-.045),(14.20,9.20,.2))
    for j in range(36):
        y = (j-17.5)*.255
        x = g.r.uniform(-3.8,3.8)
        for a,b in ((-7.11,x-.005),(x+.005,7.11)):
            g.box(g.r.choice(WOOD),((a+b)*.5,y,.068),(b-a,.248,.055))
    g.box('Weathered',(7.25,0,.03),(.30,4.62,.054))
    for sign in (-1,1):
        y = sign*4.54
        for j in range(63):
            x = -6.94+j*.224
            g.box(g.r.choice(WOOD),(x,y,2.44),(.214,.14,4.82))
        for z in (.24,2.39,4.73):
            g.beam('Pitch',(-7.20,y,z),(7.20,y,z),.24)
        # Snow on the roof follows the pitch and overhangs the timber fascia.
        g.box('Pitch',(0,sign*2.675,5.87),(15.58,6.27,.20),-sign*TILT)
        g.box('TaigaSnow',(0,sign*2.69,6.10),(15.65,6.30,.27),-sign*TILT)
        g.beam('Pitch',(-7.81,sign*5.38,4.29),(7.81,sign*5.38,4.29),.23)
        for x in (-7.04,-3.6,0.,3.6,7.04):
            g.beam('Pitch',(x,y,.15),(x,y,4.85),.32)
            g.beam('Weathered',(x,sign*3.13,4.50),(x,y,3.09),.18)
            g.beam('Pitch',(x,sign*5.32,4.23),(x,0,7.30),.22)
            g.beam('Pitch',(x,0,4.60),(x,y,4.60),.23)
            g.beam('Weathered',(x,0,4.65),(x,sign*2.91,5.56),.17)
        x=sign*7.04
        g.beam('Pitch',(x,0,4.62),(x,0,7.38),.25)
        for j in range(-20,21):
            y=j*.222
            h=7.29-.58*abs(y)
            bottom=4.63 if sign>0 and abs(j)<=10 else .05
            g.box(g.r.choice(WOOD),(x,y,(bottom+h)/2),(.16,.211,h-bottom))
        for side in (-1,1):
            g.beam('Pitch',(x+sign*.09,side*4.60,4.68),(x+sign*.09,0,7.38),.22)
    # Open sliding barn leaves, their diagonal battens, iron wheels and track.
    for sign in (-1,1):
        y = sign*2.39
        g.beam('Pitch',(7.06,y,.0),(7.06,y,4.68),.34)
        g.beam('Weathered',(7.01,sign*1.16,4.54),(7.01,y,3.31),.22)
        for j in range(10):
            g.box(g.r.choice(('Weathered','RoughPine','Rust')),(7.24,sign*(2.63+.211*j),2.24),(.105,.205,4.23))
        for z in (.32,2.27,4.18):
            g.box('Pitch',(7.33,sign*3.58,z),(.11,2.15,.161))
            for u in (2.66,4.51):
                g.rod('Wrought',(7.37,sign*u,z),(7.41,sign*u,z),.038,n=8)
        g.beam('RoughPine',(7.33,sign*2.6,.41),(7.33,sign*4.54,2.17),.10,.15)
        g.beam('RoughPine',(7.33,sign*4.54,2.35),(7.33,sign*2.6,4.10),.10,.15)
        g.fixture(7.5,sign*2.43,3.87)
        for u in (2.85,4.32):
            g.box('Anvil',(7.35,sign*u,4.36),(.055,.105,.48))
            g.rod('Wrought',(7.29,sign*u,4.55),(7.41,sign*u,4.55),.102,n=14)
    g.box('Anvil',(7.23,0,4.48),(.155,9.61,.12))
    g.box('TaigaSnow',(7.25,0,4.58),(.21,9.71,.105))
    g.fixture(3.76,0,4.01)
    g.fixture(-2.2,0,4.01)
    g.rod('Granite',(-4.3,-2.8,4.64),(-4.3,-2.8,11.44),.60,.39,n=18)
    g.rod('Rust',(-4.3,-2.8,10.45),(-4.3,-2.8,11.03),.48,.46,n=18)
    g.rod('Coal',(-4.3,-2.8,11.31),(-4.3,-2.8,11.58),.50,n=18)
    g.rod('TaigaSnow',(-4.3,-2.8,11.58),(-4.3,-2.8,11.66),.51,.45,n=18)
    # Stacked rough-sawn boards in the side aisles.
    for sign in (-1,1):
        for layer in range(6 if sign>0 else 9):
            for j in range(4):
                length=g.r.uniform(4.5,5.5)
                g.box(g.r.choice(WOOD),(-1.5,sign*(3.25+j*.24),.21+layer*.135),(length,.226,.103))
            for x in (-3.15,.26):
                g.box('Pitch',(x,sign*3.61,.141+layer*.135),(.085,1.,.034))
    cage(g)


def cage(g):
    # Fixed iron grille. A 1.6 m central aperture is closed by a separate leaf.
    for x in (-.70,2.6):
        for y in (-1.88,-.85,.85,1.88):
            g.box('Anvil',(x,y,1.33),(.10,.10,2.52))
            g.box('Wrought',(x,y,.16),(.179,.179,.13))
        for z in (.16,1.25,2.54):
            if x<0 or z>2.5:
                g.box('Wrought',(x,0,z),(.094,3.87,.096))
            else:
                for s in (-1,1):
                    g.box('Wrought',(x,s*1.365,z),(.094,1.045,.076))
        for j in range(-15,16):
            if x<0 or abs(j)>=8:
                g.rod('Anvil',(x,j*.12,.16),(x,j*.12,2.54),.018,n=8)
    for y in (-1.88,1.88):
        for z in (.16,1.25,2.54):
            g.box('Wrought',(.95,y,z),(3.34,.084,.085))
        for j in range(1,27):
            x=-.70+j*3.30/27
            g.rod('Anvil',(x,y,.16),(x,y,2.54),.018,n=8)
    for j in range(-15,16):
        g.rod('Wrought',(-.70,j*.12,2.54),(2.6,j*.12,2.54),.015,n=7)
    g.box('Wrought',(2.73,.77,2.58),(.094,3.58,.089))
    g.box('Pitch',(.58,0,.166),(2.37,3.52,.146))
    for row in range(6):
        for j in range(10-row):
            y=(j-(9-row)/2)*.325
            front=g.r.uniform(1.11,1.39)
            g.log((front-.43)/2,y,.398+row*.277,g.r.uniform(.153,.166),front+.43)
    # Runner under the bundle, visible through the centre of the grille.
    g.box('Weathered',(1.83,0,.36),(.9,1.02,.52))
    for j in (-1,1):
        g.box('Pitch',(1.83,.34*j,.644),(.92,.10,.055))


def grille(g):
    for y in (-.834,.834):
        g.box('Wrought',(0,y,1.32),(.082,.083,2.37))
        g.box('Anvil',(0,y*.84,2.45),(.059,.09,.28))
        g.rod('Plated',(-.079,y*.84,2.56),(.065,y*.84,2.56),.062,n=12)
    for z in (.172,1.22,2.46):
        g.box('Wrought',(0,0,z),(.084,1.71,.081))
        for y in (-.834,.834):
            g.rod('Plated',(.04,y,z),(.058,y,z),.025,n=8)
    for j in range(-6,7):
        g.rod('Anvil',(0,j*.12,.17),(0,j*.12,2.46),.018,n=10)
    g.box('Anvil',(.057,-.73,1.218),(.051,.41,.19))
    for y in (-.88,-.58):
        g.rod('Plated',(.08,y,1.22),(.098,y,1.22),.027,n=8)
    for z in (1.11,1.34):
        g.rod('Wrought',(.045,-.41,z),(.14,-.41,z),.015,n=10)
    g.rod('Plated',(.14,-.41,1.11),(.14,-.41,1.34),.016,n=12)


def lock(g):
    g.beam('Brass',(0,-.108,0),(0,.108,0),.087,.174)
    for z in (-.074,.074):
        g.box('Ochre',(0,0,z),(.094,.227,.028))
    for y in (-.061,.061):
        g.rod('Plated',(0,y,.077),(0,y,.144),.016,n=14)
    for j in range(14):
        def p(i):
            a=pi*i/14
            return (0,.061*cos(a),.144+.061*sin(a))
        g.rod('Plated',p(j),p(j+1),.016,n=10)
    g.rod('Ochre',(.043,0,0),(.054,0,0),.049,n=24)
    g.rod('Keyhole',(.054,0,.012),(.056,0,.012),.017,n=18)
    g.box('Keyhole',(.056,0,-.013),(.003,.018,.036))


def cargo(g):
    for y,z in ((-.111,.104),(.111,.104),(0,.286)):
        g.log(0,y,z,.111,.79)
    # A taut loop follows the three outer arcs with tangent spans between
    # them. Straight triangular loops cut through the bark on the top log.
    for x in (-.246,.246):
        for i in range(3):
            dx=x+.013*i
            loop=[]
            for y,z,start in ((.111,.104,-.5),(0.,.286,1/6),(-.111,.104,5/6)):
                for j in range(10):
                    a=pi*(start+2*j/27)
                    loop.append((dx,y+.119*cos(a),z+.119*sin(a)))
            for a,b in zip(loop,loop[1:]+loop[:1]):
                g.rod('Cord',a,b,.008,n=8)


def build(dest):
    path=Path(dest)
    path.mkdir(parents=True,exist_ok=True)
    for key,fn in zip(NAMES,(hall,grille,lock,cargo)):
        g=Mill()
        fn(g)
        g.save(path,key)


if __name__=='__main__':
    build(Path(__file__).resolve().parents[1]/'Data/Boreal')
