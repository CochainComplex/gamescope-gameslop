#!/usr/bin/env python3
"""Exercise showcase verdicts offline, starting with the driver's log format."""
import contextlib
import copy
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/framegen-showcase-report.py"
spec = importlib.util.spec_from_file_location("showcase_report", SCRIPT)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)

HEADER = dict(run="off", index=1, backend="wayland", size="1280x720", hz=60,
              render="", present="", client="fixture", seconds=15, warmup=1,
              debug=0, bin="gamescope", extra_env="", flags="", run_env="",
              render_gpu="seen", exit=124)
WINDOW = "real=250 gen=0 dreal=0 rep=0 flip_ms_avg=20 flip_ms_sd=1 src_flip_ms_p50=5 src_flip_ms_p95=8"


def session(*samples, first_window=2, **header):
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for rep, fields in enumerate(samples, 1):
            path = Path(tmp) / f"run1-r{rep}.log"
            lines = [f"framegen-showcase: {k}={v}" for k, v in dict(HEADER, rep=rep, **header).items()]
            lines.append(f"framegen-metrics: w=1 {WINDOW}")
            if fields:
                windows = fields if isinstance(fields, tuple) else (fields, fields)
                lines.extend(f"framegen-metrics: w={w} {sample}" for w, sample in enumerate(windows, first_window))
            path.write_text("\n".join(lines) + "\n")
            paths.append(path)
        return report.summarize(paths)


class CompareTests(unittest.TestCase):
    def verdict(self, base, candidate, expected):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = report.compare(base, candidate)
        self.assertEqual(status, expected, output.getvalue())
        self.assertIn(("PASS", "FAIL:", "NOT COMPARABLE:")[expected], output.getvalue())

    def test_equal_runs_without_optional_diagnostics(self):
        self.verdict(session(WINDOW), session(WINDOW, bin="other"), 0)

    def test_thresholds_are_inclusive(self):
        base = session(WINDOW)
        for field, limit, worse in (("real_s", 45, 44), ("fill", .99, .98),
                                    ("flip_ms_sd", 1.5, 1.6), ("lat_p50", 6, 6.1),
                                    ("lat_p95", 10, 10.1)):
            with self.subTest(field=field):
                candidate = copy.deepcopy(base)
                run = candidate["runs"][0]
                for value, expected in ((limit, 0), (worse, 1)):
                    run["median"][field] = run["reps"][0][field] = value
                    self.verdict(base, candidate, expected)

    def test_incomplete_sessions(self):
        for incomplete in (session(""), session(WINDOW, exit=1)):
            self.verdict(session(WINDOW), incomplete, 1)
            self.verdict(incomplete, session(WINDOW), 2)
            self.verdict(incomplete, incomplete, 2)

    def test_truncated_or_skipped_windows(self):
        base = session(WINDOW)
        self.verdict(base, session((WINDOW,)), 2)
        self.verdict(base, session((WINDOW,), exit=1), 1)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            session(WINDOW, first_window=3)
        self.assertEqual(error.exception.code, 2)

    def test_missing_gate_cannot_hide_behind_another_rep(self):
        partial = WINDOW.split(" src_flip_ms_p95")[0]
        self.verdict(session(partial), session(partial), 2)
        full = session(WINDOW, WINDOW)
        self.verdict(full, session(partial, WINDOW), 2)
        self.verdict(session(WINDOW, partial), full, 2)
        # A known regression in another measured field still wins.
        self.verdict(session(WINDOW), session(partial.replace("real=250", "real=200")), 1)

    def test_incomplete_window_cannot_hide_behind_another_window(self):
        base = session(WINDOW)
        for token in WINDOW.split():
            with self.subTest(token=token):
                partial = WINDOW.replace(token, "")
                self.verdict(base, session((WINDOW, partial)), 2)
        # A window with no live real frames has no live latency to report.
        generated = "real=0 gen=250 dreal=0 rep=0 flip_ms_avg=20 flip_ms_sd=1"
        mixed = session((WINDOW, generated))
        self.verdict(mixed, mixed, 0)

    def test_only_matched_unique_runs_and_reps_count(self):
        base = session(WINDOW, WINDOW)
        candidate = copy.deepcopy(base)
        candidate["runs"][0]["reps"].reverse()
        self.verdict(base, candidate, 0)
        self.verdict(base, session(WINDOW), 2)
        for rep in (1, 3):
            candidate["runs"][0]["reps"][0]["rep"] = rep
            self.verdict(base, candidate, 2)
        for index in (1, 3):
            candidate = copy.deepcopy(base)
            candidate["runs"].append(dict(base["runs"][0], index=index))
            self.verdict(candidate, base, 2)
            self.verdict(base, candidate, 2)
        base["runs"][0]["reps"].clear()
        self.verdict(base, base, 2)

    def test_invalid_reference_or_nonfinite_metric(self):
        base = session(WINDOW)
        invalid = copy.deepcopy(base)
        invalid["runs"][0]["median"]["real_s"] = 0
        self.verdict(invalid, base, 2)
        invalid = copy.deepcopy(base)
        invalid["runs"][0]["reps"][0]["fill"] = float("inf")
        self.verdict(base, invalid, 2)
        invalid["runs"][0]["median"]["fill"] = float("nan")
        self.verdict(invalid, base, 2)

    def test_context_device_and_latency_origin(self):
        base = session(WINDOW)
        for change in (dict(hz=120), dict(render_gpu="not_seen"), dict(flags="--other")):
            self.verdict(base, session(WINDOW, **change), 2)
        debug = session(WINDOW, debug=1)
        self.verdict(debug, debug, 2)
        delayed = session(WINDOW.replace("real=250", "real=0").replace("dreal=0", "dreal=250")
                          .replace("src_", "dreal_"))
        self.verdict(base, delayed, 2)
        self.verdict(delayed, delayed, 0)


if __name__ == "__main__":
    unittest.main()
