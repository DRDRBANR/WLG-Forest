"""Generate WLG dusk conifers in metres using just Python 3 and the base GLBs.

Run python3 -B Tools/winter_conifers.py. No external models or images needed.
An irregular spiral carries each primary bough. A bough has young tips, a
hanging skirt of shoots and a separate, rounded, wind-scoured layer of snow.
"""
import math as m
import random
import struct
import json
from collections import defaultdict, Counter

from generate import OUT, SEED, Mesh, sub, dot, unit, cross, swap, linear
from check import read

PALETTE = {
    "TwBark": "523f38", "TwBarkRidge": "76533e",
    "TwInner": "162f2c", "TwFir": "285044", "TwPine": "28514c",
    "TwSilver": "3e655d", "TwSnow": "c0cfda",
}
KINDS = ('FirA', 'FirB', 'PineA', 'PineB', 'FirDistant', 'PineDistant')
TAU = m.tau


def add(a,b):
    return tuple(x+y for x,y in zip(a,b))


def lerp(a,b,t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))


def radial(p,a,d,z):
    return p[0]+m.cos(a)*d, p[1]+m.sin(a)*d, p[2]+z


def tree(kind, height, radius):
    rng = random.Random(SEED+KINDS.index(kind)+509)
    r = rng.uniform
    pine = kind.startswith('Pine')
    far = kind.endswith('Distant')
    g = Mesh()
    # Slight lean, with the first two metres kept concentric with collision.
    wind = r(0, TAU)
    bend = r(.08,.33)
    def axis(z):
        u=max(0,z/height)
        return radial((0,0,z),wind+.5*m.sin(6*u),bend*u*u,0)
    def girth(z):
        return max(.017, radius*(1-.89*max(0,z/height)**1.11))
    n = 8 if far else 20
    ridge=[r(.91,1.04) for _ in range(n)]
    prev=None
    for z in ([-.55,.18,.75,height*.45,height*.85,height*.998] if far else
              [-.55,.12,.33,.79,1.9,3.8,5.9,height*.7,height*.83,height*.94,height*.998]):
        ring=[]
        for i in range(n):
            angle=TAU*(i+r(-.08,.08))/n+.012*z
            diam=girth(z)*ridge[i]*r(.98,1.02)
            ring.append(radial(axis(z),angle,diam,0))
        if prev:
            for i in range(n):
                mat='TwBarkRidge' if not far and (ridge[i]>.994 or rng.random()<.1) else 'TwBark'
                g.quad(mat,prev[i-1],prev[i],ring[i],ring[i-1])
        prev=ring
    for i in range(n):
        g.tri('TwBark',ring[i-1],ring[i],axis(height))

    # Each tuft uses arched cross-sections, tapering to a drooping point.
    # Rings run counter-clockwise around the signed growth direction.
    def tuft(mat, a, b, w, h, arc, n=4, steps=(.34,.68)):
        dx,dy,_=sub(b,a)
        f=1/m.hypot(dx,dy)
        vx,vy=-dy*f,dx*f
        prev=None
        drift=r(-.25,.25)*w
        for t in steps:
            q=lerp(a,b,t)
            bulge=m.sin(t*m.pi)
            width=bulge**.64*r(.89,1.09)
            ring=[]
            for j in range(n):
                phi=j*TAU/n
                v=width*w*m.cos(phi)*r(.88,1.09)+drift*bulge
                up=width*h*m.sin(phi)*r(.86,1.08)+arc*bulge
                ring.append((q[0]+v*vx,q[1]+v*vy,q[2]+up))
            for j in range(n):
                if prev:
                    g.quad(mat,prev[j-1],prev[j],ring[j],ring[j-1])
                else:
                    g.tri(mat,a,ring[j],ring[j-1])
            prev=ring
        for j in range(n):
            g.tri(mat,ring[j-1],ring[j],b)

    if not far:
        # Buttress roots sunk into the snow, flaked bark and bare snags.
        for j in range(7):
            phi=TAU*j/7
            g.rod('TwBark',axis(r(.28,.65)),radial(axis(0),phi,r(.27,.46),-.22),
                  radius*.59,.025,5,False)
        for j in range(104 if pine else 54):
            phi=r(0,TAU)
            z=r(-.14,height*(.55 if pine else .33))
            p=radial(axis(z),phi,girth(z)*.907,0)
            q=radial(axis(z),phi,girth(z)*1.062,r(.07,.34))
            g.rod(rng.choice(('TwBark','TwBarkRidge')),p,q,r(.009,.028),.0025,3)
        for j in range(24 if pine else 12):
            phi=r(0,TAU)
            z=r(.62,height*(.47 if pine else .24))
            p=axis(z)
            length=r(.27,1.04)
            q=radial(p,phi,length,r(-.48,.21))
            g.rod('TwBark',p,q,.032,.009,5)
            if j%3:
                start=lerp(p,q,r(.58,.8))
                g.rod('TwBark',start,radial(start,phi+r(-.85,.85),.18,r(.04,.2)),.012,.003,4)
    num=(61 if pine else 71) if far else (90 if pine else 101)
    bottom=.406 if pine else .149
    width={'PineA':1.72,'PineB':2.17,'PineDistant':1.63,
           'FirA':2.02,'FirB':2.23,'FirDistant':2.04}[kind]
    phase=r(0,TAU)
    for i in range(num):
        u=(i+r(0,.71))/num
        z=height*(bottom+(.992-bottom)*u)
        phi=phase+i*2.399963+r(-.34,.34)
        profile=(1-.92*u**2.05) if pine else (.092+.908*(1-u)**.9)
        length=width*profile*r(.75,1.18)*(.95+.08*m.cos(phi-wind))
        thick=(length*.57+.44)*r(.89,1.13)
        # Snow load droops older spruce boughs more than the younger shoots.
        fall=(r(-.31,.10) if pine else r(-.64,-.29))*(1-u)+.14*u
        base=axis(z)
        curve=r(-.22,.22)
        sag=r(-.079,.024)
        def limb(t):
            return radial(base,phi+curve*t,length*t,length*(fall*t+sag*m.sin(m.pi*t)))
        end=limb(1)
        green='TwPine' if pine else 'TwFir'
        tint='TwInner' if i%4==0 else green
        windward=m.cos(wind-phi)
        cover=r(.77,1.14)-.12*windward
        snowy=rng.random()<.84+.085*u-.09*windward
        if far:
            tuft(green,base,end,.23*thick,.24*thick,-.015*length)
            tuft('TwInner',radial(base,phi,.01,-.33*thick),limb(.51),.21*thick,
                 .32*thick,.056*thick,4,(.34,))
            if snowy:
                tuft('TwSnow',limb(.04),limb(.95),.28*thick,.22*thick,
                     .192*thick+sag*length,5,(.51,))
            for side in (-1,1):
                p=limb(.44)
                tip=radial(p,phi+curve+side*r(.49,.91),.54*length,
                           (fall*.48-r(.06,.22))*length)
                tuft('TwSnow' if snowy and side==1 and i%3 else green,
                     p,tip,.151*thick,.142*thick,.026*thick,3,(.44,))
            continue
        mid=limb(.46)
        g.rod('TwBark',base,mid,.037*thick,.023*thick,5,False)
        g.rod('TwBark',mid,limb(.89),.023*thick,.006*thick,4,False)
        tuft('TwInner',limb(.045),end,.179*thick,.17*thick,sag*length)
        tuft('TwInner',radial(base,phi,.01,-.34*thick),limb(.49),.178*thick,
             .29*thick,.058*thick,4,(.42,))
        if snowy:
            tuft('TwSnow',limb(.07),limb(r(.82,.99)),.188*cover*thick,
                 .171*cover*thick,.178*thick+sag*length,5,(.35,.72))
        # Lateral sprays bear discontinuous patches and smaller swept tips.
        for side in (-1,1):
            count=3 if u<.74 else 2
            for j in range(count):
                t=.23+(.55*j/(count-1))+r(-.066,.066)
                p=limb(t)
                angle=phi+curve*t+side*r(.53,1.09)
                span=length*(1.16-t)*r(.41,.70)
                dz=span*(fall*.78-r(.17,.55))
                tip=radial(p,angle,span,dz)
                scale=thick*(1-.47*t)
                intact=snowy and rng.random()<.67
                tuft(tint,p,tip,.153*scale,.144*scale,.048*scale,4,(.5,))
                if intact:
                    top=lerp(p,tip,r(.68,.93))
                    tuft('TwSnow',p,top,.172*scale*cover,.148*scale*cover,
                         .145*scale,3,(.38,.74))
                if u<.88:
                    bud=lerp(p,tip,.55)
                    for sign in (side if (i+j)%3 else -side,):
                        spray=angle+sign*r(.47,1.06)
                        tail=radial(bud,spray,span*r(.32,.68),dz*.47-r(.05,.21)*scale)
                        col=green if sign==side else 'TwSilver'
                        tuft(col,bud,tail,.079*scale,.078*scale,.019*scale,3,(.47,))
        if u<.86:
            bud=limb(.76)
            for k in (-1,0,1):
                tip=radial(bud,phi+curve+k*.62,length*r(.19,.34),
                           length*(.25*fall+r(-.13,.01)))
                tuft(green,bud,tip,.053*thick,.087*thick,.05*thick,3,(.4,))
    # Exact same height as the reference tree, including its leader.
    ymax=max(v[2] for group in g.f.values() for tri in group for v in tri)
    if ymax>height:
        for name,group in g.f.items():
            group[:]=[tuple((x,y,z*height/ymax if z>0 else z) for x,y,z in f) for f in group]
    return g


