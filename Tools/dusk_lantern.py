"""Generate one original WLG trail light in metres. Only Lamp is emissive."""
import math as m
import random
import json
import struct
from winter_conifers import OUT, Mesh, PALETTE, write_mesh, check_uv, read, lerp, radial

PALETTE.update({
    'Iron':'222635', 'Brass':'b78342', 'Cedar':'674331', 'CedarFurrow':'503429',
    'Lamp':'ffcb84', 'Velvet':'af1925', 'Holly':'d01c28',
})
rng = random.Random(351)
g=Mesh()


def polar(a,r,z):
    return r*m.cos(a),r*m.sin(a),z


def rings(name,profile,n=12,center=(0,0),snow=0,phase=0):
    """Turn a bottom-to-top silhouette. Offset snow lips gently at the hem."""
    prev=None
    for z,r in profile:
        ring=[]
        for i in range(n):
            angle=phase+m.tau*i/n
            drift=snow*min(1,r*6.)
            x,y,_=polar(angle,r+drift*rng.uniform(-.72,.72),z)
            ring.append((x+center[0],y+center[1],z+drift*rng.uniform(-.8,.8)))
        for i in range(n):
            if prev:
                g.quad(name,prev[i-1],prev[i],ring[i],ring[i-1])
            else:
                g.tri(name,ring[i],ring[i-1],(*center,z))
        prev=ring
    for i in range(n):
        g.tri(name,ring[i-1],ring[i],(*center,z))


def bead(name,p,r,n=7):
    x,y,z=p
    rings(name,[(z-r*.94,r*.33),(z-r*.54,r*.85),(z,r),
                (z+r*.64,r*.8),(z+r*.96,r*.31)],n,(x,y))


def pole():
    # An octagonal split cedar post, iron shoe and two brass retaining bands.
    rings('Cedar',[(-.27,.086),(.31,.084),(1.96,.079),(2.14,.074)],8)
    rings('Iron',[(-.23,.091),(.12,.091),(.14,.099),(.18,.099),(.19,.084)],8)
    rings('TwSnow',[(-.125,.282),(.006,.273),(.048,.209),(.091,.118),(.086,.048)],21,snow=.031)
    for i in range(8):
        a=i*m.pi/4
        for j in range(4):
            t=rng.uniform(.09,.88)
            z=rng.uniform(.27,1.30)
            h=rng.uniform(.1,.48)
            def on_face(q,z):
                r=.0849-.003*(z-.31)
                return lerp(polar(a,r,z),polar(a+m.pi/4,r,z),q)
            g.tri('CedarFurrow',on_face(t-.028,z),on_face(t+.028,z),on_face(t+.03,z+h))
    for z in (.26,1.976):
        rings('Iron',[(z,.086),(z+.008,.092),(z+.054,.092),(z+.061,.086)],8)
        for i in range(8):
            bead('Brass',polar((i+.5)*m.pi/4,.086,z+.031),.008,5)
    rings('Velvet',[(1.668,.084),(1.681,.089),(1.728,.085),(1.78,.089),(1.792,.084)],12)
    for z in (1.683,1.767):
        rings('Brass',[(z,.089),(z+.008,.089)],12)


def branches(a):
    # Three sprigs fastened to each side by a red velvet sash.
    p=polar(a,.087,1.735)
    for j in range(-1,2):
        angle=a+j*1.12
        q=radial(p,angle,.164 if j else .107,.142 if j else .188)
        g.rod('Cedar',p,q,.006,.003,5)
        for i in range(6):
            for side in (-1,1):
                u=(i+rng.random()*.42)/7
                root=lerp(p,q,u)
                end=radial(root,angle+side*.82,rng.uniform(.052,.09)*(1-.32*u),
                           rng.uniform(.015,.057))
                r=.019-.008*u
                g.rod('TwFir' if i%2 else 'TwSilver',root,end,r,.0018,4)
                if (i+j)%3==0:
                    g.rod('TwSnow',(root[0],root[1],root[2]+r*.69),
                          (end[0],end[1],end[2]+.003),r*.78,.002,5)
    for i in range(8):
        bead('Holly',polar(a+rng.uniform(-.41,.41),rng.uniform(.126,.154),
                           rng.uniform(1.727,1.812)),rng.uniform(.013,.019))
    for side in (-1,1):
        a2=a+side*.64
        points=[p,radial(p,a2,.035,-.056),radial(p,a2,.05,-.147),radial(p,a2,.073,-.193)]
        for start,end in zip(points,points[1:]):
            g.rod('Velvet',start,end,.019,.016,5)
    bead('Brass',polar(a,.117,1.721),.016)


