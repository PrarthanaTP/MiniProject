"""A tiny multi-language project used as a fixture by the tests."""
import io
import zipfile

SAMPLE = {
    "app/__init__.py": "",
    "app/main.py": (
        "from fastapi import FastAPI\nfrom app.auth import login\nfrom app import db\n\napp = FastAPI()\n\n\n"
        "@app.get('/login')\ndef login_route():\n    return login('x')\n\n\n"
        "if __name__ == '__main__':\n    import uvicorn\n    uvicorn.run(app)\n"
    ),
    "app/auth.py": (
        "from app.db import get_connection\nfrom app.models import User\n\n\n"
        "def login(name):\n    \"\"\"Check the user's password.\"\"\"\n    conn = get_connection()\n    return User(name)\n"
    ),
    "app/db.py": "import sqlite3\n\n\ndef get_connection():\n    return sqlite3.connect('x.db')\n",
    "app/models.py": "class User:\n    def __init__(self, name):\n        self.name = name\n\n    def greet(self):\n        return self.name\n",
    "tests/test_auth.py": "from app.auth import login\n\n\ndef test_login():\n    assert login('a')\n",
    "web/src/index.js": "import { render } from './render.js';\nimport React from 'react';\nimport '@scope/pkg/sub';\nrender();\n",
    "web/src/render.js": "export function render() {\n  return 1;\n}\n\nexport const helper = (x) => {\n  return x;\n};\n",
    "web/package.json": '{"name": "web", "main": "src/index.js", "dependencies": {"react": "^18.0.0"}}',
    "requirements.txt": "fastapi==0.115.0\nuvicorn\n",
    "README.md": "# Sample\n\nA tiny app that logs users in.\n",
}


def make_zip(files: dict[str, str] = SAMPLE, root: str = "sample-main") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for path, content in files.items():
            z.writestr(f"{root}/{path}" if root else path, content)
    return buf.getvalue()


def write_tree(dest, files: dict[str, str] = SAMPLE):
    from pathlib import Path
    for path, content in files.items():
        p = Path(dest) / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return dest
