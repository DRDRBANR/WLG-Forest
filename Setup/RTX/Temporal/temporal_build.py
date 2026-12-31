"""Build the experimental TSR bridge beside a verified Native installation."""
import argparse
import codecs
import configparser
import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "Display"), str(HERE.parent / "Integrated")]
import display
from temporal_patch import WINTER, WINTER_HEADERS, story_floor

PLUGIN = Path("Plugins/WLGNativeForest")
VENDOR = Path("External/NVIDIA")
DESCRIPTOR = Path("WLGForest.uproject")
STAGED = ".wlg-temporal-inputs.json"
STAMP = ".wlg-temporal-build.json"
# Bump FORMAT when the staged layout changes. Build flags and diagnostics
# must not move a valid project away from CMake's absolute cache paths.
FORMAT = "WLG-TemporalForest-1"
LEGACY_BUILDER = "b3288ebfd89bb57aa60b1401b6a29e46a9bcf2f807413a7579018ae5f499c180"
AUTHORING = ("Config", "Content", "Source")
PATCH_FILES = ("temporal_patch.py", "WLGTemporalLens.h", "WLGForestLight.h", "WLGLightingView.h",
               "near_camera.py", "forest_lighting.py", "WLGForestLighting.hlsli", "forest_range.py",
               "forest_shutdown.py", "WLGTestLocale.h")
VENDOR_CHECKS = (VENDOR / "tests/shaders/headers_shared.comp.hlsl", VENDOR / "tests/dx12_backend_test.cpp")

# SHA-256 before and after the UE 5.9 resave. Temporal levels are editable:
# update only the two untouched, shipped maps, never a user's saved revision.
FOG_MAPS = {
    "BlueHour": ("e5e930c932cf3edcfc0f1f0e85788e161e12e8c3a5931b0e9707110ffb30c16b",
                 "dc15b1ea68be5c585e17acee4974c19f1d869727bc6bc98323c00afae59fec74"),
    "Ridge": ("d979b964460b9b971d37ef638edc57f1c0a7c81855e653e7a722a997cae00af9",
              "55cbe6e7663ca63408404215c560eef9e0f2ed1820793bec4de834b4e149877b"),
}


def _file(n, base, rel):
    rel = Path(rel)
    n.require(rel.parts and not rel.anchor and ".." not in rel.parts, "Invalid project path.")
    return n.preview.local_file(n.preview.checked(base), rel)


def ensure_project_utf8(n, project):
    """Run only on a verified, idle Temporal project, before UBT or editor launch."""
    n.require(project == n.PROJECT.with_name("TemporalForest"), "Unexpected descriptor destination.")
    path = _file(n, project, DESCRIPTOR)
    raw = path.read_bytes()
    # UE can resave a non-ASCII description as Unicode. UBT accepts UTF-8
    # with or without a BOM. UTF-32 LE shares its first two bytes with UTF-16.
    if raw.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        encoding = "utf-32"
    elif raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    else:
        encoding = "utf-8-sig"
    try:
        text = raw.decode(encoding)
        # Match UBT's comments and trailing commas for validation only. Keep
        # the user's exact text, including line endings and plugin settings.
        if "/" in text:
            text_check = re.sub(r'("(?:[^"\\]|\\.)*")|//[^\r\n]*|/\*.*?\*/',
                                lambda m: m[1] or " ", text, flags=re.S)
        else:
            text_check = text
        doc = json.loads(re.sub(r',(?=\s*[}\]])', '', text_check))
    except (UnicodeError, json.JSONDecodeError) as exc:
        prefix = raw[:4].hex(" ").upper() or "пусто"
        raise ValueError(f"{path}: не удалось прочитать проект (начало {prefix}). "
                         f"Файл оставлен без изменений. {exc}") from exc
    n.require(isinstance(doc, dict) and "FileVersion" in doc,
              f"{path}: нет FileVersion. Файл оставлен без изменений.")
    if encoding == "utf-8-sig":
        return
    n.require(path.stat().st_nlink == 1, f"Refusing a hard-linked descriptor: {path}")
    backup = _file(n, project, Path("Saved/Backups") / f"WLGForest-{n.engine_patch.digest(raw)[:16]}.uproject.bak")
    backup.parent.mkdir(parents=True, exist_ok=True)
    if not backup.exists():
        with backup.open("xb") as out:
            out.write(raw)
    n.require(backup.read_bytes() == raw, f"Не удалось подтвердить резервную копию {backup}.")
    n.require(_file(n, project, DESCRIPTOR).read_bytes() == raw,
              f"{path} изменился при проверке. Повторите запуск.")
    n.engine_patch.write(path, text.encode("utf-8"))
    print(f"WLG | {path.name}: {encoding.upper()} -> UTF-8. Резервная копия: {backup}", flush=True)


