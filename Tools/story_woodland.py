"""Story-only undergrowth, deadwood and glacial erratics. Metres, UE XY, Z up.

Reuse the live trees' stem generator, UV scale and snow. Use a separate seed
and settle the instances after the snow pass so the DXR tree cloud never moves.
"""
from collections import defaultdict
from math import cos, sin, tau, pi, floor, degrees, atan2
from random import Random

from crown import Crown, UP, curve, radial, shift, unit, write
from generate import W, H, cross, sub

COLORS = dict(TaigaBark='72503c', TaigaSnow='d4e0ea', Stone='646a70',
              EndGrain='bc8e64', Haw='c22e1d', Osier='854733')
LEGACY = dict(D_Stump='Stump', D_Fallen='Fallen', D_Rowan='Rowan',
              D_Willow='Willow', Boulder='Boulder')
KEYS = tuple('Story'+name+v for name in LEGACY.values() for v in 'AB')
# Bounds include branches, snow overhang and uneven broken ends. A full
# bounding circle is conservative even if a log turns to follow a contour.
RADIUS = dict(Fallen=1.65, Stump=.64, Rowan=.97, Willow=.98, Boulder=1.11)


def round_body(g, material, centre, radii, count=8, steps=4):
    """Smooth ellipsoid, closed at both poles without collapsed triangles."""
    x,y,z = centre
    rx,ry,rz = radii
    rows = []
    for j in range(1,steps):
        a = pi*(j/steps-.5)
        row = []
        for i in range(count+1):
            u = tau*i/count
            dx,dy,dz = cos(a)*cos(u), cos(a)*sin(u), sin(a)
            row.append(((x+rx*dx,y+ry*dy,z+rz*dz), unit((dx/rx,dy/ry,dz/rz)),
                        (i/count,1-j/steps)))
        rows.append(row)
    g.strip(material,rows)
    for sign,row in ((1,rows[-1]),(-1,rows[0])):
        for i,(a,b) in enumerate(zip(row,row[1:])):
            pole = ((x,y,z+sign*rz),(0,0,sign),((i+.5)/count,(1-sign)/2))
            g.faces[material].append((a,b,pole) if sign>0 else (b,a,pole))


def cut(g, centre, axis, rim, sign, latewood='TaigaBark'):
    """Inset sapwood and thin, eccentric latewood rings. Keep the bark lip."""
    n = tuple(sign*k for k in axis)
    outer = None
    for i,scale in enumerate((1.,.91,.837,.817,.704,.686,.573,.549,.449,.429,.335,
                              .314,.237,.219,.119,.101)):
        inner = []
        for j,(pt,_,_) in enumerate(rim):
            a = tau*j/(len(rim)-1)
            d = scale*(1+.028*sin(3*a+scale*6)*(1-scale))
            pos = tuple(v+(p-v)*d for v,p in zip(centre,pt))
            inner.append((pos,n,(.5+.49*d*cos(a),.5-sign*.49*d*sin(a))))
        if outer:
            g.strip('TaigaBark' if i==1 else latewood if i%2 else 'EndGrain',
                    [outer,inner] if sign>0 else [inner,outer])
        outer = inner
    for a,b in zip(outer,outer[1:]):
        c = (centre,n,(.5,.5))
        g.faces['EndGrain'].append((a,b,c) if sign>0 else (b,a,c))


def mantle(g, radius, length, second):
    """A continuous wind-scoured bank that rolls around the upper bark."""
    rows = []
    phase = 1.7 if second else 0
    for j in range(41):
        f = j/40
        x = f*3.93
        d = radius*(1.12-.29*f)
        edge = min(1.,(min(f,1.-f)*13.)**.64)
        depth = .089+.023*cos(4*x+phase)+.008*sin(12*x)
        centre = .034*sin(x)+.031*sin(2*x+phase)
        width = d*(.89+.098*sin(6*x)+.07*cos(9*x+phase))
        row = []
        for i in range(17):
            a = tau*i/16
            u = cos(a)
            y = centre+width*u*edge
            z = .089+d*(.43+.19*edge)+edge*(.38*d+depth)*sin(a)
            z += edge*(.021*sin(10*x+3*a)+.027*u*sin(4*x))
            normal = unit(((2*f-1)*(1-edge)*2+.08*sin(4*x),u,sin(a)))
            row.append((((.963*f-.49)*length,y,z),normal,(i/16,1.-f)))
        # Bury both tips inside the wood. No open ends or paper-thin sides.
        if j==0 or j==40:
            row = [(shift(p,n,.004),n,uv) for p,n,uv in row]
        rows.append(row)
    g.strip('TaigaSnow',rows)


