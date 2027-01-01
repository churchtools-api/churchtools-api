"""Keeps the generated API compatible across ChurchTools versions.

The specs of earlier ChurchTools versions are stored in `codegen/spec/history`.
The oldest one is the baseline: the generated client is meant to work against
every version from the baseline up to the current spec. `apply` adjusts the IR
of the current spec accordingly:

* A response field is required only if every stored version requires it, and it
  may be null if any stored version allows that, so the answer of a server that
  does not know the field yet still decodes.
* A field, query parameter or model that a later version dropped stays, optional
  and deprecated, so code written for older servers keeps working.
* An operation that answered with another model in a stored version keeps decoding
  that answer: what the earlier model lacks or leaves open is optional in the current one.
* Operations, parameters and fields that are newer than the baseline say since
  when they exist; a `404` for such an operation on an older server becomes
  `NotSupported`.

Raising the baseline (a new major version of the client) means deleting the
oldest files from `codegen/spec/history`.
"""

from __future__ import annotations

import json
import lzma
import re
from dataclasses import dataclass
from pathlib import Path

from spec import ANY, Field_, Model, Op, Param, Schemas, T, collect_ops, opt

HISTORY = Path(__file__).resolve().parent / "spec" / "history"

# operationId -> reason, for operations of an earlier version that are gone for good.
# Without an entry the generator stops, so that dropping an operation is a decision.
REMOVED_OPS: dict[str, str] = {}
# Model name of an earlier client version -> its name now, when the spec renamed or merged
# a schema. The old name stays as a deprecated alias (Python and Rust).
MODEL_ALIASES: dict[str, str] = {
    # 0.6.0: oneOf variants are named after their discriminator value instead of their position.
    "AddressSearchResultDomainObjectVariant3": "AddressSearchResultDomainObjectCampusOrChurch",
    "GetGroupsGroupIdMemberfieldsDataItemVariant1": "GetGroupsGroupIdMemberfieldsDataItemPerson",
    "GetGroupsGroupIdMemberfieldsDataItemVariant2": "GetGroupsGroupIdMemberfieldsDataItemGroup",
    "MembershipAutomationRuleWhenAbsentVariant2": "MembershipAutomationRuleWhenAbsentCreate",
    "MembershipAutomationStatusPolicyByRoleValueVariant1Variant2": "MembershipAutomationStatusPolicyByRoleValueVariant1Update",
    "MembershipAutomationStatusPolicyByRoleValueVariant1Variant3": "MembershipAutomationStatusPolicyByRoleValueVariant1Remove",
    "PermissionPersonWithOriginsOriginsItemVariant1": "PermissionPersonWithOriginsOriginsItemLoggedIn",
    "PermissionPersonWithOriginsOriginsItemVariant2": "PermissionPersonWithOriginsOriginsItemSuperAdmin",
    "PermissionPersonWithOriginsOriginsItemVariant3": "PermissionPersonWithOriginsOriginsItemPublicUser",
    "PermissionPersonWithOriginsOriginsItemVariant4": "PermissionPersonWithOriginsOriginsItemPerson",
    "PermissionPersonWithOriginsOriginsItemVariant5": "PermissionPersonWithOriginsOriginsItemStatus",
    "PermissionPersonWithOriginsOriginsItemVariant6": "PermissionPersonWithOriginsOriginsItemGroupRole",
    "PermissionPersonWithOriginsOriginsItemVariant7": "PermissionPersonWithOriginsOriginsItemGroupTypeRole",
    "PostSongsSongIdArrangementsArrangementIdFilesCcliBodyVariant1": "PostSongsSongIdArrangementsArrangementIdFilesCcliBodyLyrics",
    "PostSongsSongIdArrangementsArrangementIdFilesCcliBodyVariant2": "PostSongsSongIdArrangementsArrangementIdFilesCcliBodyChordSheet",
    "PostSongsSongIdArrangementsArrangementIdFilesCcliBodyVariant3": "PostSongsSongIdArrangementsArrangementIdFilesCcliBodyChordPro",
}


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", version))


