import pytest

from fivesafe_crate_py import FiveSafesCrate
from rocrate.model import ContextEntity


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
