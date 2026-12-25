"""Porch decorations for the original WLG cabin. Run with Python 3.9+."""
import json
from math import sin, cos, tau, hypot, dist
from random import Random
import struct
from generate import C, OUT, COLORS, Mesh, cross, sub, dot, glb, ground, dist as path_distance
from check import read

GOLD='Gilt'
RED='Cranberry'
TREE=(-108.07,-41.90)
RNG_SEED=121225


def add(p,x=0,y=0,z=0):
    return p[0]+x,p[1]+y,p[2]+z


def bead(g,k,p,r,n=6,m=4,scale=(1,1,1)):
    """Small faceted ellipsoid with true poles and outward winding."""
    x,y,z=p
    a,b,c=(v*r for v in scale)
    rings=[]
    for i in range(1,m):
        t=tau*(i/m-.5)*.5
        row=[(x+a*cos(t)*cos(j*tau/n),y+b*cos(t)*sin(j*tau/n),z+c*sin(t))
             for j in range(n)]
        if rings:
            prev=rings[-1]
            for j in range(n):
                g.quad(k,prev[j-1],prev[j],row[j],row[j-1])
        rings.append(row)
    for j in range(n):
        g.tri(k,rings[0][j],rings[0][j-1],(x,y,z-c))
        g.tri(k,rings[-1][j-1],rings[-1][j],(x,y,z+c))


def leaf(g,start,end,side,h,k='PineNeedles',snow=False):
    """Fold a branch around a central rib and tint its upper facets."""
    mid=tuple(.46*a+.54*b for a,b in zip(start,end))
    ring=[start,add(mid,*(-v for v in side)),end,add(mid,*side)]
    if dot(cross(sub(end,start),side),h)<0:
        ring.reverse()
    for i,b in enumerate(ring):
        g.tri('FreshSnow' if snow else k,ring[i-1],b,add(mid,*h))
        g.tri(k,b,ring[i-1],add(mid,*(-v for v in h)))


def bow(g,p,s=1.):
    # Deep burgundy folds, brighter silk creases and forked ribbon ends.
    def pt(x,y,z):
        return add(p,s*x,s*y,s*z)
    for d in (-1,1):
        a,b=pt(.02,.022*d,.023),pt(.02,.022*d,-.021)
        c,e=pt(.001,.144*d,.076),pt(.004,.164*d,-.055)
        apex=pt(.075,.106*d,.007)
        edge=[a,b,e,c]
        if d<0:
            edge.reverse()
        for i,v in enumerate(edge):
            g.tri('Ribbon' if i%2 else RED,edge[i-1],v,apex)
            g.tri(RED,v,edge[i-1],pt(-.028,.105*d,0))
        left,right=pt(.006,d*.009,-.005),pt(.004,d*.07,-.009)
        q,r,t=pt(.022,d*.048,-.193),pt(.02,d*.09,-.146),pt(.002,d*.128,-.18)
        for u,v,w in ((left,q,r),(left,r,right),(right,r,t)):
            g.tri(RED,u,v,w)
            g.tri(RED,w,v,u)
    bead(g,'Ribbon',pt(.052,0,0),s*.044,8,4,scale=(.75,1,1))
    bead(g,GOLD,pt(.086,0,0),s*.017,6,3)


def wreath(g,rng):
    # The window in the door begins at 1.67 m. Keep the top beneath it.
    def pos(t,r=.274,dx=0):
        return (dx,r*cos(t),r*sin(t))
    for j in range(36):
        a=tau*j/36
        g.rod('PineNeedles',pos(a),pos(a+tau/36),.061,.063,5,False)
        for side in (-1,1):
            t=a+.29
            p=pos(a,.269,.006)
            q=pos(t,.28+side*rng.uniform(.072,.106),rng.uniform(.047,.097))
            spread=(0,.034*cos(a),.034*sin(a))
            leaf(g,p,q,spread,(.031,0,0),'PineNeedles' if j%3 else 'SilverFir')
        if j%3==0:
            bead(g,'Lamp',pos(a,.272,.091),.024)
        if j%6==1:
            for k in range(3):
                bead(g,RED if k<2 else GOLD,pos(a+.095*k,.309-.029*(k%2),.095),.027)
    bow(g,(.089,0,-.214),1.25)


