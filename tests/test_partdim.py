import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import time

import pytest

import partdim
import partdim_cli
from partdim import TeilFehler, TextFehler
from partdim_partdown import MAX_TEXT, values

HERE = pathlib.Path(__file__).parent.parent
EXAMPLES = HERE / "examples"
BUSH = (EXAMPLES / "bush.dim").read_text(encoding="utf-8")
PART = (EXAMPLES / "bush.part").read_text(encoding="utf-8")
NUMBERS = {"d": 27.2, "da": 36, "dc": 45, "b": 6, "l": 30}


# --------------------------------------------------------- the drawing


def test_the_measures_of_the_example():
    b = partdim.lesen(BUSH, {**NUMBERS, "l": 35, "b": 5})
    assert {m["name"]: m["wert"] for m in b.masse} == {
        "l": 35, "b": 5, "dc": 45, "d": 27.2, "da": 36}
    assert [m["art"] for m in b.masse] == ["laenge"] * 2 + ["dia"] * 3
    assert b.hinweis[0] == "Bush %%c36 / %%c27.2 x 35 mm"


def test_a_condition_leaves_a_statement_out():
    assert len(partdim.lesen(BUSH, {**NUMBERS, "b": 3}).hinweis) == 1


def test_a_wrong_text_names_its_line():
    with pytest.raises(TextFehler, match="Zeile 9: kein Punkt „X“"):
        partdim.lesen(BUSH.replace("dim b: A to C", "dim b: A to X"), NUMBERS)
    with pytest.raises(TextFehler, match="Zeile 3: „dc“ ist nicht bekannt"):
        partdim.lesen(BUSH, {"d": 1})


def test_a_name_must_measure_its_value():
    with pytest.raises(TextFehler, match="misst 45, der Wert ist 36"):
        partdim.lesen(BUSH.replace("dim da: dia B", "dim da: dia A"), NUMBERS)


def test_a_name_is_the_same_in_either_case():
    text = "partdim 0.1\npoint A = [5, 0]\npoint B = [5, 30]\n"
    with pytest.raises(TextFehler, match="„L“ misst 30, der Wert ist 31"):
        partdim.lesen(text + "dim L: A to B below", {"l": 31})
    assert partdim.lesen(text + "dim L: A to B below", {"l": 30}).masse
    both = {"d": 8, "D": 10}
    b = partdim.lesen(text + "dim D: dia A left", both,
                      toleranzen={"d": {"fit": "H7"}})
    assert "toleranz" not in b.masse[0] and "„d“" in b.warnungen[0]
    with pytest.raises(TextFehler, match="misst 10, der Wert ist 8"):
        partdim.lesen(text + "dim d: dia A left", both)
    with pytest.raises(TextFehler, match="da oder dA"):
        partdim.lesen(text + "dim DA: dia A left", {"da": 10, "dA": 8})


def test_a_binding_that_was_not_read_warns_in_either_case():
    v = values('partdown 2\npart "P" {\nlet l = [1, 2]\n}\n')[0]
    b = partdim.lesen("partdim 0.1\npoint A = [5, 0]\npoint B = [5, 30]\n"
                      "dim L: A to B below", v)
    assert len(b.warnungen) == 1 and "nicht geprüft" in b.warnungen[0]


def test_the_list_does_not_round_a_long_size(tmp_path, capsys):
    (tmp_path / "x.dim").write_text(
        "partdim 0.1\npoint A = [5, 0]\npoint B = [5, l]\n"
        "dim l: A to B below")
    (tmp_path / "x.json").write_text('{"values": {"l": 1234.5678}}')
    assert partdim_cli.main([str(tmp_path / "x.dim")]) == 0
    assert "1234.5678" in capsys.readouterr().out


@pytest.mark.parametrize("value", [
    float("nan"), float("inf"), "30", "", True, None, [30], 10**400])
def test_a_dimension_cannot_measure_what_is_no_number(value):
    text = "partdim 0.1\npoint A = [5, 0]\npoint B = [5, 30]\n"
    with pytest.raises(TextFehler, match="Zeile 4: das Maß „l“ .*keine Zahl"):
        partdim.lesen(text + "dim l: A to B below", {"l": value})
    assert partdim.lesen(text + "dim x: A to B below", {"l": value}).masse


