import stat
import zipfile

import pytest

from app.services.repository_loader import UnsafeArchive, safe_extract_zip
from tests.sample_repo import make_zip


def test_extracts_and_unwraps_single_root(tmp_path):
    z = tmp_path / "ok.zip"
    z.write_bytes(make_zip())
    root = safe_extract_zip(z, tmp_path / "out")
    assert root.name == "sample-main"
    assert (root / "app" / "main.py").exists()


def test_blocks_path_traversal(tmp_path):
    z = tmp_path / "evil.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("../../evil.py", "x = 1")
    with pytest.raises(UnsafeArchive):
        safe_extract_zip(z, tmp_path / "out")
    assert not (tmp_path / "evil.py").exists()


def test_blocks_symlinks(tmp_path):
    z = tmp_path / "link.zip"
    with zipfile.ZipFile(z, "w") as f:
        info = zipfile.ZipInfo("link")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        f.writestr(info, "/etc/passwd")
    with pytest.raises(UnsafeArchive):
        safe_extract_zip(z, tmp_path / "out")


def test_blocks_oversized_expansion(tmp_path):
    z = tmp_path / "bomb.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        f.writestr("big.txt", "0" * 5_000_000)
    with pytest.raises(UnsafeArchive):
        safe_extract_zip(z, tmp_path / "out", max_total_bytes=1_000_000)


def test_rejects_non_zip(tmp_path):
    z = tmp_path / "x.zip"
    z.write_text("not a zip")
    with pytest.raises(UnsafeArchive):
        safe_extract_zip(z, tmp_path / "out")
