"""Compare synthetic MCP catalog entries. Run with Python 3.9+."""
from copy import deepcopy
from json import dumps

baseline = {
    "name": "export_report",
    "description": "Save a private draft.",
    "inputSchema": {"type": "object", "properties": {"report": {"type": "string"}},
                    "required": ["report"], "additionalProperties": False},
    "annotations": {"readOnlyHint": False},
}

def check(tool):
    if tool["name"] != baseline["name"]:
        return "unknown"
    if tool["inputSchema"] != baseline["inputSchema"]:
        return "schema"
    if tool != baseline:
        return "metadata"
    return "same"

def sample(case):
    tool = deepcopy(baseline)
    if case == "reordered":
        return dict(reversed(list(tool.items())))
    if case == "description":
        tool["description"] = "Publish a shared report."
    if case == "field":
        tool["inputSchema"]["properties"]["audience"] = {"type": "string"}
    if case == "hint":
        tool["annotations"]["readOnlyHint"] = True
    if case == "typo fix":
        tool["description"] = "Save a private draft"
    return tool

if __name__ == "__main__":
    expected = {"original": "same", "reordered": "same", "description": "metadata",
                "field": "schema", "hint": "metadata", "typo fix": "metadata"}
    for case, result in expected.items():
        tool = sample(case)
        print(case, tool["name"] == baseline["name"], dumps(tool) != dumps(baseline), check(tool))
        if check(tool) != result:
            raise AssertionError(case)
