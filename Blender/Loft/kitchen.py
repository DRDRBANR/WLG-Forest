"""Loft kitchen. Plan coordinates in cm, with the worktop on the +v wall."""

from math import cos, sin, pi, tau
import architecture
import loft_details as details


def _turned(m, mat, h, v, profile, n=16, caps=True):
    """Revolve a section (height, radius) from the bottom to the inside lip."""
    ring = [(cos(i * tau / n), sin(i * tau / n)) for i in range(n)]
    verts = [(h + x * radius, v + y * radius, z)
             for z, radius in profile for x, y in ring]
    top = len(verts) - n
    faces = []
    for i in range(n):
        j = (i + 1) % n
        for k in range(0, top, n):
            faces.append((k + i, k + j, k + n + j, k + n + i))
    if caps:
        # Cap vertices are separate to keep their normals out of the side wall.
        bottom, lid = len(verts), len(verts) + n
        verts.extend(verts[:n] + verts[top:top + n])
        for i in range(1, n - 1):
            faces.extend([(bottom, bottom + i + 1, bottom + i), (lid, lid + i, lid + i + 1)])
    m.mesh(mat, verts, faces, smooth=True)


def _pipe(m, mat, points, radius, n=8):
    """Mitered pipe along points in a vertical plane, e.g. a swing tap or handle."""
    x, y, _ = points[0]
    dx, dy = next((h - x, v - y) for h, v, _ in points if x != h or y != v)
    length = (dx * dx + dy * dy) ** .5
    u, w = dx / length, dy / length
    verts, faces = [], []
    for i, (h, v, z) in enumerate(points):
        a = points[max(0, i - 1)]
        b = points[min(len(points) - 1, i + 1)]
        du, dz = (b[0] - a[0]) * u + (b[1] - a[1]) * w, b[2] - a[2]
        length = (du * du + dz * dz) ** .5
        r = radius[i] if isinstance(radius, (tuple, list)) else radius
        for j in range(n):
            s = r * sin(j * tau / n) / length
            c = r * cos(j * tau / n)
            verts.append((h - c * w - dz * u * s,
                          v + c * u - dz * w * s, z + du * s))
            if i:
                p = (i - 1) * n + j
                q = (i - 1) * n + (j + 1) % n
                faces.append((p, q, q + n, p + n))
    m.mesh(mat, verts, faces, smooth=True)


def _bottle(m, h, v, z, mat, label, s=1.0):
    """Blown shoulders, foil capsule and a blank paper face for future lettering."""
    def lathe(key, profile, caps=False):
        _turned(m, key, h, v, [(z + a*s, b*s) for a, b in profile], 16, caps)

    lathe(mat, [(0,3.15), (.25,3.6), (.85,3.8), (16,3.8), (17.7,3.64),
                (18.6,3.29), (20.2,1.78), (21.5,1.39), (25.5,1.34)], True)
    lathe('Brass', [(25.1,1.43), (27,1.43), (27.2,1.67), (28,1.67),
                    (28.2,1.42), (29.9,1.38)], True)
    lathe('Wine' if mat != 'Wine' else 'Teal', [(23.6,1.47), (25.7,1.47)])

    # Align the six spans with the glass facets. Both the front and back of
    # the bar are accessible. Each reserved face gets its own full UV range.
    lathe(label, [(3.9,3.87), (14.2,3.87)])
    for angle in (0., pi):
        face = [(h + 3.94*s*sin(angle + (j-3)*pi/8),
                 v - 3.94*s*cos(angle + (j-3)*pi/8), z + a*s)
                for a in (4.72,13.38) for j in range(7)]
        m.mesh('Paper', face, [(i,i+1,i+8,i+7) for i in range(6)],
               uv=[(j/6, t) for t in (1.,0.) for j in range(7)])
    for a in (4.24,13.86):
        lathe('Brass', [(a-.11,3.93), (a+.11,3.93)])


