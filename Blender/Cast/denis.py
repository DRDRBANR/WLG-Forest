"""Denis. The portrait uses a separate 1254 px square albedo.
The skull and fade share section curves. Landmark heights are in atlas pixels.
"""
import numpy as np
from numpy import pi, cos, sin, exp

if __package__:
    from .build_cast import curve, smooth, unit, V
else:
    from build_cast import curve, smooth, unit, V

# Row, half-width, front, back. The lower sections tuck under the mandible.
PROFILE = [
    (60, 6, -58, -69), (90, 153, 94, -228), (145, 251, 193, -306),
    (219, 321, 271, -377), (305, 366, 327, -417), (403, 377, 343, -438),
    (501, 374, 342, -442), (575, 363, 320, -430), (660, 358, 322, -414),
    (740, 350, 332, -385), (823, 339, 337, -320), (906, 324, 348, -233),
    (978, 302, 345, -142), (1036, 279, 334, -64), (1093, 224, 341, 39),
    (1141, 154, 336, 125), (1180, 87, 292, 192), (1200, 9, 247, 235)]
SECTIONS = curve(PROFILE, 10)
SCALE = .0292


def skull(px, t):
    w, near, far = [np.interp(px, SECTIONS[:, 0], a) for a in SECTIONS.T[1:]]
    return (w*sin(t), (near+far)*.5+(near-far)*.5*cos(t))


def make_head(m):
    # A full round cranium supports the silhouette in the radio turn.
    px = SECTIONS[::-1, 0, None]
    angle = np.arange(184)*(2*pi/184.)
    x, z = skull(px, angle)
    row = px+0*x
    def bulge(a, b, w, h):
        return exp(-((x-a)/w)**2-((px-b)/h)**2)
    def both(a, b, w, h):
        return bulge(a,b,w,h)+bulge(-a,b,w,h)
    relief = (23*both(195,716,128,95) - 25*both(165,598,110,58)
              + 32*both(162,600,67,39) + 22*both(149,510,106,38)
              + 40*bulge(0,648,52,124) + 58*bulge(0,747,54,112)
              + 66*bulge(0,801,61,44) + 30*both(70,812,37,29)
              - 19*both(46,827,25,14) - 10*bulge(0,869,18,34)
              + 20*bulge(0,923,100,23) + 19*bulge(0,959,87,21)
              - 10*bulge(0,942,138,9) - 14*both(143,935,28,21)
              + 19*bulge(0,1095,99,69))
    z += relief*smooth(cos(angle)*2)
    h = m.height - (row-60.)*SCALE
    pos = np.stack((x*SCALE, h, z*SCALE+1.6), axis=-1)
    # The ears on the original painting are replaced by actual ear geometry.
    # Hold the last strip of cheek colour round the back of the jaw.
    u = 649+x*.993 - 21*(1.-cos(angle))
    outer = smooth((.56-cos(angle))/.68)
    border = np.interp(row,[60,470,610,802,956,1070,1164,1200],
                       [338,316,307,292,253,195,84,20])
    near_ear=629+np.sign(x)*(np.maximum(border,244)-27.*smooth(-cos(angle)*2))
    u = u*(1-outer)+near_ear*outer
    v = np.maximum(row, 125)
    v = v*(1.-outer)+np.minimum(row, 810.+.23*(row-795))*outer
    nape=smooth((-cos(angle)-.05)/.40)
    u = u*(1.-nape)+(629.+np.sign(x)*(251.-16.*np.abs(sin(angle))))*nape
    v = v*(1.-nape)+(750.+(row-814.)*.26)*nape
    uv = np.stack((u,v),axis=-1)/1254.
    m.surface('Portrait',pos,(smooth((row-930)/105)*smooth(cos(angle)*2.1),
                                [(0.,'head'),(1.,'jaw')]),uv)
    m.lathe('Skin',[(135,7.8,7.8,-1.),(141,7.,7.,-1.),(148,6.56,6.3,-1.),
                    (153,6.51,6.5,-1.),(159,6.9,6.6,-1.)],
            [(139,'spine_05'),(144,'neck_01'),(148,'neck_02'),(156,'head')])
    for s, side in ((-1,'r'),(1,'l')):
        m.joint('eye_'+side,'head',(s*4.74,165.23,9.82))
        center=V(s*10.51,163.7,1.02)
        m.oval('Skin',center,(2.25,4.12,1.54),'head',24,18)
        m.oval('Lip',center+V(s*.58,.17,1.1),(1.32,2.77,.62),'head')
        for w,dx,dz,dy in ((.35,.93,1.38,.2),(.18,.58,1.67,.02)):
            path=[center+V(s*(dx+.96*sin(t)),dy+2.99*cos(t),dz-.26*sin(t))
                  for t in np.linspace(-1.11,2.65,11)]
            m.rope('Skin',path,[.05,w,w,w,w,w,w,w,.71*w,.45*w,.04],'head',8,2)
    quiff(m)


