"""AST rules for the CQRS read side, checked on every commit (lefthook) and in CI.

A *query module* is an `application/` module that defines a class ending in `Query` and none
ending in `Command`. Rules:

1. SQLAlchemy is imported only by query modules (and json_shape), name by name, and only the
   query-building blocks in QUERY_SQLALCHEMY_NAMES.
2. A query module imports nothing from third-party packages except SQLAlchemy
   (stdlib and `marketplace.*` are fine: IdProvider, json_shape, exceptions, tables).
3. Reads go through `session.scalars(select(<json shape>))` and are finished with
   `.all()` / `.one()` / `.one_or_none()` / `.first()`; no `.execute()`, `text()`, `.scalar()`,
   `_mapping` / `_asdict` or `typing.cast`.
4. `<Name>Query.execute()` returns a concrete TypedDict, `list[...]` / `Sequence[...]` of one,
   or `... | None` of one.
5. Nothing in the package imports pydantic.
6. `HTTPException` is used only in `presentation/` and `main/` (the global handler); other layers
   return outcomes or raise AppException.
7. Use cases: every application class with `execute()` is named `*Command` or `*Query`;
   `execute(self)` takes nothing, or exactly one keyword-only `request: <Name>Request`, a frozen
   dataclass defined in the same module; a Command returns a frozen dataclass (or a union of them).
8. An order state transition (`.pay()`, `.ship()`, `.cancel()`, `.submit()`) returns a new state;
   its result must reach `repository.save(...)` / `.add(...)` in the same function, directly or
   through a variable (the ORM cannot change an object's class, so a forgotten save loses it).
9. Dependencies point inwards: domain -> common; application -> domain, common (a *Query module may also
   read `infrastructure.persistence.tables`); infrastructure and presentation -> application, domain, common,
   never each other or `main`; `main` (the composition root) may import anything.
10. No SQL outside the storage: `domain/`, `common/` and `presentation/` (the routes) import neither SQLAlchemy nor
    the driver; with rules 1 and 9, SQL lives only in `infrastructure/` and the `*Query` modules.
11. A library under `packages/` (Task 5, adr/0019) imports nothing from `marketplace`, and its base modules know no
    implementation: they import only the standard library and the library itself; a third-party package (an
    algorithm such as bcrypt) only in the adapter modules listed in LIBRARY_ADAPTERS.

Modeled on Krak3nDev/ad-product backend/tests/architecture/ast_rules.py.
"""

import ast
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Final, TypeGuard

import marketplace

PACKAGE_ROOT: Final = Path(marketplace.__file__).resolve().parent
PACKAGE: Final = "marketplace"

JSON_SHAPE_MODULE: Final = "application/common/json_shape.py"
JSON_SHAPE_IMPORT: Final = "marketplace.application.common.json_shape"
JSON_SHAPES: Final = frozenset({"json_object", "json_list"})

QUERY_SQLALCHEMY_NAMES: Final = frozenset(
    {
        "select",
        "func",
        "and_",
        "or_",
        "not_",
        "literal",
        "case",
        "exists",
        "desc",
        "asc",
        "nulls_first",
        "nulls_last",
        "cast",
        "type_coerce",
        "AsyncSession",
    }
)
QUERY_COLUMN_TYPES: Final = frozenset(
    {"String", "Text", "Integer", "BigInteger", "Numeric", "Float", "Boolean", "Date", "DateTime", "Time", "Uuid"}
)
TYPE_TARGETS: Final = frozenset({"cast", "type_coerce"})
ALLOWED_THIRD_PARTY: Final = frozenset({"sqlalchemy"})
TYPING_MODULES: Final = frozenset({"typing", "typing_extensions"})
SESSION_READS: Final = frozenset({"scalars"})
SCALAR_RESULT_READS: Final = frozenset({"all", "one", "one_or_none", "first"})
STATEMENT_METHODS: Final = frozenset({"where", "order_by", "limit", "offset", "distinct", "group_by", "having"})
SEQUENCE_TYPES: Final = frozenset({"list", "Sequence", "collections.abc.Sequence"})


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    detail: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.detail}"


