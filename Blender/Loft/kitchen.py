"""Loft kitchen. Plan coordinates in cm, with the worktop on the +v wall."""

from math import cos, sin, pi, tau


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
        for j in range(n):
            s = radius * sin(j * tau / n) / length
            c = radius * cos(j * tau / n)
            verts.append((h - c * w - dz * u * s,
                          v + c * u - dz * w * s, z + du * s))
            if i:
                p = (i - 1) * n + j
                q = (i - 1) * n + (j + 1) % n
                faces.append((p, q, q + n, p + n))
    m.mesh(mat, verts, faces, smooth=True)


def _bottle(m, h, v, z, mat, label, s=1.0):
    _turned(m, mat, h, v, [(z + a * s, b * s) for a, b in
                           [(0, 3.2), (.7, 3.8), (17, 3.8), (19, 3.4),
                            (21, 1.7), (22, 1.4), (29, 1.4)]], 12)
    m.tube(label, (h, v, z + 4 * s), (h, v, z + 13 * s), 3.92 * s)
    m.tube('Brass', (h, v, z + 26 * s), (h, v, z + 30 * s), 1.62 * s)


def _mug(m, h, v, z, mat, side=1):
    _turned(m, mat, h, v, [(z, 3.3), (z + 1, 4), (z + 9.5, 4.55),
                           (z + 9.9, 4.42), (z + 9.9, 4.08), (z + 8.6, 3.99)])
    m.tube('Walnut', (h, v, z + 8.55), (h, v, z + 8.7), 3.99, n=16)
    _turned(m, 'Cream', h, v, [(z + 8.3, 4.56), (z + 8.9, 4.56)], caps=False)
    _pipe(m, mat, [(h + side * (4 + 3.2 * sin(i * pi / 8)), v,
                    z + 5.3 + 3.1 * cos(i * pi / 8)) for i in range(9)], .78)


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
    frames = [(215, 591, 840.5, 899.5, 9), (215, 591, 840.5, 899.5, 87),
              (279, 351, 844, 884, 87), (279, 351, 844, 884, 69)]
    verts = [(x, y, z) for l, r, a, b, z in frames
             for x, y in ((l, a), (r, a), (r, b), (l, b))]
    faces = [(3, 2, 1, 0), (12, 13, 14, 15)]
    for k in (0, 4, 8):
        for i in range(4):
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
    box('Walnut', (403, 872, 5), (373, 55, 10))
    _cabinet(m)
    for h in (216, 590):
        box('Honey', (h, 869, 48), (2, 60, 78))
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
        _mug(m, 287 + 15 * i, 882, 150.25, mat)
    for i, mat in enumerate(('Ochre', 'Cream', 'Wine')):
        x, z = 357 + i * 19, 172 - i * 3
        tube(mat, (x, 884, 150.25), (x, 884, z), 8, n=16)
        tube('Walnut', (x, 884, z), (x, 884, z + 2.5), 8.3, n=16)
        tube('Brass', (x, 884, z + 2.4), (x, 884, z + 3.8), 1.8)
        box('Cream' if i != 1 else 'Teal', (x, 876, 161), (6, .6, 5), .2)
    for i, mat in enumerate(('Bottle', 'Teal', 'Wine', 'Bottle', 'Bottle')):
        _bottle(m, 286 + 11 * i, 885 - (i % 2) * 4, 193.25, mat,
                'Cream' if i != 3 else 'Ochre', .81 + .08 * (i % 3))
    for x, count in ((354, 5), (391, 3)):
        for i in range(count):
            z = 193.25 + 2.2 * i
            _turned(m, 'Cream' if i % 2 == 0 else 'Teal', x, 884,
                    [(z, 8), (z + 3.2, 12), (z + 4.1, 12), (z + 2, 8)])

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
    # Four seven-segment digits behind the oven glass. The clock reads 18:05.
    for h, segments in zip((453.7,456.2,459.8,462.3), ('bc','abcdefg','abcdef','acdfg')):
        for seg, dx, dz in zip('abcdefg', (0,.81,.81,0,-.81,-.81,0), (1.84,.92,-.92,-1.84,-.92,.92,0)):
            if seg in segments:
                size = (.24,.21,1.56) if dx else (1.45,.21,.23)
                box('Amber', (h+dx, 833.4, 78+dz), size)
    for z in (77.23,78.77):
        box('Amber', (458,833.4,z), (.31,.21,.32))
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

    # Red enamel stove kettle, lid, insulated handle, spout and whistle.
    _turned(m, 'Wine', 441, 853, [(94.7, 8), (96, 10), (102, 10.6),
                                  (107, 9.9), (111, 6.8), (112, 6.7)], 20)
    tube('Steel', (441, 853, 111), (441, 853, 112.6), 6.7, n=16)
    tube('Graphite', (441, 853, 112.5), (441, 853, 115.1), 2.8)
    tube('Wine', (447, 853, 101), (456, 853, 112), 3.1)
    tube('Steel', (455, 853, 111), (457, 853, 113), 3.5)
    _pipe(m, 'Graphite', [(441 + 10 * cos(i * pi / 14), 853,
                           105 + 16 * sin(i * pi / 14)) for i in range(15)], 1.45)

    for x, y, mat in ((540, 892, 'Walnut'), (563, 888, 'Honey')):
        box(mat, (x, y, 107), (27, 2.8, 30), 1.2)
        box(mat, (x, y, 126), (6, 2.8, 11), 1.2)
        tube('Graphite', (x, y - 1.6, 128), (x, y - 1.2, 128), 1.25, n=8)
    _bottle(m, 514, 881, 92, 'Bottle', 'Cream', 1.1)
    _bottle(m, 526, 873, 92, 'Bottle', 'Wine', .81)
    tube('Teal', (575, 864, 92), (575, 864, 109), 6.3, n=16)
    for i in range(4):
        p = (565 + 6 * i, 862 + (i % 2) * 6, 121 + (i % 3) * 3)
        tube('Honey', (575, 864, 99), p, .93, n=7)
        m.ball('Honey', p, (2.6, 1.4, 4), n=8)
    # Bread board and scored loaf by the sink.
    box('Walnut', (385, 862, 93.2), (50, 34, 2.4), 1, yaw=-8)
    m.ball('Ochre', (384, 862, 98), (17, 9.2, 6.6))
    for x in (375, 381, 387, 393):
        zz = 98 + 6.6 * (1 - ((x - 384) / 17) ** 2) ** .5
        _pipe(m, 'Cream', [(x - 2.2, 857, zz - 1.25), (x, 862, zz),
                           (x + 2.2, 867, zz - 1.25)], .62, 6)


