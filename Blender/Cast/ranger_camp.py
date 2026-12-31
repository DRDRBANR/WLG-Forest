"""BlueHour campsite props, in centimetres, +Y up, +Z towards the viewer."""
import numpy as np
from numpy import pi, sin, cos

if __package__:
    from .build_cast import V, curve, unit
else:
    from build_cast import V, curve, unit


def make_camp(m):
    root = 'root'
    rng = np.random.default_rng(763)
    moss, olive, trim, brass = 'CampMoss', 'CampOlive', 'CampTrim', 'CampBrass'
    bark, timber, iron, stone = 'CampBark', 'CampTimber', 'CampIron', 'CampSlate'
    snow, ember, flame, gold = 'CampSnow', 'CampEmber', 'CampFlame', 'CampGold'
    m.swatches.update({
        moss: ('77834b',.72,0), olive: ('64733e',.76,0), trim: ('374833',.69,0),
        brass: ('daa353',.39,.51), bark: ('603523',.86,0), timber: ('bd7440',.69,0),
        iron: ('29323f',.36,.63), stone: ('565362',.89,0), snow: ('d5e7ee',.81,0),
        ember: ('e73511',.75,0), flame: ('ff7511',.84,0), gold: ('ffe782',.78,0),
    })
    m.emission.update({ember: [1.,.026,.002], flame: [1.,.245,.009], gold: [1.,.78,.23]})

    def line(mat, points, width, n=7, samples=1):
        m.rope(mat, points, width, root, n=n, samples=samples)

    def dot(mat, center, size):
        m.oval(mat, center, size, root, 9, 6)

    def box(mat, center, size, bevel=.36, basis=None):
        # A clipped corner and a narrow chamfer catch the light on every edge.
        w,h,d = np.asarray(size)*.5
        b = min(bevel,.74*min(w,h,d))
        def ring(y, cut):
            x,z = w-cut,d-cut
            r = min(b*.94,.85*min(x,z))
            return np.array([(-x+r,y,z),(x-r,y,z),(x,y,z-r),(x,y,-z+r),
                             (x-r,y,-z),(-x+r,y,-z),(-x,y,-z+r),(-x,y,z-r)])
        p = np.stack([ring(-h,b),ring(-h+b,0.),ring(h-b,0.),ring(h,b)])
        if basis is not None:
            p = p @ basis
        p += center
        m.surface(mat,p,root)
        # Independent end faces keep the broad planes flat.
        for side in (0,-1):
            a = p[side]
            m.surface(mat,[a,a.mean(axis=0)+.001*(a-a.mean(axis=0))],root,reverse=side==0)

    # A heavy split trunk with planed bearing faces at ground and seat height.
    # The lighter end cuts carry concentric growth rings and drying checks.
    t = np.arange(60)*pi/30
    along = np.linspace(-44.12,44.12,11)[:,None]
    radius = 23.65+.74*sin(12*t+along*.037)+.4*cos(23*t+along*.055)
    p = np.stack((along+0*t,np.clip(21.5-radius*sin(t),0.,43.),radius*cos(t)),axis=-1)
    m.surface(bark,p,root)
    for sign in (-1,1):
        centre = V(sign*44.82,21.5,0.)
        edge = p[0 if sign<0 else -1]
        cut = centre+(edge-edge.mean(axis=0))*.94
        cut[:,0] = centre[0]
        lip = .5*(edge+cut)
        lip[:,0] = 45.*sign
        m.surface(bark,[edge,lip,cut],root,reverse=sign<0)
        m.surface(timber,[cut,centre+.001*(cut-centre)],root,reverse=sign<0)
        a = np.linspace(0,2*pi,33)
        for r in (3.4,8.9,14.2,18.3):
            d = r+.24*cos(a*3+r)+.36*sin(5*a)
            line(bark,centre+np.stack((0*a,d*sin(a),d*cos(a)*1.055),axis=-1),.115,5)
        for s in (-1,1):
            line(bark,[centre+V(0.,s*i,j) for i,j in [(11,-4),(15,-6),(15.5,-4),(19,-5)]],
                 [.015,.14,.16,.18],6)
    # Broken bark ridges, short exposed splinters and a knot below the seat.
    for i in range(34):
        a = i*2*pi/34
        if abs(sin(a))>.79:
            continue
        u = np.linspace(0.,1.,14)
        x = -43.+8.*sin(i*7.)**2 + (74.+4.*cos(i))*u
        b = a+.027*sin(u*8+i*6.)+.012*sin(u*18.)
        d = 23.63+.74*sin(12*b+x*.037)+.4*cos(23*b+x*.055)
        path = np.stack((x,21.5-d*sin(b),d*cos(b)),axis=-1)
        line(bark,path,(.6+.24*sin(i))*sin(.035+3.*u),7)
        j = i%6+1
        line(timber,path[j:j+5]+V(0.,-.19,.28*cos(a)),[.02,.16,.19,.09,.01],5)
    for size,mat in [(1.,bark),(.82,timber),(.58,bark),(.32,timber)]:
        dot(mat,(-25.8,24.5,23.58+1.25*(1.-size)),(4.5*size,2.4*size,.88*size))

    # Secondary checks branch from the pith into the end grain. Keep them
    # inside the sawn rim and vary the patterns on the two cuts.
    for sign in (-1,1):
        for j in range(4):
            a = .24+.13*sign+j*1.61
            def split(r,offset):
                return V(44.82*sign,21.5+r*sin(a+offset),r*cos(a+offset))
            line(bark,[split(r,d) for r,d in ((4.+j,0.),(10.,.15),(13.,.11),
                 (16.,.18),(19.6,.14))],[.012,.11,.14,.18,.26],5)
            line(bark,[split(13.,.11),split(15.,-.02),split(17.3,-.08)],
                 [.12,.092,.012],5)
        for r in (1.9,6.2,11.8,16.3):
            a = np.linspace(.31*r,.31*r+1.53*pi,23)
            d = r+.34*cos(3*a+r)+.18*sin(6*a)
            line(bark,V(sign*44.82,21.5,0.)+np.stack((0*a,d*sin(a),d*cos(a)*1.06),1),
                 .097,4)

    # Overlapping scales and split edges, following the original trunk.
    # Restrict the relief to the sides, away from the planed seat and boots.
    def bark_surface(x,a,relief):
        r = 23.65+.74*sin(12*a+x*.037)+.4*cos(23*a+x*.055)+relief
        return np.stack((x,21.5-r*sin(a),r*cos(a)),axis=-1)

    for face in (0.,pi):
        for j in range(9):
            a = face+(j-4)*.154
            for k in range(3):
                phase = 7.*j+3.*k+face
                length = 15.+7.*cos(phase)**2
                x0 = -39.+26.*k+4.*sin(phase)
                t = np.linspace(0.,1.,8)[:,None]
                s = np.linspace(-1.,1.,5)
                x = x0+length*t+1.2*sin(phase+2.*s)
                angle = a+.034*sin(phase+4.*t)+s*(.038+.043*sin(pi*t))
                depth = -.45+1.43*(1.-s*s)*sin(pi*t)**.54
                flake = bark_surface(x,angle,depth)
                m.surface(bark,flake,root,loop=False)
                if (j+k)%3==0:
                    ridge = flake[1:6,2]
                    line(timber,ridge,[.025,.095,.15,.13,.018],5)
    # Flush knots at the opposite ends of the old split.
    for x,a in ((33.,-.25),(-32.,pi+.32)):
        for r,mat in ((1.,bark),(.82,timber),(.63,bark),(.34,timber)):
            t = np.linspace(0.,2*pi,18)
            path = bark_surface(x+3.3*r*cos(t),a+.087*r*sin(t),.09+.025*(1.-r))
            line(mat,path,.24*r+.07,5)

    # A plank chest with a recessed dark frame. Nothing protrudes beyond the
    # flat lid at Y=57, leaving the full centre clear for the caller's prop.
    x,z = 95.,24.
    box(trim,(x,23.,z),(52.,45.,41.),.8)
    for s in (-1,1):
        for j in range(6):
            box(olive if j%3 else moss,(x+(j-2.5)*8.55,24.,z+s*20.55),(8.42,36.,1.43))
        for j in range(5):
            box(moss if j%2 else olive,(x+s*25.8,24.,z+(j-2)*8.02),(1.54,36.,7.88))
    for y,h,mat in [(3.1,6.2,trim),(42.5,5.,trim),(50.2,8.5,olive)]:
        box(mat,(x,y,z),(54.,h,43.),.58)
    box(trim,(x,45.55,z),(52.7,1.,41.9),.21)
    for i in range(5):
        box(olive if i%2 else moss,(x,55.55,z+(i-2)*8.53),(53.8,2.9,8.46),.29)
    for sx in (-1,1):
        for sz in (-1,1):
            box(trim,(x+sx*24.8,23.4,z+sz*19.4),(4.5,38.,4.25),.46)
            for y in (4.1,51.35):
                box(brass,(x+sx*22.63,y,z+sz*21.57),(9.05,7.,.69),.23)
                box(brass,(x+sx*27.06,y,z+sz*17.53),(.71,7.,8.66),.22)
                for off in (19.8,25.4):
                    dot(iron,(x+sx*off,y,z+sz*21.98),(.49,.49,.21))
                dot(iron,(x+sx*27.49,y,z+sz*15.),(.21,.5,.5))
        # Hinged carrying handles on the short ends.
        for sz in (-1,1):
            box(brass,(x+sx*26.76,30.,z+sz*8.15),(1.1,6.55,3.55))
            dot(iron,(x+sx*27.45,30.,z+sz*8.15),(.8,1.22,1.22))
        line(iron,[(x+sx*u,y,z+v) for u,y,v in [(27.,30.,-8.1),(29.,29.,-8.1),
             (29.6,23.,-7.),(29.6,23.,7.),(29.,29.,8.1),(27.,30.,8.1)]],.81,9,3)
        line(bark,[(x+sx*29.6,23.,z+i) for i in (-5.85,-5.62,5.62,5.85)],
             [.8,1.27,1.27,.8],10)
    box(iron,(x,45.4,45.65),(8.3,12.4,1.1))
    box(brass,(x,46.6,46.46),(5.85,9.45,1.03))
    box(brass,(x,41.8,47.),(7.,2.74,1.7))
    dot(iron,(x,46.3,47.),(1.,1.32,.27))
    box(iron,(x,45.,47.07),(.97,2.3,.33),.095)
    for dx in (-2.1,2.1):
        dot(iron,(x+dx,50.,47.),(.36,.36,.19))
    # A small forest service badge, built from raised painted strokes.
    badge=x-12.2
    line(trim,[(badge,16.,45.),(badge,32.4,45.)],.66)
    for y,w in [(33.,4.),(29.,5.55),(25.,7.)]:
        for s in (-1,1):
            line(trim,[(badge,y,45.),(badge+s*w,y-5.3,45.)],[1.12,.62])
    for j in range(6):
        u = x+(j-2.5)*8.55
        for y in (8.5,37.83):
            dot(trim,(u,y,45.21),(.39,.39,.2))
        y = 12.+5.*(j%3)
        line(moss if j%3 else olive,[(u+2.55+.24*cos(a),y+3.4*a,45.22) for a in range(5)],
             [.01,.11,.21,.08,.01],5)

    # Nonfunctional stage silhouette. Solid capped twins, a carved stock,
    # decorative inlay and brass bands, with no internal or moving parts.
    origin = V(x+4.,.994,60.)
    axis = unit(V(.201,1.,-.218))
    side = unit(np.cross(axis,V(0.,0.,1.)))
    front = np.cross(side,axis)
    basis = np.array([side,axis,front])
    def prop(x,y,z=0.):
        return origin+V(x,y,z)@basis
    def carve(mat,profile):
        u = np.arange(20)*pi/10
        y,dx,w,d = np.array(profile).T[:,:,None]
        section = np.stack((dx+w*sin(u),y+0*u,d*cos(u)),axis=-1)
        m.surface(mat,origin+section@basis,root)
    carve(bark,[(0.,-1.,.02,.02),(.12,-1.,5.92,2.1),(2.,-1.,6.05,2.31),
                (17.,-.5,4.52,2.18),(24.,.34,3.24,2.06),(28.,1.12,1.96,1.92),
                (32.,1.16,1.81,1.81),(36.,.2,2.74,2.16),(38.,0.,2.77,2.22)])
    carve(iron,[(0.,-1.,.02,.02),(.15,-1.,6.29,2.46),(1.94,-1.,6.25,2.43),
                (2.43,-1.,6.01,2.26)])
    for s in (-1,1):
        line(timber,[prop(v,y,s*d) for v,y,d in [(-4.3,3.,1.93),(-2.87,10.,2.12),
             (-1.,18.,2.18),(.74,23.,2.07),(1.82,26.,1.87)]],[.06,.24,.31,.2,.04],6,2)
    box(iron,prop(0.,41.),(6.34,12.3,4.8),.64,basis)
    box(brass,prop(0.,40.65,2.46),(4.94,8.5,.54),.23,basis)
    box(iron,prop(0.,40.65,2.79),(2.92,2.92,.38),.25,basis)
    for s in (-1,1):
        line(iron,[prop(s*1.27,y) for y in (46.,47.,114.8,115.2,115.3)],
             [1.32,1.35,1.27,1.24,.006],16)
    carve(timber,[(47.,0.,2.81,1.86),(48.,0.,2.98,2.24),(58.,0.,2.85,2.09),
                  (65.,0.,2.61,1.93),(67.,0.,2.41,1.23)])
    for y in (48.5,64.,91.,112.4):
        w,d = (6.,4.5) if y<67 else (5.32,2.92)
        box(brass if y<67 else stone,prop(0.,y),(w,1.24,d),.27,basis)
    # A two-tone leather sling drapes along the free side, clear of the lid.
    sling = np.array([prop(x,y,z) for x,y,z in [(3.1,10.,.15),(7.7,12.,1.13),
        (11.4,23.,2.26),(11.9,39.,3.36),(9.71,53.,3.91),(5.47,62.,2.67),
        (2.34,64.,1.11)]])
    m.rope(bark,sling,1.32,root,n=10,samples=4,flat=.38)
    m.rope(timber,sling+front*.48,.18,root,n=6,samples=4,flat=.52)
    for x,y,z in [(3.09,10.,.44),(2.6,64.,1.24)]:
        dot(brass,prop(x,y,z),(.88,.93,.84))
    box(brass,prop(11.9,36.,3.1),(3.36,3.8,1.31),.33,basis)
    box(bark,prop(11.9,36.,3.76),(2.38,2.65,.53),.17,basis)
    dot(brass,prop(0.,40.65,3.),(.73,.73,.28))
    for s in (-1,1):
        line(bark,[prop(s*x,y,z) for x,y,z in [(.5,50.,2.17),(1.72,53.,1.76),
             (.6,56.,2.07),(1.61,59.,1.76),(.54,62.,1.97)]],.125,6)

    # Hearth. The cold outer edges retain a little snow. Dark inner facets,
    # split logs and scattered bright coals lead to the interleaved flames.
    centre = V(68.,0.,-51.)
    heat=('hearth_a','hearth_b','hearth_c')
    for bone in heat:
        m.joint(bone,root,centre+V(0.,14.,0.))
    def fire(dx,y,dz):
        return centre+V(dx,y,dz)
    m.oval(iron,fire(0.,1.14,0.),(26.,1.14,24.),root,24,7)
    for i,a in enumerate(np.arange(14)*pi/7):
        up = V(0.,1.,0.)
        out = V(sin(a),0.,cos(a))
        right = np.cross(up,out)
        p = centre+out*rng.uniform(24.1,25.3)
        w,h,d = rng.uniform(5.6,7.2),rng.uniform(6.3,10.2),rng.uniform(4.5,6.5)
        angle = np.arange(16)*pi/8
        r = 1.+.084*cos(3*angle+2*i)+.052*sin(5*angle+.7*i)
        def rim(y,width,offset):
            return (p+(h*y)*up+offset*d*out+r[:,None]*width*(
                    w*sin(angle[:,None])*right+d*cos(angle[:,None])*out))
        # Worn shoulders, lopsided crowns and a thin drift on the cold edge.
        rings = [rim(0.,.77,0.),rim(.18,.95,0.),rim(.44,1.,0.),
                 rim(.71,.91,.05),rim(.89,.73,.11),rim(.98,.46,.13),
                 rim(1.,.23,.14),rim(1.,.009,.14)]
        m.surface(stone,rings,root)
        if i%4!=1:
            m.surface(snow,[rim(.71,.48,.46),rim(.88,.61,.49),
                            rim(1.015,.49,.48),rim(1.07,.26,.45),
                            rim(1.08,.009,.45)],root)
    # Small strips of lichen and thawing snow survive on the two outer
    # shoulders only. Keep the centre of the planed bearing face untouched.
    for sign in (-1,1):
        for j in range(3):
            x = np.linspace(27.+2*j,43.-j,11)
            a = -.74-.11*j+.04*sin(.8*x+j)
            if sign<0:
                a = pi-a
            path = bark_surface(sign*x,a,.25)
            widths = (.43+.23*sin(x*1.12+j))*sin(np.linspace(.03,3.1,len(x)))
            line(snow if j==2 else moss,path,widths,7)
        for s in (-1,1):
            xs = np.linspace(27.,43.,9)
            x = sign*xs
            a = -.94+.026*sin(xs*.62+sign)
            path = bark_surface(x,a if s==1 else pi-a,.04)
            line(timber,path,.28*sin(np.linspace(.07,3.04,len(x))),5)
        for j in range(4):
            x = sign*(28.+3.6*j)
            y = -.83+.09*cos(j)
            dot(snow,bark_surface(x,y if sign>0 else pi-y,.16),
                (1.25+.51*cos(j),.55,.91))
    for i in range(24):
        a = 2*pi*i/24
        r = rng.uniform(9.,19.)
        dot(ember if i%3 else iron,fire(r*sin(a),3.16,r*cos(a)),(2.6,1.87,2.51))
    for i,a in enumerate((.28,2.09,3.53,5.31,1.28)):
        radial = V(sin(a),0.,cos(a))
        across = V(cos(a),0.,-sin(a))
        near = fire(0.,6.,0.)+radial*19.-across*4.
        far = fire(0.,14.+i*1.37,0.)-radial*9.+across*5.
        axis = unit(far-near)
        line(bark,[near,near+axis*1.3,far-axis,far],[3.58,4.,3.55,3.15],16)
        line(timber,[near-axis*.28,near-axis*.12,near],[.008,3.34,3.59],16)
        line(iron,[far-axis*8.,far,far+axis*.3],[3.71,3.52,.009],16)
        for k in (-1,1):
            top = unit(np.cross(across,axis))
            if top[1]<0:
                top = -top
            line(ember,[near+axis*j+top*3.48+across*k*(1.16+.42*sin(j))
                        for j in (3.,7.,12.,16.,20.)],[.045,.35,.18,.42,.03],5)

    def tongue(mat,x,z,y,height,width,bend,phase,small=False):
        # A rolling sheet with a hot, rounded belly and a tapering curl.
        # Rotate the thinner axis around the fire so the sides read in profile.
        rows,n = (13,12) if small else (21,16)
        u = np.linspace(0.,1.,rows)[:,None]
        t = np.arange(n)*2*pi/n
        sweep = .50*sin(u*2.82*pi+phase)*sin(pi*u)
        twist = .38*sin(phase)+.61*u+.42*sin(phase+u*4.)
        r = .006+(1.-u)**.91*(.22+1.08*sin(pi*u**.74))
        r = r*(1.+.078*cos(3*t+phase+5*u)+.038*sin(5*t-6*u))
        span = width*r*sin(t)
        thin = .61*width*r*cos(t)
        dx = bend*u**2+width*sweep+1.1*sin(3*pi*u+phase)*sin(pi*u)
        dz = width*(.49*sin(phase+u*5.)*sin(pi*u)+.19*u*cos(phase))
        p = np.stack((x+dx+span*cos(twist)-thin*sin(twist),y+height*u+0*t,
                      z+dz+thin*cos(twist)+span*sin(twist)),axis=-1)
        bone=heat[0 if abs(x)<4. else 1 if x<0 else 2]
        # A smoothstep needs a span above 1.5 times the peak 8.8 cm lift
        # to keep even the shortest tongues upright on the downward beat.
        base_y = y+height*.18
        m.surface(mat,p+centre,[(base_y,root),(base_y+max(.8*height,14.),bone)])

    tongue(ember,0.,0.,6.,41.,11.,-8.,.85)
    for i in range(7):
        a = i*2*pi/7
        x,z = 10.*sin(a),9.*cos(a)
        phase = 2.41*i
        tongue(ember,x,z,7.,26.+7*sin(3*a),5.4,3.8*sin(a+.6),phase)
        tongue(flame,1.24*x,1.24*z,9.4,27.+7*cos(2*a),4.55,3.6*sin(a+.5),phase+.6)
        tongue(gold,1.52*x,1.52*z,9.,15.+6*sin(3*a),2.82,2.2*sin(a+.6),phase-.5,True)
        # Split tongues spring from the same hot bed between adjacent logs.
        if i%2==0:
            tongue(flame,1.25*x,1.19*z,16.,19.+5*cos(a),2.8,-5.*cos(a),phase+1.,True)
    tongue(flame,-2.4,4.,15.,55.,8.7,6.8,2.1)
    tongue(flame,3.,-4.,12.,44.,6.1,-7.,1.4)
    tongue(gold,2.,-8.,12.,31.,4.8,4.7,1.9)
    tongue(gold,-3.,9.,14.,36.,5.3,-4.1,.24)
    for i in range(11):
        p = fire(rng.uniform(-18.,19.),rng.uniform(40.,79.),rng.uniform(-7.,9.))
        m.oval(gold if i%3 else flame,p,(.41,.84+.30*(i%3),.38),heat[i%3],9,6)
