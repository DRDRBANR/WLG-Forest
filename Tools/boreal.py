"""Generate one portable winter layout. Lengths in metres; XY as in UE, angles in degrees."""
from pathlib import Path
from collections import defaultdict, Counter
import math as m
import json, random, re, sys, argparse
import numpy as np
import generate as base
import dusk_surface as geo

DATA = base.OUT
ASSETS = DATA / 'Boreal'
W, H = 192, 160
def write(path, value):
    path.write_text(json.dumps(value, separators=(',', ':'), allow_nan=False)+'\n', encoding='utf8')

def frame(building, x, y):
    a=m.radians(building['yaw'])
    c,s=m.cos(a),m.sin(a)
    return (building['xy'][0]+x*c-y*s, building['xy'][1]+x*s+y*c)

def ease(a,b,x):
    return geo.smooth((x-a)/(b-a))

def routes(paths, x, y):
    d=np.full((len(y),x.size),225.,dtype='f')
    for line in paths:
        for (u,v),(xx,yy) in zip(line,line[1:]):
            dx,dy=xx-u,yy-v
            if dx*dx+dy*dy<1.e-6: continue
            ix=slice(*x[0].searchsorted([min(u,xx)-15,max(u,xx)+15]))
            iy=slice(*y[:,0].searchsorted([min(v,yy)-15,max(v,yy)+15]))
            a=x[:,ix]-u;b=y[iy,:]-v
            f=np.clip((a*dx+b*dy)/(dx*dx+dy*dy),0.,1.)
            np.minimum(d[iy,ix],(a-f*dx)**2+(b-f*dy)**2,out=d[iy,ix])
    return np.sqrt(d)

def rounded(vals):
    return [round(float(v),4) for v in vals]

def snow_surface(x,y,trail,shore,curl,wind,objects,ridges,spec):
    """Wind-packed snow depth in metres on the same vertices as the walkable land."""
    collect=np.zeros_like(curl)
    gust=random.Random(spec['seed']+7921).uniform
    axis=gust(-.85,.85)
    down_x,down_y=m.cos(axis),m.sin(axis)
    # A shared wind field warps neighbouring ridges together. Elongated tails
    # taper behind trunks, with a shorter face looking upwind.
    def deposit(a,b,angle,length,width,amount):
        radius=3.6*max(length,width)+1
        ix=slice(*x[0].searchsorted((a-radius,a+radius)))
        iy=slice(*y[:,0].searchsorted((b-radius,b+radius)))
        u=x[:,ix]-a+.45*curl[iy,ix]
        v=y[iy,:]-b+.28*wind[iy,ix]
        c,s=m.cos(angle),m.sin(angle)
        t=(u*c+v*s)/length
        across=(v*c-u*s)/width-.19*np.sin(t*2.35)
        collect[iy,ix]+=amount*np.exp(-((t/np.where(t>0,1.31,.84))**2+across**2))

    for obj in objects:
        key=obj['mesh']
        if not (key.startswith(('Fir','Pine')) or key in
                ('YoungFir','D_Willow','D_Rowan','D_Fallen','Boulder','D_Stump')):
            continue
        a,b,_=obj['p']
        size=min(1.25,max(.4,obj['s'][0]))
        if gust(0,1)>.38+.38*size:continue
        gap=gust(.65,1.55)*size
        deposit(a+gap*down_x,b+gap*down_y,axis+gust(-.4,.4),
                gust(1.45,3.8)*size+.55,gust(.9,1.5)*size+.55,gust(.19,.62)*size)
    # Only some stretches of the trail and shore trap wind-blown snow.
    # Overlapping deposits merge into broad lips, without a chain of mounds.
    for a,b,angle,length,width,height in ridges:
        if gust(0,1)<.47:continue
        if m.cos(angle-axis)<0:angle+=m.pi
        deposit(a,b,angle+gust(-.3,.3),length*gust(1.2,2.1),width+.65,height*1.35)
    loose=.34+.22*curl+.105*wind
    cover=loose*ease(1.15,4.6,trail)*ease(1.006,1.21,shore)
    cover+=1.13*np.tanh(collect*(1.0+.38*curl))
    # One short smoothing pass removes sub-cell ridges at the 1 m resolution.
    for dim in (0,1):
        pad=np.pad(cover,((1,1),(1,1)),mode='edge')
        cover=.6*cover+.2*((pad[2:,1:-1]+pad[:-2,1:-1]) if dim==0 else
                           (pad[1:-1,2:]+pad[1:-1,:-2]))
    mask=ease(1.1,3.3,trail)*ease(1.0,1.075,shore)
    for building in (spec['cabin'],spec['mill']):
        a,b=building['xy']
        mask*=ease(11,17,np.hypot(x-a,y-b))
    return spec['relief']['drift']*mask*cover

