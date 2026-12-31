"""Upper Lake • articulated exterior pieces. Metres, Z up. Signs face +X."""
from base import *

_powder=mat('OtSnow','eef6ff',0,.9)
_cold=mat('OtIndent','9db4cd',0,.92)
_ice=mat('OtIce','b0dce8',.07,.15)
_timber=mat('OtCedar','a57052',0,.73,'Ash.jpg')
_twine=mat('OtFlax','bd915d',0,.8)
_yellow=mat('OtHoney','f9b520',.03,.47)
_damp=mat('OtDamp','e8c34d',0,.9)
_jade=mat('OtPatina','126365',.43,.34)
_glow=mat('OtSignal','77ffc0',.03,.28,'',(.06,1.35,.61))
_silver=mat('OtRearview','bfdfed',.94,.09)
_trunk=mat('OtBark','654331',0,.85)
_needles=mat('OtPicea','145449',0,.83)
_shadow=mat('OtFirDeep','103836',0,.82)
_mint=mat('OtTips','377664',0,.76)
def _icicle(p,l):
    p=vec(p)
    tube(_ice,[p,p-Z*l*.31,p-Z*l],[.027,.017,.0018],6)
def _lamp(c,k=1.):
    c=vec(c)
    for dz,h,r,m in [(.02,.04,.109,iron),(.055,.04,.08,gold),(.17,.18,.066,light),(.279,.034,.104,iron),(.312,.035,.071,gold),(.34,.025,.038,iron)]:
        axle(m,c+Z*dz*k,Z,k*r,k*h,14)
    for a in range(4):
        t=pi*.5*a+.78
        axle(iron,c+k*(vec([cos(t),sin(t),0])*.076+Z*.16),Z,.006*k,.212*k,6)
    ball(_powder,c+Z*k*.325,(.087*k,.084*k,.034*k),10,5)
def _pier_lamp(c,k):
    """Fixed harbour light. Preserve the post footprint and the two lamp sockets."""
    def turn(mat,profile,n=24):
        z,r=vec(profile).T
        tube(mat,c+k*z[:,None]*Z,k*r,n,basis=X)

    turn(iron,[(0.,.101),(.008,.109),(.025,.109),(.032,.096),(.041,.089)])
    turn(gold,[(.023,.107),(.027,.109),(.032,.105),(.036,.090)])
    turn(iron,[(.036,.084),(.049,.085),(.061,.076),(.071,.064)])
    # Rounded amber chimney inside an open storm cage. The point light
    # at 1.35 m and the locator at 1.336 m both lie within the hot core.
    turn(light,[(.062,.043),(.074,.056),(.096,.065),(.126,.067),
                (.166,.063),(.205,.057),(.225,.053),(.241,.046),(.252,.038)])
    for h,r in ((.069,.071),(.238,.062)):
        turn(gold,[(h-.010,r-.008),(h-.006,r),(h+.002,r),(h+.006,r-.004)])
    for j in range(4):
        a=(j+.5)*pi/2
        out=X*cos(a)+Y*sin(a)
        rail=[c+k*(r*out+h*Z) for h,r in
              ((.036,.084),(.062,.089),(.096,.090),(.211,.081),(.252,.086))]
        tube(iron,rail,k*vec([.009,.006,.005,.005,.008]),8)
        for h,r in ((.039,.091),(.247,.086)):
            axle(gold,c+k*(r*out+h*Z),out,.008*k,.013*k,9)
        # Diagonal retainers sit outside the curved chimney, leaving
        # broad windows between them. Bright edge catches on the glass.
        t=np.linspace(0,1,9)[:,None]
        for s in (-1,1):
            u=a+pi*.5*t
            h=.147+s*(t-.5)*.136
            d=(.089-.008*(h-.079)/.136)*(np.cos(u)*X+np.sin(u)*Y)
            tube(gold,c+k*(d+h*Z),.0017*k,5,basis=Z)
        turn_dir=X*cos(a+.28)+Y*sin(a+.28)
        tube(_powder,[c+k*(turn_dir*r+Z*h) for h,r in
                      ((.106,.066),(.126,.067),(.166,.063),(.192,.059))],
             k*vec([.0008,.0018,.0015,.0006]),5)

    # Rolled eave, radial ventilation slots, uneven snow and a lifting eye.
    turn(iron,[(.242,.077),(.249,.105),(.258,.109),(.266,.105),(.286,.056)])
    turn(gold,[(.250,.106),(.254,.109),(.258,.109)])
    turn(iron,[(.278,.050),(.304,.049),(.309,.054),(.315,.046),(.321,.019)])
    for j in range(12):
        a=j*pi/6
        out=X*cos(a)+Y*sin(a)
        axle(gold,c+k*(out*.049+Z*.295),Z,.004*k,.019*k,6)
    turn(gold,[(.305,.050),(.308,.055),(.312,.054),(.315,.047)])
    angle=np.arange(32)*pi/16
    drift=1.+.037*np.sin(3*angle)+.023*np.cos(7*angle)
    rim=np.cos(angle[:,None])*X+np.sin(angle[:,None])*Y
    # Snow sits on the slope, stopping short of the vent.
    snow=[]
    for r,h in ((.094,.268),(.101,.273),(.092,.283),(.074,.292),(.052,.290),(.047,.285)):
        height=h+.004*np.sin(3*angle)+.002*np.cos(5*angle)
        snow.append(c+k*((r*drift)[:,None]*rim+height[:,None]*Z))
    snow=vec(snow)
    snow=np.concatenate((snow,snow[:,:1]),axis=1)
    n=unit(np.cross(np.gradient(snow,axis=1),np.gradient(snow,axis=0)))
    uv=np.stack(np.meshgrid(np.linspace(0,1,33),np.linspace(0,1,len(snow))),-1)
    grid(_powder,snow,n,uv)
    axle(gold,c+.321*k*Z,Z,.014*k,.013*k,12)
    ring(iron,c+.337*k*Z,Y,.018*k,.004*k,18,8)