@dataclass
class Version:
    name: str
    schemas: Schemas
    ops: dict[str, Op]


def read_version(name: str, spec: dict) -> Version:
    schemas = Schemas(spec["components"]["schemas"])
    return Version(name, schemas, {op.op_id: op for op in collect_ops(spec, schemas)})


def load_history(current: str, directory: Path = HISTORY) -> list[Version]:
    """The stored versions older than `current`, oldest first."""
    files = {p.name.removesuffix(".json.xz"): p for p in directory.glob("*.json.xz")}
    older = sorted((v for v in files if version_key(v) < version_key(current)), key=version_key)
    return [read_version(v, json.loads(lzma.decompress(files[v].read_bytes()))) for v in older]


# Filled by `apply`: models carried over from an earlier version that only occurred in request
# bodies there. Rust keeps `Option<Option<T>>` for their nullable fields (rust_out.BODY_ONLY).
CARRIED_BODY_ONLY: set[str] = set()


def response_models(schemas: Schemas, ops: list[Op], bodies: bool = False) -> set[str]:
    """Models that can occur in a response (with `bodies`: in a request body)."""
    seen: set[str] = set()

    def walk(t: T | None) -> None:
        if t is None:
            return
        if t.kind == "model" and t.name not in seen:
            seen.add(t.name)
            for f in schemas.models[t.name].fields:
                walk(f.type)
        for inner in t.inner:
            walk(inner)

    for op in ops:
        walk(op.body if bodies else op.result_type)
    return seen


def portable(t: T, schemas: Schemas) -> T:
    """`t` of an earlier version with models the current version lacks replaced by `any`."""
    if t.kind == "model":
        return t if t.name in schemas.models else ANY
    inner = tuple(portable(i, schemas) for i in t.inner)
    if t.kind in ("opt", "union") and any(i.kind == "any" for i in inner):
        return ANY
    return T(t.kind, inner, t.name, t.values)


def note(doc: str, text: str) -> str:
    return f"{doc}\n{text}" if doc else text


def relax(new: T | None, old: T | None, schemas: Schemas, older: Schemas, version: int, done: set) -> None:
    """Makes the answer `old` of an earlier version decode as `new`, where the two are different models.

    Models of the same name are compared by name in `apply`; this covers an operation whose answer
    became another model, which then has to accept what the earlier model had.
    """
    if new is None or old is None:
        return
    while new.kind == "opt":
        new = new.inner[0]
    while old.kind == "opt":
        old = old.inner[0]
    if new.kind != old.kind:
        return
    if new.kind in ("list", "map"):
        relax(new.inner[-1], old.inner[-1], schemas, older, version, done)
    if new.kind != "model" or (version, new.name, old.name) in done:
        return
    done.add((version, new.name, old.name))
    before = {f.json_name: f for f in older.models[old.name].fields}
    for f in schemas.models[new.name].fields:
        e = before.get(f.json_name)
        if new.name != old.name:
            f.required = f.required and e is not None and e.required
            if e is not None and e.type.kind == "opt":
                f.type = opt(f.type)
        if e is not None:
            relax(f.type, e.type, schemas, older, version, done)