def write_mesh(key,mesh,path):
    binary=bytearray()
    accessors=[]
    views=[]
    groups=[]
    materials=[]
    def pack(buf,typ,count,**bounds):
        integer=typ=='SCALAR'
        views.append(dict(buffer=0,byteOffset=len(binary),byteLength=len(buf),
                          target=34963 if integer else 34962))
        binary.extend(buf)
        accessors.append(dict(bufferView=len(views)-1,componentType=5125 if integer else 5126,
                              type=typ,count=count,**bounds))
        return len(accessors)-1

    for material,group in mesh.f.items():
        pbr=dict(baseColorFactor=linear(PALETTE[material])+[1.],metallicFactor=0.,
                 roughnessFactor=.93 if material=='TwSnow' else .84)
        materials.append(dict(name=material,pbrMetallicRoughness=pbr))
        normal=defaultdict(lambda:(0,0,0))
        faces=[]
        for a,b,c in group:
            fn=unit(cross(sub(b,a),sub(c,a)))
            for p in (a,b,c):
                normal[p]=add(normal[p],fn)
            faces.append((fn,(a,c,b)))
        xyz,ns,uv=bytearray(),bytearray(),bytearray()
        for fn,triangle in faces:
            # Locally project onto the best-conditioned plane, not a global
            # top-down plane. Vertical bark and edge-on snow still have area.
            omit=max(range(3),key=lambda j:abs(fn[j]))
            j,k=(omit+1)%3,(omit+2)%3
            f=1 if fn[omit]<0 else -1
            # Rebase by whole tiles. The UVs stay accurate in half precision,
            # including the thinnest slivers of bark near the crown.
            u0,v0=round(triangle[0][j]),round(triangle[0][k])
            for p in triangle:
                raw=normal[p]
                smooth=unit(raw) if m.hypot(*raw)>1e-8 else fn
                amount=.81 if material=='TwSnow' else .61
                n=unit(lerp(fn,smooth,amount)) if dot(fn,smooth)>.12 else fn
                xyz.extend(struct.pack('<3f',*swap(p)))
                ns.extend(struct.pack('<3f',*swap(n)))
                uv.extend(struct.pack('<2f',p[j]-u0,f*(p[k]-v0)))
        n=3*len(faces)
        bounds=list(zip(*struct.iter_unpack('<3f',xyz)))
        attr=dict(POSITION=pack(xyz,'VEC3',n,min=list(map(min,bounds)),max=list(map(max,bounds))),
                  NORMAL=pack(ns,'VEC3',n),TEXCOORD_0=pack(uv,'VEC2',n))
        idx=pack(struct.pack('<%dI'%n,*range(n)),'SCALAR',n)
        groups.append(dict(attributes=attr,indices=idx,material=len(materials)-1,mode=4))
    doc=dict(asset=dict(version='2.0',generator='WLG Winter Conifers'),
             scene=0,scenes=[dict(nodes=[0])],nodes=[dict(name=key,mesh=0)],
             meshes=[dict(name=key,primitives=groups)],materials=materials,
             accessors=accessors,bufferViews=views,buffers=[dict(byteLength=len(binary))])
    data=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    data+=b' '*(-len(data)%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(data)+len(binary),len(data),b'JSON')
                     +data+struct.pack('<I4s',len(binary),b'BIN\0')+binary)


