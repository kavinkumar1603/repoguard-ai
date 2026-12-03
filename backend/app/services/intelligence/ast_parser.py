import re
from pathlib import Path
from typing import Any

import tree_sitter as ts
import tree_sitter_javascript as ts_js
import tree_sitter_python as ts_py
import tree_sitter_typescript as ts_ts

from app.services.intelligence.discovery import DiscoveredFile

MAX_FILE_BYTES = 1_000_000
HTTP_METHODS = frozenset({"get", "post", "put", "patch", "delete", "options", "head"})
_PRISMA_MODEL_RE = re.compile(r"^\s*model\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{", re.MULTILINE)

_PARSERS: dict[str, ts.Parser] = {
    ".py": ts.Parser(ts.Language(ts_py.language())),
    ".js": ts.Parser(ts.Language(ts_js.language())),
    ".mjs": ts.Parser(ts.Language(ts_js.language())),
    ".cjs": ts.Parser(ts.Language(ts_js.language())),
    ".jsx": ts.Parser(ts.Language(ts_js.language())),
    ".ts": ts.Parser(ts.Language(ts_ts.language_typescript())),
    ".tsx": ts.Parser(ts.Language(ts_ts.language_tsx())),
}


def _node_text(node: ts.Node | None, source: bytes) -> str:
    if node is None:
        return ""
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _strip_quotes(text: str) -> str:
    if len(text) >= 2 and text[0] in {"'", '"', "`"} and text[-1] == text[0]:
        return text[1:-1]
    return text


def _walk_nodes(root: ts.Node):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        for child in reversed(node.children):
            stack.append(child)


def _extract_python_file(
    root: ts.Node, source: bytes, rel_path: str, out: dict[str, Any]
) -> None:
    file_imports: list[str] = []

    for node in _walk_nodes(root):
        ntype = node.type

        if ntype == "import_statement":
            for child in node.children:
                if child.type in {"dotted_name", "aliased_import"}:
                    name_node = (
                        child.child_by_field_name("name")
                        if child.type == "aliased_import"
                        else child
                    )
                    mod = _node_text(name_node, source)
                    if mod:
                        file_imports.append(mod)

        elif ntype == "import_from_statement":
            mod_node = node.child_by_field_name("module_name")
            mod = _node_text(mod_node, source)
            if mod:
                file_imports.append(mod)

        elif ntype == "class_definition":
            name_node = node.child_by_field_name("name")
            cls_name = _node_text(name_node, source)
            bases: list[str] = []
            super_node = node.child_by_field_name("superclasses")
            if super_node:
                for arg in super_node.children:
                    if arg.is_named:
                        bases.append(_node_text(arg, source))

            if cls_name:
                out["classes"].append(
                    {
                        "name": cls_name,
                        "file": rel_path,
                        "line": node.start_point[0] + 1,
                        "bases": bases,
                    }
                )
                if any(
                    b.endswith(("Base", "DeclarativeBase", "Model", "BaseModel"))
                    for b in bases
                ):
                    kind = (
                        "Pydantic Schema"
                        if any(b.endswith("BaseModel") for b in bases)
                        else "ORM Model"
                    )
                    out["database_models"].append(
                        {
                            "name": cls_name,
                            "file": rel_path,
                            "line": node.start_point[0] + 1,
                            "kind": kind,
                        }
                    )

        elif ntype in {"function_definition", "async_function_definition"}:
            name_node = node.child_by_field_name("name")
            fn_name = _node_text(name_node, source)
            if fn_name:
                is_async = ntype == "async_function_definition" or _node_text(
                    node, source
                ).lstrip().startswith("async ")
                out["functions"].append(
                    {
                        "name": fn_name,
                        "file": rel_path,
                        "line": node.start_point[0] + 1,
                        "is_async": is_async,
                    }
                )

        elif ntype == "decorator":
            dec_text = _node_text(node, source)
            match = re.match(
                r"@([A-Za-z_][A-Za-z0-9_]*)\.(get|post|put|patch|delete|options|head|route)\(\s*(['\"][^'\"]*['\"])",
                dec_text,
            )
            if match:
                method = match.group(2).upper()
                route_path = _strip_quotes(match.group(3))
                if method == "ROUTE":
                    methods_match = re.search(r"methods\s*=\s*\[([^\]]+)\]", dec_text)
                    if methods_match:
                        for raw_m in methods_match.group(1).split(","):
                            clean_m = _strip_quotes(raw_m.strip()).upper()
                            if clean_m:
                                out["api_endpoints"].append(
                                    {
                                        "method": clean_m,
                                        "path": route_path,
                                        "file": rel_path,
                                        "line": node.start_point[0] + 1,
                                        "framework": "Python Web",
                                    }
                                )
                    else:
                        out["api_endpoints"].append(
                            {
                                "method": "GET",
                                "path": route_path,
                                "file": rel_path,
                                "line": node.start_point[0] + 1,
                                "framework": "Python Web",
                            }
                        )
                else:
                    out["api_endpoints"].append(
                        {
                            "method": method,
                            "path": route_path,
                            "file": rel_path,
                            "line": node.start_point[0] + 1,
                            "framework": "Python Web",
                        }
                    )

    if file_imports:
        out["imports"].append(
            {"file": rel_path, "imports": sorted(set(file_imports))}
        )


