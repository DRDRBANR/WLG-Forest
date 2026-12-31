"""Open sawmill, sliding grille and removable cargo for L_Story. Metres, +X faces the road."""
from math import atan, cos, hypot, pi, sin, sqrt, tau
import json
import struct
from pathlib import Path
from random import Random

from crown import Crown, write
from generate import Mesh, cross, sub, unit, dot
from story_woodland import cut

PALETTE = dict(TaigaBark='643e28', TaigaSnow='d5e0ef', EndGrain='d2a775', Latewood='ac7849',
               RoughPine='945332', Larch='ad7042', Weathered='77432b', Pitch='492c22',
               Anvil='35404b', Wrought='58606a', Plated='94a5aa', Ochre='d48831',
               Keyhole='191816', Brass='f4b745', Coal='24222a', Lamp='ffbd66',
               Granite='666473', Cord='eed296', Rust='984b2c', RubyLens='991d1b',
               AgedCopper='986443', Grease='151c23')
NAMES = ('StoryMillHall','StoryMillGrille','StoryMillLock','StoryMillLogs')
WOOD = ('RoughPine','Larch','Weathered')
TILT = atan(.58)
# Metres in hall space. FWLGMill::AlarmFrame uses these same four sockets.
SOCKETS = ((3.04,1.08,2.43),(7.52,2.39,2.48))


def finish(path):
    """Keep the PBR response in the portable file as well as the UE rebake."""
    data=path.read_bytes()
    size=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+size])
    for mat in doc['materials']:
        metal,rough={
            'Anvil':(.64,.53),'Wrought':(.68,.46),'Plated':(.82,.26),
            'Ochre':(.48,.44),'Brass':(.74,.32),'AgedCopper':(.46,.51),
            'Rust':(.21,.76),'Grease':(.13,.41),'RubyLens':(.04,.20)
        }.get(mat['name'],(0.,.87))
        mat['pbrMetallicRoughness'].update(metallicFactor=metal,roughnessFactor=rough)
        mat['doubleSided']=False
    meta=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    meta+=b' '*(-len(meta)%4)
    binary=data[20+size:]
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(meta)+len(binary),len(meta),b'JSON')+meta+binary)