def install_story_floor(n, project):
    """Adapt only the stock controller in the editable Temporal copy."""
    name = Path("Source/WLGForest/WLGForest.cpp")
    target = _file(n, project, name)
    baseline = _file(n, n.PROJECT, name)
    if not baseline.is_file() or not target.is_file():
        return
    original = baseline.read_bytes()
    updated = story_floor(original)
    current = target.read_bytes()
    if current == updated:
        return
    n.require(project == n.PROJECT.with_name("TemporalForest") and
              current in (original, story_floor(original, old_reset=True), story_floor(original, old_input=True), story_floor(original, old_input=True, old_speed=True),
                          story_floor(original, old_speed=True), story_floor(original, legacy=True),
                          story_floor(original, old_room=True),
                          story_floor(original, legacy=True, old_room=True)) and
              target.stat().st_nlink == 1,
              f"Есть локальная правка контроллера, файл сохранён без изменений: {target}")
    backup = _file(n, project, Path("Saved/Backups") / f"WLGForest-{n.engine_patch.digest(current)[:16]}.cpp.bak")
    backup.parent.mkdir(parents=True, exist_ok=True)
    if not backup.exists():
        with backup.open("xb") as out:
            out.write(current)
    n.require(backup.read_bytes() == current and target.read_bytes() == current,
              "Контроллер изменился во время проверки.")
    n.engine_patch.write(target, updated)


def update_fog_maps(n, project):
    """Run after verify and the final idle check. Never change the Native baseline."""
    n.require(project == n.PROJECT.with_name("TemporalForest"), "Unexpected map destination.")
    for level, (old, new) in FOG_MAPS.items():
        relative = Path("Content/WLG_Dusk/Maps") / f"L_{level}.umap"
        local = _file(n, project, relative)
        if not local.is_file():
            continue
        current = n.sha(local)
        if current == new:
            continue
        if current != old:
            print(f"WLG: {level} has local edits. Map kept. Check WLG_BlueHaze > Fog Cutoff Distance = 100000.")
            continue
        data = _file(n, n.ROOT / "Unreal", relative).read_bytes()
        n.require(n.engine_patch.digest(data) == new,
                  f"Unexpected {level} map in Unreal/Content. Check Git LFS. Local map unchanged.")
        n.require(n.sha(local) == old, f"{level} changed during update. Local map kept.")
        n.engine_patch.write(local, data)
        print(f"WLG: {level} updated. Fog Cutoff Distance = 100000 cm.")


def update_nanite_materials(n, project):
    """Apply saved Nanite usage flags to known originals in the idle Temporal copy."""
    n.require(project == n.PROJECT.with_name("TemporalForest"), "Unexpected material destination.")
    revisions = n.preview.read_json(HERE / "NaniteMaterials.json")
    pending = []
    for name, (old, new) in revisions.items():
        n.require(re.fullmatch(r"WLG_(?:Prototype|Dusk/Imports)/[\w/]+/Materials/\w+", name),
                  "Unexpected Nanite material path.")
        relative = Path("Content") / (name + ".uasset")
        local = _file(n, project, relative)
        if not local.is_file():
            continue
        current = n.sha(local)
        if current == new:
            continue
        if current != old:
            print(f"WLG: local material kept, check Nanite usage on {name}.")
            continue
        data = _file(n, n.ROOT / "Unreal", relative).read_bytes()
        n.require(n.engine_patch.digest(data) == new,
                  f"Unexpected material {name}. Check Git LFS. Local material unchanged.")
        pending.append((local, old, data))
    for local, old, data in pending:
        n.require(n.sha(local) == old, f"{local} changed during update. Local material kept.")
        n.engine_patch.write(local, data)
    if pending:
        print(f"WLG: updated Nanite usage on {len(pending)} materials.")


