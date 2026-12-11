from fivesafe_crate_py import FiveSafesCrate

PROFILE = "https://w3id.org/5s-crate/1.0-draft"


def test_new_crate_conforms_to_profile():
    crate = FiveSafesCrate()
    assert [e.id for e in crate.root_dataset["conformsTo"]] == [PROFILE]
