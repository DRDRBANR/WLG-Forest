"""Indigo trousers. The existing welded leg rings and skin are retained."""
import io
import numpy as np
from PIL import Image


def peak(distance, width):
    return np.exp(-(distance/width)**2)


def fit(points, angle, side, character):
    # Sculpt only along the horizontal radius. Skin weights depend on Y.
    h = points[:, :, 1]
    a = side*angle
    outer, front = np.sin(a), np.cos(a)
    bias = .54*side
    knee = h-46.+1.8*outer+bias
    cuff = h-35.-1.4*outer
    roll = (.44*peak(cuff, 1.65)-.26*peak(cuff-2.7, 1.3)
            +.33*peak(knee+4.4, 1.6)-.28*peak(knee+2.3, 1.1)
            +.32*peak(knee-3.1, 1.35)-.24*peak(knee-5., 1.2))
    tuck = .42*peak(h-46.-1.7*outer, 1.4)-.29*peak(h-48.-1.8*outer, 1.3)
    ridge = .23*peak(np.cos(a), .13)*(.69+.31*outer)
    depth = roll*(.77+.22*front)+tuck*np.maximum(-front, 0.)+ridge
    if character == 'SK_WLG_Player':
        # The boot shaft traps a deeper fold in the heavier outdoor denim.
        depth += (.42*peak(h-34.-bias,1.3)-.31*peak(h-37.+bias,1.4)
                  +.31*peak(knee-1.,1.4)-.25*peak(knee-5.,1.25))*front**2
    depth *= np.clip((h-31.)/3., 0., 1.)*np.clip((76.-h)/7., 0., 1.)
    depth *= {'SK_WLG_Irina': .78, 'SK_WLG_Player': 1.08}.get(character, 1.)
    points[:, :, 0] += np.sin(angle)*depth
    points[:, :, 2] += np.cos(angle)*depth
    return points


def mapping(pos, uv, player):
    # U originally runs from 0 to 35/36 around each closed, unsplit ring.
    a = uv[:, 0]*2*np.pi
    h = pos[:, 1]
    if player:
        # M_Player_Jeans doubles as the raid uniform. Retain the original
        # cloth and mirror its weave at the two natural side seams.
        return np.stack((.87*np.arcsin(np.sin(a)), (h-15.)/13.), axis=-1)
    # A polar chart gives a continuous front, rear and both side seams
    # without duplicating any skinned vertices. Compress the hidden ends.
    side = np.sign(pos[:, 0]-8.5*np.sin(a))
    a = a*side
    r = np.interp(h, [15.,31.,79.,94.], [.045,.105,.4266,.484])
    r += .005*side*np.sin((h-31.)*.18)*np.cos(a)
    # Let the knees break at slightly different heights without twisting the seam.
    r += .009*side*peak(h-46.,10.)*np.cos(a)
    return .5+np.stack((np.sin(a)*r,-np.cos(a)*r),axis=-1)


def bake(character):
    # Dye loss and stitch spacing are measured in centimetres on the leg.
    # Work in short scanline groups so a new atlas needs no full-size floats.
    juice = character == 'SK_WLG_Juice'
    base = np.array([43,59,86] if juice else [46,53,78], dtype='f')
    wash = np.array([35,44,49] if juice else [32,34,44], dtype='f')
    thread = np.array([185,137,80] if juice else [154,140,164], dtype='f')
    rng = np.random.default_rng(252 if juice else 253)
    n = 1024
    rgb = np.empty((n,n,3), dtype=np.uint8)
    x = (np.arange(n,dtype='f')+.5)/n-.5
    for start in range(0,n,32):
        y = x[start:start+32,None]
        a = np.arctan2(x,-y)
        h = 31.+(np.hypot(x,y)-.105)/.0067
        side,front = np.sin(a),np.cos(a)
        seam = 16.*np.sin(.5*(a-np.pi/2))
        inseam = 16.*np.sin(.5*(a+np.pi/2))
        # Diagonal twill, spun yarn and broad indigo variations.
        phase = 116*a+2*np.pi*h*.84+.32*np.sin(19*a)
        noise = rng.standard_normal(h.shape,dtype='f')
        grain = (.049*np.cos(phase)+.032*np.cos(232*a)+.043*noise
                 +.031*np.sin(17*a+.23*h)*np.sin(.72*h+side))
        shade = 1.+grain-.19*peak(seam,.72)-.14*peak(inseam,.58)
        wear = (.72*peak(h-46.+.9*side,5.)*peak(a,.78)
                +.52*peak(h-63.,10.)*peak(a-.14,.76)
                +.18*peak(h-65.,9.)*np.maximum(-front,0.))
        # Broken, shallow creases above the boots, at the knees and hips.
        for level,slope,amount in ((34.,1.4,.28),(37.,-1.,.19),(41.6,-1.8,.26),
                                   (49.,-1.8,.31),(52.,1.4,.15),(69.,-2.2,.19),(72.,-2.7,.16)):
            offset = h-level-slope*side-.38*np.sin(3*a+level)
            fade = amount*peak(a-.34*np.sin(level),1.08)
            wear += fade*(peak(offset,.60)-.69*peak(offset-.94,.54))
        wear += .16*peak(seam,.36)+.11*peak(abs(seam)-.65,.17)
        wear -= .22*peak(h-46.-1.6*side,1.4)*np.maximum(-front,0.)
        # Short broken weft highlights where the knees wear smooth.
        fray = peak(h-46.+.8*side+.09*np.sin(a*6.),1.10)*peak(a-.14,.51)
        wear += fray*(.13+.14*np.sin(16*h+.6*np.sin(a*9.))+.18*noise)
        # Curved scoop pocket and a restrained double row of contrast stitching.
        arc = h-70.5-.085*(seam+1.)**2
        pocket = np.clip(-seam*2.,0.,1.)*np.clip((seam+8.)*2.,0.,1.)
        shade -= .32*peak(arc,.24)*pocket
        wear += .22*peak(arc+.44,.32)*pocket
        dash = np.clip(.67+.66*np.cos(2*np.pi*h/.94),0.,1.)
        stitch = (peak(abs(seam)-.31,.102)+.53*peak(inseam,.13))*dash
        stitch += .68*peak(arc+.37,.12)*pocket*(.65+.35*np.sin(6*seam))
        rivet = peak(np.hypot(seam+.96,h-70.),.20)
        # Back patch pockets with sloping corners, a folded lip and tonal thread.
        across = 8.*np.arctan2(side,-front)
        width = 5.65+.058*(h-70.)
        top = 76.2-h-.073*across
        lower = h-65.4-.31*np.abs(across)
        edge = np.minimum(np.minimum(top,lower),width-np.abs(across))
        shade -= .094*np.clip(3.*edge,0.,1.)+.18*peak(edge,.21)
        wear += .20*peak(edge+.23,.22)
        spacing = np.where(top<.9,across,np.where(lower<.9,across*1.04,h))
        stitch += (.46*peak(edge-.32,.121)+.24*peak(edge-.66,.115))*np.clip(
                    .72+.56*np.cos(2*np.pi*spacing/.95),0.,1.)
        mask = np.clip(.73*stitch+.93*rivet,0.,1.)[:,:,None]
        cloth = shade[:,:,None]*base+wear[:,:,None]*wash
        rgb[start:start+len(y)] = np.clip(cloth*(1.-mask)+thread*mask,0.,255)
    buffer = io.BytesIO()
    Image.fromarray(rgb).save(buffer,'PNG')
    return buffer.getvalue()