class Mill(Mesh):
    def __init__(self):
        super().__init__()
        self.round = Crown()
        self.round.faces = {name: [] for name in PALETTE}
        self.r = Random(830)
        self.board_axes={}
        self.grain=Random(601)

    def grain_axes(self,key,first,along):
        if key not in (*WOOD,'Pitch'): return
        axis=(along,self.grain.random(),self.grain.random())
        for face in self.f[key][first:]:
            self.board_axes[id(face)]=axis

    def box(self,k,o,size,tilt=0):
        first=len(self.f[k])
        super().box(k,o,size,tilt)
        axes=((1,0,0),(0,cos(tilt),sin(tilt)),(0,-sin(tilt),cos(tilt)))
        self.grain_axes(k,first,axes[size.index(max(size))])

    def save(self, path, key):
        for slot, faces in self.f.items():
            for face in faces:
                a,b,c=face
                n = unit(cross(sub(b,a), sub(c,a)))
                if id(face) in self.board_axes:
                    # The stock UE material uses U for tight grain, V along
                    # the cut. Keep that axis on chamfers and diagonal braces.
                    along,u,v=self.board_axes[id(face)]
                    if abs(dot(n,along))<.998:
                        across=unit(cross(n,along))
                        self.round.faces[slot].append(tuple(
                            (p,n,(u+dot(p,across)*1.45,v-dot(p,along)*.35)) for p in face))
                        continue
                # UVs along the longest edge of each board. Keep knots and
                # grain at timber scale, including the end walls of the barn.
                i,j = sorted(range(3),key=lambda d:abs(n[d]))[:2]
                if max(p[i] for p in (a,b,c))-min(p[i] for p in (a,b,c)) > max(p[j] for p in (a,b,c))-min(p[j] for p in (a,b,c)):
                    i,j = j,i
                self.round.faces[slot].append(tuple((p,n,(p[i]*1.45,-p[j]*.35)) for p in (a,b,c)))
        slots = [k for k in PALETTE if self.round.faces[k]]
        write(key,self.round,path/(key+'.glb'),slots,[PALETTE[k] for k in slots])
        finish(path/(key+'.glb'))

    def beam(self, material, a, b, width, depth=None):
        first=len(self.f[material])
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
        self.grain_axes(material,first,axis)

    def band(self,mat,x1,x2,y,z,inner,outer,n=20):
        """A washer with a real axial hole along X, including its bore."""
        def at(x,r,i):
            return (x,y+r*cos(tau*i/n),z+r*sin(tau*i/n))
        for i in range(n):
            p,q,u,v=(at(x1,outer,i),at(x1,outer,i+1),at(x1,inner,i),at(x1,inner,i+1))
            r,s,w,k=(at(x2,outer,i),at(x2,outer,i+1),at(x2,inner,i),at(x2,inner,i+1))
            self.quad(mat,p,q,s,r)
            self.quad(mat,v,u,w,k)
            self.quad(mat,p,u,v,q)
            self.quad(mat,r,s,k,w)

    def bolt(self,x,y,z,r=.02):
        self.rod('Grease',(x-.003,y,z),(x+.003,y,z),r*1.41,n=10)
        self.rod('Plated',(x+.002,y,z),(x+.013,y,z),r,n=6)

    def cable(self,points,r=.012,mat='Grease',n=8):
        # A continuous swept tube, with mitres at the corners.
        rows=[]
        guide=(0,0,1)
        tangents=[unit(sub(q,p)) for p,q in zip(points,points[1:])]
        for i,p in enumerate(points):
            a,b=tangents[max(i-1,0)],tangents[min(i,len(tangents)-1)]
            axis=unit(tuple(u+v for u,v in zip(a,b)))
            if abs(dot(axis,guide))>.995:
                guide=(0,1,0) if abs(axis[1])<.9 else (1,0,0)
            side=unit(cross(guide,axis))
            guide=cross(axis,side)
            ring=[]
            for j in range(n+1):
                normal=tuple(a*cos(tau*j/n)+b*sin(tau*j/n) for a,b in zip(side,guide))
                ring.append((tuple(a+r*b for a,b in zip(p,normal)),normal,(j/n,i*.25)))
            rows.append(ring)
        self.round.strip(mat,rows)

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
        # Drying checks, tapered towards the heart and varied per round.
        front=x+length*.5
        for i in range(1+int(abs(29*y+41*z))%3):
            angle=14.6*y+11.4*z+2.17*i
            def fissure(t,offset):
                return (front+.001,y+r*t*cos(angle+offset),z+r*t*sin(angle+offset))
            self.tri('Pitch',fissure(.33+.15*cos(y*7),0),fissure(.86,-.027),fissure(.86,.027))

    def fixture(self,x,y,z):
        self.rod('Anvil',(x,y,z+.23),(x,y,z+.61),.012,n=8)
        self.rod('Anvil',(x,y,z+.17),(x,y,z+.32),.25,.06,n=24)
        self.rod('Lamp',(x,y,z-.03),(x,y,z+.18),.095,.12,n=16)
        self.rod('Wrought',(x,y,z-.06),(x,y,z-.03),.105,.113,n=16)
        for i in range(8):
            a = i*pi/4
            self.rod('Anvil',(x+.106*cos(a),y+.106*sin(a),z-.03),
                     (x+.129*cos(a),y+.129*sin(a),z+.17),.007,n=6)


