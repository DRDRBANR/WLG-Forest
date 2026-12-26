"""Portable preflight for the WLG UE profile. No GPU or Unreal process required."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import launch
import preview
import ue_clas as clas

ROOT = HERE.parents[1]


class Profile(unittest.TestCase):
    def test_profiles_cannot_overlap(self):
        for other in ("--safe", "--clas"):
            with mock.patch.object(sys, "argv", ["launch.py", "--forest", other, "--engine", "none"]):
                with self.assertRaisesRegex(ValueError, "Choose one forest profile"):
                    launch.main()

    def test_asset_pairing(self):
        packages = clas.overrides(ROOT/"Unreal")
        self.assertEqual(len(packages), 16)
        for key in clas.KINDS:
            self.assertIn(clas.KIT/(key+".uasset"), packages.values())
        for relative, staged in packages.items():
            self.assertNotEqual(clas.digest(ROOT/"Unreal"/relative), clas.digest(staged))

    def test_changed_source_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td)/clas.BASE/clas.ASSETS[0]
            dest.parent.mkdir(parents=True)
            dest.write_bytes(b"\xc1\x83\x2a\x9e"+"stale".encode())
            with self.assertRaisesRegex(ValueError, "Stale Nanite"):
                clas.overrides(Path(td))

    def test_windows_profile(self):
        ini = (ROOT/"Unreal/Config/DefaultEngine.ini").read_text()
        boosted = clas.engine_ini(ini)
        for key in ("r.RayTracing=True","r.Nanite.ProjectEnabled=True","r.SkinCache.CompileShaders=True",
                    "r.RayTracing.Shadows=True","r.RayTracing.Nanite.Mode=2",
                    "r.RayTracing.Shadows.EnableMaterials=1","r.RayTracing.Shadows.EnableTwoSidedGeometry=1",
                    "r.RayTracing.Shadows.Lights.Directional=1","r.RayTracing.Shadows.Lights.Point=0",
                    "+D3D12TargetedShaderFormats=PCD3D_SM6","DefaultGraphicsRHI=DefaultGraphicsRHI_DX12"):
            self.assertEqual(boosted.splitlines().count(key), 1)
        self.assertNotIn("r.RayTracing=False", boosted)
        self.assertIn("r.RayTracing=False", ini)
        self.assertIn("r.Nanite.ProjectEnabled=False", ini)
        self.assertIn("DefaultGraphicsRHI=DefaultGraphicsRHI_DX11", ini)
        with self.assertRaises(ValueError):
            clas.engine_ini(ini + "\nr.RayTracing=True")

    def test_quoted_command(self):
        exe = r"C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
        log = r"D:\My Games\test.log"
        cmd = launch.session_command([exe,"p","-game","-dx12","-sm6"],["stat fps"],log,True)
        self.assertIn('-abslog="'+log+'"',cmd)
        self.assertIn('-ExecCmds="stat fps"',cmd)
        self.assertIn('-csvExecCmds="90:r.RayTracing.Nanite.Mode,',cmd)
        self.assertNotIn('-csv',launch.session_command([exe],[],log))

    def test_dx11_cannot_request_clas(self):
        with mock.patch.object(sys, "argv", ["launch.py", "--safe", "--clas", "--engine", "none"]):
            with self.assertRaisesRegex(ValueError, "DX11"):
                launch.main()

    def test_both_maps_in_both_profiles(self):
        # Minimal template fixture keeps Epic's FirstPerson files out of the repo.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"Engine/Build").mkdir(parents=True)
            (root/"Engine/Build/Build.version").write_text('{"MajorVersion":5,"MinorVersion":9}')
            fp = root/"Templates/TP_FirstPersonBP"
            high = root/"Templates/TemplateResources/High"
            for rel in ["Blueprints/BP_FirstPersonGameMode","Blueprints/BP_FirstPersonCharacter",
                        "Blueprints/BP_FirstPersonPlayerController","Blueprints/BP_FirstPersonCameraManager",
                        "Anims/ABP_FP_Copy"]:
                p = fp/"Content/FirstPerson"/(rel+".uasset")
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(b"fixture")
            for rel in ["Input/Content/IMC_Default","Input/Content/IMC_MouseLook",
                        "Input/Content/Actions/IA_Move","Characters/Content/Mannequins/Meshes/SKM_Manny_Simple"]:
                p = high/(rel+".uasset")
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(b"fixture")
            (fp/"Config").mkdir()
            (fp/"Config/DefaultInput.ini").write_text("EnhancedPlayerInput\n")
            for rel in (["WLGForest.uproject", "Config/DefaultEngine.ini"] +
                        [str(clas.BASE/p) for p in clas.ASSETS] +
                        ["Content/WLG_Dusk/Maps/L_"+name+".umap" for name in ("BlueHour","Ridge")]):
                dst = root/"Unreal"/rel
                dst.parent.mkdir(parents=True,exist_ok=True)
                dst.write_bytes((ROOT/"Unreal"/rel).read_bytes())
            for name in ("BlueHour","Ridge"):
                level = "/Game/WLG_Dusk/Maps/L_"+name
                with mock.patch.object(preview, "LEVEL",level):
                    normal = preview.prepare(root, root).parent
                    enhanced = preview.prepare(root,root,profile=clas).parent
                    forest = preview.prepare(root,root,profile=clas.Forest).parent
                self.assertEqual(len({normal, enhanced, forest}),3)
                self.assertNotEqual(normal, enhanced)
                for folder in (normal, enhanced, forest):
                    config = (folder/"Config/DefaultEngine.ini").read_text()
                    self.assertIn("GameDefaultMap="+level,config)
                    self.assertIn("GlobalDefaultGameMode="+preview.GAME_MODE,config)
                    self.assertEqual("r.RayTracing.Nanite.Mode=2" in config, folder==enhanced)
                    self.assertEqual("r.RayTracing=True" in config, folder==enhanced)
                    self.assertEqual("r.Nanite.ProjectEnabled=True" in config, folder!=normal)
                    self.assertEqual("DefaultGraphicsRHI_DX12" in config, folder!=normal)
                    inputs = (folder/"Config/DefaultInput.ini").read_text()
                    self.assertEqual("Key=F8" in inputs, folder==enhanced)
                for rel, src in clas.overrides(root/"Unreal").items():
                    self.assertEqual(clas.digest(normal/rel),clas.digest(root/"Unreal"/rel))
                    self.assertEqual(clas.digest(enhanced/rel),clas.digest(src))
                    self.assertEqual(clas.digest(forest/rel),clas.digest(src))


if __name__ == "__main__":
    unittest.main()