def _pendant(m, h):
    # The canopy meets a 1:2 pitched ceiling. Keep the two shades level.
    y = 642
    z = 500 - abs(h - 533) * .5
    m.tube('Graphite', (h, y, 227), (h, y, z - 4), .65, n=8)
    m.tube('Graphite', (h, y, z - 9), (h, y, z + 4), 5.2, n=16)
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


def _place(m, x, y, side):
    """Woven striped mat, porcelain with contrast band, cutlery and a mug."""
    m.box('Wine', (x, y, 92.23), (56, 38, .45))
    for sign in (-1, 1):
        for offset in (23, 25):
            m.box('Cream', (x + sign * offset, y, 92.52), (.65, 38, .14))
    _turned(m, 'Cream', x, y, [(92.5, 8), (92.8, 10), (95.1, 14),
                               (95.7, 14), (95.7, 13), (93.5, 9)], 24)
    _turned(m, 'Teal', x, y, [(95.62, 13.8), (95.8, 13.8), (95.8, 13.3),
                              (95.62, 13.3)], 24, caps=False)
    for sign in (-1, 1):
        xx = x + 18 * sign
        m.box('Brass', (xx, y - 5, 92.94), (1.45, 12, .95), .3)
        if sign == -1:
            m.box('Steel', (xx, y + 3, 92.84), (2.8, 4, .75))
            for dx in (-1.1, 0, 1.1):
                m.box('Steel', (xx + dx, y + 7, 92.84), (.57, 4, .75))
        else:
            m.ball('Steel', (xx, y + 5.2, 92.95), (2.5, 4.7, .53), n=10)
    _mug(m, x + side * 19, y + 26, 92, 'Teal' if side == 1 else 'Wine', side)


