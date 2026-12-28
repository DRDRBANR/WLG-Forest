"""The lake keeper in a seated rest pose. Metres in GLB, cm in this file.
Root = the ground under the seat. The set, coat and beard use separate bones.
"""
import numpy as np
from numpy import pi, sin, cos, exp
if __package__:
    from .build_cast import Model, V, HERE, TAU, curve, unit, smooth
else:
    from build_cast import Model, V, HERE, TAU, curve, unit, smooth

class Ranger(Model):
    def __init__(self):
        # Reuse the articulated player palms and the standard 67 bone hierarchy.
        super().__init__(False, player=True)
        self.name='SK_WLG_Ranger'
        self.texture='T_WLG_Ranger.png'
        self.swatches.update({
            'Flannel':('443f2e',.86,0.), 'Loden':('625c3f',.82,0.),
            'Buckskin':('9f7d50',.77,0.), 'Welt':('c29d69',.68,0.),
            'Hemlock':('283832',.86,0.), 'Beaver':('503325',.86,0.),
            'Twill':('68503c',.84,0.), 'Parka':('534633',.84,0.),
            'Bronze':('b98242',.42,.54), 'Copper':('af4828',.59,.18),
            'Hands':('d38a62',.62,0.),'Skin':('cb805d',.7,0.),
            'Shale':('352d25',.82,0.), 'Fur':('30201a',.8,0.),
            'Marl':('887059',.8,0.),'Coffee':('463126',.69,0.)})
        joints = [('pelvis',55,-1),('spine_01',65,1),('spine_02',75,3),
                  ('spine_03',86,4.7),('spine_04',96,6.2),('spine_05',106,8)]
        self.spine=[(y,key) for key,y,z in joints]
        for key,y,z in joints+[('neck_01',110,9),('neck_02',116,10.5),('head',127,12.),('jaw',128,14)]:
            self.pos[self.bones[key]]=V(0,y,z)

    def keeper_head(self):
        # Section profiles matched to the portrait. The beard extends past
        # the jaw and tapers back towards the chest below the lower lip.
        profile=[(5,28,2,-80),(54,252,205,-270),(145,359,297,-358),
                 (230,400,341,-414),(336,411,361,-435),(420,404,335,-448),
                 (491,411,333,-438),(565,411,347,-405),(644,409,341,-368),
                 (713,431,382,-329),(778,445,401,-268),(835,445,407,-193),
                 (925,438,443,-111),(1012,420,469,20),(1080,379,477,92),
                 (1140,322,465,170),(1196,229,430,240),(1242,116,384,305),
                 (1251,10,356,343)]
        row,radius,front,rear=curve(profile,8)[::-1].T[:,:,None]
        t=np.arange(172)*TAU/172
        x=radius*sin(t)
        z=.5*(front+rear+(front-rear)*cos(t))
        def hill(u,v,a,b):
            return exp(-((x-u)/a)**2-((row-v)/b)**2)
        def pair(u,v,a,b):
            return hill(u,v,a,b)+hill(-u,v,a,b)
        relief=(31*pair(217,538,138,95)+24*pair(151,357,131,41)
            -30*pair(164,432,120,67)+43*pair(166,431,64,39)
            +51*hill(0,535,64,128)+83*hill(0,611,76,62)
            +39*pair(75,626,48,31)-20*pair(54,646,27,17)
            +35*pair(143,725,131,54)+16*hill(0,797,84,21)
            -12*hill(0,778,129,12)+12*hill(0,931,129,116))
        beard=smooth((row-780)/241)
        z+=smooth(cos(t)*2.)*relief
        z+=beard*(5.2*cos(t*18+row*.015)+3.*sin(27*t-row*.015))
        sc=.0282
        y=147.6-sc*(row-15.)+0*t
        pos=np.stack((x*sc,y,12.+z*sc),axis=-1)
        u=630+x
        # Pull the unpainted rear of the cranium into the dark sideburns,
        # avoiding duplication of the eyes and ears at the back of the head.
        side=smooth((.51-cos(t))/.66)
        edge=np.interp(row,[5,266,440,550,676,807,942,1064,1162,1251],
                       [312,384,388,378,370,422,426,372,272,81])
        u=u*(1-side)+(628+np.sign(x)*edge)*side
        v=row+0*x
        v=v*(1-side)+np.minimum(row+44,1000)*side
        uv=np.stack((u,v),axis=-1)/1254.
        self.surface('Portrait',pos,(smooth((row-778)/140)*smooth(cos(t)*1.5),
                                     [(0.,'head'),(1.,'jaw')]),uv)
        self.lathe('Skin',[(103,9,8,7),(109,8.5,8,8.4),(116,7.6,7.4,10.),
                            (123,7.5,7.8,11.),(130,7.7,7.6,11.4)],
                   [(106,'spine_05'),(110,'neck_01'),(117,'neck_02'),(124,'head')])
        for s,side in ((-1,'r'),(1,'l')):
            self.joint('eye_'+side,'head',(s*4.68,135.88,20.33))
            ear=V(s*11.52,131.65,12.67)
            self.oval('Skin',ear,(2.21,3.8,1.56),'head',24,16)
            self.oval('Lip',ear+V(s*.73,.15,1.12),(1.05,2.4,.51),'head')
            self.rope('Fur',[(s*10.36,143,12.4),(s*11.47,137,15.2),
                              (s*11.35,132,16.3),(s*11.52,127,15.9),(s*11.44,124,16.3)],
                      [.19,1.06,1.19,1.29,.04],'head',12,4,.65)
        # Sparse, tapered beard locks break the outer silhouette while the
        # painted moustache and centre of the chin retain the finer hairs.
        rng=np.random.default_rng(515)
        for i in range(34):
            a=TAU*(i+.33)/34
            if cos(a)>.61 or cos(a)<-.54:continue
            strand=[]
            for b,width in [(699,.08),(785,.6),(875,.79),(977,.81),(1068,.57),(1135,.006)]:
                q=int(np.argmin(abs(row[:,0]-b)))
                j=int(round((a+.04*sin(.014*b+i))*172/TAU))%172
                p=pos[q,j].copy()
                p[0]+=sin(a)*.09
                strand.append((*p,width*rng.uniform(.8,1.25)))
            self.rope('Coffee' if i%4==0 else 'Fur',strand,1.,'head',8,3,.54)
        self.cap()

    def cap(self):
        # Watch cap with a dropped crown, four shaped darts and a double cuff.
        def fit(p,t,y):
            c=smooth((y-145.)/10.)
            p[:,:,1]+=1.62*cos(t)-.38*sin(t)
            p[:,:,0]+=c*.99
            p[:,:,2]-=c*1.76
            return p
        hat=[(137.,11.92,12.4,11.27),(139.6,12.93,13.54,11.23),
             (143.4,13.32,13.64,11.35),(147.6,12.69,13.32,11.54),
             (151.4,10.9,11.32,11.56),(154.,7.48,8.66,11.4),
             (155.6,4.08,4.88,11.1),(156.,.04,.04,11.)]
        self.lathe('Beaver',hat,'head',n=112,samples=4,folds=.27,deform=fit)
        cuff=[(136.98,12.4,13.2,11.19),(137.2,13.55,14.4,11.19),
              (138.,13.86,14.86,11.2),(142.3,13.67,14.71,11.28),
              (143.23,13.33,14.05,11.35),(143.4,12.55,13.31,11.4)]
        self.lathe('Twill',cuff,'head',n=112,samples=3,deform=fit)
        for a in np.arange(88)*TAU/88:
            path=[(w*sin(a),yy+1.62*cos(a)-.38*sin(a),z+d*cos(a))
                  for yy,w,d,z in cuff]
            self.rope('Beaver' if cos(5*a)>.55 else 'Twill',path,
                      [.014,.132,.155,.159,.13,.018],'head',6,2)
        for a in np.arange(4)*pi/2+.24:
            points=[]
            for y,w,d,z in hat[2:]:
                v=smooth((y-145.)/10.)
                points.append((v*.99+w*sin(a),y+1.62*cos(a)-.38*sin(a),z-1.76*v+d*cos(a)))
            self.rope('Twill',points,.107,'head',7,4)
        # Brass spruce badge on the folded brim.
        a=-.42
        basis=np.array([[cos(a),0,-sin(a)],[0,1,0],[sin(a),0,cos(a)]])
        c=V(13.78*sin(a),141.73,11.27+14.9*cos(a))
        self.oval('Leather',c,(2.05,2.14,.36),'head',26,14,basis)
        for h,w in ((.05,.68),(-.49,1.02),(-1.,1.24)):
            self.rope('Bronze',[c+V(xx,yy,.37)@basis for xx,yy in ((-w,h),(0,h+.89),(w,h))],
                      .138,'head',7,1)
        self.rope('Bronze',[c+V(0,y,.38)@basis for y in (-1.47,1.08)],.105,'head',7,1)



    def coat(self):
        # A padded loden coat under a contrasting canvas shooting vest.
        self.lathe('Flannel',[(48.,19.,14.,-1.),(50.,24.,16.,-.7),(55.,26.,17.,-.2),
            (64.,25.,16.,1.1),(74.,23.,16.8,2.7),(88.,25.,17.2,5.2),
            (100.,27.,17.4,6.8),(106.,24.,15.4,8.),(111.,14.,12.2,8.5),
            (112.,7.,6.,8.5)],self.spine,n=68,samples=4,folds=.57)
        shape=[(58.,25.,17.8,1.),(60.,27.,18.7,1.3),(67.,26.,18.1,2.1),
               (73.,25.7,18.1,3.),(82.,26.,19.,4.),(94.,27.5,19.,6.),
               (102.,28.,18.9,7.3),(107.,25.4,16.3,8.4),(110.,19.8,13.4,8.7),
               (111.,12.,10.1,8.8)]
        self.lathe('Loden',shape,self.spine,n=84,folds=.24,samples=4)
        prof=curve(shape,4)
        def chest(x,y,offset):
            w,d,c=[np.interp(y,prof[:,0],p) for p in prof.T[1:]]
            x,y=np.broadcast_arrays(x,y)
            return np.stack((x,y,c+d*np.sqrt(np.maximum(.001,1.-(x/w)**2))+offset),axis=-1)
        def panel(m,x,y,w,h,depth,r=.87,tilt=0.):
            # Soft folded corners and a raised central gusset.
            a=np.linspace(-1,1,25)
            b=np.linspace(-1,1,17)[:,None]
            dx=w*.5*a*(1.-.091*b**8)
            dy=h*.5*b*(1.-.095*a**8)
            skin=chest(x+dx,y+dy+dx*tilt,depth+r*(1.-a**10)*(1.-b**8))
            self.surface(m,skin,self.spine,loop=False)
        def seam(mat,xy,r=.18,offset=.85):
            self.rope(mat,[chest(x,y,offset) for x,y in xy],r,self.spine,8,2)
        for s in (-1,1):
            # Sleeve openings trimmed with weathered leather.
            self.rope('Twill',[(s*14.,110.7,5.2),(s*18.,109.,16.1),(s*21.,102.,20.5),
                               (s*23.,92.,17.),(s*24.,84.,14.6),(s*25.,75.,10.6)],
                      [2.4,2.6,2.4,1.83,1.42,.8],self.spine,12,4,.45)
            seam('Welt',[(s*(18+.14*(102.-y)),y) for y in range(75,107,4)],.148,1.4)
            x=13.*s
            for y,w,h in [(73.,15.,12.5),(94.,14.7,12.8)]:
                panel('Parka',x,y,w+.7,h+1,.49,1.45)
                panel('Buckskin',x,y,w,h,1.05,1.64)
                panel('Twill',x,y+h*.29,w+.72,5.15,2.95,.58)
                seam('Welt',[(x+dx,y+1.60-.81*cos(dx*.22)) for dx in np.linspace(-w/2+.63,w/2-.63,9)],.144,3.54)
                self.oval('Bronze',chest(x,y+2.67,3.62),(.72,.72,.36),self.spine,16,10)
            # Stitching on the shoulder strap.
            self.rope('Buckskin',[(s*15.3,109.,3.),(s*16.3,110.5,10.),
                  (s*17.,107.8,18.7),(s*17.82,102.2,22.9),(s*18.6,98.,22.5)],
                  [3.,3.1,3.25,2.81,2.25],self.spine,16,4,.42)
        self.lathe('Leather',[(60.,26.5,18.65,1.4),(61.,27.3,19.5,1.5),
                    (66.,26.95,19.35,2.1),(66.5,26.,18.1,2.1)],self.spine,n=68)
        panel('Bronze',0.,63.4,8.3,5.7,1.45,.38)
        panel('Leather',0.,63.4,6.62,4.07,1.98,.25)
        seam('Bronze',[(0,63.4),(3.8,63.4)],.29,2.46)
        seam('Leather',[(0.,y) for y in range(67,110,3)],1.29,.57)
        for y in range(70,102,4):
            self.oval('Bronze',chest(0.,y,1.86),(.51,.68,.26),self.spine,14,9)
        for s in (-1,1):
            self.rope('Flannel',[(s*16.,110.,12.),(s*15.,107.5,22.),
                 (s*9.5,103.,26.9),(s*3.,92.,27.1),(s*.9,89.,26.)],
                 [2.5,3.8,3.45,2.,.15],self.spine,16,4,.49)
        # Strap and short cartridge loops on the left side of the chest.
        def strap(x):
            return chest(x,85.+1.16*x,4.45)
        for mat,width,rise in [('Leather',3.3,0.),('Twill',2.93,.44)]:
            p=[(-18.,62.,16.7),(-16.,66.4,20.9)]
            p.extend(strap(x)+V(0.,0.,rise) for x in range(-13,19,2))
            p.extend([(18.,108.2,23.),(17.7,111.6,16.1),(16.4,111.1,6.2),(15.,109.3,-1.7)])
            self.rope(mat,p,width,self.spine,14,3,.18)
        for k in range(4):
            c=strap(3.+k*1.78)+V(0.,0.,1.37)
            d=V(.74,-.65,0.)
            self.rope('Copper',[c+d*q for q in (-3.55,-3.3,2.93,3.26)],[.42,.92,.92,.16],self.spine,12,2)
            self.rope('Bronze',[c+d*q for q in (-3.72,-3.59,-2.62)], [.16,.98,.955],self.spine,12,2)
            self.rope('Leather',[c+d*q for q in (-1.6,-1.48,1.46,1.56)],[.88,1.03,1.03,.88],self.spine,12,2)
        # Thick scarf tucked into the vest with a shallow V below the beard.
        for j in range(3):
            y=106.6+j*3.35
            w=17.6-1.6*j
            def drape(p,t,_):
                p[:,:,1]+=1.3*sin(2*t+.9*j)-2.4*cos(t)
                return p
            self.lathe('Hemlock',[(y-3.,w-2,14.4,9.),(y-2.,w,15.2,9.),
                       (y,w+.3,15.44,9.),(y+2.,w,15.2,9.),(y+3.,w-2,14.,9.),
                       (y+3.,8.,8.,9.)],[(105,'spine_05'),(114,'neck_01'),(119,'neck_02')],
                       n=68,samples=3,folds=.24,deform=drape)

    def keeper_leg(self,s,side):
        ankle=V(s*32.,10.,51.+s*2.7)
        knee=V(s*27.,48.,38.+s*.93)
        hip=V(s*11.7,55.,-.8)
        thigh,calf,foot,toe=(n+'_'+side for n in ('thigh','calf','foot','ball'))
        self.joint(thigh,'pelvis',hip)
        self.joint(calf,thigh,knee)
        self.joint(foot,calf,ankle)
        self.joint(toe,foot,ankle+V(s*2.5,-5.,12.))
        def trouser(p):
            x=np.linalg.norm(p-knee,axis=-1)[:,None]
            return x,[(0.,calf),(11.,thigh),(34.,thigh),(47.,'pelvis')]
        self.rope('Shale',[hip+V(0.,0.,-9.),hip,hip*.66+knee*.34,hip*.32+knee*.68,
                           hip*.13+knee*.87,knee,knee+V(0.,-1.,4.5),knee+V(0.,-1.2,7.3)],
                  [6.,12.,12.5,10.86,9.7,9.4,8.1,.08],trouser,40,5,1.,axis=(0,1,0))
        self.oval('Shale',knee+V(0.,-1.,.51),(9.77,9.31,9.51),calf,36,22)
        def c(t):
            return ankle*(1-t)+knee*t
        self.rope('Shale',[c(q) for q in (.14,.32,.49,.52,.57,.65,.76,.81,.87,1.)],
                  [7.,8.4,8.65,9.41,8.37,8.6,8.23,9.14,8.92,9.2],calf,36,3)
        self.oval('Parka',knee+V(.34*s,-3.,6.4),(7.02,6.97,3.66),calf,32,14)
        def boot(mat,rows,weights=foot):
            def move(p,t,y):
                a=s*.18
                x,z=p[:,:,0].copy(),p[:,:,2].copy()
                p[:,:,0]=ankle[0]+x*cos(a)+z*sin(a)
                p[:,:,2]=ankle[2]+z*cos(a)-x*sin(a)-.28*np.maximum(y-14.,0.)
                return p
            self.lathe(mat,rows,weights,n=44,samples=3,deform=move)
        boot('Rubber',[(.31,5.,9.,5.),(.36,8.8,15.1,5.2),(.9,9.1,15.6,5.2),
                       (3.4,9.14,15.72,5.2),(4.1,8.68,15.27,5.2)])
        boot('Leather',[(3.76,8.85,15.46,5.1),(6.5,8.99,15.53,5.1),(9.4,8.2,13.96,4.),
                        (12.7,7.56,9.5,1.4),(16.,7.6,8.65,0.),(23.,8.78,9.21,0.),
                        (26.4,8.96,9.56,0.)])
        boot('Beaver',[(22.,8.7,9.67,0.),(22.5,9.65,10.25,0.),
                       (27.3,9.61,10.1,0.),(28.,8.71,9.16,0.)],calf)
        for i in range(4):
            y=11.+2.5*i
            z=(13.74,10.6,8.82,8.32)[i]
            self.rope('Twill',[ankle+V(x+s*1.65,y-10.+.17*x,z-.09*x*x) for x in (-4.,0.,4.)],
                      .39,foot,8,3)
        for j in range(6):
            self.oval('Rubber',ankle+V(.42*j*s,-9.38,-5.+3.99*j),
                      (7.12,.62,1.36),foot,16,8)



    def keeper_arm(self,s,side):
        shoulder=V(25.71*s,103.,7.1)
        elbow=V(32.4*s,76.4,10.6+s*1.9)
        wrist=V(s*25.8,61.35,31.91+s*.99)
        clav,upper,lower=(n+'_'+side for n in ('clavicle','upperarm','lowerarm'))
        self.joint(clav,'spine_05',V(6.*s,104.,8.))
        self.joint(upper,clav,shoulder)
        self.joint(lower,upper,elbow)
        a=unit(wrist-elbow)
        def weights(pos):
            v=np.linalg.norm(pos-shoulder,axis=-1)[:,None]
            return v,[(0.,clav),(9.,upper),(24.,upper),(34.,lower)]
        path=[shoulder+V(-s*9.,2.,0.),shoulder,shoulder*.56+elbow*.44,
              shoulder*.26+elbow*.74,elbow-1.6*a,elbow+3.*a,elbow+5.9*a,
              elbow+9.1*a,elbow+11.*a,wrist-7.3*a,wrist-5.7*a,wrist-3.1*a,wrist-2.7*a]
        self.rope('Flannel',path,[6.7,10.44,9.96,9.64,9.45,8.35,9.38,8.78,8.24,
                                8.44,7.44,6.51,3.8],weights,40,4,.98)
        self.rope('Parka',[wrist+q*a for q in (-6.5,-5.7,-2.1,-1.7,-1.69)],
                  [6.8,7.43,6.82,5.97,4.7],lower,36,3)
        self.rope('Hemlock',[wrist+q*a for q in (-4.2,-2.8,-.81,-.44,-.38)],
                  [5.1,5.36,5.16,4.33,2.1],lower,28,2)
        self.oval('Bronze',wrist-4.*a+V(s*6.51,1.31,1.95),(.88,.78,.72),lower)
        self.hands(s,side,wrist,V(.11*s,-.369,.94),dorsal_axis=V(0.,1.,0.))

    def lean_forward(self):
        # Round the upper back over the bent legs. Ease the displacement to
        # zero at the wrists and a constant at the neck to protect the face.
        def lean(p,n=None):
            u=np.clip((p[...,1]-64.)/48.,0.,1.)
            if n is not None:
                n[:,1]-=n[:,2]*(9.5/48.)*6.*u*(1.-u)
                n[:]=unit(n)
            p[...,2]+=9.5*smooth(u)
        for groups in self.pieces.values():
            for p,n,*_ in groups:
                lean(p,n)
        for joint in self.pos:
            lean(joint)

    def assemble(self,camp=True):
        self.keeper_head()
        self.coat()
        for s,side in ((-1,'r'),(1,'l')):
            self.keeper_leg(s,side)
            self.keeper_arm(s,side)
        self.lean_forward()
        if camp:
            if __package__:
                from .ranger_camp import make_camp
            else:
                from ranger_camp import make_camp
            make_camp(self)
        return self


if __name__=='__main__':
    Ranger().assemble().write(HERE)
