# Security Policy

## Reporting a vulnerability

Email the maintainer at [rgoswami@ieee.org](mailto:rgoswami@ieee.org) with a
description, a way to reproduce the problem, the affected version or commit, and
the expected impact. Do not open a public issue for security matters.

## Supported versions

Security fixes land on `main` and ship in the next `vX.Y.Z` tag, which uploads
the package to PyPI. Upgrade to the latest version before reporting.

## Scope

In scope: the Python modules, the extension module `cpot`, for example input
that makes it read or write outside its arrays or that ends Python, and the
libraries inside the wheels, such as RocksDB.

Out of scope: a cache that somebody else wrote. A `PotentialCache` trusts its
entries, so open only your own. Defects of ASE, NumPy or Matplotlib belong to
those projects.