def _extract_js_ts_file(
    root: ts.Node, source: bytes, rel_path: str, out: dict[str, Any]
) -> None:
    file_imports: list[str] = []

    for node in _walk_nodes(root):
        ntype = node.type

        if ntype == "import_statement":
            src_node = node.child_by_field_name("source")
            mod = _strip_quotes(_node_text(src_node, source))
            if mod:
                file_imports.append(mod)

        elif ntype == "class_declaration":
            name_node = node.child_by_field_name("name")
            cls_name = _node_text(name_node, source)
            if cls_name:
                out["classes"].append(
                    {
                        "name": cls_name,
                        "file": rel_path,
                        "line": node.start_point[0] + 1,
                        "bases": [],
                    }
                )

        elif ntype in {"function_declaration", "function_expression", "method_definition"}:
            name_node = node.child_by_field_name("name")
            fn_name = _node_text(name_node, source)
            if fn_name:
                is_async = _node_text(node, source).lstrip().startswith("async ")
                out["functions"].append(
                    {
                        "name": fn_name,
                        "file": rel_path,
                        "line": node.start_point[0] + 1,
                        "is_async": is_async,
                    }
                )

        elif ntype == "variable_declarator":
            name_node = node.child_by_field_name("name")
            value_node = node.child_by_field_name("value")
            if (
                name_node is not None
                and value_node is not None
                and value_node.type in {"arrow_function", "function_expression", "function"}
            ):
                fn_name = _node_text(name_node, source)
                if fn_name:
                    is_async = _node_text(value_node, source).lstrip().startswith("async ")
                    out["functions"].append(
                        {
                            "name": fn_name,
                            "file": rel_path,
                            "line": node.start_point[0] + 1,
                            "is_async": is_async,
                        }
                    )

        elif ntype == "call_expression":
            fn_node = node.child_by_field_name("function")
            args_node = node.child_by_field_name("arguments")
            if fn_node is None or args_node is None:
                continue

            fn_text = _node_text(fn_node, source)
            named_args = [c for c in args_node.children if c.is_named]

            if fn_text == "require" and named_args:
                mod = _strip_quotes(_node_text(named_args[0], source))
                if mod:
                    file_imports.append(mod)

            elif fn_node.type == "member_expression":
                prop_node = fn_node.child_by_field_name("property")
                method_name = _node_text(prop_node, source).lower()
                if method_name in HTTP_METHODS and named_args:
                    first_arg = _node_text(named_args[0], source)
                    if first_arg.startswith(("'", '"', "`")):
                        route_path = _strip_quotes(first_arg)
                        if route_path.startswith("/"):
                            out["api_endpoints"].append(
                                {
                                    "method": method_name.upper(),
                                    "path": route_path,
                                    "file": rel_path,
                                    "line": node.start_point[0] + 1,
                                    "framework": "Node.js Web",
                                }
                            )

            if fn_text in {"mongoose.model", "sequelize.define"} and named_args:
                model_name = _strip_quotes(_node_text(named_args[0], source))
                if model_name:
                    out["database_models"].append(
                        {
                            "name": model_name,
                            "file": rel_path,
                            "line": node.start_point[0] + 1,
                            "kind": "Mongoose Model"
                            if "mongoose" in fn_text
                            else "Sequelize Model",
                        }
                    )

    if file_imports:
        out["imports"].append(
            {"file": rel_path, "imports": sorted(set(file_imports))}
        )


def parse_source_files(files: list[DiscoveredFile]) -> dict[str, Any]:
    """Parse supported source files using Tree-sitter and extract symbols, routes, models, and imports."""
    extracted: dict[str, Any] = {
        "classes": [],
        "functions": [],
        "imports": [],
        "api_endpoints": [],
        "database_models": [],
    }

    for item in files:
        if item.size_bytes > MAX_FILE_BYTES:
            continue

        if item.extension == ".prisma":
            try:
                text = item.absolute_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for match in _PRISMA_MODEL_RE.finditer(text):
                line_num = text[: match.start()].count("\n") + 1
                extracted["database_models"].append(
                    {
                        "name": match.group(1),
                        "file": item.relative_path,
                        "line": line_num,
                        "kind": "Prisma Model",
                    }
                )
            continue

        parser = _PARSERS.get(item.extension)
        if parser is None:
            continue

        try:
            source = item.absolute_path.read_bytes()
            tree = parser.parse(source)
        except OSError:
            continue

        if item.extension == ".py":
            _extract_python_file(tree.root_node, source, item.relative_path, extracted)
        else:
            _extract_js_ts_file(tree.root_node, source, item.relative_path, extracted)

    return extracted
