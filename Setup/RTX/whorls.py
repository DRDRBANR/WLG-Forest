"""Grow three-dimensional foliage along the WLG GLB fan skeletons, in metres.

The input strips only describe the growth axes and snow load. No card vertices,
indices or alpha-mask coordinates are passed through to the output. The same
geometry is consumed by Unreal's Nanite import and the NVIDIA scene exporter.
"""
import math
import random

UP = (0., 1., 0.)  # glTF coordinates
SEED = {'TaigaFir': 38261, 'TaigaPine': 90431, 'TaigaYoung': 20371, 'TaigaFestive': 27693}


def sub(p, q):
    return p[0]-q[0], p[1]-q[1], p[2]-q[2]


def add(p, d, t):
    return p[0]+t*d[0], p[1]+t*d[1], p[2]+t*d[2]


def unit(v):
    k = 1.0 / math.hypot(*v)
    return v[0]*k, v[1]*k, v[2]*k


def cross(p, q):
    return p[1]*q[2]-p[2]*q[1], p[2]*q[0]-p[0]*q[2], p[0]*q[1]-p[1]*q[0]


def axes(pos, uv, ids):
    """Read ordered quads from crown.Crown.strip(), merge crossed fans by axis."""
    seen = set()
    k = 0
    while k < len(ids):
        left = ids[k]
        u, v = uv[left]
        tile = int(2*u) + int(2*v)*2
        if abs(2*u % 1 - .003) > .0001 or abs(2*v % 1 - .997) > .0001:
            raise ValueError('Unexpected WLG foliage coordinates')
        folded = abs(uv[ids[k+2]][0]-u) < .3
        stride = 12 if folded else 6
        line = []
        while True:
            if k + stride > len(ids):
                raise ValueError('Incomplete WLG branch')
            a, b, d = (pos[ids[k+j]] for j in (0, 2, 4))
            c = pos[ids[k+1]]
            if not line:
                width = math.dist(a, b) * (2 if folded else 1)
                line.append(b if folded else add(a, sub(b, a), .5))
            line.append(c if folded else add(c, sub(d, c), .5))
            k += stride
            if abs(2*uv[ids[k-stride+1]][1] % 1 - .003) < .0001:
                break
        identity = tuple(round(v, 4) for p in (line[0], line[-1]) for v in p)
        if identity not in seen:
            seen.add(identity)
            yield line, width, tile, folded


def frame(axis):
    side = unit(cross(axis, UP if abs(axis[1]) < .985 else (1., 0., 0.)))
    return side, cross(axis, side)


def arc(line):
    return sum(math.dist(a, b) for a, b in zip(line, line[1:]))


def sample(line, t):
    x = t * (len(line)-1)
    i = min(int(x), len(line)-2)
    d = sub(line[i+1], line[i])
    return add(line[i], d, x-i), unit(d)


def shoots(key, pos, uv, ids):
    """Emit the central shoot and tapering, pendant side shoots in alternating ranks."""
    rng = random.Random(SEED[key]).uniform
    little = key in ('TaigaYoung', 'TaigaFestive')
    pine = key == 'TaigaPine'
    for line, width, tile, folded in axes(pos, uv, ids):
        length = arc(line)
        # Repeated strips have already been merged. Long primary limbs are
        # modelled in the bark section, so only vegetate their outer growth.
        leader = folded and length > (.32 if little else .96)
        yield line, tile, leader, False
        n = min(16, int(length * (13 if little else 9.5) + rng(1., 2.)))
        if length < .075:
            continue
        bank = rng(-.73,.73)
        for i in range(n):
            t = .05+.86*(i+rng(.16,.84))/n
            start, axis = sample(line, t)
            side, normal = frame(axis)
            sign = 1 if i % 2 else -1
            az = bank + rng(-.43,.43) + (.36 if i%4 < 2 else -.36)
            lateral = add(tuple(s*math.cos(az) for s in side), normal, math.sin(az))
            out = add(axis, lateral, sign*rng(.74, 1.94))
            direction = unit(add(out, UP, rng(-.9,.27) if not pine else rng(-.5,.57)))
            size = min(width*(.68-.45*t), (.92-t*.64)*length,
                       .24 if little else .43) * rng(.68,1.08)
            tip = add(start, direction, size)
            mid = add(add(start, direction, size*.54), UP, -size*rng(.047,.154))
            yield [start, mid, tip], tile, False, True