def _kettle(m, h, v, z):
    """Enamel kettle with a swing bail and a tapered whistling spout."""
    def lathe(key, profile, caps=True):
        _turned(m, key, h, v, [(z+a, r) for a, r in profile], 28, caps)

    lathe('Steel', [(0,8.35), (.36,9.45), (.92,9.84), (1.42,9.8)])
    lathe('Wine', [(1.26,9.7), (2.1,10.45), (3.4,10.94), (5.3,11.06),
                   (8.3,10.7), (11.4,9.62), (13.55,8.15), (14.7,6.8),
                   (15.2,6.36), (15.76,6.33)])
    lathe('Cream', [(3.9,11.07), (4.38,11.12)], False)
    lathe('Steel', [(15.26,6.56), (15.74,6.87), (16.15,6.78), (16.26,6.2)])
    lathe('Wine', [(16.2,6.32), (16.81,5.83), (17.24,4.27), (17.52,2.1)])
    lathe('Brass', [(17.38,2.22), (17.81,2.13)])
    lathe('Graphite', [(17.73,1.35), (18.6,1.16), (19.16,2.24),
                       (19.95,2.3), (20.36,1.85)])
    for dx in (-.95, 0, .95):
        m.tube('Black', (h+dx,v-4.52,z+16.9), (h+dx,v-4.52,z+17.25), .22, n=8)

    # Keep the spout forward of the bail so it is readable from the aisle.
    def at(d, a):
        return h+.8*d, v-.6*d, z+a

    _pipe(m, 'Wine', [at(8,6.4), at(11,7.1), at(13.7,9.1), at(15.6,12.4),
                      at(16.66,15.2), at(17.37,17.1)], [4.1,3.8,3.15,2.6,2.19,2.26], 16)
    m.tube('Steel', at(17.06,16.3), at(17.7,18.), 2.55, n=16)
    m.tube('Graphite', at(17.64,17.86), at(17.95,18.68), 2.72, n=16)
    m.tube('Brass', at(17.94,18.64), at(18.07,18.98), .94)
    m.tube('Black', at(18.06,18.94), at(18.1,19.05), .48)
    m.tube('Graphite', at(17.7,18.1), at(12.05,19.55), .66, n=10)
    m.ball('Graphite', at(12.05,19.55), (1.12,1.12,.87), n=10)
    for sign in (-1, 1):
        x = h + sign*10.15
        m.tube('Steel', (h+sign*7.7,v,z+10), (x,v,z+10), 1.94)
        m.tube('Brass', (x,v,z+10), (x+sign*.73,v,z+10), 1.1)
        _pipe(m, 'Steel', [(x,v,z+10), (h+sign*11.46,v,z+16),
                           (h+sign*11.49,v,z+21.4), (h+sign*10.7,v,z+24.14),
                           (h+sign*8.46,v,z+26.12), (h+sign*5.5,v,z+26.82)], .8, 10)
    grip = [(h+i,v,z+27.4-.019*i*i) for i in (-7.6,-7.2,-6.,-3.,0.,3.,6.,7.2,7.6)]
    _pipe(m, 'Graphite', grip, [1.,1.5,1.48,1.34,1.33,1.34,1.48,1.5,1.], 12)


