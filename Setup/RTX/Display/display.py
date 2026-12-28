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

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    import ue_queue
finally:
    sys.path.pop(0)

MAP = "/Game/WLG_Dusk/Maps/L_"
MODES = {
    "1": "Баланс      | тени, один отскок до 20 м",
    "2": "Прямой свет | без теневых лучей и отскоков NVIDIA",
    "3": "Контроль    | исходное освещение NVIDIA",
    "4": "Ветки       | эксперимент на трёх нижних ветвях, свет как в 1",
    "5": "Быстрый RTX | прямой свет, один рельеф, адаптивная детализация, движение вблизи",
    "6": "Штиль RTX   | как в 5, с остановленной анимацией леса для проверки ряби",
    "7": "Nanite FXAA | та же карта и масштаб, деревья Unreal, без трассировки NVIDIA",
    "8": "Nanite TSR  | как в 7, с временным сглаживанием тонких веток и хвои",
    "9": "RTX + TSR   | TemporalForest, зимние кроны, свет Unreal и плавнее смена детализации",
}
RASTER_MODES = ("7", "8")
STATUS = {
    "GPU_HITS_AND_RESOLVE": "Подтверждено: NVIDIA рисовала деревья внутри UE.",
    "FALLBACK_OR_ERROR": "Был отказ или ошибка. Проверьте строки ниже.",
    "UNCONFIRMED": "Переход на NVIDIA пока не подтверждён.",
    "UE_ONLY": "Карта запущена со штатными деревьями Unreal.",
    "UE_UNCONFIRMED": "Запуск без рендерера NVIDIA не подтверждён. Проверьте журнал.",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def last_state(native, log=None, *, captures=None):
    if log is None:
        folder = native.PROJECT / "Saved/Logs"
        temporal = folder.parents[1].with_name("TemporalForest") / "Saved/Logs"
        files = (f for root, pattern in ((folder, "Native-*.log"), (folder, "Raster-*.log"),
                 (temporal, "Native-M9-*.log"), (temporal, "Raster-M9-*.log")) for f in root.glob(pattern))
        log = max(files, key=lambda x: x.stat().st_mtime_ns, default=None)
    if log is None or not log.is_file():
        print("Журнал Native пока не найден.")
        return "UNCONFIRMED"
    markers = {}
    viewport = None
    ready_at_start = False
    ready_marker = "WLG: walk ready at" if log.name.startswith("Raster-") else "WLG_SWITCH"
    resize = re.compile(r"Scene viewport resized to (\d+x\d+), mode (WindowedFullscreen|Windowed|Fullscreen)\.")
    with log.open(encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            if captures is not None and "LogCsvProfiler:" in line:
                # The warm-up forest is rasterized. A later WLG_SWITCH alone
                # cannot prove that the *recording* measured the native pass.
                if "Capture Starting" in line:
                    ready_at_start = ready_marker in markers
                if "Capture Ended. Writing CSV to file" in line:
                    name = re.split(r"[/\\]", line.strip())[-1]
                    captures[name] = ready_at_start
                    ready_at_start = False
            if "LogViewport:" in line and (event := resize.search(line)):
                viewport = event.groups()
            match = re.search(r"WLG_(?:MAP|GPU|SWITCH|RESOLVE|FALLBACK|REJECTED_FRAME|ENGINE_PREVIEW_MISSING|START|TEMPORAL|SESSION_END|DRAW|NEAR|LIGHT|RANGE|STOP|VIEW|EDITOR)\b|WLG_RUNTIME NVIDIA init stage|WLG: walk ready at|Fatal error:", line)
            if match:
                if match[0] == "WLG_MAP" and "WLG_SESSION_END" in markers:
                    markers.clear()
                message = line[match.start():].strip()[:280]
                key = "WLG_RANGE_CONFIG" if message.startswith("WLG_RANGE stable=") else match[0]
                markers[key] = message
    result = native.result("\n".join(markers.values()))
    if "WLG_ENGINE_PREVIEW_MISSING" in markers:
        result = "FALLBACK_OR_ERROR"
    if (log.name.startswith("Native-M9-") and result == "GPU_HITS_AND_RESOLVE"
            and not re.search(r"abi=[23] TSR=1\b", markers.get("WLG_TEMPORAL", ""))):
        result = "UNCONFIRMED"
    if log.name.startswith("Raster-"):
        result = "UE_ONLY" if set(markers) == {"WLG: walk ready at"} else "UE_UNCONFIRMED"
    print("\nПоследний журнал:", log.name)
    if viewport:
        print("Последнее изменение окна UE:", *viewport)
    print(result, " | ", STATUS[result])
    for text in markers.values():
        print(" ", text)
    if "WLG_STOP" in markers and "stage=done" not in markers["WLG_STOP"] and "WLG_SESSION_END" not in markers:
        print("Последний этап остановки:", markers["WLG_STOP"])
    return result


def display_size():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SetProcessDPIAware()
    w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    check(0 < w <= 16384 and 0 < h <= 16384, "Не удалось определить разрешение экрана.")
    return w, h


def ensure_idle():
    # Emit only PID and a fixed label. Never echo another project's command line.
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    code = r"""$ErrorActionPreference='Stop'
$busy = $false
foreach ($ue in (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'")) {
    $argsText = $ue.CommandLine
    if ([string]::IsNullOrWhiteSpace($argsText)) { $label = 'Unreadable' }
    elseif ($argsText -match '(NativeForest|TemporalForest)[\\/]WLGForest[.]uproject') { $label = $Matches[1] }
    elseif ($argsText -match '-WLGNativeForest') { $label = 'WLG' }
    else { continue }
    [Console]::WriteLine(('{0} {1}' -f $ue.ProcessId,$label))
    $busy = $true
}
if ($busy) { exit 19 }
exit 0"""
    result = sp.run([str(ps), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", code],
                    stdout=sp.PIPE, timeout=25)
    if result.returncode == 19:
        rows = re.findall(r"^(\d+) (NativeForest|TemporalForest|WLG|Unreadable)\r?$",
                          result.stdout.decode("ascii", "replace"), re.MULTILINE | re.IGNORECASE)
        details = ", ".join(f"PID {pid} ({'параметры недоступны' if kind == 'Unreadable' else kind})"
                            for pid, kind in rows)
        raise ValueError(f"UnrealEditor.exe ещё работает. {details}\n"
                         "Если в заголовке консоли Unreal видно «Выбрать», нажмите Esc в этой консоли. "
                         "Сохраните работу и дождитесь выхода редактора. Проверка журнала: WLG-Display.cmd --status")
    check(result.returncode == 0, "Не удалось проверить процессы Unreal. Второй процесс не запущен.")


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
    if mode == "3" or mode in RASTER_MODES:
        yield scene
        return
    check(mode in ("1", "2", "5", "6"), "Нет такого режима освещения.")
    data = json.loads(scene.read_text(encoding="utf-8-sig"))
    render = data.setdefault("rendering", {})
    lights = data.setdefault("lights", {})
    render.update(maxDepth=1 if mode == "1" else 0, checkerboardEnvironmentSampling=False)
    lights.update(primaryOnlyNoShadows=(mode != "1"), shadowRayBudget=1, giDistanceCutoff=20.0)
    if mode in ("5", "6"):
        # WLG primary rays see only trees (0x40). With neither secondary nor
        # shadow rays the extra DXR terrain can skip its per-frame CLAS build.
        data.setdefault("visibility", {}).update(showTerrain=False, scatteredObjectsEnabled=False)
        # Use the existing baked levels, preserving LOD 0 and the instance budget.
        data.setdefault("lodControl", {})["lodSwitchDistanceFactor"] = 0.8
        animation = data.setdefault("animation", {})
        animation.update(animationStopDistance=18.0, animate=(mode == "5"))
        if mode == "6":
            # Freezes the shader clock used for coarse foliage normals as well.
            animation["windStrength"] = 0.0
            animation.setdefault("playerWake", {})["enabled"] = False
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
    binding = ' -ini:Input:[/Script/Engine.PlayerInput]:+DebugExecBindings='
    resize = "".join(binding + f'(Key={key},Command="r.ScreenPercentage {scale:.4f}")'
                     for key, scale in scales)
    return resize + binding + '(Key=B,Command="CsvProfile FRAMES=180",bIgnoreCtrl=True,bIgnoreAlt=True)'


def command(exe, project, level, scene, log, size, window=None, render_height=720, *,
            low_latency=False, tsr=False, temporal=False, editor=False, story_meta=None, editor_python=False):
    w, h = window or size
    scale = scale_for(w, h, render_height)
    native_args = []
    check(not editor or temporal, "Редактор доступен в проекте TemporalForest.")
    check(not temporal or ((editor or scene is not None) and tsr and project.name == "TemporalForest"),
          "Для рендерера TSR нужна отдельная сборка TemporalForest.")
    if scene is not None:
        check(not tsr or temporal, "TSR несовместим с текущей проекцией NVIDIA.")
        rel = scene.relative_to(project).as_posix()
        check(re.fullmatch(r"Scenes/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+\.nvforest", rel),
              "Недопустимое имя временной сцены.")
        native_args = ["-WLGNativeForest", "-ini:Game:[WLGNativeForest]:Scene=" + rel]
    if story_meta is not None:
        check(temporal and scene and level == MAP + "Story" and story_meta["level"] == "Story"
              and type(story_meta["trees"]) is int and story_meta["trees"] > 0
              and math.isfinite(story_meta["y0"]), "Не согласована карта NVIDIA.")
        native_args[-1] += (f",[WLGNativeForest]:Map={level},[WLGNativeForest]:Trees={story_meta['trees']}"
                           f",[WLGNativeForest]:TerrainMinimum={story_meta['y0']:.9g}")
    settings = ["r.FullScreenMode=1", f"r.ScreenPercentage={scale:.4f}", "r.SecondaryScreenPercentage.GameViewport=100",
                "r.FXAA.Quality=5", "r.DynamicRes.OperationMode=0"]
    # UE 5.9's early translucency pass can restore a pre-forest depth copy.
    # The luma and coverage prepasses see the sky/ground before the forest hook.
    bridge_settings = ["r.Translucency.EarlyVelocityPass=0",
                       "r.Lumen.Reflections.HierarchicalScreenTraces.IncludeTranslucencyDepth=0",
                       "r.TSR.ShadingRejection.Flickering=0", "r.TSR.ThinGeometryDetection=-1"]
    if story_meta is not None:
        # Story has extra sky and snow bounce. Reduce indirect fill most,
        # leaving more of the directional and lantern highlights on the trees.
        # These are process-only native radiance controls, not UE camera EV.
        bridge_settings += ["wlg.Forest.Fill=0.90", "wlg.Forest.Exposure=0.89",
                            "wlg.Forest.Snow=0.82",
                            "wlg.Forest.NeedleSaturation=0.50"]
    # TemporalForest keeps the Nanite trees as shadow casters even when the
    # NVIDIA pass draws them. Cache virtual pages instead of rasterizing four
    # directional cascades every frame. Leave the user's DefaultEngine.ini alone.
    shadow_settings = (",[/Script/Engine.RendererSettings]:r.Shadow.Virtual.Enable=1"
                       ",[SystemSettings]:r.GPUCsvStatsEnabled=1" if temporal else "")
    if editor:
        # UE computes the actual budget from the PIE viewport, not the desktop.
        # Use the same budget in both runs. The edit viewport has a separate cap.
        # Do not open the blocking Win32 log console. Keep -abslog and Output Log.
        # Let the engine's scalability tier pick TSR history/rejection quality.
        aa = ["r.AntiAliasingMethod=4", "r.TemporalAA.Upsampling=1",
              "r.TSR.History.ScreenPercentage=100", "t.MaxFPS=60",
              "r.Editor.Viewport.MaxRenderingResolution=1080",
              "r.ScreenPercentage=100", "r.DynamicRes.OperationMode=0",
              "r.ScreenPercentage.MinResolution=0", f"r.ScreenPercentage.MaxResolution={render_height}"]
        # UE's editor Python plugin runs a full Python collection in the
        # pre-GC callback. Keep it on demand during Play. Content authoring
        # can explicitly request the usual interpreter startup.
        if not editor_python:
            aa.append("Engine.Python.IsPythonLifeCycleDynamic=1")
        if scene is not None:
            aa += bridge_settings
        args = [str(exe), str(project / "WLGForest.uproject"), level, "-editor", "-dx12",
                *native_args, "-ini:Engine:" + ",".join("[SystemSettings]:" + s for s in aa) + shadow_settings]
        return sp.list2cmdline(args) + ' -abslog="' + str(log) + '"'
    if temporal:
        aa = ["r.AntiAliasingMethod=4", "r.TemporalAA.Upsampling=1",
              "r.TSR.History.SampleCount=16", "r.TSR.RejectionAntiAliasingQuality=3",
              "r.TSR.History.ScreenPercentage=100", *bridge_settings]
        settings.extend(aa)
    elif tsr:
        # The UE raster path supplies its own motion vectors and jitter. Keep
        # history at display resolution to limit the cost on an 8 GiB laptop.
        settings.extend(["r.AntiAliasingMethod=4", "r.TemporalAA.Upsampling=1",
                         "r.TSR.History.ScreenPercentage=100", "r.TSR.ShadingRejection.Flickering=1",
                         "r.TSR.ThinGeometryDetection=1"])
    if low_latency:
        # Limit the game thread to one RHI frame ahead, without a full CPU flush.
        settings.extend(["r.GTSyncType=1", "r.OneFrameThreadLag=1", "r.VSync=0"])
    # UE 5.9 re-parses -Res=...wf during Alt+Enter and F11, overriding the
    # requested mode. Keep the start mode separate from the numeric size.
    args = [str(exe), str(project / "WLGForest.uproject"), level + "?game=/Script/WLGForest.WLGWalkMode",
            "-game", "-dx12", *native_args, "-windowed" if window else "-fullscreen",
            f"-ResX={w}", f"-ResY={h}", "-NoSplash",
            "-ini:Engine:" + ",".join("[SystemSettings]:" + s for s in settings) + shadow_settings
            + ",[/Script/Engine.UserInterfaceSettings]:bAllowHighDPIInGameMode=True"]
    if low_latency:
        args.append("-ini:Input:[/Script/Engine.InputSettings]:bEnableMouseSmoothing=False")
    # GameUserSettings re-applies FrameRateLimit after reading SystemSettings.
    # Set the cap in the startup commands once those settings have been applied.
    game_cap = "t.MaxFPS 60," if temporal else ""
    # UE parses a quoted value after '='. Do not send the command through cmd.exe.
    return (sp.list2cmdline(args) + display_keys(scale)
            + ' -abslog="' + str(log) + '" -LogCmds="LogViewport Verbose"'
            f' -ExecCmds="{game_cap}r.SetRes,r.AntiAliasingMethod,r.ScreenPercentage,r.FXAA.Quality,'
            'r.VSync,r.GTSyncType,r.OneFrameThreadLag,stat unit,stat fps"')


def run(n, mode, size, window=None, render_height=720, *, low_latency=False, editor=False,
        needles=False, legacy_needles=False, ue_only=False, story=False, editor_python=False):
    with ue_queue.turn("Editor" if editor else "Display-" + mode):
        return _run(n, mode, size, window, render_height, low_latency=low_latency,
                    editor=editor, needles=needles, legacy_needles=legacy_needles,
                    ue_only=ue_only, story=story, editor_python=editor_python)


def _run(n, mode, size, window, render_height, *, low_latency, editor,
         needles, legacy_needles, ue_only, story, editor_python):
    check(not story or mode == "9", "Карта Story доступна в режиме 9.")
    check(not ue_only or (editor and mode == "9" and not needles and not legacy_needles),
          "Для сравнения в редакторе используйте --editor --ue-only без параметров хвои.")
    # -I omits the launcher directory from the module search path.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import wlg_capture
        if story:
            import player_install
            import story_install
        if not ue_only and (needles or mode == "9"):
            import wlg_light
    finally:
        sys.path.pop(0)
    w, h = window or size
    scale = scale_for(w, h, render_height)
    if not editor:
        print(f"Вывод {w}x{h}  |  Рендер около {round(w*scale/100)}x{round(h*scale/100)} ({scale:g}%)")
    ensure_idle()
    print("Проверяю сборку, видеокарту и данные последнего запуска Play-Native...")
    exe, level, scene = check_build(n)
    project = n.PROJECT
    temporal = mode == "9"
    if temporal:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Temporal"))
        import temporal_build
        if editor and not (project.with_name("TemporalForest") / temporal_build.STAMP).is_file():
            print("Первый запуск. Собираю отдельный проект Unreal и рендерер NVIDIA.")
            temporal_build.build(n)
        elif editor:
            compact = temporal_build.editor_upgrade(n, exe, level, scene)
            if compact is not None:
                print("Обновляю плагин и рендерер NVIDIA с сохранением кэша сборки.")
                temporal_build.build(n, compact=compact)
        project, scene = temporal_build.verify(n, exe, level, scene)
    story_meta = None
    if story:
        level, scene, story_meta = story_install.activate(n, project, scene, raster=ue_only)
        player_install.install(n, project, exe.parents[3])
    if not ue_only and (temporal or needles):
        print("Проверяю новые иголки. При первой подготовке дождитесь экспорта моделей.")
        scene = wlg_light.cached(n, scene, legacy=legacy_needles or not temporal)
    raster = mode in RASTER_MODES or ue_only
    prefix = "Raster" if raster else "Native"
    log = project / "Saved/Logs" / datetime.datetime.now().strftime(f"{prefix}-M{mode}-%Y%m%d-%H%M%S-%f.log")
    n.preview.local_file(project, Path("Saved/Logs")).mkdir(exist_ok=True, parents=True)
    env = os.environ.copy()
    env.pop("UE_ADDITIONAL_PLUGIN_PATHS", None)
    # No per-branch motion vectors yet. A stationary forest lets UE reproject
    # geometry from current depth and the previous view transform.
    lighting_mode = "8" if ue_only else {"4": "1", "9": "6"}.get(mode, mode)
    with tree_variant(n, scene, mode == "4") as model, lighting(model, lighting_mode) as selected:
        cmd = command(exe, project, level, None if raster else selected, log, size, window,
                      render_height, low_latency=low_latency, tsr=(mode in ("8", "9")),
                      temporal=temporal, editor=editor, story_meta=story_meta, editor_python=editor_python)
        print("Редактор UE без рендерера NVIDIA" if ue_only else MODES[mode], "\nЖурнал:", log)
        if low_latency:
            print("Тест отклика включён. VSync и сглаживание мыши отключены, возможны разрывы кадра.")
        if editor:
            print("Проект:", project / "WLGForest.uproject")
            print(f"Лимит 60 FPS. Окно редактора до 1080p, Play до {render_height}p в пересчёте на 16:9.")
            print("Play — Nanite, загрузка леса NVIDIA отключена." if ue_only else
                  "Редактор — Nanite. Для NVIDIA выберите Play > New Editor Window (PIE), один игрок.")
            print("Сборка готова. Оставьте консоль открытой до выхода из редактора.")
        else:
            print(f"Рендер  F6 — 50%   F7 — 75%   F8 — 100%   F10 — исходные {scale:g}%")
            print("Смотрите RenderRes в stat unit. Alt+Enter меняет режим окна.")
            if story:
                print("Esc или P — пауза. В меню L меняет язык, Enter сохраняет, Q открывает подтверждение выхода.")
                print("B — замер 180 кадров. Перед выходом дождитесь записи CSV.")
            else:
                print("R — к крыльцу. B — замер 180 кадров. Дождитесь записи CSV перед выходом через Esc.")
        if not raster:
            print("Дождитесь переключения на NVIDIA (WLG_SWITCH).")
        if mode == "4" or temporal or needles:
            ensure_idle()  # The tree export can take a while.
        if temporal:
            temporal_build.ensure_project_utf8(n, project)
            temporal_build.update_fog_maps(n, project)
            temporal_build.update_nanite_materials(n, project)
        before = wlg_capture.snapshot(project)
        proc = sp.Popen(cmd, executable=str(exe), cwd=exe.parent, env=env, shell=False)
        print(f"UnrealEditor.exe PID {proc.pid}. Журнал в редакторе: Window > Output Log.", flush=True)
        try:
            rc = proc.wait()
        except KeyboardInterrupt:
            print("Закройте окно игры. Ожидаю завершения UE.")
            rc = proc.wait()
    captures = {}
    status = last_state(n, log, captures=captures)
    if editor:
        check(rc == 0 and status != "FALLBACK_OR_ERROR", f"Проверьте журнал редактора. Код выхода UE: {rc}")
        return
    expected = "UE_ONLY" if raster else "GPU_HITS_AND_RESOLVE"
    check(rc == 0 and status == expected, f"Проверьте журнал игры. Код выхода UE: {rc}")
    print(f"Режим {mode} | --low-latency {'ON' if low_latency else 'OFF'} | сверяйте RenderRes во время замера")
    wlg_capture.report(project, before, captures)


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
    parser.add_argument("--low-latency", action="store_true",
                        help="Test one-frame RHI sync without VSync or mouse smoothing.")
    parser.add_argument("--needles", action="store_true", help="Use wider sparse needles in modes 5/6 (always on in 9).")
    parser.add_argument("--legacy-needles", action="store_true", help="Compare the previous tree meshes in mode 9.")
    parser.add_argument("--editor", action="store_true", help="Build if missing and open the full Unreal editor with the TSR bridge.")
    parser.add_argument("--editor-python", action="store_true", help="With --editor, initialize Python at startup for authoring tools.")
    parser.add_argument("--ue-only", action="store_true", help="With --editor, compare the same project in Nanite without loading WLGRenderer.")
    parser.add_argument("--original-map", action="store_true", help="Open the previous Native level instead of Story.")
    args = parser.parse_args()
    check(not args.editor_python or args.editor, "Используйте --editor-python вместе с --editor.")
    check(not args.ue_only or args.editor, "Используйте --ue-only вместе с --editor.")
    if args.editor:
        check(args.mode in (None, "9") and not (args.check or args.status or args.window or args.low_latency),
              "Запустите Open-WLG-Editor.cmd без параметров игры.")
        args.mode = "9"
    check(not args.needles or args.mode in ("5", "6", "9"), "Параметр --needles доступен в режимах 5, 6 и 9.")
    check(not args.legacy_needles or (args.mode == "9" and not args.needles),
          "Для сравнения моделей используйте --editor --legacy-needles или --mode 9 --legacy-needles.")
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
        run(n, args.mode, desktop, window, args.render_height, low_latency=args.low_latency,
            needles=args.needles, editor=args.editor, legacy_needles=args.legacy_needles, ue_only=args.ue_only,
            story=args.mode == "9" and not args.original_map, editor_python=args.editor_python)
        return
    while True:
        w, h = window or desktop
        scale = scale_for(w, h, args.render_height)
        label = "Окно" if window else "Без рамки"
        print(f"WLG Native  |  DX12  |  {label} {w}x{h}  |  TSR в 8 и 9, иначе FXAA  |  DLSS выключен")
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
            run(n, choice, desktop, window, args.render_height, low_latency=args.low_latency,
                story=choice == "9" and not args.original_map)
            return


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ImportError, AttributeError, KeyError, TypeError,
            configparser.Error, sp.SubprocessError, EOFError, KeyboardInterrupt) as e:
        sys.exit("WLG Display: " + str(e))