def garland(g,rng):
    # The front eave is 0.80 m in front of the cabin wall. The two lower
    # scallops and the door swag attach to the wall below that overhang.
    def wire(points,thickness):
        for j,(p,q) in enumerate(zip(points,points[1:])):
            g.rod('PineNeedles',p,q,thickness,thickness,5,False)
            for d in (-1,1):
                reach=d*rng.uniform(.07,.114)
                # Tangent from left to right, fixed width along world Z.
                tip=add(q,.059,.055,reach)
                leaf(g,p,tip,(0,.002,.039),(.04,0,0),
                     'SilverFir' if j%3==0 else 'PineNeedles')
            if j%2==0:
                u=add(p,.065,0,-.042)
                g.rod(GOLD,u,add(u,0,0,-.047),.017,.015,5,False)
                bead(g,'Lamp',add(u,.002,0,-.072),.044,6,4,(1.,1.,1.24))
            elif j%4==1:
                bead(g,RED,add(p,.082,0,.026),.043)
    for d in (-1,1):
        # Fascia follows the slope of the snow-covered roof.
        wire([(.808,d*4.44*i/36,5.55-.58*4.44*i/36) for i in range(37)],.056)
        # Keep the lowest hanging lights just above the side windows.
        wire([(.08,d*(.932+2.812*i/22),3.12-.19*sin(tau*i/44))
              for i in range(23)],.056)
        bow(g,(.172,d*.932,3.12),1.03)
    wire([(.102,1.864*i/16-.932,3.12-.227*sin(tau*i/32)) for i in range(17)],.064)
    bow(g,(.208,0,2.93),1.21)
    bow(g,(.946,0,5.48),1.82)


def star(g,z,r):
    # A dimensional, five-point gold star with a luminous inset on either side.
    for sign in (-1,1):
        for inset,mat in ((False,GOLD),(True,'Lamp')):
            length=r*(.71 if inset else 1.)
            ring=[]
            for j in range(10):
                a=tau*(.25+j*.1*sign)
                rad=length*(1. if j%2==0 else .44)
                ring.append((sign*(.061 if inset else 0),rad*cos(a),z+rad*sin(a)))
            apex=(sign*(.134 if inset else .117),0,z)
            for j,p in enumerate(ring):
                g.tri(mat,ring[j-1],p,apex)


