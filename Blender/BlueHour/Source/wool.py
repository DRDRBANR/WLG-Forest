"""Worsted merino knit. Original repeat from a parametrised yarn pair, a two-colour
Fair Isle chart and twisted thread relief. Run build_textures() to re-create maps.
Model inputs use millimetres. Chart coordinates are stitches, downward from crown.
"""
from base import *

def _surface(key,c,base,norm,rough):
    m=mat(key,c,0.,.99,base)
    NORMALS[m]=(norm,.84)
    ORM[m]=rough
    SHEEN[m]=([.25,.115,.085] if 'Knit' in key else [.325,.295,.25],.83)
    return m

knit=_surface('Wool_Knit','ffffff','Wool_Knit_BC.png','Wool_Knit_N.png','Wool_Knit_ORM.png')
fleece=_surface('Wool_Fleece','fff2d6','Wool_Fleece_BC.png','Wool_Fleece_N.png','Wool_Fleece_ORM.png')

def _write(title,c,height,r,radius):
    du=(np.roll(height,-1,1)-np.roll(height,1,1))*(radius*.5)
    dv=(np.roll(height,-1,0)-np.roll(height,1,0))*(radius*.5/.77)
    normal=unit(np.stack([-du,-dv,np.ones_like(du)],-1))
    r=np.rint(r*48.)/48.
    orm=np.stack((np.ones_like(r),r,np.ones_like(r)),axis=-1)
    for k,data in [('N',normal*.5+.5),('BC',c),('ORM',orm)]:
        im=Image.fromarray(np.uint8(np.clip(data*255+.5,0,255)))
        im.save(TEX/('Wool_'+title+'_'+k+'.png'),compress_level=6)

