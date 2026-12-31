"""Upper Lake • homecoming and winter edge props. All coordinates in metres."""
from base import *

def _swatch(name, rgb, gloss=.62, metal=0, emit=(0,0,0)):
    return mat("Hm"+name,rgb,metal,gloss,'',emit)
jade=_swatch('Balsam','174641',.36,.19)
tip=_swatch('FirTip','417a5f')
snow=_swatch('Rime','e6f4ff',.82)
cherry=_swatch('Stocking','b72436',.82)
um=_swatch('Walnut','6b3929')
braid=_swatch('Willow','c78448')
brick=_swatch('Brick','9d4535')
terra=_swatch('Tile','c46643')
chalk=_swatch('Biscuit','efc691')
ash=_swatch('Cinder','483e44',.92)
glow=_swatch('Hot','fc4e1b',.87,0,(1,.08,.008))
vio=_swatch('Violet','bc83fc',.22,.13,(.46,.08,.96))
blue=_swatch('Ice','6bbdee',.22,.07,(.11,.57,.97))
glass=_swatch('Screen','143053',.21,.17,(.005,.014,.036))
paint=_swatch('Moon','2e607e',.31,.09,(.014,.059,.095))
thread=_swatch('Knotted','cd8f50',.9)
tea=_swatch('Tea','6f2911',.08)
def _evergreen(c,t,width=.096,count=3):
    t=unit(vec(t));u=unit(np.cross(t,X))
    for j in range(count):
        q=c+t*(j*.62*width)
        for k in (-1,1):
            tube(jade if (k+j)%3 else tip,[q,q+.31*width*t, q+width*(.94*t + .57*u*k)],
                 width*vec([.09,.24,.013]),5)
def _star(c,r,m=gold):
    for i in range(5):
        a=i*pi*.4
        d=vec((0,sin(a),cos(a)))
        b=vec((0,cos(a),-sin(a)))
        tube(m,[c-r*.15*d,c+.32*r*d,c+r*d],r*vec([.27,.31,.012]),5,basis=b)
def _stock(c,t,m):
    p=vec(c)
    ring(gold,c+.021*X+.024*Z,X,.026,.004,12,5)
    v=vec([p+X*.028,p+X*.044-Z*.064,p+.05*X-Z*.137,p+.051*X+Y*t*.03-Z*.173,p+.05*X+Y*t*.101-Z*.186])
    tube(m,spline(v,3),.048,12,True,X)
    ball(ivory,v[-1],(.048,.038,.049),10,6)
    box(ivory,p+X*.042-Z*.016,(.108,.133,.067),.025)
    ring(gold,p+X*.045-Z*.072,Z,.049,.004,14,5)
    for dz,dy in [(0,0),(.016,0),(-.016,0),(0,.016),(0,-.016)]:
        ball(ivory,p+X*.097+Y*dy+Z*(-.117+dz),.007,6,4)

def Hearth():
    new('Root')
    # Oak base, tiled fender and recessed chamotte firebox.
    box(um,(.105,0,.03),(.88,1.81,.06),.021)
    for i in range(-4,5):box(ash if i%2 else iron,(.105,.195*i,.075),(.845,.193,.046),.008)
    box(rub,(-.223,0,.603),(.081,1.46,1.02),.008)
    for i in range(8):
        for j in range(4):
            box(ash if (5*i+j)%4==0 else rub,(-.175,.275*(j-1.5),.156+i*.118),(.048,.268,.111),.007)
    for s in (-1,1):
        box(brick,(.032,s*.622,.595),(.489,.3,1.0),.014)
        for k in range(9):
            box(terra if k%3==0 else brick,(.251,s*.634,.149+k*.111),(.174,.285,.106),.012)
        for z,h in ((.126,.065),(.455,.057),(1.063,.078)):
            box(chalk,(.068,s*.639,z),(.56,.328,h),.012)
        # Recessed panel mouldings on the legs
        for y in (.525,.741):
            box(um,(.344,s*y,.776),(.025,.027,.497),.006)
        _star(vec((.342,s*.632,.78)),.076)
    # Radial blocks span a semicircular arch. Spandrel tiles stop at the arch.
    for i in range(15):
        a=(i+.5)*pi/15
        d=vec((0,cos(a),sin(a))); tangent=np.cross(X,d)
        key=i==7
        box(chalk if key or i%2 else terra,vec((.083,0,.467))+.546*d,
            (.548 if key else .503,.117,.173 if key else .134),.011,[X,tangent,d])
    for s in (-1,1):
        for j in range(7):
            y=(j+.5)*.069
            z=.467+sqrt(.58**2-(y+.034)**2)
            box(brick if j%2 else terra,(.021,y*s,(1.104+z)*.5),(.463,.071,1.104-z),.003)
    for z,b,w,h,m in [(1.115,.606,1.657,.074,um),(1.161,.633,1.685,.02,gold),
                      (1.189,.651,1.705,.055,wood),(1.240,.7,1.788,.052,wood)]:
        box(m,(.066,0,z),(b,w,h),.009)
    # Grate and coals remain readable even before the fire is lit.
    for y in np.linspace(-.387,.387,11):
        tube(iron,[(-.09,y,.2),(-.068,y,.149),(.243,y,.149),(.29,y,.232)],.009,8,basis=Y)
    for y in (-.415,.415):
        axle(iron,(.29,y,.181),Z,.018,.175)
        ball(gold,(.29,y,.284),.031,10,6)
        axle(gold,(.29,y,.239),Z,.024,.013,10)
    for z in (.176,.209):axle(iron,(.28,0,z),Y,.012,.84)
    rng=np.random.default_rng(411)
    for k in range(36):
        c=(rng.uniform(-.041,.235),rng.uniform(-.36,.36),.164+rng.uniform(0,.028))
        ball(glow if k%13==0 else ash if k%3 else rub,c,(.035,.051,.023),7,4)
    for y in (-.633,.633):_stock(vec((.39,y,1.12)),1 if y>0 else -1,cherry if y<0 else jade)
    # Two festoons meet at a central brass star.
    for s in (-1,1):
        path=[vec((.423,s*y,1.232-.096*sin(pi*y/.76))) for y in np.linspace(0,.76,14)]
        tube(jade,path,.024,7,basis=X)
        for j,p in enumerate(path[:-1]):
            _evergreen(p,path[j+1]-p,.076,1)
            if j%3==1:
                ball(cherry,p+X*.022-Z*.036,.027,9,6)
                ball(light,p+X*.044+Y*.032,.012,8,5)
    _star(vec((.476,0,1.176)),.089)
    for name,p in [('Fire',(.072,0,.222)),('Coal',(.12,-.29,.19)),('Logs',(.068,0,.214)),('Receiver',(.056,.434,1.266)),('Smoke',(0,0,.883))]:
        hook(name,p,'Root')