@pytest.mark.parametrize("first", ["", "partdim 9.0\n", "partdown 2\n",
                                   "dim {\n"])
def test_the_first_line_names_the_version(first):
    with pytest.raises(TextFehler, match="beginnt mit „partdim 0.1“"):
        partdim.lesen(first + "point A = [1, 0]\n")


def test_points_may_come_with_the_values():
    b = partdim.lesen("partdim 0.1\ndim d: dia I right", {"d": 20},
                      {"I": [10, 50]})
    assert b.masse[0]["wert"] == 20


def test_the_dimension_of_the_same_name_carries_the_tolerance():
    b = partdim.lesen(BUSH, NUMBERS, toleranzen={
        "d": {"fit": "H7"}, "l": {"plus": 0, "minus": 0.1},
        "seat": {"fit": "h6"}})
    assert {m["name"]: partdim_cli.tolerance(m.get("toleranz"))
            for m in b.masse} == {
        "l": "+0/-0.1", "b": "", "dc": "", "d": "H7", "da": ""}
    assert len(b.warnungen) == 1 and "„seat“" in b.warnungen[0]


@pytest.mark.parametrize("t", [{"fit": "seven"}, {"plus": 1}, "H7", {},
                               {"plus": 0, "minus": 0}])
def test_a_wrong_tolerance_is_refused(t):
    with pytest.raises(TeilFehler, match="Toleranz „d“"):
        partdim.lesen(BUSH, NUMBERS, toleranzen={"d": t})


@pytest.mark.parametrize("bad", [
    "__import__('os')", "d.real", "d ** 2", "[1][0]", "(lambda: 1)()",
    "d if", "1e999", "open(d)"])
def test_an_expression_only_calculates(bad):
    with pytest.raises(TextFehler):
        partdim.lesen(f"partdim 0.1\npoint A = [{bad}, 0]", NUMBERS)


# --------------------------------------------- values of a Partdown part


def part(body):
    return values('partdown 2\npart "P" {\n' + body + "\n}\n")


def test_the_values_of_the_part():
    v, tolerances, warnings = values(PART, {"l": 60})
    assert v == {**NUMBERS, "l": 60}
    assert tolerances == {"d": {"fit": "H7"}} and not warnings


@pytest.mark.parametrize("text, value", [
    ("4\n  + 3", 7), ("4 let b = 2", 4), ("\n 4", 4), ("4mm", 4),
    ("1 cm + 2", 12), ("4 * 1 mm\n - 1", 3), ("90 deg / 1 deg", 90),
    ("min(4,\n 5) // of two", 4), ("-(2 + 1) * 2", -6), ("0.012 m", 12),
    ("atan2(1, 1)", 45), ("floor(2.8)", 2), ("2 * pi / pi", 2),
    ("1.5707963267948966 rad", 90)])
def test_a_binding_reads_as_partdown_reads_it(text, value):
    assert part(f"let a = {text}")[0]["a"] == pytest.approx(value)


@pytest.mark.parametrize("text", [
    "let a = 1 inch", "let a = 1inch", "let a = 1 in", "let a = 1 ft * 2",
    "let a = 1 inch let b = 2", "let a = 2 + 1 inch", "let a = (2) inch",
    "let a = min(1 inch, 2)", "let a = [1 inch, 2]", "let a = 1 Mm",
    "param a: length = 1 inch", "param a: length = 1 in 0 inch..2",
    "param a: length = 1 in 0..2 inch", "let a = 1 mm mm", "let a = (2) mm",
    "let a = 1\n mm"])
def test_an_unknown_unit_is_refused(text):
    with pytest.raises(TextFehler, match="Zeile [34]: .*Einheit"):
        part(text)


@pytest.mark.parametrize("text, value", [
    ("1 g", 1), ("1 kg", 1000), ("4 g = tube([1, 2])", 4),
    ("4 cut = tube([1, 2])", 4), ("4 material \"steel\"", 4),
    ("4 sketch s on xy { }", 4), ("4\n mass 5 kg", 4), ("4 // inch", 4),
    ("4 param b: length = 1 in 0..2", 4)])
