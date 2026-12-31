"""Generate one original WLG trail light in metres. Only Lamp is emissive."""
import math as m
import random
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = next(p/'Tools' for p in HERE.parents if (p/'Tools/winter_conifers.py').is_file())
sys.dont_write_bytecode = True
if HERE != TOOLS:
    sys.path.insert(0, str(TOOLS))
from winter_conifers import OUT, Mesh, PALETTE, write_mesh, check_uv, read, lerp, radial

PALETTE.update({
    'Iron':'222635', 'Brass':'b78342', 'Cedar':'674331', 'CedarFurrow':'503429',
    'Lamp':'ffcb84', 'Velvet':'af1925', 'Holly':'d01c28',
})
rng = random.Random(351)
g=Mesh()
# L_Story overrides slot 9 on the existing WLG_Marker instance batch.
SLOTS = ('Cedar','Iron','TwSnow','CedarFurrow','Brass','Velvet','TwSilver','TwFir','Holly','Lamp')
# Turn only the hexagonal cage on the round socket. This keeps more of the
# mantle clear of corner stiles from the road without turning any instance.
CAGE = m.pi/10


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


def tack(a,r,z,size):
    """Domed brass pin with its hidden base buried in the band."""
    def rim(depth,radius):
        return [radial(polar(a,r+size*depth,z),a+m.pi/2,
                       radius*size*m.cos(i*m.pi/3),radius*size*m.sin(i*m.pi/3))
                for i in range(6)]
    base,lip=rim(0,1),rim(.72,.72)
    for i in range(6):
        g.quad('Brass',base[i-1],base[i],lip[i],lip[i-1])
        g.tri('Brass',lip[i-1],lip[i],polar(a,r+size,z))


def pole():
    # An octagonal split cedar post, iron shoe and two brass retaining bands.
    rings('Cedar',[(-.27,.086),(.31,.084),(1.89,.079),(1.989,.074)],8)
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
    for z in (.26,1.900):
        rings('Iron',[(z,.086),(z+.008,.092),(z+.054,.092),(z+.061,.086)],8)
        for i in range(8):
            tack((i+.5)*m.pi/4,.083,z+.031,.009)
    rings('Velvet',[(1.668,.084),(1.681,.089),(1.728,.085),(1.78,.089),(1.792,.084)],12)
    for z in (1.683,1.767):
        rings('Brass',[(z,.09),(z+.008,.09)],12)


def blade(mat,p,q,width,thickness):
    """A closed folded needle, with a bright keel and two shaded flanks."""
    a=m.atan2(q[1]-p[1],q[0]-p[0])
    mid=lerp(p,q,.38)
    left=radial(mid,a+m.pi/2,width,-thickness*.46)
    right=radial(mid,a-m.pi/2,width,-thickness*.46)
    ridge=(*mid[:2],mid[2]+thickness)
    for b,c in ((left,right),(right,ridge),(ridge,left)):
        g.tri(mat,p,b,c)
        g.tri(mat,c,b,q)