def _strand(a,b,sag,n=24):
    t=np.linspace(0,1,n+1)[:,None]
    return (1-t)*vec(a)+t*vec(b)-4*t*(1-t)*sag*Z
def Pier():
    new('Root')
    for s in (-1,1):
        box(_timber,(0,.70*s,.23),(3.95,.19,.24),.012)
        for x in (-1.68,0,1.68):
            p=vec([x,s*.97,0])
            axle(_timber,p+.52*Z,Z,.104,1.33,14)
            axle(iron,p+.36*Z,Z,.11,.08,14)
            axle(iron,p+1.12*Z,Z,.11,.07,14)
            axle(gold,p+1.119*Z+.107*s*Y,Y,.019,.02,6)
            a=np.linspace(0,6*pi,38)
            tube(_twine,p+np.stack((.113*np.cos(a),.113*np.sin(a),.96+a*.0045),1),.012,6)
            if x==-1.68:
                _pier_lamp(p+1.176*Z,.94)
                hook('Lamp_'+('L' if s>0 else 'R'),p+1.336*Z,'Root')
            else:
                ball(_powder,p+1.183*Z,(.117,.12,.054),12,6)
        for lo,hi in [(-1.68,0),(0,1.68)]:
            tube(_twine,_strand((lo,.97*s,1.001),(hi,.97*s,1.001),.16),.017,8)
    for i in range(19):
        x=(i-9)*.209
        box(wood,(x,0,.39),(.202,1.79+.02*sin(i*9),.085),.009,[X,Y,Z],i*.084)
        for s in (-1,1):
            axle(iron,(x,.71*s,.433),Z,.013,.005,7)
            if i%4!=1:
                ball(_powder,(x,(.833-.07*cos(i*3+s))*s,.434),(.156,.124+.06*sin(i+s),.038+.017*cos(i)),10,5)
    for a in (-1.59,1.59):
        box(_timber,(a,0,.223),(.15,2.218,.16),.011)
        for s in (-1,1):axle(iron,(a,.973*s,.22),X,.025,.179,7)
    for i in range(6):_icicle((1.973,-.84+.065*i,.36),.144+.057*sin(17*i))
    # Swimmer's ring hangs outside the landward +X post.
    c=vec([1.873,-.97,.776])
    for i in range(8):
        ring(red if i%2==0 else ivory,c,X,.237,.062,7,10,i*pi/4,(i+1)*pi/4)
    for i in range(4):
        a=(i+.75)*pi/2
        e=cos(a)*Z-sin(a)*Y
        axle(_twine,c+e*.304,e,.013,.066,7)
    ring(_twine,c,X,.327,.009,36,6)
    tube(_twine,spline([(1.63,-.902,1.068),(1.853,-.937,1.114),(1.95,-.97,1.078),(1.921,-.977,.95),(1.78,-1.03,1.02)],3),.011,7)
    # Ice ladder over the far end.
    for y in (-.287,.287):
        tube(steel,spline([(-1.794,y,.43),(-1.796,y,.711),(-1.865,y,.778),(-2.011,y,.772),(-2.079,y,.743),(-2.096,y,.668),(-2.096,y,.548),(-2.096,y,.213),(-2.096,y,-.19)],4),.024,10,basis=Y)
        axle(iron,(-1.794,y,.449),Z,.049,.036)
    for z in (-.11,.1,.31):axle(steel,(-2.096,0,z),Y,.019,.574)
    hook('Keeper',(.24,.48,.434),'Root')
    hook('Lake',(-2.13,0,0),'Root')

