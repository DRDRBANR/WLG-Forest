"""Hand-labelled return-bar bottles in loft plan centimetres."""
from math import cos, sin, tau, radians, hypot
from loft_details import vessel


# One marker stroke per path, coordinates in nib units, baseline at zero.
# Uppercase, lowercase, descenders and the breve of й are distinct.
_O = [(2,5),(3.4,4.6),(4,3.3),(4,1.6),(3.3,.4),(2,0),(.6,.5),(0,1.7),
      (0,3.3),(.65,4.5),(2,5)]
_MARKS = {
    'С': ([(4.6,6.1),(3.7,7),(1.6,7),(.4,5.9),(0,4.3),(0,2.4),(.5,1),
           (1.7,0),(3.8,.1),(4.7,1)],),
    'п': ([(0,0),(0,5),(4,5),(4,0)],),
    'р': ([(0,-1.8),(0,5)], [(0,4.1),(1.6,5),(3,4.9),(4,3.8),(4,1.7),(3,.4),
                              (1.5,.1),(0,.9)]),
    'а': (_O, [(4,5),(4,.6),(4.45,0)]),
    'й': ([(0,5),(0,0)],[(0,.16),(4,4.84)],[(4,5),(4,0)],
          [(.7,7.1),(1.2,6.35),(2,6.1),(3,6.4),(3.4,7.1)]),
    'т': ([(0,5),(4,5)], [(2,5),(2,0)]),
    'Г': ([(0,0),(0,7),(4.45,7)],),
    'о': (_O,),
    'л': ([(-.2,0),(.5,.4),(1,1.7),(1.45,5),(4,5),(4,0)],),
    'у': ([(0,5),(2,.4)], [(4,5),(1.6,-.9),(.9,-1.65),(0,-1.7)]),
    'б': (_O, [(0,2.7),(.1,4.9),(.72,6.3),(1.7,6.8),(3.4,6.9),(4,7.4)]),
    'к': ([(0,5),(0,0)], [(4,5),(.25,2.5)],[(.25,2.5),(1.95,2.55),(4.1,0)]),
    'с': ([(3.8,4.2),(3,4.9),(1.4,4.9),(.35,4),(0,2.4),(.4,1),(1.4,.1),
           (3.1,.1),(3.9,.9)],),
    'ь': ([(0,5),(0,0),(2.8,0),(3.8,.65),(3.8,2),(2.9,2.7),(0,2.7)],),
    'А': ([(0,0),(1.95,7),(2.95,7),(4.9,0)], [(.9,2.5),(4,2.5)]),
    'ч': ([(0,5),(0,3),(.55,2.1),(1.9,1.9),(4,2.3)], [(4,5),(4,0)]),
    'е': ([(0,2.45),(3.9,2.45),(3.8,3.9),(3,4.85),(1.4,5),(.25,4.1),
           (0,2.5),(.24,1.1),(1.4,.12),(3,.1),(4,.8)],),
    '?': ([(0,5.6),(.6,6.65),(1.75,7),(3.2,6.8),(4,5.9),(4,4.9),(3.4,4.15),
           (2.1,3.25),(1.9,2.35)], [(1.9,.45),(1.9,.05)]),
}


def _lettering(m, point, lines, width, leading):
    # All ink for a note goes into one flat triangle list. Local +x points
    # to the reader's right. Use clockwise faces in this left-handed chart.
    vertices, faces = [], []
    def stroke(points, radius):
        start = len(vertices)
        normals = []
        for (x,y),(u,v) in zip(points,points[1:]):
            length = hypot(u-x,v-y)
            normals.append(((y-v)/length,(u-x)/length))
        closed = points[0] == points[-1]
        for j,(x,y) in enumerate(points):
            a,b = normals[j-1 if j or closed else 0]
            c,d = normals[j % len(normals) if closed else min(j,len(normals)-1)]
            size = radius/max(.59,1+a*c+b*d)
            dx,dy = (a+c)*size,(b+d)*size
            if not closed:
                cap = radius*.65*(-1 if j==0 else 1 if j==len(points)-1 else 0)
                x,y = x+b*cap,y-a*cap
            vertices.extend((point(x+dx,y+dy,.048),point(x-dx,y-dy,.048)))
            if j:
                i = start+2*j
                faces.append((i-2,i,i+1,i-1))
    for row,text in enumerate(lines):
        n = len(text)
        k = min((width-1.08)/(5.95*n-.45),leading/9.6)
        mid = ((len(lines)-1)/2-row)*leading
        for j,ch in enumerate(text):
            if ch == ' ':
                continue
            x = (j-(n-1)*.5)*5.95-2.1
            base = mid-k*(2.5+.09*sin(j*4.+row))
            for path in _MARKS[ch]:
                stroke([((x+u+.045*v)*k,base+v*k) for u,v in path],.512*k)
    m.mesh('Black',vertices,faces,smooth=False)


