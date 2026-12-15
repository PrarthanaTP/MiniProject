
from app.analyzer.parser import _js_regex, _py_regex, parse_file


def get_symbol(source: str, filename: str, name: str) -> dict:
    from pathlib import Path

    extension = Path(filename).suffix.lower()
    language = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
    }[extension]

    result = parse_file(language, source, extension)
    return next(
        symbol for symbol in result["symbols"]
        if symbol["name"] == name
    )


def test_python_function_parameters():
    source = """
def calculate(price, quantity, tax=0, *args, **kwargs):
    return price
"""
    symbol = get_symbol(source, "sample.py", "calculate")

    assert symbol["params"] == ["price", "quantity", "tax", "args", "kwargs"]



def test_python_method_parameters():
    source = """
class Calculator:
    def add(self, a, b=1):
        return a + b
"""
    symbol = get_symbol(source, "sample.py", "add")

    assert symbol["params"] == ["self", "a", "b"]


def test_javascript_function_parameters():
    source = """
function calculate(price, quantity = 1) {
    return price * quantity;
}
"""
    symbol = get_symbol(source, "sample.js", "calculate")

    assert symbol["params"] == ["price", "quantity"]


def test_javascript_arrow_function_parameters():
    source = """
const multiply = (a, b) => a * b;
"""
    symbol = get_symbol(source, "sample.js", "multiply")

    assert symbol["params"] == ["a", "b"]


def test_javascript_method_parameters():
    source = """
class Calculator {
    add(x, y) {
        return x + y;
    }
}
"""
    symbol = get_symbol(source, "sample.js", "add")

    assert symbol["params"] == ["x", "y"]


def test_typescript_function_parameters():
    source = """
function greet(name: string, age: number = 18): string {
    return name;
}
"""
    symbol = get_symbol(source, "sample.ts", "greet")

    assert symbol["params"] == ["name", "age"]

def test_python_regex_fallback_parameters():
    source = "def greet(name, age=18):\n    pass"
    result = _py_regex(source)

    assert result["symbols"][0]["params"] == ["name", "age"]


def test_javascript_regex_fallback_parameters():
    source = "function greet(name, age) {\n return name;\n}"
    result = _js_regex(source)

    assert result["symbols"][0]["params"] == ["name", "age"]

