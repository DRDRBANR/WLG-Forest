"""Winter shoreline for L_Story. All lengths are UE metres, including GLB roots."""
import math
import random
from math import cos, sin, tau

from crown import Crown, UP, cross, curve, radial, shift, sub, tangent, unit, write


KEYS = ("StoryCattail", "StoryReed", "StorySedge")
THICKETS = ("StoryThicketA", "StoryThicketB")
# The second slot in the Taiga writer is two-sided. Use it for folded blades.
PALETTE = {"Sedge": "94724a", "RushGold": "c1a06a", "FloeSnow": "dae5ed",
           "SeedHead": "653e29", "ReedDown": "cdbb9e"}


def tube(g, material, line, profile, sides):
    """Successive rings follow the stalk, even through the curved seed head."""
    guide = (1., 0., 0.)
    rows = []
    for j, (t, radius) in enumerate(profile):
        forward = tangent(line, t)
        side = unit(cross(forward, guide))
        guide = cross(side, forward)
        row = []
        for i in range(sides+1):
            a = tau*i/sides
            n = tuple(cos(a)*u+sin(a)*v for u,v in zip(guide,side))
            row.append((shift(line(t),n,radius), n, (i/sides,1.-j/(len(profile)-1))))
        rows.append(row)
    g.strip(material, rows)


def leaf(g, start, a, reach, height, droop, width, twist, snow):
    """A long V section, opening and rolling as the blade bends under frost."""
    def line(t):
        return radial(start, a+twist*t*.31, reach*t*(.26+.74*t),
                      height*t-droop*t*t*t)

    rows = []
    for t in (0., .29, .50, .64, .77, .89, 1.):
        axis = tangent(line, t)
        # Keep the underside down even where a long blade droops past horizontal.
        side = unit(cross(axis, UP))
        up = cross(side, axis)
        side = unit(shift(side, up, twist*t))
        up = cross(side, axis)
        spread = width*(1.-.974*t**2.5)
        row = []
        for q in (-1, 0, 1):
            p = shift(shift(line(t),side,spread*q),up,spread*(.43-.26*t)*(1-abs(q)))
            row.append((p,unit(shift(up,side,q*.45)),(.5+.5*q,1.-t)))
        rows.append(row)
    g.strip("RushGold",rows)
    if snow:
        # A streak on the upper surface of a bent blade. Intersect the two
        # edges with the fold so the streak does not hover in profile.
        cap = []
        for row in rows[2:6]:
            p,n,uv = row[1]
            cap.append([(row[0][0],n,row[0][2]), (shift(p,UP,.003),n,uv),
                        (row[2][0],n,row[2][2])])
        g.strip("FloeSnow",cap)


def tuft(g, origin, a, reach, rise, width, material):
    """Narrow spray of down. Short tufts have proportionally less curvature."""
    def line(t):
        return radial(origin,a,reach*t,rise*t+.12*reach*sin(math.pi*t))
    tube(g,material,line,((0.,.001),(.54,width),(1.,.0004)),3)


def panicle(g, line, r):
    """A loose feather of secondary spikelets on each fine lateral stem."""
    for i in range(13):
        t = i/13
        start = line(.825+.162*t)
        a = i*2.39996+r(-.48,.48)
        span = r(.064,.105)*(1.-.78*t)
        rise = r(.011,.064)+.032*t

        def branch(u):
            return radial(start,a,span*u,rise*u+.018*sin(math.pi*u))

        tube(g,"Sedge",branch,((0.,.0016),(.6,.0012),(1.,.0006)),3)
        for j in range(3):
            tuft(g,branch(.36+.32*j),a+(.9-j)*1.31,r(.011,.036),
                 r(.018,.056),r(.004,.008),"ReedDown")


