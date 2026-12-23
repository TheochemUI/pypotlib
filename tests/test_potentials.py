"""Values, input and lifetimes of the wrapped potentials."""

import copy
import gc
import pickle
import subprocess
import sys
import weakref

import numpy as np
import pytest

from pypotlib import cpot

BOX = np.eye(3) * 40.0
POTENTIALS = [cpot.LJPot, cpot.CuH2Pot]


def lennard_jones(r):
    """Energy and radial force of the 12-6 pair with unit well and diameter."""
    return 4.0 * (r**-12 - r**-6), 24.0 * (2.0 * r**-13 - r**-7)


def mixed_atoms():
    """Copper and hydrogen around the points of a grid, 2.6 apart or more."""
    rng = np.random.default_rng(3)
    grid = 3.2 * np.indices((4, 4, 4)).reshape(3, -1).T
    positions = grid + rng.uniform(-0.3, 0.3, grid.shape)
    return positions, rng.choice([1, 29], len(grid)), np.eye(3) * 12.8


def assert_same(result, expected):
    assert result[0] == pytest.approx(expected[0], rel=1e-12)
    np.testing.assert_allclose(result[1], expected[1], rtol=0, atol=1e-11)


@pytest.mark.parametrize("r", [0.95, 1.5, 3.0, 14.9])
def test_lennard_jones_is_zero_at_the_cutoff(r):
    pos = np.array([[1.0, 2.0, 3.0], [1.0, 2.0, 3.0 + r]])
    energy, forces = cpot.LJPot()(pos, [1, 1], BOX)
    value, force = lennard_jones(r)
    assert energy == pytest.approx(value - lennard_jones(15.0)[0], abs=1e-13)
    expected = np.array([[0.0, 0.0, -force], [0.0, 0.0, force]])
    np.testing.assert_allclose(forces, expected, rtol=1e-13, atol=1e-13)


@pytest.mark.parametrize("potential", POTENTIALS)
def test_atoms_may_be_in_any_order(potential):
    positions, numbers, box = mixed_atoms()
    energy, forces = potential()(positions, numbers, box)
    order = np.argsort(numbers)  # hydrogen, then copper
    result = potential()(positions[order], numbers[order], box)
    assert_same(result, (energy, forces[order]))


@pytest.mark.parametrize("potential", POTENTIALS)
def test_atoms_may_be_in_any_cell(potential):
    positions, numbers, box = mixed_atoms()
    cells = np.random.default_rng(5).integers(-3, 4, positions.shape)
    result = potential()(positions + cells @ box, numbers, box)
    assert_same(result, potential()(positions, numbers, box))


@pytest.mark.parametrize("potential", POTENTIALS)
@pytest.mark.parametrize("axis", range(3))
def test_a_length_of_zero_is_a_direction_without_images(potential, axis):
    positions, numbers, box = mixed_atoms()
    periodic = potential()(positions, numbers, box)
    box[axis, axis] = 1000.0
    expected = potential()(positions, numbers, box)
    assert abs(expected[0] - periodic[0]) > 1e-3
    box[axis, axis] = 0.0
    assert_same(potential()(positions, numbers, box), expected)


@pytest.mark.parametrize("potential", POTENTIALS)
def test_the_box_has_right_angles(potential):
    positions, numbers, box = mixed_atoms()
    expected = potential()(positions, numbers, box)
    for i, j in np.ndindex(3, 3):
        tilted = box.copy()
        tilted[i, j] += 1e-12  # what is left of a rotation
        assert_same(potential()(positions, numbers, tilted), expected)
        for value in [-1.0, np.nan, np.inf] + [1e-3] * (i != j):
            tilted[i, j] = value
            with pytest.raises(ValueError, match="right angles"):
                potential()(positions, numbers, tilted)


@pytest.mark.parametrize("potential", POTENTIALS)
def test_every_atom_has_a_position_and_a_number(potential):
    positions, numbers, box = mixed_atoms()
    for columns in positions[:, :2], np.c_[positions, numbers]:
        with pytest.raises(TypeError):
            potential()(columns, numbers, box)
    for other in numbers[1:], np.r_[numbers, 1]:
        with pytest.raises(ValueError, match=f"64 .* {len(other)} atomic"):
            potential()(positions, other, box)
    for value in np.nan, np.inf:
        positions[-1, -1] = value
        with pytest.raises(ValueError, match="not a finite number"):
            potential()(positions, numbers, box)


