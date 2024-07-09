import pytest

from vaxadium.utils.sample import (
    convert_formula_to_mass_fractions,
    convert_mass_fractions_to_formula,
)


@pytest.mark.parametrize(
    "formula,atoms,fractions",
    [
        ("Pb", ["Pb"], [1.0]),
        ("C", ["C"], [1.0]),
        ("WO", ["W", "O"], [0.920, 0.08]),
        ("WO", ["O", "W"], [0.08, 0.920]),
        ("CH12", ["C", "H"], [0.498, 0.502]),
    ],
)
def test_convert_formula_to_mass_fractions(formula, atoms, fractions):
    result_atoms, result_fractions = convert_formula_to_mass_fractions(formula)
    assert set(atoms) == set(result_atoms)
    expected = {k: v for k, v in zip(atoms, fractions)}
    results = {k: v for k, v in zip(result_atoms, result_fractions)}

    assert expected == pytest.approx(results, 1e-3)


@pytest.mark.parametrize(
    "formula,atoms,fractions",
    [
        ({"Pb1.00000"}, ["Pb"], [1.0]),
        ({"C1.00000"}, ["C"], [1.0]),
        (
            {"W1.00000", "O1.00000"},
            ["W", "O"],
            [0.9199405521444763, 0.0800594478555237],
        ),
        (
            {"W1.00000", "O1.00000"},
            ["O", "W"],
            [0.0800594478555237, 0.9199405521444763],
        ),
        ({"C1.00000", "H12.00000"}, ["C", "H"], [0.49828663408644, 0.5017133659135601]),
    ],
)
def test_convert_mass_fractions_to_formula(formula, atoms, fractions):
    result = convert_mass_fractions_to_formula(atoms, fractions)

    assert set(result) == formula
