"""Unit tests of the rules that keep the client compatible across ChurchTools versions
(`compat.py`) and of the guard for the published API (`surface.py`)."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import compat  # noqa: E402
import rust_out  # noqa: E402
import spec  # noqa: E402
import surface  # noqa: E402


def response(schema: dict) -> dict:
    return {"200": {"content": {"application/json": {"schema": {"type": "object", "properties": {"data": schema}}}}}}


def api(person: dict, extra_paths: dict | None = None, query: tuple[str, ...] = ()) -> dict:
    """A spec with `GET /persons/{id}` returning `Person`."""
    parameters = [{"in": "path", "name": "id", "schema": {"type": "integer"}}]
    parameters += [{"in": "query", "name": q, "schema": {"type": "string"}} for q in query]
    get = {"operationId": "get-persons-id", "parameters": parameters, "responses": response(person)}
    return {"components": {"schemas": {"Person": person}}, "paths": {"/persons/{id}": {"get": get}, **(extra_paths or {})}}


def obj(required: tuple[str, ...] = (), **properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(required)}


STR = {"type": "string"}
OLD = obj(("id", "name"), id={"type": "integer"}, name=STR, fax=STR)


def generate(old: dict, new: dict) -> tuple[spec.Schemas, dict[str, spec.Op], list[str]]:
    """The IR of `new` (as version 2.0) after applying the rules with `old` (1.0) as the only earlier version."""
    schemas = spec.Schemas(new["components"]["schemas"])
    ops = spec.collect_ops(new, schemas)
    problems = compat.apply(schemas, ops, "2.0", [compat.read_version("1.0", copy.deepcopy(old))])
    return schemas, {op.op_id: op for op in ops}, problems


def fields(schemas: spec.Schemas, model: str = "Person") -> dict[str, spec.Field_]:
    return {f.json_name: f for f in schemas.models[model].fields}


def test_a_newer_required_response_field_is_optional() -> None:
    new = obj(("id", "name", "guid"), id={"type": "integer"}, name=STR, fax=STR, guid=STR)
    person = fields(generate(api(OLD), api(new))[0])
    assert person["id"].required and person["name"].required
    assert not person["guid"].required and person["guid"].since == "2.0"
    assert person["guid"].doc == "Since ChurchTools 2.0."
    assert not person["name"].since


def test_a_field_that_was_optional_or_nullable_stays_so() -> None:
    new = obj(("id", "name", "fax"), id={"type": "integer"}, name=STR, fax=STR)
    old = obj(("id", "name"), id={"type": "integer"}, name={"type": ["string", "null"]}, fax=STR)
    person = fields(generate(api(old), api(new))[0])
    assert not person["fax"].required
    assert person["name"].type == spec.opt(spec.T("str"))


def test_a_dropped_field_stays_as_deprecated() -> None:
    new = obj(("id", "name"), id={"type": "integer"}, name=STR)
    fax = fields(generate(api(OLD), api(new))[0])["fax"]
    assert (fax.required, fax.deprecated, fax.removed) == (False, True, "2.0")
    assert fax.doc == "Removed in ChurchTools 2.0; only older servers send or read it."


def test_request_bodies_keep_what_the_newest_version_requires() -> None:
    body = lambda schema: {"post": {"operationId": "post-persons", "requestBody": {  # noqa: E731
        "required": True, "content": {"application/json": {"schema": schema}}}, "responses": {"204": {}}}}
    old = api(OLD, {"/persons": body(obj(("name",), name=STR))})
    new = api(OLD, {"/persons": body(obj(("name", "campusId"), name=STR, campusId={"type": "integer"}))})
    assert fields(generate(old, new)[0], "PostPersonsBody")["campusId"].required


def test_newer_operations_and_parameters_say_since_when() -> None:
    events = {"/events": {"get": {"operationId": "get-events", "responses": response({"type": "array", "items": STR})}}}
    _, ops, problems = generate(api(OLD, query=("old",)), api(OLD, events, query=("fresh",)))
    assert not problems
    assert (ops["get-events"].since, ops["get-persons-id"].since) == ("2.0", "")
    params = {p.name: p for p in ops["get-persons-id"].params}
    assert params["fresh"].since == "2.0" and not params["id"].since
    # A query parameter the newer version no longer documents can still be passed to older servers.
    assert params["old"].deprecated and not params["old"].required


def test_a_dropped_query_parameter_names_the_version_that_dropped_it() -> None:
    v1, v2, v3 = api(OLD, query=("old",)), api(OLD, query=("old",)), api(OLD)
    v2["paths"]["/persons/{id}"]["get"]["parameters"][1]["description"] = "Newest doc."
    schemas = spec.Schemas(v3["components"]["schemas"])
    ops = spec.collect_ops(v3, schemas)
    history = [compat.read_version("1.0", copy.deepcopy(v1)), compat.read_version("2.0", copy.deepcopy(v2))]
    assert not compat.apply(schemas, ops, "3.0", history)
    old = [p for p in ops[0].params if p.name == "old"]
    assert len(old) == 1 and old[0].deprecated
    assert old[0].doc == "Newest doc.\nRemoved in ChurchTools 3.0; only older servers read it."


def test_a_missing_operation_needs_a_decision() -> None:
    events = {"/events": {"get": {"operationId": "get-events", "responses": response({"type": "array", "items": STR})}}}
    assert generate(api(OLD, events), api(OLD))[2] == ["GET /events (get-events) existed up to ChurchTools 1.0 and is gone"]


def test_a_dropped_model_stays_available() -> None:
    address = obj(("city",), city=STR)
    old = api(obj(("id",), id={"type": "integer"}, address=address))
    old["components"]["schemas"]["Address"] = address
    schemas, _, _ = generate(old, api(obj(("id",), id={"type": "integer"})))
    assert schemas.models["Address"].doc == "Removed in ChurchTools 2.0."
    address_field = fields(schemas)["address"]
    assert address_field.deprecated and address_field.type == spec.T("model", name="Address")


def described(person: dict, **kwargs) -> dict:
    new = api(person, **kwargs)
    schemas = spec.Schemas(new["components"]["schemas"])
    rust_out._rust_fields.clear()  # the generator runs once per process and caches per model name
    rust_out._model_graph.clear()
    return surface.describe(schemas, spec.collect_ops(new, schemas))


def test_surface_accepts_additions_and_reports_breaks() -> None:
    published = described(OLD)
    more = obj(("id", "name"), id={"type": "integer"}, name=STR, fax=STR, guid=STR)
    assert surface.breaks(published, described(more, query=("include",))) == []
    changed = obj(("id",), id=STR, name=STR)
    assert sorted(surface.breaks(published, described(changed))) == [
        "Person.fax is gone",
        "Person.id was 'int / i64', is 'str / String'",
        "Person.name was 'str / String', is 'opt[str] / Option<String>'",
    ]
    assert surface.breaks(published, {"operations": {}, "models": published["models"]}) == [
        "persons.get() (get-persons-id) is gone"
    ]
    required = obj(("id", "name", "guid"), id={"type": "integer"}, name=STR, fax=STR, guid=STR)
    assert surface.breaks(published, described(required)) == ["Person.guid is new and required"]


def test_surface_keeps_published_method_names() -> None:
    new = api(OLD)
    schemas = spec.Schemas(new["components"]["schemas"])
    ops = spec.collect_ops(new, schemas)
    surface.lock_names(ops, {"operations": {"get-persons-id": {"call": "people.fetch"}}})
    assert (ops[0].chain, ops[0].name) == (("people",), "fetch")


def test_an_answer_that_became_another_model_still_decodes() -> None:
    models = {
        "Short": obj(("id", "name"), id={"type": "integer"}, name=STR),
        "Full": obj(("id", "name", "sortKey"), id={"type": "integer"}, name=STR, sortKey={"type": "integer"}),
    }

    def with_result(name: str) -> dict:
        doc = api(models[name])
        doc["components"]["schemas"] = dict(models)
        return doc

    full = fields(generate(with_result("Short"), with_result("Full"))[0], "Full")
    assert full["id"].required and full["name"].required and not full["sortKey"].required


def test_a_newer_operation_names_the_last_version_without_it() -> None:
    newer = {"/songs": {"get": {"operationId": "get-songs", "responses": response({"type": "array", "items": STR})}}}
    ops = generate(api(OLD), api(OLD, newer))[1]
    assert (ops["get-songs"].since, ops["get-songs"].missing_in) == ("2.0", "1.0")
    assert not ops["get-persons-id"].since