def Basket():
    new('Root')
    def edge(a,z,bias=0):
        ratio=.72+.28*z/.312+bias
        return vec((.181*ratio*cos(a),.292*ratio*sin(a),z))
    # Willow stakes, weaving along an expanding ellipse in alternating layers.
    for j in range(26):
        a=j*2*pi/26
        rod(um,edge(a,.011),edge(a,.31),.006,6)
    for i in range(15):
        z=.019+i*.0199
        path=[edge(a,z,(-1)**i*.047*cos(13*a)) for a in np.linspace(0,2*pi,53)]
        tube(braid if i%3 else thread,path,.0104,6,False,Z)
    for z in [.015,.306]:
        tube(um,[edge(a,z) for a in np.linspace(0,2*pi,41)],.014,8,False,Z)
    ball(um,(0,0,.017),(.134,.216,.017),24,4)
    for s in (-1,1):
        p=[(.119*cos(a),s*(.226+.063*sin(a)),.274+.128*sin(a)) for a in np.linspace(0,pi,15)]
        tube(um,p,.014,9,basis=Y)
        for t in (0,-1):ring(gold,p[t],Z,.015,.003,12,6)
    hook('Splinter',(.083,.068,.296),'Root')
    hook('Fill',(0,0,.045),'Root')
    new('Splinter',(.003,.084,.162),'Root')
    tube(wood,[(-.079,.104,.052),(.056,.083,.231),(.137,.068,.344)],[.016,.02,.004],6)
    tube(chalk,[(.079,.08,.259),(.097,.066,.328)],[.012,.001],5)
    move('Splinter',[(0,(0,0,0)),(.6,(.09,0,.36)),(.97,(.09,0,.36)),(1.7,(0,0,0))])