def _note(m, h, v, z, angle, roll, radius, width, lines, leading):
    # As in wlg_sign, from the room (-v) screen-right is decreasing h.
    # Rotate both the backing and the pen strokes for the reverse view.
    c,s = cos(angle),sin(angle)
    tilt = .12
    offset = radius+.19+tilt*len(lines)*leading*.5
    def point(x,y,d=0.):
        x,y = x*cos(roll)-y*sin(roll),x*sin(roll)+y*cos(roll)
        reach = offset+d*cos(tilt)-y*sin(tilt)
        return h+c*reach+s*x, v+s*reach-c*x, z+y*cos(tilt)+d*sin(tilt)

    w = width/2
    b = len(lines)*leading*.5+.34
    corner = .74
    outline = [(-w,-b),(-w,b),(w,b),(w,-b+corner),(w-corner,-b)]
    front = [point(x,y) for x,y in outline]
    back = [point(x,y,-.066) for x,y in outline]
    faces = [(5,9,8,7,6)]+[(j,j+5,(j+1)%5+5,(j+1)%5) for j in range(5)]
    m.mesh('Cream',front+back,faces,smooth=False)
    m.mesh('Paper',front,[(0,1,2,3,4)],smooth=False)
    m.mesh('Cream',[point(x,y,.026) for x,y in
           ((w-corner,-b),(w-corner,-b+corner),(w,-b+corner))],[(0,1,2)],smooth=False)
    _lettering(m,point,lines,width,leading)

    # A strip folded onto the bottle above the card. Two sharp, offset
    # specular catches keep the tape legible against the warm paper.
    def patch(mat,x0,x1,y0,y1,d0,d1,skew=0.):
        verts = [point(x0,y0,d0),point(x0+skew,y1,d1),
                 point(x1+skew,y1,d1),point(x1,y0,d0)]
        m.mesh(mat,verts,[(0,1,2,3)],smooth=False)
    patch('Stone',-1.23,1.16,b-.68,b+.04,.031,.031,.09)
    # Bend the far edge onto the curved neck or body. Sink it slightly
    # inside the facets so even the wide ends of the strip stay attached.
    fold = []
    for j in range(9):
        x = -1.23+2.39*j/8
        y = b+1.05
        tangent = x*cos(roll)-y*sin(roll)
        reach = ((radius-.125)**2-tangent**2)**.5
        d = (reach-offset+(x*sin(roll)+y*cos(roll))*sin(tilt))/cos(tilt)
        fold.extend((point(x+.09,b+.04,.031),point(x,y,d)))
    m.mesh('Steel',fold,[(i,i+1,i+3,i+2) for i in range(0,16,2)])
    patch('Snow',-.79,-.56,b-.59,b-.01,.058,.058,.42)
    patch('Paper',-.38,-.3,b-.59,b-.01,.059,.059,.42)
    patch('Paper',.34,.88,b-.63,b-.51,.058,.058,.09)


def _reflection(m,h,v,z,r,low,high,mat):
    # Narrow tapered catchlights along the exposed edges of the glass.
    for yaw in (-34.,4.,105.):
        a = radians(yaw)
        c,s = cos(a),sin(a)
        verts = []
        for t,width in ((0.,.023),(.13,.135),(.69,.091),(1.,.017)):
            for x in (-width,width):
                verts.append((h+c*(r+.032)-s*x,v+s*(r+.032)+c*x,z+low+(high-low)*t))
        m.mesh(mat,verts,[(i,i+1,i+3,i+2) for i in (0,2,4)])