def quiff(m):
    rng = np.random.default_rng(1284)
    h = m.height
    def border(a):
        u = np.abs(a)
        return (np.interp(u, [0,.38,.72,.91,1.07,1.16,1.25,1.43,1.75,2.18,2.67,pi],
                          [236,229,243,302,423,472,577,540,533,758,850,860])
                + 6*sin(a*12)+4*sin(a*5))
    def cap(t,r,fluff=0.):
        px = 60+(border(t)-60)*r
        x,z=skull(px,t)
        # Combed up and back. The cropped sides are nearly flush to the scalp.
        height=h-SCALE*(px-60)
        s=smooth((cos(t)+.05)/.7)*smooth((px-60)/130)
        volume=(1.-smooth((px-87)/194.))*(1.+.14*sin(3*t)*r)
        radius=.098+.45*volume+fluff
        return np.stack((x*SCALE+sin(t)*radius+volume*.59,
                         height+.03+1.68*volume+fluff*.25,
                         z*SCALE+1.6+cos(t)*radius+.51*s),axis=-1)
    theta=np.linspace(-pi,pi,160,endpoint=False)
    r=np.linspace(1.,.002,47)[:,None]
    grid=cap(theta,r)
    # Reuse a narrow patch of the painted temple, running continuously
    # from light stubble at the lower edge to dark hair on the crown.
    u=266.+sin(3*theta+1.8*r)*6.+3*sin(7*theta)
    v=211.+r*206+6*sin(theta*3)
    m.surface('Portrait',grid,'head',np.stack((u,v),axis=-1)/1254.)
    for s in (-1,1):
        for j in range(192):
            a=s*(.83+2.31*(j+rng.random()*.45)/192)
            r=rng.uniform(.62,1.02)
            t=np.linspace(a,a+s*rng.uniform(.085,.245),7)
            path=cap(t,np.linspace(r,max(.1,r-.41),7),.018)
            m.rope('Coffee' if j%5 else 'Fade',path,
                   [.004,.035,.063,.078,.073,.04,.005],'head',5,1,.47)
    # Tapered ridges follow an asymmetric swept crest, with individual tips.
    def lock(i,n,tier):
        a=(i/(n-1)-.5)*2.01 + rng.uniform(-.041,.041)
        p=cap(a,np.asarray(1.0))
        x,y,z=p
        side=abs(a)
        w=(1.09 if not tier else .68)*rng.uniform(.73,1.12)
        shift=(1.54+.77*sin(2.6*a)+rng.uniform(-.5,.57))*(1-side**3) - .65*a**3
        high=h+2.47-5.48*side**2+rng.uniform(-.73,.54)-tier*.32
        back=3.12*side**2+rng.uniform(-.5,.57)
        curve3=[(x-.25,y-.12,z-.28),(x+.09,y+.69,z+.22),
                (x+shift*.33,y+1.89,z+.25),
                (x+shift*.91,high-1.52,8.29-back),
                (x+shift,high,5.31-back),
                (x+shift*.53,high-1.12,1.8-back),
                (x*.80,high-3.1,-3.0-back),
                (x*.77,high-6.2,-6.42-back)]
        color=('Cocoa','Coffee','Espresso','Coffee')[i%4]
        sizes=w*V(.008,.53,.85,1.07,1.14,.97,.54,.009)
        m.rope(color,curve3,sizes,'head',10,3,.75)
        for k in (-2,-1,0,1,2):
            verts=[]
            for j,b in enumerate(curve3):
                outward=V(.35*a,min(1.,max(.02,(j-1)*.31)),max(-.71,1.41-.339*j))
                verts.append(V(*b)+outward*sizes[j]*(.86-.028*k*k)+V(k*.247*w+.09*sin(j*1.6+i),0.,0.))
            tip=.059 if k else .093
            m.rope(('Toffee','Coffee','Espresso','Coffee')[(i+k)%4],verts,
                   tip*V(.05,.46,.85,.96,1.,.65,.43,.01),'head',5,3,.64)
    for layer,count in enumerate((16,12)):
        for i in range(count):
            lock(i,count,layer)
    # Short flyaways make a broken, brushed-up outline against rim light.
    for i in range(42):
        a=rng.uniform(-.79,.96)
        x,y,z=cap(a,np.asarray(.968))
        top=h+3.41-5.49*a*a+rng.uniform(-.8,.83)
        shift=rng.uniform(.38,2.1)*(1.-abs(a)**2)
        m.rope('Coffee' if i%4 else 'Cocoa',
               [(x,y,z),(x+.21,y+1.82,z+.25),(x+shift*.69,top-2.26,9.-3*a*a),
                (x+shift,top-.49,7.-2*a*a),(x+shift+.4,top,5.4-2*a*a)],
               [.01,.12,.17,.114,.008],'head',6,3,.57)
