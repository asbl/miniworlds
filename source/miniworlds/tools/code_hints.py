"""Beginner-friendly hints for pupil code, from source only (nothing runs).

``check(files)`` finds the mistakes beginners make most often and that Python
only reports late or cryptically:

* a name that is defined nowhere (typo, or ``move(2)`` instead of ``self.move(2)``),
* ``self.mov(2)``: a member that does not exist but is close to one that does,
* a method without ``self`` (``def act():``),
* a program that never calls ``world.run()``.

The checks are deliberately conservative: a hint is only given when it is
very likely right, never for names that might come from code we cannot see.
"""
from __future__ import annotations

import ast
import builtins
import difflib
import re
from typing import Any, Optional

from miniworlds.tools import class_model
from miniworlds.tools.api_index import build_index

CUTOFF_NAME = 0.75
CUTOFF_MEMBER = 0.72
OBJECT_MEMBERS = set(dir(object))


def _column(line: str, byte_offset: int) -> int:
    """UTF-16 column (what editors like CodeMirror use) of an ``ast`` UTF-8 byte offset."""
    prefix = line.encode("utf-8")[:byte_offset].decode("utf-8", errors="ignore")
    return len(prefix.encode("utf-16-le")) // 2


def _hint(path, node, message, severity="warning", code="", replacement=None, lines=None):
    col = node.col_offset
    end = getattr(node, "end_col_offset", None) or node.col_offset + 1
    if lines is not None and node.lineno <= len(lines):
        text = lines[node.lineno - 1]
        col, end = _column(text, col), _column(text, end)
    return {
        "file": path,
        "line": node.lineno,
        "col": col,
        "end_col": end,
        "severity": severity,
        "code": code,
        "message": message,
        "replacement": replacement,
    }


def _bound_names(tree: ast.AST, out: set[str]) -> bool:
    """Collect every name bound anywhere; return True if a star import hides names."""
    star = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            out.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(node.name)
            if not isinstance(node, ast.ClassDef):
                a = node.args
                for arg in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg]:
                    if arg is not None:
                        out.add(arg.arg)
        elif isinstance(node, ast.Lambda):
            a = node.args
            for arg in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg]:
                if arg is not None:
                    out.add(arg.arg)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                out.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "*":
                    star = True
                else:
                    out.add(alias.asname or alias.name)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            out.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            out.update(node.names)
        elif isinstance(node, ast.MatchAs) and node.name:
            out.add(node.name)
        elif isinstance(node, ast.MatchStar) and node.name:
            out.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            out.add(node.rest)
    return star


def _members_of(
    name: str, user: dict[str, dict], api: dict[str, Any], files_attrs: dict[str, set[str]], seen=None
) -> Optional[set[str]]:
    """All member names of class ``name``; ``None`` if any base is unknown."""
    seen = seen or set()
    if name in seen:
        return None
    seen = seen | {name}
    if name in user:
        info = user[name]
        names = {m["name"] for m in info["methods"]} | {a["name"] for a in info["attributes"] if a["static"]}
        names |= files_attrs.get(name, set())
        for base in info["bases"] or ["object"]:
            if base == "object":
                continue
            inherited = _members_of(base, user, api, files_attrs, seen)
            if inherited is None:
                return None
            names |= inherited
        return names
    if name in api:
        entry = api[name]
        names = {m["name"] for m in entry["members"]} | set(entry.get("hidden", ()))
        if entry["base"]:
            inherited = _members_of(entry["base"], user, api, files_attrs, seen)
            if inherited is None:
                return None
            names |= inherited
        return names
    return None


def _self_attributes(node: ast.ClassDef) -> set[str]:
    """Names assigned to the class instance by its methods."""
    found: set[str] = set()
    for item in node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and not _registered_object(item):
            receiver = _first_parameter(item)
            if receiver:
                found.update(_receiver_attributes(item, receiver))
    return found


def _call_class(value: Optional[ast.expr]) -> Optional[str]:
    """Class a constructor call names: ``mw.Actor(...)`` -> ``Actor``, ``Rectangle.from_topleft(...)`` -> ``Rectangle``."""
    if not isinstance(value, ast.Call):
        return None
    node: ast.expr = value.func
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    for part in reversed(parts):
        if part[:1].isupper():
            return part
    return None


