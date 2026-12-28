"""Terrain, staging clearances and route anchors for the optional Story recipe."""
import math
import numpy as np
from dusk_surface import smooth


class StoryTerrain:
    def __init__(self, spec, paths, shore):
        story = spec["story"]
        self.lake = spec["lake"]
        self.mill_floor = spec["mill"]["floor"]
        self.paths = paths
        self.props = story["props"]
        self.points = story["waypoints"]
        self.descent = story["descent"]
        self.whiteout = story["whiteout"]
        self.sign = story["mill_sign"]
        self.indices = {}
        for k, point in self.points.items():
            line = paths[point["path"]]
            # Each control interval is sampled at the same density in curve().
            segments = (len(spec["outward"])+1, len(spec["return"]))[point["path"]]
            if (len(line)-1) % segments or not 0 <= point["node"] <= segments:
                raise ValueError(f"Unknown trail anchor {k}")
            self.indices[k] = (len(line)-1) * point["node"] // segments
        for name, anchor in self.props.items():
            x, y = anchor["xy"]
            if abs(x)+anchor["clear"] > 184 or abs(y)+anchor["clear"] > 152 or shore(x,y) < 1.04:
                raise ValueError(f"Move {name} away from the edge or ice")
        if self.xy("home") != tuple(self.props["home"]["xy"]) or any(
                b[0] <= a[0] or b[1] != a[1] for a,b in zip(paths[1],paths[1][1:])):
            raise ValueError("The whiteout must lead straight from the mill to the door")

    def xy(self, name):
        return tuple(self.paths[self.points[name]["path"]][self.indices[name]])

    def openings(self, x, y, d, routes):
        # A player must still fit, but the stand should not part in two long
        # parallel rows. Wind-scoured ground and saplings cross the old verges.
        d += self.erase(x,y)*1.22
        for obj in self.props.values():
            a, b = obj["xy"]
            np.minimum(d, np.maximum(0., np.hypot(x-a,y-b)-obj["clear"]+.7), out=d)
        # One sled and a chasing group need extra width on the downhill bends.
        first, last = (self.indices[self.descent[k]] for k in ("start", "finish"))
        chute = self.paths[0][first:last+1]
        np.minimum(d, np.maximum(0., routes([chute],x,y)-1.9), out=d)

    def shape(self, z, x, y):
        # A broad shoulder under the ice; no steep wall at the water's edge.
        a, b = self.lake["xy"]
        sx, sy = self.lake["scale"]
        water = self.lake["water"]
        r = np.hypot((x-a)/(48*sx), (y-b)/(34*sy))
        z = water+.42 + (z-water-.42)*smooth((r-1.28)/2.30)
        # A low valley on the far side of the overlook.
        p, q = self.xy(self.descent["finish"])
        z += (.9-z)*np.exp(-(((x-p)/29)**2+((y-q-22)/14)**2))
        return z

    def runout(self, z, x, y, shore):
        # A monotonic run-out to the southern overlook. The projection along
        # the fall line keeps the surface smooth through turns in the trail.
        u,v = self.xy(self.descent["start"])
        p,q = self.xy(self.descent["finish"])
        length = math.hypot(p-u, q-v)
        tx, ty = (p-u)/length, (q-v)/length
        along = (x-u)*tx + (y-v)*ty
        across = abs((x-u)*ty - (y-v)*tx)
        chute = (1-smooth((across-11.)/18.))*smooth((along+12.)/12.)*(1-smooth((along-length-2.)/17.))
        height = self.lake["water"]+.28
        grade = height + (self.descent["bottom"]-height)*smooth((along-1.)/(length-2.))
        return z + (grade-z)*chute*smooth((shore-1.07)/.14)

    def pads(self, z, x, y, shore, sample):
        # Blend the ground under props into surrounding snow, never the lake.
        z = self.runout(z, x, y, shore)
        # A broad snowfield through the eastern foothills. Its rolling surface
        # continues across the whole stand, with no flattened road cut.
        a,b = self.xy("home")
        u,v = self.paths[1][0]
        weight = smooth((x-u-9.)/20.) * (1.-smooth((abs(y-b)-15.)/32.))
        basin = self.mill_floor + .62*np.sin(.132*(x-u)+.073*(y-v)) + .29*np.cos(.17*x-.24*y)
        z += weight*(basin-z)
        for anchor in self.props.values():
            a,b = anchor["xy"]
            pad = anchor["pad"]
            target = anchor.get("floor", sample(z, a,b))
            weight = 1-smooth((np.hypot(x-a,y-b)-pad)/max(8.,pad*1.3))
            z += (target-z)*weight*smooth((shore-1.005)/.050)
        return z

    def erase(self, x, y):
        w = self.whiteout
        return smooth((x-w["start"]) / w["fade"])

    def dark(self, x, y):
        w = self.whiteout
        return x > w["start"]

    def mark(self, doc, ground):
        doc["waypoints"] = {}
        doc["props"] = {}
        for name, anchor in self.points.items():
            path, index = anchor["path"], self.indices[name]
            line = doc["paths"][path]
            v = line[min(index+1,len(line)-1)]
            u = line[max(index-1,0)]
            point = line[index]
            yaw = math.degrees(math.atan2(v[1]-u[1],v[0]-u[0]))
            doc["waypoints"][name] = dict(p=point, yaw=round(yaw,3), radius=anchor["radius"],
                                          path=path, index=index)
            if name in self.props:
                prop = self.props[name]
                x,y = prop["xy"]
                angle = math.degrees(math.atan2(point[1]-y,point[0]-x))
                doc["props"][name] = dict(p=[x,y,round(ground(x,y),4)], yaw=round(prop.get("yaw",angle),3))
        doc["whiteout"] = self.whiteout
