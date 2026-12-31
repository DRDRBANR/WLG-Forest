"""Build the prologue room. Requires Python 3, numpy and Pillow. Run preview.py in Blender next."""
from math import sin,cos,pi,tau,sqrt,asin
from geometry import Model, HERE
import architecture, chester, kitchen, library_wall, vanity, wlg_sign
import loft_details as details

QA=HERE.parents[1]/'Local'/'LoftQA'

def television(m):
    """Centimetres in loft plan space. The front is +v, the console top z=53."""
    B,T=m.box,m.tube
    # Tapered rear housing, an inset connector well and top ventilation slots.
    B('Graphite',(392,21.5,134.5),(224,7,130),1.25)
    B('Black',(392,16.3,124),(170,5.2,89),2.1)
    B('Graphite',(392,13.4,121),(132,2.4,77),.84)
    B('Black',(466,13.6,108),(13,1.3,19),.5)
    for z in (102,106,110,114):
        B('Steel',(466,12.88,z),(4,.32,1.85),.12)
        B('Black',(466,12.68,z),(3.4,.15,1.25))
    for i in range(32):
        B('Black',(330+4*i,21.4,199.52),(2.65,2.05,.14),.045)
    # Dark, glossy cover glass behind the lip. FWLGTelevision places a
    # 216 x 121.5 cm image at (392,26.1,135), 3 mm in front of this glass.
    B('Screen',(392,25.25,135),(217.6,1.1,123),.26)
    for side in (-1,1):
        B('Black',(392+side*109.75,25.72,135),(3.2,1.96,122.4),.35)
        B('Steel',(392+side*111.46,25.38,135),(.24,1.11,122.3),.08)
        B('Graphite',(392+side*108.23,26.52,135),(.56,.58,121.62),.1)
    B('Black',(392,25.76,197.44),(222.66,1.88,3.32),.34)
    B('Graphite',(392,25.84,72.18),(222.66,2.2,4.24),.32)
    B('Black',(392,26.93,71.5),(216,.4,1.7),.12)
    B('Steel',(392,27.2,71.5),(6.2,.27,.54),.08)
    B('Screen',(491,27.21,71.5),(4.4,.49,1.06),.17)
    T('Amber',(491,27.42,71.5),(491,27.52,71.5),.23,10)
    # Split metal stands sit on four rubber feet, clear of the soundbar.
    for side in (-1,1):
        h=392+side*76
        B('Black',(h,20,71),(10,6,6),.85)
        for depth,v in ((-1,8),(1,44)):
            end=(h+side*(8+3*depth),v,55.12)
            T('Graphite',(h,20,70),end,1.86,10)
            B('Black',(end[0],v,53.42),(10,6,.84),.21)
            B('Steel',(end[0],v,54.28),(9.7,5.8,1.05),.29)
    B('Graphite',(392,37,57),(123,13,8),1.3)
    B('Black',(392,43.46,57),(119,.52,5.3),.18)
    B('Amber',(394,43.79,57),(2.35,.2,.39))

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
    television(m)

