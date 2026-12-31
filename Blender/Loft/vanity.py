"""Fixtures for the L-shaped bathroom. Wall, door and roof belong to the shell."""

from math import cos, sin, tau
import loft_details as details


def _bowl(m, h, v, profile, mat, power=.74, n=32, bottom=True, inside=True):
    """Superellipse sections make soft rectangular sanitary porcelain."""
    def curve(t):
        return (abs(t) ** power) * (-1 if t < 0 else 1)

    rim = [(curve(cos(tau * i / n)), curve(sin(tau * i / n))) for i in range(n)]
    verts = [(h + a * x, v + b * y, z) for z, a, b in profile for x, y in rim]
    top = len(verts) - n
    faces = [(j + i, j + (i + 1) % n, j + (i + 1) % n + n, j + i + n)
             for j in range(0, top, n) for i in range(n)]
    if bottom:
        b = len(verts)
        verts.extend(verts[:n])
        faces.extend((b, b + i + 1, b + i) for i in range(1, n - 1))
    if inside:
        c = len(verts)
        verts.extend(verts[top:top + n])
        faces.extend((c, c + i, c + i + 1) for i in range(1, n - 1))
    m.mesh(mat, verts, faces, smooth=True)


def _tiles(m):
    # Subtle stone grout. The short lower left return avoids the entrance.
    for x, y, w, d, cols, rows in ((745, 635, 320, 265, 8, 7),
                                   (625, 764, 120, 136, 3, 4)):
        m.box('Steel', (x + w / 2, y + d / 2, .63), (w, d, 1.24))
        for i in range(cols):
            for j in range(rows):
                center = (x + (i + .5) * w / cols, y + (j + .5) * d / rows, 1.51)
                m.box('Tile' if (i + j) % 2 else 'Graphite', center, (w / cols - .56, d / rows - .56, .8))
    for i in range(5):
        for j in range(16):
            x = 756 + j * 20 + (i % 2) * 10
            width = 19.3
            if x > 1055:
                x, width = 1060, 9.3
            m.box('Teal', (x, 898, 9 + 14 * i), (width, 3.8, 13.45), .28)
    m.box('Walnut', (905, 896.5, 74), (319, 5, 4), .5)
    m.box('Teal', (903, 740, 2.45), (136, 80, 1.1), .42)
    for y in (706, 710, 770, 774):
        m.box('Cream', (903, y, 3.05), (136, 1.8, .16))
    for x in (834, 972):
        for i in range(27):
            m.box('Cream', (x, 701 + i * 3, 2.6), (7, 1.3, .7))


def _bath(m):
    tube, box = m.tube, m.box
    h, v = 906, 845
    for x in (847, 965):
        for y in (820, 870):
            tube('Brass', (x, y, 2), (x, y, 18), 4.5)
            m.ball('Brass', (x, y, 6), (5.7, 5.7, 4.1), n=10)
    _bowl(m, h, v, [(13, 61, 25), (14, 67, 27), (18, 74, 30),
                    (27, 79, 34), (57, 91, 40), (62, 92, 40)], 'Teal', inside=False)
    _bowl(m, h, v, [(59, 91, 40), (60, 94, 42), (63, 94, 42),
                    (65, 92, 41), (65, 87, 36), (63, 85, 35),
                    (29, 72, 26), (24, 68, 24), (21, 64, 21), (21, 57, 19)],
          'Cream', bottom=False)
    tube('Steel', (956, 845, 21), (956, 845, 21.8), 4)
    tube('Black', (956, 845, 21.8), (956, 845, 22.1), 2.3)
    # Plank bath caddy with candle and amber soap.
    box('Walnut', (855, 845, 66.3), (30, 86, 2.6), 1)
    for y in (820, 870):
        box('Honey', (855, y, 68), (30, 1, .9))
    details.vessel(m, 856, 856, 67.6, 'Cream', [(0,4.14),(.32,4.54),(8.44,4.5),
                   (9.13,4.21),(9.3,3.98),(9.16,3.62),(8.35,3.11),(8.03,2.47)],
                   bands={6:'Honey'})
    tube('Graphite', (856,856,75.61), (856,856,77.7), .16, 6)
    details.vessel(m, 856, 856, 77.32, 'Amber', [(0,.18),(.77,.85),(1.66,.91),
                   (3.4,.39),(4.03,.08)], 8)
    box('Stone', (855, 834, 68.6), (14, 11, 2), .75)
    box('Ochre', (855, 834, 71), (10, 7, 3), 1.3)
    # Wall mixer and brass shower riser.
    for x in (967, 983):
        tube('Brass', (x, 899, 91), (x, 887, 91), 3)
        tube('Brass', (x, 898, 91), (x, 895, 91), 5)
    tube('Brass', (961, 887, 91), (989, 887, 91), 3.4)
    tube('Brass', (975, 887, 91), (975, 868, 91), 1.9)
    tube('Brass', (975, 868, 91), (975, 868, 86), 2)
    tube('Brass', (975, 887, 91), (975, 887, 214), 1.38)
    tube('Brass', (975, 887, 213), (975, 847, 213), 1.38)
    tube('Brass', (975, 847, 213), (975, 847, 208), 1.38)
    tube('Brass', (975, 847, 208), (975, 847, 205), 10, n=20)
    tube('Steel', (975, 847, 205), (975, 847, 204), 9, n=20)
    for x in (859, 955):
        tube('Graphite', (x, 899, 188), (x, 889, 188), 5)
        m.ball('Amber', (x, 888, 188), (7, 7, 7), n=12)