def build_textures():
    rng=np.random.default_rng(489201)
    def noise(h,w,nh,nw):
        # smooth periodic value noise from wrapping cubic neighbourhoods
        a=rng.standard_normal((nh,nw),dtype=np.float32)
        for dim,n in ((0,h),(1,w)):
            t=(np.arange(n,dtype=np.float32)+.5)*(a.shape[dim]/n)
            i=t.astype(np.int32)
            t=(t-i).astype(np.float32)
            t=(t*t*(3-2*t)).reshape((-1,1) if dim==0 else (1,-1))
            a=np.take(a,i,axis=dim,mode='wrap')*(1-t)+np.take(a,i+1,axis=dim,mode='wrap')*t
        return a
    res=40
    rows,columns=32,16
    h,w=res*rows,res*columns
    row,col=np.indices((h,w),dtype=np.float32)
    # A slight amount of hand tension irregularity prevents a rigid lattice.
    rnd=noise(h,w,h,w)
    coarse=noise(h,w,rows*2,columns*2)
    small=noise(h,w,h//4,w//4)
    x=(col+.5)/res+.025*coarse+.008*small
    y=(row+.5)/res+.038*noise(h,w,rows,columns*2)+.008*small
    i=np.floor(x).astype(np.int32);j=np.floor(y).astype(np.int32)
    dx=x-i.astype(np.float32)-.5
    dy=y-j.astype(np.float32)
    stripe=np.zeros((rows,columns),np.float32)
    chart=[
        '................',
        '................',
        '................',
        '....X.......X...',
        '................',
        '........X.......',
        '.....X..X..X....',
        'X.....X.X.X.....',
        '.X.....XXX.....X',
        '..X.XXXXXXXXX.X.',
        '.X.....XXX.....X',
        'X.....X.X.X.....',
        '.....X..X..X....',
        '........X.......',
        '................',
        'X...X...X...X...',
        '.X.X.X.X.X.X.X.X',
        '..X...X...X...X.',
    ]
    for index,pattern in enumerate(chart):stripe[index]=[1. if k=='X' else 0. for k in pattern]
    stripe[26:28]=1.
    stripe[30]=1.
    height=np.full_like(x,-1)
    color=np.zeros_like(x)
    shade=np.zeros_like(x)
    twist=np.zeros_like(x)
    # Volume at each texel is the top-most yarn segment. Each loop disappears
    # under the yarn on the next course, then emerges along the opposite wale.
    shadeByStitch=rng.normal(1,.038,(rows,columns)).astype(np.float32)
    for offset in (-1,0,1):
      t=dy-offset
      # local leg direction. Positive values go towards the selvedge.
      side=np.where(dx>=0,1.,-1.).astype(np.float32)
      mu=.332-.208*t+.016*np.sin(t*5.1)
      dist=(abs(dx)-mu)/1.04
      far=np.maximum(0,np.maximum(-t,t-1.))
      rr=.217+.012*np.sin((t+.19)*4.1)+.005*small
      arc=np.sqrt(np.clip(1.-(dist/rr)**2-(far/.21)**2,0,1))
      # Twist of a three-ply yarn and a second band of individual fibres.
      a=np.arcsin(np.clip(dist/rr,-1.,1.))
      along=t*1.18+dist*.22
      phase=along*(2*pi*1.23)*side+a*3.1+coarse*.19
      glow=np.sin(phase)
      fibres=np.cos(phase*4.8+.38*small)
      surface=.148*arc+.012*glow+.0042*fibres+.048*np.sin(t*3.53-.39)+.021*t
      lift=(surface>height)&(arc>0)
      height[lift]=surface[lift]
      code=(j+offset)%rows,i%columns
      color[lift]=stripe[code][lift]
      shade[lift]=(shadeByStitch[code]*(.64+.36*arc**.6+.058*glow+.046*fibres+.07*np.sin(t*3.53-.39)))[lift]
      twist[lift]=glow[lift]
    gap=height<-.5
    height[gap]=-.013+.009*coarse[gap]
    shade[gap]=.561+.072*coarse[gap]+.033*small[gap]
    color[gap]=stripe[j%rows,i%columns][gap]*.72
    # Surface lint, scattered dyed fibres and a light blend over the recesses.
    h0=height
    for k in [0,1]:
        h0=h0*.50+.25*np.roll(h0,1,k)+.25*np.roll(h0,-1,k)
    height=h0*.95+.05*height+.004*rnd+.006*small
    col0=vec([.707,.104,.155]).astype(np.float32)
    col1=vec([.965,.877,.722]).astype(np.float32)
    c=col0+color[:,:,None]*(col1-col0)
    c=c*(shade+.026*rnd+.033*small)[:,:,None]+np.clip(.038*small+.033*rnd+.017*coarse,0,.14)[:,:,None]
    _write('Knit',c,height,.88-.034*twist+.027*rnd+.025*small,res*.64)
    # Felted cream inner yarn for the bobble and the cut tassels.
    h=w=256
    a=noise(h,w,10,10)
    b=noise(h,w,43,43)
    c=noise(h,w,171,32)
    d=noise(h,w,223,218)
    yarn=.90+.036*a+.056*b+.047*c+.053*d
    _write('Fleece',np.repeat(yarn[:,:,None],3,2),a*.085+b*.027+c*.014+d*.007,.91+.032*d,17.)

def _turned(material,sections,n,stitches,warp=0,rib=0,phase=0,lateral=0.):
    # Open ring surfaces with hidden end runs tucked into the next garment.
    # Independently parameterised rows preserve correct stitch proportions.
    p=vec(sections)
    z,x,rx,ry,chart=[k[:,None] for k in p.T]
    a=np.linspace(0.,2*pi,n+1)[None,:]
    lift=warp*(np.cos(a+.15)+.28*np.sin(3*a-.5))
    f=np.sin(np.arange(len(sections))[:,None]*pi/(len(sections)-1))
    aa=a+(.12 if rib else .08)*f+.02*np.cos(a*3)*f
    radial=.52*np.sin(a*5+chart*.075)+.51*np.sin(a*8+chart*.032)
    if rib:
        aa=a+.036*f+.028*(z-z.min())/(z.max()-z.min())
        radial+=rib*np.cos(aa*42-1.5*f)*(f*.46+.54)
    else:
        radial+=.38*np.cos(aa*16+chart*.05)
    coords=np.stack([x+(rx+radial)*np.cos(aa),(ry+radial)*np.sin(aa),z+lift+.37*np.sin(4*aa)],axis=-1)
    coords[:,:,1]+=lateral
    coords[:,-1]=coords[:,0]
    du=np.roll(coords[:,:-1],-1,1)-np.roll(coords[:,:-1],1,1)
    norm=unit(np.cross(np.concatenate([du,du[:,0:1]],1),np.gradient(coords,axis=0)))
    uv=np.stack(np.broadcast_arrays((a/(2*pi)*stitches+phase)/16,chart/32),axis=2)
    grid(material,coords*.001,norm,uv)
    return coords,norm

def _tufts(c,origin,direction,length,width,seed):
    """Face-normal sheaves with close tapered tips and slight sideways curl."""
    rng=np.random.default_rng(seed)
    n=len(origin)
    f=unit(direction)
    u=unit(np.cross(f,rng.normal(size=f.shape)))
    v=unit(np.cross(f,u))
    # triangular section, smoothed normals sent out on either side of a curl
    a=np.arange(4)*2*pi/3
    radial=np.cos(a)[None,:,None]*u[:,None,:]+np.sin(a)[None,:,None]*v[:,None,:]
    b=origin+f*length[:,None]*.62+v*width[:,None]*.62
    e=origin+f*length[:,None]+u*width[:,None]*.47
    pts=np.stack([origin,b,e],1)
    dr=radial[:,None,:,:]*width[:,None,None,None]*np.array([.87,.62,.153])[None,:,None,None]
    xyz=pts[:,:,None,:]+dr
    normal=unit(radial[:,None,:,:]+f[:,None,None,:]*np.array([.03,.23,.53])[None,:,None,None])
    uv=np.stack(np.meshgrid(np.linspace(0.,.155,4),np.linspace(.61,.77,3)),-1)
    tex=uv[None,...]+np.stack([rng.uniform(0.,.66,n),rng.uniform(0.,.005,n)],-1)[:,None,None,:]
    k=(np.arange(n)*12)[:,None]+np.array([0,1,2,4,5,6])
    faces=np.concatenate((k[...,None]+[0,1,5],k[...,None]+[0,5,4]),axis=1)
    emit(c,xyz*.001,normal,tex,faces)

def _lint(p,n,count,seed):
    rng=np.random.default_rng(seed)
    i=rng.integers(1,len(p)-1,count)
    j=rng.integers(0,p.shape[1]-1,count)
    t=rng.uniform(size=(count,1))
    pos=(1-t)*p[i,j]+t*p[i,j+1]
    normal=(1-t)*n[i,j]+t*n[i,j+1]
    tangent=unit(np.cross(normal,rng.normal(size=normal.shape)))
    _tufts(knit,pos-.37*normal,.62*normal+tangent,rng.uniform(1.3,2.8,count),rng.uniform(.09,.21,count),seed+19)

def _bobble():
    rng=np.random.default_rng(659)
    o=vec((17,0,398))
    radii=vec((27.2,27.2,26.7))
    a,b=np.meshgrid(np.linspace(0.,2*pi,31),np.linspace(-pi/2,pi/2,17))
    normal=np.stack([np.cos(b)*np.cos(a),np.cos(b)*np.sin(a),np.sin(b)],-1)
    def tuft(n):
        x,y,z=n.T
        return 1.18*np.sin(x*9.7+z)*np.cos(y*8.4)+.82*np.sin(x*2.9-y*6.5+z*9.3)
    bob=o+normal*(radii-1.24+tuft(normal.reshape(-1,3)).reshape(a.shape)[:,:,None])
    grid(fleece,bob*.001,normal,np.stack([a/pi,b/pi+.5],-1))
    # Approximate hundreds of loose yarn ends by scattered tapered bundles.
    count=404
    t=np.arange(count)+.5
    z=1-2*t/count
    radius=np.sqrt(1.-z*z)
    a=t*pi*(3.-np.sqrt(5))
    n=np.stack([radius*np.cos(a),radius*np.sin(a),z],-1)
    begin=o+n*(radii-4.05+tuft(n)[:,None])
    direction=n+.39*rng.normal(size=n.shape)
    length=rng.uniform(4.5,7.4,count)
    width=rng.uniform(.61,1.56,count)
    _tufts(fleece,begin,direction,length,width,549)

def hat():
    new('Hat',(.066,0,.308),'Head')
    crown=_turned(knit,[
        (304,63,72,73,22.6),(313,61,82,82,21.3),(323,60,81,82,19.1),
        (329,59,80,81,17.4),(335,58,78.5,80,15.7),
        (343,56,75.6,77,13.6),(351,53,72.2,72.8,11.3),
        (359,49,66,66,8.9),(367,44,58,56.5,6.6),
        (375,38,49,46,4.1),(381,32,39,36,2.1),
        (386,26,26,24,1.0),(389,20,15,14,.45)],72,96,1.83,phase=8.5)
    cuff=_turned(knit,[
        (302,66,78,78,25.8),(303.3,66,85.7,85.5,25.22),
        (305.5,66,88,87.5,24.71),(310,65,88,87,23.33),
        (316,64,88,87,21.86),(322,63,87,86,20.28),
        (325.6,62,85,85,19.36),(326.9,62,81,81,18.76),
        (325.6,61,78,77,18.3)],168,84,2.2,1.74,.5)
    _lint(*crown,68,36)
    _lint(*cuff,58,738)
    new('Pom',(.027,0,.384),'Hat')
    _bobble()
    spin('Pom',Y,[(0,0),(.48,19),(.69,-16),(.86,11),(1.2,-4),(2.48,0)])

def _tail(centres,normal,phase):
    # Soft rounded rectangles following the scarf's drape, a knitted selvedge
    # and folded stripes. UVs travel along the length of the fabric.
    L=spline(centres,3)
    d=unit(np.gradient(L,axis=0))
    u=unit(np.cross(d,normal));w=unit(np.cross(u,d))
    v=np.linspace(0,1,len(L))
    tilt=.23*np.sin(v*3.6+phase)
    u=u*np.cos(tilt[:,None])+w*np.sin(tilt[:,None])
    w=unit(np.cross(u,d))
    dat=vec([[-14.8,7.2],[-9,7.5],[0,6.7],[9,7.3],[14.8,7.2],
         [17.4,5.4],[18,2.2],[18,-2.2],[17.4,-5.4],[14.8,-7.2],
         [9,-7.5],[0,-7.1],[-9,-7.5],[-14.8,-7.2],
         [-17.4,-5.4],[-18,-2.2],[-18,2.2],[-17.4,5.4],[-14.8,7.2]])
    wide=1+.095*np.cos(v*4.03+phase)
    p=L[:,None,:]+u[:,None,:]*dat[None,:,0,None]*wide[:,None,None]+w[:,None,:]*dat[None,:,1,None]
    D=np.roll(p[:,:-1],-1,axis=1)-np.roll(p[:,:-1],1,axis=1)
    nr=unit(np.cross(np.concatenate([D,D[:,:1]],axis=1),np.gradient(p,axis=0)))
    if np.dot(nr[0,1],w[0])<0:nr=-nr
    dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(dat,axis=0),axis=1))]
    s=dist/5.25+1.1
    t=np.interp(v,[0,.19,.69,1],[18.44,20.26,25.7,31.69])
    grid(knit,p*.001,nr,np.stack(np.meshgrid(s/16,t/32),axis=2))
    # Tucked terminal hem. The chart lies entirely within the garnet row.
    ringp=p[-1,:-1]
    uv=np.stack([dat[:-1,0]/85+.42,dat[:-1,1]/175+.714],-1)
    emit(knit,np.vstack([L[-1],ringp])*.001,np.tile(d[-1],(len(ringp)+1,1)),np.vstack([(.42,.714),uv]),[(0,i+1,(i+1)%len(ringp)+1) for i in range(len(ringp))])
    # 6 twisted tassels, bound to the selvedge.
    for i in range(6):
        mid=L[-1]+(i-2.5)*5.8*u[-1]
        h=12+2.43*cos(i*5.38+phase)
        for j in (0,1):
            T=np.linspace(0,1,6)
            a=T*4.53+j*pi
            tail=mid+(d[-1]+(i-2.5)*.061*u[-1])[None,:]*(T[:,None]*h-1)
            tail+=1.23*(u[-1][None,:]*np.cos(a[:,None])+w[-1][None,:]*np.sin(a[:,None]))
            axis=unit(np.gradient(tail,axis=0));b=unit(np.cross(axis,w[-1]));c=np.cross(axis,b)
            angle=np.linspace(0,2*pi,6)[None,:,None]
            n2=b[:,None,:]*np.cos(angle)+c[:,None,:]*np.sin(angle)
            q=tail[:,None,:]+n2*vec([1.69,1.4,1.46,1.5,1.21,.34])[:,None,None]
            gri=np.stack(np.meshgrid(np.linspace(.12,.26,6),np.linspace(.64,.762,len(tail))),-1)
            grid(knit,q*.001,n2,gri)