def _tree(n, root):
    n.require(n.preview.checked(root).is_dir(), "Missing directory: " + str(root))
    for path in sorted(root.iterdir()):
        n.preview.checked(path)
        if path.is_dir():
            yield from _tree(n, path)
        elif path.is_file() and path.name not in (".DS_Store", ".gitkeep"):
            yield path


def _hashes(n, base, relatives):
    files = {}
    for rel in relatives:
        path = _file(n, base, rel)
        for item in _tree(n, path) if path.is_dir() else (path,):
            files[item.relative_to(base).as_posix()] = n.sha(item)
    return files


def _patch_inputs(n):
    return {**_hashes(n, HERE, PATCH_FILES),
            **{"Winter/" + k: v for k, v in _hashes(n, WINTER, WINTER_HEADERS).items()}}


def _inputs(n, exe, level, scene):
    # display.check_build has validated the scene's file list and its digests.
    rel = scene.relative_to(n.PROJECT)
    meta = _file(n, n.PROJECT, rel.with_name("WLG-Bridge.json"))
    names = n.preview.read_json(meta)["digests"]
    files = _hashes(n, n.PROJECT, [DESCRIPTOR, "Config", "Source", "Content", rel.with_name(meta.name)])
    for name, digest in names.items():
        local = _file(n, scene.parent, name)
        files[local.relative_to(n.PROJECT).as_posix()] = digest
    return {"format": FORMAT, "native": n.sha(_file(n, n.PROJECT, n.STAMP)),
            "patch": _patch_inputs(n),
            "editor": str(exe), "level": level, "scene": rel.as_posix(), "files": files}


def _same_inputs(stored, expected):
    # cbffc50 included this script's SHA. Accept its identical staging
    # without rewriting the marker, which is hashed by completed builds.
    return stored == expected or stored == {**expected, "builder": LEGACY_BUILDER}


def _patched(n, project, *, legacy=False):
    return _hashes(n, project, [PLUGIN / "WLGNativeForest.uplugin", PLUGIN / "Shaders",
                                PLUGIN / "Source", VENDOR / "CMakeLists.txt",
                                VENDOR / "src", VENDOR / "shaders", VENDOR / "libs/ommlod/shaders",
                                *(() if legacy else VENDOR_CHECKS)])


def _binaries(n, project):
    files = [VENDOR / n.BIN / filename for filename in n.RUNTIME]
    for folder, name in ((Path(), "WLGForest"), (PLUGIN, "WLGNativeForest")):
        win = folder / "Binaries/Win64"
        files += [win / f"UnrealEditor-{name}.dll", win / "UnrealEditor.modules"]
    return _hashes(n, project, files)


def _save(n, path, data):
    n.engine_patch.write(n.preview.checked(path), json.dumps(data, indent=2, sort_keys=True).encode())


def _editable(name):
    return name == DESCRIPTOR.name or Path(name).parts[0] in AUTHORING


def _check_stage(n, project, inputs, *, initial=False):
    staged = n.preview.read_json(_file(n, project, STAGED))
    n.require(_same_inputs(staged["inputs"], inputs), "Temporal inputs changed. Run Build-Temporal.cmd.")
    # Byte-verify the initial clone. After that, maps, Blueprints and project
    # settings belong to the editor. A Save All must survive the next launch.
    fixed = {path: h for path, h in inputs["files"].items() if initial or not _editable(path)}
    n.require(_hashes(n, project, fixed) == fixed and
              _patched(n, project, legacy="forest_lighting.py" not in inputs["patch"]) == staged["patched"],
              "Temporal project changed. No files replaced.")
    n.require(_file(n, project, DESCRIPTOR).is_file() and _file(n, project, "Content").is_dir(),
              "Temporal project or Content is missing.")
    scene = _file(n, project, inputs["scene"])
    _file(n, scene.parent, "Cache")
    return scene


