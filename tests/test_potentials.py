"""Values and lifetimes of the wrapped potentials."""

import copy
import gc
import weakref

import numpy as np
import pytest

from pypotlib import cpot

BOX = np.eye(3) * 40.0
POTENTIALS = [cpot.LJPot, cpot.CuH2Pot]


def lennard_jones(r):
    """Energy and radial force of the 12-6 pair with unit well and diameter."""
    return 4.0 * (r**-12 - r**-6), 24.0 * (2.0 * r**-13 - r**-7)


@pytest.mark.parametrize("r", [0.95, 1.5, 3.0, 14.9])
def test_lennard_jones_is_zero_at_the_cutoff(r):
    pos = np.array([[1.0, 2.0, 3.0], [1.0, 2.0, 3.0 + r]])
    energy, forces = cpot.LJPot()(pos, [1, 1], BOX)
    value, force = lennard_jones(r)
    assert energy == pytest.approx(value - lennard_jones(15.0)[0], abs=1e-13)
    expected = np.array([[0.0, 0.0, -force], [0.0, 0.0, force]])
    np.testing.assert_allclose(forces, expected, rtol=1e-13, atol=1e-13)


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
