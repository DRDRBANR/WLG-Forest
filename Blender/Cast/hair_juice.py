"""Close-cropped swept curls for Juice, sampled directly on his portrait mesh."""
import numpy as np
from numpy import sin, cos, pi


def make_hair(model):
    """Add the receding cut to the head joint, leaving all landmarks in place."""
    if model.woman or model.player:
        raise ValueError('This cut is fitted to the Juice portrait only')
    face, _, uv, *_ = model.pieces['Portrait'][0]
    # The original portrait atlas included a painted forelock. Extend its
    # clean forehead patch into the exposed corners of the same scalp.
    # No vertex, eye, scar or brow position changes.
    height = model.height
    y = (height-face[:,1])/.04+24.
    exposed = y < 259.
    x = uv[:,0]*1774.-462.
    u = np.clip((abs(x)-131.)/85.,0.,1.)
    clean = 208.+25.*u*u*(3.-2.*u)
    top = clean+(259.-clean)*(np.clip(y/259.,0.,1.)**(259./(259.-clean)))
    uv[exposed,1] = top[exposed]/887.
    blend=np.clip((310.-y)/83.,0.,1.)
    uv[:,0]-=np.sign(x)*np.maximum(abs(x)-185.,0.)*.83*blend**2*(3.-2.*blend)/1774.
    # Matching the topology created by Model.portrait() avoids fitting
    # curls to a sphere, especially near the flat temporal bone.
    rings = face.reshape(-1,152,3)[::-1]
    d = height-rings[:,0,1]
    def scalp(t,h):
        t,h = np.broadcast_arrays(t,np.maximum(h,.0001))
        w = (t*(152./(2.*pi)))%152.
        i = np.floor(w).astype(int)%152
        j = (i+1)%152
        b = np.clip(np.searchsorted(d,h),1,len(d)-1)
        f = ((h-d[b-1])/(d[b]-d[b-1]))[...,None]
        v = (w-np.floor(w))[...,None]
        return ((1.-f)*(rings[b-1,i]*(1.-v)+rings[b-1,j]*v)
                + f*(rings[b,i]*(1.-v)+rings[b,j]*v))

    def unit(v):
        return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-9)
    def frame(t,h):
        p = scalp(t,h)
        x = unit(scalp(t+.02,h)-scalp(t-.02,h))
        n = unit(np.cross(x,scalp(t,h-.06)-scalp(t,h+.06)))
        return p,x,np.cross(n,x),n
    def smooth(x):
        x = np.clip(x,0.,1.)
        return x*x*(3.-2.*x)

    # Concave front corners, a small off-centre forelock, close fades at
    # the temples and short sideburns in front of the spectacle arms.
    a = np.array([0.,.16,.30,.45,.60,.74,.85,.96,1.06,1.14,1.17,1.22,1.27,
                  1.32,1.405,1.54,1.70,1.86,2.1,2.48,2.87,pi])
    b = np.array([5.51,5.25,4.76,3.83,2.79,2.23,2.22,2.70,4.67,7.88,10.8,
                  13.82,17.07,18.3,15.1,14.05,15.38,20.8,23.5,24.47,24.95,24.8])
    def edge(t):
        theta = np.abs((t+pi)%(2*pi)-pi)
        return (np.interp(theta,a,b)+.16*sin(3.*t)-.14*sin(7.*t)
                +.072*sin(17.*t+1.6)+.041*cos(34.*t+.93))
    def body(t,h):
        high = 1.-smooth((h-2.7)/10.)
        return (.24+.48*high+(.033+.063*high)*cos(19.*t+1.43*h)
                +(.035+.048*high)*sin(11.*t-1.11*h))
    # A thin foundation follows the scalp. Bury its boundary to blend
    # the cut, flattening the crown into the first row of curls.
    t = np.linspace(-pi,pi,160,endpoint=False)[None,:]
    u = np.linspace(1.,.004,34)[:,None]
    h = (1.-np.cos(np.arccos(1.-edge(t)/16.)*u))*16.
    p,_,_,n = frame(t,h)
    f = smooth((1.-u)/.103)
    depth = (.62+(body(t,h)-.62)*smooth(h/.43))*f-.115*(1.-f)
    cap = p+n*depth[...,None]
    cap[-1,:,0] *= .02
    cap[-1,:,2] = .29+.02*(cap[-1,:,2]-.29)
    cap[-1,:,1] = height+.67
    model.surface('Espresso',cap,'head')

    rng = np.random.default_rng(202612)
    def curl(t,h,scale,turn,side,shade,offset=0.,flat=.70):
        p,x,y,n = frame(t,h)
        # Lift the crest of a short C- or S-shaped lock, fold it toward
        # the previous row and narrow it as it meets the scalp again.
        z = body(t,h)
        along = cos(turn)*x+sin(turn)*y
        across = -sin(turn)*x+cos(turn)*y
        wave = rng.uniform(.72,1.25)
        levels = np.array([
            [-1.34,.04,-.55,.09],[-.91,.37,-.06,.53],[-.15,.42,.18,.72],
            [.58,.16,.29,.64],[.89,-.39,.25,.46],[.63,-.83,.17,.27],[.18,-.93,.16,.11],
            [-.095,-.71,.13,.017]])
        xw,yw,dw,r = (levels*scale).T
        ys = side*wave*yw + offset
        short = smooth((h-3.1)/7.)
        xw *= 1.+short*.73
        ys *= 1.-short*.55
        dw -= short*(.24*scale+.04)
        if h>4.5:
            r *= 1.+.53*short
        path = (p+np.outer(xw,along)+np.outer(ys,across)
                +np.outer(z+dw-.041*(xw*xw+ys*ys),n))
        if h>5.:
            path = path[:7]
            r = r[:7]
            r[-1] = .025
            model.rope(shade,path,r,'head',n=8,samples=1,flat=flat,axis=n)
            ribbon=path+np.outer(r*(flat*.93),n)+np.outer(r*.24,across)
            model.rope('Silk' if shade=='Espresso' else 'Espresso',ribbon,
                       r*.116,'head',n=5,samples=1,flat=.78,axis=n)
        else:
            model.rope(shade,path,r,'head',n=9,samples=2,flat=flat,axis=n)
        if h<6. and scale>.91:
            ribbon=path+np.outer(r*(flat*.93),n)+np.outer(r*.24,across)
            model.rope('Silk' if shade=='Espresso' else 'Walnut',ribbon,
                       r*.19,'head',n=6,samples=2,flat=.74,axis=n)

    # Stagger the short rows into off-centre whorls. Reduce volume rapidly
    # towards the ears; the side silhouette should sit close to the skin.
    for band,(drop,count,size) in enumerate(((.25,8,1.22),(1.05,16,1.26),
                                              (2.12,22,1.18),(3.68,27,1.1),
                                              (5.62,31,.99),(7.7,35,.89),
                                              (9.6,41,.81),(11.54,46,.76),
                                              (13.47,49,.68),(15.5,48,.65),
                                              (17.75,46,.60),(20.1,42,.53),
                                              (22.58,40,.47))):
        for k in range(count):
            t = (k+.381*band+rng.uniform(-.29,.29))*2.*pi/count
            h = max(.08,drop+rng.uniform(-.34,.34))
            if h > edge(t)-size*.79:continue
            ang = .21+.6*sin(1.7*band+3*t)+rng.uniform(-.55,.55)
            if band>4:
                ang = .84+.19*cos(7*t)+rng.uniform(-.19,.19)
                if sin(t)<0.:ang=pi-ang
            tint = rng.choice(('Espresso','Silk','Walnut'),
                              p=(.74,.26,0.) if band>4 else (.42,.52,.06))
            curl(t,h,size*rng.uniform(.78,1.17),ang,rng.choice((-1,1)),tint,
                 flat=.66-.28*smooth((h-4.)/7.))
    # A few broken curls at the front sit just proud of the line.
    for t in (-.99,-.48,-.34,-.16,.014,.19,.28,.48,.72,1.06):
        curl(t,edge(t)-.44,rng.uniform(.75,.99),rng.uniform(-.35,.24),
             rng.choice((-1,1)),rng.choice(('Silk','Walnut','Espresso')))

    # Fine swept locks follow the entire lower contour. Both ends taper
    # into the scalp, including the short stubble behind the ears.
    for sign in (-1,1):
        for i in range(66):
            angle=sign*(1.056+.032*i+rng.uniform(-.008,.008))
            for layer in (0,1):
                length=rng.uniform(2.83,4.24)
                h=edge(angle)-2.54*layer+rng.uniform(-.44,.32)
                if h<6.:continue
                u=np.linspace(0.,1.,7)
                t=angle+sign*((u-.25)*.132+.023*sin(5.*u+i*.45))
                droop=h-length*u
                p,_,_,n=frame(t,droop)
                f=sin(pi*u)**.73
                p+=n*(body(t,droop)*.87-.2+.24*f)[:,None]
                model.rope('Espresso' if i%4 else 'Silk',p,.26*f+.017,
                           'head',n=6,samples=1,flat=.51,axis=n[0])
