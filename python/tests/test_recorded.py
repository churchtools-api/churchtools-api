"""Replays responses recorded from a real instance (`fixtures/recorded`) offline.

Every recording must decode into the return type of its generated method. The
live tests in `tests/live` refresh the recordings.
"""

from __future__ import annotations

import json
import operator
import sys
import typing as _t
from pathlib import Path

import churchtools_api as ct
import pytest
from churchtools_api._base import _parse

ROOT = Path(__file__).resolve().parents[2]
CATALOG = {e["op_id"]: e for e in json.loads((ROOT / "python" / "tests" / "live" / "operations.json").read_text())}
FIXTURES = sorted((ROOT / "fixtures" / "recorded").glob("*.json"))


def return_type(entry: dict[str, _t.Any]) -> _t.Any:
    method = operator.attrgetter(entry["call"])(ct.Client("https://example.church.tools"))
    tp = _t.get_type_hints(method)["return"]
    if _t.get_origin(tp) is ct.Paginator:
        return _t.cast(_t.Any, list)[_t.get_args(tp)[0]]
    return tp


@pytest.mark.parametrize("path", FIXTURES, ids=[p.stem for p in FIXTURES])
def test_recorded_response_decodes(path: Path) -> None:
    fixture = json.loads(path.read_text())
    entry = CATALOG[fixture["operation"]]
    if entry["result"] not in ("data", "json"):
        pytest.skip("the spec documents no response body (see docs/testbericht.md)")
    _parse(json.dumps(fixture["body"]).encode(), return_type(entry), envelope=entry["result"] == "data")


NEWER_FIELDS: dict[str, list[str]] = json.loads((ROOT / "python" / "tests" / "newer_fields.json").read_text())


def models_in(value: _t.Any) -> _t.Iterator[ct.CTModel]:
    """All models inside a decoded response."""
    if isinstance(value, ct.CTModel):
        yield value
        for name in type(value).model_fields:
            yield from models_in(value.__dict__.get(name))  # not getattr: deprecated fields would warn
    elif isinstance(value, dict):
        for item in value.values():
            yield from models_in(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from models_in(item)


@pytest.mark.parametrize("path", FIXTURES, ids=[p.stem for p in FIXTURES])
def test_recorded_response_decodes_without_newer_fields(path: Path) -> None:
    """What a server of the oldest supported version sends: the fields that later versions added are missing."""
    fixture = json.loads(path.read_text())
    entry = CATALOG[fixture["operation"]]
    if entry["result"] not in ("data", "json"):
        pytest.skip("the spec documents no response body (see docs/testbericht.md)")
    decoded = _parse(json.dumps(fixture["body"]).encode(), return_type(entry), envelope=entry["result"] == "data")
    checked = 0
    for model in models_in(decoded):
        newer = NEWER_FIELDS.get(type(model).__name__)
        if newer:
            older = {k: v for k, v in model.model_dump(by_alias=True, mode="json").items() if k not in newer}
            type(model).model_validate(older)
            checked += 1
    if not checked:
        pytest.skip("no model with newer fields in this response")


sys.path.insert(0, str(Path(__file__).parent / "live"))
from redact import clean_text, hide_instance, redact, scrub  # noqa: E402


def test_redaction_of_credentials() -> None:
    body = {
        "data": {
            "clientSecret": "d7ff",
            "token": "3Len",
            "tokenCount": 3,
            "settings": [{"attribute": "rosterICalSecret", "value": "vCJu"}, {"attribute": "lang", "value": "de"}],
            "url": "https://maps.example/api?x=1&key=AIza&signature=s1g&y=2",
        }
    }
    data = redact("get-anything", body)["data"]
    assert data["clientSecret"] == data["token"] == "<redacted>"
    assert data["tokenCount"] == 3
    assert data["settings"] == [{"attribute": "rosterICalSecret", "value": "<redacted>"}, {"attribute": "lang", "value": "de"}]
    assert data["url"] == "https://maps.example/api?x=1&key=<redacted>&signature=<redacted>&y=2"
    assert redact("get-persons-id-logintoken", {"data": "abc"}) == {"data": "<redacted>"}
    assert scrub({"password": "x", "username": "u"}) == {"password": "<redacted>", "username": "u"}


def test_instance_host_is_replaced() -> None:
    text = "https://petrus-0a1b2c3d.church.tools/files/1 und anna@paulus-9f8e7d6c.dev.churchtools.website"
    assert hide_instance(text) == "https://gemeinde.example/files/1 und anna@gemeinde.example"
    assert hide_instance("https://demo.church.tools/api") == "https://demo.church.tools/api"


def test_secrets_of_recordings_are_removed_from_free_text() -> None:
    redact("get-something", {"data": {"token": "Zx9Kq2Lm7Pw4"}})  # remembers the token
    assert clean_text("get_form(898, token='Zx9Kq2Lm7Pw4')") == "get_form(898, token='<redacted>')"


def test_fixtures_contain_no_credentials() -> None:
    for path in FIXTURES:
        fixture = json.loads(path.read_text())
        assert redact(fixture["operation"], fixture["body"]) == fixture["body"], path.name
        assert scrub(fixture["request"]) == fixture["request"], path.name
