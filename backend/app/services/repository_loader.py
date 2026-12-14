"""Turn a GitHub URL or a ZIP into an extracted directory, safely.

Uploaded code is untrusted: we never execute it, reject path traversal and symlinks,
and cap entry counts and *actual* extracted bytes (declared sizes can lie).
"""
import os
import stat
import tempfile
import zipfile
from pathlib import Path


class UnsafeArchive(Exception):
    """Raised for archives we refuse to extract. The message is safe to show to users."""



def safe_extract_zip(zip_path, dest, max_entries: int = 20000, max_total_bytes: int = 500 * 1024 * 1024) -> Path:
    zip_path, dest = Path(zip_path), Path(dest)

    # Never delete a directory that existed before this extraction.
    if dest.exists():
        raise UnsafeArchive("The extraction destination already exists.")

    dest.mkdir(parents=True, exist_ok=False)
    root = dest.resolve()

    try:
        try:
            zf = zipfile.ZipFile(zip_path)
        except (zipfile.BadZipFile, OSError) as exc:
            raise UnsafeArchive("That file is not a valid ZIP archive.") from exc

        with zf:
            infos = zf.infolist()
            if len(infos) > max_entries:
                raise UnsafeArchive(f"The archive has more than {max_entries} entries.")

            total = 0
            for info in infos:
                if stat.S_ISLNK(info.external_attr >> 16):
                    raise UnsafeArchive("The archive contains a symbolic link, which is not allowed.")

                target = (root / info.filename).resolve()
                if not target.is_relative_to(root):
                    raise UnsafeArchive("The archive contains a path that escapes its folder.")

                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue

                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, target.open("wb") as out:
                    while chunk := src.read(65536):
                        total += len(chunk)
                        if total > max_total_bytes:
                            raise UnsafeArchive("The archive expands to more than the allowed size.")
                        out.write(chunk)

        zip_path.unlink(missing_ok=True)
        return _unwrap_single_root(root)

    except Exception:
        import shutil
        shutil.rmtree(dest, ignore_errors=True)
        raise



def _unwrap_single_root(root: Path) -> Path:
    """GitHub zipballs contain exactly one top-level folder; analyze inside it."""
    kids = list(root.iterdir())
    return kids[0] if len(kids) == 1 and kids[0].is_dir() else root


def download_github(owner: str, name: str, dest, *, max_zip_bytes: int, max_entries: int,
                    max_total_bytes: int, token: str | None = None) -> Path:
    import httpx  # imported lazily so the analyzer/loader tests need no web stack

    headers = {"Accept": "application/vnd.github+json", "User-Agent": "codebase-onboarding"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = f"https://api.github.com/repos/{owner}/{name}/zipball"
    
    fd, tmp_name = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    tmp = Path(tmp_name)

    size = 0
    try:
        with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=60) as r:
            if r.status_code == 404:
                raise UnsafeArchive("Repository not found. Only public repositories are supported.")
            if r.status_code in (403, 429):
                raise UnsafeArchive("GitHub rate limit reached. Try again later or set GITHUB_TOKEN on the server.")
            r.raise_for_status()
            with tmp.open("wb") as f:
                for chunk in r.iter_bytes(1024 * 1024):
                    size += len(chunk)
                    if size > max_zip_bytes:
                        raise UnsafeArchive("Repository is larger than the allowed download size.")
                    f.write(chunk)
        return safe_extract_zip(tmp, dest, max_entries=max_entries, max_total_bytes=max_total_bytes)
    finally:
        tmp.unlink(missing_ok=True)
