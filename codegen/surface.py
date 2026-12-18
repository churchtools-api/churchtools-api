"""Guards the published API of the generated client against unintended breaks.

`codegen/spec/surface.json` describes what users can rely on: the name, arguments
and result of every operation and the type of every model field, for Python and
Rust. Each generator run compares the new surface with the stored one. Additions
are written to the file; anything that would break existing code stops the
generator, so that a break is a decision and not a side effect of a new spec:

* keep the old form (`spec.FIELD_FIXES`, `compat.MODEL_ALIASES`, `compat.REMOVED_OPS`), or
* accept it for a new major version with `generate.py --accept-surface` and list
  it under "Inkompatibel" in the changelog.

Method names are taken from the file, so a new neighbouring endpoint cannot
rename an existing method. Lists of allowed values and the members of a union are
not part of the surface: they may grow, and a member that disappears shows up as
a missing model.
"""

from __future__ import annotations

import json
from pathlib import Path

import compat
from python_out import py_type, python_params
from rust_out import rust_body_type, rust_fields, rust_param_type, rust_type
from spec import Op, Schemas, T

FILE = Path(__file__).resolve().parent / "spec" / "surface.json"


def load(path: Path = FILE) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def save(surface: dict, path: Path = FILE) -> None:
    path.write_text(json.dumps(surface, indent=1, ensure_ascii=False, sort_keys=True) + "\n")


def lock_names(ops: list[Op], stored: dict) -> None:
    """Gives every operation the stored surface knows the method name it was published with."""
    for op in ops:
        call = stored.get("operations", {}).get(op.op_id, {}).get("call")
        if call:
            *chain, name = call.split(".")
            op.chain, op.name = tuple(chain), name


def type_name(t: T) -> str:
    """The Python annotation of `t`, with unions reduced to the word."""
    if t.kind == "union":
        return "union"
    if t.kind in ("opt", "list", "map"):
        return f"{t.kind}[{type_name(t.inner[0])}]"
    return py_type(t)


def describe(schemas: Schemas, ops: list[Op]) -> dict:
    operations = {}
    for op in ops:
        args = {}
        for p in python_params(op):
            rust = f" / {rust_param_type(p.type)}" if p.kind == "query" else ""
            args[p.py] = f"{p.kind}, {'required' if p.required else 'optional'}: {type_name(p.type)}{rust}"
        has_result = op.result in ("data", "json") and op.result_type is not None
        operations[op.op_id] = {
            "call": ".".join([*op.chain, op.name]),
            "args": args,
            "body": rust_body_type(op.body) if op.body is not None else None,
            "returns": f"{type_name(op.result_type)} / {rust_type(op.result_type)}" if has_result else op.result,
            "paginated": op.paginated,
        }
    models = {}
    for name in schemas.models:
        fields = {}
        for rf in rust_fields(schemas, name):
            f = rf.field
            ann = type_name(f.type)
            if not (f.required or f.type.kind in ("opt", "any")):
                ann = f"opt[{ann}]"
            fields[f.json_name] = f"{ann} / {rf.ty}"
        models[name] = fields
    return {"operations": operations, "models": models}


def breaks(stored: dict, new: dict) -> list[str]:
    """What existing code could stumble over when going from `stored` to `new`."""
    out = []
    for op_id, old in stored.get("operations", {}).items():
        cur = new["operations"].get(op_id)
        if cur is None:
            if op_id not in compat.REMOVED_OPS:
                out.append(f"{old['call']}() ({op_id}) is gone")
            continue
        for key in ("call", "body", "returns", "paginated"):
            # A result where there was none before disturbs no caller.
            if old[key] != cur[key] and not (key == "returns" and old[key] == "none"):
                out.append(f"{old['call']}(): {key} was {old[key]!r}, is {cur[key]!r}")
        for arg, was in old["args"].items():
            now = cur["args"].get(arg)
            if now is None:
                out.append(f"{old['call']}(): argument {arg} is gone")
            elif now != was and now != was.replace(", required:", ", optional:"):
                out.append(f"{old['call']}(): argument {arg} was {was!r}, is {now!r}")
        for arg, now in cur["args"].items():
            if arg not in old["args"] and ", required:" in now:
                out.append(f"{old['call']}(): new required argument {arg}")
    for name, old_fields in stored.get("models", {}).items():
        fields = new["models"].get(name)
        if fields is None:
            if name not in compat.MODEL_ALIASES:
                out.append(f"model {name} is gone")
            continue
        for field, was in old_fields.items():
            if field not in fields:
                out.append(f"{name}.{field} is gone")
            elif fields[field] != was:
                out.append(f"{name}.{field} was {was!r}, is {fields[field]!r}")
        for field, now in fields.items():
            # Code that builds the model (request bodies) has to pass a new required field.
            if field not in old_fields and not now.startswith(("opt[", "_t.Any")):
                out.append(f"{name}.{field} is new and required")
    return out