def Desk():
    new('Root')
    for s in (-1,1):
        for x in (-.262,.265):
            box(iron,(x,.863*s,.362),(.062,.065,.724),.005)
            box(gold,(x,.863*s,.064),(.064,.068,.017),.001)
        for z in (.041,.682):box(iron,(0,.863*s,z),(.592,.067,.048),.005)
    box(iron,(-.259,0,.675),(.046,1.72,.083),.006)
    box(wood,(0,0,.736),(.801,1.941,.06),.014)
    box(um,(.394,0,.726),(.015,1.925,.009),.003)
    # Monitor faces have distinct replaceable named slots for broadcast overlays.
    for j in (-1,0,1):
        new(("Feed","Game","Chat")[j+1]+"Display",(0,0,.766),"Root")
        a=j*.324
        u=vec((cos(a),-sin(a),0));v=vec((sin(a),cos(a),0));axes=[u,v,Z]
        c=vec((-.218+abs(j)*.092,.568*j,1.074))
        def t(x,y,z):return c+x*u+y*v+z*Z
        box(iron,t(0,0,0),(.05,.574,.334),.011,axes)
        film=_swatch(('Feed','Game','Chat')[j+1],'143053',.21,.17,(.005,.014,.036))
        box(film,t(.026,0,.006),(.003,.55,.305),0,axes)
        ball(light,t(.027,.244,-.157),.0035,6,4)
        box(iron,t(-.033,0,-.174),(.052,.053,.254),.006)
        box(iron,t(.023,0,-.301),(.17,.254,.014),.006,axes)
        hook(['Screen_L','Screen_C','Chat'][j+1],t(.029,0,.006),'Root')
        name=('Feed','Game','Chat')[j+1]+'Overlay'
        new(name,c,'Root')
        if j==0:
            # A blue-hour silhouette of the lake, pause marker, moon and stars.
            axle(ivory,t(.03,.142,.085),u,.041,.002,24)
            for k in range(25):
                z=.011+.012*sin(2*k)+.038*abs(sin(.43*k))
                y=(k-12)*.0218
                box(paint,t(.03,y,-.132+z),(.002,.0219,.025+2*z),0,axes)
            for k in range(7):
                ball(light,t(.031,-.216+k*.058,.085+.039*cos(k*8)),.0024,6,4)
            for side in (-1,1):box(ivory,t(.034,side*.018,.026),(.003,.016,.063),.001,axes)
        if j<0:
            for k,h in enumerate([.116,.072,.036,-.018,-.054,-.09]):
                ball([vio,blue,light][k%3],t(.03,-.219,h),.011,8,5)
                for q in range(2):
                    box(ivory if not q else paint,t(.03,-.117+.103*q,h),(.002,.123-.016*(k%4),.007),0,axes)
        if j>0:
            badge('1001',t(.032,0,.046),.181,.071,v,Z)
            box(paint,t(.03,0,-.102),(.003,.491,.044),.001,axes)
    new("Console",(0,0,.766),"Root")
    box(jade,(.156,.067,.769),(.326,.937,.006),.002)
    box(iron,(.186,-.017,.787),(.155,.415,.029),.008)
    for k in range(5):
        for j in range(14):
            if k==4 and j in range(4,10): continue
            box(ash if j or k else cherry,(.135+k*.026,-.197+j*.027,.805),(.021,.024,.012),.002)
    box(steel,(.239,-.021,.805),(.021,.16,.012),.003)
    ball(iron,(.171,.338,.791),(.059,.035,.025),14,7)
    box(vio,(.155,.338,.815),(.023,.003,.003))
    # Violet cooler on a vented micro tower.
    for x in (-.299,.019):
        for y in (-.65,-.45):
            axle(rub,(x,y,.007),Z,.018,.014,8)
    box(iron,(-.14,-.558,.347),(.434,.246,.668),.021)
    box(rub,(.071,-.558,.364),(.019,.213,.56),.009)
    for z in (.184,.364,.544):
        c=vec((.082,-.558,z))
        ring(vio,c,X,.077,.004,24,5)
        for a in np.arange(7)*pi*2/7:
            d=vec((0,cos(a),sin(a)))
            box(ash,c+d*.041,(.007,.054,.022),.003,[X,d,np.cross(X,d)])
        axle(steel,c,X,.017,.013,10)
    # Counterweighted microphone arm and suspended capsule.
    q=vec((.102,-.67,.804)); r=vec((.202,-.679,1.211)); f=vec((.25,-.36,1.062))
    axle(iron,q-Z*.012,Z,.058,.027)
    for a,b in [(q,r),(r,f)]:
        for side in [-.016,.016]:rod(iron,a+X*side,b+X*side,.007,7)
    for p in (q,r,f):axle(gold,p,X,.015,.049,10)
    c=f-.071*Z;axle(iron,c,Z,.031,.102,14)
    ball(ash,c-.045*Z,(.032,.032,.039),14,7)
    for i in [-.037,.018]:ring(gold,c+i*Z,Z,.031,.0027,14,5)
    hook('Cup',(.271,.671,.766),'Root')
    hook('Voice',c-.044*Z,'Root')

def Cup():
    new('Root')
    q=[(.039,.004),(.044,.008),(.049,.098),(.048,.103),(.045,.103),(.044,.096),(.041,.02)]
    for j,((r,z),(r2,z2)) in enumerate(zip(q,q[1:])):
        a=np.linspace(0,2*pi,33)
        radial=np.array([np.cos(a),np.sin(a),a*0]).T
        n=unit((z2-z)*radial-(r2-r)*Z)
        grid(jade if j<2 else ivory,np.array([radial*r+Z*z,radial*r2+Z*z2]),np.stack([n,n]),
             np.array([np.stack([a/(2*pi),a*0+y],1) for y in [0.,1.]]))
    axle(jade,(0,0,.005),Z,.04,.01,32)
    axle(tea,(0,0,.084),Z,.044,.002,32)
    tube(jade,spline([(0,.046,.086),(0,.077,.089),(0,.089,.065),(0,.073,.035),(0,.043,.027)]),.007,10)
    for z,r in [(.102,.047),(.017,.0443)]:ring(gold,(0,0,z),Z,r,.0018,28,6)
    _star(vec((.046,0,.056)),.021)
    hook('Steam',(0,0,.088),'Root')
    hook('Grip',(0,.087,.06),'Root')

