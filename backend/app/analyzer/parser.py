"""Extract symbols (functions/classes/methods) and imports from source files.

Uses Tree-sitter when it is installed; falls back to a regex parser otherwise (or if
Tree-sitter raises). Both return the same shape:

    {"symbols": [{"name","kind","start_line","end_line"}],
     "imports": [{"module": str, "names": [str], "level": int}]}
"""
import logging
import re

log = logging.getLogger(__name__)

# ----------------------------------------------------------------------------- Tree-sitter
_TS: dict | None = None


def _load_ts() -> dict:
    global _TS
    if _TS is not None:
        return _TS
    _TS = {}
    try:
        from tree_sitter import Language, Parser
    except Exception:
        return _TS
    loaders = {
        "python": ("tree_sitter_python", "language"),
        "javascript": ("tree_sitter_javascript", "language"),
        "typescript": ("tree_sitter_typescript", "language_typescript"),
        "tsx": ("tree_sitter_typescript", "language_tsx"),
    }
    for key, (module, fn) in loaders.items():
        try:
            mod = __import__(module)
            _TS[key] = Parser(Language(getattr(mod, fn)()))
        except Exception as exc:  # grammar missing or API mismatch
            log.info("tree-sitter grammar %s unavailable: %s", key, exc)
    return _TS


def _text(node) -> str:
    return node.text.decode("utf-8", "replace") if node is not None else ""


def _parameter_names(parameters) -> list[str]:
    """Extract parameter names from a Tree-sitter parameter node."""
    if parameters is None:
        return []

    names = []

    for parameter in parameters.named_children:
        kind = parameter.type
        candidate = None

        if kind in ("default_parameter", "assignment_pattern"):
            candidate = parameter.child_by_field_name("name")
            if candidate is None:
                candidate = parameter.child_by_field_name("left")

        elif kind in (
            "required_parameter",
            "optional_parameter",
            "typed_parameter",
            "typed_default_parameter",
        ):
            candidate = parameter.child_by_field_name("pattern")
            if candidate is None:
                candidate = parameter.child_by_field_name("name")

        elif kind in (
            "list_splat_pattern",
            "dictionary_splat_pattern",
            "rest_pattern",
        ):
            candidate = parameter.child_by_field_name("name")
            if candidate is None and parameter.named_children:
                candidate = parameter.named_children[0]

        else:
            candidate = parameter

        if candidate is None and parameter.named_children:
            candidate = parameter.named_children[0]

        name = _text(candidate).strip()

        if name:
            name = name.lstrip("*").strip()
            if name:
                names.append(name)

    return names




def _ts_python(tree) -> dict:
    symbols, imports = [], []
    stack = [(tree.root_node, False)]

    while stack:
        node, in_class = stack.pop()
        t = node.type

        # Preserve the class context while traversing intermediate nodes.
        child_in_class = in_class

        if t in ("function_definition", "class_definition"):
            name = _text(node.child_by_field_name("name"))

            if name:
                kind = "class" if t == "class_definition" else ("method" if in_class else "function")
                symbol = {
                    "name": name,
                    "kind": kind,
                    "start_line": node.start_point[0] + 1,
                    "end_line": node.end_point[0] + 1,
                }

                if t == "function_definition":
                    symbol["params"] = _parameter_names(
                        node.child_by_field_name("parameters")
                    )

                symbols.append(symbol)

            if t == "class_definition":
                child_in_class = True
            else:
                child_in_class = False

        elif t == "import_statement":
            for c in node.named_children:
                target = c.child_by_field_name("name") if c.type == "aliased_import" else c
                imports.append({"module": _text(target), "names": [], "level": 0})

        elif t == "import_from_statement":
            mod = _text(node.child_by_field_name("module_name"))
            level = len(mod) - len(mod.lstrip("."))
            names = []

            for c in node.children_by_field_name("name"):
                target = c.child_by_field_name("name") if c.type == "aliased_import" else c
                names.append(_text(target))

            imports.append({
                "module": mod.lstrip("."),
                "names": names,
                "level": level,
            })

        for child in reversed(node.children):
            stack.append((child, child_in_class))

    symbols.sort(key=lambda s: s["start_line"])
    return {"symbols": symbols, "imports": imports}

