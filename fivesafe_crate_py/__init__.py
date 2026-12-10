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

    def get_from_entity(self, entity, names=[]):
        names = names or entity.properties().keys()

        return [
            e for name in names
            for e in as_list(entity.get(name))
            if isinstance(e, Entity)
        ]

    def get_processes(self):
        return [e for e in self.get_by_type('prov:Activity') 
                if e in as_list(self.root_dataset.get('mentions', []))
                and sum(t in PROCESS_TYPES for t in as_list(e.type)) == 1]

    def get_assets(self):
        parts = as_list(self.root_dataset.get("hasPart", []))
        data_assets = [e for e in self.data_entities if e in parts]

        abstract_assets = []
        for process in self.get_processes():
            entities = self.get_from_entity(process, ["object", "result", "instrument", "prov:used"])
            abstract_assets.extend(entities)
            assocs = self.get_from_entity(process, ["prov:qualifiedAssociation"])
            plans = [e for a in assocs for e in self.get_from_entity(a, ["prov:hadPlan"])]
            abstract_assets.extend(plans)

        packaged_copies = []
        for data_entity in data_assets:
            if "File" in as_list(data_entity.type):
                entities = self.get_from_entity(data_entity, ["encodesCreativeWork"]) 
                packaged_copies.extend(entities)
            if "Dataset" in as_list(data_entity.type):
                entities = self.get_from_entity(data_entity, ["exampleOfWork"])
                packaged_copies.extend(entities)

        return list(set(data_assets + abstract_assets + packaged_copies))

    def get_contexts(self, extra_entities=False):
        processes = self.get_processes()

        people = self.get_by_type("Person")
        orgs = self.get_by_type("Organization")
        locations = []
        agreements = []  # TODO
        credentials = [e for p in people for e in self.get_from_entity(p, ["hasCredential"])]

        for process in processes:
            locs = self.get_from_entity(process, ["prov:atLocation"])
            locations.extend(locs)
            if "AuthorizeAction" in as_list(process.type):
                creds = self.get_from_entity(process, ["result"])
                credentials.extend(creds)
            
        locations = [e for e in locations if e in self.get_by_type("prov:Location")]
        credentials = [e for e in credentials if e in self.get_by_type("EducationalOccupationalCredential")]

        contexts = list(set(people + orgs + locations + agreements + credentials))
        if extra_entities:
            excluded = self.get_assets() + processes + contexts + self.default_entities
            contexts = contexts + [e for e in self.get_entities() if e not in excluded]
        return contexts
