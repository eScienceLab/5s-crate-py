"""Version properties on FiveSafesCrate (#23)."""
from rocrate.model.contextentity import ContextEntity

from fivesafe_crate_py import FiveSafesCrate

RECORD = "https://tre.example.org/records/R1"
V1 = f"{RECORD}/versions/1"
V2 = f"{RECORD}/versions/2"


def test_constructor_values_can_be_read_back():
    crate = FiveSafesCrate(record_identifier=RECORD, identifier=V2)
    assert crate.recordIdentifier == RECORD
    assert crate.identifier == V2


def test_current_version():
    crate = FiveSafesCrate(record_identifier=RECORD)
    crate.currentVersion = 2
    assert crate.currentVersion == 2
    assert crate.root_dataset["version"] == 2
    assert crate.recordIdentifier == RECORD  # not overwritten


def test_previous_version():
    crate = FiveSafesCrate(record_identifier=RECORD)
    crate.currentVersion = 2
    crate.previousVersion = {"@id": V1}
    assert crate.previousVersion == V1
    assert crate.currentVersion == 2  # reads its own field, not `version`
    assert crate.recordIdentifier == RECORD  # not overwritten


def test_unset_properties_are_none():
    crate = FiveSafesCrate()
    assert crate.recordIdentifier is None
    assert crate.identifier is None
    assert crate.currentVersion is None
    assert crate.previousVersion is None


def test_values_survive_write_and_reload(tmp_path):
    crate = FiveSafesCrate(root_dataset_id=V2, record_identifier=RECORD,
                           identifier=V2)
    crate.currentVersion = 2
    crate.previousVersion = {"@id": V1}
    crate.write(tmp_path / "crate")

    reloaded = FiveSafesCrate(tmp_path / "crate")
    assert reloaded.recordIdentifier == RECORD
    assert reloaded.identifier == V2
    assert reloaded.currentVersion == 2
    assert reloaded.previousVersion == V1


def test_previous_version_is_text_when_its_entity_is_in_the_crate():
    crate = FiveSafesCrate(record_identifier=RECORD)
    crate.add(ContextEntity(crate, V1, properties={"@type": "Dataset"}))
    crate.previousVersion = {"@id": V1}
    assert crate.previousVersion == V1


def test_identifier_list_is_list_of_text(tmp_path):
    """The spec allows several identifiers, e.g. the record URL and a UUID."""
    uuid = "urn:uuid:b8e5f3a2-1c74-4d09-a6bf-53e92d78c410"
    crate = FiveSafesCrate(root_dataset_id=V2, record_identifier=RECORD)
    crate.identifier = [{"@id": V2}, {"@id": uuid}]
    assert crate.identifier == [V2, uuid]

    crate.write(tmp_path / "crate")
    assert FiveSafesCrate(tmp_path / "crate").identifier == [V2, uuid]
