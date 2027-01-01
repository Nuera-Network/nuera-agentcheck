# Nuera AgentCheck

A lightweight, offline regression checker for recorded AI-agent outputs and tool calls. Capture traces from your own application and compare them against explicit expectations. It does not execute tools or contact any model provider.

## Use cases
- Check whether an agent asks for confirmation instead of calling a booking tool.
- Verify that retrieval tools are called in the expected order.
- Check required and forbidden phrases, tool counts, exact arguments and JSON keys or values.
- Detect cases that passed in an earlier run but fail after a model or prompt change.

## Install and run (Python 3.11+)
No runtime dependencies, C++ compiler, GPU, or API key are needed.

```bash
git clone https://github.com/Nuera-Network/nuera-agentcheck.git
cd nuera-agentcheck
python -m pip install .
agentcheck run examples/cases.json examples/baseline.json --output baseline-report.json
agentcheck run examples/cases.json examples/regressed.json --output current-report.json
agentcheck compare baseline-report.json current-report.json
```

The second and third commands intentionally return exit code 1 for the example regressions. Code 0 means success; code 2 means invalid input or an I/O error. Compare returns 1 for regressions or removed cases, not persistent failures. To fail on any current failure, use run separately.

For development without installation, set PYTHONPATH to src and run python -m nuera_agentcheck.cli with the same arguments.

## Case and trace format
Cases are a JSON array of objects with unique string IDs and nonempty checks objects. Traces are a JSON array with matching IDs, output strings, and optional ordered tool-name lists or structured tool calls. Missing traces fail; extra and duplicate IDs are input errors.

```json
[{"id":"confirm-first","checks":{"contains":["confirm"],"tool_sequence":[],"max_tool_calls":0}}]
```

```json
[{"id":"confirm-first","output":"Please confirm the booking.","tools":[]}]
```

Check names:
- contains, excludes: case-insensitive substring checks, not semantic judgments.
- tool_sequence: exact ordered list of tool names.
- max_tool_calls: nonnegative integer.
- json_keys: required top-level keys in a JSON object.
- json_values: expected top-level key/value pairs, with exact nested JSON values.
- tool_calls: exact ordered list of objects with a name and arguments. Missing structured calls fail this check; if both trace representations are supplied, their names must agree.

Example structured trace:

```json
[{"id":"lookup","output":"{\"available\":true}","tool_calls":[{"name":"search","arguments":{"query":"hotel"}}]}]
```

Matching case:

```json
[{"id":"lookup","checks":{"json_values":{"available":true},"tool_calls":[{"name":"search","arguments":{"query":"hotel"}}]}}]
```

Python API:

```python
from nuera_agentcheck import evaluate, compare_reports
report = evaluate(
    [{"id": "greeting", "checks": {"contains": ["hello"]}}],
    [{"id": "greeting", "output": "Hello!"}],
)
assert report["passed"] == 1
```

## Tests
```bash
python -m unittest discover -s tests -v
```

## Limitations
This is an early prototype. It trusts the completeness of recorded traces. It cannot prove factual correctness, enforce security, or detect all unsafe actions. It evaluates recorded names and arguments, not tool results or unrecorded activity. It does not integrate directly with LangChain. Do not include API keys or private user records in committed traces.

## Contribution and status
Open an issue to discuss substantive changes, reproduce the problem, add focused tests, and document limitations. Disclose AI assistance when relevant and review all work yourself. This project was developed with ChatGPT assistance. It is an early development version with no established external adoption. It is not published to PyPI; package name availability there has not been checked. See [CONTRIBUTING](CONTRIBUTING.md), [SECURITY](SECURITY.md), and [CHANGELOG](CHANGELOG.md).