def Window():
    new('Root')
    box(wood,(0,0,.063),(.338,1.774,.087),.019)
    box(um,(0,0,.018),(.203,1.649,.036),.009)
    for s in (-1,1):
        for y in (.806,.039):box(ivory,(0,y*s,.777),(.128,.078,1.348),.01)
        box(glass,(-.024,.419*s,.774),(.024,.711,1.29),.005)
        box(wood,(.037,.419*s,.943),(.046,.706,.041),.006)
        for z in (.139,1.414):box(ivory,(0,.42*s,z),(.125,.761,.072),.007)
        ball(snow,(.007,.421*s,.172),(.042,.357,.056),18,6)
        for k in range(7):
            j=vec((-.008,(.159+.087*k)*s,1.365))
            tube(snow,[j,j-Z*(.039+.108*cos(k)**2)],[.035,.001],6)
        p=vec((.084,s*.041,.69))
        box(gold,p,(.039,.028,.138),.009)
        axle(gold,p,X,.016,.083)
        axle(gold,p+.03*X-.052*Z,Z,.012,.124)
    box(wood,(0,0,1.487),(.199,1.729,.082),.008)
    for k in range(17):
        y=(k-8)*.084
        z=1.386-.185*(1-(k/8-1)**2)
        q=vec((.079,y,z))
        if k:rod(um,prev,q,.004,6)
        prev=q
        if k%2==0:
            rod(gold,q,q-.027*Z,.008,8)
            ball(light,q-.04*Z,.017,9,5)
    for k in range(3):
        q=vec((.095,-.665+.101*k,.108)); h=[.184,.102,.136][k]
        axle(gold,q+.01*Z,Z,.047,.021)
        axle(ivory if k else cherry,q+Z*(.02+h/2),Z,.032,h)
        tube(light,[q+Z*(h+.021),q+Z*(h+.04),q+Z*(h+.084)+.005*Y],[.003,.014,.001],9)
    rng=np.random.default_rng(116)
    for k in range(56):
        p=vec((.001,(-1)**k*rng.uniform(.093,.748),rng.uniform(.233,1.287)))
        if k%5:ball(snow,p,rng.uniform(.003,.011),6,4)
        else:
            for a in range(3):
                d=vec((0,sin(a*pi/3),cos(a*pi/3)))
                axle(snow,p,d,.0024,.062,5)
    hook('Words',(.108,0,.784),'Root')
    hook('Outside',(-.075,0,.766),'Root')

def Portal():
    _door(False)

def WC():
    _door(True)

def _fir_wreath(c):
    """Overlapping fir sprays on the room side of the moving leaf, in metres."""
    rng=np.random.default_rng(7441)
    jitter=rng.uniform
    count=28
    roots=[]
    for i in range(count):
        a=(i+jitter(-.17,.17))*2*pi/count
        out=Y*cos(a)+Z*sin(a)
        root=c+out*jitter(.188,.205)+X*jitter(-.019,-.015)
        roots.append(root)
    # The binding is tucked against the moulding. No exposed solid hoop.
    tube(jade,roots+[roots[0]],.0045,5,False,basis=X)
    # A small pin joins the top knot to the recessed centre panel.
    peg=roots[count//4]
    rod(gold,peg-X*(peg[0]-.055),peg+.007*X,.004,7)

    starts,ends,radii,fresh=[],[],[],[]
    def shoot(base,reach,depth,rows,young=False):
        # A bowed spine fills in between the needles at walking distance.
        # Sister shoots share an attachment point on the parent branch.
        elbow=base+.46*reach+X*(depth*.65)
        end=base+reach+X*depth
        tube(tip if young else jade,[base,elbow,end],[.004,.012,.0014],4)
        for k in range(rows):
            t=(k+jitter(.2,.8))/rows
            p,q=(base,elbow) if t<.5 else (elbow,end)
            stem=p+(q-p)*(2*t if t<.5 else 2*t-1)
            axis=unit(q-p)
            side=unit(np.cross(axis,X))
            front=np.cross(side,axis)
            # Opposed ranks of needles with a third tuft above the twig.
            # Close the fan and shorten the needles toward each growing tip.
            for angle in (jitter(-.40,.56),pi+jitter(-.56,.40),pi/2+jitter(-.78,.78)):
                fan=side*cos(angle)+front*sin(angle)
                d=unit(axis*(.39+.95*t+jitter(-.12,.15))+fan)
                start=stem+axis*jitter(-.0014,.0014)
                size=jitter(.035,.052)*(1.-.49*t)
                starts.append(start)
                ends.append(start+d*size)
                radii.append(jitter(.0016,.00285)*(1.-.26*t))
                fresh.append(jitter(0,1)<.51+.37*t+(.12 if young else 0))
        return elbow,end

    for i,root in enumerate(roots):
        out=unit((root-c)*[0,1,1])
        along=np.cross(X,out)
        # Long leaders follow the curve. Two pairs of side shoots fork
        # outwards and inwards at different heights, breaking both edges.
        bend,end=shoot(root,along*jitter(.102,.127)-out*jitter(.018,.036),
                       jitter(.048,.068),15,i%3==0)
        for s in (-1,1):
            low=root+(bend-root)*jitter(.29,.50)
            shoot(low,along*jitter(.033,.077)+out*(s*jitter(.055,.085)-.014),
                  jitter(.013,.035),11,i%4==0)
            high=bend+(end-bend)*jitter(.02,.31)
            shoot(high,along*jitter(.032,.068)+out*(s*jitter(.032,.067)-.013),
                  jitter(.019,.046),11,(i+s)%3!=0)
        # Shorter return twigs hide the binding in profile.
        back=root+(bend-root)*.35
        shoot(back,along*.049+out*jitter(-.042,.035),-.008,7)

    # Closed, tapered three-sided needles keep a silhouette as the panel
    # swings past the eye. Batch by the existing balsam and fir-tip swatches.
    p,q=vec(starts),vec(ends)
    d=unit(q-p)
    u=unit(np.cross(d,X))
    v=np.cross(d,u)
    r=vec(radii)[:,None]
    a=p+r*u
    b=p+r*(.866*v-.5*u)
    f=p-r*(.866*v+.5*u)
    needles=np.stack([np.stack(tri,axis=1) for tri in
                      ((a,b,q),(b,f,q),(f,a,q),(a,f,b))],axis=1)
    fresh=A(fresh)
    for col,mask in ((jade,~fresh),(tip,fresh)):
        faces=needles[mask].reshape(-1,3,3)
        normals=unit(np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0]))
        emit(col,faces,np.repeat(normals,3,axis=0),
             np.tile([[0,0],[1,0],[.5,1]],(len(faces),1)),np.arange(3*len(faces)))

