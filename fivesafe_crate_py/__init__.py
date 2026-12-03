import json
import logging
import shutil
import tempfile
from pathlib import Path

from rocrate.rocrate import ROCrate
from rocrate.model.contextentity import ContextEntity
from rocrate.model.person import Person

logger = logging.getLogger(__name__)

DEFAULT_VERSION = '1.0-draft'
DEFAULT_ROCRATE_VERSION = '1.2'
METADATA_FILE = 'ro-crate-metadata.json'


def is_snapshot(folder):
    """True if `folder` holds a crate whose root has a `version`.

    The spec says a working record must not have `version` and every
    snapshot must, so this is how the two are told apart.
    """
    path = Path(folder) / METADATA_FILE
    if not path.exists():
        return False
    graph = json.loads(path.read_text())["@graph"]
    entities = {e["@id"]: e for e in graph}
    root_id = entities[METADATA_FILE]["about"]["@id"]
    return "version" in entities[root_id]


def refuse_snapshot_overwrite(folder):
    if is_snapshot(folder):
        raise FileExistsError(
            f"{folder} holds a snapshot, which must not be overwritten")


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

    def write(self, base_path):
        """Write the crate, but never over an existing snapshot (#24)."""
        refuse_snapshot_overwrite(base_path)
        super().write(base_path)

    def safe_write(self, folder):
        """Write the crate to `folder`, leaving `folder` as it was if saving fails.

        The crate is written to a new folder first. Only once that has worked
        is the old folder moved aside and the new one moved into place.
        """
        folder = Path(folder)
        refuse_snapshot_overwrite(folder)
        folder.parent.mkdir(parents=True, exist_ok=True)

        # 1. Write to a new folder next to the output, so the final move is a
        #    rename on the same disk, not a copy.
        new = Path(tempfile.mkdtemp(dir=folder.parent,
                                    prefix=f".{folder.name}.new-"))
        backup = None
        try:
            self.write(new)

            # 2. Only back up a folder that is really there. (An empty backup
            #    "restored" after a failure would wipe the real folder.)
            if folder.exists():
                backup = Path(tempfile.mkdtemp(dir=folder.parent,
                                               prefix=f".{folder.name}.old-"))
                backup.rmdir()  # only the unique name is needed
                folder.rename(backup)

            # 3. Put the new folder in place. Only this step needs undoing.
            try:
                new.rename(folder)
            except OSError:
                if backup is not None:
                    backup.rename(folder)
                    backup = None
                raise
        finally:
            # 4. The new folder is still here only if it was not used.
            if new.exists():
                shutil.rmtree(new, ignore_errors=True)

        # Everything worked; the old version is no longer needed.
        if backup is not None:
            try:
                shutil.rmtree(backup)
            except OSError as exc:
                logger.warning("Saved, but the old version could not be "
                               "removed from %s: %s", backup, exc)