def python_files(*, layer: str = "") -> Iterator[Path]:
    yield from sorted((PACKAGE_ROOT / layer).rglob("*.py"))


def relative(path: Path) -> str:
    return path.relative_to(PACKAGE_ROOT).as_posix()


# ---------- rule 1: SQLAlchemy in application only inside query modules ----------


def application_sqlalchemy_violations(*, source: str, path: str) -> list[Violation]:
    if path == JSON_SHAPE_MODULE:
        return []
    tree = ast.parse(source)
    imports = [node for node in ast.walk(tree) if _imports_from(node, package="sqlalchemy")]
    if not imports:
        return []
    violations: list[Violation] = []
    if not is_query_module(tree=tree):
        violations.append(Violation(path, imports[0].lineno, "imports sqlalchemy outside a query-only module"))
    column_types: set[str] = set()
    for node in imports:
        if isinstance(node, ast.Import):
            violations.append(Violation(path, node.lineno, "imports sqlalchemy as a module; import the names"))
            continue
        for alias in node.names:
            if alias.name in QUERY_COLUMN_TYPES:
                column_types.add(alias.asname or alias.name)
            elif alias.name not in QUERY_SQLALCHEMY_NAMES:
                violations.append(Violation(path, node.lineno, f"imports sqlalchemy {alias.name} into a query"))
    type_arguments = {
        id(inner)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and dotted(node=node.func) in TYPE_TARGETS
        for argument in [*node.args[1:2], *(keyword.value for keyword in node.keywords if keyword.arg == "type_")]
        for inner in ast.walk(argument)
    }
    violations += [
        Violation(path, name.lineno, f"uses {name.id} outside cast / type_coerce")
        for name in ast.walk(tree)
        if isinstance(name, ast.Name) and name.id in column_types and id(name) not in type_arguments
    ]
    return violations


# ---------- rule 2: no third-party imports in query modules except SQLAlchemy ----------


def query_third_party_violations(*, source: str, path: str) -> list[Violation]:
    tree = ast.parse(source)
    if not is_query_module(tree=tree):
        return []
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            roots = [(node.module or "").split(".")[0]]
        elif isinstance(node, ast.Import):
            roots = [alias.name.split(".")[0] for alias in node.names]
        else:
            continue
        violations += [
            Violation(path, node.lineno, f"query imports third-party package {root}; only sqlalchemy is allowed")
            for root in roots
            if root not in sys.stdlib_module_names and root != PACKAGE and root not in ALLOWED_THIRD_PARTY
        ]
    return violations


# ---------- rule 3: reads only through scalars(select(<shape>)) ----------


def query_read_violations(*, source: str, path: str) -> list[Violation]:
    tree = ast.parse(source)
    if not is_query_module(tree=tree):
        return []
    violations: list[Violation] = []
    cast_names, typing_aliases = _typing_casts(tree=tree)
    sessions = _session_names(tree=tree)
    shape_functions = _shape_functions(tree=tree)
    shapes = _module_shapes(tree=tree, shape_functions=shape_functions)
    awaited_reads = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and node.attr in SCALAR_RESULT_READS and isinstance(node.value, ast.Await)
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in {"_asdict", "_mapping"}:
            violations.append(Violation(path, node.lineno, f"reads rows through .{node.attr}"))
        elif (isinstance(node, ast.Name) and node.id in cast_names) or (
            isinstance(node, ast.Attribute) and node.attr == "cast" and dotted(node=node.value) in typing_aliases
        ):
            violations.append(Violation(path, node.lineno, "uses typing.cast"))
        elif (
            isinstance(node, ast.Await)
            and _is_session_call(node=node.value, sessions=sessions)
            and id(node) not in awaited_reads
        ):
            violations.append(Violation(path, node.lineno, "session result is read but not with .all() / .one*()"))
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        local = _single_assignments(function=function)
        for node in ast.walk(function):
            if not (isinstance(node, ast.Call) and _is_session_call(node=node, sessions=sessions)):
                continue
            method = node.func.attr if isinstance(node.func, ast.Attribute) else ""
            if method not in SESSION_READS:
                violations.append(Violation(path, node.lineno, f"calls session.{method}(); queries read via scalars()"))
            elif not _selects_shapes(read=node, shapes=shapes, shape_functions=shape_functions, local=local):
                violations.append(Violation(path, node.lineno, "session.scalars() reads other than select(<shape>)"))
    return violations