def timber(g, r, log, second):
    # Buttressing, fluted outer bark, then the constriction under the saw cut.
    # The log rests partly in the snow along its entire length, including tips.
    length = (3.08 if second else 2.48) if log else (.88 if second else .73)
    radius = (.208 if second else .182) if log else (.202 if second else .249)
    rows = []
    for j in range(11):
        t = j/10
        x = (t-.5)*length
        h = length*t-.255
        y = .034*sin(t*3.93)
        size = radius*(1.12-.29*t if log else 1+.57*(1-t)**4-.16*t)
        row = []
        for i in range(37):
            a = tau*i/36
            rib = .052*cos(7*a+.41*t)+.028*sin(11*a+2*t)+.022*cos(4*a-4*t)
            d = size*(1+rib)
            u,v = d*cos(a),d*sin(a)
            bump = .008*cos(3*a)+.005*sin(11*a)
            if second and j==10:
                # Broken heartwood, splintered above the saw line.
                bump += .043*sin(13*a)+.032*sin(8*a)
            norm = a+.13*sin(7*a+.41*t)-.10*cos(11*a+2*t)
            p = (x+bump,y+u,.089+v) if log else (u,y+v,h+bump)
            n = (.021,cos(norm),sin(norm)) if log else (cos(norm),sin(norm),.18*(1-t)**3)
            row.append((p,unit(n),(i/36,-t*length/1.53)))
        rows.append(row)
    g.strip('TaigaBark',rows)
    if log:
        for sign,row in ((-1,rows[0]),(1,rows[-1])):
            cut(g,(sign*length/2,.006,.087),(1,0,0),row,sign)
        for i in range(6):
            t = (i+r(.45,.65))/6
            a = (pi/2 if i%2 else -pi/2)+r(-.6,.6)
            branch = curve(((t-.5)*length,0,.115),a,r(.24,.43),r(.09,.31),
                           r(.01,.06),r(-.29,.29))
            g.stem(branch,lambda t:.052-.036*t,7,3)
            round_body(g,'EndGrain',branch(1),(.016,.016,.016),6,3)
        mantle(g,radius,length,second)
    else:
        cut(g,(.017,-.015,length-.255),UP,rows[-1],1)
        for j in range(8):
            a = tau*j/8+r(-.16,.16)
            branch = curve((0,0,r(.20,.37)),a,r(.46,.61),-.61,.114,r(-.24,.24))
            g.stem(branch,lambda t:radius*(.54-.41*t),8,5)
        round_body(g,'TaigaSnow',(-.064,.025,length-.255),
                   (radius*.68,radius*.76,r(.085,.125)),20,9)
        for j in range(4):
            a = r(.7,4.2)
            round_body(g,'TaigaSnow',radial((0,0,length-.255),a,radius*.63,-.007),
                       (.062,.068,.043),10,5)


def shrub(g, r, willow, second):
    # Willow sends up many slender shoots from the waterline. The rowan
    # forks higher, leaving its dark red corymbs hanging from the tips.
    count = (18 if second else 14) if willow else (7 if second else 5)
    for i in range(count):
        a = 2.399963*i+r(-.21,.21)
        spread = r(.37,.84) if willow else r(.32,.68)
        height = r(1.05,1.77)-.64*(spread-.45)
        root = radial((0,0,-.23),a,r(.03,.16),0.)
        trunk = curve(root,a,spread,height+.23,r(.015,.102),r(-.59,.59))
        def stem(t):
            return radial(trunk(t),a+pi*.5,.029*sin(8*t+i)*t,.049*sin(6*t)*t)
        g.stem(stem,lambda t:(.021 if willow else .032)*(1-.945*t),7,8)
        for j in range(5):
            t = .25+.133*j+r(-.03,.03)
            b = a+(-1 if j%2 else 1)*r(.61,1.74)
            limb = curve(stem(t),b,r(.16,.33),r(.06,.36),r(.02,.07),r(-.35,.35))
            g.stem(limb,lambda t:.011-.0088*t,5,3)
            if r(0,1)<.45:
                g.frost(limb,.06,.82,r(.019,.032),r,False)
            for k,side in enumerate((-1,1)):
                shoot = curve(limb(.34+.35*k),b+side*1.1,r(.057,.161),r(.022,.19),
                              .012,r(-.26,.26))
                g.stem(shoot,lambda t:.0043-.003*t,4,2)
                if willow:
                    round_body(g,'Osier',shoot(1),(.005,.005,.012),5,3)
            if willow or j<2 or (j==2 and i%2):
                continue
            # Individual berries hang from visible pedicels, with occasional
            # snow only on the upper side of a bunch. Never a single red blob.
            origin = limb(1)
            for k in range(9):
                v = k*2.399963
                berry = radial(origin,v,.014*(1+k)**.5,r(-.058,-.024))
                g.stem(lambda t:tuple(x+t*(y-x) for x,y in zip(origin,berry)),
                       lambda t:.0014,3,1)
                d = r(.009,.013)
                round_body(g,'Haw',berry,(d,d,d*1.08),7,4)
            if i%2:
                round_body(g,'TaigaSnow',shift(origin,UP,-.012),(.046,.044,.017))
    if willow:
        g.faces['Osier'].extend(g.faces.pop('TaigaBark'))