def _door(toilet):
    new('Root')
    for s in (-1,1):
        box(um,(0,s*.556,1.086),(.215,.112,2.172),.012)
        for y in (.528,.595):
            box(wood,(.101,s*y,1.096),(.043,.026,2.191),.006)
        box(wood,(0,s*.558,.086),(.251,.138,.172),.008)
    box(wood,(0,0,2.168),(.242,1.227,.136),.011)
    box(um,(0,0,2.243),(.297,1.293,.053),.008)
    box(gold,(0,0,.012),(.227,1,.024),.003)
    if toilet:
        new('ThresholdLight',(0,0,.026),'Root')
        box(light,(.087,0,.026),(.095,.97,.007))
        grow('ThresholdLight',[(0,1),(.48,1),(.56,.0001),(2.6,.0001)])
        hook('OrangeLight',(.12,0,.034),'ThresholdLight')
    new('Door',(.059,-.496,.028),'Root')
    box(wood if toilet else jade,(.014,0,1.061),(.084,.989,2.061),.01)
    for side in (-1,1):
        for y in (-.208,.208):
            for z,h in ((.579,.719),(1.54,.777)):
                box(jade,(.014+.046*side,y,z),(.044,.334,h),.014)
                for t in (-1,1):
                    box(gold,(.014+.068*side,y+t*.15,z),(.006,.006,h-.031))
                    box(gold,(.014+.068*side,y,z+t*(h/2-.016)),(.006,.301,.006))
        box(gold,(.014+.058*side,.376,1.017),(.036,.086,.173),.014)
        axle(rub,(.014+.082*side,.376,.973),X,.009,.017)
    for z in (.264,1.016,1.858):axle(gold,(.059,-.496,z),Z,.017,.127)
    if toilet:
        box(um,(.097,0,1.545),(.026,.319,.195),.011)
        badge('WC',(.111,0,1.545),.297,.166)
        new('Lock',(.116,.376,.979),'Door')
        axle(gold,(.116,.376,.979),X,.025,.023)
        box(red,(.13,.376,.979),(.009,.013,.041),.003)
        spin('Lock',X,[(0,0),(.3,0),(.55,90),(2.6,90)])
    else:
        # Wreath on the inside, tied to the swinging panel.
        c=vec((.119,0,1.501))
        # Seat the baubles among the upper forks, leaving space for the star.
        for k in range(10):
            a=pi/2+.49+k*(2*pi-.98)/9+.047*sin(4*k)
            d=Y*cos(a)+Z*sin(a)
            q=c+d*(.195+.018*cos(4*k))+X*(.064+.004*sin(2*k))
            r=.022+.003*cos(3*k+.6)
            ball(red if k%2 else gold,q,r,12,6)
            axle(gold,q+Z*r,Z,.005,.007,6)
        _star(c+.079*X+.197*Z,.077)
        _fir_wreath(c)
    new('Handle',(.014,.376,1.042),'Door')
    for s in (-1,1):
        p=vec((.014,.376,1.042))
        axle(gold,p+.092*X*s,X,.024,.088)
        tube(gold,[p+.121*X*s,p+.136*X*s-Y*.019,p+.136*X*s-.14*Y],[.018,.021,.015])
    t=.6 if toilet else 0
    spin('Handle',X,[(0,0),(.23+t,24),(.48+t,24),(.77+t,0),(2+t,0)])
    spin('Door',Z,[(0,0),(.24+t,0),(.53+t,-12),(1.4+t,-90),(1.67+t,-100),(2+t,-99)])
    hook('Grip',(.15,.295,1.042),'Handle')
    hook('Transition',(-.099,0,1.061),'Root')
    hook('Spindrift',(.14,0,.03),'Root')
    hook('Threshold',(0,0,.024),'Root')

