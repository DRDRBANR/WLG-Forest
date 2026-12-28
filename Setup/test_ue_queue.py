"""Use separate real processes in an isolated queue. No game or graphics device required."""
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ue_queue as q
sys.path.pop(0)


# Only the machine probe is replaced. All queue files and locks are real.
DRIVER = r"""
from pathlib import Path
import sys, time, os
sys.path.insert(0, sys.argv[1])
import ue_queue as q
root = Path(sys.argv[2])
name = sys.argv[3]
q.directory = lambda: root / "queue"
q.POLL = .025
q._windows_gate = lambda: "busy" if (root/"busy").exists() else ""

def event(kind):
    with (root/"events").open("a", encoding="utf-8") as f:
        print(name, kind, file=f)

def run():
    event('begin')
    if name.startswith('crash'):
        os._exit(7)
    if name.startswith('hold'):
        while not (root/"go").exists():
            time.sleep(.025)
    time.sleep(.075)
    event('end')

if name == 'nested':
    q.hold_for_process(name)
    run()
elif name == 'wrapper':
    sys.exit(q.main(["--", sys.executable, "-I", "-B", "-c", sys.argv[4],
                     sys.argv[1], str(root), "nested"]))
else:
    with q.turn(name):
        run()
"""


class QueueTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="WLG test ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "queue"
        self.processes = []
        self.addCleanup(self.cleanup)

    def cleanup(self):
        for p in self.processes:
            if p.poll() is None:
                p.kill()
            p.wait()

    def start(self, name):
        p = subprocess.Popen([sys.executable, "-I", "-B", "-c", DRIVER, str(HERE),
                              str(self.root), name, DRIVER if name == "wrapper" else ""],
                             stderr=subprocess.DEVNULL)
        self.processes.append(p)
        return p

    def wait_for(self, condition):
        until = time.monotonic() + 15
        while not condition():
            if time.monotonic() >= until:
                self.fail(f"Timeout: {self.events()}, exit codes {[p.poll() for p in self.processes]}")
            time.sleep(.025)

    def events(self):
        log = self.root / "events"
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    def tickets(self):
        with q._edit(self.folder):
            return q._live(self.folder)

    @unittest.skipUnless(sys.platform == "win32", "Windows user profile")
    def test_shared_queue_across_redirected_profiles(self):
        for value in ("one", "two"):
            with patch.dict(q.os.environ, LOCALAPPDATA=str(self.root/value)):
                self.assertEqual(q.directory(), Path.home() / "AppData/Local/Temp/WLG/UnrealQueue")
        ticket = self.root / "000000000001-123-Loft.slot"
        with ticket.open("x+b") as owner:
            self.assertTrue(q._locked(owner))
            self.assertIn("Loft",q._previous_owner(self.root))
        self.assertEqual(q._previous_owner(self.root), "")
        self.assertTrue(ticket.exists())

    def test_fifo_and_no_overlap(self):
        self.start("hold")
        self.wait_for(lambda: self.events() == ["hold begin"])
        for i in range(1, 5):
            self.start(f"job{i}")
            self.wait_for(lambda: len(self.tickets()) == i + 1)
        self.assertEqual(self.events(), ["hold begin"])
        (self.root / "go").touch()
        for p in self.processes:
            self.assertEqual(p.wait(timeout=15), 0)
        self.assertEqual(self.events(), [f"{job} {phase}" for job in
                         ["hold", "job1", "job2", "job3", "job4"] for phase in ["begin", "end"]])
        self.assertEqual(self.tickets(), [])

    def test_editor_names_and_status(self):
        for name in ("UnrealEditor.exe", "UnrealEditor-Cmd.exe", "UNREALEDITOR-CMD.EXE",
                     "UnrealEditor-Win64-DebugGame.exe", "WLGForest.exe", "WLGForest-Win64-Shipping.exe"):
            self.assertTrue(q._is_editor(name), name)
        for name in ("UnrealEditorServices.exe", "ShaderCompileWorker.exe", "python.exe"):
            self.assertFalse(q._is_editor(name), name)
        self.assertEqual(q._jobs(["01", "01.03", "02"]), ["01.03", "02"])
        self.assertEqual(q._ahead(["01", "01.03", "01.04", "02"], "01.04"), ["01.03"])

    @unittest.skipUnless(sys.platform == "win32", "Windows processes")
    def test_windows_gate_sees_running_executable(self):
        # Exercise the actual process snapshot using this test's own executable.
        with patch.object(q, "_is_editor", side_effect=lambda n: n.lower() == Path(sys.executable).name.lower()):
            self.assertIn(" PID ", q._windows_gate())
        with patch.object(q, "_is_editor", return_value=False), patch.object(q, "MIN_COMMIT", 2**64):
            self.assertIn("available commit", q._windows_gate())

    def test_memory_or_external_editor_blocks_even_after_owner_crash(self):
        p = self.start("hold")
        self.wait_for(lambda: self.events() == ["hold begin"])
        (self.root / "busy").touch()
        next_job = self.start("after")
        self.wait_for(lambda: len(self.tickets()) == 2)
        p.kill()
        p.wait(timeout=10)
        time.sleep(.25)
        self.assertEqual(self.events(), ["hold begin"])
        (self.root / "busy").unlink()
        self.assertEqual(next_job.wait(timeout=15), 0)
        self.assertEqual(self.events(), ["hold begin", "after begin", "after end"])
        self.assertEqual(self.tickets(), [])

    def test_failed_job_and_cancelled_waiter_do_not_stall_queue(self):
        (self.root / "busy").touch()
        bad = self.start("crash")
        self.wait_for(lambda: len(self.tickets()) == 1)
        cancelled = self.start("cancelled")
        self.wait_for(lambda: len(self.tickets()) == 2)
        last = self.start("last")
        self.wait_for(lambda: len(self.tickets()) == 3)
        cancelled.kill()
        cancelled.wait(timeout=10)
        (self.root / "busy").unlink()
        self.assertEqual(bad.wait(timeout=15), 7)
        self.assertEqual(last.wait(timeout=15), 0)
        self.assertEqual(self.events(), ["crash begin", "last begin", "last end"])
        self.assertEqual(self.tickets(), [])

    def test_queued_script_can_use_its_own_queue_hook(self):
        (self.root / "busy").touch()
        outer = self.start("wrapper")
        self.wait_for(lambda: len(self.tickets()) == 1)
        second = self.start("after")
        self.wait_for(lambda: len(self.tickets()) == 2)
        (self.root / "busy").unlink()
        self.assertEqual(outer.wait(timeout=15), 0)
        self.assertEqual(second.wait(timeout=15), 0)
        self.assertEqual(self.events(), ["nested begin", "nested end", "after begin", "after end"])
        self.assertEqual(self.tickets(), [])

    def test_exception_and_exit_code(self):
        with patch.object(q, "directory", return_value=self.folder), patch.object(q, "_windows_gate", return_value=""):
            with self.assertRaises(FileNotFoundError):
                q.main(["--", str(self.root / "missing.exe")])
            self.assertEqual(q.main(["--", sys.executable, "-c", "raise SystemExit(13)"]), 13)
            self.assertEqual(self.tickets(), [])


if __name__ == "__main__":
    unittest.main()