def bottles(m):
    """Three personal notes on the bar. The shelf bottles remain separate."""
    z = 102.
    # Beer bottle with a narrow neck, crown and a plain green shoulder.
    h,v = 89.,795.6
    vessel(m,h,v,z,'Bottle',[(0,2.91),(.27,3.31),(.67,3.45),(1.18,3.45),
           (1.29,3.52),(1.46,3.52),(1.56,3.42),(13.7,3.42),(13.89,3.51),
           (14.14,3.51),(14.26,3.38),(15.,3.24),(16.4,2.73),(17.9,1.88),
           (18.7,1.59),(20.,1.54),(24.5,1.44),(24.8,1.68),(25.41,1.71),
           (25.8,1.45)],24,{1:'Teal',4:'Teal',8:'Teal',17:'Leaf'})
    vessel(m,h,v,z,'Brass',[(25.37,1.73),(25.51,1.84),(25.98,1.74),
           (26.14,1.59),(26.2,1.45)],24,{3:'Wine'})
    for j in range(16):
        a = j*tau/16
        m.tube('Brass',(h+1.81*cos(a),v+1.81*sin(a),z+25.45),
               (h+1.71*cos(a),v+1.71*sin(a),z+25.97),.103,5)
    _reflection(m,h,v,z,3.42,2.,13.41,'Leaf')
    for yaw in (-92,53):
        _note(m,h,v,z+21.74,radians(yaw),-.029,1.72,9.3,('Спрайт',),4.0)

    # Pale blue fill, a darker foot and liquid line under the clear shoulder.
    h,v = 104.,787.6
    vessel(m,h,v,z,'Cobalt',[(0,3.4),(.22,3.99),(.7,4.19),(1.29,4.23),
           (1.72,4.23),(18.4,4.23),(18.59,4.23),(19.02,4.23),(20.12,4.18),
           (21.4,3.81),(22.9,2.26),(24.,1.69),(28.92,1.61),(29.3,1.92),
           (29.77,1.92),(29.99,1.61)],28,
           {2:'Twilight',3:'Glaze',4:'Glaze',5:'Snow',6:'Twilight',
            8:'Twilight',9:'Twilight',10:'Twilight',12:'Glaze'})
    vessel(m,h,v,z,'Steel',[(29.48,1.94),(29.84,2.03),(30.75,2.03),
           (31.08,1.83)],24,{1:'Cobalt'})
    _reflection(m,h,v,z,4.23,2.15,17.92,'Snow')
    for a,y,r in ((.1,4.,.23),(.25,4.8,.14),(.12,6.,.09),(1.33,5.8,.17),
                  (1.42,7.1,.11),(-1.,6.5,.20),(-1.1,7.7,.12)):
        m.ball('Snow',(h+4.21*cos(a),v+4.21*sin(a),z+y),(r,r,r),8)
    for yaw in (-87,50):
        _note(m,h,v,z+12.9,radians(yaw),.035,4.23,11.44,('Голубой','карась'),3.04)

    # Broad-shouldered ruby flask, ribbed brass stopper and a folded corner.
    h,v = 118.9,779.
    vessel(m,h,v,z,'Wine',[(0,3.54),(.27,4.04),(.78,4.28),(1.46,4.33),
           (14.2,4.33),(15.39,4.12),(16.08,3.63),(17.34,2.05),(18.02,1.66),
           (21.77,1.66),(22.,1.96),(22.71,1.96)],20,
           {1:'Bark',2:'Ochre',6:'Bark',9:'Brass',10:'Bark'})
    vessel(m,h,v,z,'Brass',[(22.34,1.98),(22.61,2.08),(23.15,2.08),(23.27,1.89),
           (23.51,2.11),(23.91,2.06),(24.16,1.79)],20,{3:'Wine',5:'Bark'})
    _reflection(m,h,v,z,4.33,2.18,13.87,'Ochre')
    for yaw in (-83,47):
        _note(m,h,v,z+9.16,radians(yaw),-.043,4.33,10.36,('А что','тут','такое?'),2.78)
