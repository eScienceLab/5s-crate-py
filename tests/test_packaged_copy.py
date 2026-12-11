import json

import pytest

from fivesafe_crate_py import FiveSafesCrate

ASSET = "https://tre72.example.org/activities/A123/assets/count/v1"


@pytest.fixture
def crate():
    c = FiveSafesCrate()
    # The asset is known only by its IRI, so it is added by reference,
    # which also lists it in the root's hasPart (as the spec requires).
    c.add_file(ASSET, properties={"name": "Cohort count result, version 1"})
    return c


def written_graph(crate, out):
    crate.write(out)
    with open(out / "ro-crate-metadata.json") as f:
        return {e["@id"]: e for e in json.load(f)["@graph"]}


def test_file_copy_uses_encodesCreativeWork(crate, tmp_path):
    src = tmp_path / "count.csv"
    src.write_text("count\n42\n")

    crate.add_packaged_copy(src, ASSET, dest_path="outputs/count-v1.csv",
                            properties={"encodingFormat": "text/csv"})
    graph = written_graph(crate, tmp_path / "out")

    copy = graph["outputs/count-v1.csv"]
    assert copy["encodesCreativeWork"] == {"@id": ASSET}
    assert copy["encodingFormat"] == "text/csv"
    assert "prov:wasDerivedFrom" not in copy
    assert ASSET in graph  # original entity is kept, separately
    assert {"@id": ASSET} in graph[crate.root_dataset.id]["hasPart"]
    assert (tmp_path / "out" / "outputs" / "count-v1.csv").exists()


def test_folder_copy_uses_exampleOfWork(crate, tmp_path):
    src = tmp_path / "results"
    src.mkdir()
    (src / "a.csv").write_text("x\n1\n")

    crate.add_packaged_copy(src, ASSET, dest_path="outputs/results/")
    graph = written_graph(crate, tmp_path / "out")

    copy = graph["outputs/results/"]
    assert copy["exampleOfWork"] == {"@id": ASSET}
    assert "encodesCreativeWork" not in copy
    assert (tmp_path / "out" / "outputs" / "results" / "a.csv").exists()


def test_two_copies_can_point_to_same_asset(crate, tmp_path):
    src = tmp_path / "count.csv"
    src.write_text("count\n42\n")

    crate.add_packaged_copy(src, ASSET, dest_path="a/count.csv")
    crate.add_packaged_copy(src, ASSET, dest_path="b/count.csv")
    graph = written_graph(crate, tmp_path / "out")

    assert graph["a/count.csv"]["encodesCreativeWork"] == {"@id": ASSET}
    assert graph["b/count.csv"]["encodesCreativeWork"] == {"@id": ASSET}


def test_rejects_relative_asset_id(crate, tmp_path):
    src = tmp_path / "count.csv"
    src.write_text("x")
    with pytest.raises(ValueError, match="absolute IRI"):
        crate.add_packaged_copy(src, "outputs/count.csv")


def test_rejects_asset_not_in_crate(crate, tmp_path):
    src = tmp_path / "count.csv"
    src.write_text("x")
    with pytest.raises(ValueError, match="not in the crate"):
        crate.add_packaged_copy(src, "https://example.org/other")


@pytest.mark.parametrize("derived", [
    {"@id": ASSET},
    ASSET,
    [{"@id": "https://example.org/other"}, {"@id": ASSET}],
])
def test_rejects_wasDerivedFrom_to_same_asset(crate, tmp_path, derived):
    src = tmp_path / "count.csv"
    src.write_text("x")
    with pytest.raises(ValueError, match="wasDerivedFrom"):
        crate.add_packaged_copy(src, ASSET,
                                properties={"prov:wasDerivedFrom": derived})


def test_allows_wasDerivedFrom_to_other_asset(crate, tmp_path):
    other = "https://tre72.example.org/activities/A123/assets/cohort/v1"
    src = tmp_path / "count.csv"
    src.write_text("x")
    crate.add_packaged_copy(src, ASSET, dest_path="count.csv",
                            properties={"prov:wasDerivedFrom": {"@id": other}})
    graph = written_graph(crate, tmp_path / "out")

    copy = graph["count.csv"]
    assert copy["prov:wasDerivedFrom"] == {"@id": other}
    assert copy["encodesCreativeWork"] == {"@id": ASSET}


def test_rejects_missing_or_remote_source(crate):
    with pytest.raises(ValueError, match="does not exist"):
        crate.add_packaged_copy("no_such_file.csv", ASSET)