def Mat():
    new('Root')
    box(rub,(0,0,.005),(.584,.95,.01),.004)
    box(jade,(0,0,.015),(.576,.942,.014),.006)
    for s in (-1,1):
        for i in [0,.015]:
            box(chalk,(s*(.258-i),0,.022),(.006,.867,.002))
            box(chalk,(0,s*(.432-i),.022),(.515,.006,.002))
        for j in range(24):
            x=(j-11.5)*.0219
            bar(thread,(x,s*.458,.015),(x+(-1)**j*.003,s*.509,.009),.012,.01,B=X)
        for j in range(3):
            y=(.305+.027*(j%2))*s
            for d in (-1,1):
                bar(chalk,(-.006+.064*(j-1),y,.023),(.044+.064*(j-1),y+d*.047,.023),.013,.003,B=Y)
    badge('WLG',(0,0,.023),.421,.187,Y,-X,'#ffdea4','#174641',False)
    hook('Snowball',(.153,.216,.022),'Root')

def Dryer():
    new('Root')
    # Long rails carry the shirt folded over the front. X-braces fold in pairs.
    for s in (-1,1):
        axle(ivory,(.318*s,0,.996),Y,.012,1.195)
        for t in (-1,1):
            axle(teal,(.318*s,.591*t,.996),Y,.015,.04)
        axle(ivory,(0,s*.575,.996),X,.011,.635)
    for k in range(-4,5):axle(ivory,(.062*k,0,.996),Y,.0041,1.139,8)
    for side in (-1,1):
        name='WingL' if side<0 else 'WingR'
        pivot=vec((0,.575*side,.996))
        new(name,pivot,'Root')
        q=pivot+vec((0,.346*side,.158))
        axle(ivory,q,X,.011,.616)
        for k in range(-4,5):
            rod(ivory,pivot+X*(k*.076),q+X*(k*.076),.009 if abs(k)==4 else .0038,8)
        for s in (-1,1):axle(teal,pivot+X*(s*.301),X,.024,.031)
        spin(name,X,[(0,0),(.41,2*side),(.99,0)])
    resume("Root")
    for s in (-1,1):
        for j in (-1,1):
            y=s*(.497+.018*j)
            a=vec((.348*j,y,.023));b=vec((-.317*j,y,.986))
            rod(ivory,a,b,.014,10)
            axle(teal,a,Y,.023,.092)
            axle(teal,b,Y,.026,.067)
        axle(steel,(0,s*.496,.534),Y,.032,.084)
        axle(teal,(0,s*.496,.534),Y,.023,.091)
    for s in (-1,1):
        axle(ivory,(s*.266,0,.142),Y,.009,1.028)
    for k,c in [('Shirt',(.318,-.152,1.008)),('Peg',(.318,-.241,1.02)),('Net',(.347,.274,1.008)),
                ('Radio',(.356,.529,.989)),('Tow',(.339,.49,.108)),('Cat',(0,0,1.002))]:
        hook(k,c,'Root')

def Shirt():
    new('Root')
    # Full fold from the rear hem over the rail, ripples in the hanging portion.
    path=vec([(-.056,-.39),(-.043,-.19),(-.021,-.021),(-.015,-.004),(0,.006),(.015,-.004),(.021,-.021),(.036,-.193),(.042,-.303),(.048,-.539),(.056,-.594),(.062,-.615)])
    dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=-1))]
    a=np.linspace(-1,1,37)
    def row(x,z):
        f=np.clip(-z/.4,0,1)
        return np.stack((x+(.002+.006*f)*np.sin(17*a)+.007*f*np.cos(8*a),a*(.227-.024*f), z+f*(.013*np.cos(a*7)+.017*a*a)),1)
    g=np.array([row(x,z) for x,z in path])
    n=unit(np.cross(np.gradient(g,axis=0),np.gradient(g,axis=1)))
    uv=np.stack(np.meshgrid(a*2.27,dist*10),-1)
    for s in [-1,1]:grid('Plaid',g+s*n*.0015,s*n,uv)
    for s in [-1,1]:
        tube(cherry,g[:,0 if s<0 else -1,:],.0035,6,basis=Y)
    for i in [0,-1]:tube(cherry,g[i,:,:],.004,6,basis=X)
    # Fold-over collar, buttons, pocket, independently swaying sleeves.
    tube(cherry,g[6:,18,:]+.002*X,.008,7,basis=Y)
    for t in np.linspace(6.7,10.4,6):
        i=int(t)
        ball(ivory,g[i,18,:]*(1-t+i)+g[i+1,18,:]*(t-i)+X*.011,.0056,8,4)
    for side in (-1,1):
        bar(cherry,(.032,.122*side,-.027),(.062,.042*side,-.109),.061,.012,.004,B=Y)
    box(cherry,(.055,.122,-.231),(.012,.111,.111),.007)
    box(gold,(.062,.122,-.191),(.006,.111,.003))
    for s in (-1,1):
        name='SleeveL' if s<0 else 'SleeveR'
        q=vec((.005,.183*s,-.067))
        new(name,q,'Root')
        pts=spline([q,(.006,.25*s,-.11),(.008,.292*s,-.263),(.035,.277*s,-.401),(.066,.234*s,-.493)],3)
        start=len(M[name].get('Plaid',[]))
        tube('Plaid',pts,np.linspace(.072,.044,len(pts)),20,basis=X)
        for fabric in M[name]['Plaid'][start:]:fabric[:,:,6:]*=4
        axle(cherry,pts[-1],pts[-1]-pts[-2],.046,.058,16)
        ball(ivory,pts[-1]+.045*X,.006,8,4)
        spin(name,Y,[(0,0),(.72,-5*s),(1.31,2*s),(2,0)])
    hook('Pin_L',(0,-.134,0),'Root')
    hook('Pin_R',(0,.136,0),'Root')

