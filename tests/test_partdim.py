import json
import pathlib
import re
import shlex
import subprocess
import sys

import pytest

import partdim
import partdim_cli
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


PAGES = [HERE / "README.md", HERE / "SPEC.md", *(HERE / "docs").glob("*.md")]
EXAMPLES = [(p.name, m[1]) for p in PAGES for m in
            re.finditer(r"^```\n(part .*?)^```$", p.read_text("utf-8"),
                        re.M | re.S)]


@pytest.mark.parametrize("page, text", EXAMPLES,
                         ids=[f"{p}-{t.split(chr(34))[1]}" for p, t in EXAMPLES])
def test_every_example_in_the_pages_reads(page, text):
    b = partdim.lesen(text)
    assert b.masse
    for f in partdim.partparam.felder(text):
        for wahl in f.get("wahl") or []:
            assert partdim.lesen(text, {f["name"]: wahl}).masse


def test_the_readme_shows_the_example_and_its_output(capsys):
    readme = (HERE / "README.md").read_text("utf-8")
    block = re.search(r"^```\n(dim \{.*?)^```$", readme, re.M | re.S)[1]
    assert re.sub(r"\s+", " ", block) in re.sub(r"\s+", " ", BUSH)
    command = re.search(r"^partdim (examples.*)$", readme, re.M)[1]
    file, *rest = shlex.split(command)
    assert partdim_cli.main([str(HERE / file), *rest]) == 0
    shown = re.search(r"^```text\n(l .*?)^```$", readme, re.M | re.S)[1]
    assert capsys.readouterr().out == shown


def test_the_command_gives_data_or_the_reason(tmp_path, capsys):
    f = str(HERE / "examples" / "bush.part")
    assert partdim_cli.main([f, "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["dimensions"][0] == {
        "name": "l", "kind": "length", "value": 30, "side": "below",
        "points": [[22.5, 0], [18, 30]], "text": ""}
    assert partdim_cli.main([f, "--set", "b=40"]) == 1
    assert "does not fit" in capsys.readouterr().err
    assert partdim_cli.main([str(tmp_path / "none.part")]) == 1


def test_the_links_between_the_pages_lead_somewhere():
    def anchors(p):
        return {re.sub(r"[^\w -]", "", h.lower()).strip().replace(" ", "-")
                for h in re.findall(r"^#+ (.+)$", p.read_text("utf-8"), re.M)}
    for page in PAGES:
        for ziel in re.findall(r"\]\(([^)]+)\)", page.read_text("utf-8")):
            if ziel.startswith("http"):
                continue
            file, _, anchor = ziel.partition("#")
            p = (page.parent / file).resolve() if file else page
            assert p.exists(), f"{page.name}: {ziel}"
            assert not anchor or anchor in anchors(p), f"{page.name}: {ziel}"
