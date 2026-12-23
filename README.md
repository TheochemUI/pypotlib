# `pypotlib` [![Contributor Covenant](https://img.shields.io/badge/Contributor%20Covenant-2.1-4baaaa.svg)](https://github.com/TheochemUI/pypotlib/blob/main/CODE_OF_CONDUCT.md) ![Builds](https://github.com/TheochemUI/pypotlib/actions/workflows/build_test.yml/badge.svg) ![Wheels](https://github.com/TheochemUI/pypotlib/actions/workflows/build_wheels.yml/badge.svg)

Python bindings and ASE adapters for `potlib`.

## Details

The library consists of thin wrappers to `potlib` under `cpot` and a
`PyPotLibCalc` class which is an `ase` calculator under `ase_adapters`.
`systems` holds calculators for particular systems: `systems.cu_slab_h2` has
`CuH2PotSlab` for hydrogen on a copper slab, with functions that scan and plot
its energy.

## Installation

This is [on PyPI](https://pypi.org/project/pypotlib), with wheels, so usage is simply:

```bash
pip install pypotlib
```

There are wheels for Linux (x86_64 and aarch64) and for macOS 15 or later.
Users are advised to not try to build from source, since the underlying `potlib`
code includes `fortran` and `cpp` dependencies which can be slightly tricky to
work with.

### Local Development

The easiest way is to use the `pixi` environment. The tests use the installed
package, so build a wheel and install it first:

```bash
pixi s -e with-ase
pdm build
# The installer does not replace a build that is already installed
rm -rf "$CONDA_PREFIX"/lib/python3*/site-packages/pypotlib*
python -m installer dist/*.whl
pytest tests
```

### Production

As such, due to the compiled extensions and what not, `cibuildwheel` is used to
generate `macos` and `linux` wheels. They contain RocksDB, which
`wheel_tools/build_rocksdb.sh` builds first. Locally this may be emulated (on
`linux`) by:

```bash
cibuildwheel --output-dir wheelhouse --platform linux
```

A tag of the version in `meson.build`, such as `v0.0.13`, uploads the wheels and
the source distribution to PyPI.

## Usage examples

The simplest usage is just:

```python
import pypotlib as ppl
import numpy as np
ljpot = ppl.cpot.LJPot()
pos = np.array([1, 2, 3, 1.2, 2.3, 3.6]).reshape(-1, 3)
atm_types = [0, 0]
cell_dim = np.eye(3)*50
print(ljpot(pos, atm_types, cell_dim))
```

The arguments are the positions with one row per atom, the atomic numbers, and
the [box](#boxes-and-periodic-images). The result is the energy and the forces.
`LJPot` is the 12-6 potential with a well depth and a diameter of 1 for every
element. `CuH2Pot` takes up to 500 atoms of copper and hydrogen, in Å and eV.

For using the ASE calculator we need an instantiated class.

```python
from ase import Atoms
from pypotlib import cpot
from pypotlib.ase_adapters import PyPotLibCalc
atoms = Atoms(symbols=['Cu', 'H'], positions=[[0, 0, 0], [0.5, 0.5, 0.5]])
calc = PyPotLibCalc(cpot.CuH2Pot())
atoms.calc = calc
print(atoms.get_potential_energy())
print(atoms.get_forces())
```

To run an NEB with this, consider the following toy example:

```python
from ase import Atoms
from ase.mep import NEB
from ase.optimize import BFGS

from pypotlib import cpot
from pypotlib.ase_adapters import PyPotLibCalc

atoms_initial = Atoms(symbols=['H', 'H'], positions=[(0, 0, 0), (0, 0, 1)])
atoms_final = Atoms(symbols=['H', 'H'], positions=[(0, 0, 2), (0, 0, 3)])

images = [atoms_initial]
images += [atoms_initial.copy() for idx in range(3)]
images += [atoms_final]

for image in images:
    image.calc = PyPotLibCalc(cpot.LJPot())

neb = NEB(images)
neb.interpolate(method = 'idpp')
optimizer = BFGS(neb)
optimizer.run(fmax=0.04)
```

### Boxes and periodic images

A box has right angles, with its three lengths on the diagonal. Every direction
is periodic, except for one with a length of zero. The calculators for ASE pass
on the cell of the atoms and do not read `pbc`, so atoms without a cell have no
periodic images.

Two atoms only interact through their nearest images. The energy is therefore
right when each length is at least twice the cutoff, which is 15 for `LJPot` and
6.1 Å for `CuH2Pot`. A shorter length gives no error.

### Hydrogen on a copper slab

`CuH2PotSlab` is the CuH2 potential with energies measured from a chosen zero.
The default is the zero for the slab of this example, with the molecule 5 Å
above it. Another slab needs its own, as `e_zero`. Run the example in the
directory `.nb` of this repository, which has the structure:

```python
from ase.io import read
from pypotlib.systems import cu_slab_h2 as cuh2slab

atoms = read("data/cuh2/min1_0Cu.con")
atoms.calc = cuh2slab.CuH2PotSlab()
print(atoms.get_potential_energy())
```

`plt_data` moves the molecule over a grid of H-H and slab distances, and
`contour_plot` draws the energies:

```python
scan = cuh2slab.plt_data(atoms, n_points=cuh2slab.PlotPoints(x_npt=20, y_npt=20))
plt = cuh2slab.contour_plot(scan.pltpts)
plt.savefig("cuh2.png")
```

## Caching runs

`pypotlib` supports persistent caching via RocksDB. This allows energy and force
evaluations to be stored and retrieved, significantly speeding up repeated
calculations on identical configurations. One process at a time can open a
cache. A second one prints a message and computes everything itself.

```python
import pypotlib.cpot as cpot
import numpy as np

# 1. Initialize the cache with a directory path
# This will create a RocksDB database at the specified location.
cache = cpot.PotentialCache("/tmp/my_pot_cache", create_if_missing=True)

# 2. Create the potential and link the cache
lj = cpot.LJPot()
lj.set_cache(cache)

# 3. Use as normal
pos = np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]])
types = [1, 1]
box = np.eye(3) * 40.0

# First call: Computes and stores result in DB
e1, f1 = lj(pos, types, box)

# Second call (same inputs): Retrieves result from DB (Instant)
e2, f2 = lj(pos, types, box)
```

### ASE Caching

The ASE calculator provides more sophisticated caching, with the internal checks
for equivalent structures further reducing calls to the underlying compiled
code.

```python
from ase import Atoms
from pypotlib import cpot
from pypotlib.ase_adapters import PyPotLibCalc

# Setup Potential with Cache
cache = cpot.PotentialCache("ase_cache_db")
pot = cpot.CuH2Pot()
pot.set_cache(cache)

# Create Calculator
atoms = Atoms(symbols=["Cu", "H"], positions=[[0, 0, 0], [0.5, 0.5, 0.5]])
calc = PyPotLibCalc(pot)
atoms.calc = calc

print(atoms.get_potential_energy())
print(atoms.get_forces())
```

### NEB Example with Benchmarking

Here an NEB optimization runs twice. The first run performs the calculations and
populates the RocksDB database. The second run, performing the exact same
optimization, hits the cache for every step. The gain depends on the cost of the
potential. It is small for the two atoms here, while a call for the 218 atoms of
the copper slab above takes 1.2 ms, and reading its result 0.02 ms.

```python
import time
import shutil
from ase import Atoms
from ase.mep import NEB
from ase.optimize import BFGS
from pypotlib import cpot
from pypotlib.ase_adapters import PyPotLibCalc

# Setup a persistent cache
cache_path = "/tmp/neb_demo_cache"
# Clear previous cache to ensure a "cold" start for demonstration
shutil.rmtree(cache_path, ignore_errors=True)
cache = cpot.PotentialCache(cache_path, create_if_missing=True)


def setup_neb_images():
    """Helper to create fresh images for the NEB."""
    atoms_initial = Atoms(symbols=["H", "H"], positions=[(0, 0, 0), (0, 0, 1)])
    atoms_final = Atoms(symbols=["H", "H"], positions=[(0, 0, 2), (0, 0, 3)])

    images = [atoms_initial]
    images += [atoms_initial.copy() for _ in range(3)]
    images += [atoms_final]

    # Attach calculators with the SHARED cache
    for image in images:
        pot = cpot.LJPot()
        pot.set_cache(cache)  # All images share the same DB
        image.calc = PyPotLibCalc(pot)

    return images


# --- Run 1: Cold Cache (Calculates & Writes) ---
print("Starting Run 1 (Cold Cache)...")
images_1 = setup_neb_images()
neb_1 = NEB(images_1)
neb_1.interpolate(method="idpp")
opt_1 = BFGS(neb_1)

start_1 = time.time()
opt_1.run(fmax=0.04)
duration_1 = time.time() - start_1
print(f"Run 1 finished in {duration_1:.4f} seconds.")

# --- Run 2: Warm Cache (Reads only) ---
print("\nStarting Run 2 (Warm Cache)...")
images_2 = setup_neb_images()  # Re-create identical initial state
neb_2 = NEB(images_2)
neb_2.interpolate(method="idpp")
opt_2 = BFGS(neb_2)

start_2 = time.time()
opt_2.run(fmax=0.04)
duration_2 = time.time() - start_2
print(f"Run 2 finished in {duration_2:.4f} seconds.")

# --- Results ---
speedup = duration_1 / duration_2 if duration_2 > 0 else 0
print(f"\nSpeedup factor: {speedup:.1f}x")
```

# Contributions

All contributions are welcome, this includes code and documentation
contributions but also questions or other clarifications. Note that we expect
all contributors to follow our [Code of
Conduct](https://github.com/TheochemUI/pypotlib/blob/main/CODE_OF_CONDUCT.md).

# License

[MIT](https://github.com/TheochemUI/pypotlib/blob/main/LICENSE).
