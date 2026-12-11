"""Saving must never overwrite a snapshot (#24).

A snapshot is a crate whose root has `version`; a working record has none.
"""
import zipfile
from pathlib import Path

import pytest

from fivesafe_crate_py import FiveSafesCrate, is_snapshot


@pytest.fixture
def output(tmp_path):
    return tmp_path / "out"


@pytest.fixture
def saved_snapshot(output):
    crate = FiveSafesCrate()
    crate.root_dataset["version"] = 1
    crate.write(output)
    return (output / "ro-crate-metadata.json").read_bytes()


@pytest.fixture
def saved_working_record(output):
    FiveSafesCrate().write(output)


@pytest.mark.parametrize("as_type", [str, Path])
def test_is_snapshot(output, saved_snapshot, as_type):
    assert is_snapshot(as_type(output))


@pytest.mark.parametrize("save", ["write", "safe_write"])
def test_refuses_snapshot_given_as_string(output, saved_snapshot, save):
    with pytest.raises(FileExistsError, match="snapshot"):
        getattr(FiveSafesCrate(), save)(str(output))


def test_working_record_is_not_snapshot(output, saved_working_record):
    assert not is_snapshot(output)


def test_empty_folder_is_not_snapshot(tmp_path):
    assert not is_snapshot(tmp_path)
    assert not is_snapshot(tmp_path / "missing")


@pytest.mark.parametrize("save", ["write", "safe_write"])
def test_refuses_to_overwrite_snapshot(output, saved_snapshot, save):
    with pytest.raises(FileExistsError, match="snapshot"):
        getattr(FiveSafesCrate(), save)(output)

    assert (output / "ro-crate-metadata.json").read_bytes() == saved_snapshot


@pytest.mark.parametrize("save", ["write", "safe_write"])
def test_loaded_snapshot_cannot_be_saved_back(output, saved_snapshot, save):
    crate = FiveSafesCrate(output)
    crate.root_dataset["name"] = "Edited"

    with pytest.raises(FileExistsError):
        getattr(crate, save)(output)

    assert (output / "ro-crate-metadata.json").read_bytes() == saved_snapshot


@pytest.mark.parametrize("save", ["write", "safe_write"])
def test_working_record_can_be_overwritten(output, saved_working_record,
                                           save):
    crate = FiveSafesCrate()
    crate.root_dataset["name"] = "New"
    getattr(crate, save)(output)

    assert FiveSafesCrate(output).root_dataset["name"] == "New"


def test_snapshot_can_be_saved_to_new_folder(tmp_path, output,
                                             saved_snapshot):
    crate = FiveSafesCrate(output)
    crate.safe_write(tmp_path / "copy")

    assert is_snapshot(tmp_path / "copy")


def test_snapshot_with_url_root_id(output):
    crate = FiveSafesCrate(
        root_dataset_id="https://tre72.example.org/activities/A123/versions/1")
    crate.root_dataset["version"] = 1
    crate.write(output)

    assert is_snapshot(output)
    with pytest.raises(FileExistsError):
        FiveSafesCrate().safe_write(output)


def test_refusal_leaves_no_temporary_folders(output, saved_snapshot):
    with pytest.raises(FileExistsError):
        FiveSafesCrate().safe_write(output)

    assert [p.name for p in output.parent.iterdir()
            if p.name.startswith(".")] == []


@pytest.mark.parametrize("save", ["write", "safe_write"])
def test_unreadable_metadata_is_not_overwritten(output, save):
    output.mkdir()
    metadata = output / "ro-crate-metadata.json"
    metadata.write_text("not json")

    with pytest.raises(ValueError):
        getattr(FiveSafesCrate(), save)(output)

    assert metadata.read_text() == "not json"


# --- zip and detached crates -------------------------------------------------

SAVES = {"write_zip": "out.zip",
         "write_detached": "out-ro-crate-metadata.json"}


def save_as(save, path, version=None):
    crate = FiveSafesCrate()
    if version is not None:
        crate.root_dataset["version"] = version
    getattr(crate, save)(path)
    return Path(path).read_bytes()


def read_metadata(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            return zf.read("ro-crate-metadata.json")
    return Path(path).read_bytes()


@pytest.mark.parametrize("save", SAVES)
def test_zip_or_detached_snapshot_not_overwritten(tmp_path, save):
    path = tmp_path / SAVES[save]
    before = save_as(save, path, version=1)
    assert is_snapshot(path)

    with pytest.raises(FileExistsError, match="snapshot"):
        getattr(FiveSafesCrate(), save)(path)

    assert path.read_bytes() == before


@pytest.mark.parametrize("save", SAVES)
def test_zip_or_detached_working_record_can_be_overwritten(tmp_path, save):
    path = tmp_path / SAVES[save]
    save_as(save, path)
    assert not is_snapshot(path)

    crate = FiveSafesCrate()
    crate.root_dataset["name"] = "New"
    getattr(crate, save)(path)

    assert b'"New"' in read_metadata(path)


def test_zip_that_is_not_a_crate_is_not_snapshot(tmp_path):
    path = tmp_path / "other.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("notes.txt", "hello")

    assert not is_snapshot(path)