def clump(key):
    rng = random.Random(63171+KEYS.index(key))
    r = rng.uniform
    g = Crown()
    g.faces = {k: [] for k in PALETTE}
    cattail, sedge = key == KEYS[0], key == KEYS[2]
    for i in range(8 if cattail else 11):
        a = i*2.39996+r(-.18,.18)
        foot = radial((0.,0.,-.19),a,r(.055,.27),0.)
        height = r(.92,1.56) if cattail else r(1.02,1.84)
        bend, sway = r(.03,.20), r(.06,.22)

        def line(t):
            flex = 0. if cattail else .09*t**6
            return shift(radial(foot,a,bend*t, (.19+height)*t-flex*.43),
                         (1.,0.,0.),sway*t*t+flex)

        if sedge:
            for j in range(5):
                length = r(.41,.84)
                leaf(g,foot,a+j*2.4,r(.14,.37),length,r(.09,.48)*length,
                     r(.007,.012),r(-1.,1.),j==3)
            if i%2 == 0:
                tip = radial(foot,a,.18,r(.52,.83))
                stem = lambda t: shift(foot,sub(tip,foot),t)
                tube(g,"Sedge",stem,((0.,.004),(.91,.0024),(1.,.001)),4)
                tube(g,"SeedHead",stem,((.88,.003),(.92,.008),(.978,.007),(1.,.001)),5)
            continue

        # A few broken dry canes stand below the last season's growth.
        broken = i%4 == 2
        end = r(.38,.62) if broken else 1.
        tube(g,"Sedge",line,((0.,.008),(.35*end,.007),(.72*end,.005),
                             (.865*end,.004),(.94*end,.0035),(end,.003)),5)
        for j in range(5 if cattail else 4):
            # Even the top leaf node stays below the broken end of its culm.
            base = foot if cattail else line((.09+.155*j)*end)
            h = height*r(.76,1.20) if cattail else r(.17,.44)
            leaf(g,base,a+j*2.95+r(-.53,.53),r(.16,.41),h,r(.11,.82)*h,
                 r(.009,.016),r(-.87,.88),j==1 and i%3==0)
        if broken:
            continue
        if cattail:
            # Velvet cylindrical spikes. The lower seed mass splits first,
            # exposing pale fibres below a dark tip and a thin apical stalk.
            width = r(.017,.024)
            tube(g,"SeedHead",line,((.786,.006),(.798,width*.89),(.826,width),
                                     (.932,width*.9),(.946,width*.72),(.953,.003)),8)
            if i%3 != 1:
                tube(g,"FloeSnow",line,((.938,width*.83),(.949,width*.81),
                                         (.956,width*.62),(.961,.003)),7)
            if i%2:
                for j in range(18):
                    tuft(g,line(r(.802,.859)),a+j*2.4,r(.023,.037),r(-.013,.019),
                         r(.006,.011),"ReedDown")
        else:
            panicle(g,line,r)
    return g


def thicket(key):
    """Prostrate juniper. +X faces the water. Arched and trailing growth habits."""
    g = Crown()
    r = random.Random(67111+THICKETS.index(key)).uniform
    arch = key == THICKETS[0]
    for i in range(32):
        long = i < 13
        # Older stems run out over the frozen shallows. The centre bush
        # arches over the bird, the two lower flanks screen it in profile.
        a = (i-6)*.059+r(-.06,.06) if long else i*2.39996+r(-.25,.25)
        root = radial((0.,0.,-.235),a,r(.04,.18),0.)
        reach = r(1.38,1.96) if long else r(.32,.68)
        height = (r(.72,1.04) if arch else r(.11,.88)) if long else r(.52,1.26)
        bend = r(-.097,.097) if long else r(-.32,.32)
        bow = r(.17,.34) if long else r(.05,.16)
        # A few long, snow-loaded ends hang over the opening. From standing
        # height on the ice these break up the silhouette of the duck's cap.
        hanging = arch and 3<=i<=9
        if hanging:
            reach += 1.34
            bend *= .54
            drop = height-(.52+.033*(i%3))
        def branch(t):
            z = (height-root[2])*(1.-(1.-t)**3) + bow*sin(math.pi*t)
            if hanging:
                z -= drop*t**4
            return radial(root,a+bend*t,reach*(.54*t+.46*t*t),z)
        g.stem(branch,lambda t:.023*(1.-.94*t),5,7)
        load = r(0.,1.)+.15*height
        for j in range(10 if long else 6):
            side = 1 if j%2 else -1
            t = (.25+.074*j if long else .27+.124*j)+r(-.025,.025)
            angle = a+bend*t+side*r(.49,1.28)
            spread = r(.21,.41)*(1.13-.29*t)
            climb = r(-.09,.22)
            shoot = curve(branch(t),angle,spread,climb,.05,r(-.21,.21))
            g.stem(shoot,lambda u:.0068-.0059*u,3,2)
            # Crossed, folded and rolled sprays use the forest's masked atlas.
            # Stagger the snow line, with more bare green growth underneath.
            width = spread*r(.72,1.17)
            tile = 3 if load>.89 and climb>.04 else (2 if load>.58 else 1)
            roll = r(-.63,.63)
            g.fan(shoot,width,side*r(.05,.74),roll,tile,3,True)
            g.fan(shoot,width*.81,-side*r(.79,1.43),-roll,0 if j%3 else 1,2)
            for k in (-1,1):
                spur = curve(shoot(.49+.16*k),angle+k*r(.36,.86),
                             r(.109,.201),r(.018,.159),.016,r(-.25,.25))
                g.fan(spur,width*.50,k*r(.24,1.32),r(-.71,.71),tile,2)
            if load>.68 and j%2==0 and climb>-.04:
                g.frost(shoot,.06,.86,r(.044,.088),r,False)
        if load>.51:
            g.frost(branch,.38,r(.66,.93),r(.068,.123),r,False)
        if hanging:
            for side in (-1,1):
                spray = curve(branch(.953),a+side*.56,.31,-.028,.024,.14*side)
                g.fan(spray,.29,side*.73,.42,2,3,True)
                g.fan(spray,.21,-side*.94,-.33,1,2)
    if arch:
        # Swept headroom under the hanging tips for a 43 cm standing bird.
        # Soften the bottom of the arc to avoid a flat cut across the needles.
        def underside(vertex):
            (x,y,z),n,uv = vertex
            if x>1.0 and z<.62:
                z = .62-.143*math.tanh((.62-z)/.143)
            return (x,y,z),n,uv
        g.faces['TaigaNeedle'] = [tuple(map(underside,face)) for face in g.faces['TaigaNeedle']]
    return g


