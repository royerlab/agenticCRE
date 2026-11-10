"""Regression checks for cohort/trace identity rather than directory assumptions."""
import csv
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("run4_inventory", ROOT / "scripts/tool-access-evaluation/inventory_run4b.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
BUILDER = ROOT / "analysis/designbench-review/make_review_v2.py"


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "archive"
        self.session = self.source / "P1/rep0/session_original"
        self.session.mkdir(parents=True)
        events = [{"event": "tool_start", "tool_use_id": "one", "tool_name": "predict", "timestamp": "2026-01-01T00:00:00"},
                  {"event": "tool_end", "tool_use_id": "one", "tool_name": "predict", "timestamp": "2026-01-01T00:00:01"}]
        (self.session / "tool_calls.jsonl").write_text("\n".join(json.dumps(e) for e in events))
        (self.source / "runs.jsonl").write_text(json.dumps({"item_id": "P1", "status": "ok"}) + "\n")
        (self.source / "traces").mkdir()
        (self.source / "traces/armA_P1_rep00.json").write_text(json.dumps({"item_id": "P1", "prompt_verbatim": "request", "tool_calls": [{}], "schema_output": {"feasibility_verdict": "feasible", "designs": [{"sequence": "ACGT"}]}}))
        self.portal = self.root / "portal.json"
        self.portal.write_text(json.dumps({"runs": [{"id": "P1", "task": "request", "meta": {"tool_calls": 1}, "conclusion": {"verdict": "feasible", "sequences": 1}, "timeline": mod.timeline_builder(BUILDER)(events)}]}))
        self.marks = self.root / "private.csv"
        with self.marks.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["reviewer", "run", "item", "value", "comment"])
            writer.writeheader()
            writer.writerow({"reviewer": "PRIVATE_NAME", "run": "P1", "item": "BIO-1", "value": "PRIVATE_MARK", "comment": "PRIVATE_COMMENT"})

    def audit(self):
        return mod.inventory(self.source, self.portal, self.marks, BUILDER)

    def test_exact_timeline_match_and_no_private_content(self):
        result = self.audit()
        self.assertTrue(result["tasks"][0]["portal_trace_fully_matched"])
        text = json.dumps(result)
        for private in ["PRIVATE_NAME", "PRIVATE_MARK", "PRIVATE_COMMENT"]:
            self.assertNotIn(private, text)

    def test_ambiguous_session_is_not_accepted(self):
        other = self.session.parent / "session_duplicate"
        other.mkdir()
        (other / "tool_calls.jsonl").write_bytes((self.session / "tool_calls.jsonl").read_bytes())
        task = self.audit()["tasks"][0]
        self.assertEqual(len(task["portal_matching_sessions"]), 2)
        self.assertFalse(task["portal_trace_fully_matched"])

    def test_stopped_task_missing_runlog_remains_in_inventory(self):
        (self.source / "X4/rep0/session_stopped").mkdir(parents=True)
        result = self.audit()
        self.assertEqual(result["summary"]["attempted_task_count"], 2)
        self.assertEqual(result["summary"]["tasks_missing_runlog"], ["X4"])


if __name__ == "__main__":
    unittest.main()