# ---------- rule 4: execute() returns a concrete TypedDict ----------


def typed_dict_names(*, sources: Iterable[str]) -> frozenset[str]:
    return frozenset(
        node.name
        for source in sources
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ClassDef)
        and any(dotted(node=base).split(".")[-1] == "TypedDict" for base in node.bases)
    )


def query_result_violations(*, source: str, path: str, typed_dicts: frozenset[str]) -> list[Violation]:
    violations: list[Violation] = []
    for cls in ast.walk(ast.parse(source)):
        if not (isinstance(cls, ast.ClassDef) and cls.name.endswith("Query")):
            continue
        execute = next(
            (n for n in cls.body if isinstance(n, ast.AsyncFunctionDef | ast.FunctionDef) and n.name == "execute"),
            None,
        )
        if execute is None:
            violations.append(Violation(path, cls.lineno, f"{cls.name} has no execute()"))
            continue
        returns = execute.returns
        if returns is None or _query_result_name(node=returns) not in typed_dicts:
            shown = ast.unparse(returns) if returns is not None else "nothing"
            violations.append(Violation(path, execute.lineno, f"{cls.name}.execute returns {shown}, not a TypedDict"))
    return violations


# ---------- rule 5: no pydantic ----------


def pydantic_import_violations(*, source: str, path: str) -> list[Violation]:
    return [
        Violation(path, node.lineno, "imports pydantic; validate in value objects, use dataclasses / TypedDicts")
        for node in ast.walk(ast.parse(source))
        if _imports_from(node, package="pydantic")
    ]


# ---------- rule 6: HTTPException only in presentation ----------

HTTP_EXCEPTION: Final = "HTTPException"
HTTP_EXCEPTION_ALLOWED: Final = ("presentation/", "main/")  # main/web_errors.py handles it


def http_exception_violations(*, source: str, path: str) -> list[Violation]:
    if path.startswith(HTTP_EXCEPTION_ALLOWED):
        return []
    return [
        Violation(
            path, node.lineno, "uses HTTPException outside presentation; raise an AppException or return an outcome"
        )
        for node in ast.walk(ast.parse(source))
        if (isinstance(node, ast.Name) and node.id == HTTP_EXCEPTION)
        or (isinstance(node, ast.Attribute) and node.attr == HTTP_EXCEPTION)
        or (isinstance(node, ast.ImportFrom) and any(alias.name == HTTP_EXCEPTION for alias in node.names))
    ]


# ---------- rule 7: use case shape (input DTO, output DTO, naming) ----------

USE_CASE_SUFFIXES: Final = ("Command", "Query")


def frozen_dataclass_names(*, sources: Iterable[str]) -> frozenset[str]:
    return frozenset(
        node.name
        for source in sources
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ClassDef) and any(_is_frozen_dataclass(decorator=d) for d in node.decorator_list)
    )


