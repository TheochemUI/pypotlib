"""The calculators for ASE hand the atoms to the potentials as they are."""

import pytest
from ase import Atoms

from pypotlib import cpot
from pypotlib.ase_adapters import PyPotLibCalc
from pypotlib.systems import cu_slab_h2


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    "calculator",
    [lambda: PyPotLibCalc(cpot.CuH2Pot()), cu_slab_h2.CuH2PotSlab],
    ids=["PyPotLibCalc", "CuH2PotSlab"],
)
def test_atoms_without_a_cell_have_no_periodic_images(calculator):
    atoms = Atoms("CuH", positions=[[0.0, 0.0, 0.0], [0.0, 0.0, 1.6]])
    atoms.calc = calculator()
    bonded = atoms.get_potential_energy()
    atoms.positions[1, 2] = 50.0
    apart = atoms.get_potential_energy()
    assert bonded < apart
    # The distance would be 1.6 in a periodic box of 100, for example.
    atoms.positions[1, 2] = 98.4
    assert atoms.get_potential_energy() == apart