def StartRope():
    new('Root')
    for s in (-1,1):
        y=s*1.14
        for z,r,h,m in [(.04,.159,.08,iron),(.127,.083,.1,gold),(.501,.057,.816,red),(.64,.066,.049,iron),(.925,.076,.087,_jade),(.978,.067,.027,gold)]:
            axle(m,(0,y,z),Z,r,h)
        for i in range(3):axle(ivory,(0,y,.252+.198*i),Z,.058,.081)
        ball(_powder,(0,y,.989),(.081,.081,.034),10,5)
        ring(gold,(.085,y,.652),Y,.045,.009,14,7)
        hook('Tie_'+('L' if s==1 else 'R'),(.093,y,.653),'Root')
    pivot=vec((.107,1.14,.65))
    new('Cord',pivot,'Root')
    path=_strand(pivot,(.107,-1.121,.65),.221,30)
    tube(red,path,.022,10)
    for v in range(1,29,4):
        tube(ivory,path[v:v+3],.023,10,False)
    for s in (-1,1):
        axle(iron,(.105,1.06*s,.63),unit(-.33*Z-s*Y),.034,.112)
        axle(gold,(.105,1.018*s,.616),unit(-.33*Z-s*Y),.035,.029)
    ring(steel,(.107,-1.101,.646),X,.049,.009,14,6)
    for i in (6,15,24):
        p=path[i]
        # Cloth tabs bound onto the safety rope.
        for sign in (-1,1):
            xyz=[p-.068*Y,p+.068*Y,p-.159*Z+.024*X]
            emit(_yellow if i!=15 else red,vec(xyz)+X*sign*.001,np.tile(X*sign,(3,1)),[[0,0],[1,0],[.5,1]],[[0,1,2]])
    hook('Release',path[-1],'Cord')
    spin('Cord',Z,[(0,0),(.14,3),(.48,76),(.72,87)])

def Arrow():
    new('Root')
    rng=np.random.default_rng(413)
    for ii,pts in enumerate([[(-.51,-.04,0),(-.38,-.025,0),(-.01,.018,0),(.26,.021,0),(.449,0,0)],[(.167,.229,0),(.292,.139,0),(.453,.005,0),(.296,-.106,0),(.132,-.184,0)]]):
        path=spline(pts,6)
        # One continuous irregular stain with a halo of little drops.
        for j in range(len(path)):
            path[j,2] += .003 + .0013 * sin(j*1.471)
        radii=.041+.004*np.sin(np.arange(len(path))*1.12)
        scale=vec((1,1,.21))
        tangent=unit(np.gradient(path,axis=0))
        side=unit(np.cross(Z,tangent))
        t=np.linspace(0,2*pi,13)[None,:,None]
        normals=side[:,None]*np.cos(t)+Z*np.sin(t)
        xyz=path[:,None]+normals*radii[:,None,None]*scale
        grid(_damp,xyz,normals/scale,np.stack(np.meshgrid(np.linspace(0,1,13),np.linspace(0,1,len(path))),2))
        for i,(x,y,z) in enumerate(path):
            r=rng.uniform(.036,.054)
            if i in (0,12,24):
                ball(_damp,(x,y,.003),[r*1.15,r,.0075],10,5)
            if rng.random()<.54:
                ball(_damp,(x+.036*rng.normal(),y+.049*rng.normal(),.004),(.012,.009,.006),8,4)
    for x,y,r in [(-.59,-.068,.022),(-.676,-.127,.011),(.146,.285,.015),(.077,-.199,.023),(.117,-.238,.01)]:
        ball(_damp,(x,y,.003),(r,r*.78,.006),8,4)

def Drift():
    new('Root')
    u,v=np.meshgrid(np.linspace(-1.,1.,47),np.linspace(-1.,1.,59))
    # Smooth square-to-disc map with a variable lip, no hard rectangular footprint.
    falloff=(u*u+v*v)*.5
    x=1.42*u*np.sqrt(1-.48*v*v)*(1+falloff*(.09*np.sin(v*8)+.06*np.cos(u*6)))
    y=1.82*v*np.sqrt(1-.48*u*u)*(1+falloff*.1*np.sin(u*6))
    def bank(x,y):
        d=(x/1.42)**2+(y/1.82)**2
        ridge=np.exp(-((x+.28-.22*np.sin(y*3))/.74)**2-((y-.14)/1.07)**2)*.53
        tongue=.39*np.exp(-((x-.29)/.81)**2-((y+.47)/.55)**2)
        curl=.28*np.exp(-((x-.23)/.53)**2-((y-.63)/.52)**2)
        dimple=.18*np.exp(-((x-.401)/.119)**2-((y+.11)/.146)**2)
        z=ridge+tongue+curl-dimple+.017*np.sin(10*y+3*x)*np.sin(x*5-y)
        return np.maximum(0,1-d)**2*z-.012-.082*np.maximum(0,d-.61)**2
    z=bank(x,y)
    dy=(bank(x,y+.005)-bank(x,y-.005))*100
    dx=(bank(x+.005,y)-bank(x-.005,y))*100
    grid(_powder,np.stack([x,y,z],2),np.stack([-dx,-dy,np.ones_like(z)],2),np.stack([.5+.5*u,.5+.5*v],2))
    hook('Mitten',(.401,-.11,float(bank(.401,-.11))+.021),'Root')
    hook('Knock',(.405,-.11,float(bank(.401,-.11))-.03),'Root')
    for i in range(17):
        a=2*pi*i/17
        x,y=.405+.117*cos(a),-.11+.132*sin(a)
        r=.016+.009*sin(i*3)
        ball(_powder,(x,y,bank(x,y)),(r,r,r*.79),7,4)