def boulder(g, r, second):
    # Stratal tilt is coherent across the dark wet flank and the drift's lip.
    # Keep angular planes on the flank, smoothing across the powder above it.
    levels = (.37,.49,.59,.65,.71) if second else (.51,.66,.72,.81,.89)
    dx,dy = (.25,.16) if second else (.12,-.19)
    ring = []
    n = 44
    offsets = [r(-.028,.028) for _ in range(n)]
    # Intersect radial samples with common fracture planes. Neighbouring
    # stone faces meet in distinct arrises rather than a circular drum.
    planes = [(tau*k/7+r(-.17,.17),r(.70,.925),r(-.19,.25)) for k in range(7)]
    for j,(z,s) in enumerate(zip((-.72,-.02,.24,*levels),(.84,1.,.98,.86,.78,.70,.46,.23))):
        row = []
        for i in range(n+1):
            a = tau*i/n
            edge = min((width+z*tilt)/max(.01,cos(a-az)) for az,width,tilt in planes)
            d = s*(edge+.032*cos(5*a)+.043*sin(3*a+.42*j)+offsets[i%n])
            x,y = d*cos(a)+.16*z,d*(.67 if second else .92)*sin(a)-.08*z
            height = z+dx*x+dy*y+.063*sin(4*a+.24*j)*s
            row.append((x,y,height))
        ring.append(row)
    grid = []
    for j,row in enumerate(ring):
        def vertex(i):
            side = sub(row[(i+1)%n],row[(i-1)%n])
            up = sub(ring[min(j+1,7)][i],ring[max(j-1,0)][i])
            return row[i],unit(cross(side,up)),(i/n,1.-j/8)
        grid.append([vertex(i) for i in range(n+1)])
    ring = grid
    g.strip('Stone',ring[:5])
    g.strip('TaigaSnow',ring[4:])
    for i,(a,b) in enumerate(zip(ring[-1],ring[-1][1:])):
        g.faces['TaigaSnow'].append((a,b,((.13,-.071,levels[-1]+.05),UP,((i+.5)/n,0))))


def model(key):
    g = Crown()
    g.faces = defaultdict(list)
    r = Random(2968+KEYS.index(key)).uniform
    second = key.endswith('B')
    if key.startswith(('StoryRowan','StoryWillow')):
        shrub(g,r,key.startswith('StoryWillow'),second)
    elif key.startswith('StoryBoulder'):
        boulder(g,r,second)
    else:
        timber(g,r,key.startswith('StoryFallen'),second)
    return g


def meshes(dest):
    dest.mkdir(parents=True,exist_ok=True)
    for key in KEYS:
        g = model(key)
        slots = tuple(k for k in COLORS if k in g.faces)
        write(key,g,dest/(key+'.glb'),slots,tuple(COLORS[m] for m in slots))


