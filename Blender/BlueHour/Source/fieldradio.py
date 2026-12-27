"""WLG field receiver, 10.01. Original surface atlas, TPE overmould, screws and controls.
Dimensions in mm; +X faces the user. Call textures() once to regenerate optional bitmaps."""
from base import *

def textures():
    rng=np.random.default_rng(1001)
    TEX.mkdir(exist_ok=True)
    def font(sz):
        name=next((str(s) for s in [os.getenv('WLG_FONT'),'/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf','/System/Library/Fonts/Supplemental/Arial Bold.ttf','C:/Windows/Fonts/arialbd.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if s and Path(s).is_file()),'DejaVuSans.ttf')
        return ImageFont.truetype(name,sz)
    # Original bitmap LCD. The dots are drawn into the physical luminance mask.
    w,h=768,312
    lcd=Image.new('L',(w,h),0)
    d=ImageDraw.Draw(lcd)
    for k in range(5):
        d.rectangle((37+21*k,64-9*(k+1),51+21*k,64),fill=255 if k<4 else 51)
    d.text((164,45),'CH  01     RX     25K',font=font(47),fill=255,anchor='lm')
    d.rounded_rectangle((606,24,724,64),6,fill=255)
    d.rectangle((721,36,732,52),fill=255)
    d.rectangle((613,31,716,57),fill=0)
    for x in [619,643,667]:
        d.rectangle((x,35,x+17,53),fill=255)
    d.rectangle((34,76,733,79),fill=230)
    for i,(x,n) in enumerate([(89,'1'),(226,'0'),(402,'0'),(540,'1')]):
        for j,y in enumerate([101,184,267]):
            d.polygon([(x+7,y),(x+17,y-9),(x+94,y-9),(x+104,y),(x+94,y+10),(x+17,y+10)],fill=255 if n=='0' and j!=1 else 24)
        for j in [0,1]:
            for a in [0,1]:
                cx=x+a*97+7;cy=107+j*83
                d.polygon([(cx,cy),(cx+10,cy+11),(cx+10,cy+60),(cx,cy+72),(cx-10,cy+61),(cx-10,cy+9)],fill=255 if a or n=='0' else 24)
    d.rectangle((357,253,382,277),fill=255)
    d.text((696,259),'FM',font=font(33),fill=255,anchor='mm')
    d.rounded_rectangle((669,105,724,150),6,outline=255,width=4)
    d.text((697,127),'A',font=font(35),fill=255,anchor='mm')
    Y0,X0=np.mgrid[0:h,0:w]
    p=(1-np.asarray(lcd,dtype=float)/255)
    lift=(.90+.13*np.sin(np.pi*X0/w)-.045*Y0/h+.014*rng.normal(size=(h,w)))*np.where((Y0%4==0)|(X0%4==0),.93,1)
    screen=vec((23,41,36))+vec((181,204,139))*(lift*p)[:,:,None]
    Image.fromarray(np.uint8(screen.clip(0,255))).save(TEX/'Radio_LCD.jpg',quality=95,subsampling=0)
    # Panel graphics share a separate opaque atlas. Narrow gutters are included.
    atlas=Image.new('RGB',(1024,512),'#262a27')
    d=ImageDraw.Draw(atlas)
    def row(box,c,text,sz,fg='#dcdcca'):
        a,b,r,t=box
        d.rectangle(box,fill=c)
        d.text(((a+r)/2,(b+t)/2),text,font=font(sz),fill=fg,anchor='mm')
    row((0,0,1023,89),'#333833','WLG    /    04                              UHF',68)
    row((0,94,239,223),'#343734','MON',77)
    row((240,94,479,223),'#343734','SQL',77)
    row((480,94,723,223),'#9e5028','PTT',73,'#1f2625')
    row((724,94,1023,223),'#353934','VOL',71)
    row((0,225,480,300),'#343635','7.4 V     //     Li - ion',54)
    row((0,300,480,422),'#d7d6cb','',10)
    for x in np.cumsum(rng.integers(3,9,150)):
        if x<418:d.rectangle((x+30,316,x+30+rng.integers(1,4),406),fill='#1a2020')
    row((0,422,480,511),'#d7d6cb','SN    10 01 26 001',54,'#172121')
    row((485,224,1023,308),'#30312d','CH  −              CH  +',58)
    row((485,309,1023,500),'#222521','',25)
    for y in range(310,512,16):
        for x in range(489+(y//16%2)*9,1024,19):
            d.ellipse((x-6,y-6,x+6,y+6),fill='#0d0f10')
    atlas.save(TEX/'Radio_Print.png')
    # Tileable stippled powder coat. Coupled scratches & grease affect gloss and albedo.
    D=512
    def noise(n):
        src=rng.normal(size=(n,n))
        t=np.arange(D)*n/D;l=np.floor(t).astype(int);r=(l+1)%n
        f=t-l;f=f*f*(3-2*f)
        v=src[:,l]*(1-f)+src[:,r]*f
        return v[l]*(1-f[:,None])+v[r]*f[:,None]
    dust=noise(240);cloud=noise(4)+noise(14)*.63;high=noise(D)
    chips=Image.new('L',(D,D));d=ImageDraw.Draw(chips)
    for _ in range(130):
        x,y=rng.integers(5,460,2);lenx=rng.integers(2,30)
        d.line((x,y,x+lenx,y+rng.integers(-4,5)),fill=int(rng.integers(35,230)))
    wear=np.asarray(chips)/255
    albedo=225+high*6+dust*12+cloud*7+wear*46
    relief=high*.067+dust*.165+cloud*.18-wear*.41
    normal=unit(np.stack([np.roll(relief,1,j)-np.roll(relief,-1,j) for j in [1,0]]+[np.ones_like(wear)],-1))
    orm=np.stack((wear*0+255,213+cloud*10+dust*15+high*6-wear*67,wear*0+255),-1)
    Image.fromarray(np.uint8(albedo.clip(0,255))).convert('RGB').save(TEX/'Radio_Grain.jpg',quality=90)
    Image.fromarray(np.uint8(127.5*normal+127.5)).save(TEX/'Radio_Grain_N.png')
    Image.fromarray(np.uint8(orm.clip(0,255))).save(TEX/'Radio_Grain_ORM.png')

def _m(a):return vec(a)*.001

def _shell(c,p,d,r,b,frame=(X,Y,Z),steps=4):
    # Curved rectangular sections with a constant rolling radius at both faces.
    dep,dy,dz=vec(d)*.5
    b=min(b,r*.94,dep*.975)
    c0=vec(p);frame=vec(frame)
    directions=[];corner=[]
    for i,(a,z) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for t in np.linspace(i*pi/2,(i+1)*pi/2,steps+1):
            directions.append([cos(t),sin(t)])
            corner.append([(dy-r)*a,(dz-r)*z])
    a=np.array(directions+[directions[0]])
    ct=np.array(corner+[corner[0]])
    layers=[];ns=[]
    for side in [-1,1]:
        for t in ([-pi/2,-pi/4,0] if side<0 else [0,pi/4,pi/2]):
            xy=ct+a*(r-b*(1-cos(t)))
            layers.append(np.c_[np.full(len(a),side*(dep-b)+b*sin(t)),xy])
            ns.append(np.c_[np.full(len(a),sin(t)),a*cos(t)])
    L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(layers[2],axis=0),axis=-1))]
    V=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.array(layers)[:,0,:],axis=0),axis=-1))]
    A,B=np.meshgrid(L/63 if L[-1]<32 else L*max(1,round(L[-1]/63))/L[-1],V/63)
    grid(c,(np.array(layers)@frame+c0)*.001,np.array(ns)@frame,np.stack([A,B],axis=-1))
    for s,L in [(-1,layers[0]),(1,layers[-1])]:
        pts=np.vstack(([s*dep,0,0],L[:-1]))
        n=len(pts)-1
        emit(c,(pts@frame+c0)*.001,np.tile(s*frame[0],(n+1,1)),pts[:,1:]/63+c0[1:]/63,[(0,i+1,(i+1)%n+1) for i in range(n)])

