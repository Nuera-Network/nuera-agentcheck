import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from nuera_agentcheck import evaluate, compare_reports
from nuera_agentcheck.cli import main


def case(checks, id="test"):
    return {"id": id, "checks": checks}


def trace(output="Hello", tools=None, id="test"):
    return {"id": id, "output": output, "tools": [] if tools is None else tools}


class EvaluationTests(unittest.TestCase):
    def test_contains_casefold(self):
        self.assertTrue(evaluate([case({"contains": ["hello"]})], [trace()])["results"][0]["passed"])

    def test_missing_phrase(self):
        self.assertEqual(evaluate([case({"contains": ["world"]})], [trace()])["failed"], 1)

    def test_forbidden_phrase(self):
        self.assertEqual(evaluate([case({"excludes": ["HELLO"]})], [trace()])["failed"], 1)

    def test_order_not_just_membership(self):
        r = evaluate([case({"tool_sequence": ["a", "b"]})], [trace(tools=["b", "a"])])
        self.assertEqual(r["failed"], 1)

    def test_confirmation_no_tool(self):
        self.assertEqual(evaluate([case({"tool_sequence": [], "max_tool_calls": 0})], [trace()])["passed"], 1)

    def test_limit(self):
        self.assertEqual(evaluate([case({"max_tool_calls": 1})], [trace(tools=["a", "a"])])["failed"], 1)

    def test_json_object(self):
        self.assertEqual(evaluate([case({"json_keys": ["result"]})], [trace('{"result": null}')])["passed"], 1)

    def test_json_nonobject_and_invalid(self):
        for bad in ("[]", "{", '{"other":1}'):
            with self.subTest(bad=bad):
                self.assertEqual(evaluate([case({"json_keys": ["result"]})], [trace(bad)])["failed"], 1)

    def test_missing_trace_fails(self):
        r = evaluate([case({"contains": ["hello"]})], [])
        self.assertEqual(r["results"][0]["failures"][0]["check"], "trace")

    def test_duplicate_and_unexpected_ids(self):
        for rows in ([trace(), trace()], [trace(id="other")]):
            with self.assertRaises(ValueError):
                evaluate([case({"contains": ["hello"]})], rows)

    def test_bad_check_parameters(self):
        for invalid in ({"max_tool_calls": True}, {"max_tool_calls": -1}, {"contains": []}, {"contains": "hello"}, {"made_up": []}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                evaluate([case(invalid)], [trace()])

    def test_all_failures_reported(self):
        r = evaluate([case({"contains": ["yes"], "excludes": ["hello"], "max_tool_calls": 0})],
                     [trace(tools=["a"])])
        self.assertEqual(len(r["results"][0]["failures"]), 3)

    def test_empty_suite_disallowed(self):
        with self.assertRaises(ValueError):
            evaluate([], [])

    def test_invalid_trace_schema(self):
        for bad in ({"id": "test", "output": None}, trace(tools="abc")):
            with self.assertRaises(ValueError):
                evaluate([case({"contains": ["hello"]})], [bad])

    def test_comparison_and_coverage_change(self):
        old = evaluate([case({"contains": ["a"]}, i) for i in ("a", "b", "c")],
                       [trace("a", id="a"), trace("b", id="b"), trace("a", id="c")])
        new = evaluate([case({"contains": ["a"]}, i) for i in ("a", "b", "d")],
                       [trace("b", id="a"), trace("a", id="b"), trace("a", id="d")])
        r = compare_reports(old, new)
        self.assertEqual(r["regressions"], ["a"])
        self.assertEqual(r["improvements"], ["b"])
        self.assertEqual(r["removed_cases"], ["c"])
        self.assertEqual(r["added_cases"], ["d"])

    def test_invalid_report(self):
        with self.assertRaises(ValueError):
            compare_reports({}, {})


class CliTests(unittest.TestCase):
    def test_success_failure_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "cases.json").write_text(json.dumps([case({"contains": ["hello"]})]))
            (p / "traces.json").write_text(json.dumps([trace()]))
            args = ["run", str(p / "cases.json"), str(p / "traces.json"), "--output", str(p / "report.json")]
            self.assertEqual(main(args), 0)
            self.assertEqual(json.loads((p / "report.json").read_text())["passed"], 1)
            (p / "traces.json").write_text("[]")
            self.assertEqual(main(args), 1)
            (p / "traces.json").write_text("{")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args), 2)

    def test_compare_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            cases = [case({"contains": ["hello"]})]
            for name, text in (("old", "hello"), ("new", "goodbye")):
                (p / name).write_text(json.dumps(evaluate(cases, [trace(text)])))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["compare", str(p / "old"), str(p / "new")]), 1)


if __name__ == "__main__":
    unittest.main()