def build(spec,dest):
    name=spec['level']
    if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,23}',name): raise ValueError('Unsafe or long level name')
    dest.mkdir(parents=True,exist_ok=True)
    geo.OUT=dest
    seed=spec['seed']
    rng=random.Random(seed)
    geo.rng=np.random.default_rng(seed)
    r=rng.uniform
    C,M,L=spec['cabin'],spec['mill'],spec['lake']
    rel,trees=spec['relief'],spec['forest']
    cx,cy=L['xy']; sx,sy=L['scale']; water=L['water']
    if not (.45<=sx<=1.8 and .45<=sy<=1.8 and abs(cx)+53*sx<W-5 and abs(cy)+38*sy<H-5):
        raise ValueError('Lake does not fit')
    if not (2.65<=trees['spacing']<=7 and 0<=trees['understory']<=2000 and 8<=trees['needle_range']<=32):
        raise ValueError('Forest density or draw distance out of range')
    if not (0<=rel['hills']<=2.4 and 0<=rel['perimeter']<=1.5 and 0<=rel['drift']<=.85 and 0<=rel['east_rise']<=14):
        raise ValueError('Relief out of range')
    def shore(x,y):
        X,Y=(x-cx)/sx+2,(y-cy)/sy-4
        return np.hypot((X-2)/48,(Y+4)/34)+.052*np.sin(.116*X+.092*Y)+.034*np.cos(.108*X-.143*Y)
    for b in (C,M):
        xx,yy=b['xy']
        if abs(xx)>W-24 or abs(yy)>H-24 or shore(xx,yy)<1.58 or not 1<=b['floor']<=19:
            raise ValueError('Move the house inland and inside the play area')
    if m.dist(C['xy'],M['xy'])<55: raise ValueError('Buildings too close')
    start,end=frame(C,8,0),frame(M,8,0)
    paths=[base.curve([start]+spec['outward']+[end])]
    if "story" in spec:
        paths.append(base.curve([end]+spec['return']))
    else:
        paths.append(base.curve([end]+spec['return']+[start]))
    if any(abs(x)>W-6 or abs(y)>H-6 or shore(x,y)<1.001 for p in paths for x,y in p):
        raise ValueError('Move trail control points inside the map and away from the lake')
    # A 1-m grid for both the visual surface and the walkable triangle mesh.
    x=np.arange(-W,W+1,dtype=float)[None,:];y=np.arange(-H,H+1,dtype=float)[:,None]
    S=shore(x,y)
    D=routes(paths,x,y)
    story=None
    if "story" in spec:
        from story_terrain import StoryTerrain
        story=StoryTerrain(spec,paths,shore)
        story.openings(x,y,D,routes)
    far=ease(99,178,np.hypot(.89*x,1.26*y))
    z=2.1+rel['hills']*(.94*np.sin(.046*x-.019*y)+.83*np.cos(.074*y+.028*x))
    z+=rel['east_rise']*ease(34,106,x)*ease(-50,39,y)
    z+=rel['hills']*ease(2,14,D)*(.65+.44*np.cos(x*.17)+.52*np.sin(y*.15-x*.13)+.18*np.sin(y*.45+x*.23))
    z+=far*rel['perimeter']*(11+7*np.cos(.061*x+.053*y)+4*np.cos(.11*x-.055*y)+2*np.sin(.19*x))
    U,V=(x+W)/(2*W),(y+H)/(2*H)
    curl=geo.noise(U,V,38,33)
    wind=geo.noise(U,V,133,91)
    if story:z=story.shape(z,x,y)
    z=water+(np.maximum(z,.24)-water)*ease(1.025,1.6,S)
    # Snow covers the perimeter of the ice. Keep every interior triangle below the lake.
    z+=-.21*(1-ease(.944,1.015,S))+ease(.975,1.045,S)*(.19+.05*wind)*(1-ease(1.055,1.24,S))
    for b in C,M:
        bx,by=b['xy']
        z=b['floor']+(z-b['floor'])*ease(11,28,np.hypot(x-bx,y-by))
    def sample(field,x,y):
        i,j=m.floor(x),m.floor(y)
        a,b=x-i,y-j
        ix,iy=i+W,j+H
        l,h=field[iy:iy+2,ix:ix+2]
        return float(l[0]*(1-a-b)+l[1]*a+h[0]*b if a+b<=1 else h[1]*(a+b-1)+l[1]*(1-b)+h[0]*(1-a))
    def ground(x,y):return sample(z,x,y)
    def distance(x,y):return sample(D,x,y)
    def near_sign(x,y):return story and m.dist((x,y),story.sign['xy'])<2.1
    def clearance(x,y):return min(m.dist((x,y),b['xy']) for b in (C,M))
    # Choose XY positions first, then settle the props on the final snow surface.
    objects,anchored,ridges=[],[],[]
    def place(key,x,y,yaw=0,s=1,dz=0,height=None):
        p=[x,y,(0 if height is None else height)+dz]
        objects.append(dict(mesh=key,p=rounded(p),yaw=round(yaw,3),s=rounded(s if isinstance(s,(tuple,list)) else [s]*3)))
        if height is None:anchored.append((objects[-1],dz))
    place('Ground',0,0,height=0)
    place('Lake',cx,cy,s=(sx,sy,1),height=water)
    place('Cabin',*C['xy'],C['yaw'])
    place('Mill',*M['xy'],M['yaw'])
    for nm in ['placements','festive','details']:
        for row in json.loads((DATA/(nm+'.json')).read_text())['objects']:
            k=row['mesh'];a,b,h=row['p'];yaw=row['yaw'];sc=row['s']
            if k.startswith('F_') or k in ('Sled','D_Fence','LogPile'):
                mill=k=='LogPile' or a>0
                if story and k=='D_Fence' and not mill:continue
                anchor=M if mill else C
                ox,oy=(108,46) if mill else (-114,-38)
                sign=-1 if mill else 1
                tx,ty=frame(anchor,sign*(a-ox),sign*(b-oy))
                if story and k=='LogPile':
                    tx,ty=frame(anchor,3.8+(a-ox)*.12,sign*(b-oy)*1.45)
                place(k,tx,ty,yaw+anchor['yaw']-(180 if mill else 0),sc,dz=h-base.ground(a,b))
            elif k in ('D_Fallen','D_Stump','D_Rowan','D_Hare','Boulder','D_Willow'):
                if story and k!='D_Hare':continue
                if clearance(a,b)<12 or shore(a,b)<1.03 or distance(a,b)<(1.4 if k=='D_Hare' else 3.55):continue
                place(k,a,b,yaw,sc)
    markers=[]
    for path in paths:
        run,side=6,1
        for (a,b),(xx,yy) in zip(path,path[1:]):
            length=m.hypot(xx-a,yy-b);run+=length
            if run<24 or length<.01:continue
            X,Y=xx+side*(yy-b)/length*3.32,yy-side*(xx-a)/length*3.32
            if distance(X,Y)<2.78 or clearance(X,Y)<10 or shore(X,Y)<1.04:continue
            if story and (story.dark(X,Y) or near_sign(X,Y)):continue
            place('Marker',X,Y);markers.append((X,Y));side=-side;run=0
    def lampdist(a,b):return min((m.hypot(a-x,b-y) for x,y in markers),default=100.)
    # Variable-density clusters with a guaranteed corridor and clear house entrances.
    grid=defaultdict(list)
    def crowded(x,y,rad,record=True):
        if near_sign(x,y):return True
        i,j=m.floor(x/8),m.floor(y/8)
        if any((a-x)**2+(b-y)**2 < (rad+rr)**2 for ii in range(i-1,i+2) for jj in range(j-1,j+2) for a,b,rr in grid[ii,jj]):return True
        if record:grid[i,j].append((x,y,rad))
        return False
    def tree(x,y,sc,pine,near,angle):
        kind=('Pine' if pine else 'Fir')+(rng.choice('AB') if near else 'Distant')
        place(kind,x,y,angle,(sc,sc,sc*r(.9,1.16)))
        # Keep the original seed sequence when upgrading a saved 0.4 layout.
        # The old three boughs consumed six draws on this subset of the trees.
        if near and not pine and sc>.51 and distance(x,y)<8.7:
            for _ in range(6):rng.random()
    # Frame the walk with two close but off-axis firs near the start.
    for a,b in ((3.85,-3.42),(6.75,3.98),(12.3,-4.65)):
        X,Y=frame(C,8+a,b)
        if distance(X,Y)>2.85 and lampdist(X,Y)>2 and shore(X,Y)>1.1 and not crowded(X,Y,1.8):
            tree(X,Y,.93,False,True,r(0,360))
    for _ in range(37000):
        X,Y=r(-W+2,W-2),r(-H+2,H-2)
        d=distance(X,Y)
        if d<3.65 or clearance(X,Y)<12.5 or shore(X,Y)<1.085 or lampdist(X,Y)<2.05:continue
        patch=.5+.24*m.sin(.069*X+.076*Y)+.19*m.cos(.172*X-.088*Y)+.13*m.sin(.11*X+.21*Y)
        if rng.random()>.29+.68*patch: continue
        sc=r(.56,1.21) if rng.random()>.21 else r(.28,.65)
        if crowded(X,Y,trees['spacing']*.5*(1.21-.25*patch)*sc**.48):continue
        pine=(.56*m.sin(X*.087-Y*.071)+.43*m.cos(.083*Y+.025*X)+r(-.45,.45))>.36
        tree(X,Y,sc,pine,d<10.5 or clearance(X,Y)<21 or shore(X,Y)<1.21,r(0,360))
    # Young growth concentrates around the trail and along the tree line.
    young=0
    for _ in range(trees['understory']*14):
        if young>=trees['understory']:break
        p=rng.choice(rng.choice(paths))
        X,Y=p[0]+r(-18,18),p[1]+r(-18,18)
        if abs(X)>W-2 or abs(Y)>H-2:continue
        d=distance(X,Y)
        if d<2.35 or d>15 or shore(X,Y)<1.047 or clearance(X,Y)<10 or lampdist(X,Y)<1.15 or crowded(X,Y,.52):continue
        sc=r(.39,1.07)
        if d<4.2 or (d<6.5 and rng.random()<.32):
            place('YoungFir',X,Y,r(0,360),sc)
        else:
            place('YoungFir',X,Y,r(0,360),(1.05*sc,1.05*sc,1.16*sc))
        young+=1
    for path in paths:
        for i,((a,b),(xx,yy)) in enumerate(zip(path,path[1:])):
            rot=m.atan2(yy-b,xx-a)
            for sgn in (-1,1):
                X,Y=xx-sgn*m.sin(rot)*r(2.6,4.1),yy+sgn*m.cos(rot)*r(2.6,4.1)
                if distance(X,Y)<2.38 or clearance(X,Y)<10 or lampdist(X,Y)<1.2 or shore(X,Y)<1.025:continue
                if story and story.dark(X,Y):continue
                ridges.append((X,Y,rot+m.radians(r(-18,18)),r(1.65,3.2),r(.85,1.48),r(.24,.81)))
                if not story and i%23==7 and sgn==1:place('D_Waypost',X,Y,m.degrees(rot))
    for i in range(510):
        theta=r(0,m.tau);a,b=m.cos(theta),m.sin(theta)
        lo,hi=.86,1.13
        for it in range(14):
            mid=(lo+hi)/2
            if shore(cx+48*sx*mid*a,cy+34*sy*mid*b)<1:lo=mid
            else:hi=mid
        def pos(off):return cx+sx*(48*lo+off)*a,cy+sy*(34*lo+off)*b
        if i%6==0:
            X,Y=pos(-r(.23,1.33))
            place('IceShards',X,Y,r(0,360),r(.42,1.4),height=water)
        elif i%4==0:
            X,Y=pos(r(.66,2.1))
            ridges.append((X,Y,theta+m.pi/2,r(1.4,3.15),r(.65,1.43),r(.28,.71)))
        elif not story:
            X,Y=pos(r(-.7,1.25))
            if m.sin(6*theta+1.1)+m.sin(11*theta)<-.15: continue
            place('FrostReed',X,Y,r(0,360),r(.45,1.17),dz=-.022)
    z+=snow_surface(x,y,D,S,curl,wind,objects,ridges,spec)
    if story:z=story.pads(z,x,y,S,sample)
    if z.min() < -6 or z.max()>44: raise ValueError('Terrain outside the supported play volume')
    for obj,offset in anchored:
        floor=ground(*obj['p'][:2])
        if obj['mesh']=='FrostReed':floor=max(floor,water)
        obj['p'][2]=round(floor+offset,4)
    if story:
        import story_wetland, story_woodland
        # Clear the mill yard and the camera-height envelope
        # after sampling. Keep the rest of the seeded forest unchanged.
        def obscures(obj):
            if not obj['mesh'].startswith(('Fir','Pine','YoungFir')):return False
            a,b=obj['p'][:2]
            mx,my=end
            return (mx-5.8<a<mx+4.5 and my-6.8<b<my or
                    story.dark(a,b) and abs(b-my)<1.64 and a<story.xy('home')[0])
        objects[:]=[obj for obj in objects if not obscures(obj)]
        place('StoryMillSign',*story.sign['xy'],story.sign['yaw'],height=ground(*story.sign['xy']))
        ducks=story_wetland.dress(objects,spec,ground,distance,shore)
        story_woodland.dress(objects,spec,ground,distance,shore,paths)
    for line in paths:
        for a,b in zip(line,line[1:]):
            if abs(ground(*a)-ground(*b))>max(.04,.64*m.dist(a,b)):
                raise ValueError(f'Trail too steep near {a}, adjust control points or hills')
    u,v,uv,idx=geo.grid(W*2,H*2)
    gy,gx=np.gradient(z)
    n=np.stack([-gx,-gy,np.ones_like(z)],axis=-1).reshape(-1,3)
    n/=np.linalg.norm(n,axis=1,keepdims=True)
    geo.glb('Land_'+name,np.stack([u*2*W-W,v*2*H-H,z],axis=-1).reshape(-1,3),n,uv,idx)
    # A seamless snow field with fine wind-scouring and two shallow sled grooves.
    U,V=geo.axes(2048,2048)
    d=routes(paths,U*2*W-W,V*2*H-H)
    rough=geo.noise(U,V,512,448)
    wind=geo.noise(U,V,96,80)
    trail=d+.098*wind+.038*rough
    value=.876+.029*geo.noise(U,V,31,24)+.033*wind+.016*rough
    packed=1-ease(1.04,1.89,trail)
    if story:packed*=1-story.erase(U*2*W-W,V*2*H-H)
    value-=.107*packed+.096*np.exp(-((trail-.41)/.135)**2)*packed
    geo.png('Snow_'+name,np.stack([value-.035*packed,value+.017,value+.037],axis=-1))
    spawn=[*start,C['floor']+1.40]
    doc=dict(level=name,seed=seed,start=rounded(spawn),start_yaw=C['yaw']-5,objects=objects,
             lights=spec['lighting'],needle_range=trees['needle_range'],cabin=C,mill=M,lake=L,
             paths=[[rounded([a,b,ground(a,b)]) for a,b in line] for line in paths])
    doc['counts']=dict(sorted(Counter(q['mesh'] for q in objects).items()))
    if story:
        story.mark(doc,ground)
        doc['duck_hides']=ducks
    write(dest/('Layout_'+name+'.json'),doc)
    if not story:
        write(dest/'Layout.json',doc)
    print(name,len(objects),doc['counts'])
    return doc

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recipe',type=Path,nargs='?',default=DATA/'Maps/BlueHour.json')
    args=parser.parse_args()
    doc=build(json.loads(args.recipe.read_text(encoding='utf-8-sig')),ASSETS)
    if doc['level']=='Story':
        import story_mill, story_sign, story_wetland, story_woodland
        story_mill.build(ASSETS)
        for module in (story_sign, story_wetland, story_woodland):
            module.meshes(ASSETS)