def dress(objects, spec, ground, distance, shore, paths):
    """Replace legacy props, fitting trunks and boulders on the final triangles."""
    rng = Random(spec['seed']+5281)
    r = rng.uniform
    objects[:] = [q for q in objects if q['mesh'] not in LEGACY and q['mesh'] not in KEYS]
    # Each small object occupies one 6 m cell, with neighbours queried on
    # both sides. Larger protected clearings are checked independently.
    cells = defaultdict(list)
    def reserve(x,y,radius):
        cells[floor(x/6),floor(y/6)].append((x,y,radius))
    fixed = dict(YoungFir=.85,LogPile=2.4,Marker=.53,Sled=1.35,D_Hare=.45,
                 StoryReed=.85,StorySedge=.85,StoryCattail=.85,D_Fence=1.86)
    for obj in objects:
        key = obj['mesh']
        s = max(obj['s'][:2])
        if key.startswith(('Fir','Pine')):
            reserve(*obj['p'][:2],s*.51)
        elif key in fixed:
            reserve(*obj['p'][:2],s*fixed[key])
    pads = [(*obj['xy'],obj['clear']) for obj in spec['story']['props'].values()]
    pads.extend((*spec[k]['xy'],12.) for k in ('cabin','mill'))
    # Entrance sightline from the camera, past the dryer, to the mill sign.
    pads.extend([(*paths[0][0][:2],3.),(*spec['story']['mill_sign']['xy'],2.4)])
    positions = [p for line in paths for p in line]
    cx,cy = spec['lake']['xy']
    sx,sy = spec['lake']['scale']

    def plant(name,x,y,s):
        x,y = round(x,4),round(y,4)
        size = RADIUS[name]*s
        if abs(x)>W-3 or abs(y)>H-3 or distance(x,y)<size+2.55:
            return False
        if shore(x,y)<1.06+size*.052:
            return False
        if any((x-a)**2+(y-b)**2<(radius+size)**2 for a,b,radius in pads):
            return False
        i,j = floor(x/6),floor(y/6)
        if any((x-a)**2+(y-b)**2<(radius+size+.04)**2 for u in range(i-1,i+2)
               for v in range(j-1,j+2) for a,b,radius in cells.get((u,v),())):
            return False

        key = 'Story'+name+rng.choice('AB')
        angle = r(0,tau)
        z = ground(x,y)
        scale = [s,s,s]
        if name=='Fallen':
            # Turn across the local slope. Test the actual relief under the
            # entire bole: merely sampling its midpoint leaves floating ends.
            span = (1.24 if key.endswith('A') else 1.54)*s
            dx = ground(x+span,y)-ground(x-span,y)
            dy = ground(x,y+span)-ground(x,y-span)
            if dx*dx+dy*dy>.003:
                angle = atan2(dx,-dy)+rng.choice((0.,pi))+r(-.09,.09)
            samples = [ground(x+cos(angle)*span*i/8,y+sin(angle)*span*i/8)
                       for i in range(-8,9)]
            if max(samples)-min(samples)>.151*s:
                return False
            z = min(samples)-.012*s
        else:
            # Evaluate around the parts that actually enter the snow: buried
            # rock skirt, stump flare or root cluster, not the shrub's crown.
            radius = dict(Stump=.32,Boulder=.84).get(name,.17)*s
            samples = [ground(x+radius*cos(i*pi/6),y+radius*sin(i*pi/6))
                       for i in range(12)]
            if name=='Boulder':
                scale = [s,s*r(.74,.99),s*r(.74,1.10)]
                if max(samples)-min(samples)>.70*scale[2]:
                    return False
                z -= .11*scale[2]
            elif max(samples)-min(samples)>.29*s:
                return False
            else:
                z = min(z,min(samples)+.095*s)
        reserve(x,y,size)
        objects.append(dict(mesh=key,p=[x,y,round(z,4)],yaw=round(degrees(angle),3),
                            s=[round(v,4) for v in scale]))
        return True

    # Broken banks of osier and small erratics inland from the reed beds.
    # Keep open bays rather than drawing a continuous ellipse around the ice.
    for i in range(11):
        a = tau*i/11+r(-.18,.18)
        for j in range(28):
            b = a+r(-.118,.118)
            d = r(1.09,1.25)
            x,y = cx+48*sx*d*cos(b),cy+34*sy*d*sin(b)
            if shore(x,y)<1.24:
                plant('Willow' if j%4 else 'Boulder',x,y,r(.61,1.17))
    # Scatter on both sides of clearings and throughout the hinterland. Use
    # a bounded search so denser custom maps can legitimately have fewer props.
    white = spec['story']['whiteout']
    for name,target,low,high in [('Fallen',39,.74,1.19),('Stump',57,.68,1.25),
                                 ('Rowan',62,.77,1.24),('Boulder',85,.42,1.38)]:
        count = 0
        for _ in range(70*target):
            if count>=target:
                break
            if count%4:
                a,b = rng.choice(positions)[:2]
                if a>white['start']:
                    # Windblown deadwood must not outline the way to the door.
                    x,y = r(white['start'],W-10),r(-H+10,H-10)
                else:
                    angle,d = r(0,tau),r(3.2,15.)
                    x,y = a+d*cos(angle),b+d*sin(angle)
            else:
                x,y = r(-W+10,W-10),r(-H+10,H-10)
            s = r(low,high)
            if plant(name,x,y,s):
                count += 1
                if name=='Boulder' and s>.85:
                    for j in range(rng.randint(1,4)):
                        angle,d = r(0,tau),r(1.22,2.4)*s
                        plant(name,x+d*cos(angle),y+d*sin(angle),r(.16,.42)*s)