def _carry_edits(n, previous, staged, old, new):
    # Refresh the bridge without silently abandoning saved assets. Never
    # merge two different revisions of the same .umap or Blueprint.
    current = _hashes(n, previous, [DESCRIPTOR, *AUTHORING])
    original = {p: h for p, h in old["files"].items() if _editable(p)}
    for name in sorted(set(current) | set(original)):
        existing, base, incoming = current.get(name), original.get(name), new["files"].get(name)
        if existing in (base, incoming):
            continue
        n.require(incoming == base, "Both projects changed " + name + ". Original left untouched.")
        target = _file(n, staged, name)
        if existing is None:
            target.unlink()
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(_file(n, previous, name), target)
            n.require(n.sha(target) == existing, "Failed to preserve " + name)
    for rel in ("Plugins", "Build", "Shaders"):
        folder = _file(n, previous, rel)
        if folder.is_dir():
            for item in _tree(n, folder):
                name = item.relative_to(previous)
                if name.is_relative_to(PLUGIN) or {"Binaries", "Intermediate"} & set(name.parts):
                    continue
                target = _file(n, staged, name)
                n.require(not target.exists(), "Duplicate project file: " + str(name))
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
                n.require(n.sha(item) == n.sha(target), "Failed to preserve " + str(name))


def verify(n, exe, level, scene):
    """Call after display.check_build(n) using its unchanged Native module."""
    project = n.preview.checked(n.PROJECT.with_name("TemporalForest"))
    stamp = _file(n, project, STAMP)
    n.require(stamp.is_file(), "No completed Temporal build. Run Build-Temporal.cmd.")
    manifest = n.preview.read_json(stamp)
    n.require(manifest["inputs"] == n.sha(_file(n, project, STAGED)) and
              manifest["binaries"] == _binaries(n, project), "Temporal manifest or binaries changed.")
    selected = _check_stage(n, project, _inputs(n, exe, level, scene))
    return project, selected


def _patch_only(old, inputs):
    return old["patch"] != inputs["patch"] and _same_inputs(old, {**inputs, "patch": old["patch"]})


def editor_upgrade(n, exe, level, scene):
    """Return the existing build profile only for a verified bridge-only upgrade."""
    project = n.preview.checked(n.PROJECT.with_name("TemporalForest"))
    marker = _file(n, project, STAGED)
    old = n.preview.read_json(marker)["inputs"]
    # On a normal launch verify() below the upgrade check validates every
    # baseline asset. Avoid streaming all of Native/Content once more here.
    if old["patch"] == _patch_inputs(n):
        return None
    if not _patch_only(old, _inputs(n, exe, level, scene)):
        return None
    manifest = n.preview.read_json(_file(n, project, STAMP))
    n.require(manifest["inputs"] == n.sha(marker) and manifest["binaries"] == _binaries(n, project),
              "Temporal manifest or binaries changed. No automatic update.")
    _check_stage(n, project, old)
    return bool(manifest["compact"])


def _refresh(n, project, staged, old, inputs, checks):
    # CMake records absolute tool, library and _deps paths. Retain the project
    # in place and replace only tracked, byte-verified generated sources.
    display.ensure_idle()
    _check_stage(n, project, old)
    marker = _file(n, project, STAGED)
    stamp = _file(n, project, STAMP)
    before = n.preview.read_json(marker)["patched"]
    after = n.preview.read_json(staged / STAGED)["patched"]
    if "forest_lighting.py" not in old["patch"]:
        n.require(_hashes(n, project, VENDOR_CHECKS) == checks, "Local change in NVIDIA layout checks.")
        before.update(checks)
    n.require(before.keys() <= after.keys(), "Upgrade would remove generated files. No changes.")
    pending = []
    for name, digest in sorted(after.items()):
        if before.get(name) == digest:
            continue
        path = _file(n, project, name)
        original = path.read_bytes() if path.exists() else None
        n.require((n.engine_patch.digest(original) if original is not None else None) == before.get(name),
                  "Local change in " + name + ". Upgrade cancelled.")
        data = _file(n, staged, name).read_bytes()
        n.require(n.engine_patch.digest(data) == digest, "Staging changed during upgrade.")
        pending.append((path, original, data))
    previous_marker = marker.read_bytes()
    previous_stamp = stamp.read_bytes() if stamp.exists() else None
    applied = []
    try:
        stamp.unlink(missing_ok=True)
        for path, original, data in pending:
            n.engine_patch.write(path, data)
            applied.append((path, original))
        n.engine_patch.write(marker, (staged / STAGED).read_bytes())
        _check_stage(n, project, inputs)
    except BaseException:
        for path, original in reversed(applied):
            if original is None:
                path.unlink(missing_ok=True)
            else:
                n.engine_patch.write(path, original)
        n.engine_patch.write(marker, previous_marker)
        if previous_stamp is not None and not stamp.exists():
            n.engine_patch.write(stamp, previous_stamp)
        raise
    print("Temporal bridge updated in place. Preserved editor assets, build tree and dependency cache.")


