"""Furnishings in cabin-local XYZ, centimetres. The open aisle is walkable."""
from math import cos, sin, sqrt, pi, tau, radians
from random import Random

# Local centre, full extents, yaw. No raised collision on the hearth or rug.
BLOCKS = [
    ((-320,182.5,118),(168,281,236),0),
    ((-336,-110,65),(96,106,130),0),
    ((-376,-258,94),(55,136,188),0),
    ((44,-302,47),(206,73,94),0),
    ((-96,-292,29),(55,55,58),0),
    ((345,272,95),(109,125,190),0),
    ((94,316,37),(136,48,74),0),
]
LIGHTS = [
    ((-203,61,195),9,310), ((-263,-110,58),9,268),
    ((-95,-292,92),5,235), ((91,310,100),4,195), ((-323,119,164),3,175),
]


def _lantern(m,x,y,z,s=1):
    t=m.tube
    for mat,r,a,b in [('Graphite',10,0,3),('Brass',8,3,7),('Amber',6.9,7,23),
                      ('Graphite',9,23,26),('Brass',7,26,28),('Graphite',4,28,30)]:
        t(mat,(x,y,z+a*s),(x,y,z+b*s),r*s,16)
    for i in range(6):
        a=i*pi/3
        h=x+7.5*s*cos(a)
        v=y+7.5*s*sin(a)
        t('Graphite',(h,v,z+6*s),(h,v,z+25*s),.62*s,6)
    arc=[(x,y+8*s*cos(i*pi/10),z+(26+11*sin(i*pi/10))*s) for i in range(11)]
    for a,b in zip(arc,arc[1:]): t('Graphite',a,b,.6*s,6)


def _washroom(m):
    import cabin_decor as decor
    b,t=m.box,m.tube
    # Tongue-and-groove enclosure, matching plank returns and a moulded cap.
    for y in (46,319):
        for i in range(11):
            b('Rafter',(-397+15*i,y,115),(14.9,7,230),.45)
    b('Rafter',(-401,183,115),(6,271,230))
    for y in (50,210,315):
        decor.jamb(m,y)
    advance_grain(m,3)
    for k in range(6):
        b('Oak',(-241,225.5+k*15,115),(8,14.9,230),.4)
    b('Walnut',(-241,130,221.5),(13,148,17),.7)
    b('Walnut',(-320,182.5,233),(173,285,6),.85)
    b('Oak',(-233,182.5,230),(4,285,3),.55)
    for z in (8,185):
        b('Walnut',(-233,265,z),(5,112,12),.5)
        b('Walnut',(-321,41,z),(158,4,12),.5)
    decor.washstand(m)
    # Door stops sit behind the leaf. The hinge pin belongs to the leaf,
    # mounting plates to the stationary right jamb.
    b('Walnut',(-238,61,106),(6,11,212),.4)
    b('Walnut',(-238,130,210),(6,147,8),.4)
    for z in (27,183):
        b('Graphite',(-232,210,z),(6,14,9),.35)
        for h in (-2.4,2.4):
            m.ball('Brass',(-228.9,213,z+h),(.76,.76,.76),8)
    # Sconce, towel pegs and small striped woollen towels.
    t('Graphite',(-238,54,225),(-218,54,225),1.4)
    t('Graphite',(-218,54,225),(-218,54,218),1.2)
    _lantern(m,-218,54,186,.88)
    for i,y in enumerate((239,272,298)):
        t('Brass',(-232,y,185),(-221,y,185),1.3)
        m.ball('Brass',(-221,y,185),(2,2,2),8)
        if i<2:
            mat=('Teal','Wine')[i]
            for j in range(6):
                b(mat,(-226+cos(j*pi),y+(j-2.5)*3.3,145+i*7),(4,4,82-14*i),1.2)
                for z in (112,117):
                    b('Cream',(-223.9+cos(j*pi),y+(j-2.5)*3.3,z+14*i),(.6,3.7,1.45))


# The origin is at the floor on the shared pin axis. In the closed pose
# the unrotated planks extend towards local -Y. Positive UE yaw opens out.
DOOR_HINGE=(-228.,201.6,0.)
DOOR_YAW=66.
DOOR_BLOCK=((-3.,-70.2,106.),(9.,141.,207.))