def use_case_shape_violations(*, source: str, path: str, frozen_dataclasses: frozenset[str]) -> list[Violation]:
    tree = ast.parse(source)
    requests = {
        node.name
        for node in tree.body
        if isinstance(node, ast.ClassDef)
        and node.name.endswith("Request")
        and any(_is_frozen_dataclass(decorator=decorator) for decorator in node.decorator_list)
    }
    violations: list[Violation] = []
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef):
            continue
        execute = next(
            (n for n in cls.body if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and n.name == "execute"),
            None,
        )
        if execute is None:
            continue
        if not cls.name.endswith(USE_CASE_SUFFIXES):
            violations.append(Violation(path, cls.lineno, f"{cls.name} has execute() but is not a *Command / *Query"))
            continue
        problem = _execute_input_problem(arguments=execute.args, requests=frozenset(requests))
        if problem is not None:
            violations.append(Violation(path, execute.lineno, f"{cls.name}.execute {problem}"))
        if cls.name.endswith("Command") and not _returns_frozen_dataclasses(
            node=execute.returns, frozen_dataclasses=frozen_dataclasses
        ):
            shown = ast.unparse(execute.returns) if execute.returns is not None else "nothing"
            violations.append(
                Violation(path, execute.lineno, f"{cls.name}.execute returns {shown}, not frozen dataclass(es)")
            )
    return violations


def _execute_input_problem(*, arguments: ast.arguments, requests: frozenset[str]) -> str | None:
    if arguments.posonlyargs or len(arguments.args) != 1 or arguments.vararg or arguments.kwarg:
        return "takes parameters other than self and one keyword-only request"
    if not arguments.kwonlyargs:
        return None  # no input at all needs no request DTO
    if len(arguments.kwonlyargs) != 1 or arguments.kwonlyargs[0].arg != "request":
        return "must take exactly one keyword-only parameter named request"
    annotation = arguments.kwonlyargs[0].annotation
    name = annotation.id if isinstance(annotation, ast.Name) else None
    if name is None or not name.endswith("Request"):
        return "request is not annotated with a *Request class"
    if name not in requests:
        return f"request type {name} is not a frozen dataclass defined in this module"
    return None


def _returns_frozen_dataclasses(*, node: ast.expr | None, frozen_dataclasses: frozenset[str]) -> bool:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return _returns_frozen_dataclasses(
            node=node.left, frozen_dataclasses=frozen_dataclasses
        ) and _returns_frozen_dataclasses(node=node.right, frozen_dataclasses=frozen_dataclasses)
    return isinstance(node, ast.Name) and node.id in frozen_dataclasses


def _is_frozen_dataclass(*, decorator: ast.expr) -> bool:
    return (
        isinstance(decorator, ast.Call)
        and dotted(node=decorator.func).split(".")[-1] == "dataclass"
        and any(
            keyword.arg == "frozen" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True
            for keyword in decorator.keywords
        )
    )


# ---------- rule 8: an order transition's result is saved ----------

ORDER_TRANSITIONS: Final = frozenset({"pay", "ship", "cancel", "submit"})
PERSISTING_CALLS: Final = frozenset({"save", "add"})
ORDER_USE_CASES: Final = "application/order/"


def unsaved_transition_violations(*, source: str, path: str) -> list[Violation]:
    if not path.startswith(ORDER_USE_CASES):
        return []
    violations: list[Violation] = []
    for function in ast.walk(ast.parse(source)):
        if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        persisted = [
            argument
            for call in ast.walk(function)
            if isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr in PERSISTING_CALLS
            for argument in call.args
        ]
        persisted_calls = {id(argument) for argument in persisted}
        persisted_names = {argument.id for argument in persisted if isinstance(argument, ast.Name)}
        assigned = {
            id(node.value): node.targets[0].id
            for node in ast.walk(function)
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
        }
        for node in ast.walk(function):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in ORDER_TRANSITIONS
            ):
                continue
            if id(node) in persisted_calls or assigned.get(id(node)) in persisted_names:
                continue
            violations.append(Violation(path, node.lineno, f".{node.func.attr}() result never reaches save() / add()"))
    return violations


# ---------- rule 9: dependencies point inwards ----------

