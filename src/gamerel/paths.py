"""Keep executable dataset locations separate from portable public metadata."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath

DATA_DIR_REFERENCE = '${CPGREC_DATA_DIR}'


def is_local_absolute_path(value):
    if not isinstance(value,str):
        return False
    windows=PureWindowsPath(value)
    return bool(windows.drive or windows.root or PurePosixPath(value).is_absolute()
                or value.lower().startswith('file://'))


def resolve_data_dir(value,base_dir='.'):
    if value==DATA_DIR_REFERENCE:
        value=os.environ.get('CPGREC_DATA_DIR')
        if not value:
            raise ValueError('Set CPGREC_DATA_DIR before executing this dataset reference')
    return (Path(base_dir)/value).expanduser().resolve()


def public_configuration(config,*,repository=None,runtime_data_dir=None):
    """Copy configuration, replacing local paths without changing model settings.

    Repository-relative output explicitly declares its base. External or foreign
    absolute paths use an executable environment reference, never a fake location.
    Relative input without runtime context retains its config-directory meaning.
    """
    portable=copy.deepcopy(config);basis=None
    value=portable.get('data_dir')
    if value is not None:
        if value==DATA_DIR_REFERENCE:
            basis='CPGREC_DATA_DIR_environment_variable'
        elif runtime_data_dir is not None or is_local_absolute_path(value):
            candidate=Path(runtime_data_dir) if runtime_data_dir is not None else Path(value)
            root=Path(repository).resolve() if repository is not None else None
            if root is not None and candidate.is_absolute() and candidate.resolve().is_relative_to(root):
                portable['data_dir']=candidate.resolve().relative_to(root).as_posix()
                basis='repository_root'
            else:
                portable['data_dir']=DATA_DIR_REFERENCE
                basis='CPGREC_DATA_DIR_environment_variable'
        else:
            basis='configuration_file_directory'
    metadata={'requested_configuration':portable,
              'configuration_sha256':hashlib.sha256(json.dumps(portable,sort_keys=True).encode()).hexdigest()}
    if basis is not None:
        metadata['requested_configuration_path_base']=basis
    return metadata
