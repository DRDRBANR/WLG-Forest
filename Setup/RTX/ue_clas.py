"""Optional UE 5.9 NVIDIA cluster RT profile. The regular map stays byte-identical."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FOLDER = "PreviewCLAS"
KIT = HERE/"Nanite"
KINDS = ("TaigaFir", "TaigaPine", "TaigaYoung", "TaigaFestive")
DECOR = ("Lamp", "Cranberry", "Gilt", "PineNeedles")
ASSETS = [f"Imports/{k}/{k}/StaticMeshes/{k}.uasset" for k in KINDS]
ASSETS += [f"Materials/M_Taiga{k}.uasset" for k in ("Bark", "Needle", "Snow", "Tips")]
ASSETS += [f"Imports/TaigaFestive/TaigaFestive/Materials/{k}.uasset" for k in DECOR]
ASSETS = ["WLG_Dusk/" + name for name in ASSETS]
ASSETS += [f"WLG_Dusk/Materials/M_{k}.uasset" for k in ("Window", "Lantern", "Bulb")]
ASSETS.append("WLG_Prototype/Common/M_WarmGlass.uasset")
BASE = Path("Content")
# The first samples during shader warm-up may still show zero. F8 repeats in game.
PROBE = (' -csvCaptureFrames=240 -csvExecCmds="90:r.RayTracing.Nanite.Mode,90:r.RayTracing.Shadows,'
         '120:stat dumpnonframe NaniteRayTracing,220:stat dumpnonframe NaniteRayTracing"')


def digest(path):
    raw = path.read_bytes()
    if not raw.startswith(b"\xc1\x83\x2a\x9e"):
        raise ValueError(f"Missing Unreal package {path.name}. Check git lfs pull.")
    return hashlib.sha256(raw).hexdigest()


def pack(editor):
    """Maintainer command, only for a newly baked, private staging project."""
    if not (editor/".wlg-bake-crowns").is_file() or not (editor/".wlg-local-first-person").is_file():
        raise ValueError("Select the project used for BakeCrowns.py.")
    counts = json.loads((editor/"WLG-Crowns.json").read_text(encoding="utf-8"))
    if (set(counts) != set(KINDS) or min(counts.values()) < 100000
            or sum(counts.values()) < 3000000):
        raise ValueError("Incomplete Nanite rebuild.")
    if set(json.loads((editor/"WLG-Crown-MIC.json").read_text(encoding="utf-8"))) != set(DECOR):
        raise ValueError("Check festive material overrides.")
    digests = {name: [digest(ROOT/"Unreal"/BASE/name), digest(editor/BASE/name)] for name in ASSETS}
    if any(old == new for old, new in digests.values()):
        raise ValueError("Unchanged Nanite package. Verify the staging project.")
    KIT.mkdir(exist_ok=True)
    for name in ASSETS:
        shutil.copyfile(editor/BASE/name, KIT/Path(name).name)
    (KIT/"manifest.json").write_text(json.dumps({"triangles": counts, "assets": digests},
                                            indent=2)+"\n", encoding="utf-8")


def overrides(base):
    manifest = json.loads((KIT/"manifest.json").read_text(encoding="utf-8"))
    if set(manifest["triangles"]) != set(KINDS) or min(manifest["triangles"].values()) < 100000:
        raise ValueError("Update the volumetric crown packages with Connect.")
    result = {}
    for name in ASSETS:
        relative = BASE/name
        overlay = KIT/relative.name
        if [digest(base/relative), digest(overlay)] != manifest["assets"][name]:
            raise ValueError("Stale Nanite variant for "+relative.name+
                             ". Use Play-Windows.cmd or rebuild the RTX crowns.")
        result[relative] = overlay
    print("WLG 0.4.3 | 3D needles | Nanite source:", manifest["triangles"])
    return result


def engine_ini(ini, *, shadows=True):
    # Initialization-only settings must exist before RHI creation, not in -ExecCmds.
    changes = {
        "DefaultGraphicsRHI": "DefaultGraphicsRHI_DX12\n-D3D12TargetedShaderFormats=PCD3D_SM5\n+D3D12TargetedShaderFormats=PCD3D_SM6",
        "r.RayTracing": "True\nr.SkinCache.CompileShaders=True\nr.RayTracing.Shadows=True",
        "r.Nanite.ProjectEnabled": "True",
        "r.AntiAliasingMethod": "4",
    }
    if not shadows:
        del changes["r.RayTracing"]
    for key, value in changes.items():
        ini, count = re.subn(r"(?im)^"+re.escape(key)+r"[ \t]*=.*$", key+"="+value, ini)
        if count != 1:
            raise ValueError("Check UE project setting " + key)
    if not shadows:
        return ini.rstrip()+"\n\n[SystemSettings]\nr.Nanite=1\n"
    # Only the moon casts RT shadows. Evaluate both sides of the actual needles.
    return ini.rstrip() + """

[SystemSettings]
r.Nanite=1
r.Nanite.AllowMaskedMaterials=1
r.RayTracing.Nanite.Mode=2
r.RayTracing.Nanite.CLASBufferSize=256
r.RayTracing.Nanite.CLAS.QualityScaling=1
r.RayTracing.Geometry.InstancedStaticMeshes=1
r.RayTracing.Shadows.Supported=1
r.RayTracing.Shadows.Lights.Directional=1
r.RayTracing.Shadows.Lights.Point=0
r.RayTracing.Shadows.Lights.Spot=0
r.RayTracing.Shadows.Lights.Rect=0
r.RayTracing.Shadows.EnableMaterials=1
r.RayTracing.Shadows.EnableTwoSidedGeometry=1
r.RayTracing.Shadows.SamplesPerPixel=1
"""


def input_ini(ini):
    return ini.rstrip()+"""

[/Script/Engine.PlayerInput]
+DebugExecBindings=(Key=F7,Command="stat NaniteRayTracing")
+DebugExecBindings=(Key=F8,Command="stat dumpnonframe NaniteRayTracing")
"""


class Forest:
    """Same volumetric crowns on Metal or DX12 with rasterized shadows."""
    FOLDER = "PreviewForest"
    overrides = staticmethod(overrides)

    @staticmethod
    def engine_ini(ini):
        return engine_ini(ini, shadows=False)

    @staticmethod
    def input_ini(ini):
        return ini


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack", type=Path, help="copy only the staged Nanite packages")
    p.add_argument("--forest", type=Path, help="prepare in-game Nanite preview using installed UE")
    args = p.parse_args()
    if args.pack:
        pack(args.pack.resolve(strict=True))
    if args.forest:
        sys.path.insert(0, str(ROOT/"Setup/Playtest"))
        import preview
        print(preview.prepare(ROOT, args.forest.resolve(strict=True), profile=Forest))
    else:
        overrides(ROOT/"Unreal")