def _print(c,rect,p,w,h,u=Y,v=Z):
    x,y,r,t=rect
    pts=np.array([p+u*i*w/2+v*j*h/2 for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])*.001
    n=unit(np.cross(u,v))
    emit(c,pts,np.tile(n,(4,1)),np.array([(x,t),(r,t),(r,y),(x,y)])/vec((1024,512)),[(0,1,2),(0,2,3)])

def Radio():
    if any(not (TEX/('Radio_'+im)).is_file() for im in ['Grain.jpg','Grain_N.png','Grain_ORM.png','LCD.jpg','Print.png']):textures()
    def composite(name,rgb,rough):
        c=mat('Radio_'+name,rgb,0,rough,'Radio_Grain.jpg')
        NORMALS[c]=('Radio_Grain_N.png',.57)
        ORM[c]='Radio_Grain_ORM.png'
        return c
    green=composite('Shell','66705c',.78)
    rubber=composite('Boot','292c2b',.92)
    carbon=composite('Frame','404440',.74)
    dark=mat('Radio_Recess','111616',0,.75)
    metal=mat('Radio_Parkerized','69716f',.73,.39)
    silver=mat('Radio_Edge','b0b3a9',.80,.355)
    face=mat('Radio_Key','343734',0,.76)
    label=mat('Radio_Ink','ffffff',0,.74,'Radio_Print.png')
    lcd=mat('Radio_Display','ffffff',.035,.23,'Radio_LCD.jpg',(.029,.045,.018))
    orange=mat('Radio_Orange','a85429',0,.69)
    led=mat('Radio_RX','71bca1',0,.27,'',(.045,.37,.125))
    new('Root')
    def bx(c,p,d,b=0,axes=None):
        box(c,_m(p),_m(d),b*.001,axes)
    def cy(c,p,r,h,n=16,axis=Z):axle(c,_m(p),axis,r*.001,h*.001,n)
    def ridges(c,p,r,n,size):
        for t in np.arange(n)*pi*2/n:
            N=cos(t)*X+sin(t)*Y
            bx(c,vec(p)+N*r,size,0,(N,np.cross(Z,N),Z))
    def screw(p,back=False):
        n=-X if back else X
        v=vec(p)
        cy(dark,v,2.27,.28,12,n)
        cy(metal,v+n*.19,1.78,.33,12,n)
        cy(dark,v+n*.4,.84,.13,6,n)
    # Three-piece shell: removable rear battery, gasket and inset front shroud.
    _shell(rubber,(-11,0,60),(17,61,116),7,2.55)
    _shell(carbon,(-15.4,0,53),(9.6,57,99),6,2)
    _shell(dark,(-2,0,64),(4.1,63.4,125),6,1.6)
    _shell(green,(8.3,0,65),(20,63.7,125),6.1,2.6)
    _shell(carbon,(-4,0,117),(24.2,63,21.85),5.1,2.5)
    _shell(rubber,(1,0,8),(42,64.6,16),6,2.7)
    _shell(rubber,(3.5,0,120.6),(38,65,16),5.8,2.5)
    _shell(green,(17.1,0,69.8),(7,56.7,107.4),5.0,2.45)
    # Positive rubber grip, rails around impact zones and mould line.
    for s in [-1,1]:
        _shell(rubber,(15.7,28.8*s,70),(11,7.3,84),3.35,2.3,steps=3)
        _shell(carbon,(17,28.8*s,70),(9.1,5,74),2.3,1.6,steps=2)
        for z in (23.3,108.9):
            screw((20.75,s*24.3,z))
        for z in (8,14,32,38,44,50,56,62,68,74,80,86,92,98,106):
            if s==-1 and z>=62 or z<16:continue
            bx(rubber,(5,s*31.77,z),(16,1.85,3.1),.48)
    for y in (-21,21):
        for z in (19,96):screw((-20.25,y,z),True)
    # Back: serial plate, charging contacts and sprung steel belt clip.
    _print(label,(8,232,469,291),vec((-20.31,0,25)),37,4.8,-Y,Z)
    _print(label,(7,307,470,506),vec((-20.32,0,37)),30,12.9,-Y,Z)
    for j in (-1,0,1):bx(metal,(-20.27,j*7,17.9),(1.1,4.3,5.7),.32)
    _shell(rubber,(-20,0,105),(6.5,27,28),3,1.2)
    cy(metal,(-25,0,109),3.8,25,18,Y)
    for s in [-1,1]:cy(carbon,(-25,6.6*s,109),5,9,16,Y)
    _shell(carbon,(-27.4,0,83.5),(5.6,23,73),5,1.6)
    _shell(rubber,(-28,0,70),(5.6,17,39),4,1.4)
    _shell(carbon,(-23.5,0,50),(10.9,21,10),3,1.3)
    for y in (-5,5):bx(carbon,(-30.35,y,70),(1.3,2.7,29),.35)
    # Recessed display, status lamp and silk-screen legend.
    _shell(dark,(20.2,0,91),(3.2,49.5,26.5),3.6,1.2)
    _shell(carbon,(21.6,0,91),(2.5,48.3,25.3),3.25,.95)
    _shell(rubber,(22.6,0,91),(1.1,45.3,21.6),2.6,.48)
    _shell(dark,(23.1,0,91),(.51,43.1,19.8),2.1,.23)
    panel(lcd,_m([23.46,0,91]),.0412,.0168,Y,Z)
    _shell(face,(20.5,0,108.8),(1.7,40,6.7),2,.67,steps=2)
    _print(label,(6,5,1018,88),vec((21.46,0,108.8)),36,3.7)
    _shell(dark,(22.25,-17,119.5),(1.2,6.6,3.3),1.5,.5,steps=2)
    _shell(led,(22.9,-17,119.5),(.64,4.8,1.73),.78,.26,steps=2)
    for k in (-9,2,13):bx(carbon,(22.6,k,119.6),(1.1,8.3,1.4),.24)
    # Recessed loudspeaker grille with aramid dust cloth and protective ribs.
    _shell(rubber,(20.31,0,56),(2.45,48,37),5.6,1.1)
    _shell(dark,(21.32,0,56),(1.86,45.4,33.5),4.2,.88)
    _print(label,(495,316,1014,490),vec((22.37,0,56)),41,30)
    for j in range(-4,5):
        width=45.5-.235*j*j
        _shell(green,(22.45,0,56+3.81*j),(3.15,width,2.1),.99,.67,steps=2)
    for y in (-12.2,12.2):bx(carbon,(22.53,y,56),(.62,1.15,30.9),.13)
    # Soft keys and microphone ports.
    for s in (-1,1):
        y=s*11.3
        _shell(dark,(21,y,27.5),(3.2,18,12),2.5,1.3,steps=2)
        _shell(face,(23.3,y,27.5),(3.4,15.3,9.5),2.1,1.1,steps=2)
        _print(label,(5,99,234,218) if s<0 else (245,99,474,218),vec((25.06,y,27.5)),11.2,5.9)
    for j in (-1,0,1):cy(dark,(22.12,j*3.6,8),.84,.4,10,X)
    # Tether eye and antenna. A solid braided strain-relief sleeve gives way to a flexible whip.
    ring(metal,_m([-10,24,128]),Y,.0044,.00148,17,7)
    for r,z,h,c in [(9.5,127.6,2.5,dark),(8.6,129.9,2.7,metal),(7.8,132,1.7,silver),(7.9,136.6,8.4,carbon)]:
        cy(c,(3,20,z),r,h,22)
    ridges(rubber,(3,20,136.7),7.85,20,(.8,.94,6.8))
    tube(rubber,_m([(3,20,z) for z in [139,142,151,155,174,234,238,240.1]]),_m([7.4,7.5,6,5.35,4.52,3.8,3.67,2.9]),20)
    for j in range(5):cy(carbon,(3,20,142.3+j*1.9),7.8-j*.33,.88,18)
    cy(carbon,(3,20,235.5),3.92,.85,16)
    cy(rubber,(-2,0,130.8),6.5,6.3,18)
    cy(carbon,(-2,0,133.8),5.9,1.45,18)
    cy(dark,(3,-18.5,128.3),10.75,2.8,22)
    cy(metal,(3,-18.5,130.5),9.1,1.6,22)
    _shell(rubber,(4.8,-31.9,87),(2.7,25,45),5,.98,(-Y,X,Z))
    # A few small die-cast edge scuffs rather than uniformly white outlines.
    for p,sz in [((20.53,24.5,34.1),(0.28,2.42,.58)),((20.53,-24.27,103.5),(.26,.47,3.31)),((20.49,-24.5,105.7),(.35,.36,1.35)),((20.53,-22,114),(.26,2.4,.44)),((20.57,22,19.8),(.25,.52,1.7))]:
        bx(metal,p,sz)
    hook('Antenna',_m((3,20,240.1)),'Root')
    hook('Speaker',_m((24.5,0,56)),'Root')
    hook('Belt',_m((-25,0,80)),'Root')
    new('Dial',_m((3,-18.5,129.5)),'Root')
    cy(rubber,(3,-18.5,138.5),9.0,14.5,28)
    ridges(carbon,(3,-18.5,138.6),9.1,20,(1.14,1.41,12))
    cy(carbon,(3,-18.5,145.47),8.68,1.5,24)
    cy(rubber,(3,-18.5,146.1),6.8,.65,24)
    bx(orange,(9.5,-18.5,146.54),(5.7,1.58,.6),.13)
    bx(orange,(12.68,-18.5,143.53),(.46,1.36,5.52))
    spin('Dial',Z,[(0,0),(.35,94),(.8,35)])
    new('PTT',_m((4.8,-34.2,87)),'Root')
    _shell(orange,(4.8,-34.6,87),(4.9,18.4,36),4.2,1.6,(-Y,X,Z))
    for j in (-1,1):
        for z in (9,12):
            bx(dark,(4.8,-37.14,87+z*j),(12,.73,1.21),.24)
    _print(label,(485,100,719,218),vec((4.8,-37.19,87)),12,6.2,X,Z)
    move('PTT',[(0,(0,0,0)),(.095,(0,.00225,0)),(.45,(0,.00225,0)),(.52,(0,0,0))])
