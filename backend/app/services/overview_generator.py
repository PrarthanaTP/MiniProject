"""Project overview. Built only from extracted facts; the LLM (if any) just words them."""
import json
import logging
from collections import Counter

from ..rag.generator import complete, llm_available

log = logging.getLogger(__name__)

SYSTEM = (
    "You write onboarding overviews for developers joining an unfamiliar codebase. Use ONLY the "
    "facts provided. If something is not in the facts, say it is unknown. Write Markdown with these "
    "second-level sections: What this project is, Tech stack, How it is organized, Where to start. "
    "Mention that entry points are heuristic guesses. Keep it under 350 words."
)


def build_facts(name: str, stats: dict, tech: dict, entry_points: list[dict], reading: list[dict],
                externals: list[dict], files: list[dict], texts: dict[str, str]) -> dict:
    top_dirs = Counter(f["path"].split("/")[0] for f in files if "/" in f["path"])
    readme = next((t for p, t in texts.items() if p.lower() in ("readme.md", "readme") or
                   p.lower().endswith("/readme.md") and p.count("/") == 1), "")
    return {
        "name": name,
        "stats": stats,
        "languages": tech["languages"][:5],
        "frameworks": [f["name"] for f in tech["frameworks"]],
        "tooling": tech["tooling"],
        "top_level_folders": [{"folder": d, "files": n} for d, n in top_dirs.most_common(8)],
        "entry_points": [{"path": e["path"], "why": e["reason"]} for e in entry_points],
        "read_first": [r["path"] for r in reading[:6]],
        "top_external_packages": [e["name"] for e in externals[:10]],
        "readme_excerpt": readme[:2500],
    }


def _template(f: dict) -> str:
    langs = ", ".join(f"{lang['name']} ({lang['percent']}%)" for lang in f["languages"]) or "unknown"
    fw = ", ".join(f["frameworks"]) or "none detected"
    folders = "\n".join(f"- `{d['folder']}/` ({d['files']} file{'s' if d['files'] != 1 else ''})" for d in f["top_level_folders"]) or "- Flat layout"
    eps = "\n".join(f"- `{e['path']}`: {e['why']}" for e in f["entry_points"]) or "- No clear entry point detected"
    first = "\n".join(f"{i + 1}. `{p}`" for i, p in enumerate(f["read_first"]))
    s = f["stats"]
    intro = next((ln.strip() for ln in f["readme_excerpt"].splitlines()
                  if ln.strip() and not ln.startswith(("#", "!", "[", "<"))), "")
    return (
        f"## What this project is\n\n**{f['name']}** has {s['files']} file{'s' if s['files'] != 1 else ''} and about {s['lines']:,} lines of text. "
        f"{intro}\n\n"
        f"## Tech stack\n\n- Languages: {langs}\n- Frameworks and libraries: {fw}\n"
        f"- Tooling: {', '.join(f['tooling']) or 'none detected'}\n\n"
        f"## How it is organized\n\n{folders}\n\n"
        f"## Where to start\n\nEntry points are heuristic guesses from file names and code patterns:\n\n{eps}\n\n"
        f"Suggested reading order:\n\n{first}\n"
    )


def generate_overview(facts: dict) -> str:
    if llm_available():
        try:
            return complete(SYSTEM, json.dumps(facts, indent=2), max_tokens=900)
        except Exception as exc:
            log.warning("Overview LLM call failed, using template: %s", exc)
    return _template(facts)