def new_year_tree(g,rng,branch=None):
    if not branch:g.rod('Bark',(0,0,-.095),(0,0,3.12),.113,.023,9)
    # Whorls have gaps between the boughs, flecks of snow sit above dark skirts.
    for i,(h,r,n) in enumerate(((.86,1.03,14),(1.24,.963,14),(1.62,.819,13),
                                 (1.96,.707,12),(2.28,.573,10),(2.56,.438,9),
                                 (2.79,.325,7),(2.976,.181,6))):
        def pt(a,d,z):
            return d*cos(a),d*sin(a),z
        if not branch:g.rod('PineNeedles',(0,0,h-.248),(0,0,h+.23),r*.688,r*.195,10)
        balls=[]
        for j in range(n):
            angle=tau*(j+.45*(i%2)+rng.uniform(-.064,.064))/n
            radius=r*rng.uniform(.94,1.046)
            width=.87*radius*3.14159/n
            tip_z=h-.37*radius+rng.uniform(-.037,.034)
            tip=pt(angle,radius,tip_z)
            if branch:
                branch((0,0,h+.086),tip,angle,width)
            else:
                def span(a,w):
                    return (-sin(a)*w,cos(a)*w,0)
                leaf(g,(0,0,h+.086),tip,span(angle,width*1.27),
                     (0,0,.115),'PineNeedles',True)
                for d in (-1,1):
                    theta=angle+d*tau*.376/n
                    leaf(g,pt(angle,radius*.32,h-.061),
                         pt(theta,radius*.893,tip_z-.062),span(theta,width*.732),
                         (0,0,.078),'SilverFir',j%3!=1)
            if (j+i)%2==0 and i<6:
                # Suspend a red or gold bauble from the upper edge of the tip.
                size=(.063-.004*i) if branch else (.092-.006*i)
                drop=.056 if branch else .069
                base=add(tip,.024*cos(angle),.024*sin(angle),-drop)
                g.rod(GOLD,add(tip,0,0,.019),base,.012,.014,5,False)
                g.rod(GOLD,base,add(base,0,0,-.029),size*.29,size*.29,6)
                center=add(base,0,0,-size-.021)
                bead(g,RED if (j//2+i)%2 else GOLD,center,
                     size,18 if branch else 9,12 if branch else 6)
                if branch:g.centers.append((center,size))
            balls.append(pt(angle,radius*.982,tip_z+.021))
        # Dip a string of lights between each pair of neighbouring branches.
        for j,p in enumerate(balls):
            q=balls[j-1]
            mid=add(tuple((a+b)*.5 for a,b in zip(p,q)),0,0,-.064)
            g.rod('PineNeedles',p,mid,.007,.007,3,False)
            g.rod('PineNeedles',mid,q,.007,.007,3,False)
            bead(g,'Lamp',mid,((.028 if i<5 else .024) if branch else (.043 if i<5 else .034)),
                 10 if branch else 6,6 if branch else 4,(1.,1.,1.13))
    if not branch:g.rod('FreshSnow',(0,0,2.928),(0,0,3.13),.128,.021,7)
    g.rod(GOLD,(0,0,3.04),(0,0,3.35),.026,.018,6)
    star(g,3.346,.307)


def polish(path):
    # Keep the same sRGB conversion and lamp emission as the cabin. Only
    # change the microsurface properties of polished brass and glass baubles.
    raw=path.read_bytes()
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    for material in doc['materials']:
        pbr=material['pbrMetallicRoughness']
        if material['name']==GOLD:
            pbr.update(roughnessFactor=.26,metallicFactor=.55)
        elif material['name']==RED:
            pbr.update(roughnessFactor=.22,metallicFactor=.15)
    meta=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    meta+=b' '*(-len(meta)%4)
    binary=raw[20+size:]
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(meta)+len(binary),
                     len(meta),b'JSON')+meta+binary)


def main():
    COLORS.update({RED:'be1831',GOLD:'ffbc42','Ribbon':'f04739'})
    data=json.loads((OUT/'placements.json').read_text())
    cabin=next(o for o in data['objects'] if o['mesh']=='Cabin')
    assert cabin['p'][:2]==list(C) and cabin['yaw']==0
    rows=[
        ('F_Wreath',wreath,add(cabin['p'],5.048,0,1.242)),
        ('F_Garland',garland,add(cabin['p'],4.7,0,0)),
        ('F_NewYearTree',new_year_tree,(*TREE,ground(*TREE))),
    ]
    total=0
    items=[]
    for j,(name,model,p) in enumerate(rows):
        mesh=Mesh()
        model(mesh,Random(RNG_SEED+j))
        count=sum(len(v) for v in mesh.f.values())
        total+=count
        pts=[pt for tris in mesh.f.values() for tri in tris for pt in tri]
        if name=='F_NewYearTree':
            radius=max(hypot(x,y) for x,y,z in pts)
            sled=next(o for o in data['objects'] if o['mesh']=='Sled')
            assert dist(TREE,sled['p'][:2])>radius+1.23
            assert path_distance(*TREE)>radius+1.9
            assert all(p[0]+x>C[0]+(5.5 if z>3.0 else 4.77) for x,y,z in pts)
        path=OUT/'Meshes'/(name+'.glb')
        glb(path,{name:mesh},[dict(mesh=name,p=[0]*3,yaw=0,s=[1]*3)])
        polish(path)
        doc,models=read(path)
        assert set(models)=={name} and len(doc['nodes'])==1
        assert any(m['name']=='Lamp' and 'emissiveFactor' in m for m in doc['materials'])
        items.append(dict(mesh=name,p=[round(x,4) for x in p],yaw=0,s=[1,1,1]))
        print(name,count,'triangles',items[-1]['p'])
    print(total,'triangles')
    (OUT/'festive.json').write_text(json.dumps(dict(objects=items),separators=(',',':'),
                                   allow_nan=False),encoding='utf-8')


if __name__=='__main__':
    main()
