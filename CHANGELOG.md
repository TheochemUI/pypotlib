# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the versions follow [Semantic Versioning](https://semver.org/). The changes
before 0.1.0 are only in the history of the repository.

<!-- towncrier release notes start -->

## [0.1.0](https://github.com/TheochemUI/pypotlib/tree/v0.1.0) - 2026-12-23

### Added

- A potential has the property `type`, and `PyPotLibCalc` passes keyword arguments on to the `Calculator` of ASE.
- `LJPot` can be copied and pickled, like `CuH2Pot`. A copy uses the cache of the original, and a potential from a pickle has none.
- `cpot.PotentialCache` keeps energies and forces on disk, with RocksDB. A potential uses it after `set_cache`, also inside of a calculator for ASE.
- `systems.cu_slab_h2` has `calculate_hh_and_hcu_distances`, which gives the length of a hydrogen molecule and its height above the slab. `contour_plot` takes points to mark and a title.

### Changed

- A box length of zero is a direction without periodic images, in `LJPot` as well. The calculators for ASE no longer put atoms without a cell in a box of 100 Å.
- Python 3.9 or later is needed. The previous version still took Python 3.8.
- The module `pypotlib.aux` has the private name `pypotlib._aux`, because Windows does not allow `aux` as the name of a file.
- The wheels contain RocksDB. They are for Linux on x86_64 (glibc 2.27 or musl 1.2, or later) and aarch64 (glibc 2.27 or later), and for macOS 15 or later on Apple silicon and Intel.
- `plt_data` moves a copy of the atoms, and its default range of H-H distances ends at 3.8 Å instead of 3 Å. `contour_plot` uses the colour map `batlow`.

### Fixed

- Creating a potential after another one was destroyed no longer writes to freed memory, and a potential keeps its cache alive.
- Input that a potential cannot take raises an error: positions without three columns or with a number that is not finite, too few or too many atomic numbers, a box without right angles, and for `CuH2Pot` more than 500 atoms or two atoms at the same place. Before, the energy was wrong or Python ended.
- The Lennard-Jones energy is zero at the cutoff. It was shifted by an uninitialised number for every pair.
- `CuH2Pot` takes copper and hydrogen in any order, and atoms in any periodic cell. Its energy was wrong when a hydrogen atom came before a copper atom, or when an atom was several box lengths away.
- `pip install` brings the packages that the modules import, and the package builds with RocksDB 11.
- `pypotlib.systems` is installed as a package, and every name in the `__all__` of `cu_slab_h2` exists.
- `set_slab_dist` and `plt_data` find the hydrogen atoms anywhere in the structure. Before, they moved copper atoms when the hydrogen atoms did not come last.