def Gate():
    new('Root')
    for s in (-1,1):
        box(wood,(-.084,s*.928,.842),(.192,.216,1.682),.018)
        for z in (1.555,.203):
            box(iron,(-.084,s*.928,z),(.207,.226,.069),.008)
            axle(gold,(.022,s*.928,z),X,.013,.013,8)
        box(um,(-.084,s*.928,1.667),(.254,.267,.082),.015)
        box(snow,(-.084,s*.928,1.737),(.268,.282,.112),.047)
    for y in (1.829,2.597):
        box(wood,(-.084,y,.697),(.16,.17,1.394),.01)
        box(snow,(-.084,y,1.416),(.2,.206,.104),.04)
        for z in [.21,1.264]:box(iron,(.019,y,z),(.068,.122,.061),.006)
    for z in [.264,1.198]:box(um,(-.107,1.787,z),(.081,1.646,.096),.006)
    for j in range(12):
        y=1.078+j*.133
        box(wood,(-.169,y,.705),(.054,.103,1.296),.009,shift=.12*j)
        box(snow,(-.169,y,1.368),(.075,.112,.059),.015)
    box(iron,(.137,-.915,.913),(.268,.098,.037),.005)
    box(iron,(.178,-.969,.945),(.027,.027,.093),.004)
    box(gold,(.263,-.915,.932),(.02,.104,.049),.005)
    for z in [.21,1.264]:
        box(iron,(.039,1.712,z),(.036,1.808,.035),.005)
    new('Leaf',(.124,0,.08),'Root')
    for i in range(-5,6):
        y=i*.157;h=1.322+.109*cos(y*3.86)
        box(wood,(.126,y,.096+h*.5),(.069,.152,h),.008,shift=i*.14)
        box(snow,(.126,y,h+.12),(.117,.158,.083),.032)
        for z in (.249,1.175):axle(gold,(.192,y,z),X,.015,.025,7)
    for z in (.249,1.175):
        box(um,(.171,0,z),(.042,1.736,.109),.008)
        box(snow,(.189,0,z+.064),(.038,1.728,.034),.013)
    bar(um,(.166,-.787,.306),(.166,.788,1.115),.102,.045,.009,B=Y)
    for y in (-.697,.68):
        axle(iron,(.119,y,.088),X,.088,.084,16)
        axle(gold,(.122,y,.088),X,.037,.106)
    axle(iron,(.19,-.559,.958),X,.058,.094)
    ring(iron,(.212,-.55,.751),X,.086,.014,19,7)
    axle(gold,(.19,-.55,.829),X,.027,.097)
    new('Latch',(.228,-.559,.958),'Leaf')
    box(iron,(.228,-.765,.958),(.033,.497,.046),.006)
    box(gold,(.228,-.916,.958),(.038,.098,.053),.005)
    axle(gold,(.249,-.559,.958),X,.029,.015,8)
    # The catch on the left post is below the bolt; the bolt lifts before travel.
    hook('Knock',(.25,-.917,.961),'Latch')
    hook('Grip',(.227,-.55,.681),'Leaf')
    spin('Latch',X,[(0,0),(.24,-26),(.41,-23),(1.97,-23),(2.21,0)])
    move('Leaf',[(0,(0,0,0)),(.4,(0,0,0)),(.63,(0,.166,0)),(1.69,(0,1.75,0)),(2,(0,1.83,0)),(2.21,(0,1.83,0))])

