"""Neon flex bent along the contours of the supplied 900 x 900 WLG mark."""
from math import cos, sin, tau, hypot, exp

# A pair is a point. A sextuple is a cubic with two control points and an end.
# The shared outlines at the thumb and fingers are single runs of light.
HEART = [
    (450, 267), (505, 212), (576, 142, 691, 150, 762, 218),
    (834, 290, 833, 405, 762, 478), (684, 554),
    (675, 570, 649, 590, 615, 581),
    (622, 617, 594, 649, 554, 640), (561, 677, 530, 710, 494, 701),
    (504, 757, 436, 781, 407, 741), (398, 729, 396, 718, 397, 704),
    (359, 693, 330, 670, 301, 641), (137, 477),
    (66, 405, 66, 291, 137, 219), (207, 151, 321, 144, 395, 212),
]
THUMB = [
    (450,267), (487,308), (510,331, 510,362, 487,385),
    (465,405, 433,405, 411,384), (378,350), (317,409),
    (279,444, 215,432, 194,384),
]
PALM = [(317,409), (263,458, 242,570, 301,641)]
FINGERS = [
    (397,704), (401,679, 423,660, 453,666), (431,644),
    (394,605, 425,547, 478,562), (457,512, 520,470, 568,515),
    (563,468, 626,446, 660,481), (670,491), (687,508, 695,531, 684,554),
]
# The two lower arms of the pad disappear behind the clasped hand.
CROSS = [
    (514,490), (487,463), (451,499), (415,463), (380,498),
    (416,534), (380,570), (406,596),
]
SCALE = .155


def diffuser(path):
    """Linear radiance through the silicone lens, stored as an sRGB lookup."""
    from PIL import Image
    row = []
    for i in range(64):
        x = (i-31.5)/29.44
        core = exp(-8*x*x)
        rgb = (.14+.86*exp(-3*x*x), core, .025+.975*core)
        row.append(tuple(round(255*c**(1/2.2)) for c in rgb))
    texture = Image.new('RGB',(64,8))
    texture.putdata(row*8)
    texture.save(path)


def curve(path):
    pts = [path[0]]
    for seg in path[1:]:
        if len(seg) == 2:
            pts.append(seg)
            continue
        a, b = pts[-1]
        x, y, u, v, r, s = seg
        for i in range(1, 21):
            t = i / 20
            w = 1 - t
            pts.append((w**3*a+3*w*w*t*x+3*w*t*t*u+t**3*r,
                        w**3*b+3*w*w*t*y+3*w*t*t*v+t**3*s))
    return pts


def rounded(points, closed):
    """Round sharp bends so the diffuser retains its circular cross-section."""
    for i, (x, y) in enumerate(points):
        if not closed and i in (0, len(points)-1):
            yield x, y
            continue
        a, b = points[i-1]
        c, d = points[(i+1) % len(points)]
        left, right = hypot(a-x,b-y), hypot(c-x,d-y)
        if (a-x)*(c-x)+(b-y)*(d-y) < -.93*left*right:
            yield x, y
            continue
        radius = min(16., .42*left, .42*right)
        for k in range(9):
            u = (1-k/8)**2 * radius/left
            v = (k/8)**2 * radius/right
            yield x + u*(a-x) + v*(c-x), y + u*(b-y) + v*(d-y)


def make(m):
    # Looking from the living room, screen X runs towards decreasing h.
    # An open mounting channel lets the brick and the light reflected off it
    # show through the sign. The wall is at v=900 cm.
    def run(path, material='Crimson', radius=1.48, closed=False):
        pts = list(rounded(curve(path), closed))
        n = len(pts)
        centres = [(333-(x-450)*SCALE, 279-(y-465)*SCALE) for x,y in pts]
        frames = []
        for i in range(n):
            x, y = pts[i-1] if i or closed else pts[i]
            u, v = pts[(i+1)%n] if i+1<n or closed else pts[i]
            length = hypot(u-x,v-y)
            frames.append(((v-y)/length,(x-u)/length))

        def sweep(mat, depth, r, sides):
            verts, faces = [], []
            # Sample across the strip, keeping the luminous core continuous
            # through bends and independent of the distance along the path.
            uv = [(.5+.46*cos(j*tau/sides),.5) for j in range(sides)]*n
            for (h,z), (a,b) in zip(centres,frames):
                for j in range(sides):
                    angle = j*tau/sides
                    verts.append((h+r*a*cos(angle), depth-r*sin(angle), z+r*b*cos(angle)))
            for i in range(n if closed else n-1):
                for j in range(sides):
                    p, q = i*sides+j, i*sides+(j+1)%sides
                    faces.append((p, q, (q+sides)%len(verts), (p+sides)%len(verts)))
            m.mesh(mat,verts,faces,uv=uv if mat=='Crimson' else None)
            if not closed:
                for h,z in (centres[0],centres[-1]):
                    def endcap(points):
                        return [(.5+.46*hypot(x,z),.5) for x,y,z in points]
                    m.ball(mat,(h,depth,z),(r,r,r),sides,uv=endcap if mat=='Crimson' else None)

        sweep('Graphite', 895.9, radius*1.04, 6)
        sweep(material, 894., radius, 12)
        # Recessed stand-offs anchor each run to the masonry.
        gap = 30.
        for i, (h,z) in enumerate(centres):
            if i:
                gap += hypot(h-centres[i-1][0],z-centres[i-1][1])
            if gap >= 26.:
                m.tube('Graphite',(h,896.,z),(h,900.3,z),.68,8)
                gap = 0.

    run(HEART, closed=True)
    for path in (THUMB, PALM, FINGERS):
        run(path)
    run(CROSS, 'Opal', 1.15)
    for x in (596,674):
        for y in (307,385):
            ring = [(x+26*cos(i*tau/32), y+26*sin(i*tau/32)) for i in range(32)]
            run(ring, 'Opal', 1.17, closed=True)