def siren(g,idx,side):
    """Unlit red lens and protection cage remain attached during the entire game."""
    x,y,z=SOCKETS[idx]
    y*=side
    if idx==0:
        # An inverted bracket on the fixed upper beam. The trolley runs below
        # the crossarm, and behind the descending conduit and the red globe.
        g.box('Wrought',(2.60,y,2.597),(.13,.202,.24))
        g.box('Anvil',(2.82,y,2.72),(.55,.142,.058))
        g.rod('Anvil',(x,y,z+.09),(x,y,2.71),.039,n=12)
        g.cable([(2.56,side*1.89,2.34),(2.56,side*1.89,2.66),(2.56,y,2.738),
                 (2.65,y,2.76),(2.98,y,2.76),(3.04,y,2.722),(x,y,z+.111)])
        # Junction box and four captive mounting screws on the fixed cage.
        g.box('Anvil',(2.528,side*1.93,2.24),(.161,.20,.236))
        g.box('Ochre',(2.615,side*1.93,2.24),(.018,.19,.218))
        for a in (-1,1):
            for b in (-1,1):
                g.bolt(2.626,side*1.93+.069*a,2.24+.085*b,.009)
        for zz in (2.212,2.247,2.282):
            g.box('Grease',(2.626,side*1.93,zz),(.012,.091,.012))
    else:
        # Wall plate bolted through the 34 cm timber jamb. Horn above beacon.
        g.box('Anvil',(7.245,y,z+.219),(.05,.242,.708))
        for a in (-.086,.086):
            for b in (-.084,.51): g.bolt(7.271,y+a,z+b,.017)
        g.beam('Wrought',(7.26,y,z-.128),(x+.061,y,z-.128),.142,.044)
        g.beam('Anvil',(7.24,y,z-.33),(x-.012,y,z-.14),.036)
        g.rod('Anvil',(7.251,y,z+.33),(7.372,y,z+.33),.086,n=14)
        g.rod('Wrought',(7.365,y,z+.33),(7.584,y,z+.33),.052,.151,n=20)
        g.band('Plated',7.576,7.597,y,z+.33,.138,.157)
        g.rod('Grease',(7.585,y,z+.33),(7.589,y,z+.33),.141,n=20)
        g.rod('Wrought',(7.585,y,z+.33),(7.628,y,z+.33),.053,.035,n=16)
        g.cable([(7.218,y,4.32),(7.236,y,3.98),(7.265,y,3.63),(7.276,y,3.10),
                 (7.282,y,2.96),(7.315,y,2.86)],.015)
        g.cable([(7.305,y,z+.30),(7.30,y,z+.19),(7.316,y,z-.066),
                 (7.372,y,z-.105),(x,y,z-.114)])
        for h in (3.17,3.54,4.16):
            g.box('Wrought',(7.25,y,h),(.084,.082,.026))
    # The dynamic lens is an ellipsoid of radii 9,9,12 cm. Recreate
    # the dormant glass just below that skin, leaving clearance for its flash.
    for i in range(-5,5):
        a,b=i*pi/14,(i+1)*pi/14
        g.rod('RubyLens',(x,y,z+.116*sin(a)),(x,y,z+.116*sin(b)),
              .087*cos(a),.087*cos(b),n=20,caps=False)
    for s in (-1,1):
        g.rod('Anvil',(x,y,z+s*.099),(x,y,z+s*.126),.109,.097,n=20)
        g.rod('AgedCopper',(x,y,z+s*.093),(x,y,z+s*.101),.106,n=20)
    for j in range(6):
        u=x+.101*cos(tau*(j+.5)/6)
        v=y+.101*sin(tau*(j+.5)/6)
        g.rod('Wrought',(u,v,z-.101),(u,v,z+.101),.006,n=6)


