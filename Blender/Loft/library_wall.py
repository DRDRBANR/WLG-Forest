"""The corner library next to the TV. Local axes run along and out of a shelf."""
from math import cos, sin, tau
from random import Random
import loft_details as details


class _Case:
    def __init__(self, m, side):
        self.m = m
        self.side = side
        self.posts = (2, 61, 146, 231, 318) if side else (2, 100, 195, 290, 385)

    def point(self, p):
        x, y, z = p
        return (1063-y, 10+x, z) if self.side else (610+x, 2+y, z)

    def size(self, d):
        return (d[1], d[0], d[2]) if self.side else d

    def box(self, mat, p, d, b=0):
        self.m.box(mat, self.point(p), self.size(d), bevel=b)

    def ball(self, mat, p, d, n=10):
        self.m.ball(mat, self.point(p), self.size(d), n=n)

    def pipe(self, mat, a, b, r, n=10):
        self.m.tube(mat, self.point(a), self.point(b), r, n=n)

    def mesh(self, mat, vs, fs, smooth=False):
        self.m.mesh(mat, [self.point(p) for p in vs], fs, smooth=smooth)


def _cabinet(c):
    w = c.posts[-1]+2
    box = c.box
    box('Graphite', (w/2, 25, 4), (w-6, 43, 8))
    box('Walnut', (w/2, 26, 26), (w-2, 49, 39))
    box('Walnut', (w/2, 29, 48), (w, 58, 4), .48)
    box('Brass', (w/2, 57.95, 47.6), (w-2, .1, .53))
    # Tall uprights frame the open brick back. Two bays have double-height
    # niches for the prints. The low run has inset-panel doors.
    for x in c.posts:
        box('Walnut', (x, 24.5, 129), (3.85, 47, 158), .25)
        box('Graphite', (x, 48.5, 129), (3.7, 2, 158), .18)
        for z in (51, 206):
            box('Brass', (x, 48.55, z), (3.93, 2.25, 2.05))
    for k, (l, r) in enumerate(zip(c.posts, c.posts[1:])):
        center = (l+r)/2
        span = r-l
        for sign in (-1, 1):
            x = center+sign*span/4
            d = span/2-.65
            box('Walnut', (x, 51.8, 26), (d, 2.8, 38.25), .31)
            for s in (-1, 1):
                box('Walnut', (x+s*(d/2-2.2), 53.6, 26), (4.4, 1, 37.9))
                box('Walnut', (x, 53.6, 26+s*16.6), (d-8.8, 1, 4.7))
            px = center+sign*5.8
            for z in (22, 30):
                c.pipe('Brass', (px, 53, z), (px, 56.3, z), .66, 8)
            c.pipe('Brass', (px, 56.25, 21), (px, 56.25, 31), .76, 8)
        for z in (90, 130, 170, 210):
            if z == 130 and k == (2 if c.side else 1):
                continue
            if z < 210:
                box('Walnut', (center, 24, z-1.6), (span-3.8, 46, 3.2), .21)
            if z in (90, 170, 210):
                box('Graphite', (center, 41, z-3.6), (span-9, 2.9, .88))
                box('Amber', (center, 41, z-4.1), (span-10, 2.1, .26))
    box('Walnut', (w/2, 26, 210.5), (w, 52, 5), .55)
    box('Graphite', (w/2, 51.94, 210.2), (w-.7, .12, 1.36))


