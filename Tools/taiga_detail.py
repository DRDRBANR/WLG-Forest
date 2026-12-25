"""Generate tiling conifer bark and three close-up meshes registered to crown.py.
Run in the Blender Python environment with NumPy. Lengths are metres.
"""
import math
import random
import numpy as np
from crown import SPEC, FOLDER, tree, sub, unit, cross, shift, lerp
import dusk_surface as geo


def bark():
    """Seamless, vertically split bark with lifted edges and small islands of lichen."""
    geo.rng = np.random.default_rng(349211)
    x,y=geo.axes(1024,2048)
    def noise(u,v,a,b):
        return geo.noise(u,v,a,b)
    u=x+.023*noise(x,y,5,4)+.009*noise(x,y,15,7)+.002*noise(x,y,73,55)
    v=y+.025*noise(x,y,9,7)+.009*noise(x,y,40,25)
    plates=noise(u,v,24,7)
    veins=noise(u,v,58,14)
    pores=noise(u,v,170,54)
    scale=noise(u,v,40,52)
    grain=noise(x,y,490,336)
    cracks=np.exp(-np.square((plates+.22*veins+.08*pores)/.138))
    splits=np.exp(-np.square((veins+.36*pores+.13*grain)/.15))
    lift=(.53+.15*plates+.12*scale+.1*pores+.093*veins+.065*grain-.27*cracks-.15*splits)
    tone=lift+.051*noise(u,v,108,155)+.085*geo.rng.standard_normal(lift.shape,dtype='f')
    lichen=geo.smooth((noise(x,y,12,16)+.53*scale+.35*grain-.5)*2.5)
    geo.png('TaigaTrunk',np.stack([.158+tone*.48+.09*lichen,.092+tone*.438+.155*lichen,
                                    .068+tone*.385+.119*lichen],axis=-1))
    dx,dy=((np.roll(lift,1,i)-np.roll(lift,-1,i)) for i in (1,0))
    n=np.stack([dx*2.7,-dy*2.1,np.ones_like(lift)],axis=-1)
    n/=np.linalg.norm(n,axis=2,keepdims=True)
    geo.png('TaigaTrunk_N',n*.5+.5)
    # A single strip in UV space shades each shoot from dark stems to olive tips.
    u,v=geo.axes(128,128)
    green=np.stack([.076+.215*u+.076*v,.166+.278*u+.091*v,.127+.234*u+.09*v],axis=-1)
    green[:,:13,:]=np.array([.275,.153,.092])
    geo.png('TaigaBud',green)


def tips(key, branches=None):
    """Sample each distinct lower branch once, including tips outside the trail.
    Each blade folds around a ridge and shares the parent spray's direction.
    """
    r=random.Random(9311+(list(SPEC)+['TaigaFestive']).index(key)).uniform
    young=key in ('TaigaYoung','TaigaFestive')
    pine=key=='TaigaPine'
    points=[]; normals=[]; uv=[]; tris=[]
    def face(p,q,t,n,tex):
        k=len(points)
        points.extend((p,q,t))
        normals.extend([n]*3)
        uv.extend(tex)
        tris.append((k,k+1,k+2))
    def middle(row):
        return row[1] if len(row)==3 else lerp(row[0],row[1],.5)
    fans={}
    for tile,rows in (branches or tree(key,False)).fans:
        tip=middle(rows[-1])
        h=tip[2]
        if h>(7.5 if pine else 4.65) or h<.14:continue
        origin=middle(rows[-2])
        size=math.dist(origin,tip)
        if size<(.042 if young else .09):continue
        if math.hypot(*tip[:2])<(.16 if young else .67):continue
        identity=tuple(round(x,3) for x in tip)
        if identity in fans:continue
        fans[identity]=(math.hypot(*tip[:2])*r(.5,1.52)/(1+tile*.13),tile,origin,tip)
    needles=0
    chosen=sorted(fans.values(),reverse=True)[:170 if young else 198]
    for _,tile,start,end in chosen:
        axis=unit(sub(end,start))
        side=unit(cross(axis,(0,0,1.)))
        up=cross(side,axis)
        span=min(.17 if young else .255,math.dist(start,end)*.97)
        start=shift(end,axis,-span)
        end=shift(end,axis,r(.005,.030))
        reach=math.dist(start,end)
        # One tapered twig and a spiral of narrowing, forward-inclined needles.
        for t in (side,up):
            face(shift(start,t,-.0031),shift(start,t,.0031),end,unit(cross(t,axis)),
                 ((.02,.04),(.081,.04),(.05,.81)))
        phase=r(0,math.tau)
        steps=int(39+reach*172)
        for i in range(steps):
            age=(i+r(.1,.94))/steps
            root=lerp(start,end,age)
            a=phase+2.39996323*i+r(-.27,.27)
            out=shift(tuple(x*math.cos(a) for x in side),up,.82*math.sin(a))
            forward=unit(shift(out,axis,r(.15,.83)+.85*age**4))
            length=r(.028,.052) if not pine else r(.045,.074)
            tip=shift(root,forward,length*(1-.33*age**6))
            blade=unit(cross(forward,axis))
            top=cross(blade,forward)
            radius=length*r(.028,.049)
            l=shift(root,blade,-radius)
            h=shift(root,blade,radius)
            mid=shift(lerp(root,tip,.20),top,.88*radius)
            tone=r(.24,.56)+age*.14
            tex=((tone,.12),(tone+.095,.58),(tone+.275,.96))
            face(l,mid,tip,unit(shift(top,blade,-.63)),tex)
            face(mid,h,tip,unit(shift(top,blade,.63)),tex)
            needles+=1
    assert len(chosen)>65 and needles>4500
    arr=np.array(points)
    assert np.isfinite(arr).all() and np.min(arr[:,2])>0
    if branches is None:
        geo.glb(key+'Tips',arr,np.array(normals),np.array(uv),np.array(tris))
    else:
        branches.faces['PorchTips']=[tuple((points[i],normals[i],uv[i]) for i in tri) for tri in tris]
    print(key,len(chosen),'shoots',needles,'needles',len(tris),'triangles')


