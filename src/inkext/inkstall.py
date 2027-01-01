#!/usr/bin/env python3
"""Install Inkscape extensions.

This has only been tested on Linux and MacOS,
it may or may not work under Windows WSL.
"""
# ruff: file-ignore[print]

from __future__ import annotations

import argparse
import contextlib
import io
import pathlib
import platform
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import sys
import urllib.request
import zipfile
from typing import TYPE_CHECKING, Any, NoReturn, TextIO

import packaging.requirements

try:
    import tomllib  # python>=3.11
except ImportError:
    import tomli as tomllib

if TYPE_CHECKING:
    import os

import importlib.metadata

try:
    INKEXT_VERSION = importlib.metadata.version('utl-inkext')
except importlib.metadata.PackageNotFoundError:
    INKEXT_VERSION = '?'

__version__ = '0.3.1'

PYTHON = 'python3'

OS_NAME = platform.system().lower()

# Possible locations of the Inkscape executable
_INKSCAPE_BIN = {
    'inkscape',  # default if on PATH, but not exactly secure...
    '/usr/bin/inkscape',
    '/opt/homebrew/bin/inkscape',
    '/Applications/Inkscape.app/Contents/MacOS/inkscape',
    '/usr/local/bin/inkscape',
    '~/.local/bin/inkscape',
    'C:/Program Files/Inkscape/inkscape.exe',
    'C:/Program Files (86)/Inkscape/inkscape.exe',
}

# OS-specific Inkscape config directory guesses
_INKSCAPE_CONF = {
    'linux': '~/.config/inkscape',
    'darwin': (
        '~/Library/Application Support/org.inkscape.Inkscape/config/inkscape'
    ),
    'windows': '~/AppData/Roaming/inkscape',  # ???
    'default': '~/.config/inkscape',
}


INKEXT_DIR = (
    pathlib.Path(_INKSCAPE_CONF[platform.system().lower()]) / 'extensions'
)

INX_DIR = 'inkscape'
VENV_DIR = 'venv'

SH_TEMPLATE = """#!/bin/sh
IS_DEV={is_dev}
EXTNAME={extname}
PYTHON="{venv_path}/bin/python"
INKEXT="{venv_path}/bin/$EXTNAME"

# Create a script with all CLI variables for debugging
if [ $IS_DEV = "True" ]
then
    export DEBUG=True
    DEBUG_SCRIPT="/tmp/$EXTNAME"

    echo "$PYTHON $INKEXT \\\\" > "$DEBUG_SCRIPT"

    # Put all args on separate lines for readability
    for i in "${{@}}"
    do
      printf "%s\\n" "$i" | \\
      sed -E 's/(\\ |\\"|\\(|\\))/\\\\\\1/g ; s/$/ \\\\/' >> "$DEBUG_SCRIPT"
    done
    echo >> "$DEBUG_SCRIPT"
    chmod +x "$DEBUG_SCRIPT"
fi

"$PYTHON" "$INKEXT" "$@"
"""


PYPI_JSON_URL = 'https://pypi.org/pypi/{package}/json'
UTLCO_REPO_URL = 'https://github.com/utlco/{repo}/archive/refs/heads/main.zip'


def exit_error(
    *args: Any, status: int = 1, file: TextIO = sys.stderr, **kwargs: Any
) -> NoReturn:
    """Print an error message and exit."""
    if args:
        print(*args, file=file, **kwargs)
    sys.exit(status)


def inkscape_ext_dir(path: pathlib.Path | None = None) -> pathlib.Path | None:
    """Guess path of Inkscape user extension directory."""
    # Check explicit path if provided.
    if path:
        return path if path.exists() else None

    # Try using Inkscape itself to determine settings root folder
    for bin_path in [
        bp for bp in [shutil.which(loc) for loc in _INKSCAPE_BIN] if bp
    ]:
        with contextlib.suppress(OSError):
            cp = _run(str(bin_path), '--user-data-directory')
            path = pathlib.Path(cp.stdout[:-1]) / 'extensions'  # trim NL
            if path.exists():
                return path

    # Otherwise try the usual suspects for this OS
    test_locations = [_INKSCAPE_CONF.get(OS_NAME), _INKSCAPE_CONF['default']]
    for path_spec in [loc for loc in test_locations if loc]:
        with contextlib.suppress(OSError):
            path = pathlib.Path(path_spec).expanduser()
            if path.exists():
                return path / 'extensions'

    return None


def install_extension(
    ext_path: os.PathLike | str, extension_dir: pathlib.Path
) -> None:
    """Install a utlco Inkscape extension.

    Create a symbolic link to the directory containing the
    extension INX file and shell script in the Inkscape user
    extension directory.
    """
    ext_path = pathlib.Path(ext_path).resolve()
    if not ext_path.exists():
        exit_error(f'Unable to find {ext_path}')
    src_path = ext_path / 'inkscape'
    dst_path = extension_dir / ext_path.name
    _run('ln', '-s', '-i', str(src_path), str(dst_path))