def _sink(m):
    box, tube = m.box, m.tube
    box('Walnut', (1037, 719, 45), (53, 117, 65), .8)
    for y in (691, 747):
        box('Honey', (1010, y, 45), (3, 54, 60), .6)
        for x in (1017, 1057):
            box('Graphite', (x, 719 + 1.8 * (y - 719), 8), (5, 5, 13))
        tube('Brass', (1006, y - 10, 69), (1006, y + 10, 69), 1)
        for dy in (-8, 8):
            tube('Brass', (1006, y + dy, 69), (1010, y + dy, 69), .91)
    box('Stone', (1035, 719, 80), (59, 122, 5), .7)
    _bowl(m, 1031, 719, [(82.5, 16, 22), (85, 18, 25), (93, 20, 28),
                         (95, 20, 28), (95, 18, 26), (94, 17, 25),
                         (86, 14, 20), (85, 12, 17)], 'Cream', .91, 24)
    tube('Graphite', (1031, 719, 85), (1031, 719, 85.7), 2.6)
    tube('Brass', (1056, 719, 82), (1056, 719, 109), 2)
    tube('Brass', (1056, 719, 107), (1039, 719, 107), 1.65)
    tube('Brass', (1039, 719, 107), (1039, 719, 103), 1.65)
    details.pumps(m)
    for i, mat in enumerate(('Cream', 'Teal', 'Cream')):
        z = 84.6 + 4.2*i
        box(mat, (1030, 762, z), (35, 21, 4.2), 1.44)
        box('Honey', (1012.47, 762, z), (.16, 18.21, .22))
        for y in (754.9,756.26):
            box('Wine' if i!=1 else 'Cream', (1030,y,z+2.09), (32.21,.66,.08))
    tube('Walnut', (1064, 719, 148), (1058, 719, 148), 38, n=40)
    tube('Brass', (1058, 719, 148), (1057, 719, 148), 36, n=40)
    tube('Glaze', (1057, 719, 148), (1056, 719, 148), 34, n=40)
    box('Graphite', (1057, 719, 195), (15, 58, 5), 1)
    tube('Amber', (1049, 692, 193), (1049, 746, 193), 2.4)


def _wc(m):
    box, tube = m.box, m.tube
    box('Cream', (640, 832, 54), (21, 43, 62), 3)
    box('Cream', (640, 832, 86.5), (23, 45, 4), 1.7)
    tube('Steel', (640, 832, 88.5), (640, 832, 89), 3.25)
    _bowl(m, 670, 832, [(2, 19, 13), (6, 18, 12), (18, 15, 11),
                        (22, 16, 12), (31, 24, 17), (37, 26, 19),
                        (41, 26, 19), (42, 24, 17), (41, 21, 14),
                        (27, 12, 8), (25, 7, 6)], 'Cream', .9, 24)
    tube('Teal', (670, 832, 25), (670, 832, 25.6), 5.7)
    _bowl(m, 672, 832, [(43, 25, 18), (45, 25, 18), (46, 24, 17),
                        (46, 20, 13), (44, 19, 12), (42.5, 20, 13)],
          'Walnut', .9, 24, bottom=False, inside=False)
    for y in (821, 843):
        box('Steel', (650, y, 43), (7, 4, 4), .6)
    tube('Brass', (674, 892, 68), (674, 899, 68), 2.5)
    tube('Brass', (674, 892, 68), (693, 892, 68), 1.5)
    tube('Cream', (678, 892, 68), (690, 892, 68), 6.5)
    box('Cream', (684, 886, 61), (12, .5, 15))


def make(m):
    _tiles(m)
    _bath(m)
    _sink(m)
    _wc(m)
    # Folded bath towels and extra linens on the entrance wall.
    for x in (798, 925):
        m.tube('Brass', (x, 636, 143), (x, 646, 143), 1.65)
    m.tube('Brass', (798, 646, 143), (925, 646, 143), 1.6)
    for x, mat, z in ((831, 'Cream', 60), (892, 'Wine', 77)):
        m.tube(mat, (x - 24, 646, 143), (x + 24, 646, 143), 2.75)
        m.box(mat, (x, 648, (143 + z) / 2), (48, 2.4, 143 - z), 1)
        for dz in (6, 9):
            m.box('Teal' if mat == 'Cream' else 'Cream', (x, 649.25, z + dz), (47, .3, 1.6))
    for z in (100, 147):
        m.box('Walnut', (772, 882, z), (66, 32, 4), .7)
        for i, mat in enumerate(('Teal', 'Cream', 'Wine')):
            x = 752 + 20 * i
            m.tube(mat, (x, 865, z + 11), (x, 895, z + 11), 9, n=16)
            # Spiral hems on the ends of the six hand-rolled towels.
            def hem(j):
                a, r = j*tau/16, 1.85+j*.19
                return x+r*cos(a), 864.89, z+11+r*sin(a)
            for k in range(36):
                m.tube('Saddle' if mat == 'Cream' else 'Paper', hem(k), hem(k+1), .16, n=5)
            m.tube('Walnut', (x, 864.8, z + 11), (x, 865.1, z + 11), 1.8)