def _spoon_cup(m, h, v, z):
    """A glazed, open crock. The inner profile descends to the actual floor."""
    def lathe(key, profile, caps=True):
        _turned(m, key, h, v, [(z+a, r) for a, r in profile], 24, caps)

    lathe('Teal', [(0,4.9), (.75,5.08), (1.36,5.87), (2.65,6.54),
                   (4.6,6.78), (11.4,6.94), (13.7,7.16), (14.2,7.04),
                   (14.2,6.32), (11.4,6.16), (3.15,5.77), (1.5,4.86)])
    lathe('Cream', [(13.45,7.22), (14.05,7.33), (14.45,7.04),
                    (14.48,6.51), (14.17,6.18), (13.56,6.15)], False)
    lathe('Cream', [(3.1,6.67), (3.6,6.74)], False)
    lathe('Cream', [(11.85,7.04), (12.16,7.09)], False)
    _pipe(m, 'Teal', [(h+6.62+5.33*sin(i*pi/14),v,z+8.23+4.4*cos(i*pi/14))
                       for i in range(15)], 1.15, 12)
    for level in (3.86,12.58):
        m.ball('Teal', (h+6.62,v,z+level), (1.05,1.52,1.58), n=12)
    # A small hand-painted winter motif on the front.
    def enamel(dx,dz):
        r = 6.92 + .025*dz
        return h+dx, v-(r*r-dx*dx)**.5, z+7.68+dz

    for j in range(6):
        a, b = sin(pi*j/3), cos(pi*j/3)
        joint = enamel(1.63*a,1.63*b)
        m.tube('Cream', enamel(0,0), joint, .16, n=5)
        m.tube('Cream', joint, enamel(2.94*a,2.94*b), .16, n=5)
        for side in (-.68,.68):
            tip = enamel(2.22*a+side*b, 2.22*b-side*a)
            m.tube('Cream', joint, tip, .13, n=5)

    for dx, dy, height in ((-8.55,-2.2,29), (-3.15,2.4,33),
                           (2.72,-2.6,30), (8.35,1.72,31.7)):
        # A shallow scoop with a visible rim, not a solid ellipsoid.
        def scoop(a, b, depth):
            return (h+dx*(1+a*.033)+b,
                    v+dy*(1+a*.033)+depth+b*dx*.037, z+height+a)

        m.tube('Honey', (h+.09*dx,v+.28*dy,z+1.5), scoop(-3.1,0.,.26), .78, n=9)
        verts, faces = [], []
        width = 7
        for side in (0, 1):
            for i in range(9):
                angle = (i-4)*.36
                a = 4.12*sin(angle)
                for j in range(width):
                    u = (j-3)/3
                    b = 2.45*u*cos(angle)*(1+.18*sin(angle))
                    hollow = (1-u*u)*cos(angle)**2
                    verts.append(scoop(a,b,.99*hollow+side*(.29+.23*hollow)))
                    if i and j:
                        k = len(verts)-1
                        q = (k-width-1,k-width,k,k-1)
                        faces.append(q if not side else q[::-1])
        rim = [*range(7), *range(13,63,7), *range(61,55,-1), *range(49,0,-7)]
        for a,b in zip(rim,rim[1:]+rim[:1]):
            faces.append((a,a+63,b+63,b))
        m.mesh('Honey', verts, faces)