def _books(c, x, z, count, seed):
    """Sewn bindings, page block and raised bands on the spines."""
    rng = Random(seed)
    colors = ('Wine', 'Walnut', 'Graphite', 'Ochre', 'Teal', 'Cobalt', 'Saddle')
    for i in range(count):
        color = rng.choice(colors)
        w, h = rng.uniform(2.6, 4.6), rng.uniform(19, 30)
        front = rng.uniform(39, 43)
        x += w/2
        c.box(color, (x, front-9.5, z+h/2), (w, 19, h))
        c.box('Paper', (x, front-10, z+h), (w-.6, 17.7, .12))
        ink = 'Cream' if color in ('Teal', 'Cobalt') else 'Brass'
        for off in (2., h-2.):
            c.box(ink, (x, front, z+off), (w-.13, .15, .41))
        if rng.random() < .64:
            c.box(ink, (x, front, z+h*.69), (w-.7, .16, 2.6))
        if i % 4 == 1:
            # One exposed ribbon end and a pair of gilded spine ornaments.
            c.box('Wine', (x+.4, front-1, z+h+.15), (.73, 2.46, .14))
            c.box('Wine', (x+.4, front+.18, z+h-1.75), (.73, .19, 3.78))
            for dz in (5., h*.49):
                c.ball(ink, (x, front+.09, z+dz), (.6, .13, .69), n=6)
        x += w/2 + .14


def _stack(c, x, z, n):
    for i in range(n):
        color = ('Wine', 'Teal', 'Ochre', 'Cobalt')[i%4]
        w = 29-i*1.35
        x += .8*(-1)**i
        c.box('Paper', (x, 31, z+1.6), (w-.7, 19.5, 2.65))
        for dz in (.17, 3.04):
            c.box(color, (x, 31, z+dz), (w, 20.5, .34))
        c.box(color, (x, 41.05, z+1.6), (w, .47, 2.92))
        c.box('Brass', (x+w*.37, 41.3, z+1.6), (.59, .13, 2.86))
        z += 3.22


def _archive(c, x, z, color='Teal'):
    c.box(color, (x, 28, z+8), (32, 32, 16), .32)
    c.box('Graphite', (x, 28, z+15.2), (33, 33, 2.8), .19)
    c.box('Brass', (x, 44., z+8), (9, .59, 5.3))
    c.box('Paper', (x, 44.35, z+8), (7.5, .12, 3.9))
    c.box('Graphite', (x, 44.49, z+8), (4.3, .26, .72))


def _vase(c, x, z, mat, s=1):
    profile = [(0,5.6),(.6,5.98),(1.2,5.87),(6.7,8.5),(10.1,8.95),(10.71,8.95),
               (14.1,8.2),(17.2,6),(19.8,3.25),(22,2.82),(26.2,3.27),(26.88,3.44),
               (27.13,3.25),(27.11,2.63),(26.84,2.51),(21.83,2.13),(19.31,2.76),
               (16,6.12),(10.51,8.27),(6.8,7.88),(1.33,5.28)]
    details.vessel(c, x, 30, z, mat, [(h*s,r*s) for h,r in profile],
                   bands={1:'Brass',4:'Brass',11:'Brass',12:'Brass'})


def _plant(c, x, z, mat):
    details.vessel(c, x, 29, z, mat, [(0,6.72),(.46,7.47),(1.03,7.65),(1.36,7.34),
                   (8.95,8.37),(9.25,8.97),(11.3,8.99),(11.82,8.67),(11.82,7.91),
                   (11.52,7.76),(11.03,7.64)], bands={2:'Brass',6:'Brass',9:'Walnut'})
    # Curved leaves folded over a central vein, visible from both sides.
    for i in range(15):
        phi = i*2.399
        u, v = cos(phi), sin(phi)
        spread, length = 17.2-i*.94, 15.+i*.075
        leaf, faces = [], []
        for j in range(7):
            t = j/6
            b = .15+3.09*sin(t*tau/2)
            d = 2+spread*t
            h = 11 + length*t + (i*.88-spread*.3)*t*t - 8*t**4
            for k in (-1, 0, 1):
                leaf.append((x+d*u+b*k*v, 29+d*v-b*k*u, z+h+abs(k)*b*.39))
            if j:
                for a in (j*3, j*3+1):
                    faces.append((a-3, a, a+1, a-2))
        n = len(leaf)
        leaf += [(a, b, d+.045) for a, b, d in leaf]
        faces += [tuple(v+n for v in f[::-1]) for f in faces]
        c.mesh('Leaf' if i%3 else 'Teal', leaf, faces)


