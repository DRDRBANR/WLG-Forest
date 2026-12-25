"""Turn WLG's masked fir sprays into actual geometry for NVIDIA's OMM baker.

The source rays in ommlod_omm_bake.hlsl test triangles, not UE's opacity mask.
Trace the coverage contour in the UV space of each deformed card triangle. The
cards share UV triangles, so only the barycentric transforms vary by branch.
Uses the PNG format produced by Tools/spruce_atlas.py. No Pillow/NumPy on Win.
"""
from functools import lru_cache
import struct
import zlib


def read_alpha(path):
    png = path.read_bytes()
    error = f"Expected the WLG 4096x4096 RGBA atlas. Regenerate {path} with Tools/spruce_atlas.py."
    if (png[:8] != b"\x89PNG\r\n\x1a\n" or png[12:16] != b"IHDR"
            or png[16:29] != struct.pack(">II5B", 4096, 4096, 8, 6, 0, 0, 0)):
        raise ValueError(error)
    pos, compressed = 8, bytearray()
    while pos + 12 <= len(png):
        size = struct.unpack_from(">I", png, pos)[0]
        end = pos + 8 + size
        if end+4 > len(png) or zlib.crc32(png[pos+4:end]) != struct.unpack_from(">I", png, end)[0]:
            raise ValueError(error)
        tag = png[pos+4:pos+8]
        if tag == b"IDAT":
            compressed.extend(png[pos+8:end])
        pos = end+4
        if tag == b"IEND":
            break
    stride = 1+4096*4
    try:
        decoder = zlib.decompressobj()
        rows = decoder.decompress(compressed, 4096*stride+1)
    except zlib.error as exc:
        raise ValueError(error) from exc
    if not decoder.eof or len(rows) != 4096*stride or any(rows[::stride]):
        raise ValueError(error)
    return [rows[i+4:i+stride:4] for i in range(0, len(rows), stride)]


def _mix(a, b, t):
    return tuple(x+t*(y-x) for x, y in zip(a, b))


def _pattern(uv, coverage):
    """Sample a regular triangular lattice and intersect each cell with the mask."""
    # A whole spray is two or three tessellated strips with an optional folded rib.
    n = 10 if max(p[0] for p in uv)-min(p[0] for p in uv) > .3 else 7
    samples = {}
    for i in range(n+1):
        for j in range(n+1-i):
            weights = ((n-i-j)/n, i/n, j/n)
            st = tuple(sum(w*x for w, x in zip(weights, col)) for col in zip(*uv))
            samples[i, j] = (coverage(*st), weights + st)

    vertices, indices = {}, []

    def cut(a, b, c):
        ring = []
        prev, p = c
        for now, q in (a, b, c):
            if (prev > 0) != (now > 0):
                # Clamp to avoid vanishing slivers after float32 quantisation.
                t = max(.065, min(.935, prev/(prev-now)))
                ring.append(_mix(p, q, t))
            if now > 0:
                ring.append(q)
            prev, p = now, q
        if ring:
            corners = [vertices.setdefault(tuple(round(x, 8) for x in v), len(vertices))
                       for v in ring]
            indices.extend(corners[:3])
            if len(corners) == 4:
                indices.extend((corners[0], corners[2], corners[3]))

    for i in range(n):
        for j in range(n-i):
            a, b = samples[i+1, j], samples[i, j+1]
            cut(samples[i, j], a, b)
            if i+j+2 <= n:
                cut(a, samples[i+1, j+1], b)
    return list(vertices), indices


def patterns(path):
    rows = read_alpha(path)

    @lru_cache(maxsize=4096)
    def coverage(u, v):
        # Filter individual bristles into clusters. Extrapolate with zero at the
        # edge of each tile, keeping footprints out of adjacent snow variants.
        x, y = round(u*4096), round(v*4096)
        radius = 68
        left = max(x-radius, int(2*u)*2048)
        right = min(x+radius, int(2*u)*2048+2048)
        top = max(y-radius, int(2*v)*2048)
        bottom = min(y+radius, int(2*v)*2048+2048)
        amount = sum(sum(row[left:right]) for row in rows[top:bottom])
        return amount/(2*radius)**2 - 128.

    @lru_cache(maxsize=256)
    def pattern(uv):
        if not all(0 <= u < 1 and 0 <= v < 1 for u, v in uv):
            raise ValueError("Invalid foliage UV outside NeedleAtlas.png")
        return _pattern(uv, coverage)
    return pattern


def cutouts(pos, uv, ids, pattern):
    """Keep triangle winding, UVs and the curvature of each GLB spray."""
    points, coords, triangles = [], [], []
    for i in range(0, len(ids), 3):
        corners = ids[i:i+3]
        verts, indices = pattern(tuple(uv[j] for j in corners))
        base = len(points)
        ax, ay, az = pos[corners[0]]
        bx, by, bz = pos[corners[1]]
        cx, cy, cz = pos[corners[2]]
        for a, b, c, u, v in verts:
            points.append((a*ax+b*bx+c*cx, a*ay+b*by+c*cy, a*az+b*bz+c*cz))
            coords.append((u, v))
        triangles.extend(base+j for j in indices)
    if not triangles:
        raise ValueError("The needle atlas produced an empty canopy.")
    return points, coords, triangles