def door(m):
    import cabin_decor as decor
    b,t=m.box,m.tube
    # Door leaf pivots around +Y jamb. Carve a crescent through the central
    # board from the difference between two circular profiles.
    def pt(d,u,z):
        return d-5,.4-u,z
    def board(mat,d,u,z,w,h,depth=4):
        if mat=='DoorPlank':
            decor.door_panel(m,pt(d,u,z),u,(depth,w,h))
        else:
            b(mat,pt(d,u,z),(depth,w,h),.38)
    for i in (0,1,2,5,6,7):
        board('DoorPlank',0,9+17.6*i,106,17.4,207)
    board('DoorPlank',0,70.6,70,35,135)
    board('DoorPlank',0,70.6,190.5,35,38)
    # The cutout is a void through a single solid board. Each horizontal
    # contour contributes two rails and a continuous inner edge reveal.
    vertices,faces=[],[]
    for lo,hi in ((137.5,138.5),(138.5,170.5),(170.5,171.5)):
        count=32 if hi-lo>2 else 1
        for j in range(count):
            z0=lo+(hi-lo)*j/count
            z1=lo+(hi-lo)*(j+1)/count
            def sections(z):
                q=abs(154.5-z)
                w=sqrt(max(0,16**2-q*q))
                inner=8-sqrt(max(0,16**2+8**2-q*q))
                return [(53.1,70.6-w),(70.6+inner,88.1)] if count>1 else [(53.1,88.1)]
            for idx,((a,c0),(b0,d)) in enumerate(zip(sections(z0),sections(z1))):
                k=len(vertices)
                for off in (-2,2):
                    vertices.extend((pt(off,a,z0),pt(off,c0,z0),pt(off,d,z1),pt(off,b0,z1)))
                faces.extend([(k,k+1,k+2,k+3),(k+4,k+7,k+6,k+5)])
                if count>1:
                    faces.append((k+1,k+5,k+6,k+2) if idx==0 else (k,k+3,k+7,k+4))
    m.mesh('DoorPlank',vertices,faces,smooth=False,uv=decor.door_uv(vertices,70.6))
    for z in (27,183):
        board('Walnut',2.9,70.6,z,140.5,11,3.8)
        board('Graphite',5.3,25,z,51,6,1.3)
        t('Black',pt(5,.4,z-6),pt(5,.4,z+6),2.3)
        for u in (6,21,42,110,132):
            m.ball('Brass',pt(6,u,z),(1.2,1.2,1.2),8)
    board('Graphite',2.9,131,102,7,17,1.8)
    t('Brass',pt(3,131,104),pt(10,131,104),1.4)
    t('Brass',pt(10,131,104),pt(10,114,104),1.35)
    for z in (27,183):
        for h in (-6.2,-2.1,2.1,6.2):
            t('Brass',(0,0,z+h-.5),(0,0,z+h+.5),2.45,16)
    # Backplate and the spindle on the inner side.
    board('Graphite',-2.8,131,102,7,17,1.8)
    t('Brass',pt(-3,131,104),pt(-9,131,104),1.4)
    t('Brass',pt(-9,131,104),pt(-9,114,104),1.35)
    for z in (96,108):
        for d in (-4,4):
            m.ball('Brass',pt(d,131,z),(.64,.64,.64),8)


def _stove(m,rng):
    b,t=m.box,m.tube
    b('Tile',(-326,-110,.58),(143,130,1.16),.5)
    for x in (-370,-302):
        for y in (-149,-71):
            t('Black',(x,y,1),(x,y,22),6)
            t('Brass',(x,y,2),(x,y,4),6.3)
    import cabin_stove
    cabin_stove.firebox(m)
    # Retain the former stove's 24 pairs and 9 heights for the bookshelf seed.
    for _ in range(57): rng.random()
    # Blackened flue rises through the roof. Snow ring and cone rain cap.
    t('Graphite',(-336,-110,112),(-336,-110,465),13,24)
    for z in (117,171,279,364,428,464):
        t('Black',(-336,-110,z-2),(-336,-110,z+2),15.7,24)
    for i in range(4):
        x,y=-336+13*cos(i*pi/2),-110+13*sin(i*pi/2)
        t('Graphite',(x,y,464),(x,y,479),1.45)
    for mat,z,r in (('Black',476,23),('Snow',478,22)):
        points=[(-336+r*cos(i*tau/20),-110+r*sin(i*tau/20),z) for i in range(20)]
        m.mesh(mat,points+[(-336,-110,z+10)],[(i,(i+1)%20,20) for i in range(20)]+[tuple(range(19,-1,-1))],False)
    import cabin_decor as decor
    decor.kettle(m)


