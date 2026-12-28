"""Use the local UE 5.9 first-person mannequin without replacing the Story pawn."""
from pathlib import Path
import shutil
import tempfile

TEMPLATE = Path("Templates/TemplateResources/High/Characters/Content/Mannequins")
DEST = Path("Content/Characters/Mannequins")
MESH = Path("Meshes/SKM_Manny_Simple.uasset")
REQUIRED = (
    MESH, Path("Meshes/SK_Mannequin.uasset"), Path("Anims/Unarmed/ABP_Unarmed.uasset"),
    Path("Anims/Unarmed/BS_Idle_Walk_Run.uasset"), Path("Anims/Unarmed/MM_Idle.uasset"),
    Path("Rigs/CR_Mannequin_FootIK.uasset"), Path("Rigs/PA_Mannequin.uasset"),
    Path("Materials/Manny/MI_Manny_01_New.uasset"), Path("Materials/Manny/MI_Manny_02_New.uasset"),
)


def _packages(n, engine):
    root = n.preview.local_file(engine, TEMPLATE)
    if not all(n.preview.local_file(root, name).is_file() for name in REQUIRED):
        return {}
    files = {}
    # Keep the original /Game paths for skeleton, preview mesh, materials,
    # control rigs and locomotion. No template game mode, inputs or weapons.
    for folder in ("Meshes", "Materials", "Rigs", "Textures", "Anims/Unarmed"):
        for item in n.preview.local_file(root, Path(folder)).rglob("*"):
            name = item.relative_to(root)
            if (item.suffix not in (".uasset", ".uexp", ".ubulk") or "Attack" in name.parts
                    or item.stem in ("MM_WallJump", "MM_Dash")):
                continue
            src = n.preview.local_file(root, name)
            if src.suffix == ".uasset":
                with src.open("rb") as stream:
                    if stream.read(4) != bytes.fromhex("c1832a9e"):
                        return {}  # e.g. Git LFS pointers in a source distribution
            files[name] = src
    return files


def install(n, project, engine):
    # The source-built editor can lack Feature Packs even when the stock
    # installation on the same PC includes the matching 5.9 template.
    for candidate in (engine, Path.home() / "Epic Games/UE_5.9"):
        try:
            packages = _packages(n, candidate)
        except OSError:
            continue
        if packages:
            break
    else:
        print("WLG_BODY: шаблон UE 5.9 недоступен. Сохраняю текущий вид от первого лица.")
        return False

    root = n.preview.local_file(project, DEST)
    pending = []
    for name, src in packages.items():
        dst = n.preview.local_file(root, name)
        if dst.exists():
            n.require(dst.is_file(), f"Ожидался файл шаблона: {dst}")
            continue  # Local editor saves belong to the user.
        pending.append((src, dst))
    if pending:
        # Prepare outside Content. Publish the mesh last so an interrupted
        # first install cannot expose a skeleton without its dependencies.
        with tempfile.TemporaryDirectory(dir=project, prefix=".wlg-manny-") as tmp:
            ready = []
            for src, dst in pending:
                staged = Path(tmp) / dst.relative_to(root)
                staged.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, staged)
                n.require(n.sha(staged) == n.sha(src), f"Повреждён пакет персонажа: {src}")
                ready.append((staged, dst))
            for staged, dst in sorted(ready, key=lambda pair: pair[1] == root / MESH):
                dst.parent.mkdir(parents=True, exist_ok=True)
                if not dst.exists():
                    staged.rename(dst)
    print(f"WLG_BODY: Manny, добавлено пакетов {len(pending)}.")
    return True
