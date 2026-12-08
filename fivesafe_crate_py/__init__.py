from rocrate.rocrate import ROCrate
from rocrate.model.contextentity import ContextEntity
from rocrate.model.entity import Entity
from rocrate.model.person import Person

DEFAULT_VERSION = '1.0-draft'
DEFAULT_ROCRATE_VERSION = '1.2'


def link_as_text(value):
    """Return the address a link points to, as text.

    Property getters return the stored value, as in ro-crate-py. A link to an
    entity in the crate comes back as that entity, e.g. ``identifier`` usually
    gives the root dataset. Use this to get its address instead.

    Works for an entity, {"@id": ...} or text. A list of links gives a list.
    """
    if isinstance(value, list):
        return [link_as_text(v) for v in value]
    if isinstance(value, Entity):
        return value.id
    if isinstance(value, dict) and "@id" in value:
        return value["@id"]
    return value


class FiveSafesCrate(ROCrate):

    def __init__(self,
                 source=None,
                 gen_preview=False,
                 init=False, exclude=None,
                 version=DEFAULT_VERSION,
                 rocrate_base_version=DEFAULT_ROCRATE_VERSION,
                 load_subcrates=False,
                 root_dataset_id=None,
                 record_identifier=None,
                 identifier=None
                 ):
        super().__init__(source, gen_preview, init, exclude,
                         rocrate_base_version, load_subcrates, root_dataset_id)
        
        self.add(ContextEntity(self, f"https://w3id.org/5s-crate/{version}",
					properties = {
						"@type": ["CreativeWork", "Profile"],
						"name": "Five Safes RO-Crate profile",
						"version": version
					}
                ))
        self.root_dataset["conformsTo"] = [{"@id": f"https://w3id.org/5s-crate/{version}"}]

        if record_identifier:
            self.recordIdentifier = {"@id":record_identifier}

        if identifier:
            self.identifier = {"@id":identifier}


    @property
    def recordIdentifier(self):
        return self.root_dataset.get('dct:isVersionOf')

    @recordIdentifier.setter
    def recordIdentifier(self, value):
        self.root_dataset['dct:isVersionOf'] = value

    @property
    def identifier(self):
        return self.root_dataset.get('identifier')

    @identifier.setter
    def identifier(self, value):
        self.root_dataset['identifier'] = value

    @property
    def currentVersion(self):
        return self.root_dataset.get('version')

    @currentVersion.setter
    def currentVersion(self, value):
        self.root_dataset['version'] = value

    @property
    def previousVersion(self):
        return self.root_dataset.get('pav:previousVersion')

    @previousVersion.setter
    def previousVersion(self, value):
        self.root_dataset['pav:previousVersion'] = value

    def add_person_from_prov(self, metadata):
        self.add(Person(self, metadata['orcid'], properties = metadata))