class Info:
    """Verbose terminal output."""

    is_verbose = False
    is_quiet = False

    def __call__(self, *args: Any, **kwargs: Any) -> None:
        """For informational messages."""
        if not self.is_quiet:
            print(*args, **kwargs)

    def verbose(self, *args: Any, **kwargs: Any) -> None:
        """For more verbose terminal output."""
        if not self.is_quiet and self.is_verbose:
            print(*args, **kwargs)


_info = Info()


def main() -> None:  # ruff: ignore[too-many-statements]
    """Inkscape extension installer."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        'root',
        metavar='PATH',
        type=pathlib.Path,
        nargs='?',
        default='.',
        help=(
            'Extension name or project location. Default is current directory.'
        ),
    )
    parser.add_argument(
        '-e',
        '--extensions',
        metavar='PATH',
        type=pathlib.Path,
        default=None,
        help=('Path to Inkscape user extension folder.'),
    )
    parser.add_argument(
        '--uninstall',
        action='store_true',
        help='Uninstall an Inkscape extension and exit.',
    )
    parser.add_argument(
        '-q', '--quiet', action='store_true', help='Suppress terminal output.'
    )
    parser.add_argument(
        '-v',
        '--verbose',
        action='store_true',
        help='More informational output to stdout.',
    )
    parser.add_argument(
        '-d',
        '--dev',
        action='store_true',
        help='Install as dev/debug environment (editable packages)',
    )
    parser.add_argument(
        '--version', action='store_true', help='Show version and exit.'
    )
    options = parser.parse_args()

    if options.version:
        print(
            f'Inkstall version {__version__}, inkext version {INKEXT_VERSION}'
        )
        sys.exit(0)

    extensions_dir = inkscape_ext_dir(options.extensions)
    if not extensions_dir:
        exit_error(
            'Unable to find location of Inkscape user extensions.\n'
            'Try specifying the path using --extensions PATH.'
        )

    # Configure terminal output
    _info.is_verbose = options.verbose
    _info.is_quiet = options.quiet

    # Verify uv is installed
    if not shutil.which('uv'):
        exit_error('uv command is not found.')

    if options.dev:
        # Fetch all related utlco inkscape repositories
        # and install dev extras.
        # Re-sync this repository to get dev depenencies
        # and use editable imports.
        _run('uv', 'sync', '--extra', 'dev', '.')

    # Root can be a git repo or a source zip file/url
    # If it contains 'http://' or 'https://' then it's assumed to be
    # a url, otherwise a simple file.
    # The repo will be downloaded and extracted locally in order to
    # be able to read the pyproject.toml.
    # Note: pip install https://github.com/utlco/utl-geom2d/archive/refs/heads/main.zip
    if options.root.parts and options.root.parts[0] in {'http', 'https'}:
        root_path = _fetch_repo(options.root)
    else:
        root_path = options.root.expanduser().resolve()

    # Get project name and dependencies from pyproject.toml
    pyproj_path = _verify_path(root_path / 'pyproject.toml')
    with pyproj_path.open('rb') as fp:
        data = tomllib.load(fp)
        if 'project' not in data:
            exit_error(f'[project] section is missing in {pyproj_path}')
        proj_name = data['project'].get('name', root_path.name)
        dependencies = data['project'].get('dependencies', [])

    # Location of installed Inkscape extensions for this project root
    inkext_path = pathlib.Path(INKEXT_DIR, proj_name).expanduser().resolve()

    if options.uninstall:
        _uninstall(inkext_path)
        sys.exit()

    _info.verbose(f'Installing from {root_path}')

    if not inkext_path.exists():
        _info.verbose(f'Creating directory {inkext_path}')
        inkext_path.mkdir(parents=True)

    # Get a list of extension INX files to install
    inx_dir = _verify_path(root_path / INX_DIR, is_dir=True)
    inx_files = list(inx_dir.glob('*.inx'))
    if not inx_files:
        _info.verbose(f'No INX files found in {inx_dir}')
        _info('Nothing to install.')
        sys.exit()

    try:
        _install_all(
            root_path, inx_files, inkext_path, dependencies, options.dev
        )
    except subprocess.CalledProcessError as e:
        if e.stdout:
            _info.verbose(e.stdout)
        exit_error(e.stderr)


def _install_all(
    root_path: pathlib.Path,
    inx_files: list[pathlib.Path],
    inkext_path: pathlib.Path,
    dependencies: list[str],
    is_dev: bool,
) -> None:
    """Install extensions and create virtualenv."""
    # Create a virtualenv and install dependencies
    venv_path = inkext_path / VENV_DIR
    _create_venv(venv_path)

    _install_dependencies(root_path, venv_path, dependencies, is_dev=is_dev)

    for inx_path in inx_files:
        _info.verbose(f'Installing {inx_path.stem} to {inkext_path}')
        _install_ext(inx_path, inkext_path, venv_path, is_dev=is_dev)


def _install_ext(
    inx_path: pathlib.Path,
    inkext_path: pathlib.Path,
    venv_path: pathlib.Path,
    is_dev: bool = False,
) -> None:
    """Install the extension."""
    dest_path = inkext_path / inx_path.name

    # Create a shell stub to execute the venv python stub.
    shtub_path = dest_path.with_suffix('.sh')
    _info.verbose(f'Creating extension shell script {shtub_path}')
    with shtub_path.open('w', encoding='utf-8') as f:
        f.write(
            SH_TEMPLATE.format(
                extname=inx_path.stem, venv_path=venv_path, is_dev=is_dev
            )
        )
    shtub_path.chmod(0o775)

    if dest_path.exists():
        _info.verbose(f'Removing existing shell script {dest_path}')
        dest_path.unlink()

    if is_dev:
        _info.verbose('Creating link to shell script.')
        _run('ln', '-s', str(inx_path), str(dest_path))
    else:
        _info.verbose(f'Copying shell script to {dest_path}')
        shutil.copyfile(inx_path, dest_path)


def _uninstall(inkext_path: pathlib.Path) -> None:
    if inkext_path.exists():
        _info(f'Removing {inkext_path}')
        shutil.rmtree(str(inkext_path), ignore_errors=True)
    else:
        _info.verbose(f'{inkext_path} does not exist.')
        _info('Nothing to uninstall.')


def _verify_path(path: pathlib.Path, is_dir: bool = False) -> pathlib.Path:
    """Create a path and verify that it exists and is of the correct type."""
    if not path.exists():
        exit_error(f'Unable to find {path}.')
    if path.is_dir() != is_dir:
        ftype = 'directory' if is_dir else 'file'
        exit_error(f'{path} is not a {ftype}.')
    return path


def _run(*args: str) -> subprocess.CompletedProcess:
    """Run a shell command."""
    _info.verbose(*args)
    cp = subprocess.run(args, capture_output=True, check=True, encoding='utf-8')  # ruff: ignore[subprocess-without-shell-equals-true]
    if cp.stdout:
        _info.verbose(cp.stdout)
    if cp.stderr:
        _info(cp.stderr)
    return cp


def _fetch_repo(path: pathlib.Path) -> pathlib.Path:
    """Fetch a repo and return a path to the extracted or cloned archive."""
    repo_path = pathlib.Path('.', path.stem)  # default path to repo
    _info.verbose(f'Fetching repo {path} to {repo_path}')
    if path.suffix == '.git':
        # Clone the repo in the current directory
        _run('git', 'clone', '--depth=1', str(path))
    elif path.suffix == '.zip':
        with (
            urllib.request.urlopen(str(path)) as resp,  # ruff: ignore[suspicious-url-open-usage]
            zipfile.ZipFile(io.BytesIO(resp.read())) as archive,
        ):
            # The root directory should be the first name in the archive.
            repo_path = pathlib.Path('.', archive.namelist()[0])
            _info.verbose(f'Extracting repo to {repo_path}')
            archive.extractall('.')
    else:
        exit_error('Unrecognized file extension.')

    return repo_path


def _create_venv(venv_path: pathlib.Path) -> None:
    """Create a virtualenv in extension location."""
    if not venv_path.exists():
        _info(f'Creating virtualenv {venv_path}')
        _run(PYTHON, '-m', 'venv', str(venv_path))
    else:
        _info.verbose(f'Virtualenv at {venv_path} already exists.')


def _install_dependencies(
    root_path: pathlib.Path,
    venv_path: pathlib.Path,
    dependencies: list[str],
    is_dev: bool = False,
) -> None:
    """Install dependencies/requirements."""
    venv_python = str(venv_path / 'bin' / 'python')
    pip_args = [venv_python, '-m', 'pip', 'install', '-q']
    _info.verbose('Installing dependencies...')

    # Install any local packages as editable if they
    # exist in the parent directory.
    if is_dev:
        _info.verbose('Installing dev dependencies...')
        # Install the main package as editable
        _run(*pip_args, '--no-dependencies', '-e', str(root_path))
        for dep in dependencies:
            proj_name = packaging.requirements.Requirement(dep).name
            _info.verbose('Requirement:', proj_name)
            if proj_name.startswith('utl-'):
                proj_path = root_path.parent / proj_name
                _info.verbose(f'Installing editable package from {proj_path}')
                # Install any utlco dependencies as editable.
                # This assumes the project paths are sibling.
                if not proj_path.exists():
                    exit_error(f'Cannot find project source path {proj_path}')
                _run(*pip_args, '-e', str(proj_path))
            else:
                _run(*pip_args, dep)
    else:
        _run(*pip_args, str(root_path))


if __name__ == '__main__':
    main()