def error_of_copper_and_hydrogen(tmp_path, *system):
    """Last line that Python writes for a system the potential cannot take.

    The Fortran code would end the process without an error, and the tests with
    it, so that they would pass. It has its own process here.
    """
    system = ", ".join(repr(np.asarray(part).tolist()) for part in system)
    process = subprocess.run(
        [sys.executable, "-"],
        input=f"from pypotlib import cpot\ncpot.CuH2Pot()({system})",
        cwd=tmp_path,  # not where the source tree would be imported
        capture_output=True,
        text=True,
    )
    return process.stderr.splitlines()[-1:]


# The last one puts the atoms on opposite sides of the box.
@pytest.mark.parametrize("shift", [[0, 0, 0], [40, 0, -80], [-1e-17, 0, 0]])
def test_two_atoms_cannot_be_at_the_same_place(tmp_path, shift):
    positions = np.array([[0.0, 2.0, 3.0], [0.0, 2.0, 3.0], [5.0, 5.0, 5.0]])
    positions[1] += shift
    error = error_of_copper_and_hydrogen(tmp_path, positions, [1, 29, 1], BOX)
    assert error == ["ValueError: Two atoms are at the same place"]


def test_copper_and_hydrogen_are_at_most_500_atoms(tmp_path):
    # Two groups that are far apart have the energy of one group twice.
    group = 2.6 * np.indices((5, 5, 10)).reshape(3, -1).T
    numbers = np.where(np.arange(250) % 5 == 0, 1, 29)
    box = np.zeros((3, 3))
    energy, forces = cpot.CuH2Pot()(group, numbers, box)
    positions = np.concatenate([group, group + 100.0])
    result = cpot.CuH2Pot()(positions, np.tile(numbers, 2), box)
    assert_same(result, (2 * energy, np.tile(forces, (2, 1))))

    error = error_of_copper_and_hydrogen(
        tmp_path, np.r_[positions, [[-50.0] * 3]], [*numbers, *numbers, 1], box
    )
    assert error == ["ValueError: The CuH2 potential takes at most 500 atoms"]


@pytest.mark.parametrize("potential", POTENTIALS)
def test_a_new_potential_leaves_freed_memory_alone(potential):
    potential()
    # Arrays of 8 to 128 bytes: one of them reuses the memory of the potential
    # that was created and destroyed above.
    blocks = [np.full(n, 1.0) for n in range(1, 17) for _ in range(64)]
    kept = potential()
    assert all((block == 1.0).all() for block in blocks)
    del kept


@pytest.mark.parametrize("potential", POTENTIALS)
@pytest.mark.parametrize("duplicate", [lambda p: p, copy.copy, copy.deepcopy])
def test_the_cache_lives_as_long_as_the_potential(
    tmp_path, potential, duplicate
):
    cache = cpot.PotentialCache(str(tmp_path / "cache"), True)
    alive = weakref.ref(cache)
    original = potential()
    original.set_cache(cache)
    pot = duplicate(original)
    del cache, original
    gc.collect()
    assert alive() is not None

    system = np.array([[1.0, 2.0, 3.0], [1.0, 2.0, 4.6]]), [29, 1], BOX
    energy, forces = potential()(*system)
    for _ in range(2):  # computed, then read from the cache
        cached = pot(*system)
        assert cached[0] == energy
        np.testing.assert_array_equal(cached[1], forces)

    del pot
    gc.collect()
    assert alive() is None


@pytest.mark.parametrize("potential", POTENTIALS)
def test_a_pickled_potential_has_no_cache(tmp_path, potential):
    cache = cpot.PotentialCache(str(tmp_path / "cache"), True)
    alive = weakref.ref(cache)
    original = potential()
    original.set_cache(cache)
    pot = pickle.loads(pickle.dumps(original))
    del cache, original
    gc.collect()
    assert alive() is None
    assert_same(pot(*mixed_atoms()), potential()(*mixed_atoms()))
