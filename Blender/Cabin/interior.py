"""Furnishings in cabin-local XYZ, centimetres. The open aisle is walkable."""
from math import cos, sin, sqrt, pi, tau, radians
from random import Random

# Local centre, full extents, yaw. No raised collision on the hearth or rug.
BLOCKS = [
    ((-320,182.5,118),(168,281,236),0),
    ((-336,-110,65),(96,106,130),0),
    ((-376,-258,94),(55,136,188),0),
    ((-354,-20,31),(94,66,62),0),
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
    b,t=m.box,m.tube
    # Tongue-and-groove enclosure, matching plank returns and a moulded cap.
    for y in (46,319):
        for i in range(11):
            b('Rafter',(-397+15*i,y,115),(14.9,7,230),.45)
    b('Rafter',(-401,183,115),(6,271,230))
    for y in (50,210,315):
        b('Walnut',(-241,y,115),(12,16,230),.55)
    for k in range(6):
        b('Oak',(-241,225.5+k*15,115),(8,14.9,230),.4)
    b('Walnut',(-241,130,221.5),(13,148,17),.7)
    b('Walnut',(-320,182.5,233),(173,285,6),.85)
    b('Oak',(-233,182.5,230),(4,285,3),.55)
    for z in (8,185):
        b('Walnut',(-233,265,z),(5,112,12),.5)
        b('Walnut',(-321,41,z),(158,4,12),.5)
    b('Teal',(-384,125,39),(23,52,78),4)
    b('Cream',(-384,125,80),(26,54,5),1)
    m.ball('Cream',(-358,125,30),(30,24,16))
    m.ball('Walnut',(-358,125,43),(30,24,5))
    t('Cream',(-358,125,0),(-358,125,29),15,16)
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
    b,t=m.box,m.tube
    # Door leaf pivots around +Y jamb. Carve a crescent through the central
    # board from the difference between two circular profiles.
    def pt(d,u,z):
        return d-5,.4-u,z
    def board(mat,d,u,z,w,h,depth=4):
        b(mat,pt(d,u,z),(depth,w,h),.38)
    for i in (0,1,2,5,6,7):
        board('Oak',0,9+17.6*i,106,17.4,207)
    board('Oak',0,70.6,70,35,135)
    board('Oak',0,70.6,190.5,35,38)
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
    m.mesh('Oak',vertices,faces,smooth=False)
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
    b('Graphite',(-336,-110,66),(85,94,97),5)
    for z in (20,110):
        b('Black',(-336,-110,z),(93,102,6),1.4)
        b('Brass',(-336,-110,z+3.1),(91,100,1.1),.5)
    b('Black',(-293,-110,69),(5,80,61),2.3)
    b('Brass',(-290,-110,69),(2,75,56),.9)
    b('Black',(-288,-110,69),(3,72,53),1)
    b('Wine',(-286,-110,69),(1,66,47))
    for k in range(24):
        y=rng.uniform(-137,-83)
        z=rng.uniform(48,58)
        m.ball('Crimson' if k%4 else 'Amber',(-284,y,z),(2,4,2.4),8)
    for k in range(9):
        y=-136+k*6.4
        z=rng.uniform(7,15)
        m.ball('Crimson',(-284,y,57+z*.55),(2,4.7,z),10)
        m.ball('Amber',(-283,y,53+z*.55),(1.8,2,z*.78),8)
    for y in range(-134,-84,8): t('Black',(-281,y,45),(-281,y,93),1.45,8)
    for z in (47,54,91): t('Graphite',(-280,-144,z),(-280,-76,z),1.5)
    for y in range(-131,-85,8): b('Black',(-293,y,31),(4,3.2,10),1)
    t('Brass',(-291,-70,67),(-278,-70,67),2.2)
    t('Bark',(-277,-70,65),(-277,-70,84),2.5)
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
    # Copper kettle and bent, insulated wire handle.
    m.ball('Brass',(-317,-137,124),(15,14,12),18)
    t('Black',(-317,-137,133),(-317,-137,135),9)
    m.ball('Black',(-317,-137,137),(3,3,2.8),10)
    t('Brass',(-317,-147,123),(-317,-158,137),3)
    arc=[(-317,-137+12*cos(i*pi/14),128+19*sin(i*pi/14)) for i in range(15)]
    for i,(p,q) in enumerate(zip(arc,arc[1:])):
        t('Black' if 3<=i<=10 else 'Steel',p,q,1.6,7)
    # Split birch with bark, pale end grain, growth rings and a plain steel rack.
    for x in (-386,-330):
        for y in (-50,10): b('Graphite',(x,y,32),(3,3,63),.4)
        b('Graphite',(x,-20,3),(3,63,5),.5)
    for j in range(4):
        for i in range(4-j%2):
            y=-41+i*14+7*(j%2)
            z=11+12.5*j
            x=-321+rng.random()*8
            t('Bark',(-398,y,z),(x,y,z),7.05)
            t('Oak',(x,y,z),(x+.6,y,z),6.4)
            t('Ochre',(x+.6,y,z),(x+.9,y,z),4)
            t('Honey',(x+.9,y,z),(x+1,y,z),3.7)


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
            b(mat,(x-13,y+w/2,z+h/2),(26,w-.25,h),.45)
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
    for x in (-2,90):
        b('Saddle',(x,-302,41),(90,55,13),5.5)
        b('Teal',(x,-320,68),(88,14,41),6)
    for x,mat,yaw in ((-26,'Wine',-8),(109,'Ochre',14)):
        b(mat,(x,-299,68),(38,16,38),7,yaw=yaw)
        m.ball('Brass',(x,-290,68),(1.9,1,1.9),8)
    # Wool throw hanging over the lip and a stump with a lantern.
    b('Wine',(54,-294,48),(54,53,2),.65)
    b('Wine',(54,-268,30),(54,3,37),.72)
    for x in (31,35,73,77):
        b('Ochre',(x,-294,49.05),(1.6,53,.28))
        b('Ochre',(x,-266.3,30),(1.6,.33,37))
    for x in range(29,82,3): t('Cream',(x,-267,12),(x,-267,5+x%4),.6,6)
    t('Walnut',(-96,-292,0),(-96,-292,54),25,20)
    t('Oak',(-96,-292,54),(-96,-292,58),27,20)
    _lantern(m,-96,-292,58)
    # Woven wool rug in front of the bench.
    for i,(mat,edge) in enumerate((('Wine',0),('Ochre',5),('Teal',7),('Cream',14),('Wine',16))):
        b(mat,(35,-171,.24+.06*i),(271-edge*2,139-edge*2,.4))
    def diamond(mat,x,y,w,h,z):
        m.mesh(mat,[(x-w,y,z),(x,y-h,z),(x+w,y,z),(x,y+h,z)],[(0,1,2,3)],False)
    for x in range(-55,126,60):
        for i,mat in enumerate(('Ochre','Teal','Cream','Wine','Ochre')):
            diamond(mat,x,-171,29-i*5,49-i*9,.74+i*.05)
    for i in range(15):
        for s in (-1,1):
            diamond('Ochre',-77+i*16,-171+s*59,5.4,3.3,.74)
    for x in (-104,174):
        for y in range(-236,-104,3):
            b('Cream',(x,y,.17),(10+y%4,1.4,.28))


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
    for x,y,z,mat in ((47,323,74,'Bottle'),(60,327,74,'Teal'),(118,312,74,'Wine')):
        t(mat,(x,y,z),(x,y,z+17),5.2)
        m.ball(mat,(x,y,z+17),(5.2,5.2,4),10)
        t(mat,(x,y,z+17),(x,y,z+26),2.25)
        t('Brass',(x,y,z+25),(x,y,z+28),2.65)
        t('Paper',(x,y,z+6),(x,y,z+13),5.4)
    for i in range(4): b('Teal' if i%2 else 'Wine',(127,319,22+5*i),(35,25,4.8),.6,yaw=i*3)


def make(m):
    rng=Random(1701)
    _washroom(m)
    _stove(m,rng)
    _books(m,rng)
    _bench(m)
    _winter_gear(m)