def sprays(key, pos, uv, ids):
    """Tapered woody spines with spiral needles. All three needle faces share a tip."""
    rng = random.Random(2*SEED[key]).uniform
    points, coords, triangles = [], [], []
    pine = key == 'TaigaPine'
    little = key in ('TaigaYoung', 'TaigaFestive')
    for line, tile, leader, secondary in shoots(key, pos, uv, ids):
        length = arc(line)
        gauge = min(.012, .0016 + length*.012)
        phase = rng(0., math.tau)
        # Triangular sections meet at shared rings, even at the central bend.
        for j, p in enumerate(line):
            d = unit(sub(line[min(j+1,len(line)-1)], line[max(0,j-1)]))
            s, u = frame(d)
            t = j/(len(line)-1)
            k = len(points)
            r = gauge*(1.-.77*t)
            for i in range(3):
                a = phase+math.tau*i/3
                points.append(add(add(p, s, r*math.cos(a)),u,r*math.sin(a)))
                coords.append((.023+.026*i,.11+.77*t))
                if j:
                    x, y = k+i, k+(i+1)%3
                    triangles.extend((x-3, y-3, y, x-3, y, x))
        speed = (366 if little else 267) * (.89 if pine else 1.)
        start = .47 if leader else .06
        count = max(5, int(speed*length*(1.-start)))
        green = rng(.19,.42)
        for i in range(count):
            t = start+(1.-start)*(i+rng(.08,.92))/count
            base, axis = sample(line, t)
            side, up = frame(axis)
            angle = phase + 2.39996323*i + rng(-.34,.34)
            lateral = add(tuple(x*math.cos(angle) for x in side), up, math.sin(angle))
            blade = unit(cross(lateral, axis))
            forward = unit(add(lateral, axis, rng(.18,1.) + .88*t**5))
            top = cross(forward, blade)
            size = (.092 if pine else .048 if little else .068) * rng(.64,1.15)
            size *= (1.-.28*t**6) * (.91 if secondary else 1.)
            radius = size*rng(.033,.063)
            base = add(base, lateral, (.74-.55*t)*gauge)
            apex = add(base, forward, size)
            tone = green + rng(-.052,.074)+.08*t
            k = len(points)
            points.extend((add(base,blade,-radius),add(base,blade,radius),
                           add(base,top,radius*1.14),apex))
            coords.extend(((tone,.083),(tone+.035,.083),(tone+.096,.29),(tone+.27,.95)))
            triangles.extend((k,k+1,k+3, k+1,k+2,k+3, k+2,k,k+3))
    if not points:
        raise ValueError('Missing branch axes')
    return points, coords, triangles


def powder(key, pos, uv, ids):
    """Separate pillows of snow sitting astride lateral shoots, in the snow slot."""
    points, coords, triangles = [], [], []
    rng = random.Random(3*SEED[key]).uniform
    little = key in ('TaigaYoung', 'TaigaFestive')
    for line, tile, leader, secondary in shoots(key, pos, uv, ids):
        length = arc(line)
        if length < (.084 if little else .14) or leader or rng(0,1) > (.028,.16,.44,.79)[tile]:
            continue
        if abs(line[0][1] - line[-1][1]) > .77*length:
            continue
        # Keep sprays visible through the margins. Build the snow top as a
        # row of joined, asymmetric lobes, compressed where it meets the wood.
        width = min(length*.203, .041 if little else .067) * rng(.63,1.22)
        first = rng(.01,.21)
        last = rng(.65,.94)
        n = 8
        profile = [.14,.66,1.,rng(.42,.86),rng(.68,1.04),.56,.09]
        bias = rng(-.33,.33)
        for j, size in enumerate(profile):
            p, axis = sample(line, first+(last-first)*j/6)
            side = unit(cross(axis,UP if abs(axis[1])<.998 else (1.,0.,0.)))
            normal = cross(side,axis)
            center = add(add(p, normal, width*(.15+.20*size)),side,width*(bias+rng(-.25,.25)))
            k = len(points)
            for i in range(n):
                theta = i*math.tau/n
                r = size*width*rng(.79,1.19)
                points.append(add(add(center,side,r*math.cos(theta)),normal,r*(.66 if i<4 else .44)*math.sin(theta)))
                coords.append(((i+.25)/n,.12+.76*j/6))
                if j:
                    a,b = k+i,k+(i+1)%n
                    triangles.extend((a-n,b,b-n, a-n,a,b))
            if j in (0,6):
                cap = len(points)
                points.append(add(center,axis,(-.072 if j == 0 else .072)*width))
                coords.append((.5,.018 if j == 0 else .982))
                for i in range(n):
                    a, b = k+i, k+(i+1)%n
                    triangles.extend((cap,a,b) if j==0 else (cap,b,a))
    return points, coords, triangles


def extend(first, second):
    p, t, f = first
    other_p, other_t, other_f = second
    return p+other_p, t+other_t, f+[len(p)+k for k in other_f]
