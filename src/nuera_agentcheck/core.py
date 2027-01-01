"""Validate and evaluate recorded agent traces without network calls."""
import json
from collections.abc import Mapping

CHECKS = {"contains", "excludes", "tool_sequence", "max_tool_calls", "json_keys", "json_values", "tool_calls"}


def _strings(value, field):
    if not isinstance(value, list) or any(not isinstance(v, str) or not v for v in value):
        raise ValueError(f"{field} must be a list of nonempty strings")
    return value


def _index(rows, kind):
    if not isinstance(rows, list):
        raise ValueError(f"{kind} must be a list")
    result = {}
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError(f"{kind} entries must be objects")
        key = row.get("id")
        if not isinstance(key, str) or not key.strip():
            raise ValueError(f"{kind} entries require nonempty string id")
        if key in result:
            raise ValueError(f"duplicate {kind} id: {key}")
        result[key] = row
    return result


def _reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(text):
    """Reject ambiguous duplicate keys and nonstandard JSON constants."""
    return json.loads(text, parse_constant=_reject_constant,
                      object_pairs_hook=_unique_object)


def _canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _calls(value, field):
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list of call objects")
    for call in value:
        if (not isinstance(call, dict) or set(call) != {"name", "arguments"}
                or not isinstance(call["name"], str) or not call["name"].strip()
                or not isinstance(call["arguments"], dict)):
            raise ValueError(f"{field} requires name and arguments objects")
    _canonical(value)
    return value


def _validate_checks(checks):
    if not isinstance(checks, Mapping) or not checks:
        raise ValueError("checks must be a nonempty object")
    if set(checks) - CHECKS:
        raise ValueError(f"unknown checks: {sorted(set(checks) - CHECKS)}")
    for name, value in checks.items():
        if name == "max_tool_calls":
            if type(value) is not int or value < 0:
                raise ValueError("max_tool_calls must be a nonnegative integer")
        elif name == "tool_calls":
            _calls(value, name)
        elif name == "json_values":
            if not isinstance(value, dict) or not value:
                raise ValueError("json_values must be a nonempty object")
            _canonical(value)
        else:
            _strings(value, name)
            if name != "tool_sequence" and not value:
                raise ValueError(f"{name} must contain at least one string")


def _check(name, expected, text, tools, calls):
    if name == "contains":
        missing = [x for x in expected if x.casefold() not in text.casefold()]
        return not missing, f"missing phrases: {missing}" if missing else ""
    if name == "excludes":
        found = [x for x in expected if x.casefold() in text.casefold()]
        return not found, f"forbidden phrases: {found}" if found else ""
    if name == "tool_sequence":
        return tools == expected, f"expected {expected!r}, observed {tools!r}"
    if name == "max_tool_calls":
        return len(tools) <= expected, f"expected at most {expected}, observed {len(tools)}"
    if name == "tool_calls":
        if calls is None:
            return False, "structured tool calls were not recorded"
        return _canonical(calls) == _canonical(expected), "tool calls differ"
    try:
        parsed = load_json(text)
    except (ValueError, RecursionError):
        return False, "output is not valid JSON"
    if not isinstance(parsed, dict):
        return False, "JSON output is not an object"
    if name == "json_values":
        mismatched = [key for key, value in expected.items()
                      if key not in parsed or _canonical(parsed[key]) != _canonical(value)]
        return not mismatched, f"missing or unequal JSON values: {mismatched}" if mismatched else ""
    missing = [x for x in expected if x not in parsed]
    return not missing, f"missing JSON keys: {missing}" if missing else ""


def evaluate(cases, traces):
    """Return a deterministic report. Missing traces fail; unexpected IDs raise."""
    expected, actual = _index(cases, "case"), _index(traces, "trace")
    if not expected:
        raise ValueError("at least one case is required")
    unknown = sorted(actual.keys() - expected.keys())
    if unknown:
        raise ValueError(f"unexpected trace ids: {unknown}")
    results = []
    for key, case in sorted(expected.items()):
        checks = case.get("checks")
        _validate_checks(checks)
        trace = actual.get(key)
        if trace is None:
            results.append({"id": key, "passed": False, "failures": [{"check": "trace", "detail": "missing trace"}]})
            continue
        output = trace.get("output")
        if not isinstance(output, str):
            raise ValueError(f"trace {key}: output must be a string")
        tools = _strings(trace.get("tools", []), f"trace {key} tools")
        calls = None
        if "tool_calls" in trace:
            calls = _calls(trace["tool_calls"], f"trace {key} tool_calls")
            names = [call["name"] for call in calls]
            if "tools" in trace and names != tools:
                raise ValueError(f"trace {key}: tools and tool_calls disagree")
            tools = names
        failures = []
        for name, value in sorted(checks.items()):
            passed, detail = _check(name, value, output, tools, calls)
            if not passed:
                failures.append({"check": name, "detail": detail})
        results.append({"id": key, "passed": not failures, "failures": failures})
    passed = sum(r["passed"] for r in results)
    return {"schema_version": 1, "total": len(results), "passed": passed,
            "failed": len(results) - passed, "results": results}


def _report_index(report):
    if not isinstance(report, Mapping) or report.get("schema_version") != 1:
        raise ValueError("expected a schema_version 1 report")
    result = _index(report.get("results"), "result")
    if not result or any(type(r.get("passed")) is not bool for r in result.values()):
        raise ValueError("report must contain boolean pass statuses")
    return result


def compare_reports(baseline, current):
    """Identify new failures, improvements and changed case coverage."""
    old, new = _report_index(baseline), _report_index(current)
    shared = old.keys() & new.keys()
    return {
        "regressions": sorted(k for k in shared if old[k]["passed"] and not new[k]["passed"]),
        "improvements": sorted(k for k in shared if not old[k]["passed"] and new[k]["passed"]),
        "persistent_failures": sorted(k for k in shared if not old[k]["passed"] and not new[k]["passed"]),
        "added_cases": sorted(new.keys() - old.keys()),
        "removed_cases": sorted(old.keys() - new.keys()),
    }
