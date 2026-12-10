from pathlib import Path

from rocrate.rocrate import ROCrate
from rocrate.utils import as_list, is_url
from rocrate.model.contextentity import ContextEntity
from rocrate.model.person import Person

DEFAULT_VERSION = '1.0-draft'
DEFAULT_ROCRATE_VERSION = '1.2'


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

    def add_packaged_copy(self, source, asset_id, dest_path=None,
                          properties=None):
        """Add a local file or folder as a packaged copy of an asset.

        The asset (absolute IRI) must already be in the crate. The copy is a
        separate entity that points back to it, as the Five Safes spec
        requires: a file uses ``encodesCreativeWork``, a folder uses
        ``exampleOfWork``. Folders are added with ``add_dataset``, so the
        files inside are copied but not listed in the metadata.
        """
        if not isinstance(asset_id, str) or not is_url(asset_id):
            raise ValueError(
                f"asset_id must be an absolute IRI, got {asset_id!r}")
        asset = self.get(asset_id)
        if asset is None:
            raise ValueError(
                f"asset {asset_id} is not in the crate; add it first")

        source = Path(source)
        if not source.exists():
            raise ValueError(
                f"{source} does not exist (packaged copies must be local)")

        props = dict(properties or {})
        # The spec only bans prov:wasDerivedFrom as the link from a copy to
        # the asset it encodes; it may still point to a different asset.
        for target in as_list(props.get("prov:wasDerivedFrom", [])):
            if isinstance(target, dict):
                target_id = target.get("@id")
            else:
                target_id = getattr(target, "id", target)
            if target_id == asset.id:
                raise ValueError(
                    "prov:wasDerivedFrom must not point to the asset "
                    "this is a copy of")
        if source.is_dir():
            props["exampleOfWork"] = {"@id": asset.id}
            return self.add_dataset(source, dest_path=dest_path,
                                    properties=props)
        props["encodesCreativeWork"] = {"@id": asset.id}
        return self.add_file(source, dest_path=dest_path,
                             properties=props)