def scarf(m):
    """A single folded strip, gathered across the brass hook at v=493."""
    # Each row follows the cloth from one hem over the hook to the other.
    # The outer edge fans out gradually on both drops.
    rows = []
    def drop(side, length):
        for h in (0, 5, 11, 18, 26, 34, 42, 48, length-17, length-14,
                  length-12.4, length-9, length-6, length-4.5, length-2, length):
            flare = 1.-(1.-min(h/33.,1.))**2
            x = 666.7 + flare*(1.75*side + .92*sin(h*.112+side))
            y = 493 + side*(4.5+flare*(4.7+1.23*sin(.064*h+side)))
            rows.append((x,y,164.-h,side,0.,3.75+4.1*flare,h,length-h))
    drop(-1.,86.)
    rows.reverse()
    bend = len(rows)
    for i in range(1,12):
        a = pi*i/12
        rows.append((666.7,493.-4.5*cos(a),164.+4.5*sin(a),-cos(a),sin(a),3.75,0.,99.))
    drop(1.,67.)

    n = 20
    def point(row,j,front):
        x,y,z,dy,dz,w,h,_ = row
        u = 2.*j/n-1.
        fold = .57*sin(2.5*pi*u+h*.035)+.36*cos(1.7*pi*u-h*.08)
        edge = .31*(1.-u*u)
        return (x + .027*h*u + fold + front*(.42+edge),
                y+dy*w*u, z+dz*w*u+.026*h*u)

    shell, faces = [], []
    width = 2*(n+1)
    for i,row in enumerate(rows):
        shell.extend(point(row,j,1) for j in range(n+1))
        shell.extend(point(row,j,-1) for j in range(n,-1,-1))
        if i:
            for j in range(width):
                a = (i-1)*width+j
                b = (i-1)*width+(j+1)%width
                faces.append((a,a+width,b+width,b))
    faces.extend((list(range(width)), list(reversed(range(len(shell)-width,len(shell))))))
    m.mesh('Wine',shell,faces)

    # Raised stocking stitch on the visible fold. The knitted chevrons follow
    # the exact cloth vertices even as the tails twist and spread.
    for side in (-1,1):
        tail = rows[:bend][::-1] if side<0 else rows[-bend:]
        def thread(i,j,t,rise):
            a,b = (point(row,j,1) for row in tail[i:i+2])
            x,y,z = (u+(v-u)*t for u,v in zip(a,b))
            return x+rise,y,z
        def stripe(i):
            verts = [thread(i,j,t,.09) for t in (0.,1.) for j in range(n+1)]
            bands = [(j,j+n+1,j+n+2,j+1) for j in range(n)]
            m.mesh('Cream',verts,bands if side==1 else [f[::-1] for f in bands])
        stripe(9)
        stripe(12)
        for i in range(2,len(tail)-1):
            count = max(1,round((tail[i][7]-tail[i+1][7])/2.3))
            if i in (9,12):
                continue
            points, stitches = [], []
            for k in range(count):
                for j in range(1,n,2):
                    base = len(points)
                    for dj in (-1,0,1):
                        t = (k+(.49 if dj else .96))/count
                        points.extend((thread(i,j+dj,t-.37/count,.018),
                                       thread(i,j+dj,t,.24 if not dj else .1)))
                    for offset in (0,2):
                        a=base+offset
                        f=(a,a+1,a+3,a+2)
                        stitches.append(f if side==1 else f[::-1])
            m.mesh('Cream' if i in (10,11) else 'Wine',points,stitches)
        for j in range(1,n,2):
            x,y,z = point(tail[-1],j,0.)
            m.ball('Wine',(x,y,z-.34),(.57,.61,.8),n=6)
            for twist in (-1,1):
                m.tube('Cream' if j in (3,17) else 'Wine',
                       (x,y+.2*twist,z-.6),
                       (x+.6*cos(j)+twist*.42,y+.7*sin(j)+.48*twist,z-6.1+sin(j*3+side)),
                       .27,n=5)

def office_chair(m,x,y):
    """Upholstered workstation chair within the 65 x 68 cm collision box."""
    def pad(mat,profile,cy=0,steps=24):
        # Section data: height, fore-aft centre, half-depth and half-width.
        # Rounded rectangle sections allow the lumbar and shoulder contours
        # to be shaped separately from the outer moulded shell.
        def curve(a):
            return (1 if a>=0 else -1)*abs(a)**.58
        loop = [(curve(cos(tau*i/steps)),curve(sin(tau*i/steps))) for i in range(steps)]
        verts,faces=[],[]
        for z,dx,depth,width in profile:
            start=len(verts)
            verts.extend((x+dx+u*depth,y+cy+v*width,z) for u,v in loop)
            if start:
                for i in range(steps):
                    a,b=start+i,start+(i+1)%steps
                    faces.append((a-steps,b-steps,b,a))
        faces.extend((list(reversed(range(steps))),list(range(start,start+steps))))
        m.mesh(mat,verts,faces)

    # Five sloped feet with split rubber casters and inset metal hubs.
    for i in range(5):
        a=tau*i/5
        u,v=cos(a),sin(a)
        def at(r,d,z):
            return x+u*r-v*d,y+v*r+u*d,z
        m.tube('Graphite',at(0,0,15),at(27,0,9),2.6,12)
        m.tube('Steel',at(5,0,17),at(26,0,12.3),.58,8)
        m.tube('Graphite',at(27,0,4),at(27,0,10),2.3,12)
        for d in (-1,1):
            m.tube('Black',at(27,d,4.2),at(27,d*3.1,4.2),4.2,16)
            m.tube('Steel',at(27,d*3.08,4.2),at(27,d*3.45,4.2),1.72,12)
    for mat,lo,hi,r in [('Black',10,24,5.1),('Steel',23,39,3.55),
                       ('Graphite',38,45,7.),('Steel',19,20,5.25)]:
        m.tube(mat,(x,y,lo),(x,y,hi),r,20)
    m.tube('Steel',(x,y,41),(x-7,y+24,39),.72)
    m.ball('Black',(x-7,y+24,39),(3,4,1.55),n=12)

    pad('Black',[(41,-2,16,19),(43,-2,22,24),(46,-3,25.5,27),(49,-3,26,27),
                 (52,-3,25,26),(53,-2,18,19)])
    pad('Teal',[(48,-3,23,25),(50,-4,25,25.5),(53,-4,25.5,25.2),(55,-4,24,24),
                (56.7,-5,20,21),(57,-6,15,12)])
    pad('Graphite',[(46,16,4,18),(51,18,5,26),(61,19,6,26),(77,17,6.6,24),
                    (92,20,6,22),(108,23,6.1,27.5),(116,24,5.7,26),
                    (121,25,5,19),(122,25,3,14)])
    pad('Teal',[(52,15,4,20),(57,13,5.2,25),(70,10,5.3,23),(79,11,5.4,21),
                (94,15,5.6,19),(107,18,5.6,26),(115,19,5.4,23.5),(120,20,4.5,16),
                (121,21,3.6,12)])
    # The back is visible from the entrance. A wishbone supports the
    # lumbar shell, with a pivot on either side under the armrests.
    for side in (-1,1):
        m.tube('Graphite',(x+18,y+side*22,49),(x+25,y,68),2.8)
        m.tube('Black',(x+25,y,68),(x+29,y+side*14,109),2.25)
        m.tube('Steel',(x+29,y+side*14,107),(x+29,y+side*14,111),2.4)
        m.tube('Steel',(x+18,y+side*26,53),(x+18,y+side*27.3,53),3.45,20)
        m.tube('Graphite',(x+18,y+side*27.2,53),(x+18,y+side*28,53),2.3,16)
        m.tube('Graphite',(x+2,y+side*22,45),(x+2,y+side*30,52),2.6)
        m.tube('Graphite',(x+2,y+side*30,51),(x+2,y+side*30,68),2.6)
        m.tube('Steel',(x+2,y+side*30,58),(x+2,y+side*30,60),2.78)
        pad('Black',[(66,1,11,3),(68,0,16.3,3.93),(70,0,17,4),
                     (72,0,16.45,3.85),(73,0,14,2.95)],side*30,20)
        m.tube('Steel',(x+25,y+side*10,120),(x+25,y+side*10,130),1.1)
    pad('Black',[(124,23,4,13),(125,23,6,18),(129,23,7,21),
                 (136,23,6,20),(139,23,4.5,16),(140,23,3,12)])
    pad('Teal',[(125,19,2,11),(127,18,4,16),(132,18,5,17),
                (136,19,4,15),(138,19,2,11)])