def exterior(g):
    # A slatted gable vent, snow cap, exposed rafters and corner straps.
    g.box('Grease',(7.197,0,5.683),(.176,1.52,1.041))
    for sign in (-1,1):
        g.beam('Pitch',(7.31,.793*sign,5.08),(7.31,.793*sign,6.263),.104,.104)
        g.beam('Weathered',(7.32,sign*.91,6.25),(7.32,0,6.71),.17,.13)
        g.beam('TaigaSnow',(7.36,sign*.91,6.326),(7.36,0,6.786),.18,.06)
        for z in (.52,3.47,4.22):
            g.box('Anvil',(7.303,sign*4.50,z),(.026,.255,.111))
            for y in (4.414,4.583): g.bolt(7.318,sign*y,z,.017)
        for h in (.41,2.29,4.16):
            for x in (-7.04,-3.6,0.,3.6,7.04):
                g.box('Wrought',(x,sign*4.71,h),(.36,.03,.106))
                for j in (-.122,.122):
                    g.rod('Plated',(x+j,sign*4.713,h),(x+j,sign*4.742,h),.024,n=6)
        # Door pulls and a wire drop for the hanging lamps.
        for z in (1.11,1.53):
            g.rod('Wrought',(7.267,sign*2.761,z),(7.448,sign*2.761,z),.023,n=10)
            g.rod('Anvil',(7.288,sign*2.761,z),(7.305,sign*2.761,z),.055,n=12)
        g.rod('Anvil',(7.448,sign*2.761,1.11),(7.448,sign*2.761,1.53),.025,n=12)
        g.beam('Anvil',(7.27,sign*2.43,4.44),(7.526,sign*2.43,4.44),.081,.047)
        for j in range(16):
            x=-7.55+j*1.0
            g.beam('Weathered',(x,sign*4.61,4.66),(x,sign*5.378,4.233),.095,.128)
        for j in range(6):
            y=sign*(.9+.724*j)
            z=7.65-.58*abs(y)
            length=.08+.21*(.5+.5*cos(j*5.13+sign))
            g.rod('TaigaSnow',(7.762,y,z),(7.762,y,z-length),.043,.005,n=7)
    for j in range(8):
        g.beam('Larch',(7.345,-.781,5.2+j*.129),(7.345,.781,5.2+j*.129),.106,.084)
    g.beam('Weathered',(7.349,-.93,5.111),(7.349,.93,5.111),.144,.112)
    # Metal braces around the stack and a capped smoke outlet.
    for j in range(5):
        z=7.153+j*.769
        r=.614-(z-4.64)*.031
        g.rod('Anvil',(-4.3,-2.8,z),(-4.3,-2.8,z+.055),r,n=18)
    for j in range(6):
        x=-4.3+.451*cos(j*pi/3)
        y=-2.8+.451*sin(j*pi/3)
        g.rod('Anvil',(x,y,11.50),(x,y,11.974),.035,n=6)
    g.rod('Anvil',(-4.3,-2.8,11.94),(-4.3,-2.8,12.19),.743,.161,n=18)
    g.rod('TaigaSnow',(-4.3,-2.8,12.01),(-4.3,-2.8,12.28),.758,.157,n=18)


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
        height=.21+(5 if sign>0 else 8)*.135
        for x in (-3.15,.26):
            g.beam('Cord',(x,sign*3.11,.141),(x,sign*3.11,height+.081),.044,.02)
            g.beam('Cord',(x,sign*3.11,height+.069),(x,sign*4.11,height+.069),.044,.025)
            g.beam('Cord',(x,sign*4.11,height+.069),(x,sign*4.11,.141),.044,.02)
            g.box('Anvil',(x,sign*3.106,height*.77),(.084,.048,.112))
    exterior(g)
    cage(g)
    for sign in (-1,1):
        for idx in (0,1): siren(g,idx,sign)