def porch():
    """Grow each bough through the actual wire and bauble anchors."""
    from festive import new_year_tree, Mesh, RNG_SEED, polish
    from crown import Crown, write, SLOTS, COLORS, curve
    limbs=Crown()
    r=random.Random(9217).uniform
    limbs.stem(lambda t:(0.,0.,-.13+t*3.27),lambda t:.102-.09*t,14,9)
    def branch(a,b,azimuth,width):
        size=math.dist(a,b)
        def limb(t):
            return shift(lerp(a,b,t),(0,0,1),-.08*size*math.sin(math.pi*t))
        limbs.stem(limb,lambda t:.019-.016*t,5,4)
        snowy=r(0,1)>.38
        limbs.fan(limb,width*3.05,r(-.25,.25),r(-.31,.27),3 if snowy else 2,5,True)
        limbs.fan(limb,width*2.35,1.27,r(-.43,.43),0,3)
        if snowy:limbs.frost(limb,.14,.77,width*.51,r,False)
        # Beyond the hanging hook the branch forks over the wire. Fill the space
        # between whorls with shorter new growth, leaving the ornaments visible.
        extension=curve(limb(.73),azimuth,.33*size,.08*size,.026*size,.04)
        limbs.fan(extension,width*.95,r(-.48,.48),.17,1,3,True)
        high=curve(shift(a,(0,0,1),.085),azimuth+.248,.925*size,-.315*size,.065*size,.028)
        limbs.fan(high,width*2.9,r(-.61,.64),.33,1 if snowy else 0,4,True)
        limbs.fan(high,width*2.34,r(.8,1.34),.22,2 if snowy else 1,4,True)
        for side in (-1,1):
            bud=curve(limb(.84),azimuth+side*.86,.23*size,r(-.05,.08)*size,.034,.1*side)
            limbs.fan(bud,width*.79,r(-.7,.7),.12,1,3,True)
            for j in range(6):
                t=.075+.145*j
                length=(1-t)*size*r(.49,.65)
                twig=curve(limb(t),azimuth+side*r(.73,1.24),length,
                           length*r(-.64,.35),.107*length,.1*side)
                limbs.fan(twig,.75*length+.065,side*r(.17,1.32),r(-.42,.42),
                          int(r(.02,3.8) if snowy else r(.02,2.6)),3,True)
    decor=Mesh()
    decor.centers=[]
    new_year_tree(decor,random.Random(RNG_SEED+2),branch)
    for k,triangles in decor.f.items():
        def convert(a,b,c):
            n=unit(cross(sub(b,a),sub(c,a)))
            if k in ('Gilt','Cranberry'):
                for center,size in decor.centers:
                    if all(abs(math.dist(pt,center)-size)<1e-6 for pt in (a,b,c)):
                        return tuple((pt,unit(sub(pt,center)),tex) for pt,tex in
                                     zip((a,b,c),((0,0),(1,0),(.5,1))))
            return ((a,n,(0,0)),(b,n,(1,0)),(c,n,(.5,1)))
        limbs.faces[k]=[convert(*tri) for tri in triangles]
    tips('TaigaFestive',limbs)
    colors={'Lamp':'ffb74c','Cranberry':'bf1531','Gilt':'ffbc42','PineNeedles':'1e372e','PorchTips':'345442'}
    path=FOLDER/'TaigaFestive.glb'
    write('TaigaFestive',limbs,path,SLOTS+tuple(colors),COLORS+tuple(colors.values()))
    polish(path)


if __name__=='__main__':
    geo.OUT=FOLDER
    bark()
    for species in SPEC:tips(species)
    porch()
