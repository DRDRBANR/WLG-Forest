"""Generate WLG taiga conifers with nested, curved and twisted foliage sprays.

Run python3 -B Tools/crown.py. The engine assigns NeedleAtlas.png to the
TaigaNeedle slot. UV tiles count from top left, with the stem at bottom centre.
Both meshes in each LOD pair share the trunk axis and all major growth points.
Coordinates in this module are UE XYZ in metres. Only the writer swaps Y/Z.
"""
import json
import math
import random
import struct
from math import sin, cos, pi, tau
from generate import SEED, OUT, sub, dot, unit, cross, swap, linear
from winter_conifers import check_uv, lerp, radial
from check import read

FOLDER = OUT / 'Boreal'
SLOTS = ('TaigaBark', 'TaigaNeedle', 'TaigaSnow')
COLORS = ('72503c', '3b6151', 'd4e0ea')
UP = (0., 0., 1.)
# Height, trunk radius, max crown radius, lowest insertion, number of primary limbs.
SPEC = {'TaigaFir': (13., .194, 2.03, 1.93, 109),
        'TaigaPine': (12.95, .20, 1.82, 4.80, 90),
        'TaigaYoung': (2.12, .047, .68, .28, 42)}


def shift(p, v, s):
    return tuple(a+s*b for a,b in zip(p,v))


def curve(start, azimuth, span, rise, sag, turn):
    def point(t):
        return radial(start, azimuth+turn*t, span*t, rise*t-sag*sin(pi*t))
    return point


def tangent(line,t):
    return unit(sub(line(t+.001),line(t-.001)))