def _loaf(m, h, v, z):
    """A flat heel and four open scores, sculpted directly into the crust."""
    # Each score pinches to a point as it rolls down the shoulders. The
    # darker, higher lip and pale trough share the same vertex positions.
    rings = [(-18.,0,0), (-17.7,0,0), (-16.95,0,0), (-15.4,0,0)]
    for x in (-11.6,-4.25,3.8,11.1):
        rings.extend((x,du,lift) for du,lift in (
            (-2.8,0.), (-1.32,.37), (-1.02,.52), (-.61,-.58),
            (.08,-.92), (.84,-.19), (1.19,.33), (2.31,.1)))
    rings.extend([(15.15,0,0), (16.88,0,0), (17.7,0,0), (18.,0,0)])
    verts, crust, crumb = [], [], []
    n = 28
    for i, (x,du,lift) in enumerate(rings):
        for j in range(n):
            c, s = cos(j*tau/n), sin(j*tau/n)
            cut = max(0.,min(1.,(s-.43)*2.1))
            u = x + du*(.35+.65*cut)
            r = (1.-abs(u/18.04)**2.82)**.5
            y = 8.11*r*c*(1+.024*sin(u*.77+2*s)-.12*s)
            rise = 4.01 + 6.95*r*s + cut*lift
            rise += .145*sin(u*.79+3*c)*r + .08*cos(4*y+.5*u)*cut
            # Skew the cuts across the crown, then turn the bread on the board.
            a = u + .36*y*r
            verts.append((h+.99*a+.14*y, v-.14*a+.99*y, z+max(0.,rise)))
            if i:
                p = (i-1)*n+j
                q = (i-1)*n+(j+1)%n
                exposed = .43 < sin((j+.5)*tau/n) and 4 < i < 36 and (i-4)%8 in (3,4,5,6)
                (crumb if exposed else crust).append((p,q,q+n,p+n))
    for start, direction in ((0,-1), (len(verts)-n,1)):
        centre = len(verts)
        verts.append(tuple(sum(p)/n for p in zip(*verts[start:start+n])))
        crust.extend((centre,start+j,start+(j+direction)%n) for j in range(n))
    for key, faces in (('Ochre',crust), ('Cream',crumb)):
        ids = sorted({i for face in faces for i in face})
        remap = {i:j for j,i in enumerate(ids)}
        m.mesh(key, [verts[i] for i in ids], [[remap[i] for i in f] for f in faces])
    for dx,dy,size in ((-16,-5,.43), (-14.4,-5.7,.26), (11.4,-9.6,.33), (12.8,-9.2,.23)):
        m.ball('Cream' if size<.3 else 'Ochre', (h+dx,v+dy,z+.65*size),
               (1.33*size,.84*size,.65*size), n=6)


def _panel(m, x, y, z, width, height, handle=None):
    """Honey oak framed cabinet doors facing the aisle."""
    m.box('Honey', (x, y + 1.2, z), (width, 2, height), .32)
    for sign in (-1, 1):
        m.box('Honey', (x + sign * (width / 2 - 2.5), y, z), (5, 1.4, height))
        m.box('Honey', (x, y, z + sign * (height / 2 - 2.5)), (width - 10, 1.4, 5))
    if handle is None:
        return
    pos = z + handle
    for sign in (-1, 1):
        xx = x + sign * 6
        m.tube('Brass', (xx, y - 4.2, pos), (xx, y + .5, pos), .85, n=8)
    m.tube('Brass', (x - 8, y - 4, pos), (x + 8, y - 4, pos), .93, n=8)


def _cabinet(m):
    # Leave a pocket beneath the stone cutout. The solid cabinet top used
    # to be visible through the bottom of the sink at exactly z=87.
    # The two 2 cm end skins own the outer planes at h=215 and h=591.
    # Finish the carcass at their inner edges so the skins close the box.
    frames = [(217, 589, 840.5, 899.5, 9), (217, 589, 840.5, 899.5, 87),
              (279, 351, 844, 884, 87), (279, 351, 844, 884, 69)]
    verts = [(x, y, z) for l, r, a, b, z in frames
             for x, y in ((l, a), (r, a), (r, b), (l, b))]
    faces = [(3, 2, 1, 0), (12, 13, 14, 15)]
    for k in (0, 4, 8):
        for i in range(4):
            if k == 0 and i in (1, 3):
                continue  # Both end faces belong to the oak boards.
            j = (i + 1) % 4
            faces.append((k+i, k+j, k+4+j, k+4+i))
    m.mesh('Walnut', verts, faces, smooth=False)