def _ts_js(tree) -> dict:
    symbols, imports = [], []
    stack = [(tree.root_node, False)]

    def add(name, kind, node, parameter_node=None):
        if name:
            symbol = {
                "name": name,
                "kind": kind,
                "start_line": node.start_point[0] + 1,
                "end_line": node.end_point[0] + 1,
            }

            if kind in ("function", "method"):
                source_node = parameter_node if parameter_node is not None else node
                symbol["params"] = _parameter_names(
                    source_node.child_by_field_name("parameters")
                )

        symbols.append(symbol)

    def spec(node):
        return _text(node).strip("'\"`") if node is not None else ""

    while stack:
        node, in_class = stack.pop()
        t = node.type
        child_in_class = in_class
        if t in ("function_declaration", "generator_function_declaration"):
            add(_text(node.child_by_field_name("name")), "function", node)
        elif t in ("class_declaration", "abstract_class_declaration"):
            add(_text(node.child_by_field_name("name")), "class", node)
            child_in_class = True
        elif t == "interface_declaration":
            add(_text(node.child_by_field_name("name")), "interface", node)
        elif t == "method_definition" and in_class:
            add(_text(node.child_by_field_name("name")), "method", node)
        elif t == "variable_declarator":
            value = node.child_by_field_name("value")
            if value is not None and value.type in (
                "arrow_function", "function_expression", "function"
            ):
                add(
                    _text(node.child_by_field_name("name")),
                    "function",
                    node,
                    value,
                )
        elif t == "import_statement" or t == "export_statement" and node.child_by_field_name("source") is not None:
            imports.append({"module": spec(node.child_by_field_name("source")), "names": [], "level": 0})
        elif t == "call_expression":
            fn = node.child_by_field_name("function")
            args = node.child_by_field_name("arguments")
            if fn is not None and args is not None and (_text(fn) == "require" or fn.type == "import"):
                first = next((c for c in args.named_children if c.type == "string"), None)
                if first is not None:
                    imports.append({"module": spec(first), "names": [], "level": 0})
        for child in reversed(node.children):
            stack.append((child, child_in_class))
    symbols.sort(key=lambda s: s["start_line"])
    return {"symbols": symbols, "imports": [i for i in imports if i["module"]]}


# ----------------------------------------------------------------------------- regex fallback
_PY_DEF = re.compile(r"^(\s*)(?:async\s+)?(def|class)\s+([A-Za-z_]\w*)")
_PY_IMPORT = re.compile(r"^\s*import\s+(.+)")
_PY_FROM = re.compile(r"^\s*from\s+(\.*)([\w.]*)\s+import\s+(.+)")


def _py_regex(src: str) -> dict:
    lines = src.splitlines()
    symbols, imports, class_indents = [], [], []
    for i, line in enumerate(lines):
        m = _PY_DEF.match(line)
        if m:
            indent = len(m.group(1).expandtabs(4))
            kw, name = m.group(2), m.group(3)
            end = i
            for j in range(i + 1, len(lines)):
                nxt = lines[j]
                if not nxt.strip():
                    continue
                cur = len(nxt) - len(nxt.lstrip())
                if cur <= indent and not nxt.lstrip().startswith((")", "]", "}", "#")):
                    break
                end = j
            while class_indents and class_indents[-1] >= indent:
                class_indents.pop()
            kind = "class" if kw == "class" else ("method" if class_indents else "function")
            symbol = {
                "name": name,
                "kind": kind,
                "start_line": i + 1,
                "end_line": end + 1,
            }

            if kw == "def":
                signature = line[m.end():]
                params = signature.split("(", 1)[1].split(")", 1)[0]
                symbol["params"] = [
                    re.sub(r"^\*+", "", part.split("=", 1)[0].split(":", 1)[0].strip())
                    for part in params.split(",")
                    if part.strip()
                ]

            symbols.append(symbol)
            if kw == "class":
                class_indents.append(indent)
            continue
        m = _PY_FROM.match(line)
        if m:
            names = [n.split(" as ")[0].strip() for n in m.group(3).strip("() \\").split(",")]
            imports.append({"module": m.group(2), "names": [n for n in names if n.isidentifier()],
                            "level": len(m.group(1))})
            continue
        m = _PY_IMPORT.match(line)
        if m:
            for part in m.group(1).split(","):
                mod = part.split(" as ")[0].strip()
                if mod:
                    imports.append({"module": mod, "names": [], "level": 0})
    return {"symbols": symbols, "imports": imports}