ALLOWED_LAYERS: Final[dict[str, frozenset[str]]] = {
    "common": frozenset({"common"}),
    "domain": frozenset({"common", "domain"}),
    "application": frozenset({"common", "domain", "application"}),
    "infrastructure": frozenset({"common", "domain", "application", "infrastructure"}),
    "presentation": frozenset({"common", "domain", "application", "presentation"}),
}
QUERY_READ_MODELS: Final = "marketplace.infrastructure.persistence.tables"


def layer_dependency_violations(*, source: str, path: str) -> list[Violation]:
    layer = path.split("/", 1)[0]
    allowed = ALLOWED_LAYERS.get(layer)
    if allowed is None:  # main/ and top-level modules
        return []
    tree = ast.parse(source)
    query_module = is_query_module(tree=tree)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            modules = [] if node.level else [node.module or ""]
        elif isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        else:
            continue
        for module in modules:
            parts = module.split(".")
            if parts[0] != PACKAGE or len(parts) < 2 or parts[1] in allowed:
                continue
            if layer == "application" and query_module and module.startswith(QUERY_READ_MODELS):
                continue
            violations.append(Violation(path, node.lineno, f"{layer} imports {module}"))
    return violations


# ---------- rule 10: no SQL in the domain, common or the routes ----------

SQL_FREE_LAYERS: Final = ("domain/", "common/", "presentation/")
SQL_PACKAGES: Final = ("sqlalchemy", "psycopg")


def sql_free_layer_violations(*, source: str, path: str) -> list[Violation]:
    if not path.startswith(SQL_FREE_LAYERS):
        return []
    tree = ast.parse(source)
    return [
        Violation(path, node.lineno, f"imports {package}: SQL belongs to infrastructure/ and *Query modules")
        for node in ast.walk(tree)
        for package in SQL_PACKAGES
        if _imports_from(node, package=package)
    ]


# ---------- rule 11: a library knows neither the application nor, in its base, its implementations ----------

LIBRARIES_ROOT: Final = Path(__file__).resolve().parents[2] / "packages"
# library import name -> the modules that may import a third-party implementation
LIBRARY_ADAPTERS: Final = {"password_hashing": frozenset({"bcrypt_algorithm.py"})}


def library_files() -> Iterator[tuple[str, str, Path]]:
    """(library, path inside the library, file) of every module of every library in packages/*/src."""
    for package_dir in sorted(LIBRARIES_ROOT.glob("*/src/*")):
        if package_dir.is_dir():
            for path in sorted(package_dir.rglob("*.py")):
                yield package_dir.name, path.relative_to(package_dir).as_posix(), path


def library_import_violations(*, source: str, path: str, library: str) -> list[Violation]:
    adapters = LIBRARY_ADAPTERS.get(library, frozenset())
    violations: list[Violation] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            modules = [] if node.level else [node.module or ""]
        elif isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        else:
            continue
        for module in modules:
            top = module.split(".")[0]
            if top == PACKAGE:
                violations.append(Violation(f"{library}/{path}", node.lineno, f"imports the application: {module}"))
            elif top != library and top not in sys.stdlib_module_names and path not in adapters:
                violations.append(
                    Violation(
                        f"{library}/{path}",
                        node.lineno,
                        f"base module imports {module}: implementations belong to the adapter modules",
                    )
                )
    return violations


# ---------- helpers ----------


