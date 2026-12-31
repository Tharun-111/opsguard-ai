import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from opsguard.cli import main
from opsguard.data import SourceSpec, SOURCES, parse_line
from opsguard.model import (chronological_split, event_frame, run_benchmark, choose_threshold,
                            SeverityRate, FEATURE_COLUMNS)
from test_data import fixture


class TestBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [parse_line(x) for x in fixture().decode().splitlines()]

    def test_whole_day_partitions(self):
        train, val, test = chronological_split(self.rows)
        self.assertLess(max(x.day for x in train), min(x.day for x in val))
        self.assertLess(max(x.day for x in val), min(x.day for x in test))
        self.assertEqual(len(train)+len(val)+len(test), len(self.rows))
        frame = event_frame(self.rows)
        self.assertEqual(list(frame.columns), FEATURE_COLUMNS)
        self.assertNotIn("FIXTUREALERT", frame.to_string())

    def test_strong_severity_baseline(self):
        baseline = SeverityRate().fit(pd.DataFrame({"severity": ["INFO", "FATAL", "FATAL"]}),
                                      np.array([0, 1, 1]))
        scores = baseline.score(pd.DataFrame({"severity": ["INFO", "FATAL", "UNKNOWN"]}))
        self.assertGreater(scores[1], scores[0])
        self.assertAlmostEqual(scores[2], 2/3)

    def test_validation_threshold_and_evaluation(self):
        report = run_benchmark(self.rows)
        selected = report["selected_model"]
        self.assertIn("Severity-rate baseline", report["test"])
        for name, val in report["validation"].items():
            self.assertEqual(val["threshold"], report["test"][name]["threshold"])
        result = report["test"][selected]
        self.assertEqual(sum(result[m] for m in ("tn", "fp", "fn", "tp")),
                         report["splits"]["test"]["rows"])
        self.assertEqual(selected, max(report["validation"],
                         key=lambda name: report["validation"][name]["average_precision"]))
        self.assertEqual(choose_threshold(np.array([0, 0, 1, 1]),
                         np.array([.1, .4, .6, .7])), .6)

    def test_cli_writes_aggregate_only(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            raw = fixture()
            spec = SourceSpec("sample", "https://fixture.invalid/log", "fixture.log", "sha256",
                              hashlib.sha256(raw).hexdigest())
            (path / spec.filename).write_bytes(raw)
            output = path / "evaluation.json"
            with patch.dict(SOURCES, {"sample": spec}), contextlib.redirect_stdout(io.StringIO()):
                result = main(["evaluate", "--mode", "sample", "--data-dir", str(path),
                               "--output", str(output)])
            self.assertEqual(result, 0)
            content = output.read_text()
            report = json.loads(content)
            self.assertEqual(report["population"]["alerts"], 21)
            self.assertEqual(report["scope"], "official 2k sample only, not full BGL")
            for private in ("nodeA", "nodeB", "FIXTUREALERT", "routine heartbeat",
                            "simulated process failure"):
                self.assertNotIn(private, content)
