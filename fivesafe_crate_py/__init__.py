import logging
import shutil
import tempfile
from pathlib import Path

from rocrate.rocrate import ROCrate
from rocrate.utils import as_list, is_url
from rocrate.model.contextentity import ContextEntity
from rocrate.model.metadata import BASENAME
from rocrate.model.person import Person

logger = logging.getLogger(__name__)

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

    def safe_write(self, base_path):
        """Save the crate to `base_path`, leaving it as it was on failure.

        The crate is written to a new folder first. Only once that has worked
        is the old folder moved aside and the new one moved into place.
        """
        folder = Path(base_path)  # accepts a string or a Path
        self._check_output_folder(folder)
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