def head():
    rings('Iron',[(2.04,.082),(2.05,.094),(2.085,.094),(2.096,.074),
          (2.12,.071),(2.16,.116),(2.194,.164),(2.208,.194),(2.22,.194)],12)
    rings('Brass',[(2.072,.095),(2.081,.095)],12)
    rings('Iron',[(2.212,.209),(2.231,.209),(2.242,.18),(2.26,.172)],6)
    rings('Brass',[(2.228,.211),(2.234,.211)],6)
    rings('Lamp',[(2.255,.151),(2.605,.205)],6)
    rings('Iron',[(2.25,.17),(2.263,.17)],6)
    rings('Iron',[(2.597,.227),(2.608,.249),(2.629,.249),
                  (2.649,.215),(2.725,.069),(2.736,.063)],6)
    rings('Brass',[(2.618,.25),(2.626,.25)],6)
    # Tapered corner stiles and tracery, set proud of the six glass panels.
    for i in range(6):
        a=m.tau*i/6
        b=m.tau*(i+1)/6
        def frame(t,u):
            z=2.255+.35*u
            r=.162+.054*u
            return lerp(polar(a,r,z),polar(b,r,z),t)
        g.rod('Iron',frame(0,0),frame(0,1),.018,.021,8)
        g.rod('Iron',frame(-.024,.093),frame(1.024,.093),.006,n=5)
        g.rod('Iron',frame(0,.852),frame(1,.852),.006,n=5)
        for t in (0.,1.):
            g.rod('Iron',frame(t,.685),frame(.5,.996),.005,n=5)
            g.rod('Iron',frame(t,.268),frame(.5,.006),.005,n=5)
        bead('Brass',frame(0,.859),.023)
        bead('Brass',frame(0,.085),.02)
    # Slightly uneven mantle and a blackened finial rising from its centre.
    rings('TwSnow',[(2.646,.212),(2.666,.234),(2.689,.211),(2.725,.155),
                    (2.758,.088),(2.76,.033)],24,snow=.013)
    rings('Iron',[(2.727,.036),(2.77,.043),(2.781,.035),(2.798,.019)],12)
    bead('Brass',(0,0,2.805),.026,10)
    rings('TwSnow',[(2.82,.024),(2.83,.019),(2.835,.008)],10,snow=.003)


def export():
    name='Tw_Marker'
    path=OUT/'Dusk'/(name+'.glb')
    path.parent.mkdir(parents=True,exist_ok=True)
    write_mesh(name,g,path)
    raw=path.read_bytes()
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    for mat in doc['materials']:
        if mat['name']=='Lamp':
            mat['emissiveFactor']=[1,.40,.086]
        if mat['name'] in ('Iron','Brass'):
            mat['pbrMetallicRoughness'].update(metallicFactor=.69,roughnessFactor=.39)
    js=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    js+=b' '*(-len(js)%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(raw)-size+len(js),len(js),b'JSON')
                     +js+raw[20+size:])
    doc,models=read(path)
    check_uv(doc,path)
    assert [mat['name'] for mat in doc['materials']].count('Lamp')==1
    assert len(doc['nodes'])==len(doc['meshes'])==1
    print(name,sum(len(x)//36 for _,x,_ in models[name]),'triangles',path.stat().st_size)


if __name__=='__main__':
    pole()
    branches(.68)
    branches(.68+m.pi)
    head()
    export()