def Tracks():
    new('Root')
    # Seven impressions. The rim rises from the snow around each webbed foot.
    contour=vec([(-.036,0,0),(-.018,-.024,0),(.029,-.055,0),(.019,-.026,0),(.078,0,0),(.019,.026,0),(.029,.055,0),(-.018,.024,0)])
    for k in range(7):
        a=(-1)**k*(.22+.13*sin(k*2))
        o=vec([.189*(k-3),(-1)**k*.062+.023*sin(k*1.3),.001])
        m=contour@vec([[cos(a),sin(a),0],[-sin(a),cos(a),0],[0,0,1]])
        emit(_cold,[o]+list(o+m),np.tile(Z,(9,1)),[[.5,.5]]+list(m[:,:2]*5+.5),[(0,j+1,(j+1)%8+1) for j in range(8)])
        a=np.vstack([m,m[0]])
        p=vec([o+a,o+1.10*a+.007*Z,o+1.29*a-.003*Z])
        n=np.broadcast_to(Z,p.shape)
        grid(_powder,p,n,np.stack(np.meshgrid(np.linspace(0,1,9),[0,.5,1]),axis=2))
        ball(_cold,o-.046*X,(.009,.008,.003),7,4)

def Loop():
    new('Root')
    # Parallel tracks under a clockwork toy, slightly divergent on the exit.
    a=np.linspace(-.52,pi*2+.72,145)
    path=vec([np.cos(a),np.sin(a),0*a]).T
    r=.94+.073*np.sin(2*a)+.043*np.sin(a*4+.17)+np.maximum(-a,0)**2*.56+np.maximum(a-2*pi,0)**2*.68
    q=path*r[:,None]
    side=unit(np.cross(Z,np.gradient(q,axis=0)))
    for s in (-1,1):
        p=q+.033*s*side
        for lo,hi,m in [((-.017,0),(-.010,.007),_powder),((-.010,.007),(-.006,.002),_cold),((-.006,.002),(.006,.002),_cold),((.006,.002),(.01,.007),_cold),((.01,.007),(.017,0),_powder)]:
            pts=np.stack([p+i*side+j*Z for i,j in [lo,hi]],1)
            norm=unit((hi[0]-lo[0])*Z-(hi[1]-lo[1])*side)
            grid(m,pts,np.repeat(norm[:,None],2,axis=1),np.stack(np.meshgrid([0,1],a),2))
    hook('Rabbit',q[-1]+.002*Z,'Root')

def TwinGate():
    new('Root')
    for s in (-1,1):
        y=s*1.98
        box(_timber,(0,y,1.767),(.24,.25,3.535),.015)
        box(_jade,(0,y,.315),(.316,.31,.63),.027)
        for z in (.105,.56,.64,2.38,3.23):
            box(gold,(0,y,z),(.33,.321,.046),.011)
            axle(iron,(.168,y,z),X,.015,.019,6)
        for z in (.96,1.47,1.98):
            box(red,(0,y,z),(.263,.267,.205),.015)
            box(ivory,(0,y,z),(.265,.268,.078),.008)
        bar(wood,(0,y,2.45),(0,s*1.26,3.13),.163,.129,.01,B=X)
        _lamp((0,y,3.491),.95)
        for j in range(5):ball(_powder,(.12*cos(j*2.1),y+.16*sin(j*2.1),.012),(.156,.141,.07+.025*sin(j)),9,5)
        hook('Lane_'+('L' if s>0 else 'R'),(.276,s*.962,0),'Root')
    box(wood,(0,0,3.16),(.241,4.52,.32),.025)
    box(_jade,(0,0,3.35),(.46,4.64,.134),.018)
    box(_powder,(0,0,3.436),(.462,4.63,.085),.033)
    for i in range(-9,10):
        y=i*.23
        ball(_powder,(.077,y,3.465),(.164,.211,.079+.041*sin(2*i)),9,5)
        if abs(i)>5:_icicle((.213,y-.066,3.396),.17+.088*cos(i))
    box(iron,(.186,0,3.053),(.227,2.366,.761),.065)
    box(gold,(.294,0,3.055),(.045,2.31,.707),.018)
    box(_jade,(.323,0,3.055),(.064,2.263,.663),.019)
    badge('Тут можно только вдвоём',(.361,0,3.261),2.019,.203,Y,Z)
    for s in (-1,1):
        for i in range(3):
            y=(.562+i*.21)*s
            axle(iron,(.367,y,2.954),X,.09,.047,16)
            ring(gold,(.392,y,2.954),X,.078,.012,16,6)
            ball(_glow if s<0 else light,(.397,y,2.954),(.044,.067,.067),12,6)
    axle(steel,(.571,0,2.949),Y,.021,.822)
    for s in (-1,1):
        box(iron,(.466,s*.386,2.946),(.254,.048,.077),.013)
        axle(gold,(.57,s*.38,2.949),Y,.047,.079)
    c=vec([.566,0,2.949])
    new('Score',c,'Root')
    box(iron,c,(.058,.661,.354),.022)
    badge('1/2',c+X*.032,.63,.332,Y,Z,fg='#ffd384')
    badge('2/2',c-X*.032,.63,.332,Y,-Z,fg='#80ffc2')
    spin('Score',Y,[(0,0),(.691,0),(.88,-84),(1.084,-184),(1.155,-180)])
    hook('ScoreLight',c,'Root')
    for s in (1,-1):
        name='Lever_'+('L' if s>0 else 'R')
        c=vec([.34,s*1.861,.66 if s<0 else .449])
        new(name+'_Stand',c,'Root')
        box(_jade,c-.121*X,(.244,.165,.14),.021)
        axle(iron,c,Y,.101,.162,16)
        axle(gold,c,Y,.074,.181,14)
        axle(steel,c,Y,.041,.201,8)
        new(name,c,name+'_Stand')
        a=c+X*.159+Z*.274
        rod(steel,c,a,.024)
        axle(red,a,Y,.055,.246,14)
        for j in (-1,1):axle(gold,a+.12*Y*j,Y,.056,.025)
        hook(name,a,name)
        t=.19 if s<0 else .41
        spin(name,Y,[(0,0),(t,0),(t+.215,69),(t+.311,65)])