def branches(a):
    """Two hand-tied sprays, each with a rising centre and two drooping tips."""
    def at(t,r,z):
        return radial(polar(a,r,z),a+m.pi/2,t,0)
    base=at(0,.081,1.706)
    for j in range(-2,3):
        # A woody bent spine carries several fans of individual tapered needles.
        joint=at(j*.039,.124,1.79-.025*abs(j))
        tip=at(j*.101,.15+.019*(2-abs(j)),1.921-.091*abs(j))
        for start,end,radius in ((base,joint,.006),(joint,tip,.004)):
            g.rod('Cedar',start,end,radius,radius*.57,5,False)
        for i in range(7):
            u=(i+rng.uniform(.06,.45))/7
            start,end,t=(base,joint,u*2) if u<.5 else (joint,tip,u*2-1)
            root=lerp(start,end,t)
            angle=m.atan2(end[1]-start[1],end[0]-start[0])
            for side in (-1,1):
                length=rng.uniform(.058,.082)*(1-.32*u)
                direction=angle+side*rng.uniform(.63,.98)
                rise=rng.uniform(.018,.056)-.021*abs(j)
                shoot=radial(root,direction,length,rise)
                blade('TwFir',root,shoot,.013-.006*u,.007)
                for k in (-1,1):
                    endlet=radial(root,direction+k*.32,length*.88,rise+.013*k)
                    blade('TwSilver' if k==1 else 'TwFir',lerp(root,shoot,.14),endlet,.005,.0035)
                if (i+j+side)%3==0:
                    blade('TwSnow',(*root[:2],root[2]+.003),
                          lerp(shoot,(*root[:2],root[2]+.052),.14),.010,.007)

    # Three distinct berry clusters. Each fruit has a stem and a dark
    # calyx on the outer face, some catch a small cap of powder.
    for j in (-1,0,1):
        stalk=at(j*.078,.146,1.804-.024*abs(j))
        g.rod('Cedar',base,stalk,.004,.0024,4,False)
        for i,(dx,dr,dz) in enumerate(((-.021,.031,.009),(.021,.033,.015),
                                       (0,.039,-.022),(0,.018,.044))):
            r=rng.uniform(.015,.019)
            c=at(j*.078+dx,.146+dr,stalk[2]+dz)
            g.rod('Cedar',stalk,c,.002,.0016,4,False)
            bead('Holly',c,r,7)
            g.rod('CedarFurrow',radial(c,a,.86*r,0),radial(c,a,1.025*r,0),.004,.003,5)
            if i==3 or (i==1 and j>0):
                rings('TwSnow',[(c[2]+.71*r,.71*r),(c[2]+.98*r,.53*r),
                                (c[2]+1.10*r,.19*r)],6,c[:2])

    # Folded velvet bow. Its gold-edged tails curl away from the pole.
    g.rod('Velvet',base,at(0,.141,1.7),.026,.022,8,False)
    for side in (-1,1):
        loop=[at(side*t,r,z) for t,r,z in ((.006,.156,1.702),(.047,.158,1.715),
              (.101,.141,1.727),(.129,.109,1.72),(.097,.096,1.709),(.014,.122,1.699))]
        if side<0:
            loop.reverse()
        for p,q in zip(loop,loop[1:]):
            g.quad('Velvet',(*p[:2],p[2]-.019),(*q[:2],q[2]-.019),
                   (*q[:2],q[2]+.019),(*p[:2],p[2]+.019))
            g.rod('Brass',(*p[:2],p[2]+.019),(*q[:2],q[2]+.019),.0017,n=4,caps=False)
        prev=None
        for t,r,z,w in ((.008,.141,1.704,.018),(.033,.137,1.646,.024),
                        (.049,.114,1.572,.026),(.082,.137,1.495+.018*side,.028)):
            row=[at(side*t+w*k,r+dr,z+(.024 if not k and z<1.53 else 0))
                 for dr in (.0015,-.0015) for k in (-1,0,1)]
            if prev:
                for i in (0,1):
                    g.quad('Velvet',prev[i],row[i],row[i+1],prev[i+1])
                    g.quad('Velvet',prev[i+4],row[i+4],row[i+3],prev[i+3])
                    if z<1.53:
                        g.quad('Velvet',row[i],row[i+3],row[i+4],row[i+1])
                for i in (0,2):
                    g.rod('Brass',lerp(prev[i],prev[i+3],.5),
                          lerp(row[i],row[i+3],.5),.002,n=4,caps=False)
            prev=row
    bead('Velvet',at(0,.141,1.7),.029,9)
    tack(a,.164,1.7,.016)


def panel(i):
    """One of six splayed panes. The centre is physically open for Nanite.
    Broken highlights and ice along the bevels suggest clear glass without
    an opaque sheet, an alpha pass or an extra slot on the instance batch.
    """
    a,b=CAGE+m.tau*i/6,CAGE+m.tau*(i+1)/6
    def frame(t,u,offset=0):
        z=2.065+.445*u
        radius=.185+.041*u+offset
        return lerp(polar(a,radius,z),polar(b,radius,z),t)
    g.rod('Iron',frame(0,0),frame(0,1),.012,.015,8,False)
    for u in (.09,.864):
        g.rod('Iron',frame(0,u),frame(1,u),.005,n=5,caps=False)
        tack(a,.185+.041*u+.009,2.065+.445*u,.011)
    # Forged pointed arch with a brass keystone and scroll feet.
    for side in (-1,1):
        arc=[frame(.5+side*t,u,.004) for t,u in
             ((.5,.683),(.432,.784),(.286,.865),(0,.936))]
        for p,q in zip(arc,arc[1:]):
            g.rod('Iron',p,q,.006,n=5,caps=False)
        g.rod('Iron',frame(.5+.5*side,.21),frame(.5+.084*side,.009),.005,n=5,caps=False)
    bead('Brass',frame(.5,.935,.007),.012,5)

    # Tapered streak pairs, offset a few mm behind the black frame.
    def reflection(mat,t,u,width,slope,length):
        g.quad(mat,frame(t-width,u,-.008),frame(t+width,u,-.008),
               frame(t+slope+width*.24,u+length,-.008),
               frame(t+slope-width*.24,u+length,-.008))
    reflection('TwSnow',.105,.335+.033*(i%3),.021,.067,.366)
    reflection('TwSnow',.171,.516,.009,.031,.173)
    reflection('Lamp',.875,.124,.013,-.024,.195)
    reflection('Lamp',.826,.144,.006,-.013,.097)
    # Warm bevels catch the diffuser along the sill and in the two corners
    # of the transom. Leave the long central sight line completely clear.
    for left,right in ((.04,.5),(.5,.96)):
        g.quad('Lamp',frame(left,.022,-.008),frame(right,.022,-.008),
               frame(right,.045 if right==.5 else .084,-.008),
               frame(left,.045 if left==.5 else .084,-.008))
        g.quad('Lamp',frame(left,.925 if left==.5 else .872,-.009),
               frame(right,.925 if right==.5 else .872,-.009),
               frame(right,.981,-.009),frame(left,.981,-.009))
    for j in range(7):
        t=j/7
        g.tri('TwSnow',frame(t,.988,-.006),frame(t+.08,.964-rng.uniform(.004,.042),-.006),
              frame(t+1/7,.988,-.006))


