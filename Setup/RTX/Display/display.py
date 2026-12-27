"""Portable display and lighting comparison for the existing WLG Native Development build."""
import argparse
import configparser
import contextlib
import ctypes
import datetime
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time

MAP = "/Game/WLG_Dusk/Maps/L_"
MODES = {
    "1": "Баланс      | тени, один отскок до 20 м",
    "2": "Прямой свет | без теневых лучей и отскоков NVIDIA",
    "3": "Контроль    | исходное освещение NVIDIA",
    "4": "Ветки       | эксперимент на трёх нижних ветвях, свет как в 1",
}
STATUS = {
    "GPU_HITS_AND_RESOLVE": "Подтверждено: NVIDIA рисовала деревья внутри UE.",
    "FALLBACK_OR_ERROR": "Был отказ или ошибка. Проверьте строки ниже.",
    "UNCONFIRMED": "Переход на NVIDIA пока не подтверждён.",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def last_state(native, log=None):
    if log is None:
        files = (native.PROJECT / "Saved/Logs").glob("Native-*.log")
        log = max(files, key=lambda x: x.stat().st_mtime_ns, default=None)
    if log is None or not log.is_file():
        print("Журнал Native пока не найден.")
        return "UNCONFIRMED"
    markers = {}
    viewport = None
    resize = re.compile(r"Scene viewport resized to (\d+x\d+), mode (WindowedFullscreen|Windowed|Fullscreen)\.")
    with log.open(encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            if "LogViewport:" in line and (event := resize.search(line)):
                viewport = event.groups()
            match = re.search(r"WLG_(?:MAP|GPU|SWITCH|RESOLVE|FALLBACK|REJECTED_FRAME|ENGINE_PREVIEW_MISSING|START)\b|Fatal error:", line)
            if match:
                markers[match[0]] = line[match.start():].strip()[:280]
    result = native.result("\n".join(markers.values()))
    if "WLG_ENGINE_PREVIEW_MISSING" in markers:
        result = "FALLBACK_OR_ERROR"
    print("\nПоследний журнал:", log.name)
    if viewport:
        print("Последнее изменение окна UE:", *viewport)
    print(result, " | ", STATUS[result])
    for text in markers.values():
        print(" ", text)
    return result


def display_size():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SetProcessDPIAware()
    w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    check(0 < w <= 16384 and 0 < h <= 16384, "Не удалось определить разрешение экрана.")
    return w, h


def ensure_idle():
    # The optional launcher never kills a process or modifies an open project.
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    code = """$ErrorActionPreference='Stop'
$ue=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'" |
    Where-Object { -not $_.CommandLine -or $_.CommandLine -match '-WLGNativeForest|NativeForest[\\\\/]WLGForest[.]uproject' }
if ($ue) { exit 19 }
exit 0"""
    rc = sp.run([str(ps), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", code],
                timeout=25).returncode
    check(rc != 19, "Native уже запущен или не удалось проверить процесс UE. Проверьте открытые окна игры.")
    check(rc == 0, "Не удалось проверить, закрыт ли Native. Второй процесс не запущен.")


def validate_scene(n):
    project = n.PROJECT
    ini = configparser.ConfigParser(interpolation=None)
    with n.preview.local_file(project, Path("Config/DefaultGame.ini")).open(encoding="utf-8-sig") as file:
        ini.read_file(file)
    section = ini["WLGNativeForest"]
    rel = section["Scene"]
    check(re.fullmatch(r"Scenes/[A-Za-z0-9_-]+/WLG\.nvforest", rel), "Неизвестный путь сцены.")
    scene = n.preview.local_file(project, Path(rel))
    meta = n.preview.read_json(n.preview.checked(scene.with_name("WLG-Bridge.json")))
    level = section["Map"]
    check(re.fullmatch(MAP + r"[A-Za-z][A-Za-z0-9_]{0,23}", level)
          and level == MAP + meta["level"] and section.getint("Trees") == meta["trees"] > 0
          and math.isclose(section.getfloat("TerrainMinimum"), meta["y0"], rel_tol=1e-7, abs_tol=1e-7)
          and meta["format"] == n.scene_patch.MARKER, "Карта и описание леса расходятся.")
    expected = {"WLG.nvforest", "Height.exr", "Zones.png", "Canopy.png", "Snow.png",
                n.scene_patch.wlg_scatter.FILENAME,
                *("WLG-Plants/" + k for k in n.scene_patch.wlg_biome.output_names())}
    check(set(meta["digests"]) == expected, "Состав исходной сцены не совпадает с описью.")
    for name in sorted(expected):
        path = n.preview.local_file(scene.parent, Path(name))
        check(n.sha(path) == meta["digests"][name], "Не совпадает контрольная сумма " + name)
    n.preview.checked(scene.parent / "Cache")
    print("Карта:", meta["level"], "| деревьев:", meta["trees"])
    return level, scene


def verify_manifest(n, engine, expected):
    check(str(engine) == expected["engine"] and n.UE_REV == expected["revision"],
          "Путь или версия движка отличаются от сборки. Проверьте WLG_NATIVE_UE.")
    check(n.code_key() == expected["project"], "Изменились исходники Native. Проверьте Status-Native.cmd.")
    # A transient sharing violation during an editor exit is not evidence of a bad build.
    pauses = iter((0.4, 1.0, 1.5))
    while True:
        try:
            actual = n.build_manifest(engine)
            break
        except PermissionError as exc:
            delay = next(pauses, None)
            if delay is None or getattr(exc, "winerror", None) not in (5, 32, 33):
                raise ValueError(f"Нет доступа к {exc.filename}. Закройте Native и проверьте права чтения. "
                                 "Проверка сборки не закончена.") from exc
            time.sleep(delay)
    check(actual == expected, "Состав файлов или контрольные суммы Native изменились. Проверьте Status-Native.cmd.")


def check_build(n):
    project = n.PROJECT
    for folder in (project.parent, project):
        n.preview.checked(folder)
    check(n.preview.checked(project / n.prepare.MARK).is_file(),
          "Нет подготовленного проекта Native. Проверьте Status-Native.cmd.")
    stamp = n.preview.checked(project / n.STAMP)
    check(stamp.is_file(), "Нет описи завершённой сборки. Проверьте Status-Native.cmd.")
    manifest = n.preview.read_json(stamp)
    engine = Path(os.environ.get("WLG_NATIVE_UE") or manifest["engine"]).expanduser().resolve(strict=True)
    check(not any(c in str(engine) + str(project) for c in '\n\r"%!&^|<>'), "Проверьте путь проекта.")
    verify_manifest(n, engine, manifest)
    check(n.engine_patch.check(engine, n.SDK) == "patched", "Не найден патч движка.")
    issues = n.nvidia_forest.gpu_check()
    check(not issues, "\n".join(issues))
    exe = engine / "Engine/Binaries/Win64/UnrealEditor.exe"
    check(exe.is_file() and (project / "WLGForest.uproject").is_file(), "Нет исполняемого файла или проекта.")
    level, scene = validate_scene(n)
    return exe, level, scene


@contextlib.contextmanager
def tree_variant(n, scene, enabled):
    if not enabled:
        yield scene
        return
    print("Подготовка временной сцены с ветками. Дождитесь окончания экспорта.")
    if os.environ.get("DXFOREST_WAKE_OFF") is not None:
        raise ValueError("Активна переменная DXFOREST_WAKE_OFF. Эффект веток отключён.")
    # Keep the vendor importer's exact WLG-Plants/../WLG-Positions.csv layout.
    # Never point the variant at the cache used for the single-root trees.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import wlg_branches
    finally:
        sys.path.pop(0)
    with tempfile.TemporaryDirectory(dir=scene.parent.parent, prefix="WLG-Boughs-") as tmp:
        out = Path(tmp)
        for name in ("Height.exr", "Zones.png", "Canopy.png", "Snow.png", "WLG-Positions.csv"):
            shutil.copyfile(scene.parent / name, out / name)
        (out / "Cache").mkdir()
        counts = wlg_branches.export(n.nvidia_forest.MESHES, out / "WLG-Plants")
        meta = n.preview.read_json(scene.with_name("WLG-Bridge.json"))
        check(counts == meta["triangles"], "Число треугольников изменилось. Опыт остановлен.")
        data = json.loads(scene.read_text(encoding="utf-8-sig"))
        check(data["biome"] == "WLG-Plants" and data["cachePath"] == "Cache", "Неизвестный формат леса.")
        data.setdefault("animation", {}).update(animate=True, playerWake={
            "enabled": True, "radius": 1.35, "halfHeight": 1.25, "eyeToBodyCenter": 0.85,
            "strength": 1.2, "depthExponent": 1.6, "maxPushAngle": 0.10})
        path = out / "WLG.nvforest"
        path.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf-8")
        yield path


@contextlib.contextmanager
def lighting(scene, mode):
    if mode == "3":
        yield scene
        return
    check(mode in ("1", "2"), "Нет такого режима освещения.")
    data = json.loads(scene.read_text(encoding="utf-8-sig"))
    render = data.setdefault("rendering", {})
    lights = data.setdefault("lights", {})
    render.update(maxDepth=1 if mode == "1" else 0, checkerboardEnvironmentSampling=False)
    lights.update(primaryOnlyNoShadows=(mode == "2"), shadowRayBudget=1, giDistanceCutoff=20.0)
    # Keep all map, cache and biome paths relative to their original directory.
    tmp = tempfile.NamedTemporaryFile(mode="w", prefix="WLG-Test-", suffix=".nvforest",
                                      dir=scene.parent, encoding="utf-8", delete=False)
    try:
        with tmp:
            json.dump(data, tmp, indent=2, allow_nan=False)
        yield Path(tmp.name)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def scale_for(w, h, render_height=720):
    # One scale for both axes preserves the aspect ratio. Avoid supersampling.
    check(0 < render_height <= 16384, "Укажите положительную высоту рендера в пикселях.")
    return max(25.0, min(100.0, math.floor(render_height * 1000000 / h) / 10000))


def parse_window(text):
    match = re.fullmatch(r"([0-9]{1,5})[xX×хХ]([0-9]{1,5})", text)
    if match:
        w, h = map(int, match.groups())
        if 0 < w <= 16384 and 0 < h <= 16384:
            return w, h
    raise argparse.ArgumentTypeError("Укажите размер окна, например 1280x720.")


def small_window(desktop):
    # Leave space for the taskbar and title bar on smaller notebook panels.
    w, h = desktop
    units = min(80, max(1, (w - 32) // 16), max(1, (h - 80) // 9))
    return units * 16, units * 9


def display_keys(initial_scale):
    # These are process-local input overrides. Never issue SETRES when changing
    # the density of the traced image or save anything in the player's keymap.
    scales = (("F6", 50), ("F7", 75), ("F8", 100), ("F10", initial_scale))
    return "".join(' -ini:Input:[/Script/Engine.PlayerInput]:+DebugExecBindings='
                   f'(Key={key},Command="r.ScreenPercentage {scale:.4f}")'
                   for key, scale in scales)


def command(exe, project, level, scene, log, size, window=None, render_height=720):
    w, h = window or size
    scale = scale_for(w, h, render_height)
    rel = scene.relative_to(project).as_posix()
    check(re.fullmatch(r"Scenes/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+\.nvforest", rel),
          "Недопустимое имя временной сцены.")
    settings = ["r.FullScreenMode=1", f"r.ScreenPercentage={scale:.4f}", "r.SecondaryScreenPercentage.GameViewport=100",
                "r.FXAA.Quality=5", "r.DynamicRes.OperationMode=0"]
    # UE 5.9 re-parses -Res=...wf during Alt+Enter and F11, overriding the
    # requested mode. Keep the start mode separate from the numeric size.
    args = [str(exe), str(project / "WLGForest.uproject"), level + "?game=/Script/WLGForest.WLGWalkMode",
            "-game", "-dx12", "-WLGNativeForest", "-windowed" if window else "-fullscreen",
            f"-ResX={w}", f"-ResY={h}", "-NoSplash", "-log",
            "-ini:Engine:" + ",".join("[SystemSettings]:" + s for s in settings)
            + ",[/Script/Engine.UserInterfaceSettings]:bAllowHighDPIInGameMode=True",
            "-ini:Game:[WLGNativeForest]:Scene=" + rel]
    # UE parses a quoted value after '='. Do not send the command through cmd.exe.
    return (sp.list2cmdline(args) + display_keys(scale)
            + ' -abslog="' + str(log) + '" -LogCmds="LogViewport Verbose"'
            ' -ExecCmds="r.SetRes,r.AntiAliasingMethod,r.ScreenPercentage,r.FXAA.Quality,stat unit,stat fps"')


def run(n, mode, size, window=None, render_height=720):
    w, h = window or size
    scale = scale_for(w, h, render_height)
    print(f"Вывод {w}x{h}  |  Рендер ≈{round(w*scale/100)}x{round(h*scale/100)} ({scale:g}%)")
    ensure_idle()
    print("Проверяю сборку, видеокарту и данные последнего запуска Play-Native...")
    exe, level, scene = check_build(n)
    log = n.PROJECT / "Saved/Logs" / datetime.datetime.now().strftime("Native-%Y%m%d-%H%M%S-%f.log")
    n.preview.local_file(n.PROJECT, Path("Saved/Logs")).mkdir(exist_ok=True, parents=True)
    env = os.environ.copy()
    env.pop("UE_ADDITIONAL_PLUGIN_PATHS", None)
    with tree_variant(n, scene, mode == "4") as model, lighting(model, "1" if mode == "4" else mode) as selected:
        cmd = command(exe, n.PROJECT, level, selected, log, size, window, render_height)
        print(MODES[mode], "\nЖурнал:", log)
        print(f"Рендер  F6 — 50%   F7 — 75%   F8 — 100%   F10 — исходные {scale:g}%")
        print("Смотрите RenderRes в stat unit. Alt+Enter меняет режим окна.")
        print("Дождитесь загрузки NVIDIA. Выход из игры — Esc.")
        if mode == "4":
            ensure_idle()  # The tree export can take a while.
        proc = sp.Popen(cmd, executable=str(exe), cwd=exe.parent, env=env, shell=False)
        try:
            rc = proc.wait()
        except KeyboardInterrupt:
            print("Закройте окно игры через Esc. Ожидаю завершения UE.")
            rc = proc.wait()
    status = last_state(n, log)
    check(rc == 0 and status == "GPU_HITS_AND_RESOLVE", f"Проверьте журнал Native. Код выхода UE: {rc}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--status", action="store_true", help="Read the last Native log only")
    action.add_argument("--check", action="store_true", help="Verify the existing Win64 build and map without starting UE")
    action.add_argument("--mode", choices=MODES, help="Launch the specified display preset")
    parser.add_argument("--window", type=parse_window, metavar="WIDTHxHEIGHT",
                        help="Start in a window, e.g. --window 1280x720. Default: borderless.")
    parser.add_argument("--render-height", type=int, default=720, metavar="PIXELS",
                        help="Initial height of the rendered frame (default 720, limited to 25-100%% of output).")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    check(sys.platform == "win32" and sys.maxsize > 2**32, "Требуется Windows x64.")
    sys.path.insert(0, str(root / "Setup/RTX/Integrated"))
    import native as n
    check(n.ROOT == root and n.PROJECT == root / "Local/NativeForest", "Проверьте путь WLG.")
    if args.status:
        last_state(n)
        return
    if args.check:
        ensure_idle()
        check_build(n)
        print("Проверка сборки завершена. UE не запускался.")
        return
    desktop = display_size()
    window = args.window
    if args.mode:
        run(n, args.mode, desktop, window, args.render_height)
        return
    while True:
        w, h = window or desktop
        scale = scale_for(w, h, args.render_height)
        label = "Окно" if window else "Без рамки"
        print(f"WLG Native  |  DX12  |  {label} {w}x{h}  |  FXAA  |  DLSS выключен")
        print(f"Цель рендера ≈{round(w*scale/100)}x{round(h*scale/100)} ({scale:g}%).")
        last_state(n)
        print("\nСначала закройте игру, если собираетесь запустить другой режим.")
        for k, label in MODES.items():
            print(f"  {k}  {label}")
        print("     Режим 4 создаёт временные модели и отдельный кэш. Возможен долгий запуск.")
        print("  W  Сменить режим окна перед стартом\n  R  Перечитать журнал, не запуская игру\n  0  Выход")
        choice = input("Выбор: ").strip().lower()
        if choice == "0":
            return
        if choice in ("w", "ц"):
            window = None if window else args.window or small_window(desktop)
            continue
        if choice in MODES:
            run(n, choice, desktop, window, args.render_height)
            return


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ImportError, AttributeError, KeyError, TypeError,
            configparser.Error, sp.SubprocessError, EOFError, KeyboardInterrupt) as e:
        sys.exit("WLG Display: " + str(e))