def apply(schemas: Schemas, ops: list[Op], current: str, history: list[Version]) -> list[str]:
    """Adjusts models and operations of the current version in place.

    Returns the problems that need a decision (operations that disappeared).
    """
    if not history:
        return []
    # Models that no version since uses any more stay available, as the latest version that had them described them.
    following = [*(v.name for v in history[1:]), current]
    for older, removed in reversed(list(zip(history, following, strict=True))):
        older_ops = list(older.ops.values())
        body_only = response_models(older.schemas, older_ops, bodies=True) - response_models(older.schemas, older_ops)
        for name, model in older.schemas.models.items():
            if name not in schemas.models and name not in MODEL_ALIASES:
                schemas.models[name] = Model(name, note(model.doc, f"Removed in ChurchTools {removed}."), model.fields)
                if name in body_only:
                    CARRIED_BODY_ONLY.add(name)
    for model in schemas.models.values():
        for f in model.fields:
            f.type = portable(f.type, schemas)
    in_responses = response_models(schemas, ops)
    for name, model in schemas.models.items():
        # The versions that have the model, oldest first, with the current one last.
        versions = [(v.name, {f.json_name: f for f in v.schemas.models[name].fields})
                    for v in history if name in v.schemas.models]
        if not versions:
            continue
        versions.append((current, {f.json_name: f for f in model.fields}))
        first_version = versions[0][0]
        for f in model.fields:
            since = next(v for v, fields in versions if f.json_name in fields)
            if since != first_version:
                f.since = since
                f.doc = note(f.doc, f"Since ChurchTools {since}.")
            if name in in_responses:
                earlier = [fields.get(f.json_name) for _, fields in versions[:-1]]
                f.required = f.required and all(e is not None and e.required for e in earlier)
                if any(e is not None and e.type.kind == "opt" for e in earlier):
                    f.type = opt(f.type)
        dropped: dict[str, tuple[Field_, str]] = {}
        for (_, fields), (later, later_fields) in zip(versions, versions[1:], strict=False):
            for json_name, f in fields.items():
                if json_name not in later_fields and json_name not in versions[-1][1]:
                    dropped[json_name] = (f, later)
        for json_name, (f, removed) in dropped.items():
            model.fields.append(
                Field_(
                    json_name=json_name,
                    type=portable(f.type, schemas),
                    required=False,
                    doc=note(f.doc, f"Removed in ChurchTools {removed}; only older servers send or read it."),
                    deprecated=True,
                    example=f.example,
                    removed=removed,
                )
            )

    done: set[tuple[int, str, str]] = set()
    for op in ops:
        for i, v in enumerate(history):
            if op.op_id in v.ops:
                relax(op.result_type, v.ops[op.op_id].result_type, schemas, v.schemas, i, done)

    current_ids = {op.op_id for op in ops}
    problems = []
    for op_id in sorted({i for v in history for i in v.ops} - current_ids - set(REMOVED_OPS)):
        last = [v for v in history if op_id in v.ops][-1]
        old = last.ops[op_id]
        problems.append(f"{old.method.upper()} {old.path} ({op_id}) existed up to ChurchTools {last.name} and is gone")
    baseline = history[0].name
    for op in ops:
        versions_with_op = [v for v in history if op.op_id in v.ops]
        first_version = versions_with_op[0].name if versions_with_op else current
        if first_version != baseline:
            op.since = first_version
            op.missing_in = [v.name for v in history if version_key(v.name) < version_key(first_version)][-1]
            op.doc = note(op.doc if op.doc != op.summary else "", f"Since ChurchTools {first_version}.")
        known = {(p.location, p.name) for p in op.params}
        params = [({(p.location, p.name): p for p in v.ops[op.op_id].params}, v.name) for v in versions_with_op]
        params.append(({(p.location, p.name): p for p in op.params}, current))
        for p in op.params:
            since = next(v for ps, v in params if (p.location, p.name) in ps)
            if since != first_version:
                p.since = since
                p.doc = note(p.doc, f"Since ChurchTools {since}.")
        # Like dropped fields: the newest version that still has the parameter decides its type, doc and removal.
        dropped_params: dict[tuple[str, str], tuple[Param, str]] = {}
        for (ps, _), (later_ps, later) in zip(params, params[1:], strict=False):
            for key, p in ps.items():
                if key not in known and key not in later_ps and p.location == "query":
                    dropped_params[key] = (p, later)
        for p, removed in dropped_params.values():
            op.params.append(
                Param(
                    name=p.name,
                    location="query",
                    type=portable(p.type, schemas),
                    required=False,
                    doc=note(p.doc, f"Removed in ChurchTools {removed}; only older servers read it."),
                    example=p.example,
                    deprecated=True,
                )
            )
    return problems
