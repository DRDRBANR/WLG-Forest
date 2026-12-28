"""Run python3 -B Setup/RTX/Display/test_capture.py offline."""
from contextlib import redirect_stdout
import gzip
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wlg_capture as capture


class CaptureTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        self.folder = self.project / "Saved/Profiling/CSV"
        self.assertEqual(capture.snapshot(self.project), {})
        self.folder.mkdir(parents=True)

    def result(self, before=None):
        with redirect_stdout(io.StringIO()) as output:
            capture.report(self.project, before or {})
        return output.getvalue()

    def test_only_new_and_changed(self):
        old = self.folder / "old.csv"
        old.write_text("EVENTS,FrameTime\n,5\n")
        repeated = self.folder / "again.csv"
        repeated.touch()
        before = capture.snapshot(self.project)
        self.assertEqual(self.result(before), "")
        repeated.write_text("EVENTS,FrameTime\n,30\n")
        (self.folder / "new.csv").write_text("EVENTS,FrameTime\n,40\n")
        (self.folder / "notes.txt").touch()
        result = self.result(before)
        self.assertNotIn("old.csv", result)
        self.assertIn("again.csv", result)
        self.assertIn("new.csv", result)
        self.assertEqual(len(result.splitlines()), 2)

    def test_expanding_columns_and_nearest_rank(self):
        rows = ("EVENTS,FrameTime\n" + ",10\n" * 171 + ",110,5,0\n" * 7
                + ",110,10,20\n,110,15,30\nEVENTS,FrameTime,GPUTime,InputLatencyTime\n"
                + "[HasHeaderRowAtEnd],1,[commandline],private")
        (self.folder / "full.csv").write_text(rows, encoding="utf-8-sig")
        result = self.result()
        for expected in ("180 кадров", "FrameTime 15.00", "66.7 FPS", "p95 10.00",
                         "GPUTime (медиана) 5.00", "InputLatencyTime (медиана) 25.00"):
            self.assertIn(expected, result)
        self.assertNotIn("private", result)
        self.assertNotIn("неполный", result)

    def test_frame_tail_and_cached_shadow_pass(self):
        rows = ("EVENTS,FrameTime,GPU/ShadowDepths\n" + ",10,0\n" * 96
                + ",26,4\n" * 3 + ",50,32\n")
        (self.folder / "gpu.csv").write_text(rows)
        result = self.result()
        self.assertIn("p95 10.00 мс, p99 26.00 мс", result)
        self.assertIn("GPU/ShadowDepths (медиана) 0.00 мс", result)

    def test_single_stall_with_late_gc_counter(self):
        rows = ("EVENTS,FrameTime\n" + ",16.667\n" * 170
                + ",nan,44\n,16.67,9.5\n,35.296,1.3\n" + ",16.667,0\n" * 100
                + "EVENTS,FrameTime,Exclusive/GameThread/GarbageCollection\n")
        (self.folder / "lamp.csv").write_text(rows)
        result = self.result()
        self.assertIn("p99 16.67 мс", result)
        self.assertIn("пик 35.30 мс (кадр 172)", result)
        self.assertIn("дольше 20 мс — 1", result)
        self.assertIn("дольше 33,33 мс — 1", result)
        self.assertIn("до 9.50 мс", result)

    def test_partial_and_gzip(self):
        data = (b"EVENTS,FrameTime,GPUTime,InputLatencyTime\r\n"
                b",nan,2,2\r\n,0,2,2\r\n,-1,2,2\r\n,inf,2,2\r\n,20,0,\r\n,40\r\n,")
        (self.folder / "short.csv.gz").write_bytes(gzip.compress(data))
        result = self.result()
        self.assertIn("неполный", result)
        self.assertIn("FrameTime 30.00", result)
        self.assertNotIn("GPUTime", result)
        self.assertNotIn("InputLatencyTime", result)

    def test_bad_files_do_not_block_next_capture(self):
        (self.folder / "empty.csv").touch()
        (self.folder / "bad.csv").write_bytes(b"\xff\x00")
        (self.folder / "truncated.csv.gz").write_bytes(gzip.compress(b"test")[:-2])
        (self.folder / "big.csv").write_bytes(b" " * 201)
        (self.folder / "large.csv.gz").write_bytes(gzip.compress(b" " * 201))
        (self.folder / "working.csv").write_text("FrameTime\n25\n")
        with patch.object(capture, "MAX_BYTES", 200):
            output = self.result()
        self.assertEqual(output.count("пропущен"), 5)
        self.assertIn("40.0 FPS", output)


if __name__ == "__main__":
    unittest.main()