def Receiver():
    new('Root')
    box(um,(0,0,.137),(.151,.399,.241),.024)
    box(wood,(.012,0,.137),(.149,.392,.232),.017)
    box(jade,(.081,0,.137),(.027,.37,.208),.012)
    for side in (-1,1):
        for x in (-.046,.056):axle(rub,(x,.144*side,.012),Z,.014,.024,10)
    q=vec((.096,-.078,.139))
    axle(ash,q,X,.087,.009,24)
    ring(gold,q+.006*X,X,.085,.003,28,6)
    for i in range(-7,8):
        y=i*.01
        axle(braid,q+.007*X+y*Y,Z,.0028,2*sqrt(.081**2-y*y),6)
    box(gold,(.096,.089,.171),(.014,.139,.064),.006)
    box(iron,(.104,.089,.171),(.005,.129,.054),.002)
    for i in range(21):
        box(ivory,(.107,.034+i*.0055,.174),(.001,.001,.02 if i%5==0 else .009))
    for y in (.046,.133):
        for x,r,m in [(.103,.024,gold),(.118,.019,rub)]:
            axle(m,(x,y,.084),X,r,.018,18)
    ball(vio,(.099,.089,.084),.009,10,6)
    tube(leather,[(0,-.111,.256),(0,-.106,.302),(0,-.088,.318),(0,.088,.318),(0,.106,.302),(0,.111,.256)],.009,9,basis=X)
    q=vec((-.037,.161,.253))
    tube(steel,[q,q+.148*Y+.195*Z,q+.251*Y+.33*Z],[.006,.004,.002],8)
    ball(gold,q+.251*Y+.33*Z,.007,8,5)
    new('Needle',(.11,.089,.171),'Root')
    box(light,(.11,.089,.171),(.002,.003,.045))
    move('Needle',[(0,(0,0,0)),(.45,(0,.051,0)),(.62,(0,.024,0)),(1.23,(0,-.043,0)),(1.7,(0,0,0))])
    hook('Voice',(.11,-.079,.139),'Root')
    hook('Indicator',(.108,.089,.084),'Root')

def _leg(x,y,z):
    vals=vec([(0,.79),(.03,.93),(.084,.83),(.19,.62),(.66,.88),(.7,1),(.74,.87),(.77,1.12),(.84,1.07),(.86,.99),(1,1)])
    tube(um,[vec((x,y,u*z)) for u in vals[:,0]],.04*vals[:,1],12)
    for u,r in [(.09,.036),(.73,.042),(.85,.045)]:
        axle(gold,(x,y,z*u),Z,r,.013,12)

def Table():
    new('Root')
    for s in (-1,1):
        for t in (-1,1):_leg(s*.355,t*.736,.709)
        box(um,(.354*s,0,.65),(.069,1.547,.114),.009)
        box(um,(0,.735*s,.65),(.776,.067,.114),.009)
        box(gold,(.389*s,0,.618),(.008,1.539,.008))
    box(wood,(0,0,.734),(.92,1.68,.064),.018)
    box(ivory,(0,0,.768),(.92,.878,.004),.001)
    for s in (-1,1):
        y=s*.394
        box(cherry,(0,y,.7701),(.91,.018,.0002))
        box(thread,(0,y+s*.023,.7701),(.91,.006,.0002))
    for j in range(11):
        for s in (-1,1):
            box(jade,((j-5)*.084,s*.353,.7701),(.025,.025,.0002),0,[(.7071,.7071,0),(-.7071,.7071,0),Z])
    new('Hem',(.46,0,.768),'Root')
    box(ivory,(.462,0,.629),(.006,.878,.278),.001)
    for s in (-1,1):
        box(cherry,(.4651,.394*s,.629),(.0002,.018,.278))
        box(thread,(.4651,.417*s,.629),(.0002,.006,.278))
    box(cherry,(.4653,0,.536),(.0002,.788,.027))
    for i in range(-19,20):
        tube(chalk,[(.461,.022*i,.492),(.461,.022*i,.477),(.461,.022*i,.442)],[.005,.003,.009],6)
    spin('Hem',Y,[(0,0),(.31,-36),(.46,-40),(.95,-3),(1.21,-7),(1.46,0)])
    hook('Pull',(.464,.32,.49),'Hem')
    for k,c in [('Plate',(.34,-.18,.77)),('Cup',(-.136,.48,.766)),('Fork',(.278,.09,.77)),('Cards',(-.194,-.19,.77))]:hook(k,c,'Root')

def Chair():
    new('Root')
    for s in (-1,1):
        for t in (-1,1):_leg(s*.183,t*.196,.415)
        axle(um,(s*.183,0,.184),Y,.014,.395)
        axle(um,(0,.196*s,.159),X,.014,.382)
        bar(wood,(-.183,.196*s,.398),(-.267,.196*s,.994),.05,.048,.009)
        ball(um,(-.267,.196*s,.996),.036,12,7)
        ring(gold,(-.258,.196*s,.941),Z,.03,.004,12,6)
    box(wood,(0,0,.43),(.456,.482,.063),.022)
    box(jade,(.018,0,.467),(.366,.428,.059),.026)
    for i in range(-3,4):
        rod(um,(-.189,.048*i,.454),(-.252,.048*i,.895),.011,9)
    box(wood,(-.255,0,.902),(.061,.441,.112),.012)
    _star(vec((-.223,0,.904)),.046)
    hook('Seat',(.024,0,.497),'Root')
