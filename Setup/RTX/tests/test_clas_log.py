"""Offline UE log fixtures for the Windows forest launcher."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clas_log import report


CAP = "LogD3D12RHI: NVIDIA Ray Tracing Cluster Operations supported and enabled"
RT = "LogRendererCore: Ray tracing is enabled."
MODE = 'r.RayTracing.Nanite.Mode = "2"      LastSetBy: SystemSettingsIni'
STATS = ("[2026.12.26-00.01.01:000][121]LogStats:       2.125MB  -  CLAS Allocated Size"
         " - STAT_NaniteRayTracingCLASAllocatedSize - STATGROUP_NaniteRayTracing - STATCAT_Advanced")
RUN = [CAP, RT, "LogRendererCore: Ray tracing shaders are enabled.", MODE, STATS]


class LogTests(unittest.TestCase):
    def test_usage(self):
        state, hints = report(iter(RUN))
        self.assertEqual(state, "CLAS activity confirmed")
        self.assertIn("2.125MB", " ".join(hints))
        for stat in ("128  -  CLAS Builds", "32  -  BLAS Resident Clusters",
                     "0.216MB  -  STAT_NaniteRayTracingCLASAllocatedSize - STATGROUP_NaniteRayTracing"):
            lines = [CAP, RT, "LogConfig: Set CVar [[r.RayTracing.Nanite.Mode:2]]", "LogStats: " + stat]
            self.assertEqual(report(lines)[0], state)

    def test_partial_startup_evidence(self):
        for missing in (CAP, RT, MODE, STATS):
            with self.subTest(missing=missing):
                result, _ = report(line for line in RUN if line != missing)
                self.assertIn("unconfirmed", result)
        state, hints = report([MODE, CAP])
        self.assertIn("requested", state)
        self.assertIn("not confirmed", hints[1])
        self.assertIn("unconfirmed", report([])[0])

    def test_capacity_requests_and_command_echo_do_not_prove_usage(self):
        values = ["512.000MB  -  CLAS Buffer Size", "3MB  -  CLAS Requested Size",
                  "0.000MB  -  CLAS Allocated Size", "1.0  -  CLAS Quality Scale",
                  "0  -  CLAS Builds", "10 - BLAS Builds", "200KB - CLAS Required Size"]
        lines = RUN[:-1] + ["LogStats: " + v for v in values]
        lines += ["LogInit: Command Line: -ExecCmds=" + STATS, "LogCsvProfiler: Added CsvExecCommand " + STATS]
        self.assertIn("unconfirmed", report(lines)[0])

    def test_fallback_beats_requested_mode(self):
        for message in (
            "LogNanite: Warning: Unable to use ERayTracingMode::CLAS because device doesn't support ray tracing cluster operations.",
            "LogD3D12RHI: NVIDIA Ray Tracing Cluster Operations not supported on this device",
            "LogD3D12RHI: Skipped NVAPI RT queries since we the feature level is below SM6",
            "LogRendererCore: Ray tracing is disabled. Reason: not supported by current RHI.",
            "LogRendererCore: Ray tracing shaders are disabled.",
        ):
            with self.subTest(message=message):
                state, hints = report(RUN + [message])
                self.assertIn("unavailable", state)
                self.assertIn(message, hints)

    def test_renderer_errors_not_treated_as_success(self):
        for message in ("LogD3D12RHI: Error: device went missing",
                        "LogWindows: Error: Fatal error: Out of video memory",
                        "LogMaterial: Warning: Failed to compile Material /Game/WLG_Dusk/Materials/M_TaigaNeedle"):
            self.assertIn("error", report(RUN + [message])[0])
        self.assertEqual(report(RUN + ["LogAudio: Warning: Unrelated audio message"])[0], "CLAS activity confirmed")

    def test_budget_is_separate_from_activity(self):
        pressure = "LogRenderer: Warning: Nanite Ray Tracing page 43 requires up to 45 CLAS blocks but the pool only holds 40."
        for issue in (pressure, "LogStats:  12  -  CLAS Allocation Failures", "LogStats:  6  -  CLAS Budget Deferrals"):
            self.assertIn("budget warnings", report(RUN + [issue])[0])
            self.assertIn("unconfirmed", report(RUN[:-1] + [issue])[0])
        self.assertEqual(report(RUN + ["LogStats:  0  -  CLAS Allocation Failures"])[0], "CLAS activity confirmed")

    def test_last_session_and_current_mode(self):
        self.assertIn("unconfirmed", report("\n".join(RUN + ["Log file open, 12/26/26 03:00:00", MODE]))[0])
        for mode in ("0", "1", "20"):
            change = "LogConsoleManager: r.RayTracing.Nanite.Mode = " + mode
            self.assertIn("inactive", report(RUN + [change])[0])
            self.assertIn("unconfirmed", report(RUN + [change, MODE])[0])


if __name__ == "__main__":
    unittest.main()