def LightSled():
    new('Root')
    for s in (-1,1):
        y=.133*s
        p=spline([(-.42,y,.057),(-.324,y,.026),(.058,y,.026),(.265,y,.031),(.386,y,.059),(.448,y,.152),(.418,y,.217),(.359,y,.227),(.322,y,.177)],3)
        p[:,2]=np.maximum(p[:,2],.026)
        tube(_jade,p,.023,12,basis=Y)
        tube(steel,p[:-7]-Z*.021,.005,7,basis=Y)
        tube(gold,p+Y*.022*s,.0033,6,basis=Y)
        for x in (-.208,.186):
            for j in (-1,1):
                a=vec((x+j*.054,y,.042));b=vec((x+j*.013,y,.16))
                rod(_jade,a,b,.012)
                rod(gold,a,a+.18*(b-a),.014)
            box(iron,(x,y,.156),(.117,.052,.025),.006)
            axle(gold,(x,s*.16,.157),Y,.012,.007,7)
        tube(_jade,spline([(0,y,.185),(-.123,y,.257),(-.265,y,.267),(-.331,y,.226),(-.33,y,.185)],3),.012,8)
        for x in (-.33,.012):axle(gold,(x,y,.188),Z,.018,.019)
    for i in range(-3,4):
        box(wood,(-.045,i*.046,.178),(.65-.007*i*i,.043,.027),.005,shift=.09*i)
        for x in (-.209,.181):axle(gold,(x,.046*i,.192),Z,.006,.003,6)
    for x in (-.21,.184):axle(iron,(x,0,.148),Y,.015,.299,10)
    box(_jade,(-.12,0,.197),(.245,.225,.02),.007)
    for i in range(4):box(leather,(-.21+i*.059,0,.228),(.061,.208,.051),.021,shift=i*.13)
    for j in range(3):box(wood,(-.302,0,.224+.037*j),(.019,.264,.031),.005,[X,Y,Z],j*.25)
    badge('1001',(-.315,0,.253),.165,.078,-Y,Z)
    axle(_jade,(.333,0,.172),Y,.014,.28)
    ring(gold,(.356,0,.172),Z,.028,.005)
    axle(iron,(.09,0,.196),Z,.035,.038)
    # Passenger stands on the cushion, feet 1 mm into the sheepskin.
    hook('Seat',(-.092,0,.254),'Root')
    hook('Tow',(.379,0,.171),'Root')
    for s in (-1,1):hook('Spray_'+('L' if s>0 else 'R'),(-.374,s*.133,.026),'Root')
    new('Steer',(.09,0,.199),'Root')
    axle(_jade,(.09,0,.241),Z,.015,.096)
    for s in (-1,1):
        a,b=vec([.025,.081*s,.302]),vec([.025,.137*s,.302])
        tube(steel,spline([(.09,0,.281),(.089,.043*s,.281),(.026,.078*s,.302),b],3),.008,9)
        rod(rub,a,b,.014,10)
        rod(gold,b,b+s*Y*.009,.015)
        hook('Hand_'+('L' if s>0 else 'R'),(a+b)*.5,'Steer')
    # A small secondary yoke under the large steering bar for the firefly.
    hook('Pilot',(-.021,0,.2525),'Steer')
    rod(steel,(.076,0,.269),(-.010,0,.269),.0032,8)
    axle(gold,(-.010,0,.269),Y,.0028,.061,9)
    for s in (-1,1):
        axle(rub,(-.010,.023*s,.269),Y,.0036,.013,8)
        hook('TinyHand_'+('L' if s>0 else 'R'),(-.010,.023*s,.269),'Steer')
    axle(gold,(.09,0,.286),Z,.021,.019)
    rod(iron,(.096,0,.272),(.164,0,.272),.012)
    _lamp((.163,0,.264),.492)
    hook('Glow',(.163,0,.35),'Steer')
    badge('1001',(.107,0,.238),.049,.023,Y,Z)
    spin('Steer',Z,[(0,0),(.31,-27),(.67,19),(.99,0)])

