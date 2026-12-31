"""Validate the rescue against the same shoreline, ground and hides as L_Story."""
from pathlib import Path
import math as m
import struct
import json
import unittest

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / 'Data/Boreal'


class LakeRescue(unittest.TestCase):
    def test_safe_strip_and_reachable_bank(self):
        carry = (HERE / 'WLGSwarmCarry.h').read_text('utf-8')
        game = (HERE / 'WLGWinter.h').read_text('utf-8')
        for token in ['!Ice && Disembark','Player->GetCharacterMovement()->IsMovingOnGround()','<=178.*178.',
                      'Feet.Z>=Water-24.', 'Feet.Z<=Water+9.', 'SnowBank(Hit)', 'TEXT("Land_Story")',
                      'GetCollisionResponseToChannel(ECC_Pawn)!=ECR_Block', 'SweepTestByChannel(Over,Seat,',
                      'Pawn->SetActorLocation(P,true,&Block)','WLG_SnowGround','Hit.ImpactNormal.Z<.83',
                      'World->OverlapBlockingTestByChannel','Retries++<1','PriorMode=MOVE_Falling;',
                      'GetTimeSeconds()+.65','IcePath(Player,Target,.52);','SafeStrip=460.','IcePoint()','IceAge()']:
            assert token in carry,token
        for token in ['Grace<=0.', 'if (IceFree && Rescue.BeginIce(PC,Pawn))','Rescue.Release(Same);',
                      'WLGRecordings::Say(World,43);','Rescue.DipEye();','Rescue.Begin(Viewer.Get(),Pawn,Swarm.Cart(),true);']:
            assert token in game,token
        assert game.index('Rescue.DipEye()')>game.index('WalkView.Tick(PC,Pawn,Dt,OnFoot')
        assert 'WLGRecordings::Say(World,43);' in game[game.index('if (IceFree'):game.index('WLG_RESCUE ice location')]
        assert game.index('Rescue.Release(Same)')<game.index('Grace=2.5;',game.index('Rescue.Release(Same)'))
        explore=game.split("const bool Explore=",1)[1].split(";",1)[0]
        for step in ("Lead","Bait","Practice","Search","Listen","Follow","Chase"):
            assert "Step==FWLGHunt::S::"+step in explore
        for step in ("Choose","ReturnView","TurnToRed","Encounter","Reversal","Ride","Carry"):
            assert "Step==FWLGHunt::S::"+step not in explore
        assert 'IceHole.Tick(World,Rescue.InIce(),Rescue.IcePoint(),Rescue.IceAge());' in game
        assert 'const bool Returning=Rescue.Holding()' in game
        assert 'Hunt.Carrying() || Returning, Returning,' in game
        layout=json.loads((DATA/'Layout_Story.json').read_text('utf-8-sig'))
        assert layout['lake']=={'xy':[-48,14],'water':19.,'scale':[.8,.78]}
        assert layout['props']['jaeger']['p'][:2]==[-48,42.4] and layout['props']['jaeger']['yaw']==90.
        def points(path):
            with (DATA/path).open('rb') as f:
                hdr=f.read(20)
                doc=json.loads(f.read(struct.unpack_from('<I',hdr,12)[0]))
                blob=f.tell()+8
                pos=doc['bufferViews'][0]
                f.seek(blob+pos['byteOffset'])
                data=f.read(pos['byteLength'])
                f.seek(blob+doc['bufferViews'][3]['byteOffset'])
                if 'Land' in path:
                    assert struct.unpack('<III',f.read(12))==(0,385,1)
            return data
        ice=points('IceSurface.glb')
        ground=points('Land_Story.glb')
        def sample(x,y):
            i,j=m.floor(x),m.floor(y)
            c=(j+160)*385+i+192
            a,b=x-i,y-j
            def at(idx):
                return struct.unpack_from('<f',ground,idx*12+4)[0]
            l,r,t,h=map(at,(c,c+1,c+385,c+386))
            if a+b<=1.: return l*(1-a-b)+r*a+t*b,1/m.sqrt(1+(l-r)**2+(l-t)**2)
            return h*(a+b-1)+r*(1-b)+t*(1-a),1/m.sqrt(1+(h-r)**2+(h-t)**2)
        def shore(p):
            x,y=p
            u,v=(x+48)/.8+2.,(y-14)/.78-4.
            return m.hypot((u-2)/48,(v+4)/34)+.052*m.sin(.116*u+.092*v)+.034*m.cos(.108*u-.143*v)
        def pier(p):
            return -50.2<=p[0]<=-44.2 and 37.7<=p[1]<=45.5
        def ring_point(i):
            a=i*2*m.pi/384
            ray=lambda t:(-48+38.4*t*m.cos(a),14+26.52*t*m.sin(a))
            lo,hi=.90,1.10
            for j in range(16):
                t=(lo+hi)*.5
                if shore(ray(t))<1:lo=t
                else:hi=t
            return ray(.5*(lo+hi))
        ring=[ring_point(i) for i in range(384)]
        mesh=[(-48+.8*x,14+.78*y) for x,z,y in struct.iter_unpack('<fff',ice)][1:]
        err=max(m.dist(p,q) for p,q in zip(ring,mesh))
        assert len(mesh)==len(ring) and err<.0001,err
        def deep(p):
            return not pier(p) and shore(p)<1. and min(m.dist(p,q) for q in ring)>=4.63
        def normal(i):
            x,y=ring[i-1]
            a,b=ring[(i+1)%384]
            d=m.hypot(b-y,x-a)
            return ((b-y)/d,(x-a)/d)
        def offset(i,d):
            x,y=ring[i]
            u,v=normal(i)
            return (x+d*u,y+d*v)
        assert not deep((-48,41.46)) and deep((-48,14))
        for i in range(384):
            assert not deep(offset(i,-4.5))
            assert deep(offset(i,-4.74))
        # The hunt approaches and all three shoreline hides must remain outside
        # the danger area; likewise the actual route around the lake.
        for i,hide in enumerate(layout['duck_hides']):
            x,y=hide['p'][:2]
            dx,dy=[(-.5,1.95),(-.32,1.94),(0,0)][i]
            assert not deep((x,y)) and not deep((x+dx,y+dy))
        for point in layout['paths'][0]:
            assert not deep(point[:2])
        candidates=[offset(i,d) for i in range(384) for d in [1.55,2.8]
                    if not pier(offset(i,d)) and shore(offset(i,d))>1.01]
        def walkable(p):
            height,n=sample(*p)
            return height>=19.02 and n>=.83 and shore(p)>1.
        passable={p for p in candidates if walkable(p)}
        assert len(passable)>384
        # A conservative 2D screen for installed props. Actual hulls are tested
        # by the engine sweeps; these discs are strictly a CPU stress case.
        obstacles=[]
        for row in layout['objects']:
            name=row['mesh']
            if name.startswith(('D_Fence','StoryFallen')): r=2.2
            elif name.startswith(('StoryBoulder','StoryStump')): r=1.55
            elif name.startswith(('Pine','Fir','YoungFir','StoryRowan','StoryWillow')): r=.45
            else:continue
            q=row['p'][:2]
            if .75<shore(q)<1.40:
                obstacles.append((q,r*max(row['s'])+.35))
        clear={p for p in passable if all(m.dist(p,q)>r for q,r in obstacles)}
        self.assertTrue(obstacles and clear)

        def nearest(p,blocked=0,available=passable):
            options=sorted(candidates,key=lambda q:m.dist(p,q))
            return next((q for q in options[blocked:192] if q in available),None)
        # Run from every sector, plus the centre and the inner coves. Reject the
        # closest eight positions as if blocked by collision, then try alternatives.
        count=0
        longest=0
        for point in [(-48,14)]+[offset(i,-d) for i in range(384) for d in (4.74,9.,17.)]:
            if not deep(point): continue
            count+=1
            # The physical bed is 21 cm below the rendered sheet. Either
            # collision surface must pass the feet test at walking clearance.
            bed=sample(*point)[0]*100
            assert abs(bed-1879.)<.01 and 1900.-24.<=bed+2.<=1900.+9.
            q=nearest(point)
            assert q and not deep(q) and not pier(q)
            assert abs(m.dist(point,q)-min(m.dist(point,o) for o in passable))<1e-8
            assert nearest(point,8) and nearest(point,64)
            assert nearest(point,0,clear)
            longest=max(longest,m.dist(point,q))
        assert count == 1153
        def ease(lo,hi,t):
            v=max(0.,min(1.,(t-lo)/(hi-lo)))
            return v*v*(3.-2.*v)
        for hz in (10,24,30,60,144):
            for distance in (620.,longest*100):
                duration=max(2.85,min(5.75,2.15+distance/970.))
                last=-1.
                low=2.
                for i in range(m.ceil((duration+1.)*hz)):
                    t=i/hz
                    u=max(0.,min(1.,(t-.52)/duration))
                    along=ease(.21,.76,u)
                    z=19.9+(22.28-19.9)*ease(0.,.21,u)
                    z+=(20.15-z)*ease(.76,1.,u)
                    assert along>=last and z>=19.9
                    if 0.<along<1.: assert abs(z-22.28)<1e-8
                    last=along
                    dip=ease(.035,.36,t)*(1-ease(.52,.98,t))
                    eye=z+.72-1.36*dip
                    assert eye>=19.259
                    low=min(low,eye-19.)
                assert abs(z-20.15)<1e-8 and along==1. and .259<low<.261
