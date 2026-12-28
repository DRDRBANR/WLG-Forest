"""One winter trail sign. Metres in UE coordinates, outward face along +X."""
from math import cos, exp, hypot, pi, sin, tau
from pathlib import Path
from random import Random

from crown import Crown, write
from generate import Mesh, cross, sub, unit


NAME = 'StoryMillSign'
TEXT = 'к лесопилке'
MID = 1.40
COLORS = dict(TaigaBark='72503c', TaigaSnow='d4e0ea', Larch='75432e',
              Sapwood='9a6141', Heartwood='4e3028', Iron='3c3a39',
              Pewter='978775', Whitewash='fff0c8')


def _arc(cx, cy, rx, ry, start=0., end=tau, count=24):
    return [(cx+rx*cos(t), cy+ry*sin(t)) for t in
            (start+(end-start)*i/count for i in range(count+1))]


# Stroke paths in x-height units, in reading order. Making the inscription
# part of the mesh keeps the same lettering in both Unreal and GLB viewers.
GLYPHS = {
    'к': (.74, [[(.09,.01), (.085,.98)], [(.09,.48), (.29,.51), (.69,1.)],
                [(.30,.505), (.45,.40), (.72,.01)]]),
    'л': (.78, [[(.015,.01), (.12,.045), (.20,.18), (.255,.54), (.28,.97),
                 (.69,.985), (.70,.03)]]),
    'е': (.81, [[(.09,.49), (.73,.50)] + _arc(.41,.505,.32,.49,0.,1.80*pi,24)[1:]]),
    'с': (.73, [_arc(.427,.499,.36,.484,.248*pi,1.76*pi,21)]),
    'о': (.83, [_arc(.415,.50,.345,.49)]),
    'п': (.80, [[(.09,.01), (.10,.98), (.71,.98), (.72,.01)]]),
    'и': (.80, [[(.09,.99), (.09,.02)], [(.10,.055), (.71,.95)], [(.71,.98), (.72,.015)]])
}


def _face(g, slot, a, b, c):
    n = unit(cross(sub(b,a), sub(c,a)))
    g.faces[slot].append(((a,n,(0.,1.)), (b,n,(1.,1.)), (c,n,(1.,0.))))


def _front(g, slot, a, b, c):
    if cross(sub(b,a), sub(c,a))[0] < 0:
        b, c = c, b
    _face(g, slot, a, b, c)


def _paint(g):
    # Facing -X in UE, the viewer's right is -Y. Keep the letters above
    # the raised grain, with a slight rake and the pressure of a broad brush.
    metrics = [GLYPHS[c][0]+.275 if c != ' ' else .41 for c in TEXT]
    span = sum(metrics)-.275
    scale = 1.218/span
    start = -.5*span
    r = Random(1110).uniform
    for ch, advance in zip(TEXT, metrics):
        baseline = r(-.013,.013)
        height = r(.985,1.015)
        def place(x, y):
            return (.119, -scale*(start+x+.025*y), MID+.134*(height*y-.50+baseline))
        if ch != ' ':
            for path in GLYPHS[ch][1]:
                closed = hypot(*sub(path[0], path[-1])) < 1e-6
                edges = []
                for j, p in enumerate(path):
                    prev = path[j-1] if j else (path[-2] if closed else p)
                    nxt = path[j+1] if j+1<len(path) else (path[1] if closed else p)
                    left = unit(sub(p,prev)) if p != prev else unit(sub(nxt,p))
                    right = unit(sub(nxt,p)) if p != nxt else left
                    tx,ty = unit((left[0]+right[0], left[1]+right[1]))
                    weight = (.078+.017*abs(ty))*r(.971,1.029)
                    radius = weight / max(.56, tx*left[0]+ty*left[1])
                    edges.append([place(p[0]-ty*k*radius,p[1]+tx*k*radius) for k in (-1,1)])
                    if not closed and j in (0,len(path)-1):
                        # Round the exposed brush tips only.
                        tip = (1 if j else -1)*weight*.7
                        a,b = edges[-1]
                        c = place(p[0]+tx*tip-ty*.66*weight,p[1]+ty*tip+tx*.66*weight)
                        d = place(p[0]+tx*tip+ty*.66*weight,p[1]+ty*tip-tx*.66*weight)
                        _front(g,'Whitewash',a,b,c)
                        _front(g,'Whitewash',a,c,d)
                if closed:
                    edges[-1] = edges[0]
                for (a,b),(d,c) in zip(edges,edges[1:]):
                    _front(g,'Whitewash',a,b,c)
                    _front(g,'Whitewash',a,c,d)
        start += advance


