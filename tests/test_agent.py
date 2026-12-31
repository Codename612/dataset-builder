"""Unit tests: no API key or database needed."""
import json
from types import SimpleNamespace as NS

import pytest

from builder import agent


def call(name, **args):
    return NS(type="function_call", name=name, arguments=json.dumps(args), call_id=name)


@pytest.fixture
def edits(monkeypatch):
    """Stub the database and record every edit that runs."""
    ran = []
    monkeypatch.setattr(agent.editor, "columns", lambda d: [{"name": "price", "types": ["number"]}])
    monkeypatch.setattr(agent.importer, "preview", lambda *a: [{"text": "x" * 500}])
    monkeypatch.setattr(agent.editor, "drop_column", lambda d, c: ran.append(("drop", c)) or 3)
    monkeypatch.setattr(agent.editor, "filter_rows",
                        lambda d, c, o, v: ran.append(("filter", c, o, v)) or {"kept": 2, "deleted": 1})
    return ran


def fake_model(monkeypatch, *turns):
    script, seen = list(turns), []

    def create(**kwargs):
        seen.append(list(kwargs["input"]))
        return NS(output=script.pop(0), output_text="done", usage=None)

    monkeypatch.setattr(agent, "OpenAI", lambda: NS(responses=NS(create=create)))
    return seen


def test_plan_proposes_without_editing(monkeypatch, edits):
    fake_model(monkeypatch, [call("get_columns")], [call("drop_column", column="price")])
    result = agent.plan("d", "drop price")
    assert result["actions"] == [{"tool": "drop_column", "args": {"column": "price"}}]
    assert edits == []


def test_long_values_are_cut(monkeypatch, edits):
    seen = fake_model(monkeypatch, [call("preview_rows")], [])
    agent.plan("d", "show me")
    output = json.loads(seen[1][-1]["output"])
    assert len(output[0]["text"]) == agent.MAX_CHARS + 3


def test_stops_after_max_turns(monkeypatch, edits):
    seen = fake_model(monkeypatch, *[[call("get_columns")]] * agent.MAX_TURNS)
    assert agent.plan("d", "loop")["actions"] == []
    assert len(seen) == agent.MAX_TURNS


def test_plan_needs_imported_dataset(monkeypatch):
    monkeypatch.setattr(agent.editor, "columns", lambda d: [])
    with pytest.raises(ValueError):
        agent.plan("missing", "hi")


def test_apply_runs_actions_in_order(edits):
    agent.apply("d", [
        {"tool": "filter_rows", "args": {"column": "price", "op": "gt", "value": 10}},
        {"tool": "drop_column", "args": {"column": "price"}},
    ])
    assert edits == [("filter", "price", "gt", 10), ("drop", "price")]


@pytest.mark.parametrize("bad", [
    {"tool": "delete_everything", "args": {}},
    {"tool": "drop_column", "args": {}},
    {"tool": "drop_column", "args": {"column": 5}},
    {"tool": "filter_rows", "args": {"column": "price", "op": "; DROP TABLE", "value": 1}},
    {"tool": "filter_rows", "args": {"column": "price", "op": "eq", "value": [1]}},
])
def test_one_bad_action_blocks_all(edits, bad):
    good = {"tool": "drop_column", "args": {"column": "price"}}
    with pytest.raises(ValueError):
        agent.apply("d", [good, bad])
    assert edits == []