class Crown:
    def __init__(self):
        self.faces = {name:[] for name in SLOTS}
        self.fans = []

    def strip(self, material, rows):
        # Shared vertex normals, independent UVs along the seam of a stem.
        for first, last in zip(rows,rows[1:]):
            for a,b,c,d in zip(first,first[1:],last[1:],last):
                self.faces[material].extend(((a,b,c),(a,c,d)))

    def stem(self, line, radius, sides, steps):
        rows = []
        distance = 0.
        for j in range(steps+1):
            t = j/steps
            p = line(t)
            forward = tangent(line,t)
            if not j:
                guide = (1,0,0) if abs(forward[2])>.94 else UP
            else:
                distance += math.dist(p,previous)
            side = unit(cross(forward,guide))
            guide = cross(side,forward)
            ring = []
            for i in range(sides+1):
                u = i/sides
                a = tau*u
                n = shift(tuple(v*cos(a) for v in guide),side,sin(a))
                size = radius(t)*(1.+.041*cos(7*a+.36*t)+.023*sin(3*a+5*t))
                ring.append((shift(p,n,size),n,(u,-distance/1.53)))
            previous = p
            rows.append(ring)
        self.strip('TaigaBark',rows)

    def fan(self, line, width, tilt, roll, tile, steps=2, folded=False):
        rows, points = [], []
        # The central rib follows the wood. Each outer margin falls away,
        # making a pitched or twisted surface even when seen from below.
        for j in range(steps+1):
            t = j/steps
            p = line(t)
            f = tangent(line,t)
            s = unit(cross(f,UP))
            n = cross(s,f)
            angle = tilt+roll*(t-.38)
            right = shift(tuple(v*cos(angle) for v in s),n,sin(angle))
            normal = unit(cross(right,f))
            row = []
            for q in ((-1,0,1) if folded else (-1,1)):
                w = width*(.5+.045*sin(t*pi))
                pt = shift(p,right,w*q)
                if folded:
                    pt = shift(pt,normal,-abs(q)*w*.36)
                # Round out the lamina's normal field. Each face remains lit
                # from both sides in the masked foliage shader.
                ns = unit(shift(normal,right,q*(.51 if folded else .28)))
                uv = ((tile%2+.5+q*.497)*.5,(tile//2+.997-.994*t)*.5)
                row.append((pt,ns,uv))
            rows.append(row)
            points.append([v[0] for v in row])
        self.strip('TaigaNeedle',rows)
        self.fans.append((tile,points))

    def frost(self, line, start, end, size, rng, far):
        # Powder accumulates in narrow, broken drifts along the strongest ribs.
        # Tuck the skirt into the underlying spray rather than floating above it.
        rows = []
        for j in range(2 if far else 5):
            t = j if far else j/4
            f = start+(end-start)*t
            axis = tangent(line,f)
            s = unit(cross(axis,UP))
            top = cross(s,axis)
            centre = shift(line(f),s,size*rng(-.17,.17))
            bulge = (.28+.76*sin(pi*t)**.52) if not far else .77
            row = []
            for q in ((-1,1) if far else (-1,-.53,.1,.59,1)):
                w = size*bulge*rng(.83,1.10)
                h = .15 if far else .73-.85*q*q
                pt = shift(shift(centre,s,q*w),top,w*h)
                n = unit(shift(top,s,q*1.67))
                row.append((pt,n,((1+q)*.5,1.-t)))
            rows.append(row)
        self.strip('TaigaSnow',rows)


def tree(name, far=False):
    height, radius, spread, low, count = SPEC[name]
    pine, young = name=='TaigaPine', name=='TaigaYoung'
    seed = SEED+440+list(SPEC).index(name)
    rg = random.Random(seed).uniform
    g = Crown()
    wind = rg(0,tau)
    drift = height*rg(.011,.025)
    def axis(z):
        u=max(0,z/height)
        return radial((0.,0.,z),wind+.47*sin(5*u),drift*u*u,0)
    root = -.16 if young else -.55
    def trunk(t):
        return axis(root+(height*.986-root)*t)
    def girth(t):
        return radius*(1-.966*t**1.25)*(1+.17*math.exp(-t*35))
    if far:
        g.stem(trunk,girth,5 if young else 7,3 if young else 5)
    else:
        g.stem(trunk,girth,9 if young else 18,7 if young else 15)
        if not young:
            # Exposed lower bole with buttresses and short broken remnants.
            for j in range(7):
                a = j*tau/7+rg(-.23,.23)
                line = curve(axis(rg(.28,.62)),a,rg(.32,.54),-.85,.09,rg(-.13,.13))
                g.stem(line,lambda t: radius*(.58-.45*t),6,3)
            for j in range(17 if pine else 6):
                a,z = j*2.399963,rg(.67,low+.13)
                line = curve(axis(z),a,rg(.31,.77),rg(-.28,.2),rg(.01,.08),rg(-.16,.16))
                g.stem(line,lambda t:.032-.024*t,5,2)
                if j%3==0:
                    knot = curve(line(.69),a+.79,.22,.11,.015,.15)
                    g.stem(knot,lambda t:.014-.012*t,3,1)
    for i in range(count):
        r = random.Random(seed+1000+i).uniform
        u = (i+r(.09,.93))/count
        angle = wind+2.39996323*i+r(-.32,.32)
        z = low+(.976*height-low)*u
        shape = 1.-.91*u**2.12 if pine else .093+.907*(1-u)**.835
        length = spread*shape*r(.80,1.19)*(1+.067*cos(angle-wind))
        load = r(0,1)-.13*cos(angle-wind)+.055*u
        fall = r(-.18,.16) if pine else r(-.39,-.10)
        if young:
            fall = r(-.15,.11)
        rise = length*(fall*(1.-u)+(.6 if young else .4)*u*u)
        bend = r(-.169,.169)
        limb = curve(axis(z),angle,length,rise,length*r(.058,.136),bend)
        top = 3 if load>.61 else 2 if load>.22 else 1
        width = length*r(.51,.68)+(.081 if young else .18)
        tilt, roll = r(-.41,.41),r(-.57,.57)
        thick = min(radius*.38,length*.026+radius*.069)
        if far:
            # Two crossed leaf masses per limb preserve the profile without
            # modelling the branchlets between the leader and each tip.
            g.fan(limb,width*1.45,tilt,roll,top,1)
            g.fan(limb,width*1.15,tilt+1.39,roll*.52,2 if top==3 else 1,1)
            if not young and i%2==0:
                g.fan(limb,width*1.07,tilt-.76,-roll,top,1)
        else:
            g.stem(limb,lambda t:thick*(1-.92*t),4 if young or u>.27 else 5,2 if young or u>.69 else 3)
            g.fan(limb,width,tilt,roll,top,2 if young else 3,True)
            g.fan(limb,width*.65,tilt+1.38,-roll,0 if top<3 else 1,2)
        # Sunlit tips and pendant side growth have their own orientations
        # and snow loads. The same seeds also describe the distant outlines.
        for side in (-1,1):
            n = 3 if young or u>.84 else 5
            for j in range(n):
                t = .145+(.72*j/(n-1))+r(-.04,.04)
                a = angle+bend*t+side*r(.51,1.25)
                size = length*(1.15-t)*r(.37,.69)
                slope = r(-.48,.21) if pine else r(-.92,-.24)
                dz = size*(slope*(1-u)+.32*u)+.23*rise*(1.-t)
                twig = curve(limb(t),a,size,dz,size*r(.028,.16),r(-.31,.31))
                w = size*r(.62,.95)+width*.123
                snow = load+r(-.76,.46)
                cell = 3 if snow>.83 else 2 if snow>.33 else 1 if snow>.08 else 0
                bank = side*r(.16,1.37)
                twist = r(-.94,.83)
                if far:
                    if not young and j==0 and (pine or side==(-1 if i%2 else 1)):
                        g.fan(twig,w*1.49,bank,twist,cell,1)
                else:
                    g.fan(twig,w,bank,twist,cell,2,not young and (j==0 or (j==1 and u<.53)))
                    if j<2 and not young and u<.8:
                        g.fan(twig,w*.78,bank-1.42*side,-.22*twist,cell//2,2)
        if load>.49 and u<.89:
            g.frost(limb,r(.08,.27),r(.51,.82),width*r(.10,.18),r,far)
    # Terminal bud. Avoid the dead straight spindle above the last whorl.
    for j in range(3):
        t = height*(.948 if not young else .898)
        guide = curve(axis(t),j*tau/3,.022*height,height-t,0,.13)
        g.fan(guide,.038*height,.19*j,.23,2 if j==0 else 1,1 if far else 2)
    return g


def write(key, g, path, slots=SLOTS, colors=COLORS):
    blob, accessors, views, groups, materials = bytearray(),[],[],[],[]
    def pack(buf,typ,count,**bounds):
        integer = typ=='SCALAR'
        views.append(dict(buffer=0,byteOffset=len(blob),byteLength=len(buf),
                          target=34963 if integer else 34962))
        blob.extend(buf)
        accessors.append(dict(bufferView=len(views)-1,componentType=5125 if integer else 5126,
                              type=typ,count=count,**bounds))
        return len(accessors)-1

    for idx,material in enumerate(slots):
        pbr = dict(baseColorFactor=linear(colors[idx])+[1.],metallicFactor=0.,roughnessFactor=.92)
        materials.append(dict(name=material,pbrMetallicRoughness=pbr,doubleSided=idx==1))
        xyz,ns,uv=bytearray(),bytearray(),bytearray()
        for a,b,c in g.faces[material]:
            assert math.hypot(*cross(sub(b[0],a[0]),sub(c[0],a[0])))>1e-10
            for p,n,tex in (a,c,b):
                xyz.extend(struct.pack('<3f',*swap(p)))
                ns.extend(struct.pack('<3f',*swap(n)))
                uv.extend(struct.pack('<2f',*tex))
        n = len(xyz)//12
        bounds = list(zip(*struct.iter_unpack('<3f',xyz)))
        attr=dict(POSITION=pack(xyz,'VEC3',n,min=list(map(min,bounds)),max=list(map(max,bounds))),
                  NORMAL=pack(ns,'VEC3',n),TEXCOORD_0=pack(uv,'VEC2',n))
        indices=pack(struct.pack('<%dI'%n,*range(n)),'SCALAR',n)
        groups.append(dict(attributes=attr,indices=indices,material=idx,mode=4))
    doc=dict(asset=dict(version='2.0',generator='WLG Taiga'),scene=0,
             scenes=[dict(nodes=[0])],nodes=[dict(name=key,mesh=0)],
             meshes=[dict(name=key,primitives=groups)],materials=materials,
             accessors=accessors,bufferViews=views,buffers=[dict(byteLength=len(blob))])
    data=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    data+=b' '*(-len(data)%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(data)+len(blob),len(data),b'JSON')
                     +data+struct.pack('<I4s',len(blob),b'BIN\0')+blob)


def main():
    FOLDER.mkdir(parents=True,exist_ok=True)
    for name in SPEC:
        for far in (False,True):
            g=tree(name,far)
            key=name+('Far' if far else '')
            path=FOLDER/(key+'.glb')
            write(key,g,path)
            doc,meshes=read(path)
            check_uv(doc,path)
            assert len(doc['nodes'])==1 and list(meshes)==[key]
            assert tuple(k for k,_,_ in meshes[key])==SLOTS
            points=[p for layer in g.faces.values() for tri in layer for p,_,_ in tri]
            bounds=[tuple(round(fn(v),3) for v in zip(*points)) for fn in (min,max)]
            print(key,sum(map(len,g.faces.values())),'triangles,',len(g.fans),'fans,',bounds,flush=True)


if __name__=='__main__':
    main()
