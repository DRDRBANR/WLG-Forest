"""Small seamless yarn tiles and Irina's knitted, sixfold yoke motif."""
import io
import numpy as np
from PIL import Image

KNIT={'Wine','Plaid','Tartan','Pine','Rib','Graphite','SnowKnit','Hemlock'}
WEAVE={'Loden','Parka','Flannel','Twill','Night','Citrus','Jeans'}

def bake(mat, rgb):
    # Render a thread as a pair of spun fibres whose ends tuck under the next row.
    flake=mat=='SnowKnit'
    n=1024 if flake else 256
    y,x=(np.mgrid[0:n,0:n].astype('f')+.5)/n
    col,row=(x*(100 if flake else 24),y*(114 if flake else 28))
    rng=np.random.default_rng(243)
    v=row%1
    u=col%1-.5
    grain=rng.normal(0,.026,(n,n))
    if mat in KNIT:
        axis=np.abs(u)-(.096+.285*v)
        yarn=np.clip(1.-(axis/.246)**2,0,1)**.55
        lay=1.+.063*np.cos(2*np.pi*(axis*6-v*2))
        shade=.69+.46*yarn*lay+.044*np.cos(2*np.pi*v)+.031*np.cos(2*np.pi*col*.25)
        if mat=='Rib': shade*=1.+.15*np.cos(np.pi*col)
    else:
        row=2*(row+v*.025)
        shade=1.+.104*np.cos(2*np.pi*col)*np.sin(2*np.pi*row)+.067*np.cos(np.pi*(col+row))
    color=np.array(list(bytes.fromhex(rgb)),float)
    if flake:
        # Count stitches, not pixels. The star lives on the front panel only.
        X=(np.floor(col)+.5-50)*.64
        Y=(np.floor(row)+.5-57)*64/114
        a=np.remainder(np.arctan2(X,Y)+np.pi/6,np.pi/3)-np.pi/6
        r=np.hypot(X,Y)
        b=np.abs(np.sin(a)*r)
        h=np.cos(a)*r
        star=(b<.73)&(r<14.1)
        for k,w in [(4.6,2.1),(8.2,2.95),(11.4,1.56)]:
            star|=(np.abs(h-k-b*.89)<.73)&(b<w+.24)
        star|=(np.abs(h-4.1)<.46)
        tips=(np.abs(b-4.94)+np.abs(h-9.15)*.75<1.24)|(np.abs(h-15.56)+b<.76)
        color=np.where(star[:,:,None],[243,234,222],np.where(tips[:,:,None],[181,155,200],color))
    arr=color*(shade+grain)[:,:,None]
    out=io.BytesIO()
    Image.fromarray(np.uint8(np.clip(arr,0,255))).save(out,'PNG')
    return out.getvalue()

def mapping(mat,pos,uv):
    if mat=='SnowKnit':
        # No seam through the snowflake. Fold the rear onto the plain edge.
        x,y,z=pos.T
        return np.stack((.5+np.where(z>0,x,np.sign(x)*np.maximum(18.,abs(x)))/64,
                         .5+(107.-y)/64),axis=-1)
    return uv*np.array([4.,3.])