def _prepare(n, project, inputs, git, env):
    import temporal_patch
    previous = None
    if n.preview.checked(project).exists():
        marker = _file(n, project, STAGED)
        n.require(marker.is_file(), "Unrecognized directory, left untouched: " + str(project))
        old = n.preview.read_json(marker)["inputs"]
        n.require(old["format"] == FORMAT, "Unknown Temporal project. Move it aside first.")
        if _same_inputs(old, inputs):
            _check_stage(n, project, inputs)
            print("Reusing Temporal sources and build cache.")
            return
        _check_stage(n, project, old)
        previous = project.with_name("TemporalForest-Previous-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        n.require(not previous.exists(), "Backup directory already exists.")
    # Finish both patches before publishing any source files. Configure CMake
    # only at the final path, so its absolute build paths survive a retry.
    source = n.download_sample(git, env)
    with tempfile.TemporaryDirectory(dir=project.parent, prefix="wlg-tsr-") as tmp:
        staged = Path(tmp) / "TemporalForest"
        for name in inputs["files"]:
            src = _file(n, n.PROJECT, name)
            dst = _file(n, staged, name)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        (staged / inputs["scene"]).parent.joinpath("Cache").mkdir()
        plugin = staged / PLUGIN
        origin = n.HERE / "Plugin"
        for src in _tree(n, origin):
            if src.suffix in (".cs", ".h", ".cpp", ".usf", ".uplugin"):
                dst = plugin / src.relative_to(origin)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        n.stage_sample(source, staged / VENDOR)
        checks = _hashes(n, staged, VENDOR_CHECKS)
        temporal_patch.apply(plugin, staged / VENDOR)
        _save(n, staged / STAGED, {"inputs": inputs, "patched": _patched(n, staged)})
        _check_stage(n, staged, inputs, initial=True)
        if previous:
            if _patch_only(old, inputs):
                _refresh(n, project, staged, old, inputs, checks)
                return
            _carry_edits(n, project, staged, old, inputs)
            project.rename(previous)
            print("Previous Temporal project retained:", previous)
        try:
            staged.rename(project)
        except BaseException:
            if previous and not project.exists():
                previous.rename(project)
            raise


def _compile(n, engine, project, tools, env, compact, log):
    _, cmake, generator, vs = tools
    vendor = _file(n, project, VENDOR)
    for directory in (VENDOR / "_build", VENDOR / "_build/_deps", VENDOR / n.BIN,
                      "Intermediate", "Binaries/Win64", PLUGIN / "Intermediate", PLUGIN / "Binaries/Win64"):
        _file(n, project, directory)
    n.run([cmake, "-S", ".", "-B", "_build", "-G", generator, "-A", "x64", "-DCMAKE_GENERATOR_INSTANCE=" + vs,
           "-DDXFOREST_ENABLE_AUDIO=OFF", "-DUSE_STREAMLINE_FG=OFF", "-DDXFOREST_BUILD_BACKEND_TEST=OFF",
           "-DOMMLOD_BUILD_TESTS=OFF", "-DDXFOREST_VALIDATE_SHADERS=ON"], vendor, env, log=log)
    n.require((vendor / "_build/NVIDIA.vcxproj").is_file(), "Missing NVIDIA target.")
    n.run([cmake, "--build", "_build", "--config", "RelWithDebInfo", "--target", "NVIDIA",
           "--parallel", "4"], vendor, env, log=log)
    for name in n.RUNTIME:
        n.require(_file(n, vendor, n.BIN / name).is_file(), "Missing Temporal runtime file: " + name)
    dll = (vendor / n.BIN / n.RUNTIME[0]).read_bytes()
    n.require(all(symbol in dll for symbol in (b"WLGStart\0", b"WLGRender\0", b"WLGStop\0")),
              "Missing Temporal renderer exports.")
    flags = ["-NoDebugInfo", "-NoLinkerDebugInfo"] if compact else []
    # Match the Native editor invocation on the verified UE-WLG59 source
    # checkout. UBT must be able to refresh out-of-date engine outputs.
    n.run([engine / "Engine/Build/BatchFiles/Build.bat", "WLGForestEditor", "Win64", "Development",
           "-Project=" + str(project / DESCRIPTOR), *flags,
           "-WaitMutex", "-NoHotReloadFromIDE"], engine, log=log)


def _first_error(path):
    # UBA can finish unrelated jobs after the compiler error scrolls away.
    # Match MSVC codes even if the localized diagnostic text was lost.
    pattern = re.compile(r"\b(?:C|LNK|MSB|D|UHT)\d{4}\s*:|\b(?:fatal )?(?:error|ошибка)\s*:|^CMake Error\b",
                         re.IGNORECASE)
    try:
        with path.open(encoding="utf-8", errors="replace") as log:
            for line in log:
                if pattern.search(line) and not re.search(r"\b(?:warning|предупреждение)\s+", line, re.I):
                    return line.strip()
    except OSError:
        pass  # Preserve the original build failure if the log is unavailable.
    return None


def build(n, compact=True):
    display.ensure_idle()
    exe, level, scene = display.check_build(n)
    engine = exe.parents[3]
    n.require(exe.with_name("ShaderCompileWorker.exe").is_file(), "Missing existing ShaderCompileWorker.exe.")
    project = n.preview.checked(n.PROJECT.with_name("TemporalForest"))
    inputs = _inputs(n, exe, level, scene)
    print("Temporal project:", project, " | Free GiB:", shutil.disk_usage(project.parent).free // 2**30)
    tools = n.nv.prerequisites(ue59=True)
    env = n.build_env(*tools[:2])
    env.pop("UE_ADDITIONAL_PLUGIN_PATHS", None)
    _prepare(n, project, inputs, tools[0], env)
    logs = _file(n, project, "Saved/Logs")
    logs.mkdir(parents=True, exist_ok=True)
    path = logs / datetime.datetime.now().strftime("Build-Temporal-%Y%m%d-%H%M%S-%f.log")
    print("Temporal build log:", path)
    display.ensure_idle()
    ensure_project_utf8(n, project)
    install_story_floor(n, project)
    stamp = _file(n, project, STAMP)
    stamp.unlink(missing_ok=True)
    try:
        with path.open("x", encoding="utf-8") as log:
            _compile(n, engine, project, tools, env, compact, log)
    except sp.CalledProcessError:
        first = _first_error(path)
        if first:
            print("WLG | Первая ошибка сборки:", first, flush=True)
        print("Temporal build stopped. Full log:", path, flush=True)
        raise
    _check_stage(n, project, inputs)
    _save(n, stamp, {"inputs": n.sha(project / STAGED), "binaries": _binaries(n, project), "compact": compact})
    print("Temporal build complete. Launch WLG-Display.cmd --mode 9.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--compact", action="store_true", help="No debug information (default)")
    mode.add_argument("--no-compact", action="store_true", help="Match a Native engine built with debug info")
    args = parser.parse_args()
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise ValueError("Requires Windows x64.")
    import native as n
    n.require(n.ROOT == HERE.parents[2], "Incorrect WLG root.")
    build(n, compact=not args.no_compact)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ImportError, KeyError, TypeError, configparser.Error,
            sp.SubprocessError, EOFError, KeyboardInterrupt) as exc:
        sys.exit("WLG Temporal: " + str(exc))
