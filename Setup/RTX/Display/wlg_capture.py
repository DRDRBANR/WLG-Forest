"""Summarise this run's UE CsvProfile captures without exporting metadata."""
import csv
import gzip
import io
import math
from pathlib import Path
import statistics
import zlib

MAX_BYTES = 16 * 1024 * 1024
TARGET = 180
METRICS = ("FrameTime", "GameThreadTime", "RenderThreadTime", "RHIThreadTime",
           "GPUTime", "GPU/ShadowDepths", "InputLatencyTime")


def snapshot(project):
    files = {}
    folder = Path(project) / "Saved/Profiling/CSV"
    try:
        for path in folder.iterdir():
            if not path.name.lower().endswith((".csv", ".csv.gz")):
                continue
            try:
                if path.is_file() and not path.is_symlink():
                    stat = path.stat()
                    files[path] = stat.st_mtime_ns, stat.st_size
            except OSError:
                continue
    except OSError:
        pass
    return files


def _summary(path):
    opener = gzip.open if path.name.lower().endswith(".gz") else open
    with opener(path, "rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError
    text = raw.decode("utf-8-sig", errors="replace")
    # UE can add columns during recording. Its final EVENTS header lists all
    # columns in order, followed by metadata including the launch command.
    end = text.rfind("\nEVENTS,")
    if end >= 0:
        header = text[end + 1:].partition("\n")[0]
        text = text[:end]
    else:
        header = text.partition("\n")[0]
    columns = [name.strip() for name in next(csv.reader([header]))]
    if "FrameTime" not in columns:
        raise ValueError
    indices = {name: columns.index(name) for name in METRICS if name in columns}
    gc_name = "Exclusive/GameThread/GarbageCollection"
    gc_index = columns.index(gc_name) if gc_name in columns else None
    gc_times = []
    samples = {name: [] for name in METRICS}
    for row in csv.reader(io.StringIO(text)):
        if not row or row[0] == "EVENTS" or row[0].startswith("[HasHeaderRowAtEnd]"):
            continue
        for name, index in indices.items():
            try:
                value = float(row[index])
                # Cached shadows can have no work in a frame.
                if not math.isfinite(value) or value < 0 or (value == 0 and name != "GPU/ShadowDepths"):
                    raise ValueError
            except (IndexError, ValueError):
                if name == "FrameTime":
                    break
                continue
            samples[name].append(value)
            if name == "FrameTime" and gc_index is not None:
                # Earlier frames need not have this column.
                try:
                    gc_ms = float(row[gc_index])
                except (IndexError, ValueError):
                    gc_ms = 0.
                gc_times.append(gc_ms if math.isfinite(gc_ms) and gc_ms > 0 else 0.)
    frames = sorted(samples["FrameTime"])
    count = len(frames)
    if not count:
        raise ValueError
    mean = statistics.fmean(frames)
    p95 = frames[math.ceil(0.95 * count) - 1]
    p99 = frames[math.ceil(0.99 * count) - 1]
    status = " (неполный замер)" if count < TARGET else ""
    result = [f"{count} кадров{status}", f"FrameTime {mean:.2f} мс",
              f"{1000 / mean:.1f} FPS", f"p95 {p95:.2f} мс", f"p99 {p99:.2f} мс"]
    # Even p99 can hide a single stall at a lamp or a collection boundary.
    # UE reports elapsed time between frame starts. Keep both the slow
    # frame and the previous game-thread sample in reach for inspection.
    peak = samples["FrameTime"].index(frames[-1])
    result.extend([f"пик {frames[-1]:.2f} мс (кадр {peak+1})",
                   f"дольше 20 мс — {sum(t>20 for t in frames)}",
                   f"дольше 33,33 мс — {sum(t>1000/30 for t in frames)}"])
    for name in METRICS[1:]:
        if samples[name]:
            result.append(f"{name} (медиана) {statistics.median(samples[name]):.2f} мс")
    if gc_times and frames[-1] > 20:
        adjacent = max(gc_times[max(0, peak-1):peak+1])
        if adjacent:
            result.append(f"очистка памяти на пике или за кадр до него — до {adjacent:.2f} мс")
    return ", ".join(result)


def report(project, before, captures=None):
    seen = False
    for path, stamp in sorted(snapshot(project).items()):
        if stamp == before.get(path):
            continue
        if captures is not None:
            if path.name not in captures:
                continue
            seen = True
            if not captures[path.name]:
                print(f"{path.name} — замер пропущен. При старте ещё не было подтверждения режима.")
                continue
        try:
            if stamp[1] > MAX_BYTES:
                raise ValueError
            message = _summary(path)
        except (OSError, EOFError, ValueError, ArithmeticError, csv.Error, zlib.error, StopIteration):
            message = "Замер пропущен. Проверьте формат, размер и завершение записи CSV."
        print(f"{path.name} — {message}")
    if captures is not None and not seen:
        print("Нет завершённых замеров. Нажмите B в игре или введите CsvProfile FRAMES=180 в консоли UE.")