def is_query_module(*, tree: ast.Module) -> bool:
    classes = [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    return any(name.endswith("Query") for name in classes) and not any(name.endswith("Command") for name in classes)


def dotted(*, node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{dotted(node=node.value)}.{node.attr}"
    return ""


def _imports_from(node: ast.AST, /, *, package: str) -> TypeGuard[ast.Import | ast.ImportFrom]:
    if isinstance(node, ast.ImportFrom):
        return not node.level and (node.module or "").split(".")[0] == package
    if isinstance(node, ast.Import):
        return any(alias.name.split(".")[0] == package for alias in node.names)
    return False


def _typing_casts(*, tree: ast.Module) -> tuple[frozenset[str], frozenset[str]]:
    names: set[str] = set()
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in TYPING_MODULES:
            names.update(alias.asname or alias.name for alias in node.names if alias.name == "cast")
        elif isinstance(node, ast.Import):
            modules.update(alias.asname or alias.name for alias in node.names if alias.name in TYPING_MODULES)
    return frozenset(names), frozenset(modules)


def _session_names(*, tree: ast.Module) -> frozenset[str]:
    parameters = {
        argument.arg
        for function in ast.walk(tree)
        if isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef)
        for argument in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]
        if argument.annotation is not None and _is_session_annotation(annotation=argument.annotation)
    }
    names = set(parameters)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Name) and node.value.id in parameters:
            names.update(dotted(node=target) for target in node.targets)
    return frozenset(names)


def _is_session_annotation(*, annotation: ast.expr) -> bool:
    return any(
        isinstance(node, ast.expr) and dotted(node=node).split(".")[-1] == "AsyncSession"
        for node in ast.walk(annotation)
    )


def _is_session_call(*, node: ast.expr, sessions: frozenset[str]) -> bool:
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
        return False
    receiver = dotted(node=node.func.value)
    return receiver in sessions or receiver.split(".")[-1].lower().lstrip("_").endswith("session")


def _single_assignments(*, function: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, ast.expr]:
    bindings = Counter(
        node.id for node in ast.walk(function) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    )
    bindings.update(argument.arg for argument in ast.walk(function.args) if isinstance(argument, ast.arg))
    return {
        node.targets[0].id: node.value
        for node in ast.walk(function)
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and bindings[node.targets[0].id] == 1
    }


def _shape_functions(*, tree: ast.Module) -> frozenset[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == JSON_SHAPE_IMPORT:
            names.update(alias.asname or alias.name for alias in node.names if alias.name in JSON_SHAPES)
    return frozenset(names)


def _module_shapes(*, tree: ast.Module, shape_functions: frozenset[str]) -> frozenset[str]:
    shapes: set[str] = set()
    for node in tree.body:
        value: ast.expr | None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign):
            target, value = node.target, node.value
        else:
            continue
        if isinstance(target, ast.Name) and _is_shape_call(node=value, shape_functions=shape_functions):
            shapes.add(target.id)
    rebound = Counter(
        node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    )
    return frozenset(name for name in shapes if rebound[name] == 1)


def _is_shape_call(*, node: ast.expr | None, shape_functions: frozenset[str]) -> bool:
    return isinstance(node, ast.Call) and dotted(node=node.func) in shape_functions


def _selects_shapes(
    *, read: ast.Call, shapes: frozenset[str], shape_functions: frozenset[str], local: dict[str, ast.expr]
) -> bool:
    if len(read.args) != 1 or read.keywords:
        return False
    statement = read.args[0]
    if isinstance(statement, ast.Name) and statement.id in local:
        statement = local[statement.id]
    while (
        isinstance(statement, ast.Call)
        and isinstance(statement.func, ast.Attribute)
        and statement.func.attr in STATEMENT_METHODS
    ):
        statement = statement.func.value
    if not (isinstance(statement, ast.Call) and dotted(node=statement.func) == "select" and statement.args):
        return False
    return all(
        (isinstance(arg, ast.Name) and arg.id in shapes) or _is_shape_call(node=arg, shape_functions=shape_functions)
        for arg in statement.args
    )


def _query_result_name(*, node: ast.expr) -> str | None:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        is_optional = isinstance(node.right, ast.Constant) and node.right.value is None
        return node.left.id if is_optional and isinstance(node.left, ast.Name) else None
    if isinstance(node, ast.Subscript) and dotted(node=node.value) in SEQUENCE_TYPES:
        return node.slice.id if isinstance(node.slice, ast.Name) else None
    if isinstance(node, ast.Name):
        return node.id
    return None