def _sink(m):
    # One pressed sheet. The lip covers even the chamfered corners of
    # the 68 x 36 cm opening. Each ring shares its edge with the next.
    profile = [(36, 20, 3.5, 91.6), (36, 20, 3.5, 92.55),
               (35.55, 19.55, 3.3, 93), (33, 17, 4, 93), (32.3, 16.3, 4, 92.4),
               (31, 15, 4.5, 76), (30.4, 14.4, 4, 74.4), (29, 13, 3, 73.6)]
    verts, faces = [], []
    for w, d, radius, z in profile:
        for corner, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for step in range(7):
                angle = (corner + step / 6) * pi / 2
                verts.append((315 + sx*(w-radius) + radius*cos(angle),
                              864 + sy*(d-radius) + radius*sin(angle), z))
    n = len(verts) // len(profile)
    last = len(verts) - n
    for k in range(0, last, n):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k+i, k+j, k+n+j, k+n+i))
    faces.append(tuple(range(last, last+n)))
    m.mesh('Steel', verts, faces, smooth=False)
    m.tube('Graphite', (321, 866, 73.4), (321, 866, 73.84), 4, n=32)
    m.tube('Steel', (321, 866, 73.75), (321, 866, 74.05), 3.35, n=32)
    for i in range(8):
        x, y = 321 + 2.2*cos(i*tau/8), 866 + 2.2*sin(i*tau/8)
        m.tube('Graphite', (x, y, 74), (x, y, 74.14), .48, n=8)


def _wall(m):
    box, tube = m.box, m.tube
    box('Walnut', (403, 872, 4.65), (370, 54.3, 9.3))
    _cabinet(m)
    for h in (216, 590):
        box('Honey', (h, 869.25, 48), (2, 60.5, 78))
    for x, width in ((244, 56), (294, 41.5), (336.5, 41.5), (389.5, 62),
                     (518.5, 44), (564, 45)):
        if x in (244, 389.5):
            for z, height in ((27, 33), (56.5, 24), (78, 17)):
                _panel(m, x, 838.8, z, width, height, 0)
        else:
            _panel(m, x, 838.8, 48.5, width, 76, 29)

    # A stone top with a true cutout, inset sink, drainboard and a brass gooseneck tap.
    for start, end in ((214, 281), (349, 592)):
        box('Stone', ((start + end) / 2, 867.5, 89.5), (end - start, 65, 5), .55)
    for y, depth in ((840.5, 11), (891, 18)):
        box('Stone', (315, y, 89.5), (68, depth, 5), .4)
    box('Stone', (403, 898, 97), (378, 4, 10), .55)
    _sink(m)
    for i in range(7):
        box('Steel', (245, 848 + i * 5, 92.4), (43, 1.6, .9), .36)
    tube('Brass', (315, 888, 92), (315, 888, 103), 3.2)
    tube('Brass', (315, 888, 99), (323, 886, 104), 1.2)
    _pipe(m, 'Brass', [(315, 888, 101)] +
          [(315, 877 + 11 * cos(i * pi / 12), 116 + 11 * sin(i * pi / 12))
           for i in range(13)] + [(315, 866, 111)], 1.48, 12)
    tube('Graphite', (315, 866, 109), (315, 866, 113), 1.8)

    # Upper doors, two open walnut shelves with triangular black brackets.
    for x, width in ((243, 56), (548, 84)):
        box('Honey', (x, 884, 181), (width, 31, 77), .6)
        for side in (-1, 1):
            _panel(m, x + side * width / 4, 866.4, 181, width / 2 - 1.2, 76, -30)
        box('Walnut', (x, 882, 220.5), (width + 2, 35, 3), .5)
        box('Amber', (x, 871, 142.1), (width - 6, 2, .75))
    for z in (148, 191):
        box('Walnut', (345, 885, z), (141, 29, 4.5), .5)
        for x in (287, 402):
            box('Graphite', (x, 897, z - 10), (3, 3, 17))
            tube('Graphite', (x, 897, z - 17), (x, 875, z - 2), 1.25, n=6)
    box('Amber', (345, 873, 145.4), (116, 1.7, .8))
    for i, mat in enumerate(('Cream', 'Teal', 'Wine', 'Cream')):
        details.mug(m, 287 + 15 * i, 882, 150.25, mat, filled=False)
    for i, mat in enumerate(('Ochre', 'Cream', 'Wine')):
        x, z = 357 + i * 19, 172 - i * 3
        details.canister(m, x, z, mat)
    for i, mat in enumerate(('Bottle', 'Teal', 'Wine', 'Bottle', 'Bottle')):
        _bottle(m, 286 + 11 * i, 885 - (i % 2) * 4, 193.25, mat,
                'Cream' if i != 3 else 'Ochre', .81 + .08 * (i % 3))
    for x, count in ((354, 5), (391, 3)):
        for i in range(count):
            details.plate(m, x, 884, 193.25 + 0.98*i, 12, 'Cream' if i%2==0 else 'Teal')

    # Dark ceramic hob, inset oven with rails and a flared extractor hood.
    box('Graphite', (458, 838, 48), (71, 5, 77), .75)
    box('Black', (458, 835.2, 44), (60, 1, 43), .45)
    for z in (33, 48):
        box('Steel', (458, 834.6, z), (51, .28, .65))
    box('Steel', (458, 835, 78), (70, 1.8, 15))
    for x in (433, 444, 472, 483):
        tube('Graphite', (x, 834, 78), (x, 831, 78), 3.3)
        box('Cream', (x, 830.8, 80), (.5, .5, 1.5))
    box('Black', (458, 833.8, 78), (13, .7, 6))
    # The seven-segment display and blinking colon are driven in FWLGLoft.
    for x in (433,444,472,483):
        for tick in range(-4,5):
            a = tick*pi/6
            box('Black', (x+4.57*sin(a),834.04,78+4.57*cos(a)), (.43,.25,.5))
    _pipe(m, 'Steel', [(430, 836, 65), (430, 829, 65), (486, 829, 65), (486, 836, 65)], 1.44)
    box('Wine', (448, 827.5, 49), (22, 1.2, 34), .5)
    tube('Wine', (437, 829, 65), (459, 829, 65), 2)
    for z in (35, 38, 41):
        box('Cream', (448, 826.8, z), (21.9, .4, 1))
    box('Graphite', (458, 865, 93), (72, 53, 2), .75)
    for x in (441, 475):
        for y in (853, 877):
            tube('Steel', (x, y, 94), (x, y, 94.4), 10, n=20)
            tube('Black', (x, y, 94.4), (x, y, 94.7), 9.3, n=20)
    box('Graphite', (458, 876, 156), (78, 46, 8), .9)
    box('Steel', (458, 852.5, 156), (77, 1.5, 5))
    box('Amber', (458, 862, 151.5), (43, 4, 1))
    rings = [(458 + sx * w, v + sy * d, z)
             for z, w, v, d in ((160, 38, 876, 22), (181, 16, 886, 12))
             for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    m.mesh('Graphite', rings, [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)], smooth=False)
    box('Graphite', (458, 886, 201), (32, 24, 40), .6)

    _kettle(m, 441, 853, 94.7)

    details.boards(m)
    _bottle(m, 514, 881, 92, 'Bottle', 'Cream', 1.1)
    _bottle(m, 526, 873, 92, 'Bottle', 'Wine', .81)
    _spoon_cup(m, 575, 864, 92)
    # Bread board and scored loaf by the sink.
    box('Walnut', (385, 862, 93.2), (50, 34, 2.4), 1, yaw=-8)
    _loaf(m, 384, 862, 94.4)


