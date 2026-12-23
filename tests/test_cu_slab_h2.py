"""The scan of hydrogen above a copper slab, and its plot."""

import matplotlib
import numpy as np
import pytest
from ase import Atoms
from ase.build import fcc111

from pypotlib._aux import reshape_data
from pypotlib.systems import cu_slab_h2


@pytest.fixture(params=["hydrogen last", "hydrogen first"])
def atoms(request):
    slab = fcc111("Cu", (6, 6, 2), vacuum=10.0, orthogonal=True)
    molecule = Atoms("H2", positions=[[5.0, 5.0, 15.0], [5.0, 6.0, 15.0]])
    molecule.cell = slab.cell
    last = request.param == "hydrogen last"
    atoms = slab + molecule if last else molecule + slab
    atoms.calc = cu_slab_h2.CuH2PotSlab()
    return atoms


def test_scan_and_plot(atoms, tmp_path):
    before = atoms.copy()
    scan = cu_slab_h2.plt_data(
        atoms,
        hh_range=cu_slab_h2.PltRange(low=0.7, high=1.3),
        h2slab_range=cu_slab_h2.PltRange(low=1.0, high=2.0),
        n_points=cu_slab_h2.PlotPoints(x_npt=3, y_npt=2),
    )
    np.testing.assert_array_equal(atoms.positions, before.positions)

    grid = [(x, y) for y in (1.0, 2.0) for x in (0.7, 1.0, 1.3)]
    np.testing.assert_allclose([(p.x, p.y) for p in scan.pltpts], grid)
    for hydrogen, point in zip(scan.h2pos, scan.pltpts):
        distances = cu_slab_h2.calculate_hh_and_hcu_distances(hydrogen, atoms)
        np.testing.assert_allclose(distances, (point.x, point.y))
        atoms.positions[atoms.numbers == 1] = hydrogen
        assert atoms.get_potential_energy() == pytest.approx(point.energy)

    matplotlib.use("Agg")  # also without a display
    plt = cu_slab_h2.contour_plot(
        scan.pltpts, scatter_points=grid[:2], title="Hydrogen"
    )
    axes = plt.gcf().axes[0]
    assert axes.get_xlim() == pytest.approx((0.7, 1.3))
    assert axes.get_ylim() == pytest.approx((1.0, 2.0))
    assert axes.get_title() == "Hydrogen"
    marked = axes.collections[-1].get_offsets()
    np.testing.assert_allclose(marked, grid[:2])
    plt.savefig(tmp_path / "scan.png")
    plt.close()


def test_a_scan_moves_one_molecule(atoms):
    atoms.numbers[atoms.numbers == 1] = 1, 29
    with pytest.raises(ValueError, match="values to unpack"):
        cu_slab_h2.plt_data(atoms)


def test_a_plot_has_one_row_per_slab_distance():
    points = [
        cu_slab_h2.FuncVal(x, y, x - 10 * y) for y in (1, 2) for x in (3, 4, 5)
    ]
    x, y, energy = reshape_data(points)
    np.testing.assert_array_equal(x, [[3, 4, 5], [3, 4, 5]])
    np.testing.assert_array_equal(y, [[1, 1, 1], [2, 2, 2]])
    np.testing.assert_array_equal(energy, x - 10 * y)
