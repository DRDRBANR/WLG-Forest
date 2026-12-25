"""Read evidence from one UE 5.9 -game log. This never changes renderer settings."""
import re


_MODE = re.compile(
    r'(?:^|:\s*|Set CVar \[\[)r\.RayTracing\.Nanite\.Mode\s*[:=]\s*"?([0-9]+)"?(?=\s|\]|$)',
    re.I,
)
# FStatsUtils::DebugPrint writes the value first, followed by the display name,
# internal stat ID and group. Pool capacity, demand and quality are not usage.
_COUNTER = re.compile(
    r'^LogStats:\s*(\d+(?:\.\d+)?)\s*(?:[KMGT]?i?B)?\s+-\s+(?:STAT_NaniteRayTracing)?'
    r'(CLAS ?Allocated ?Size|CLAS ?Builds|BLAS ?Resident ?Clusters|CLAS ?Allocation ?Failures|CLAS ?Budget ?Deferrals)'
    r'(?:\s+-\s+.*)?$', re.I,
)
_ERROR = re.compile(
    r'\bFatal error:|\bGPU crashed|\bDXGI_ERROR_DEVICE_(?:REMOVED|HUNG|RESET)\b|'
    r'\bOut of video memory|\bRay tracing requires skin cache|'
    r'^Log(?:D3D12RHI|RHI|Renderer(?:Core)?|Nanite|ShaderCompilers|Shaders):\s*(?:Error|Fatal):|'
    r'\bFailed to compile Material .*?(?:Taiga|NeedleAtlas)', re.I,
)
_BUDGET = re.compile(
    r'CLAS Buffer is over budget|CLAS blocks but the pool only holds|'
    r'Limit of ray tracing scene append instances exceeded', re.I,
)


def report(lines):
    """Return a short English verdict and evidence for the latest session only."""
    if isinstance(lines, str):
        lines = lines.splitlines()
    cap = rt = False
    mode = usage = error = blocked = budget = None
    for raw in lines:
        line = re.sub(r'^(?:\[[^\]]*\]\s*)+', '', raw.lstrip('\ufeff').strip())
        if line.startswith("Log file open,"):
            cap = rt = False
            mode = usage = error = blocked = budget = None
            continue
        if line.startswith(("LogInit: Command Line:", "Cmd:", "LogCsvProfiler:")):
            continue
        if _ERROR.search(line):
            error = error or line[:220]
        if _BUDGET.search(line):
            budget = line[:220]
        if "Unable to use ERayTracingMode::CLAS" in line:
            blocked = ("UE fell back to proxy geometry", line)
        elif "NVIDIA Ray Tracing Cluster Operations not supported" in line:
            blocked = ("NVIDIA cluster operations unavailable", line)
        elif "Skipped NVAPI RT queries" in line:
            blocked = ("NVIDIA capability query skipped", line)
        elif re.search(r'(?:^|:\s*)Ray tracing (?:is|shaders are) disabled\b', line, re.I):
            blocked = ("Hardware ray tracing or its shaders disabled", line)
        elif "NVIDIA Ray Tracing Cluster Operations supported and enabled" in line:
            cap = True
        elif re.search(r'(?:^|:\s*)Ray tracing is enabled\.?$', line, re.I):
            rt = True

        match = _MODE.search(line)
        if match:
            mode = int(match[1])
            if mode != 2:
                usage = None
        counter = _COUNTER.match(line)
        if counter and float(counter[1]) > 0:
            if counter[2].lower().endswith(("failures", "deferrals")):
                budget = line[:220]
            else:
                usage = line[:220]

    hints = [
        "NVIDIA cluster operations: " + ("supported" if cap else "not confirmed"),
        "Hardware ray tracing: " + ("enabled" if rt else "not confirmed"),
        "r.RayTracing.Nanite.Mode: " + (str(mode) if mode is not None else "not logged"),
    ]
    if budget:
        hints.extend([budget, "Check CLAS memory pressure with stat NaniteRayTracing."])
    if error:
        return "CLAS unconfirmed: renderer error", [error, *hints]
    if blocked:
        return "CLAS unavailable: " + blocked[0], [blocked[1][:220], *hints]
    if mode is not None and mode != 2:
        return "CLAS inactive: Nanite ray tracing mode is not 2", hints
    if usage:
        hints.append(usage)
        if cap and rt and mode == 2:
            return ("CLAS activity confirmed" + (" with budget warnings" if budget else "")), hints
    else:
        hints.append("No positive CLAS usage recorded. In the forest run stat dumpnonframe NaniteRayTracing.")
    if mode == 2:
        return "CLAS requested, activity unconfirmed", hints
    return "CLAS unconfirmed: no mode 2 request logged", hints