def Mirror():
    new('Root')
    ring(iron,(0,0,0),Y,.018,.0055)
    axle(gold,(0,-.013,.003),Y,.019,.005)
    tube(steel,spline([(0,0,.017),(.016,0,.095),(.043,.008,.158),(.044,.072,.191)],5),.007,10)
    c=vec([.044,.072,.191])
    ball(gold,c,(.017,.017,.017))
    new('Swivel',c,'Root')
    p=c+.021*X
    box(red,p,(.029,.186,.098),.013)
    box(iron,p+X*.013,(.014,.18,.091),.006)
    box(_silver,p+X*.019,(.004,.166,.079),.001)
    for s in (-1,1):axle(gold,p+X*.02+Y*.086*s,X,.003,.003,8)
    hook('RearCamera',p+X*.022,'Swivel')
    spin('Swivel',Z,[(0,0),(.272,-22),(.97,-22),(1.229,0)])

def Fork():
    new('Root')
    axle(_timber,(0,0,1.099),Z,.084,2.198,13)
    for z in (.177,.842,2.062):
        axle(iron,(0,0,z),Z,.093,.058)
        axle(gold,(.096,0,z),X,.018,.012,7)
    for i in range(7):
        a=2*pi*i/7
        ball(_powder,(.132*cos(a),.128*sin(a),.027),(.145,.147,.061+.034*sin(17*i)),11,5)
    _lamp(Z*2.18,.828)
    hook('Lamp',Z*2.319,'Root')
    for s,word,z,L in [(-1,'Домой',1.80,.932),(1,'Старый волок',1.389,1.184)]:
        c=vec([.116,s*(L/2-.133),z])
        box(wood,c,(.094,L,.294),.015)
        box(_powder,c+Z*.158,(.114,L-.008,.054),.019)
        for i in range(4):
            ball(_powder,c+Z*.179+Y*L*(i/4-.368),(.063,.151,.032+.014*cos(i*2)),10,5)
        tip=c+s*Y*(L/2-.025)
        for j in (-1,1):
            bar(wood,tip+j*Z*.135,tip+s*.18*Y,.092,.13,.009,X)
            bar(gold if s<0 else iron,tip+X*.051+Z*.104*j,tip+X*.051+s*.127*Y,.011,.036,.004,X)
        badge(word,c+X*.05+Y*s*.031,L-.172,.206,Y,Z,fg='#fff2c7',bg='#085354' if s<0 else '#722f25')
        for d in (-1,1):axle(iron,c+.05*X-s*Y*(L/2-.048)+Z*.081*d,X,.015,.019,7)
        _icicle(c+.054*X+.32*L*s*Y+.147*Z,.113)
        hook('Home' if s<0 else 'OldTrail',tip+s*Y*.186,'Root')