def scarf():
    new('Scarf',(.048,0,.214),'Root')
    wrap=_turned(knit,[
        (183,55,51,62,31.72),(185,53,64,71,31.17),
        (189,51,73,79,30.46),(193,51,78,82,29.12),
        (197,51,80,83,27.94),(201,51,80,83,26.73),
        (204,51,79,82,25.9),(208,51,77.8,81,24.92),
        (211,51,80,83,23.67),(217,51,79,82,21.88),
        (223,52,74,77,19.93),(227,53,65,70,19.31),
        (229,53,54,60,18.7)],52,86,2.52,phase=.5)
    _lint(*wrap,57,776)
    # A small rolled knot at the neck.
    _turned(knit,[
        (183,104,10,9,25.66),(188,105,20,18,24.7),
        (197,104,26,24,23.23),(208,103,28,27,21.77),
        (217,101,24,23,20.1),(225,97,16,15,19.17),
        (228,97,2,2,18.85)],24,27,1.32,lateral=-60.)
    new('Scarf_Tip',(.099,-.059,.204),'Scarf')
    _tail([(105,-53,205),(123,-44,192),(139,-37,174),(145,-33,150),(147,-31,126)],vec([.98,-.32,.11]),.21)
    _tail([(102,-61,206),(107,-73,194),(113,-84,177),(114,-92,158),(108,-97,136)],vec([.68,-.88,.14]),1.76)
    spin('Scarf_Tip',Y,[(0,0),(.92,-7),(1.73,3),(2.48,0)])

if __name__=='__main__':
    build_textures()
