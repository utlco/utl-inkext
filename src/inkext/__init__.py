"""Simple Inkscape extension biolerplate package.

This is basically a rewrite of the python extension framework that ships
with Inkscape. The original excuse for the rewrite is that the Inkscape
framework had odd behavior with document size/viewport/units and broke
some extensions when updating from .92 to 1.0.

This package also includes more boilerplate that makes it easier to
write extensions that do not depend on Inkscape to run, making them
useful for scripting without having to invoke Inkscape, which is expensive.
"""

import importlib.metadata
import os
import sys

__version__ = importlib.metadata.version('utl-inkext')

DEBUG = bool('UTL_DEBUG' in os.environ)

def set_debug(enable: bool = True) -> None:
    global DEBUG  # ruff: ignore[global-statement]
    DEBUG = enable

def debug(*args: Any, **kwargs: Any) -> None:
    """Write a debug msg to stderr.

    Inkscape displays all stderr output in a dialog after the extension runs
    and then continues if there are no exceptions.
    """
    if DEBUG:
        print(*args, file=sys.stderr, **kwargs)  # ruff: ignore[print]