def BentFir():
    """Distinctive hooked silhouette. Pins split into groups for three passes."""
    new('Root')
    rng=np.random.default_rng(1001)
    def rand(a,b):return float(rng.uniform(a,b))
    profile=spline([(0,0,-.061),(-.006,-.076,.64),(-.076,-.464,1.43),(-.04,-.42,1.95),(.13,.129,2.52),(.11,.40,3.54),(-.06,.27,4.388),(.082,.496,5.016),(.14,.306,5.26)],6)
    radii=np.interp(profile[:,2],[0,.32,1.42,2.65,4.42,5.27],[.262,.18,.14,.123,.049,.008])
    tube(_trunk,profile,radii,13,basis=X)
    for i in range(7):
        a=2*pi*i/7
        r=vec([cos(a),sin(a),0])
        tube(_trunk,[r*.11+.423*Z,r*.24+.085*Z,r*.553-.034*Z],[.089,.115,.023],7)
        ball(_powder,.31*r+.026*Z,(.248,.233,.082+rand(.003,.051)),10,5)
    def spray(c,d,s,w,h,color):
        # A downward sweeping spine with a flared skirt and irregular upturned tip.
        cross=np.cross(Z,d)
        t=np.linspace(0,1,7)
        cs=np.cos(t*2*pi)[:,None]
        sn=np.sin(t*2*pi)[:,None]
        pts=[];ns=[]
        for i,k in enumerate([.13,.94,.675,.039]):
            pts.append(c+d*s*[0,.36,.78,1][i]+Z*h*[0,-.14,-.27,-.11][i]+k*(cs*w*cross+sn*h*Z))
            ns.append(unit(cs*cross+.76*sn*Z+d*[-.61,-.04,.28,.66][i]))
        grid(color,vec(pts),vec(ns),np.stack(np.meshgrid(t,[0,.36,.78,1]),2))
    for j in range(10):
        L=1.41-.108*j
        for i in range(6):
            a=2*pi*(i+.33*j+rand(-.16,.16))/6
            d=vec([cos(a),sin(a),0])
            z=1.84+.312*j+rand(-.11,.085)
            c=vec([np.interp(z,profile[:,2],p) for p in profile.T])
            l=L*rand(.78,1.11)
            cross=np.cross(Z,d)
            def branch(t):
                return c+l*(d*t+Z*(.71*t*t-.92*t+.038*t*j)+cross*.076*sin(5*t))
            spine=vec([branch(t) for t in (0,.23,.5,.75,1)])
            tube(_trunk,spine,l*vec([.038,.033,.026,.014,.003]),5,False,basis=cross)
            for k,t in enumerate((.17,.399,.612,.773)):
                for sign in (-1,1):
                    theta=rand(.35,.52)+.62*(1-t)
                    v=d*cos(theta)+cross*sign*sin(theta)
                    s=l*(.568-.358*t)*rand(.91,1.19)
                    p=branch(t)
                    spray(p,v,s,s*.235,s*.232,[_shadow,_needles,_needles,_mint][k])
                    if rand(0,1)<.39:
                        spray(p+Z*s*.147,v,s*.78,s*.208,s*.13,_powder)
            spray(branch(.739),d,l*.388,l*.074,l*.089,_needles)
            if i%2==0 or rand(0,1)>.38:
                tube(_powder,spine[1:]+Z*l*.068,l*vec([.074,.108,.069,.015]),6,False,basis=cross)
            if j<3 and i%3==0:_icicle(spine[-2],rand(.113,.17))
    for j in range(5):
        d=vec([cos(j*1.257),sin(j*1.257),0])
        spray(profile[-8]+Z*j*.052,d,.292-j*.023,.062,.105,_mint)
    # A long foreground branch doubles as a peg rail.
    twig=spline([(-.066,-.45,1.414),(.181,-.36,1.212),(.261,-.02,1.093),(.31,.43,1.029),(.43,.88,1.138),(.543,1.24,1.323)],5)
    tube(_trunk,twig,np.linspace(.087,.012,len(twig)),10,basis=X)
    tube(_powder,twig+np.linspace(.069,.014,len(twig))[:,None]*Z,np.linspace(.042,.012,len(twig)),7,False,basis=X)
    for n in (1,9,17,22):
        p=twig[n]
        v=unit(vec([-.72,.37,0]))
        rod(_trunk,p,p+v*.283,.012,6)
        for a in range(3):
            spray(p+v*.117,vec([cos(1.34+.7*a),sin(1.34+.7*a),0]),.286,.062,.058,_needles)
    for k,i in enumerate((16,18,6,8,10,12,14,20,22,24)):
        p=twig[i]
        name='Peg_%02d'%(k+1)
        new(name,p,'Root')
        a=rand(-.53,.39);axis=vec([0,sin(a),-cos(a)])
        b=np.cross(axis,X)
        r=.091-.079*i/(len(twig)-1)
        center=p+axis*(r+.041)
        for s in (-1,1):
            t=p+s*X*r*.88+axis*r*.16
            u=center+X*s*.009
            endp=center+axis*.077+s*X*.021
            bar(_yellow,t,u,.024,.016,.003,B=b)
            bar(_yellow,u,endp,.024,.016,.003,B=b)
        axle(iron,center,b,.012,.029,7)
        ring(steel,center,b,.012,.002,8,4)
        hook(name,p,name)
        if k:
            t=.66 if k==1 else 1.41+k*.077
            grow(name,[(0,.0001),(t,.0001),(t+.096,1.12),(t+.174,1)])

def MillSign():
    """Mill owner’s sawblade crest and a separate tack for the bot's flyer."""
    new('Root')
    box(_timber,(0,0,.948),(.143,.165,1.896),.014)
    for z in (.164,.238,1.04,1.137,1.806):
        box(iron,(0,0,z),(.15,.173,.042),.008)
        axle(gold,(.075,0,z),X,.014,.016,7)
    for s in (-1,1):
        bar(wood,(0,0,.987),(0,.414*s,1.409),.074,.089,.009,B=X)
        axle(iron,(.049,.229*s,1.219),X,.017,.024,7)
        ball(_powder,(0,.113*s,.009),(.162,.143,.078),9,5)
    axle(gold,(0,0,1.9),Z,.105,.055)
    ball(_powder,(0,0,1.927),(.119,.112,.059))
    c=vec([.122,0,1.479])
    for i in (-1,0,1):
        box(wood,c+Z*i*.122,(.1,1.078,.118),.01,shift=i*.19)
    for s in (-1,1):
        box(_timber,c+s*.171*Z+.057*X,(.042,1.09,.043),.007)
        box(_jade,c+Y*.503*s+.054*X,(.036,.051,.365),.006)
        for t in (1,-1):axle(gold,c+Y*.501*s+.078*X+t*.114*Z,X,.012,.014,7)
        bar(wood,c+.512*Y+s*.164*Z,c+.758*Y,.097,.117,.009,B=X)
        bar(_jade,c+.49*Y+s*.119*Z+.062*X,c+.682*Y+.062*X,.034,.045,.009,B=X)
    badge('ЛЕСОПИЛКА',c+.054*X+.13*Y,.659,.182,Y,Z)
    edge=c+.198*Z
    box(_powder,edge,(.159,1.11,.056),.022)
    for i in range(-4,5):ball(_powder,edge+Y*i*.11+Z*.022,(.075,.127,.048+.02*sin(4*i)),9,5)
    for y,h in ((-.335,.123),(-.274,.079),(.361,.154)):_icicle(edge+X*.078+Y*y,h)
    # Distinct geometry for the shop’s machined brass badge.
    p=c+.066*X-.349*Y
    axle(steel,p,X,.113,.025,24)
    ring(gold,p+X*.015,X,.092,.008,20,6)
    for i in range(16):
        a=i*pi/8
        u=Y*cos(a)+Z*sin(a)
        v=np.cross(X,u)
        bar(steel,p+.101*u,p+.135*u+.019*v,.017,.028,0,B=X)
    axle(_jade,p+.015*X,X,.053,.015,16)
    axle(gold,p+.026*X,X,.022,.018,7)
    a=c+.097*X+.139*Z+.123*Y
    axle(iron,a-.033*X,X,.007,.071,7)
    axle(gold,a+.003*X,X,.014,.012,9)
    hook('Ad',a,'Root')
    hook('Arrow',c+Y*.76,'Root')