def decor(m):
    B,T=m.box,m.tube
    wlg_sign.make(m)
    # Pier-mounted coat hooks with a scarf and a key dish by the receiver.
    B('Walnut',(656,469,165),(13,126,14),.7)
    for y in range(421,530,24):
        T('Brass',(662,y,164),(671,y,164),1.14)
        T('Brass',(671,y,164),(671,y,171),1.3)
    scarf(m)
    # Banded hearth pad and accessories. The animated stove and basket live in C++.
    B('Tile',(82,680,.38),(159,178,.76),.35)
    for y in (593,767): B('Brass',(82,y,.81),(158,1,.22))
    B('Brass',(160,680,.81),(1,174,.22))
    details.fire_tools(m)
    # The spare desk chair stays put. The stream chair moves between scenes.
    office_chair(m,120,452)
    B('Walnut',(17,211,171),(52,54,6),.68)
    for y in (192,230):
        T('Graphite',(1,211,149),(31,y,168),1.35)
        T('Graphite',(3,211,165),(28,y,166),1.25)
    T('Graphite',(1,211,146),(1,211,168),3.1)

def preview_props(m):
    """Stand-ins for transient FWLGLoft elements only. Excluded from the UE asset."""
    # FWLGLoft::StreamChair is pulled aside in the prologue. The finale
    # reuses this chair under Denis, so do not bake it into SM_WLG_Loft.
    office_chair(m,132,126)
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
    T('Graphite',(85,685,142),(85,685,architecture.height(85)+7),12,36)
    for z in (145,152,214,261): T('Black',(85,685,z-2),(85,685,z+2),14,36)
    for z in (64,15): m.ball('Graphite',(85,685,z),(61,82,6),40)
    for y in (627,743): T('Black',(85,y,13),(85,y,63),8)
    B('Black',(58,685,39),(8,118,47))
    B('Black',(58,685,92),(4,99,45))
    for i in range(15): T('Graphite',(58,650+i*5,74),(118,650+i*5,74),1.1)
    for i in range(35):
        m.ball('Black',(115-(i*17)%40,717-(i*11)%63,75+i%4),(4.8,3.8,2.8),10)
    m.ball('Amber',(104,685,81),(5.5,3.6,2.7))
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
    wlg_sign.diffuser(HERE/'T_Loft_Flex.png')
    details.peel_maps(HERE)
    chester.weave(HERE)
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

