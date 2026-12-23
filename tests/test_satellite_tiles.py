"""The satellite map's archive: taken whole and as named, or not at all, and never needed by the build."""

import hashlib
import io
import json
import tarfile

import pytest

from dipcast import satellite_tiles as st


def archive(path, files):
    with tarfile.open(path, "w") as tar:
        for name, body in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_unpack_place_and_what_the_map_is_told(tmp_path, monkeypatch):
    tar, out, site = tmp_path / "a.tar", tmp_path / "held", tmp_path / "site"
    sha = archive(tar, {"index.json": b'{"6":{"31":[20,1]}}', "6/31/20.webp": b"x"})
    monkeypatch.setattr(st, "held", lambda: out)
    monkeypatch.setattr(st, "table", lambda: {"sha256": sha})
    assert st.place(site) is False and st.for_map(site) is None     # nothing fetched: streets alone
    assert st.unpack(tar, out, sha) == 2
    assert st.place(site) is True
    assert (site / "preview/satellite/6/31/20.webp").read_bytes() == b"x"
    said = st.for_map(site)
    assert said["url"].format(z=6, x=31, y=20) == "preview/satellite/6/31/20.webp"
    assert "Copernicus Sentinel" in said["credit"] and "GeoNames" in said["credit"]


def test_a_page_only_build_keeps_the_published_pictures(tmp_path, monkeypatch):
    monkeypatch.setattr(st, "held", lambda: tmp_path / "none")
    (tmp_path / "preview/satellite").mkdir(parents=True)
    (tmp_path / "preview/satellite/index.json").write_text("{}")
    assert st.place(tmp_path) is True


@pytest.mark.parametrize("name", ["../up.webp", "6/31/20.html", "/6/31/20.webp"])
def test_anything_else_in_the_archive_refuses_it_whole(tmp_path, name):
    sha = archive(tmp_path / "a.tar", {"6/31/20.webp": b"x", name: b"y"})
    with pytest.raises(ValueError):
        st.unpack(tmp_path / "a.tar", tmp_path / "held", sha)
    assert not (tmp_path / "held").exists()


def test_a_changed_archive_is_refused(tmp_path):
    archive(tmp_path / "a.tar", {"6/31/20.webp": b"x"})
    with pytest.raises(ValueError):
        st.unpack(tmp_path / "a.tar", tmp_path / "held", "0" * 64)


def test_the_towns_named_over_it():
    towns = json.loads((st.TABLE.parents[2] / "src/dipcast/site/preview/towns.json").read_text())
    assert len(towns) > 3000 and {"London", "Limerick", "Newquay"} <= {t[0] for t in towns}
    assert all(t[0] and 49 < t[1] < 61 and -11 < t[2] < 2 and 5 <= t[3] <= 12 for t in towns)
