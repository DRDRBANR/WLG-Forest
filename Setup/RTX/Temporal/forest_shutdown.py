"""Cooperative cancellation and teardown diagnostics for the staged PIE renderer."""
from pathlib import Path
import tempfile


_CANCEL = """// Only this flag crosses the render thread / bootstrap worker boundary.
// A stop can arrive before the worker enters WLGStart. Reset only after join.
std::atomic<bool> wlgCancelRequested{false};

void checkStartup()
{
  if(wlgCancelRequested.load(std::memory_order_acquire))
    throw std::runtime_error("WLG_STOP stage=cancelled");
}
"""

_EXPORT = """extern "C" __declspec(dllexport) void WLGCancelStart()
{
  wlgCancelRequested.store(true, std::memory_order_release);
}
"""

_STOP = """    if (Bootstrap.IsValid())
    {
        if (!Bootstrap.IsReady() && Library)
        {
            using FCancelStart = void (*)();
            auto Cancel = reinterpret_cast<FCancelStart>(
                FPlatformProcess::GetDllExport(Library, TEXT("WLGCancelStart")));
            if (Cancel) Cancel();
            UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=bootstrap_wait cancel=%d"), int32(Cancel != nullptr));
        }
        // The current NVIDIA stage must return before any driver objects or
        // function pointers can be released. Never unload on a timeout.
        Bootstrap.Wait();
        Bootstrap = TFuture<bool>();
        UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=bootstrap_done"));
    }
    if (Started)
    {
        UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=renderer_stop"));
        StopFn();
        UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=renderer_stopped"));
    }"""


def patch(plugin, vendor):
    plugin, vendor = Path(plugin).resolve(strict=True), Path(vendor).resolve(strict=True)
    project = vendor.parents[1]
    if (project.name != "TemporalForest" or vendor != project / "External/NVIDIA"
            or plugin != project / "Plugins/WLGNativeForest"
            or (vendor / ".git").exists() or not (vendor / ".wlg-native-source").is_file()):
        raise ValueError("Shutdown patch requires a staged TemporalForest")
    pending = {}

    def change(path, *edits):
        if path.resolve(strict=True) != path:
            raise ValueError(f"Redirected shutdown input {path}")
        source = path.read_text(encoding="utf-8")
        if "WLG_STOP stage=" in source or "WLGCancelStart" in source:
            raise ValueError(f"Already patched shutdown input {path}")
        for before, after in edits:
            if source.count(before) != 1:
                raise ValueError(f"Unexpected shutdown input {path}: {before[:76]}")
            source = source.replace(before, after)
        pending[path] = source

    def precede(anchor, line):
        return anchor, line + "\n" + anchor

    ue = plugin / "Source/WLGNativeForest/Private"
    change(ue / "WLGNativeForest.cpp",
           precede("        Target.store(nullptr);", """        // Scanned is assigned on the game thread before publishing Target.
        // After PIE cleanup both are cleared. A stale weak pointer still needs teardown.
        if (Scanned.IsExplicitlyNull() && !Target.load())
        {
            Failed.store(true);
            return;
        }
        UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=begin"));"""),
           ("            if (Probe) RHICmdList.SubmitAndBlockUntilGPUIdle();",
            """            UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=render_thread"));
            if (Probe && !Probe->IsReady())
            {
                UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=probe_wait"));
                RHICmdList.SubmitAndBlockUntilGPUIdle();
            }"""),
           precede("        ENQUEUE_RENDER_COMMAND(WLGTeardown)([this](FRHICommandListImmediate& RHICmdList)",
                   '        UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=enqueue"));'),
           ("        FlushRenderingCommands();",
            """        FlushRenderingCommands();
        UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=done"));"""))
    change(ue / "WLGPlatform.cpp",
           ("""    if (Bootstrap.IsValid()) { Bootstrap.Wait(); Bootstrap = TFuture<bool>(); }
    if (Started) StopFn();""", _STOP),
           ("    if (Library) FPlatformProcess::FreeDllHandle(Library);",
            """    if (Library)
    {
        UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=dll_unload"));
        FPlatformProcess::FreeDllHandle(Library);
        UE_LOG(LogWLGForest, Display, TEXT("WLG_STOP stage=dll_unloaded"));
    }"""))
    change(vendor / "src/WLGRenderer.cpp",
           precede("#include <chrono>", "#include <atomic>"),
           precede("struct Session\n{", _CANCEL),
           precede("    auto owner = std::make_unique<Session>();", "    checkStartup();"),
           precede("    hasContext = context.init(setup);", "    checkStartup();"),
           precede("    renderer.beginStagedInit(init);", "    checkStartup();"),
           ("      renderer.runInitStage(Stage(i));",
            """      checkStartup();
      renderer.runInitStage(Stage(i));
      checkStartup();"""),
           precede('extern "C" __declspec(dllexport) void WLGStop()', _EXPORT),
           ("  delete old;", "  delete old;\n  wlgCancelRequested.store(false, std::memory_order_release);"),
           precede("    try { if(hasContext) context.waitIdle(); } catch(...) {}",
                   '    log("WLG_STOP stage=queue_idle");'),
           precede("    try { if(renderer.m_context) renderer.deinit(); }",
                   '    log("WLG_STOP stage=renderer_deinit");'),
           precede("    try { if(hasContext) context.deinit(); }",
                   '    log("WLG_STOP stage=context_deinit");'),
           precede("    try { if(hasHeap) heap.deinit(); }",
                   '    log("WLG_STOP stage=heap_deinit");'))

    # Validate all inputs before publishing any change to the temporary staging tree.
    for path, source in pending.items():
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            staged = Path(out.name)
            out.write(source.encode("utf-8"))
        try:
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