def _board(g):
    # A single through-cut board, with clipped corners and bevels on both faces.
    rim = [(-.749,.116), (-.718,.150), (.712,.149), (.748,.112),
           (.746,-.113), (.713,-.144), (-.716,-.149), (-.748,-.119)]
    previous = None
    for x, inset in ((.116,.008), (.109,0.), (.061,0.), (.055,.006)):
        ring = [(x,-u*(1-inset/.75),MID+v*(1-inset/.15)) for u,v in rim]
        for i,b in enumerate(ring):
            a = ring[i-1]
            if x == .116:
                _face(g,'Larch',(x,0.,MID),a,b)
            if x == .055:
                _face(g,'Larch',(x,0.,MID),b,a)
            if previous:
                p,q = previous[i-1],previous[i]
                slot = 'Heartwood' if x == .061 else 'Sapwood'
                _face(g,slot,p,a,b)
                _face(g,slot,p,b,q)
        previous = ring

    # Taper the fibre streaks and bend them around two old branch knots.
    rng = Random(55101)
    r = rng.uniform
    knots = [(-.501,.089),(.381,-.082)]
    for _ in range(84):
        a = r(-.702,.631)
        span = min(.705-a,r(.049,.54))
        h = r(-.130,.131)
        w = r(.0005,.0029)
        slot = rng.choice(('Heartwood','Sapwood'))
        for i in range(13):
            t = i/12
            y = a+t*span
            z = h+.0022*sin(23*y+h*60)+.0012*sin(49*y+8*h)
            for u,v in knots:
                z += (h-v)*exp(-((y-u)/.062)**2-((h-v)/.031)**2)
            d = w*(.06+sin(t*pi))*(1+.2*sin(t*19.))
            c,e = [(.1168,-y,MID+z+offset) for offset in (-d,d)]
            if i:
                _front(g,slot,p,q,c)
                _front(g,slot,q,e,c)
            p,q = c,e
    for u,v in knots:
        for k in range(4):
            a = .032-.007*k
            loop = _arc(u,v,a,.35*a,count=18)
            for p,q in zip(loop,loop[1:]):
                x = .117+.0002*k
                _front(g,'Heartwood' if k%2 else 'Sapwood',
                       (x,-u,MID+v),(x,-p[0],MID+p[1]),(x,-q[0],MID+q[1]))
    _paint(g)


def _snow(g):
    # Closed cross sections along -Y. Embed the ends of the drift in the wood.
    rows = []
    for j in range(57):
        t = j/56
        edge = max(.08, min(1., (min(t,1.-t)*17.)**.62))
        row = []
        for k in range(21):
            a = tau*k/20
            height = .052+.011*sin(13*t)+.006*cos(28*t)+.005*sin(52*t+a)
            width = .058+.006*sin(29*t)+.007*cos(18*t-2*a)
            x = .087+edge*width*cos(a)
            z = 1.537+.022*edge+edge*height*sin(a)
            z += edge*(.006*sin(31*t+a)-.014*cos(a)**4)
            normal = unit((cos(a), (1-2*t)*(1-edge)*2+.10*sin(15*t), sin(a)))
            row.append(((x,.713-1.426*t,z), normal, (k/20,1.-t)))
        rows.append(row)
    g.strip('TaigaSnow',rows)


def meshes(dest):
    g = Crown()
    g.faces = {name: [] for name in COLORS}
    g.stem(lambda t: (.004*sin(3*t),.013*sin(t*4.),-.325+1.837*t),
           lambda t: .082-.020*t+.009*cos(t*5.), 24, 15)
    metal = Mesh()
    # Through-bolts at the post, riveted straps at both ends of the plank.
    for y in (-.68,.68):
        metal.box('Iron',(.117,y,MID),(.005,.033,.272))
        for dz in (-.089,.089):
            z = MID+dz
            metal.rod('Pewter',(.118,y,z),(.124,y,z),.014,.012,n=18)
            metal.rod('Iron',(.123,y,z),(.13,y,z),.009,.008,n=6)
    for dz in (-.084,.084):
        z = MID+dz
        metal.rod('Iron',(-.082,0,z),(.09,0,z),.009,n=12)
        metal.rod('Pewter',(-.082,0,z),(-.066,0,z),.023,.022,n=16)
        metal.rod('Iron',(-.093,0,z),(-.081,0,z),.014,.016,n=6)
    for slot, faces in metal.f.items():
        for face in faces:
            _face(g,slot,*face)
    _board(g)
    _snow(g)
    path = Path(dest)/(NAME+'.glb')
    path.parent.mkdir(parents=True, exist_ok=True)
    write(NAME,g,path,tuple(COLORS),tuple(COLORS.values()))
    return path
