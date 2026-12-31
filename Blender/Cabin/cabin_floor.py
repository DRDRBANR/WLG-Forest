"""Rebuild T_Cabin_Floor.png offline. All values are sRGB, no external art."""
from pathlib import Path
import numpy as np
from PIL import Image


def boards(rng):
    # Eight separate strips. Leave 6 texels each side for the bevels and mips.
    y,x=np.mgrid[:64,:1024].astype(np.float32)
    planks=[]
    for i in range(8):
        knots=np.zeros_like(x)
        fibres=y+2.6*np.sin(x*.014+i)+1.4*np.sin(y*.08+x*.021)+.4*np.cos(y*.25+x*.053)
        for j in range(3):
            u=(x-rng.uniform(76,952))/rng.uniform(20,38)
            v=(y-rng.uniform(-6,69))/rng.uniform(7,12)
            r=np.hypot(u,v)
            fibres+=14*v*np.exp(-.6*r*r)
            knots+=-55*np.exp(-5*r*r)+13*np.cos(21*r)*np.exp(-1.3*r*r)
        wave=3.1*np.sin(x*.0074+i)+2*np.cos(y*.08+x*.0063)
        ring=1.28*fibres+wave
        shade=knots+8*np.sin(.41*fibres+wave)+3.6*np.sin(ring)-11*np.maximum(np.cos(ring),0)**5
        shade+=rng.normal(0,3.8,x.shape)+2.7*np.sin(3.2*fibres)+5*np.cos(fibres*.15)
        shade-=10*np.exp(-np.minimum(y,63-y)*.15)
        planks.append(np.array([155,103,67])+rng.uniform(-12,10)+shade[...,None]*[1.,.85,.61])
    return np.vstack(planks)


def wool(rng):
    # Hand-woven runner. Stepped lozenges, eight-point stars, braided guards.
    y,x=np.mgrid[:512,:1024]
    cloth=np.full((512,1024,3),[142.,48.,40.])
    flax,ink,gold,rust=[231,198,144],[41,76,76],[207,135,66],[118,42,37]
    u=(x-512)//3*3+1.5
    v=(y-256)//3*3+1.5
    edge=np.minimum(504-np.abs(u),248-np.abs(v))
    cloth[edge<66]=gold
    cloth[edge<59]=ink
    cloth[edge<23]=flax
    cloth[edge<17]=rust
    cloth[edge<8]=ink
    band=np.where(504-np.abs(u)<248-np.abs(v),v,u)
    zig=np.abs((band+24)%48-24)
    cloth[(edge>26)&(edge<57)&(np.abs(edge-28-zig)<4)]=gold
    cloth[(edge>26)&(edge<57)&(np.abs(edge-54+zig)<4)]=flax
    cloth[(edge>71)&(edge<79)]=ink
    # Four medallions. The small diamonds in the valleys tie into the border.
    a,b=np.abs((u+212)%212-106),np.abs(v)
    centre=edge>81
    d=a+.56*b
    for r,c in ((101,gold),(93,flax),(87,ink),(76,rust),(70,ink)):
        cloth[centre&(d<r)]=c
    for r,c in ((50,gold),(43,flax),(27,rust),(12,gold)):
        star=np.minimum(np.maximum(a,b*.78),.71*(a+b*.78))
        cloth[centre&(star<r)]=c
    for r,c in ((36,ink),(27,gold),(18,rust),(9,flax)):
        cloth[centre&((106-a)+abs(b-112)*.64<r)]=c
    thread=8*np.sin(2.1*y)+5*np.cos(1.7*x)*np.sin(.71*y)+rng.normal(0,6,x.shape)
    thread+=rng.normal(0,3,(512,1))+3*np.sin(.043*y+.007*x)
    return cloth+thread[...,None]


def make(where):
    rng=np.random.default_rng(4318)
    image=np.vstack((boards(rng),wool(rng)))
    Image.fromarray(np.clip(image,0,255).astype(np.uint8)).save(where)


if __name__=='__main__':
    make(Path(__file__).with_name('T_Cabin_Floor.png'))
