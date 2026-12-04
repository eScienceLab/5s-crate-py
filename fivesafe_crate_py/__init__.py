from rocrate.rocrate import ROCrate
from rocrate.model.contextentity import ContextEntity
from rocrate.model.person import Person
from rocrate.model import Entity
from rocrate.utils import as_list

DEFAULT_VERSION = '1.0-draft'
DEFAULT_ROCRATE_VERSION = '1.2'
PROCESS_TYPES = [
    'AskAction', 'CreateAction', 'Action', 'AssessAction', 'AuthorizeAction',
    'RejectAction', 'CancelAction', 'UpdateAction', 'SendAction', 'ReceiveAction'
]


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
        self.root_dataset.get('dct:isVersionOf')

    @recordIdentifier.setter
    def recordIdentifier(self, value):
        self.root_dataset['dct:isVersionOf'] = value

    @property
    def identifier(self):
        self.root_dataset.get('identifier')

    @identifier.setter
    def identifier(self, value):
        self.root_dataset['identifier'] = value

    @property
    def currentVersion(self):
        self.root_dataset.get('version')

    @recordIdentifier.setter
    def currentVersion(self, value):
        self.root_dataset['version'] = value

    @property
    def previousVersion(self):
        self.root_dataset.get('version')

    @recordIdentifier.setter
    def previousVersion(self, value):
        self.root_dataset['pav:previousVersion'] = value

    def add_person_from_prov(self, metadata):
        self.add(Person(self, metadata['orcid'], properties = metadata))

    def get_processes(self):
        return [e for e in self.get_by_type('prov:Activity') 
                if e in as_list(self.root_dataset.get('mentions', []))
                and sum(t in PROCESS_TYPES for t in as_list(e.type)) == 1]

    def get_assets(self):
        parts = as_list(self.root_dataset.get("hasPart", []))
        data_assets = [e for e in self.data_entities if e in parts]

        abstract_assets = []
        for p in self.get_processes():
            entities = [e for e in as_list(p.get("object")) + as_list(p.get("result"))
                        + as_list(p.get("instrument")) + as_list(p.get("prov:used"))
                        if isinstance(e, Entity)]
            abstract_assets.extend(entities)
            assocs = [e for e in as_list(p.get("prov:qualifiedAssociation"))
                      if isinstance(e, Entity)]
            plans = [e for a in assocs
                     for e in as_list(a.get("prov:hadPlan"))
                     if isinstance(e, Entity)]
            abstract_assets.extend(plans)

        data_asset_copies = []
        for data_entity in data_assets:
            if "File" in as_list(data_entity.type):
                entities = [e for e in as_list(data_entity.get("encodesCreativeWork"))
                            if isinstance(e, Entity)]
                data_asset_copies.extend(entities)
            if "Dataset" in as_list(data_entity.type):
                entities = [e for e in as_list(data_entity.get("exampleOfWork"))
                            if isinstance(e, Entity)]
                data_asset_copies.extend(entities)

        return list(set(data_assets + abstract_assets + data_asset_copies))

    def get_contexts(self):
        pass
