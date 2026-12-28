"""Build the prologue room. Requires Python 3 and numpy. Run preview.py in Blender next."""
from math import sin,cos,pi,tau,sqrt,asin
import random
from geometry import Model, HERE
import architecture, chester, kitchen, library_wall, vanity

QA=HERE.parents[1]/'Local'/'LoftQA'

def media(m):
    B,T=m.box,m.tube
    for x in (237,320,463,547):
        for y in (14,45): T('Graphite',(x,y,1),(x,y,16),2.6)
    B('Walnut',(392,27,31),(359,49,39),.9)
    B('Oak',(392,27,51),(364,54,4),.6)
    for i in range(6):
        x=392+59*i-147.5
        B('Walnut',(x,52,31),(58,2,35),.45)
        for k in range(14): B('Rafter',(x+4*k-26,53,31),(2.65,1.3,33),.23)
        B('Brass',(x,54.2,42),(14,2.4,1.4),.4)
    for x in (242,542):
        B('Graphite',(x,25,79),(28,29,52),.8)
        for z,r in ((70,10.6),(93,5.6)):
            for a,depth,scale in (('Black',40,1),('Brass',40.3,.89),('Graphite',40.7,.847)):
                T(a,(x,39,z),(x,depth,z),scale*r,24)
            m.ball('Black',(x,40,z),(r*.38,2,r*.38))
    # Thin screen with the blue-hour forest as a paper-cut standby picture.
    B('Graphite',(392,19,136),(229,6,130),1.25)
    B('Black',(392,22,136),(227,1.5,128),.3)
    B('Twilight',(392,23,136),(224,.6,126))
    T('Moon',(439,23.32,155),(439,23.45,155),21,52)
    rng=random.Random(75)
    for i in range(61):
        x=rng.uniform(282,501)
        z=rng.uniform(127,197)
        T('Moon',(x,23.31,z),(x,23.41,z),rng.uniform(.14,.55),6)
    for j,key in enumerate(('Pine','Snow','Fir','Screen')):
        y=23.54+j*.2
        heights=[rng.uniform(118-10*j,153-13*j)+10*sin(k*.6+j) for k in range(17)]
        for k in range(16):
            x=280+k*14
            m.mesh(key,[(x,y,73),(x,y,heights[k]),(x+14,y,heights[k+1]),(x+14,y,73)],[(0,1,2,3)],False)
    for i in range(29):
        x=288+i*7.35
        z=rng.uniform(100,164)-52*sin(i*pi/28)**3
        if z<103: continue
        for k in range(3):
            y=24.36+.02*i
            w=(z-78)*(.056+k*.042)
            m.mesh('Fir',[(x-w,y,z-3.1*w),(x,y,z-(z-82)*.15*k),(x+w,y,z-3.1*w)],[(0,1,2)],False)
        B('Fir',(x,24.31,(z+73)/2-4),(.74,.08,z-81))
    for x in (318,466):
        for d in (-1,1): T('Graphite',(x,20,76),(x+d*9,20+d*13,54),1.7)
    B('Graphite',(392,37,57),(123,13,8),1.3)
    B('Amber',(394,43.6,57),(3,.22,.52))
    for x in (262,523):
        for j in range(3):
            r=3+j%2
            pt=(x+j*5-5,34-j*6,53)
            top=60+4*j
            T('Cream',pt,(*pt[:2],top),r)
            m.ball('Amber',(*pt[:2],top+1.4),(.85,.85,2.2),8)