def _scoped_nodes(node: ast.AST, scopes: tuple = ()):
    """Yield nodes with their enclosing scopes, innermost first."""
    yield node, scopes
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
        # A class namespace is visible to decorators in its body, but is
        # not an enclosing lexical scope for the body of a method.
        enclosing = scopes[1:] if scopes and isinstance(scopes[0], ast.ClassDef) else scopes
        scopes = (node,) + enclosing
    for child in ast.iter_child_nodes(node):
        yield from _scoped_nodes(child, scopes)


def _object_classes(nodes) -> dict[tuple, Optional[str]]:
    """Map each unambiguous constructor assignment to its scope and name."""
    found: dict[tuple, Optional[str]] = {}
    for node, scopes in nodes:
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign):
            targets, value = [node.target], node.value
        elif isinstance(node, ast.AugAssign):
            targets, value = [node.target], None
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            targets, value = [node.target], None
        elif isinstance(node, ast.arg):
            found[(scopes[0], node.arg)] = None
            continue
        else:
            continue
        for assignment in targets:
            cls = _call_class(value) if isinstance(assignment, ast.Name) else None
            for target in _assignment_names([assignment]):
                key = (scopes[0] if scopes else None, target.id)
                found[key] = None if key in found else cls
    return found


def _assignment_names(targets):
    for target in targets:
        if isinstance(target, ast.Name):
            yield target
        elif isinstance(target, (ast.Tuple, ast.List)):
            yield from _assignment_names(target.elts)
        elif isinstance(target, ast.Starred):
            yield from _assignment_names([target.value])


def _object_binding(name, scopes, objects):
    return next(
        ((scope, name) for scope in (*scopes, None) if (scope, name) in objects),
        None,
    )


def _registered_object(function: ast.FunctionDef | ast.AsyncFunctionDef) -> Optional[str]:
    """The object of ``@obj.register``, ``@obj.register_message(...)`` or ``@obj.register_sensor(...)``."""
    for decorator in function.decorator_list:
        call = decorator.func if isinstance(decorator, ast.Call) else decorator
        if (
            isinstance(call, ast.Attribute)
            and call.attr in {"register", "register_message", "register_sensor"}
            and isinstance(call.value, ast.Name)
        ):
            return call.value.id
    return None


def _registered_handlers(tree: ast.AST, object_types: set[str]):
    """Collect registered handlers and attributes for each receiver binding."""
    nodes = list(_scoped_nodes(tree))
    objects = _object_classes(nodes)
    handlers = []
    attributes = {key: set() for key, cls in objects.items() if cls}
    for node, scopes in nodes:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            name = _registered_object(node)
            key = _object_binding(name, scopes, objects) if name else None
            cls = objects.get(key)
            if cls in object_types:
                handlers.append((node, cls, key))
                receiver = _first_parameter(node)
                if receiver:
                    attributes[key].update(_receiver_attributes(node, receiver))
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store) and isinstance(node.value, ast.Name):
            key = _object_binding(node.value.id, scopes, objects)
            if key in attributes:
                attributes[key].add(node.attr)
    return handlers, attributes, objects


def _first_parameter(function: ast.FunctionDef | ast.AsyncFunctionDef) -> Optional[str]:
    positional = function.args.posonlyargs + function.args.args
    return positional[0].arg if positional else None


def _receiver_attributes(function: ast.FunctionDef | ast.AsyncFunctionDef, receiver: str) -> set[str]:
    """Names assigned to the receiver in a method or handler."""
    return {
        item.attr
        for item in _walk_same_self(function, receiver)
        if isinstance(item, ast.Attribute)
        and isinstance(item.value, ast.Name)
        and item.value.id == receiver
        and isinstance(item.ctx, ast.Store)
    }


