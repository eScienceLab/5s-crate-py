import json
import pytest

from datetime import datetime, timezone
from fivesafe_crate_py import FiveSafesCrate
from zipfile import ZipFile


@pytest.fixture
def mock_date(monkeypatch):
    class MockDate:
        def __init__(self, iso_now):
            self.iso_now = iso_now

        def iso_now(self):
            return self.iso_now

    time = MockDate(datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc).isoformat())
    monkeypatch.setattr("fivesafe_crate_py.iso_now", lambda: time.iso_now)

    return time


def test_save_new_working_record_or_snapshot(tmp_path, mock_date):
    output = tmp_path / "out"
    crate = FiveSafesCrate(root_dataset_id="https://tre72.example.org/activities/A123/current")

    assert crate.root_dataset["dateCreated"] == mock_date.iso_now
    assert crate.root_dataset.get("datePublished") is None
    assert crate.root_dataset.get("dateModified") is None

    crate.write(output)
    saved_crate = json.loads((output / "ro-crate-metadata.json").read_text())

    assert saved_crate["@graph"][1]["dateCreated"] == mock_date.iso_now
    assert saved_crate["@graph"][1]["datePublished"] == mock_date.iso_now
    assert saved_crate["@graph"][1].get("dateModified") is None


def test_save_new_crate_zip(tmp_path, mock_date):
    output = tmp_path / "out.zip"
    crate = FiveSafesCrate(root_dataset_id="https://tre72.example.org/activities/A123/current")

    crate.write_zip(output)
    with ZipFile(output) as zf:
        saved_crate = json.loads(zf.read("ro-crate-metadata.json"))

    assert saved_crate["@graph"][1]["dateCreated"] == mock_date.iso_now
    assert saved_crate["@graph"][1]["datePublished"] == mock_date.iso_now
    assert saved_crate["@graph"][1].get("dateModified") is None


def test_save_new_crate_detached(tmp_path, mock_date):
    output = tmp_path / "out-ro-crate-metadata.json"
    crate = FiveSafesCrate(root_dataset_id="https://tre72.example.org/activities/A123/current")
    
    crate.write_detached(output)
    saved_crate = json.loads(output.read_text())
    
    assert saved_crate["@graph"][1]["dateCreated"] == mock_date.iso_now
    assert saved_crate["@graph"][1]["datePublished"] == mock_date.iso_now
    assert saved_crate["@graph"][1].get("dateModified") is None


def test_update_working_record(tmp_path, mock_date):
    output = tmp_path / "out"
    crate = FiveSafesCrate(root_dataset_id="https://tre72.example.org/activities/A123/current")
    crate.write(output)

    crate = FiveSafesCrate(output)

    assert crate.root_dataset["datePublished"] == mock_date.iso_now
    assert crate.root_dataset.get("dateModified") is None

    initial_iso_now = mock_date.iso_now
    mock_date.iso_now = datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc).isoformat()
    crate.add_person_from_prov({
        "orcid": "https://orcid.org/0000-0002-1825-0097",
        "name": "Josiah Stinkney Carberry"
    })

    crate.write(output)
    saved_crate = json.loads((output / "ro-crate-metadata.json").read_text())

    assert saved_crate["@graph"][1]["dateCreated"] == initial_iso_now
    assert saved_crate["@graph"][1]["datePublished"] == initial_iso_now
    assert saved_crate["@graph"][1]["dateModified"] == mock_date.iso_now


def test_resave_new_working_record(tmp_path, mock_date):
    output = tmp_path / "out"
    crate = FiveSafesCrate(root_dataset_id="https://tre72.example.org/activities/A123/current")
    crate.write(output)

    initial_iso_now = mock_date.iso_now
    mock_date.iso_now = datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc).isoformat()

    crate.write(output)
    saved_crate = json.loads((output / "ro-crate-metadata.json").read_text())

    assert saved_crate["@graph"][1]["dateCreated"] == initial_iso_now
    assert saved_crate["@graph"][1]["datePublished"] == initial_iso_now
    assert saved_crate["@graph"][1].get("dateModified") is None


def test_resave_new_snapshot(tmp_path, mock_date):
    output = tmp_path / "out1"
    crate = FiveSafesCrate(root_dataset_id="https://tre72.example.org/activities/A123/versions/1")
    crate.root_dataset["version"] = 1
    crate.write(output)

    initial_iso_now = mock_date.iso_now
    mock_date.iso_now = datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc).isoformat()

    output = tmp_path / "out2"
    crate.write(output)
    saved_crate = json.loads((output / "ro-crate-metadata.json").read_text())

    assert saved_crate["@graph"][1]["dateCreated"] == initial_iso_now
    assert saved_crate["@graph"][1]["datePublished"] == mock_date.iso_now
    assert saved_crate["@graph"][1].get("dateModified") is None


def test_save_unchanged_working_record(tmp_path, mock_date):
    output = tmp_path / "out"
    crate = FiveSafesCrate(root_dataset_id="https://tre72.example.org/activities/A123/current")
    crate.write(output)

    initial_iso_now = mock_date.iso_now
    mock_date.iso_now = datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc).isoformat()

    crate = FiveSafesCrate(output)
    crate.write(output)
    saved_crate = json.loads((output / "ro-crate-metadata.json").read_text())

    assert saved_crate["@graph"][1]["dateCreated"] == initial_iso_now
    assert saved_crate["@graph"][1]["datePublished"] == initial_iso_now
    assert saved_crate["@graph"][1].get("dateModified") is None


def test_save_snapshot_with_modified_date(tmp_path, mock_date):
    output = tmp_path / "out"
    crate = FiveSafesCrate(root_dataset_id="https://tre72.example.org/activities/A123/versions/1")
    crate.root_dataset["dateModified"] = mock_date.iso_now
    crate.root_dataset["version"] = 1

    crate.write(output)
    saved_crate = json.loads((output / "ro-crate-metadata.json").read_text())
    
    assert saved_crate["@graph"][1].get("dateModified") is None