def Call():
    """Turned walnut reed call. Mouth at -X, bell at +X. Origin at grip."""
    new('Root')
    def turning(m,course):
        # Profiles run from negative X towards the open bell.
        t=np.linspace(0,2*pi,25)
        c,s=np.cos(t)[:,None],np.sin(t)[:,None]
        u=Y*c+Z*s
        pts=[];norms=[]
        z=np.array([p[1] for p in course])
        x=np.array([p[0] for p in course])
        for (p,r),slope in zip(course,np.gradient(z,x)):
            pts.append(p*X+r*u)
            norms.append(unit(u-slope*X))
        grid(m,vec(pts),vec(norms),np.stack(np.meshgrid(t/(2*pi),x*4+.5),2))
    turning(_timber,[(-.075,.009),(-.073,.010),(-.069,.01),(-.065,.0094),(-.055,.0097),(-.047,.0123),(-.038,.017),(-.03,.019),(-.018,.0193),(-.01,.0188),(.002,.0165),(.011,.0166),(.016,.0178),(.021,.0178)])
    axle(iron,-.074*X,X,.0094,.004,20)
    axle(rub,-.0759*X,X,.0051,.0008,15)
    for x,r,d,color in [(-.045,.014,.003,gold),(-.038,.0176,.002,gold),(-.03,.0195,.0029,_jade),(-.027,.0196,.0012,gold),(-.012,.0193,.0013,gold),(.005,.0175,.009,_jade),(.014,.019,.005,gold),(.018,.0189,.006,iron)]:
        axle(color,X*x,X,r,d,24)
    turning(_jade,[(.02,.017),(.026,.0159),(.029,.0135),(.043,.012),(.053,.0148),(.064,.021),(.068,.0224)])
    for i in range(9):
        a=2*pi*i/9
        r=Y*cos(a)+Z*sin(a)
        p=X*(-.0194)+.019* r
        for sign in (-1,1):
            rod(_jade,p+sign*.004*X,p+.003*np.cross(r,X),.00071,6)
            rod(_jade,p+sign*.004*X,p-.003*np.cross(r,X),.00071,6)
        axle(gold,p,r,.00145,.0018,7)
    for x,r in [(.028,.0144),(.045,.01246),(.049,.01331),(.063,.02055),(.068,.0224)]:
        ring(gold,x*X,X,r,.00118,24,7)
    axle(rub,X*.054,X,.012,.003,18)
    # Inner bell normals point inward; the mouth stays genuinely open.
    t=np.linspace(0,2*pi,25)
    u=Y*np.cos(t[:,None])+Z*np.sin(t[:,None])
    pts=vec([X*.055+u*.012,X*.061+u*.016,X*.068+u*.02162])
    norms=unit(-u+.63*X)
    grid(iron,pts,np.tile(norms,(3,1,1)),np.stack(np.meshgrid(t/(2*pi),[0,.5,1]),2))
    # A spliced wrist loop, adjustable brass sleeve and loop knot.
    ring(gold,.005*X-.021*Z,Y,.0062,.0014,16,6)
    q=vec([.005,0,-.025])
    path=spline([q,q-.018*Z-.004*Y,q-.029*Z-.002*Y,(-.041,-.015,-.112),(-.042,-.008,-.15),(-.004,0,-.178),(.034,.009,-.156),(.039,.008,-.125),q-.032*Z+.003*Y,q-.015*Z+.004*Y,q],6)
    for side in (-1,1):
        arc=np.linspace(0,26*pi,len(path))
        along=unit(np.gradient(path,axis=0))
        left=unit(np.cross(along,Y))
        knots=left*np.sin(arc[:,None])+unit(np.cross(left,along))*np.cos(arc[:,None])
        tube(red if side==1 else _twine,path+side*.00132*knots,.00142,6,basis=Y)
    axle(gold,q-.028*Z,Z,.0079,.016)
    axle(iron,q-.028*Z,Z,.008,.003)
    hook('Mouth',-.076*X,'Root')
    hook('Signal',.069*X,'Root')
    hook('Loop',q,'Root')