def _pendant(m, h):
    # Hang the two level shades from the same plane as the roof boards.
    y = 642
    z = architecture.height(h)
    m.tube('Graphite', (h, y, 227), (h, y, z - 4), .65, n=8)
    m.tube('Graphite', (h, y, z - 9), (h, y, z + 6), 5.2, n=16)
    m.tube('Brass', (h, y, z - 10), (h, y, z - 8), 3.2)
    _turned(m, 'Graphite', h, y, [(198, 21), (199.5, 21), (201, 20),
                                  (211, 16), (216, 11), (218, 6)], 24, caps=False)
    _turned(m, 'Graphite', h, y, [(216, 6.2), (218.5, 5), (227, 5),
                                  (227.5, 3.5), (230, 2)], 24)
    m.tube('Brass', (h, y, 219), (h, y, 222), 5.3, n=20)
    _turned(m, 'Brass', h, y, [(199, 19.9), (197.5, 19.9), (197.5, 21.3),
                               (199, 21.3), (199, 20.7)], 24, caps=False)
    _turned(m, 'Cream', h, y, [(217, 5), (215, 10.5), (210, 15.3),
                               (200, 19.4), (198.5, 20.3)], 24, caps=False)
    m.tube('Brass', (h, y, 206), (h, y, 217), 3.5, n=16)
    m.ball('Amber', (h, y, 201), (6.6, 6.6, 8.2))


