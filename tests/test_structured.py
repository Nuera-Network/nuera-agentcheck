import unittest

from nuera_agentcheck import evaluate
from nuera_agentcheck.core import load_json


class StructuredChecks(unittest.TestCase):
    def evaluate(self, checks, output="{}", **fields):
        return evaluate([{"id": "a", "checks": checks}],
                        [{"id": "a", "output": output, **fields}])

    def test_json_values_nested(self):
        self.assertEqual(self.evaluate({"json_values": {"a": {"b": [1, True]}}},
                                       '{"a":{"b":[1,true]},"extra":0}')["passed"], 1)

    def test_json_boolean_is_not_integer(self):
        self.assertEqual(self.evaluate({"json_values": {"a": True}}, '{"a":1}')["failed"], 1)

    def test_json_duplicate_and_nonstandard(self):
        for value in ('{"a":1,"a":2}', '{"a":NaN}'):
            self.assertEqual(self.evaluate({"json_keys": ["a"]}, value)["failed"], 1)
            with self.assertRaises(ValueError):
                load_json(value)

    def test_exact_calls_and_inferred_names(self):
        calls = [{"name": "search", "arguments": {"query": "hotel"}}]
        self.assertEqual(self.evaluate({"tool_calls": calls, "tool_sequence": ["search"],
                                        "max_tool_calls": 1}, tool_calls=calls)["passed"], 1)

    def test_argument_regression(self):
        calls = [{"name": "search", "arguments": {"query": "hotel"}}]
        changed = [{"name": "search", "arguments": {"query": "other"}}]
        self.assertEqual(self.evaluate({"tool_calls": calls}, tool_calls=changed)["failed"], 1)

    def test_missing_structured_data_fails_closed(self):
        self.assertEqual(self.evaluate({"tool_calls": []}, tools=[])["failed"], 1)
        self.assertEqual(self.evaluate({"tool_calls": []}, tool_calls=[])["passed"], 1)

    def test_conflicting_names_raise(self):
        with self.assertRaises(ValueError):
            self.evaluate({"max_tool_calls": 1}, tools=["wrong"],
                          tool_calls=[{"name": "search", "arguments": {}}])

    def test_invalid_calls_raise(self):
        for invalid in (None, [{"name": "x"}], [{"name": "x", "arguments": []}]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.evaluate({"tool_calls": []}, tool_calls=invalid)

    def test_invalid_json_values_check(self):
        for invalid in ([], {}, "a"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.evaluate({"json_values": invalid})