def _unknown_member_hints(path, function, members, lines, *, receiver="self", other_attributes=()):
    """Member hints for one method or registered handler."""
    if members is None:
        return []
    members = members | OBJECT_MEMBERS
    known = sorted(members)
    found = []
    for sub in _walk_same_self(function, receiver):
        if (
            isinstance(sub, ast.Attribute)
            and isinstance(sub.value, ast.Name)
            and sub.value.id == receiver
            and isinstance(sub.ctx, ast.Load)
            and sub.attr not in members
        ):
            access = f"{receiver}.{sub.attr}"
            close = difflib.get_close_matches(sub.attr, known, n=1, cutoff=CUTOFF_MEMBER)
            if close:
                replacement = f"{receiver}.{close[0]}"
                found.append(
                    _hint(path, sub, f"„{access}“ gibt es nicht. Meintest du „{replacement}“?", "warning", "unknown-member", replacement, lines=lines)
                )
            elif sub.attr in other_attributes:
                found.append(
                    _hint(path, sub, f"„{access}“ wurde nur für ein anderes Objekt gesetzt.", "warning", "unknown-member", lines=lines)
                )
    return found


def check(files: dict[str, str], index: Optional[dict] = None) -> list[dict[str, Any]]:
    """Return hints sorted by file and line (see module docstring)."""
    import miniworlds

    api = (index or build_index())["classes"]
    trees: dict[str, ast.Module] = {}
    for path in sorted(files):
        if path.endswith(".py") and isinstance(files[path], str):
            try:
                trees[path] = ast.parse(files[path], filename=path)
            except SyntaxError:
                continue  # the syntax error itself is reported elsewhere

    model = class_model.analyze({p: files[p] for p in trees})
    user = {c["name"]: c for c in model["classes"]}
    object_types = {
        name for name, info in (api | user).items() if info.get("kind") in {"actor", "world"}
    }
    hints: list[dict] = []

    bound: set[str] = set(dir(builtins)) | {
        "__name__", "__file__", "__doc__", "__class__", "__builtins__", "__spec__", "__loader__", "__package__",
    }
    star = False
    miniworlds_star = False
    for tree in trees.values():
        star |= _bound_names(tree, bound)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "miniworlds" and any(a.name == "*" for a in node.names):
                miniworlds_star = True
    if miniworlds_star:
        bound |= {n for n in dir(miniworlds) if not n.startswith("_")}
    star_unknown = star and not miniworlds_star

    # Extension packages (physics, robot, ...) add members to engine classes.
    extended = any(
        isinstance(node, (ast.Import, ast.ImportFrom))
        and any(
            name.startswith("miniworlds_")
            for name in (
                [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
            )
        )
        for tree in trees.values()
        for node in ast.walk(tree)
    )

    class_attrs: dict[str, set[str]] = {}
    for tree in trees.values():
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                class_attrs[node.name] = _self_attributes(node)

    for path, tree in trees.items():
        lines = re.split(r"\r\n|\r|\n", files[path])
        handlers, instance_attrs, objects = _registered_handlers(tree, object_types)
        registered_functions = {function for function, _, _ in handlers}
        attributes_by_class: dict[str, set[str]] = {}
        for key, attributes in instance_attrs.items():
            attributes_by_class.setdefault(objects[key], set()).update(attributes)

        handler_receivers = {}
        for function, cls, key in handlers:
            receiver = _first_parameter(function)
            if receiver is None:
                if function.args.vararg is None:
                    hints.append(
                        _hint(path, function, f"Die Funktion „{function.name}“ braucht einen ersten Parameter für das Objekt: def {function.name}(self, …).", "error", "missing-self-param", lines=lines)
                    )
                continue
            members = _members_of(cls, user, api, class_attrs)
            if members is None:
                continue
            members |= instance_attrs[key]
            if not star_unknown:
                for node in _walk_own_scope(function):
                    if isinstance(node, ast.Name):
                        handler_receivers[id(node)] = (receiver, members)
            if not extended:
                hints.extend(
                    _unknown_member_hints(
                        path, function, members, lines,
                        receiver=receiver, other_attributes=attributes_by_class[cls],
                    )
                )

        # --- names defined nowhere -------------------------------------
        if not star_unknown:
            enclosing = _enclosing_classes(tree)
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id not in bound:
                    receiver, members = handler_receivers.get(id(node), ("self", None))
                    if id(node) in enclosing and members is None:
                        members = _members_of(enclosing[id(node)], user, api, class_attrs)
                    if members and node.id in members:
                        replacement = f"{receiver}.{node.id}"
                        hints.append(
                            _hint(path, node, f"„{node.id}“ gehört zum Objekt: schreibe {replacement}.", "error", "missing-self", replacement, lines=lines)
                        )
                        continue
                    close = difflib.get_close_matches(node.id, sorted(bound), n=1, cutoff=CUTOFF_NAME)
                    text = f"Der Name „{node.id}“ ist nirgends definiert."
                    if close:
                        text += f" Meintest du „{close[0]}“?"
                    hints.append(_hint(path, node, text, "error", "undefined-name", close[0] if close else None, lines=lines))

        # --- method without self ----------------------------------------
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            for item in node.body:
                if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if item in registered_functions:
                    continue
                decorators = {d.id for d in item.decorator_list if isinstance(d, ast.Name)}
                if decorators & {"staticmethod", "classmethod"}:
                    continue
                first = (item.args.posonlyargs + item.args.args)[:1]
                if not first or first[0].arg not in ("self", "cls"):
                    hints.append(
                        _hint(path, item, f"Die Methode „{item.name}“ braucht „self“ als ersten Parameter: def {item.name}(self, …).", "error", "missing-self-param", lines=lines)
                    )

            # --- self.<typo> ---------------------------------------------
            members = None if extended else _members_of(node.name, user, api, class_attrs)
            if members is not None:
                members |= _descendant_members(node.name, user, class_attrs)
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item not in registered_functions:
                        hints.extend(_unknown_member_hints(path, item, members, lines))

        # --- program never starts the world --------------------------------
        if path == "main.py":
            calls_run = any(
                isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "run"
                for n in ast.walk(tree)
            )
            if not calls_run and tree.body:
                last = tree.body[-1]
                hints.append(
                    _hint(path, last, "Die Welt wird nie gestartet: am Ende fehlt z. B. welt.run().", "warning", "no-run", lines=lines)
                )

    return sorted(hints, key=lambda h: (h["file"], h["line"], h["col"]))


def _walk_same_self(function: ast.AST, receiver: str = "self"):
    """Walk a method body, skipping nested functions that bind the receiver name.

    ``@world.register`` handlers written inside a method take ``self`` too, but it
    is the registered object, not the class being checked.
    """
    stack = list(ast.iter_child_nodes(function))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            args = node.args
            parameters = args.posonlyargs + args.args + args.kwonlyargs + [args.vararg, args.kwarg]
            if any(arg is not None and arg.arg == receiver for arg in parameters):
                continue
        yield node
        stack.extend(ast.iter_child_nodes(node))


def _walk_own_scope(function: ast.AST):
    """Walk a function body without entering nested functions or lambdas."""
    stack = list(ast.iter_child_nodes(function))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        yield node
        stack.extend(ast.iter_child_nodes(node))


def _descendant_members(name: str, user: dict[str, dict], files_attrs: dict[str, set[str]]) -> set[str]:
    """Members that subclasses of ``name`` add.

    A base class may call hooks only its subclasses define (template method),
    so those names are legitimate on ``self`` there.
    """
    def lineage(cls_name: str, seen: frozenset = frozenset()) -> set[str]:
        if cls_name in seen or cls_name not in user:
            return set()
        out = {cls_name}
        for base in user[cls_name]["bases"]:
            out |= lineage(base, seen | {cls_name})
        return out

    names: set[str] = set()
    for other, info in user.items():
        if other != name and name in lineage(other):
            names |= {m["name"] for m in info["methods"]} | {a["name"] for a in info["attributes"] if a["static"]}
            names |= files_attrs.get(other, set())
    return names


def _enclosing_classes(tree: ast.Module) -> dict[int, str]:
    """Map ``id(name node)`` to the class it sits in (only inside methods, not nested registered handlers)."""
    mapping: dict[int, str] = {}
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef):
            continue
        for item in cls.body:
            if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            first = (item.args.posonlyargs + item.args.args)[:1]
            if not first or first[0].arg not in ("self", "cls"):
                continue
            for node in _walk_same_self(item):
                if isinstance(node, ast.Name):
                    mapping[id(node)] = cls.name
    return mapping