def head():
    # The existing Path light is at z=2.16. Enclose it in the warm diffuser
    # instead of leaving it below a solid luminous hexagon.
    rings('Iron',[(1.951,.085),(1.966,.104),(1.989,.097),(2.011,.141),(2.033,.18)],12)
    rings('Brass',[(1.977,.103),(1.985,.106),(1.992,.103)],12)
    # Warm lozenges in the pierced gallery are visible from below on the trail.
    for i in range(12):
        def grille(t,u):
            z,r=1.989+.022*u,.099+.044*u
            return lerp(polar(i*m.pi/6,r,z),polar((i+1)*m.pi/6,r,z),t)
        g.quad('Lamp',grille(.13,.5),grille(.5,.13),grille(.87,.5),grille(.5,.87))
    rings('Iron',[(2.025,.181),(2.037,.215),(2.048,.215),(2.061,.189),(2.073,.193)],6,phase=CAGE)
    rings('Brass',[(2.039,.217),(2.046,.217)],6,phase=CAGE)
    rings('Brass',[(2.071,.106),(2.083,.113),(2.097,.094)],16)
    rings('Lamp',[(2.094,.088),(2.12,.122),(2.166,.134),(2.239,.140),
                  (2.31,.135),(2.372,.127),(2.418,.108),(2.46,.087),(2.488,.087)],20)
    rings('Brass',[(2.461,.089),(2.471,.091),(2.477,.089)],16)
    rings('Iron',[(2.476,.093),(2.502,.126),(2.512,.148)],12)
    for i in range(6):
        panel(i)
    # Double eave, snow mantle with a scalloped lip and a vented chimney.
    rings('Iron',[(2.50,.235),(2.516,.264),(2.536,.264),(2.552,.236),
                  (2.647,.1),(2.66,.08)],6,phase=CAGE)
    rings('Brass',[(2.519,.266),(2.527,.266)],6,phase=CAGE)
    rings('TwSnow',[(2.551,.231),(2.565,.241),(2.592,.212),(2.63,.151),
                    (2.661,.109),(2.674,.071)],24,snow=.009)
    rings('Iron',[(2.65,.079),(2.677,.099),(2.686,.099),(2.695,.071)],12)
    rings('Lamp',[(2.69,.06),(2.729,.06)],12)
    for i in range(12):
        a=i*m.tau/12
        g.rod('Iron',polar(a,.064,2.688),polar(a,.064,2.731),.009,n=5,caps=False)
    rings('Iron',[(2.723,.076),(2.731,.093),(2.755,.047),(2.773,.027)],12)
    rings('TwSnow',[(2.743,.074),(2.764,.053),(2.778,.022)],12,snow=.007)
    bead('Brass',(0,0,2.798),.032,10)
    rings('TwSnow',[(2.816,.027),(2.83,.019),(2.835,.008)],10,snow=.003)


def build():
    global g
    g=Mesh()
    rng.seed(351)
    pole()
    branches(.68)
    branches(.68+m.pi)
    head()
    assert set(g.f)==set(SLOTS)
    g.f={k:g.f[k] for k in SLOTS}
    return g


def export(path):
    name='Tw_Marker'
    build()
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
    export((OUT/'Dusk' if HERE==TOOLS else HERE)/'Tw_Marker.glb')