def _books(m,rng):
    b,t=m.box,m.tube
    b('Bark',(-402,-258,94),(5,134,188))
    for y in (-324,-192):
        b('Walnut',(-378,y,92),(47,5,184),.6)
    for z in (8,52,95,137,182):
        b('Walnut',(-376,-258,z),(52,137,5),.8)
        b('Oak',(-350,-258,z),(2,136,3),.6)
    b('Oak',(-376,-258,187),(55,136,3),.45)
    for z,count in ((10.5,15),(54.5,10),(97.5,14),(139.5,8)):
        y=-319
        for i in range(count):
            w=rng.uniform(4.5,8)
            h=rng.uniform(23,36)
            mat=rng.choice(('Teal','Wine','Cobalt','Bark','Ochre','Bottle'))
            x=-358-rng.random()*4
            # Recessed paper block, rounded spine and two projecting covers.
            b('Paper',(x-13.4,y+w/2,z+h/2),(24.4,w-1.32,h-1.2),.27)
            b(mat,(x-1.22,y+w/2,z+h/2),(2.44,w-.25,h),.93)
            for d in (-1,1):
                b(mat,(x-13,y+w/2+d*(w*.5-.42),z+h/2),(26,.57,h),.15)
            for dz in (3,h-4,h-6): b('Brass',(x,y+w/2,z+dz),(.35,w-.35,.74))
            y+=w
    for z in (57,62,67,72): b('Paper',(-375,-221,z),(28,33,4.5),.5)
    # Tick-marked wooden clock.
    for mat,x,r in [('Walnut',-365,19),('Brass',-362,16.3),('Cream',-361,15)]:
        t(mat,(-382,-224,160),(x,-224,160),r,32)
    for i in range(12):
        y=-224+12*cos(i*pi/6)
        z=160+12*sin(i*pi/6)
        t('Bark',(-361,y,z),(-360,y,z),.87,8)
    m.ball('Brass',(-359.9,-224,160),(1.2,1.3,1.3),10)
    for y,z in ((-232,165),(-220,169)):
        t('Black',(-359.9,-224,160),(-359.9,y,z),.68,6)


def _bench(m):
    b,t=m.box,m.tube
    for x in (-50,138):
        for y in (-330,-277):
            b('Walnut',(x,y,29),(9,9,58),.8)
        b('Oak',(x,-302,61),(12,71,7),1)
    b('Walnut',(44,-303,29),(200,63,16),2)
    b('Rafter',(44,-334,60),(203,9,68),1.5)
    b('Oak',(44,-334,91),(206,13,6),1.4)
    import cabin_decor as decor
    decor.upholstery(m)
    t('Walnut',(-96,-292,0),(-96,-292,54),25,20)
    t('Oak',(-96,-292,54),(-96,-292,58),27,20)
    _lantern(m,-96,-292,58)
    decor.rug(m)


def _winter_gear(m):
    b,t=m.box,m.tube
    # Cedar trunk with metal bands and two bent ski tips.
    b('Rafter',(333,272,25),(79,117,49),2)
    b('Oak',(333,272,52),(83,121,7),1)
    for y in (232,312):
        b('Graphite',(293,y,25),(3,5,49))
        b('Graphite',(333,y,56),(82,5,1.5))
        for z in (5,45):m.ball('Brass',(291,y,z),(1.3,1.3,1.3),8)
    b('Brass',(290,272,45),(4,12,16),1)
    for y in (235,261):
        b('Oak',(386,y,83),(4,15,164),1,yaw=0,tilt=-5)
        b('Wine',(383.7,y,83),(.7,6,164),.2,tilt=-5)
        for i in range(5): b('Oak',(393-i*i*.54,y,165+i*4),(4.5,15-i,5.7),.8,tilt=i*12)
        for z in (69,94): b('Graphite',(382,y,z),(9,17,8),1)
    for y in (289,306):
        t('Steel',(379,y,1),(395,y,151),1.2)
        t('Saddle',(393,y,134),(395,y,151),2.4)
    # Traces of a late-night visitor, under the second window.
    for x in (36,152):
        for y in (300,332): b('Walnut',(x,y,34),(7,7,68),.7)
    b('Oak',(94,316,71),(136,48,6),.7)
    b('Rafter',(94,316,17),(132,38,5),.5)
    _lantern(m,91,310,74,.76)
    import cabin_decor as decor
    for x,y,mat,scale in ((47,323,'Bottle',1.),(60,327,'Teal',.86),(118,312,'Wine',1.06)):
        decor.bottle(m,x,y,74,mat,scale)
    for i in range(4): b('Teal' if i%2 else 'Wine',(127,319,22+5*i),(35,25,4.8),.6,yaw=i*3)


def advance_grain(m,count):
    # Model.mesh draws two offsets and a flip per atlas surface. Keep
    # the grain on the remaining furniture exactly where it was.
    for _ in range(count):
        m.rng.random()
        m.rng.random()
        m.rng.randrange(2)


def make(m):
    rng=Random(1701)
    _washroom(m)
    _stove(m,rng)
    # Keep the existing bookshelf layout after removing the 14 birch logs.
    advance_grain(m,14*2)
    for _ in range(14): rng.random()
    _books(m,rng)
    _bench(m)
    _winter_gear(m)
