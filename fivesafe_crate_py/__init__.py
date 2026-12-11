import copy
import json
import logging
import shutil
import tempfile
import zipfile
from pathlib import Path

from rocrate.rocrate import ROCrate
from rocrate.utils import as_list, is_url, iso_now, Mode
from rocrate.model.contextentity import ContextEntity
from rocrate.model.entity import Entity
from rocrate.model.metadata import BASENAME
from rocrate.model.person import Person

logger = logging.getLogger(__name__)

DEFAULT_VERSION = '1.0-draft'
DEFAULT_ROCRATE_VERSION = '1.2'
PROCESS_TYPES = [
    'AskAction', 'CreateAction', 'Action', 'AssessAction', 'AuthorizeAction',
    'RejectAction', 'CancelAction', 'UpdateAction', 'SendAction', 'ReceiveAction'
]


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


def is_snapshot(location):
    """True if `location` holds a crate whose root has a `version`.

    `location` can be a crate folder, a crate zip or a detached metadata file.
    The spec says a working record must not have `version` and every
    snapshot must, so this is how the two are told apart.
    """
    path = Path(location)
    if path.is_dir():
        metadata = path / BASENAME
        if not metadata.exists():
            return False
        text = metadata.read_bytes()
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            if BASENAME not in zf.namelist():
                return False
            text = zf.read(BASENAME)
    elif path.is_file():
        text = path.read_bytes()
    else:
        return False
    graph = json.loads(text)["@graph"]
    entities = {e["@id"]: e for e in graph}
    root_id = entities[BASENAME]["about"]["@id"]
    return "version" in entities[root_id]


def _refuse_snapshot_overwrite(path):
    """Raise an error if `path` holds a snapshot (#24)."""
    if is_snapshot(path):
        raise FileExistsError(
            f"{path} holds a snapshot, which must not be overwritten")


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

        if self.mode == Mode.CREATE:
            del self.root_dataset["datePublished"]
            self.root_dataset["dateCreated"] = iso_now()

        self._original = copy.deepcopy(self.__dict__)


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

    def _has_version(self):
        """True if the root has a `version`, i.e. this crate is a snapshot."""
        return self.root_dataset.get('version') is not None

    def _get_current_state(self):
        return {k: v for k, v in self.__dict__.items() if k != "_original"}

    def _has_changed(self):
        return self._get_current_state() != self._original

    def _set_date_modified(self):
        """
        Set the dateModified property to the current time when a working record has been modified.
        """

        if not self._has_version() and self.datePublished is not None and self._has_changed():
            self.root_dataset["dateModified"] = iso_now()

    def _set_date_published(self):
        """
        Set the datePublished property to the current time if this crate is a
        snapshot or the first working record.

        Note that multiple calls of `write()`, `write_zip()` or `write_detached()`, could
        lead to copies of a snapshot (same version number) with different `datePublished`.
        """

        if self._has_version() or self.datePublished is None:
            self.datePublished = iso_now()

    def _remove_date_modified_for_snapshot(self):
        """
        Remove the dateModified property if this crate is a snapshot.
        """

        if self._has_version() and "dateModified" in self.root_dataset:
            del self.root_dataset["dateModified"]

    def _prepare_timestamps_for_write(self):
        self._set_date_modified()  # Set dateModified first as datePublished is checked
        self._set_date_published()
        self._remove_date_modified_for_snapshot()

    def write(self, base_path):
        """Write the crate, but never over an existing snapshot (#24)."""
        _refuse_snapshot_overwrite(base_path)
        self._prepare_timestamps_for_write()
        super().write(base_path)
        self._original = copy.deepcopy(self._get_current_state())

    def write_zip(self, out_path):
        """Write the crate as a zip, but never over a snapshot (#24)."""
        _refuse_snapshot_overwrite(out_path)
        self._prepare_timestamps_for_write()
        zip_path = super().write_zip(out_path)
        self._original = copy.deepcopy(self._get_current_state())
        return zip_path

    def write_detached(self, metadata_path):
        """Write only the metadata file, but never over a snapshot (#24)."""
        _refuse_snapshot_overwrite(metadata_path)
        self._prepare_timestamps_for_write()
        super().write_detached(metadata_path)
        self._original = copy.deepcopy(self._get_current_state())

    def safe_write(self, base_path):
        """Save the crate to `base_path`, leaving it as it was on failure.

        The crate is written to a new folder first. Only once that has worked
        is the old folder moved aside and the new one moved into place.
        """
        folder = Path(base_path)  # accepts a string or a Path
        self._check_output_folder(folder)
        _refuse_snapshot_overwrite(folder)
        backup = folder.with_name(f".{folder.name}.old")
        if backup.exists():
            raise FileExistsError(
                f"{backup} is left from an earlier save; check it "
                "and remove it before saving again")
        folder.parent.mkdir(parents=True, exist_ok=True)

        # 1. Write to a new folder next to the output, so the final move is a
        #    rename on the same disk, not a copy.
        new = Path(tempfile.mkdtemp(dir=folder.parent,
                                    prefix=f".{folder.name}.new-"))
        try:
            self.write(new)
        except BaseException:  # also on Ctrl+C
            shutil.rmtree(new, ignore_errors=True)
            raise

        # 2. Move the old folder aside, if there is one.
        if folder.exists():
            try:
                folder.rename(backup)
            except OSError:
                shutil.rmtree(new, ignore_errors=True)
                raise

        # 3. Put the new folder in place. If that fails, put the old one back.
        try:
            new.rename(folder)
        except OSError:
            if backup.exists():
                backup.rename(folder)
            shutil.rmtree(new, ignore_errors=True)
            raise

        # 4. Everything worked; the old version is no longer needed.
        if backup.exists():
            try:
                shutil.rmtree(backup)
            except OSError as exc:
                logger.warning("Saved, but the old version could not be "
                               "removed from %s: %s", backup, exc)

    def _check_output_folder(self, folder):
        """Refuse outputs that safe_write would get wrong or lose data with."""
        if folder.name in ("", ".", ".."):
            raise ValueError(
                f"{folder} is not allowed; give the crate's folder by name")
        if folder.is_file() or folder.name == BASENAME:
            raise NotADirectoryError(
                f"{folder} should be the crate's folder, not a file")
        if (folder.is_dir() and any(folder.iterdir())
                and not (folder / BASENAME).exists()):
            raise FileExistsError(
                f"{folder} has files but is not a crate; saving would "
                "delete them")
        if isinstance(self.source, (str, Path)) and Path(self.source).is_dir():
            source = Path(self.source).resolve()
            output = folder.resolve()
            if output != source and output.is_relative_to(source):
                raise ValueError(
                    f"{folder} is inside the crate's own folder {source}")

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