def check_uv(doc,path):
    raw=path.read_bytes()
    blob=raw[28+struct.unpack_from('<I',raw,12)[0]:]
    for prim in doc['meshes'][0]['primitives']:
        attrs=prim['attributes']
        acc=doc['accessors'][attrs['TEXCOORD_0']]
        view=doc['bufferViews'][acc['bufferView']]
        off=view['byteOffset']
        values=struct.iter_unpack('<2f',blob[off:off+view['byteLength']])
        assert acc['count']==doc['accessors'][attrs['POSITION']]['count']
        for _ in range(acc['count']//3):
            a,b,c=[struct.unpack('<2e',struct.pack('<2e',*next(values))) for i in range(3)]
            det=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
            assert det>1e-8, (path,det)


def main():
    directory=OUT/'Meshes'
    counts=Counter(v['mesh'] for v in json.loads((OUT/'placements.json').read_text())['objects'])
    total=0
    for kind in KINDS:
        key='Tw_'+kind
        orig,_=read(directory/(kind+'.glb'))
        acc=[q for q in orig['accessors'] if 'max' in q]
        height=max(q['max'][1] for q in acc)
        radius=next(q['max'][0] for q in acc if q['min'][1]<0)
        mesh=tree(kind,height,radius)
        path=directory/(key+'.glb')
        write_mesh(key,mesh,path)
        doc,models=read(path)
        check_uv(doc,path)
        assert len(doc['nodes'])==1 and set(models)=={key}
        size=sum(len(x)//36 for _,x,_ in models[key])
        total+=size*counts[kind]
        print(key,size,'faces,',round(height,3),'m,',path.stat().st_size,'bytes',flush=True)
    print(total,'faces in all instances before visibility tests')


if __name__=='__main__':
    main()