def test_what_follows_a_number_is_not_always_a_unit(text, value):
    assert part(f"let a = {text}")[0]["a"] == value


def long_part(statement, size):
    return "\n".join(statement.format(i) for i in
                     range(size // len(statement)))


@pytest.mark.parametrize("statement", [
    "let a{} = 1", "x{} = tube([1, 2], [3, 4])", "// {}"])
def test_reading_time_grows_with_the_length(statement):
    def seconds(size):
        text, best = long_part(statement, size), 1e9
        for _ in range(3):
            start = time.process_time()
            part(text)
            best = min(best, time.process_time() - start)
        return best
    # eight times the text: linear is 8, quadratic 64
    assert seconds(200_000) < 24 * max(seconds(25_000), 1e-3)


def test_a_part_has_a_largest_size():
    text = 'partdown 2 part "P" { let a = 1 }'
    assert values(text.ljust(MAX_TEXT))[0] == {"a": 1}
    with pytest.raises(TextFehler, match="mehr als 500000 Zeichen"):
        values(text.ljust(MAX_TEXT + 1))


def test_a_string_without_an_end_is_refused():
    with pytest.raises(TextFehler, match="Zeile 4: .*hört nicht auf"):
        part('let a = 1\nmaterial "steel\n')


def test_what_stands_inside_a_feature_is_not_a_value():
    v, _, _ = part('sketch s on xy { let a = 1 }\nlet b = 2 "x { y"')
    assert v == {"b": 2}


@pytest.mark.parametrize("text", [
    "[18, 10]", "formula(x, is: x*2)", "anchor.z", "dims[0]", "rect(2, 3)"])
def test_a_binding_that_is_no_number_is_named_when_it_is_used(text):
    v, _, _ = part(f"let a = {text}\nlet b = 3\nlet c = a + 1")
    assert v == {"b": 3}
    for name in "ac":
        with pytest.raises(TextFehler, match=f"„{name}“ steht im Teil"):
            partdim.lesen(f"partdim 0.1\npoint P = [{name}, 0]", v)
    b = partdim.lesen("partdim 0.1\npoint P = [4, 0]\ndim a: dia P left", v)
    assert "nicht geprüft" in b.warnungen[0]
    assert values(f'partdown 2 part "P" {{ let a = {text} }}',
                  {"a": 5})[0] == {"a": 5}


@pytest.mark.parametrize("given, reason", [
    ({"x": 1}, "Unbekannte Eingaben: x"), ({"h": 1}, "Im Teil gerechnet"),
    ({"n": 1.5}, "keine ganze Zahl"), ({"n": 9}, "erlaubt ist 1 bis 4"),
    ({"n": "two"}, "keine Zahl")])
def test_a_refused_input_is_told_apart_from_a_wrong_text(given, reason):
    text = 'partdown 2\npart "P" { param n: count = 2 in 1..4 "N" let h = n/2 }'
    assert values(text)[0] == {"n": 2, "h": 1}
    with pytest.raises(TeilFehler, match=reason) as e:
        values(text, given)
    assert not isinstance(e.value, TextFehler)


@pytest.mark.parametrize("text", [
    "", "partdown 4\npart \"P\" {}", 'partdown 2\nassembly "A" {}',
    'partdown 2\npart "P" {', 'partdown 2\npart "P" { param a: text = 1 }',
    'partdown 2\npart "P" { param a: length = b }'])
def test_a_part_it_cannot_read_is_refused(text):
    with pytest.raises(TextFehler):
        values(text)


def part3(body):
    return values('partdown 3\npart "P" {\n' + body + "\n}\n")


@pytest.mark.parametrize("text, value", [
    ("param a = 8 mm in 4..12 mm", 8), ("param a = 1.5 inch \"Bore\"", 38.1),
    ("param a = -5 deg in -10..0 deg", -5), ("param a = (3 cm)", 30),
    ("param a = 2 kg", 2000), ("param a: count = 3", 3),
    ("param a: length = 1inch", 25.4), ("let a = 2 inch + 1 mm", 51.8),
    ("let inch = 4 let a = inch", 4)])
def test_partdown_3_needs_no_kind_beside_a_unit(text, value):
    assert part3(text)[0]["a"] == pytest.approx(value)


@pytest.mark.parametrize("text", [
    "param a = 3", "param a = 2 * 3 mm", "param a = 3 mm + 1 mm",
    "let w = 5 param a = w"])
def test_partdown_3_needs_a_kind_without_a_unit(text):
    with pytest.raises(TextFehler, match="Zeile 3: „a“ braucht eine Art"):
        part3(text)


def test_partdown_2_keeps_its_own_rules():
    with pytest.raises(TextFehler, match="Zeile 3: hier wird : erwartet"):
        part("param a = 8 mm")
    with pytest.raises(TextFehler, match="keine Einheit von Partdown 3"):
        part3("let a = 1 inches")


@pytest.mark.parametrize("read", [part, part3])
def test_a_bare_lower_bound_takes_the_unit_of_the_upper(read):
    assert read("param a: length = 10 in 1..2 cm")[0] == {"a": 10}
    with pytest.raises(TeilFehler, match="erlaubt ist 10 bis 20"):
        read("param a: length = 9 in 1..2 cm")
    assert read("param a: length = 9 in 1 mm..2 cm")[0] == {"a": 9}
    assert read("param a: mass = 2 kg in 1..3 kg")[0] == {"a": 2000}


@pytest.mark.parametrize("read", [part, part3])
@pytest.mark.parametrize("text, tolerance", [
    ('fit: "H7"', {"fit": "H7"}),
    ("plus: 0, minus: 0.1", {"plus": 0, "minus": 0.1}),
    ("minus: -t, plus: 0.02 cm", {"plus": 0.2, "minus": -0.1})])
def test_the_tolerance_of_a_size_comes_from_the_part(read, text, tolerance):
    _, tolerances, warnings = read(
        f"let t = 0.1\ntolerance da = size(body.sides, {text})\nlet b = 1")
    assert tolerances == {"da": pytest.approx(tolerance)
                          if "plus" in tolerance else tolerance}
    assert not warnings


def test_a_tolerance_that_is_no_fit_is_a_warning():
    _, tolerances, warnings = part(
        "tolerance p = position(bore.wall, within: 0.05, from: [A])")
    assert not tolerances and "„p“" in warnings[0]


# ------------------------------------------------- command and cases


def test_the_command_gives_data_or_the_reason(tmp_path, capsys):
    f = str(EXAMPLES / "bush.dim")
    assert partdim_cli.main([f, "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["dimensions"][0] == {
        "name": "l", "kind": "length", "value": 30, "side": "below",
        "points": [[22.5, 0], [18, 30]], "text": "", "tolerance": None}
    assert d["dimensions"][3]["tolerance"] == {"fit": "H7"}
    assert partdim_cli.main([f, "--set", "zz=40"]) == 1
    assert "zz" in capsys.readouterr().err
    assert partdim_cli.main([str(tmp_path / "none.dim")]) == 1
    alone = tmp_path / "alone.dim"
    alone.write_text("partdim 0.1\n")
    capsys.readouterr()
    assert partdim_cli.main([str(alone)]) == 1
    assert "--part" in capsys.readouterr().err


@pytest.mark.parametrize("text", [
    "[]", "{", '{"d": 1}', '{"values": {"d": [1]}}', '{"values": 1}',
    '{"values": {"d": NaN}}', '{"values": {"d": 1e999}}', "[" * 200_000,
    '{"values": {"d": ' + "[" * 200_000 + "]" * 200_000 + "}}",
    '{"points": {"P": ' + "[" * 900 + "]" * 900 + "}}",
    '{"points": {"P": 1}}'])
def test_wrong_json_is_refused(tmp_path, capsys, text):
    f = tmp_path / "a.json"
    f.write_text(text)
    assert partdim_cli.main([str(EXAMPLES / "bush.dim"), "--part",
                             str(f)]) == 1
    assert "a.json" in capsys.readouterr().err


def test_the_conformance_cases():
    r = subprocess.run([sys.executable, str(HERE / "conformance" / "run.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    cases = list((HERE / "conformance").glob("*.dim"))
    readme = (HERE / "README.md").read_text("utf-8")
    assert f"holds {len(cases)} cases" in readme
    assert f"other {len(r.stdout.splitlines())} here" in readme


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.dim")),
                         ids=lambda p: p.name)
def test_every_example_reads(path):
    assert partdim_cli.read(path).masse


# ---------------------------------------------------------- the pages

PAGES = [HERE / "README.md", HERE / "SPEC.md", *(HERE / "docs").glob("*.md")]
BLOCKS = [(p, m[1], m[2]) for p in PAGES for m in
          re.finditer(r"^```(\w*)\n(.*?)^```$", p.read_text("utf-8"),
                      re.M | re.S)]
REFUSED = sorted(HERE.glob("conformance/parts/refused/*.part"))
# the cases of draft 0.2 are one host's texts, not Partdown files
PARTS = sorted(p for p in set(HERE.rglob("*.part")) - set(REFUSED)
               if "draft-0.2" not in p.parts)


def test_every_partdim_block_in_the_pages_is_an_example():
    """... and so is read, with the part it belongs to."""
    files = [p.read_text("utf-8") for p in EXAMPLES.glob("*.dim")]
    shown = [(p, text) for p, lang, text in BLOCKS if lang == "partdim"]
    assert len({p for p, _ in shown}) >= 3
    for page, text in shown:
        assert text in files, f"{page.name}: {text}"


def test_a_block_says_what_it_is():
    for page, lang, text in BLOCKS:
        assert lang == "partdim" or not text.startswith("partdim 0.1\n\n"), page
        assert lang == "partdown" or not re.search(
            r"^\s*(partdown \d|part \"|param |let |sketch )", text, re.M), page


def partup():
    exe = os.environ.get("PARTUP") or shutil.which("partup")
    return exe or pytest.skip("needs partup on the path, or in $PARTUP")


@pytest.mark.parametrize("path", PARTS,
                         ids=lambda p: str(p.relative_to(HERE)))
def test_partup_accepts_and_builds_every_part(path, tmp_path):
    exe = partup()
    for command in (["check", str(path)],
                    ["build", str(path), "-o", str(tmp_path / "x.step")]):
        r = subprocess.run([exe, *command], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("path", REFUSED, ids=lambda p: p.name)
def test_partup_refuses_what_the_reader_refuses(path):
    r = subprocess.run([partup(), "check", str(path)], capture_output=True)
    assert r.returncode != 0
    with pytest.raises(TextFehler):
        values(path.read_text("utf-8"))


@pytest.mark.parametrize("path", PARTS,
                         ids=lambda p: str(p.relative_to(HERE)))
def test_partup_and_the_reader_agree_on_the_inputs(path):
    r = subprocess.run([partup(), "info", str(path), "--json"],
                       capture_output=True, text=True)
    read = values(path.read_text("utf-8"))[0]
    for p in json.loads(r.stdout)["parameters"]:
        assert read[p["name"]] == pytest.approx(p["value"])


def test_partup_accepts_every_partdown_block_in_the_pages(tmp_path):
    exe = partup()
    for page, lang, text in BLOCKS:
        if lang == "partdown":
            (tmp_path / "x.part").write_text(text)
            r = subprocess.run([exe, "check", str(tmp_path / "x.part")],
                               capture_output=True, text=True)
            assert r.returncode == 0, f"{page.name}: {r.stderr}"


def test_the_readme_shows_what_the_command_prints(capsys):
    readme = (HERE / "README.md").read_text("utf-8")
    command = re.search(r"^partdim (examples.*)$", readme, re.M)[1]
    file, *rest = shlex.split(command)
    assert partdim_cli.main([str(HERE / file), *rest]) == 0
    shown = re.search(r"^```text\n(l .*?)^```$", readme, re.M | re.S)[1]
    assert capsys.readouterr().out == shown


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


def test_the_draft_is_refused_with_the_reason():
    """0.2 measures the built body, which this tool does not have."""
    with pytest.raises(partdim.TeilFehler, match="baut keinen"):
        partdim.lesen("partdim 0.2\ndim dia d\n", {"d": 20})
