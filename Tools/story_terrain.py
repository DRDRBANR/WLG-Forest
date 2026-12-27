"""Terrain, staging clearances and route anchors for the optional Story recipe."""
import math
import numpy as np
from dusk_surface import smooth
from generate import curve


class StoryTerrain:
    def __init__(self, spec, paths, shore):
        story = spec["story"]
        self.lake = spec["lake"]
        self.paths = paths
        self.props = story["props"]
        self.points = story["waypoints"]
        self.descent = story["descent"]
        self.old_road = [tuple(p) for p in curve(story["old_road"])]
        self.indices = {}
        for k, point in self.points.items():
            line = paths[point["path"]]
            # Each control interval is sampled at the same density in curve().
            segments = len((spec["outward"], spec["return"])[point["path"]]) + 1
            if (len(line)-1) % segments or not 0 <= point["node"] <= segments:
                raise ValueError(f"Unknown trail anchor {k}")
            self.indices[k] = (len(line)-1) * point["node"] // segments
        for name, anchor in self.props.items():
            x, y = anchor["xy"]
            if abs(x)+anchor["clear"] > 184 or abs(y)+anchor["clear"] > 152 or shore(x,y) < 1.04:
                raise ValueError(f"Move {name} away from the edge or ice")
        if (self.old_road[0] != self.xy("fork") or self.old_road[-1] != self.xy("radio")
                or any(shore(x, y) < 1.08 or abs(x) > 180 or abs(y) > 148 for x,y in self.old_road)):
            raise ValueError("The old road must connect the fork and the radio over dry land")

    def xy(self, name):
        return tuple(self.paths[self.points[name]["path"]][self.indices[name]])

    def openings(self, x, y, d, routes):
        # The wind has almost erased the old road. Leave clearance between
        # trunks but do not paint another pair of deep runner tracks there.
        np.minimum(d, routes([self.old_road], x, y), out=d)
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
        for anchor in self.props.values():
            a,b = anchor["xy"]
            pad = anchor["pad"]
            target = anchor.get("floor", sample(z, a,b))
            weight = 1-smooth((np.hypot(x-a,y-b)-pad)/max(8.,pad*1.3))
            z += (target-z)*weight*smooth((shore-1.005)/.050)
        return z

    def track(self, x, y, d, routes):
        # The old road still has a visible mouth, but tracks fade into fresh
        # snow. The more convincing ruts curve onto the wrong branch.
        a,b = self.old_road[0]
        erased = smooth((np.hypot(x-a,y-b)-5.)/25.)
        return np.minimum(d, routes([self.old_road[:18]], x, y)+.34+2.6*erased)

    def dark(self, x, y):
        # Gaps in the lantern chain let the blizzard obscure the return path.
        return y < -26 and -79 < x < 82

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
        doc["old_road"] = [[x,y,round(ground(x,y),4)] for x,y in self.old_road]