def cage(g):
    # Fixed iron grille. A 1.6 m central aperture is closed by a separate leaf.
    for x in (-.70,2.6):
        for y in (-1.88,-.85,.85,1.88):
            g.box('Anvil',(x,y,1.33),(.10,.10,2.52))
            g.box('Wrought',(x,y,.16),(.15,.179,.13))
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
    # Continuous track, with room for both hanger wheels at full travel.
    g.box('Wrought',(2.73,.82,2.547),(.084,3.68,.042))
    for y in (-.91,.91,1.83):
        g.box('Anvil',(2.65,y,2.548),(.14,.08,.04))
    for y in (-.812,2.64):
        g.box('Anvil',(2.73,y,2.598),(.072,.059,.094))
    for sign in (-1,1):
        for y in (.85,1.88):
            for z in (.171,1.25,2.479): g.bolt(2.65,sign*y,z,.019)
    # The rear clevis stays to the left of the moving one. Its hole remains
    # unobstructed along the X axis, even behind the captive pin.
    g.box('Anvil',(2.635,-.96,1.273),(.092,.149,.174))
    g.box('Wrought',(2.741,-.96,1.273),(.137,.082,.079))
    g.box('Anvil',(2.813,-.878,1.273),(.010,.236,.064))
    g.bolt(2.818,-.956,1.273,.019)
    g.band('Wrought',2.808,2.818,-.73,1.273,.021,.047)
    # A slatted log crib, chocks against rolling, varying bark, end checks.
    for j in range(10):
        g.box(g.r.choice(WOOD),(.475,(j-4.5)*.352,.166),(2.15,.346,.146))
    for s in (-1,1):
        for x in (-.263,1.05):
            g.beam('Weathered',(x,s*1.704,.23),(x,s*1.704,.788),.115)
            g.bolt(x+.058,s*1.704,.332,.023)
    for row in range(6):
        for j in range(10-row):
            y=(j-(9-row)/2)*.325
            front=g.r.uniform(1.11,1.39)
            g.log((front-.43)/2,y,.398+row*.277,g.r.uniform(.153,.166),front+.43)
    # Runner under the bundle, visible through the centre of the grille.
    for j in (-1,1):
        for x in (1.494,2.17):
            g.beam('Pitch',(x,.41*j,.096),(x,.41*j,.571),.116)
        g.box('Pitch',(1.83,.34*j,.644),(.92,.10,.055))
        g.beam('Weathered',(1.494,.41*j,.21),(2.17,.41*j,.504),.072)
    g.beam('Weathered',(2.172,.41,.172),(2.172,-.41,.172),.074)
    for j in range(5):
        g.box(g.r.choice(WOOD),(1.83,(j-2)*.204,.572),(.90,.20,.091))
    for y in (-.413,.413):
        for z in (.172,.48): g.bolt(2.231,y,z,.021)


def grille(g):
    for y in (-.834,.834):
        g.box('Wrought',(0,y,1.32),(.082,.083,2.37))
        v=y*.84
        g.box('Anvil',(.078,v,2.536),(.025,.079,.236))
        g.box('Anvil',(.055,v,2.456),(.058,.079,.072))
        g.rod('Grease',(-.035,v,2.618),(.035,v,2.618),.05,n=20)
        g.rod('Plated',(-.04,v,2.618),(.092,v,2.618),.022,n=14)
        for h in (2.456,2.618): g.bolt(.091,v,h,.018)
    for z in (.172,1.22,2.46):
        g.box('Wrought',(0,0,z),(.084,1.71,.081))
        for y in (-.834,.834):
            g.rod('Plated',(.04,y,z),(.058,y,z),.025,n=8)
    for j in range(-6,7):
        g.rod('Anvil',(0,j*.12,.17),(0,j*.12,2.46),.018,n=10)
    for s in (-1,1):
        for z in (.26,2.38):
            g.beam('Wrought',(.018,.819*s,z+(.157 if z<1 else -.157)),
                   (.018,.58*s,z+(-.084 if z<1 else .084)),.033,.061)
        for y in (.835,.59): g.bolt(.044,s*y,.174,.017)
    # Moving tongue is offset forward of the keeper by 14 mm. Neither plate
    # is painted across the hole. The keyed pin pulls out towards the player.
    g.box('Anvil',(.049,-.625,1.218),(.023,.422,.192))
    g.box('Wrought',(.079,-.556,1.273),(.049,.073,.081))
    g.box('Anvil',(.097,-.6125,1.273),(.010,.175,.064))
    g.band('Plated',.092,.102,-.73,1.273,.021,.047)
    for y in (-.791,-.46):
        for z in (1.149,1.282): g.bolt(.061,y,z,.012)
    g.bolt(.102,-.556,1.273,.016)
    for z in (1.11,1.34):
        g.rod('Wrought',(.045,-.41,z),(.14,-.41,z),.015,n=10)
    g.rod('Plated',(.14,-.41,1.11),(.14,-.41,1.34),.016,n=12)
    for z in (1.116,1.334):
        g.box('Anvil',(.017,-.41,z),(.024,.158,.062))
        g.rod('Anvil',(.014,-.41,z),(.061,-.41,z),.039,n=12)
    for j in range(7):
        h=1.145+j*.024
        g.rod('Grease',(.14,-.41,h),(.14,-.41,h+.019),.019,n=12)


