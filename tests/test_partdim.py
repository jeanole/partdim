import pathlib
import subprocess
import sys

import pytest

import partdim
from partparam import TeilFehler, TextFehler

HERE = pathlib.Path(__file__).parent.parent
BUSH = (HERE / "examples" / "bush.part").read_text(encoding="utf-8")


def test_the_measures_of_the_example():
    b = partdim.lesen(BUSH, {"dn": 25, "b": 5})
    assert {m["name"]: m["wert"] for m in b.masse} == {
        "l": 35, "b": 5, "dc": 54, "d": 34, "da": 44}
    assert [m["art"] for m in b.masse] == ["laenge"] * 2 + ["dia"] * 3
    assert b.hinweis[0] == "Bush DN 25, %%c44 / %%c34 x 35 mm"


def test_a_condition_leaves_a_statement_out():
    assert len(partdim.lesen(BUSH, {"b": 3}).hinweis) == 1


def test_a_refused_input_and_a_wrong_text_are_told_apart():
    with pytest.raises(TeilFehler) as e:
        partdim.lesen(BUSH, {"b": 40})
    assert not isinstance(e.value, TextFehler)
    with pytest.raises(TextFehler, match="Zeile 33: kein Punkt „X“"):
        partdim.lesen(BUSH.replace("dim b: A to C", "dim b: A to X"))


def test_a_name_must_measure_its_value():
    with pytest.raises(TextFehler, match="misst 45, der Wert ist 36"):
        partdim.lesen(BUSH.replace("dim da: dia B", "dim da: dia A"))


def test_the_conformance_cases():
    r = subprocess.run([sys.executable, str(HERE / "conformance" / "run.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("\n") >= 18