_JS_FROM = re.compile(r"""^\s*(?:import|export)\s[^'"]*?from\s*['"]([^'"]+)['"]""", re.MULTILINE)
_JS_BARE = re.compile(r"""^\s*import\s*['"]([^'"]+)['"]""", re.MULTILINE)
_JS_REQUIRE = re.compile(r"""require\(\s*['"]([^'"]+)['"]\s*\)""")
_JS_DYNAMIC = re.compile(r"""import\(\s*['"]([^'"]+)['"]\s*\)""")
_JS_FUNC = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\*?\s+([A-Za-z_$][\w$]*)")
_JS_CLASS = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)")
_JS_IFACE = re.compile(r"^\s*(?:export\s+)?interface\s+([A-Za-z_$][\w$]*)")
_JS_ARROW = re.compile(
    r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\s*)?"
    r"(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*(?::[^=]+)?=>"
)
_JS_METHOD = re.compile(r"^\s+(?:public\s+|private\s+|protected\s+)?(?:static\s+)?(?:async\s+)?([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*(?::[^{]+)?\{")
_JS_NOT_METHODS = {"if", "for", "while", "switch", "catch", "function", "return", "constructor_"}


def _block_end(lines: list[str], i: int) -> int:
    depth, opened = 0, False
    for j in range(i, min(len(lines), i + 2000)):
        for ch in lines[j]:
            if ch == "{":
                depth += 1
                opened = True
            elif ch == "}":
                depth -= 1
        if opened and depth <= 0:
            return j
        if not opened and j - i >= 2:
            return i
    return i


def _js_regex(src: str) -> dict:
    lines = src.splitlines()
    symbols, class_end = [], -1
    for i, line in enumerate(lines):
        for rx, kind in ((_JS_FUNC, "function"), (_JS_CLASS, "class"), (_JS_IFACE, "interface"), (_JS_ARROW, "function")):
            m = rx.match(line)
            if m:
                end = _block_end(lines, i)
                symbol = {
                    "name": m.group(1),
                    "kind": kind,
                    "start_line": i + 1,
                    "end_line": end + 1,
                }

                if kind in ("function", "method"):
                    signature = line[m.end():]
                    if "(" in signature and ")" in signature:
                        params = signature.split("(", 1)[1].split(")", 1)[0]
                        symbol["params"] = [
                            part.split("=", 1)[0].split(":", 1)[0].strip()
                            for part in params.split(",")
                            if part.strip()
                        ]

                symbols.append(symbol)
                if kind == "class":
                    class_end = end
                break
        else:
            if i <= class_end:
                m = _JS_METHOD.match(line)
                if m and m.group(1) not in _JS_NOT_METHODS:
                    symbols.append({"name": m.group(1), "kind": "method", "start_line": i + 1,
                                    "end_line": _block_end(lines, i) + 1})
    specs = []
    for rx in (_JS_FROM, _JS_BARE, _JS_REQUIRE, _JS_DYNAMIC):
        specs += rx.findall(src)
    seen, imports = set(), []
    for s in specs:
        if s not in seen:
            seen.add(s)
            imports.append({"module": s, "names": [], "level": 0})
    return {"symbols": symbols, "imports": imports}


# ----------------------------------------------------------------------------- public API
def parse_file(language: str, source: str, ext: str = "") -> dict:
    if language not in ("python", "javascript", "typescript"):
        return {"symbols": [], "imports": []}
    parsers = _load_ts()
    key = "tsx" if ext in (".tsx",) else language
    parser = parsers.get(key)
    if parser is not None:
        try:
            tree = parser.parse(source.encode("utf-8", "replace"))
            return _ts_python(tree) if language == "python" else _ts_js(tree)
        except Exception as exc:
            log.warning("tree-sitter failed (%s); using regex fallback", exc)
    return _py_regex(source) if language == "python" else _js_regex(source)