def decor(m):
    B,T=m.box,m.tube
    # The WLG neon migrated from the old kitchen onto the south gable.
    for i in range(81):
        t=tau*i/80
        p=(400+52*sin(t)**3,893,292+3*(13*cos(t)-5*cos(2*t)-2*cos(3*t)-cos(4*t)))
        if i: T('Crimson',prev,p,1.95)
        prev=p
    T('Amber',(407,892,292),(427,892,292),1.66)
    T('Amber',(417,892,282),(417,892,302),1.66)
    for d in (-1,1): m.ball('Amber',(382+d*6,892,292+d*4),(3.8,3.8,3.8))
    # Pier-mounted coat hooks with a scarf and a key dish by the receiver.
    B('Walnut',(656,469,165),(13,126,14),.7)
    for y in range(421,530,24):
        T('Brass',(662,y,164),(671,y,164),1.14)
        T('Brass',(671,y,164),(671,y,171),1.3)
    for i in range(2):
        B('Wine',(665+3*i,492+i*4,119+9*i),(4,16,92-18*i),1.6)
        for j in range(3): B('Cream',(668.4+3*i,492+i*4,81+18*i+4*j),(.7,16,1))
    # Banded hearth pad and accessories. The animated stove and basket live in C++.
    B('Tile',(82,680,.38),(159,178,.76),.35)
    for y in (593,767): B('Brass',(82,y,.81),(158,1,.22))
    B('Brass',(160,680,.81),(1,174,.22))
    for y in (567,579):
        T('Graphite',(25,y,1),(25,y,89),1.5)
        T('Brass',(25,y,87),(25,y,99),2.25)
        B('Graphite',(25,y,11),(3,10,20),.5)
    T('Graphite',(25,573,.4),(25,573,3),13)
    # One chair pulled in at the second PC. The stream seat stays clear of the pawn.
    x,y=120,452
    T('Graphite',(x,y,6),(x,y,46),4)
    for i in range(5):
        a=tau*i/5
        foot=(x+32*cos(a),y+32*sin(a),6)
        T('Steel',(x,y,14),foot,2.8)
        m.ball('Black',foot,(5,4,5))
    B('Black',(x,y,48),(54,62,12),5)
    B('Teal',(x-2,y,53),(51,56,8),3.6)
    B('Black',(x+24,y,86),(12,61,83),5.4,tilt=-8)
    B('Teal',(x+20,y,88),(10,56,76),4.6,tilt=-8)
    B('Black',(x+30,y,131),(17,41,20),7)
    for d in (-1,1):
        T('Graphite',(x+6,y+d*28,49),(x+6,y+d*31,70),2.5)
        B('Black',(x+4,y+d*31,71),(34,8,7),2)
    B('Walnut',(17,211,171),(52,54,6),.68)
    for y in (192,230):
        T('Graphite',(1,211,149),(31,y,168),1.35)
        T('Graphite',(3,211,165),(28,y,166),1.25)
    T('Graphite',(1,211,146),(1,211,168),3.1)

def preview_props(m):
    """Stand-ins for transient FWLGLoft elements only. Excluded from the UE asset."""
    T,B=m.tube,m.box
    def shell(h,a):
        r=sqrt(1-h*h)
        return 85+61*r*cos(a),685-82*r*sin(a),67+78*h
    def edge(h):
        return 0 if h>=.69 else asin(.84*sqrt(1-h*h/(.69*.69))/sqrt(1-h*h))
    vs,faces=[],[]
    for i in range(35):
        h=.69*i/21 if i<=21 else .69+.309*(i-21)/13
        for j in range(65):
            vs.append(shell(h,edge(h)+(tau-2*edge(h))*j/64))
            if i and j:
                k=len(vs)-1
                faces.append((k-66,k-1,k,k-65))
        for d in (-1,1):
            if 0<i<=21:
                u=.69*(i-1)/21
                T('Black',shell(h,d*edge(h)),shell(u,d*edge(u)),1.74)
                if i%2==0: m.ball('Brass',shell(h,d*(edge(h)+.102)),(.9,.9,.9),8)
    m.mesh('Graphite',vs,faces)
    T('Graphite',(85,685,142),(85,685,292),12,36)
    for z in (145,152,214,261): T('Black',(85,685,z-2),(85,685,z+2),14,36)
    for z in (64,15): m.ball('Graphite',(85,685,z),(61,82,6),40)
    for y in (627,743): T('Black',(85,y,13),(85,y,63),8)
    B('Black',(58,685,39),(8,118,47))
    B('Black',(58,685,92),(4,99,45))
    for i in range(15): T('Graphite',(58,650+i*5,74),(118,650+i*5,74),1.1)
    for i in range(35):
        m.ball('Black',(115-(i*17)%40,717-(i*11)%63,75+i%4),(4.8,3.8,2.8),10)
    m.ball('Crimson',(104,685,81),(5.5,3.6,2.7))
    T('Oak',(25,211,174),(25,211,180),13)
    T('Brass',(25,211,176),(25,211,177),13.3)
    m.ball('Snow',(25,211,180),(10,10,2))
    for y in (204,217):
        for i in range(3): T('Bottle',(23,y,180+i*4),(23,y,185+i*4),2.8-i*.8)
    B('Walnut',(27,211,185),(7,6,7))
    for s in (-1,1): T('Wine',(27,211,192),(27,211+s*4,188),2.9)
    B('Amber',(30.3,211,185),(1,2,3))
    m.ball('Glaze',(25,211,191),(15,15,15),36)

def main():
    m=Model()
    architecture.make(m)
    architecture.winter_city(m)
    for name,build in [('06_Media',media),('07_Library',library_wall.make),('08_Sofa',chester.make),
                       ('09_Kitchen',kitchen.make),('10_Bath',vanity.make),('11_Details',decor)]:
        m.layer=name
        build(m)
    m.write(HERE/'SM_WLG_Loft.glb')
    m.layer='12_Transient_preview'
    preview_props(m)
    m.write(QA/'Layers.glb',True)

if __name__=='__main__': main()

