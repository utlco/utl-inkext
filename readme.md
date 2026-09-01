# inkext

- Documentation: [https://utlco.github.io/utl-inkext](https://utlco.github.io/utl-inkext)
- Repository: [https://github.com/utlco/utl-inkext](https://github.com/utlco/utl-inkext)
- License: LGPL v3
- Python: 3.10+

Simple python extension biolerplate package for Inkscape 1.2+.

This is basically a rewrite of the original python extension framework that
shipped with Inkscape 0.91.
The original excuse for the rewrite was that the Inkscape
framework (at the time) was poorly documented,
was missing a lot of functionality that I needed,
had odd behavior with regards to document size/viewport/units,
was python2.7 only, and broke some extensions (mainly my own) when updating
from .91 to .92 and then again to 1.x.
Also, the Inkscape python extension framework made it difficult/impossible
to use third party dependencies that Inkscape does not already provide.

The current Inkscape Python package
`inkex <https://inkscape.gitlab.io/extensions/documentation/>`_
is much more complete now and probably should be used
instead of this for new extensions.

However, this package does include some extras:

- More boilerplate that makes writing extensions a bit easier.
- Allows extensions to run as command line tools without having to install
  Inkscape. There are no dependencies on any Inkscape packages.
- A simple SVG/CSS library that does not require Inkscape.
- Includes a simple installer for Inkscape extensions that
  depend on this package and are setup to use uv.
  It creates virtualenvs, the correct python versions, and
  installs all dependencies.
  This makes it possible for extensions to import arbitrary
  third party packages.
  The installer makes it very easy to deploy extensions, especially
  during development using editable packages.


Installation
------------

This package depends on 
[uv](https://docs.astral.sh/uv/getting-started/installation/>)
for installation.

First create a folder to contain this package and any others that
might be required:

.. code::

    mkdir utlco
    cd utlco


Clone the repository:

.. code::

    git clone git@github.com:utlco/utl-inkext.git
    cd utl-inkext
    uv sync


To install all utlco Inkscape extensions:

.. code::

    uv run inkstall

This will clone the extension repositories and make them visible to Inkscape.

