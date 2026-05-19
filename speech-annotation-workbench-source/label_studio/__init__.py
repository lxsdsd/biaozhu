"""This file and its contents are licensed under the Apache License 2.0. Please see the included NOTICE for copyright information and LICENSE for a copy of the license.
"""
import importlib.metadata

PACKAGE_CANDIDATES = ('speech-annotation-workbench', 'label-studio')

package_name = PACKAGE_CANDIDATES[-1]
__version__ = '0.0.0'

for candidate in PACKAGE_CANDIDATES:
    try:
        __version__ = importlib.metadata.version(candidate)
        package_name = candidate
        break
    except importlib.metadata.PackageNotFoundError:
        continue

# pypi info
__latest_version__ = None
__current_version_is_outdated__ = False
__latest_version_upload_time__ = None
__latest_version_check_time__ = None
