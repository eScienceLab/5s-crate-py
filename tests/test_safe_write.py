"""FiveSafesCrate.safe_write (#25): if saving fails, the folder is unchanged."""
import shutil
from pathlib import Path

import pytest

from fivesafe_crate_py import FiveSafesCrate


def snapshot(folder):
    """Every file in `folder` with its bytes, to check nothing changed."""
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in folder.rglob("*") if p.is_file()}


def leftovers(folder):
    return [p.name for p in folder.parent.iterdir() if p.name.startswith(".")]


def write_then_fail(base_path):
    """Stands in for crate.write: writes part of the crate, then fails."""
    Path(base_path).mkdir(parents=True, exist_ok=True)
    (Path(base_path) / "ro-crate-metadata.json").write_text("half written")
    raise OSError("disk full")


@pytest.fixture
def sample_file(tmp_path):
    path = tmp_path / "analysis.py"
    path.write_text("print('hello')\n")
    return path


@pytest.fixture
def output(tmp_path):
    return tmp_path / "out"


@pytest.fixture
def existing_crate(output, sample_file):
    """An output folder holding a saved crate plus a downloaded results file."""
    crate = FiveSafesCrate()
    crate.add_file(sample_file)
    crate.root_dataset["name"] = "Old"
    crate.write(output)
    (output / "results.txt").write_text("downloaded results")
    return snapshot(output)


# --- saving works ------------------------------------------------------------

@pytest.mark.parametrize("as_type", [str, Path])
def test_new_folder(output, sample_file, as_type):
    crate = FiveSafesCrate()
    crate.add_file(sample_file)
    crate.safe_write(as_type(output))

    assert sorted(snapshot(output)) == ["analysis.py", "ro-crate-metadata.json"]
    assert leftovers(output) == []


def test_creates_missing_parent_folders(tmp_path):
    output = tmp_path / "a" / "b" / "out"
    FiveSafesCrate().safe_write(output)

    assert (output / "ro-crate-metadata.json").is_file()
    assert leftovers(output) == []


def test_relative_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    FiveSafesCrate().safe_write("out")

    assert (tmp_path / "out" / "ro-crate-metadata.json").is_file()
    assert leftovers(tmp_path / "out") == []


def test_replaces_existing_folder(output, existing_crate):
    crate = FiveSafesCrate()
    crate.root_dataset["name"] = "New"
    crate.safe_write(output)

    assert sorted(snapshot(output)) == ["ro-crate-metadata.json"]
    assert FiveSafesCrate(output).root_dataset["name"] == "New"
    assert leftovers(output) == []


def test_load_edit_save_same_folder_keeps_files(output, existing_crate):
    crate = FiveSafesCrate(output)
    crate.root_dataset["name"] = "Edited"
    crate.safe_write(output)

    assert sorted(snapshot(output)) == [
        "analysis.py", "results.txt", "ro-crate-metadata.json"]
    assert (output / "results.txt").read_text() == "downloaded results"
    assert FiveSafesCrate(output).root_dataset["name"] == "Edited"
    assert leftovers(output) == []


# --- saving fails: the output folder is left as it was -----------------------

def test_write_fails_existing_folder_unchanged(output, existing_crate):
    crate = FiveSafesCrate(output)
    crate.write = write_then_fail

    with pytest.raises(OSError, match="disk full"):
        crate.safe_write(output)

    assert snapshot(output) == existing_crate
    assert leftovers(output) == []


def test_write_fails_no_folder_created(output):
    crate = FiveSafesCrate()
    crate.write = write_then_fail

    with pytest.raises(OSError, match="disk full"):
        crate.safe_write(output)

    assert not output.exists()
    assert leftovers(output) == []


def test_final_move_fails_old_folder_restored(output, existing_crate,
                                              monkeypatch):
    real_rename = Path.rename

    def rename(self_path, target):
        if self_path.name.startswith(".out.new-"):
            raise OSError("move failed")
        return real_rename(self_path, target)

    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(OSError, match="move failed"):
        FiveSafesCrate().safe_write(output)

    assert snapshot(output) == existing_crate
    assert leftovers(output) == []


def test_old_version_not_removed_still_saves(output, existing_crate,
                                             monkeypatch, caplog):
    real_rmtree = shutil.rmtree

    def rmtree(path, *args, **kwargs):
        if Path(path).name == ".out.old":
            raise OSError("in use")
        return real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr("fivesafe_crate_py.shutil.rmtree", rmtree)
    crate = FiveSafesCrate()
    crate.root_dataset["name"] = "New"
    crate.safe_write(output)

    assert FiveSafesCrate(output).root_dataset["name"] == "New"
    assert "could not be removed" in caplog.text
    assert (output.parent / ".out.old").is_dir(), \
        "the old version is kept and reported, not lost"


def test_backup_left_from_earlier_save_refused(output, existing_crate):
    """A leftover backup may be the only good copy, so stop, don't replace."""
    leftover = output.parent / ".out.old"
    leftover.mkdir()
    (leftover / "ro-crate-metadata.json").write_text("older version")

    with pytest.raises(FileExistsError, match="earlier save"):
        FiveSafesCrate().safe_write(output)

    assert snapshot(output) == existing_crate
    assert snapshot(leftover) == {"ro-crate-metadata.json": b"older version"}
    assert leftovers(output) == [".out.old"]


# --- given the metadata file instead of the folder ---------------------------

def test_path_to_metadata_file_refused(output, existing_crate):
    with pytest.raises(NotADirectoryError):
        FiveSafesCrate().safe_write(output / "ro-crate-metadata.json")

    assert snapshot(output) == existing_crate
    assert leftovers(output) == []


def test_path_to_new_metadata_file_refused(output):
    with pytest.raises(NotADirectoryError):
        FiveSafesCrate().safe_write(output / "ro-crate-metadata.json")

    assert not output.exists()


def test_moving_old_folder_aside_fails_nothing_changed(output, existing_crate,
                                                       monkeypatch):
    real_rename = Path.rename

    def rename(self_path, target):
        if Path(target).name == ".out.old":
            raise OSError("in use")
        return real_rename(self_path, target)

    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(OSError, match="in use"):
        FiveSafesCrate().safe_write(output)

    assert snapshot(output) == existing_crate
    assert leftovers(output) == []


# --- outputs that would go wrong or lose data are refused --------------------

def test_folder_that_is_not_a_crate_refused(output):
    output.mkdir()
    (output / "thesis.docx").write_text("important")

    with pytest.raises(FileExistsError, match="not a crate"):
        FiveSafesCrate().safe_write(output)

    assert snapshot(output) == {"thesis.docx": b"important"}
    assert leftovers(output) == []


def test_empty_folder_allowed(output):
    output.mkdir()
    FiveSafesCrate().safe_write(output)

    assert (output / "ro-crate-metadata.json").is_file()


def test_output_inside_crate_folder_refused(output, existing_crate):
    crate = FiveSafesCrate(output)

    with pytest.raises(ValueError, match="inside the crate's own folder"):
        crate.safe_write(output / "copy")

    assert snapshot(output) == existing_crate
    assert leftovers(output) == []


@pytest.mark.parametrize("name", [".", ".."])
def test_dot_paths_refused(tmp_path, monkeypatch, name):
    (tmp_path / "a").mkdir()
    monkeypatch.chdir(tmp_path / "a")

    with pytest.raises(ValueError, match="by name"):
        FiveSafesCrate().safe_write(name)

    assert [p.name for p in tmp_path.iterdir()] == ["a"]
    assert list((tmp_path / "a").iterdir()) == []
