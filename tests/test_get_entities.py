import pytest

from fivesafe_crate_py import FiveSafesCrate
from rocrate.model import ContextEntity, SoftwareApplication


@pytest.fixture
def mock_crate():
    crate = FiveSafesCrate()
    action1 = crate.add(ContextEntity(crate, "action1", {"@type": ["AskAction", "prov:Activity"]}))
    action2 = crate.add(ContextEntity(crate, "action2", {"@type": ["CreateAction", "prov:Activity"]}))
    crate.root_dataset.append_to("mentions", action1)
    crate.root_dataset.append_to("mentions", action2)

    return crate


def test_get_processes(mock_crate):
    assert len(mock_crate.get_processes()) == 2


def test_get_processes_with_extra_types(mock_crate):
    properties = {"@type": ["Action", "prov:Activity", "MoreSpecificType"]}
    action = mock_crate.add(ContextEntity(mock_crate, "action", properties))
    mock_crate.root_dataset.append_to("mentions", action)

    assert action in mock_crate.get_processes()
    assert len(mock_crate.get_processes()) == 3


def test_get_processes_with_extra_process_types(mock_crate):
    properties = {"@type": ["Action", "AssessAction", "prov:Activity"]}
    action = mock_crate.add(ContextEntity(mock_crate, "action", properties))
    mock_crate.root_dataset.append_to("mentions", action)

    assert action not in mock_crate.get_processes()
    assert len(mock_crate.get_processes()) == 2


def test_get_processes_with_no_process_type(mock_crate):
    properties = {"@type": ["prov:Activity"]}
    action = mock_crate.add(ContextEntity(mock_crate, "action", properties))
    mock_crate.root_dataset.append_to("mentions", action)

    assert action not in mock_crate.get_processes()
    assert len(mock_crate.get_processes()) == 2


def test_get_processes_with_no_activity_type(mock_crate):
    properties = {"@type": ["AuthorizeAction"]}
    action = mock_crate.add(ContextEntity(mock_crate, "action", properties))
    mock_crate.root_dataset.append_to("mentions", action)

    assert action not in mock_crate.get_processes()
    assert len(mock_crate.get_processes()) == 2


def test_get_processes_with_empty_mentions(mock_crate):
    mock_crate.root_dataset["mentions"] = []

    assert len(mock_crate.get_processes()) == 0


def test_get_assets_from_parts(mock_crate):
    asset = mock_crate.add_dataset("https://tre72.example.org/activities/A123/versions/1")

    assert len(mock_crate.get_assets()) == 1
    assert mock_crate.get_assets()[0] == asset


def test_get_assets_with_empty_parts(mock_crate):
    mock_crate.add_dataset("https://tre72.example.org/activities/A123/versions/1")
    mock_crate.root_dataset["hasPart"] = []

    assert len(mock_crate.get_assets()) == 0


def test_get_assets_from_processes(mock_crate):
    properties = {
        "@id": "https://example.org/software/deid-tool/2.1",
        "@type": "SoftwareApplication",
        "name": "Deidentification Tool",
        "version": "2.1"
    }
    asset = mock_crate.add(SoftwareApplication(mock_crate, properties["@id"], properties))

    properties = {
        "@type": ["CreateAction", "prov:Activity"],
        "name": "Deidentification",
        "instrument": {"@id": "https://example.org/software/deid-tool/2.1"}
    }
    action = mock_crate.add(ContextEntity(mock_crate, "action", properties))
    mock_crate.root_dataset.append_to("mentions", action)

    assert len(mock_crate.get_assets()) == 1
    assert mock_crate.get_assets()[0] == asset


def test_get_assets_from_associations_of_processes(mock_crate):
    plan = mock_crate.add_jsonld({
        "@id": "https://tre72.example.org/activities/A123/plans/enquiry-3f2b",
        "@type": ["CreativeWork", "prov:Plan"],
    })
    mock_crate.add_jsonld({
        "@id": "urn:uuid:d0f1c2b3-4a5e-4f60-9b7c-8d9e0f1a2b3c",
        "@type": "prov:Association",
        "prov:hadPlan": {
            "@id": "https://tre72.example.org/activities/A123/plans/enquiry-3f2b"
        }
    })
    properties = {
        "@type": ["CreateAction", "prov:Activity"],
        "prov:qualifiedAssociation": {
            "@id": "urn:uuid:d0f1c2b3-4a5e-4f60-9b7c-8d9e0f1a2b3c"
        },
    }
    action = mock_crate.add(ContextEntity(mock_crate, "action", properties))
    mock_crate.root_dataset.append_to("mentions", action)

    assert len(mock_crate.get_assets()) == 1
    assert mock_crate.get_assets()[0] == plan


def test_get_assets_from_identified_assets(mock_crate):
    data_copy = mock_crate.add_jsonld({
        "@id": "https://tre72.example.org/activities/A123/assets/count/v1",
        "@type": "Dataset",
    })
    data = mock_crate.add_file("outputs/count-v1.csv", properties={
        "@id": "outputs/count-v1.csv",
        "@type": ["File", "DataDownload"],
        "encodingFormat": "text/csv",
        "encodesCreativeWork": data_copy
    })

    parts = mock_crate.root_dataset.get("hasPart")
    assets = mock_crate.get_assets()

    assert len(parts) == 1 and data in parts
    assert len(assets) == 2
    assert data_copy in assets and data in assets
