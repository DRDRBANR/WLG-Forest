import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wlg_reports as r


class Receipts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for attr in ("LOCAL", "ROOT"):
            mock = patch.object(r, attr, self.root)
            mock.start()
            self.addCleanup(mock.stop)
        self.task = "WLG-999"
        (self.root / "inbox").mkdir()
        self.file = self.root / "inbox" / (self.task + ".json")
        self.output = self.root / "Model"
        self.output.write_bytes(b"Model")
        self.card = dict(id=self.task, owner="WIN-01", machine="BANRS_LAPTOP",
                         scope=["model"], status="active", depends=[])
        self.env = dict(source="thread", turn="turn", report=dict(
            project="example", role="WIN-01", node="BANRS_LAPTOP", task=self.task,
            handoff="test", checks=["check"], limits=[], state="ready",
            files=[dict(path="Model", sha256=r.sha(self.output))]))

    def run_action(self, action="receive", digest=""):
        self.file.write_text(json.dumps(self.env), encoding="utf-8")
        config = dict(slug="example", threads={"WIN-01": "thread"}, section="section", turns={self.task: "turn"})
        with patch.object(r, "open_profile") as profile, patch.object(r, "update"), contextlib.redirect_stdout(io.StringIO()):
            m = profile.return_value = (unittest.mock.MagicMock(), config, None, None)
            m[0].cards.return_value = {self.task: self.card, "dep": dict(status="active")}
            m[0].codex_plan.return_value = [dict(slot="section", id="section"),
                dict(slot="WIN-01", id="thread", section="section", node=self.card["machine"])]
            r.main(argparse.Namespace(action=action, task=self.task, digest=digest, note="Reviewed"))

    def test_scope_and_identity(self):
        for obj, key, wrong in [(self.env, "source", "elsewhere"), (self.env, "turn", "old"),
                                (self.env["report"], "project", "other"),
                                (self.env["report"], "node", "Antonov"),
                                (self.env["report"]["files"][0], "path", "Model/../secret")]:
            with self.subTest(key=key), patch.dict(obj, {key: wrong}), self.assertRaises(ValueError):
                self.run_action()
            self.assertEqual(self.card["status"], "active")

    def test_mutation(self):
        self.run_action()
        self.output.write_bytes(b"edited")
        with self.assertRaises(ValueError):
            self.run_action("accept", r.sha(self.file))

    def test_blocked(self):
        self.env["report"].update(state="blocked", files=[])
        self.run_action()
        self.assertEqual(self.card["status"], "active")
        with self.assertRaises(ValueError):
            self.run_action("accept", r.sha(self.file))

    def test_accept_requires_review_and_dependencies(self):
        self.run_action()
        self.run_action()
        self.assertEqual(self.card["status"], "review")
        with self.assertRaises(ValueError):
            self.run_action("accept", "wrong")
        self.card["depends"] = ["dep"]
        with self.assertRaises(ValueError):
            self.run_action("accept", r.sha(self.file))
        self.card["depends"] = []
        self.run_action("accept", r.sha(self.file))
        self.assertEqual(self.card["status"], "merged")
