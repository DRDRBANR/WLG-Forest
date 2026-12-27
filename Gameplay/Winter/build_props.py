"""Static staging for L_Story. All positions are in metres, +X faces the viewer.

Only build() needs UE. Keep plan() independent so socket positions, visibility,
coverage of Models.tsv and route clearance can be checked before opening a map.
"""
import math
from typing import NamedTuple


class Frame(NamedTuple):
    p: tuple
    yaw: float = 0.

    def at(self, x=0., y=0., z=0., yaw=0.):
        a = math.radians(self.yaw)
        c, s = math.cos(a), math.sin(a)
        u, v, w = self.p
        return Frame((u+c*x-s*y, v+s*x+c*y, w+z), self.yaw+yaw)


class Piece(NamedTuple):
    stage: str
    name: str
    origin: Frame
    size: tuple = (1.,1.,1.)
    paint: str = ""
    solid: bool = False
    merge: bool = False


class Lamp(NamedTuple):
    stage: str
    origin: Frame
    power: float
    radius: float
    color: tuple


def plan(doc):
    if doc.get("level") != "Story":
        raise ValueError("Expected the Story terrain")
    items, lamps = [], []
    anchors = {name: Frame(tuple(q["p"]), q["yaw"]) for name, q in doc["props"].items()}

    def put(name, origin, **kwargs):
        items.append(Piece(stage, name, origin, **kwargs))
        return origin

    def timber(origin, size, paint="Walnut", solid=False):
        put("Cube", origin, size=size, paint=paint, solid=solid)

    def lamp(origin, power, radius, color=(1.,.51,.21)):
        lamps.append(Lamp(stage, origin, power, radius, color))

    def room(x):
        # Closed cutaway stages outside the surface play space. The interior
        # faces sit at ±4 m and the floor and ceiling are 3.2 m apart.
        root = Frame((x,0.,-60.))
        timber(root.at(z=-.1), (8.4,8.4,.2), solid=True)
        timber(root.at(z=3.3), (8.4,8.4,.2), "Biscuit", True)
        for angle in (0.,90.,180.,270.):
            wall = root.at(yaw=angle)
            timber(wall.at(4.1,0,1.6), (.2,8.2,3.2), "Balsam", True)
            timber(wall.at(3.98,0,.37), (.04,8.,.74), "Walnut")
            timber(wall.at(3.952,0,.76), (.077,8.,.045), "Biscuit")
            timber(wall.at(3.95,0,3.08), (.10,8.,.24))
        for y in (-2.35,0,2.35):
            timber(root.at(0,y,3.09), (7.9,.155,.20))
        # Two-tone woven border under the table / fireplace.
        timber(root.at(1.,0,.006), (2.78,3.34,.012), "Stocking")
        timber(root.at(1.,0,.013), (2.58,3.14,.005), "Biscuit")
        timber(root.at(1.,0,.017), (2.51,3.07,.004), "Stocking")
        lamp(root.at(-.3,.3,2.58), 13., 6.4, (1.,.66,.44))
        return root

    def plinth(base, height):
        # Weathered post and a cap, with its top exactly at the prop pivot.
        timber(base.at(z=height*.5-.05), (.22,.22,height+.04))
        timber(base.at(z=height-.033), (.43,.48,.066))
        return base.at(z=height)

    # Socket offsets below are resolved through the GLB node hierarchy, in
    # Unreal axes. Keep FT95_Edit's firewood in its loaded rest pose.
    stage = "Apartment"
    apt = room(0.)
    hearth = put("Hearth", apt.at(3.50,0,0,180))
    put("Receiver", hearth.at(.056,-.434,1.266))
    put("Postcard", hearth.at(.121,.36,1.322,-5))
    put("Basket", hearth.at(.29,1.35,0,-13))
    put("Chair", apt.at(1.82,1.27,.019,-42))
    desk = put("Desk", apt.at(.80,-3.50,0,90))
    put("Cup", desk.at(.271,-.671,.766))
    jar = put("Jar", desk.at(.25,.60,.766))
    put("Note", jar.at(.039,0,.111))
    put("Window", apt.at(.8,-3.805,1.40,90))
    put("Window", apt.at(3.80,2.15,.88,180))
    put("Portal", apt.at(1.70,3.70,0,-90))
    mat = put("Mat", apt.at(1.70,3.20,0,-90))
    put("Snowball", mat.at(.153,-.216,.076))
    lamp(hearth.at(.72,0,.40), 2.0, 3.5, (1.,.226,.049))
    lamp(desk.at(.46,0,1.20), .79, 2.3, (.27,.57,1.))

    # Second side of the apartment cut. The real pawn stays on walkable snow.
    # Face into the firs first, with the rack well outside the walking FOV.
    stage = "Threshold"
    porch = doc["waypoints"]["portal"]
    start = Frame(tuple(porch["p"]), porch["yaw"]+63.)
    frame = put("PortalFrame", start.at(1.55, yaw=180.))
    put("PortalLeaf", frame.at(.059,.496,.028))
    put("Mat", frame.at(.50,0,.003))
    # A short, warm vestibule hides the cut to the exterior. Only the walls
    # block movement. The real ground stays under the mat for the floor trace.
    for sign in (-1,1):
        timber(frame.at(-.035,sign*1.065,1.4), (.12,1.03,2.8), "Balsam", True)
        timber(frame.at(.05,sign*1.085,.37), (.06,.94,.74))
        timber(frame.at(.065,sign*1.085,.76), (.077,.94,.045), "Biscuit")
        timber(frame.at(1.37,sign*1.58,1.4), (2.92,.12,2.8), "Balsam", True)
    timber(frame.at(-.035,0,2.48), (.12,1.11,.64), "Balsam")
    timber(frame.at(2.77,0,1.4), (.12,3.10,2.8), "Balsam", True)
    timber(frame.at(1.39,0,2.80), (2.93,3.22,.10), "Biscuit")
    timber(frame.at(1.39,0,-.038), (2.78,3.08,.08))
    lamp(frame.at(1.30,-.46,2.31), 10., 3., (1.,.57,.29))

    stage = "Finale"
    put("Cat", apt.at(2.03,-.74,.019,153))

    stage = "Dryer"
    dryer = put("Dryer", anchors["dryer"])
    shirt = put("Shirt", dryer.at(.318,.152,1.008))
    for pin in (.134,-.136):
        put("Peg", shirt.at(0,pin,-.008))
    put("Pocket", shirt.at(.052,.085,-.37))
    put("Net", dryer.at(.347,-.274,.017,180))
    put("Radio", dryer.at(.381,-.529,.909))
    lamp(dryer.at(.83,.23,1.51), 1.15, 3.4)

    stage = "Chatters"
    gate = put("Gate", anchors["chatters"].at(y=.72))
    post = plinth(gate.at(.56,-.63), .92)
    put("MittenL", post.at(0,-.093))
    put("MittenR", post.at(0,.093))
    put("Ember1001", post.at(.035,.093,.198))
    for i in range(8):
        put("EmberGold", gate.at(.64+.25*math.cos(i*1.41), -.34+.22*i, 1.36+.24*math.sin(1.77*i)))
    lamp(gate.at(.83,.11,1.44), .58, 2.7, (1.,.61,.14))

    stage = "Jar"
    sign = put("MillSign", anchors["jar"].at(-.18,.06))
    put("Ad", sign.at(.219,-.123,1.618))
    put("Jar", plinth(anchors["jar"].at(.26,-.32), .99))
    put("BotRed", sign.at(.38,-.16,1.36,14))
    put("BotRed", sign.at(.26,-.59,1.60,-19))
    lamp(sign.at(.94,.16,1.71), .88, 3.4)

    stage = "Jaeger"
    # The -X ladder goes towards the lake. Set the feet down on the ice,
    # leaving the deck 27 cm above the bank and room for the approach.
    pier = put("Pier", anchors["jaeger"].at(-.94,0,doc["lake"]["water"]-anchors["jaeger"].p[2]))
    ranger = put("Ranger", pier.at(.24,-.48,.434))
    put("Call", ranger.at(.365,.309,.982))
    put("Journal", pier.at(.65,.44,.434,-13))
    for side in (-1,1):
        lamp(pier.at(-1.68,.97*side,1.35), 1.65, 3.4)
    put("Arrow", anchors["jaeger"].at(1.48,.16,.004,-90))

    stage = "Sleds"
    sled = put("FT95_Edit", Frame(anchors["sleds"].p, doc["waypoints"]["sleds"]["yaw"]))
    put("Mirror", sled.at(.3725,-.284,.791,167))
    put("StartRope", sled.at(1.24,0,-.009,180))
    for side, turn in ((-1,18),(1,-12)):
        duck = put("Duck", sled.at(-.83,side*.903,0.,turn))
        put("DuckNet", duck.at(-.095,.147,.0096))
    lamp(sled.at(.14,-1.,1.61), 1.72, 4.1)

    stage = "SouthRidge"
    drift = put("Drift", anchors["south_ridge"])
    put("MittenR", drift.at(.401,.110,.2465))
    put("Tracks", drift.at(1.74,.19,.004,180))
    put("Duck", drift.at(1.10,-.31,0,149))
    put("Ember1001", drift.at(.396,.121,.46))
    lamp(drift.at(.73,.135,.48), .087, 1.45, (1.,.51,.105))

    stage = "StreamHouse"
    house = put("WalkableCabin", anchors["stream_house"], solid=True)
    lamp(house.at(5.87,0,2.41), doc["lights"]["porch_cd"], 5.5)

    stage = "Cards"
    studio = room(40.)
    table = put("Table", studio.at(.4,0,.019,180))
    put("Plate", table.at(.34,.18,.77))
    put("Pasta", table.at(.41,.18,.789))
    put("ForkTool", table.at(.278,-.09,.77))
    put("Cup", table.at(-.136,-.48,.77))
    for i, card in enumerate(("Net","Dryer","Blank")):
        put("Card"+card, table.at(-.214,.04+.192*i,.81))
    for i, token in enumerate(("MiniNet","MiniDryer","MiniJar")):
        put(token, table.at(.041,.04+.192*i,.77))
    for y in (-.43,.43):
        put("Chair", table.at(-.75,y))
    put("Chair", table.at(0,-1.15,0,90))
    put("Window", studio.at(.30,3.8,.90,-90))
    put("Window", studio.at(-.9,-3.8,.90,90))
    wc = put("WC", studio.at(3.80,1.25,0,180))
    robe = put("Robe", studio.at(3.53,-.19,.47,180))
    timber(robe.at(-.158,0,1.38), (.57,.084,.085))
    put("Wand", robe.at(.202,.504,.655))
    lamp(table.at(.13,.14,2.04), 2.57, 2.84)
    lamp(wc.at(.26,0,.13), .13, 1.70, (1.,.295,.048))

    stage = "Raid"
    yard = Frame(tuple(doc["waypoints"]["raid"]["p"]), doc["waypoints"]["raid"]["yaw"])
    put("Orange", yard.at(-.96,2.70,.87,10))
    for i in range(5):
        put("Log", yard.at(-.45+(i%3)*.12+(i//3)*.06, -2.61, .101*(i//3), 91+i%2*4))

    stage = "Escape"
    # Approach from the mill. Keep both sleds off the traversable trail.
    gate = put("TwinGate", anchors["escape"].at(-.68,0,0,23))
    cargo = put("FT95_Edit", gate.at(1.20,-.962,0,-12))
    put("Duck", cargo.at(-.558,0,.573,22))
    pilot = put("LightSled", gate.at(.99,.962,0,-18))
    put("Ember1001", pilot.at(-.021,0,.2525))
    lamp(gate.at(1.17,.03,2.85), 4.1, 5.)

    stage = "Fork"
    put("Fork", anchors["fork"].at(yaw=-51))

    stage = "Lost"
    lost = doc["waypoints"]["lost"]["p"]
    put("BentFir", Frame((lost[0]-2.2,lost[1]+1.8,lost[2]-.07),-32.))

    stage = "Radio"
    radio = put("Radio", plinth(anchors["radio"], .71))
    put("Loop", anchors["radio"].at(z=.003))
    # No persistent light on the wrong trail. The actor tag lets gameplay
    # reveal the entire reply at once, including the point on the antenna.
    put("EmberViolet", radio.at(.003,-.02,.2401), merge=True)
    put("Heart", radio.at(.024,-.02,.392), merge=True)
    for i in range(1,11):
        t = i*.51
        put("EmberViolet", radio.at(.15+.45*math.sin(t), i*.31, .31+.122*i+.22*math.cos(t*2)), merge=True)
    return items, lamps


def build(doc, meshes):
    """Place the static story pass in the current, unsaved L_Story level."""
    import unreal as ue
    items, lamps = plan(doc)
    models = dict(meshes)
    models["Cube"] = ue.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
    models["WalkableCabin"] = ue.EditorAssetLibrary.load_asset("/Game/WLG_Dusk/Imports/SM_WalkableCabin")
    window = ue.EditorAssetLibrary.load_asset("/Game/WLG_Dusk/Materials/M_Window")
    missing = {part.name for part in items if not models.get(part.name)}
    if missing or not window:
        raise RuntimeError(f"Missing Story meshes {sorted(missing)} or WLG window material")
    paints = {}
    for color in sorted({part.paint for part in items if part.paint}):
        slot = models["Hearth"].get_material_index("M_Hm"+color)
        if slot < 0 or not models["Hearth"].get_material(slot):
            raise RuntimeError("Hearth needs M_Hm"+color)
        paints[color] = models["Hearth"].get_material(slot)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    result, counts = [], {}

    def spawn(cls, origin, stage, name, merge=False):
        pos = ue.Vector(*(100.*value for value in origin.p))
        actor = actors.spawn_actor_from_class(cls, pos, ue.Rotator(yaw=origin.yaw))
        label = "WLG_"+stage+"_"+name
        if not actor:
            raise RuntimeError("Failed to place "+label)
        n = counts[label] = counts.get(label, 0) + 1
        actor.set_actor_label(label if n == 1 else label+f"_{n:02d}")
        actor.set_folder_path("WLG_Story/Scenes/"+stage)
        tags = ["WLG_Story", "WLG_"+stage]
        if name in ("PortalLeaf", "PortalFrame", "Dryer"):
            tags.append("WLG_Prop="+name)
        if stage in ("Threshold","Finale","Dryer"):
            actor.set_actor_hidden_in_game(True)
        if merge:
            tags.append("WLG_Merge")
            actor.set_actor_hidden_in_game(True)
        actor.set_editor_property("tags", [ue.Name(t) for t in tags])
        result.append(actor)
        return actor

    for part in items:
        actor = spawn(ue.StaticMeshActor, part.origin, part.stage, part.name, part.merge)
        comp = actor.static_mesh_component
        if part.name == "PortalLeaf":
            comp.set_mobility(ue.ComponentMobility.MOVABLE)
        comp.set_static_mesh(models[part.name])
        if part.paint:
            actor.set_actor_scale3d(ue.Vector(*part.size))
            comp.set_material(0, paints[part.paint])
        if part.name == "WalkableCabin":
            for i,slot in enumerate(comp.get_material_slot_names()):
                mat = comp.get_material(i)
                if "lamp" in (str(slot)+(mat.get_name() if mat else "")).lower():
                    comp.set_material(i, window)
        comp.set_collision_profile_name("BlockAll" if part.solid else "NoCollision")
        if part.solid and part.stage == "Threshold":
            actor.set_editor_property("tags", list(actor.get_editor_property("tags")) + [ue.Name("WLG_JambWall")])
        actor.set_actor_enable_collision(part.solid and part.stage != "Threshold")
        if part.name.startswith(("Ember","BotRed","Tracks","Arrow","Loop","Heart")):
            comp.set_cast_shadow(False)
        if part.name != "WalkableCabin":
            # Use generous limits for large forms, cull the complex 2 cm
            # characters when they are already below one pixel in a wide view.
            limit = 2600. if part.name.startswith(("Ember","BotRed","Peg")) else 9400.
            comp.set_cull_distance(limit)

    for lamp in lamps:
        actor = spawn(ue.PointLight, lamp.origin, lamp.stage, "Glow")
        light = actor.get_component_by_class(ue.PointLightComponent)
        light.set_mobility(ue.ComponentMobility.MOVABLE)
        light.set_intensity_units(ue.LightUnits.CANDELAS)
        light.set_intensity(lamp.power)
        light.set_light_color(ue.LinearColor(*lamp.color,1.))
        light.set_cast_shadows(False)
        light.set_specular_scale(0.)
        light.set_attenuation_radius(lamp.radius*100.)
        light.set_editor_property("source_radius", 15.)
        light.set_editor_property("max_draw_distance", 5200.)
        light.set_editor_property("max_distance_fade_range", 2300.)
        light.set_volumetric_scattering_intensity(.055)
    ue.log(f"WLG Story placed {len(items)} actors and {len(lamps)} lights")
    return result