def _duck(c, x, z):
    c.box('Walnut', (x, 31, z+1), (24, 13, 2), .42)
    c.ball('Brass', (x, 31, z+6.6), (11.4, 5.95, 5.66), 14)
    c.ball('Brass', (x+6, 31, z+10.3), (4.1, 4.6, 5.7))
    c.ball('Brass', (x+6.9, 31, z+14.9), (4.8, 4.6, 4.6), 12)
    c.ball('Brass', (x+12.1, 31, z+14.), (5., 2.32, 1.4))
    c.ball('Graphite', (x+8.7, 35., z+15.9), (.55, .55, .55), 7)
    c.ball('Brass', (x-2.5, 35, z+7.3), (8.5, 2.4, 3.79))
    # Inlaid lines on the carved wing and bill, with a matching eye on the reverse.
    c.ball('Graphite', (x+8.7, 27., z+15.9), (.55, .55, .55), 7)
    for side in (-1, 1):
        c.pipe('Walnut', (x+11.5,31+side*2.31,z+14),
               (x+16.35,31+side*1.1,z+13.82), .14, 6)
    for i in range(3):
        c.pipe('Walnut', (x-8+i,36.73,z+7.24-i*.68),
               (x-1+i,37.31,z+8.08-i*.74), .16, 6)
    c.box('Brass', (x,37.55,z+1), (12,.23,1.42), .1)


def _print(c, x, z, night):
    """Cut-paper forest panorama. Layers are laid front to back on the mat."""
    box = c.box
    box('Walnut', (x, 11., z+33), (55, 3.5, 66), .68)
    box('Paper', (x, 12.8, z+33), (52, .35, 63))
    box('Cobalt' if night else 'Ochre', (x, 13.1, z+33), (46, .42, 57))
    for k in (-1, 1):
        box('Brass', (x+k*26, 13, z+33), (.5, .5, 63))
        box('Brass', (x, 13, z+33+k*31.5), (52.5, .5, .5))
    sx = x-9 if night else x+8
    c.pipe('Snow' if night else 'Wine', (sx, 13.31, z+46), (sx, 13.51, z+46), 9, 32)
    if night:
        c.pipe('Cobalt', (sx-2.94, 13.52, z+48.45), (sx-2.94, 13.66, z+48.45), 8, 32)
    for j, mat in enumerate(('Cream' if night else 'Wine', 'Teal', 'Graphite')):
        y = 13.9+.3*j
        vs = []
        heights = ((30, 43, 32, 39, 26, 29, 20), (35, 31, 26, 25, 28, 27, 34),
                   (14, 11, 12, 9, 13, 14, 17))[j]
        for i, h in enumerate(reversed(heights) if night else heights):
            v = x-23+i*46/6
            vs.extend(((v, y, z+4.5), (v, y, z+h)))
        c.mesh(mat, vs, [(a, a+1, a+3, a+2) for a in range(0, 12, 2)])
    for i, (dx, ht) in enumerate(((-16, 17), (-8, 28), (1, 22), (12, 14), (18, 19))):
        px = x-dx if night else x+dx
        t = 14.75+.16*i
        for k in range(3):
            t += .037
            h = z+8+ht*k*.22
            w = (1-k*.19)*4.98
            c.mesh('Graphite', [(px-w, t, h), (px, t, h+ht*.56), (px+w, t, h)], [(0, 1, 2)])