def meshes(dest):
    dest.mkdir(parents=True,exist_ok=True)
    for key in KEYS:
        g = clump(key)
        slots = tuple(k for k in PALETTE if g.faces[k])
        write(key,g,dest/(key+".glb"),slots,tuple(PALETTE[k] for k in slots))
    for key in THICKETS:
        write(key,thicket(key),dest/(key+".glb"))


def dress(objects, spec, ground, distance, shore):
    """Replace the old reed scatter and return three free-standing duck poses."""
    rng = random.Random(spec["seed"]+681)
    r = rng.uniform
    lake = spec["lake"]
    cx, cy = lake["xy"]
    sx, sy = lake["scale"]
    water = lake["water"]
    pier = spec["story"]["props"]["jaeger"]["xy"]

    def coast(angle):
        # Find the real warped shoreline. Its normal can differ significantly
        # from the ray to the centre, particularly at the shallow coves.
        dx,dy = 48*sx*cos(angle),34*sy*sin(angle)
        lo,hi = .88,1.12
        for _ in range(16):
            t = (lo+hi)*.5
            if shore(cx+dx*t,cy+dy*t)<1:
                lo=t
            else:
                hi=t
        x,y = cx+dx*lo,cy+dy*lo
        normal = math.atan2(shore(x,y+.1)-shore(x,y-.1),shore(x+.1,y)-shore(x-.1,y))
        return x,y,normal

    def on_surface(x,y):
        h = ground(x,y)
        return max(water,h) if shore(x,y)<=1 else h

    shards = [o for o in objects if o["mesh"]=="IceShards"]
    objects[:] = [o for o in objects if o["mesh"] not in ("IceShards","FrostReed",*KEYS,*THICKETS)]
    plants = []
    ducks = []
    pockets = []
    for a in (71.8,78.8,101.):
        x,y,n = coast(math.radians(a))
        x,y = x-1.42*cos(n),y-1.42*sin(n)
        if ground(x,y)>water-.04:
            raise ValueError("Move the duck pocket onto exposed ice")
        yaw = math.degrees(math.atan2(pier[1]-y,pier[0]-x))
        ducks.append(dict(p=[round(x,4),round(y,4),water],yaw=round(yaw,3)))
        pockets.append((x,y,n))
        # Keep the exit onto the lake open even when a random bed overlaps.
        plants.extend((x-i*cos(n),y-i*sin(n),.66) for i in (0.,.45,.9,1.35,1.8))

    def grow(key, x,y, size):
        edge = shore(x,y)
        if not (.898<edge<1.06) or distance(x,y)<(1.05 if edge<.97 else 1.8) or math.dist((x,y),pier)<3.5:
            return
        spread = .31*size
        if any(math.hypot(u-x,v-y)<spread+radius for u,v,radius in plants):
            return
        x,y = round(x,4),round(y,4)
        # Never leave the downhill side of a root ball suspended over the ice.
        floor = min(on_surface(x,y), *(on_surface(x+spread*cos(i*tau/8),y+spread*sin(i*tau/8))
                                       for i in range(8)))
        scales = [round(size*k,4) for k in (1.,r(.82,1.12),r(.78,1.16))]
        objects.append(dict(mesh=key,p=[x,y,round(floor-.012,4)],
                            yaw=round(r(-52.,52.),3),s=scales))
        plants.append((x,y,spread))

    for x,y,n in pockets:
        # Dense shoulders obscure a 43 cm duck from either side. The lower
        # central tussock lets the head show from just above the bank.
        for j in (-2,-1,1,2,0):
            a = n+j*.79+r(-.06,.06)
            reach = r(1.07,1.22)
            key = KEYS[2] if not j else KEYS[abs(j)-1]
            grow(key,x+reach*cos(a),y+reach*sin(a),.69 if not j else r(.86,1.12))

    # Individual colonies spread by rhizomes along the bank. Leave long
    # stretches bare between them, especially along exposed shoreline.
    for _ in range(30):
        x,y,n = coast(r(0.,tau))
        reach = r(1.45,4.4)
        main = rng.choice(KEYS[:2])
        for _ in range(round(4.6*reach)):
            u = r(-reach,reach)
            depth = r(-1.45,1.04)*(1.-.56*(u/reach)**2)
            key = KEYS[2] if depth>.45 or abs(u)>.84*reach else main
            size = r(.72,1.23)*(1.-.24*(u/reach)**2)
            grow(key,x+depth*cos(n)-u*sin(n),y+depth*sin(n)+u*cos(n),size)

    # A second staggered row seen through the taller stalks from the pier.
    # Cover the bodies but leave occasional glimpses of heads from the bank.
    for x,y,n in pockets:
        a = math.atan2(pier[1]-.94-y,pier[0]-x)
        grow(KEYS[0],x+1.94*cos(a),y+1.94*sin(a),1.04)

    # Keep pressure ice set into bare ice rather than under ducks, stems,
    # the pier, or previously placed fragments.
    for obj in shards:
        x,y,_ = obj["p"]
        radius = .72*max(obj["s"][:2])
        if (shore(x,y)>=.994 or ground(x,y)>water or math.dist((x,y),pier)<3.5
                or any(math.hypot(x-u,y-v)<radius+w for u,v,w in plants)):
            continue
        obj["p"][2] = water
        objects.append(obj)
        plants.append((x,y,radius))
    # Separate seed so changing the shrubs cannot move the reeds or the pier.
    rand = random.Random(spec["seed"]+398).uniform
    for i,(x,y,n) in enumerate(pockets):
        for j in (-1,0,1):
            bank = rand(1.06,1.24) if j else rand(1.37,1.49)
            across = j*rand(1.04,1.14) if j else rand(-.11,.11)
            u = x+bank*cos(n)-across*sin(n)
            v = y+bank*sin(n)+across*cos(n)
            # Anchor the root ball in the bank or its shallow, frozen margin.
            # Turn the side branches outwards to keep the swim-out clear.
            yaw = math.degrees(n)+180.-j*rand(4.,8.)
            height = [1.,.92,1.04][i]*rand(.89,1.09) if j else rand(1.04,1.16)
            scale = [rand(.96,1.09) if j else rand(1.04,1.12),
                     rand(.85,.96) if j else rand(.99,1.19),height]
            floor = min(on_surface(u+.16*cos(a*tau/8),v+.16*sin(a*tau/8)) for a in range(8))
            objects.append(dict(mesh=THICKETS[abs(j)],p=[round(u,4),round(v,4),round(floor-.017,4)],
                                yaw=round(yaw,3),s=[round(s,4) for s in scale]))
    # Short blades break up the dark gap below the canopy. Stagger the
    # outer tussocks on alternate sides, clear of the bird and its exit.
    for i,(x,y,n) in enumerate(pockets):
        for side in (-1,1):
            for j in range(2 if (i%2==0)==(side<0) else 3):
                bank = -.47-.48*j+rand(-.08,.08)
                across = side*rand(.79,.91)
                u = x+bank*cos(n)-across*sin(n)
                v = y+bank*sin(n)+across*cos(n)
                if shore(u,v)<.9:
                    continue
                size = round(rand(.72,.93),4)
                objects.append(dict(mesh="StorySedge",p=[round(u,4),round(v,4),water-.016],
                                    yaw=round(rand(0.,360.),3),s=[size,size,round(rand(.75,1.19),4)]))
    return ducks