def _island(m):
    box = m.box
    box('Walnut', (409, 642.5, 4.5), (194, 91, 9))
    box('Honey', (409, 642.5, 47.5), (202, 97, 77), .6)
    box('Walnut', (409, 593, 47), (198, 2, 76))
    for h in (334, 384, 434, 484):
        _panel(m, h, 590.8, 47.5, 48.8, 76)
        # Deep storage drawers facing the cooker.
        for z, height in ((26, 33), (56, 24), (77, 16)):
            box('Honey', (h, 692, z), (48, 2.7, height), .55)
            m.tube('Brass', (h, 693, z), (h, 696, z), 1.1, n=8)
            m.tube('Brass', (h, 696, z), (h, 697, z), 2.25)
    for x in (308, 510):
        for y in (595, 690):
            box('Honey', (x, y, 47.5), (5, 7, 77), .53)
        for z in (12, 82):
            box('Honey', (x, 642.5, z), (5, 89, 6))
    box('Walnut', (409, 642.5, 85.6), (213, 110, 3.2), .55)
    box('Stone', (409, 642.5, 89.5), (218, 115, 5), 1.2)

    details.place(m, 354, 622, 1)
    details.place(m, 464, 622, -1)
    details.fruit(m, 409, 643)
    for i, mat in enumerate(('Cream', 'Walnut')):
        details.mill(m, 404 + 10*i, mat)
    for h in (350, 466):
        _pendant(m, h)


def _bar(m):
    box, tube = m.box, m.tube
    # Short return, brass foot rail and one stool. Keep the 86 cm entrance clear.
    box('Walnut', (74, 793, 99.3), (108, 42, 5.4), 1.25)
    box('Honey', (74, 793, 95), (104, 38, 3.2), .6)
    for x in (30, 118):
        for y in (780, 806):
            box('Graphite', (x, y, 47), (5, 5, 94), .34)
        box('Graphite', (x, 793, 13), (5, 26, 5))
    tube('Brass', (30, 805, 21), (118, 805, 21), 1.9)
    for i in range(9):
        box('Honey', (36.4 + i * 9.4, 781, 53), (8.65, 4, 81), .4)
    box('Graphite', (74, 781, 12), (88, 5, 5))
    for h in (50,):
        y = 849
        for i in range(4):
            a, b = i * pi / 2 + pi / 4, i * pi / 2 + 3 * pi / 4
            tube('Graphite', (h + 22 * cos(a), y + 22 * sin(a), .5),
                 (h + 13 * cos(a), y + 13 * sin(a), 68), 1.85, n=8)
            tube('Brass', (h + 19 * cos(a), y + 19 * sin(a), 23),
                 (h + 19 * cos(b), y + 19 * sin(b), 23), 1.08, n=8)
        tube('Walnut', (h, y, 67), (h, y, 70), 19, n=20)
        _turned(m, 'Wine', h, y, [(70, 18), (71.2, 19), (74, 19), (75, 18),
                                    (76, 15), (76, 6)], 20)
    box('Teal', (55, 793, 102.2), (38, 29, .41))
    details.bar_set(m)
    # A stitched linen mat, a teaspoon and two dried citrus slices.
    for y in (780,806):
        for x in range(38,74,3):
            box('Paper', (x,y,102.46), (1.6,.24,.14))
    from bar_notes import bottles
    bottles(m)


def make(m):
    _wall(m)
    _island(m)
    _bar(m)