def _radio(c, x, z):
    # A walnut radio with a backlit dial, speaker grille, and metal knobs.
    c.box('Walnut', (x, 30, z+11), (46, 22, 22), 1.66)
    c.box('Brass', (x, 40.94, z+11), (42, .65, 18))
    c.box('Graphite', (x, 41.5, z+11), (41, .67, 17))
    for i in range(13):
        px = x-19+i*1.68
        c.box('Saddle', (px, 41.95, z+11), (.82, .54, 15))
    c.box('Amber', (x+11, 41.99, z+14.8), (14, .3, 5.3))
    for i in range(12):
        c.box('Piping', (x+5+1.06*i, 42.31, z+15.6), (.24, .39, 1.4+i%3*.56))
    c.box('Wine', (x+12.65, 42.64, z+14.8), (.23, .21, 4.93))
    for row in range(6):
        c.box('Walnut', (x-8.8, 42.23, z+5+row*2.4), (21.5, .2, .36))
    for dx in (7, 15):
        c.box('Cream', (x+dx, 44.45, z+8.87), (.43, .23, 1.76))
        c.pipe('Brass', (x+dx, 41.9, z+7.6), (x+dx, 44, z+7.6), 2.7, 16)
        c.pipe('Graphite', (x+dx, 44, z+7.6), (x+dx, 44.4, z+7.6), 2.29, 16)


def make(m):
    # Each composition is intentional. Keep a little negative space so the
    # back wall is visible behind the larger objects, even in the corner.
    a, b = _Case(m, False), _Case(m, True)
    _cabinet(a)
    _cabinet(b)
    _archive(a, 25, 50)
    _books(a, 58, 50, 9, 47)
    _radio(a, 37, 90)
    _vase(a, 83, 90, 'Teal', .82)
    _books(a, 6, 130, 12, 17)
    _plant(a, 76, 130, 'Cream')
    _stack(a, 26, 170, 5)
    _vase(a, 72, 170, 'Cobalt', 1.06)
    _vase(a, 90, 170, 'Cream', .62)

    _books(a, 105, 50, 10, 3)
    _stack(a, 169, 50, 4)
    _print(a, 147, 90, False)
    _archive(a, 127, 170, 'Wine')
    _archive(a, 167, 170, 'Teal')

    _stack(a, 223, 50, 3)
    _duck(a, 222, 59.66)
    _books(a, 252, 50, 8, 34)
    _books(a, 201, 90, 14, 5)
    _vase(a, 269, 90, 'Wine', 1.15)
    _vase(a, 225, 130, 'Cream')
    _vase(a, 205.5, 130, 'Teal', .82)
    _stack(a, 262, 130, 4)
    _plant(a, 219, 170, 'Wine')
    _books(a, 243, 170, 10, 19)

    _archive(a, 318, 50, 'Cobalt')
    _archive(a, 355, 50, 'Wine')
    _plant(a, 330, 90, 'Cream')
    _books(a, 294, 130, 9, 76)
    _stack(a, 354, 130, 4)
    _stack(a, 340, 170, 6)

    for z, color in zip((50, 90, 130, 170), ('Wine', 'Cobalt', 'Teal', 'Wine')):
        _archive(b, 32, z, color)
    _books(b, 66, 50, 8, 37)
    _stack(b, 121, 50, 6)
    _vase(b, 117, 90, 'Cobalt', 1.11)
    _vase(b, 138, 90, 'Cream', .59)
    _books(b, 65, 90, 9, 22)
    _archive(b, 125, 130, 'Wine')
    _stack(b, 86, 130, 3)
    _books(b, 65, 170, 7, 9)
    _plant(b, 120, 170, 'Cream')

    _archive(b, 170, 50)
    _archive(b, 209, 50, 'Cobalt')
    _print(b, 188, 90, True)
    _stack(b, 171, 170, 4)
    _books(b, 196, 170, 7, 24)

    _plant(b, 259, 50, 'Wine')
    _books(b, 281, 50, 8, 65)
    _books(b, 237, 90, 10, 13)
    _stack(b, 295, 90, 6)
    _vase(b, 254, 130, 'Teal', 1.15)
    _vase(b, 272, 130, 'Ochre', .65)
    _vase(b, 296, 130, 'Cream', .91)
    _stack(b, 258, 170, 3)
    _archive(b, 293, 170, 'Teal')