def lock(g):
    # Rounded cast body with bevelled shoulders. +X is the lockpicking camera.
    rings=[]
    for x,r in ((-.045,.012),(-.040,.018),(.033,.018),(.041,.015),(.045,.009)):
        ring=[]
        for i,(y,z) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for j in range(6):
                a=(i+j/5)*pi/2
                ring.append((x,y*.091+r*cos(a),z*.069+r*sin(a)))
        rings.append(ring)
    for i in range(len(rings[0])):
        for j,(a,b) in enumerate(zip(rings,rings[1:])):
            g.quad('Brass' if j in (1,3) else 'Ochre',a[i-1],a[i],b[i],b[i-1])
        g.tri('Ochre',(-.045,0,0),rings[0][i],rings[0][i-1])
        g.tri('Brass',(.045,0,0),rings[-1][i-1],rings[-1][i])
    for z in (-.061,.061):
        g.box('AgedCopper',(.045,0,z),(.002,.193,.004))
        for side in (-1,1):
            g.rod('Ochre',(.045,.083*side,z),(.048,.083*side,z),.008,n=12)
            g.rod('Plated',(.048,.083*side,z),(.05,.083*side,z),.004,n=6)
    for side in (-1,1):
        y=.061*side
        g.rod('Grease',(0,y,.085),(0,y,.092),.024,n=18)
        g.rod('AgedCopper',(0,y,.091),(0,y,.096),.020,n=18)
        g.rod('AgedCopper',(-.057,y,-.057),(-.044,y,-.057),.008,n=14)
    arc=[(0,.061*cos(pi*j/24),.144+.061*sin(pi*j/24)) for j in range(25)]
    g.cable([(0,.061,.084),*arc,(0,-.061,.084)],.016,'Plated',16)
    # Captive pin passes through BOTH eyes. Its upper generator (17.3+1.6
    # cm) meets the inner arch (14.4+6.1-1.6 cm). Shoulder and flared head
    # keep the arch from slipping off while the spring pin retracts.
    g.rod('Wrought',(-.057,0,.173),(-.050,0,.173),.011,.016,n=20)
    g.rod('Plated',(-.050,0,.173),(.028,0,.173),.016,n=20)
    g.rod('Anvil',(-.024,0,.173),(-.019,0,.173),.036,n=20)
    g.rod('Wrought',(.019,0,.173),(.030,0,.173),.038,n=20)
    g.rod('Plated',(.030,0,.173),(.036,0,.173),.023,n=6)
    # Actual keyway is recessed, preserving WLGPickShot's 5.7 cm socket.
    g.band('Ochre',.045,.050,0,0,.034,.053,32)
    g.band('AgedCopper',.050,.053,0,0,.034,.049,32)
    g.band('Plated',.047,.055,0,0,.031,.035,28)
    g.rod('Brass',(.045,0,0),(.0555,0,0),.031,n=32)
    g.rod('Keyhole',(.0555,0,.009),(.0565,0,.009),.012,n=18)
    g.box('Keyhole',(.0565,0,-.011),(.001,.012,.030))
    for sign in (-1,1):
        g.rod('Keyhole',(.053,.042*sign,0),(.054,.042*sign,0),.004,n=10)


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
