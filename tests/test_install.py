"""The installed package has every module of the source tree, and each imports."""

import ast
import importlib
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from ase import Atoms

import pypotlib
from pypotlib.systems import cu_slab_h2

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # a dependency of pytest there

ROOT = Path(__file__).parents[1]
INSTALLED = Path(pypotlib.__file__).parent
SOURCES = sorted(p.relative_to(ROOT) for p in (ROOT / "pypotlib").rglob("*.py"))


def in_standard_library(name):
    """Without the site packages, only the standard library can be imported."""
    command = [sys.executable, "-I", "-S", "-c", f"import {name}"]
    return subprocess.run(command, stderr=subprocess.DEVNULL).returncode == 0


def imported_packages(source):
    """Top-level packages imported by a module."""
    for node in ast.walk(ast.parse((ROOT / source).read_text())):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module]
        else:
            continue
        yield from {n.split(".")[0] for n in names}


def test_the_tests_use_the_installed_package():
    assert INSTALLED != ROOT / "pypotlib"


@pytest.mark.parametrize("source", SOURCES, ids=str)
def test_every_source_file_is_installed(source):
    installed = INSTALLED.parent / source
    assert installed.read_bytes() == (ROOT / source).read_bytes()


@pytest.mark.parametrize("source", SOURCES, ids=str)
def test_every_public_name_exists(source):
    parts = source.with_suffix("").parts
    name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
    module = importlib.import_module(name)
    assert module.__file__ == str(INSTALLED.parent / source)
    for public in getattr(module, "__all__", []):
        assert hasattr(module, public)


def test_the_dependencies_are_the_imported_packages():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    declared = {re.match(r"[\w.-]+", d)[0] for d in project["dependencies"]}
    imported = {
        name for source in SOURCES for name in imported_packages(source)
    }
    imported.remove("pypotlib")
    assert declared == {n for n in imported if not in_standard_library(n)}


def test_slab_calculator_subtracts_the_zero_of_energy():
    atoms = Atoms(
        "Cu2H2",
        positions=[
            [0.63940268750835, 0.90484742551374, 6.97516498544584],
            [3.19652040936288, 0.90417430354811, 6.97547796369474],
            [8.98363230369760, 9.94703496017833, 7.83556854923689],
            [7.64080177576300, 9.94703114803832, 7.83556986121272],
        ],
        cell=[15.345599999999999, 21.702000000000002, 100.0],
        pbc=True,
    )
    zero = cu_slab_h2.FuncVal(x=0.0, y=0.0, energy=-2.0)
    atoms.calc = cu_slab_h2.CuH2PotSlab(e_zero=zero)
    # Energy and x forces of the same configuration in the C++ tests of potlib,
    # where the bound is 1e-6 as well.
    expected = -2.7114096242662238 - zero.energy
    assert atoms.get_potential_energy() == pytest.approx(expected, abs=1e-6)
    np.testing.assert_allclose(
        atoms.get_forces()[:, 0],
        [
            1.4919411183978113,
            -1.4919411183978113,
            -4.9118653085630006,
            4.9118653085630006,
        ],
        rtol=0,
        atol=1e-6,
    )