def _fruit(m, h, v):
    _turned(m, 'Walnut', h, v, [(92, 9), (93, 10), (96, 15), (102, 20),
                                (103.4, 20), (103.5, 19), (97, 14), (94, 9)], 24)
    for layer, count, radius, z in ((0, 7, 11.6, 100), (1, 5, 8.3, 107), (2, 1, 0, 112.6)):
        for i in range(count):
            a = tau * i / count + .45 * layer
            x, y = h + radius * cos(a), v + radius * sin(a)
            m.ball('Orange', (x, y, z), (4.72, 4.72, 4.16), n=12)
            m.ball('Leaf', (x, y, z + 4), (1.1, 1.1, .49), n=6)
            if (i + layer) % 3 == 2:
                # Curved leaves folded along the vein.
                verts = []
                for d, width, lift in ((0, .1, 4.35), (3, 1.65, 5.3),
                                       (6, 1.45, 5.6), (9, .1, 4.6)):
                    for side in (-1, 0, 1):
                        verts.append((x + cos(a) * d - sin(a) * width * side,
                                      y + sin(a) * d + cos(a) * width * side,
                                      z + lift + abs(side) * width * .44))
                faces = [(j, j + 3, j + 4, j + 1) for j in (0, 1, 3, 4, 6, 7)]
                m.mesh('Leaf', verts, faces + [f[::-1] for f in faces], smooth=False)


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

    _place(m, 354, 622, 1)
    _place(m, 464, 622, -1)
    _fruit(m, 409, 643)
    for i, mat in enumerate(('Cream', 'Walnut')):
        h = 404 + 10 * i
        _turned(m, mat, h, 681, [(92, 3.5), (94, 4), (98, 3.2), (103, 2.6),
                                 (105, 4), (106, 4), (108, 2.8)], 12)
        m.ball(mat, (h, 681, 110), (4.1, 4.1, 4.2), n=12)
        m.tube('Brass', (h, 681, 114), (h, 681, 115.1), .94, n=8)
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
    _mug(m, 57, 796, 102.41, 'Cream', -1)
    # A stitched linen mat, a teaspoon and two dried citrus slices.
    for y in (780,806):
        for x in range(38,74,3):
            box('Paper', (x,y,102.46), (1.6,.24,.14))
    tube('Steel', (67,788,102.68), (67,799,102.68), .38)
    m.ball('Steel', (67,801,102.78), (1.53,2.4,.42), n=12)
    for x,y,z in [(43,787,102.42),(46,789,103.12)]:
        tube('Ochre', (x,y,z), (x,y,z+.7), 4.55, n=20)
        tube('Cream', (x,y,z+.7), (x,y,z+.76), 4.12, n=20)
        tube('Orange', (x,y,z+.76), (x,y,z+.85), 3.83, n=20)
        for i in range(8):
            a = pi*i/4
            tube('Cream', (x,y,z+.86), (x+3.89*cos(a),y+3.89*sin(a),z+.86), .088, n=5)
    for h, y, mat in ((97, 781, 'Bottle'), (112, 783, 'Wine'), (104, 792, 'Bottle')):
        _bottle(m, h, y, 102, mat, 'Cream' if mat == 'Bottle' else 'Ochre')
    for h in (83, 95):
        _turned(m, 'Teal', h, 803, [(102, 3.5), (113, 4.2), (113, 3.8), (103, 3.1)])


def make(m):
    _wall(m)
    _island(m)
    _bar(m)
