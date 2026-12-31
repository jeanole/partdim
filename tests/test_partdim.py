import json
import math
import pathlib
import re
import shlex
import subprocess
import sys
import time

import pytest

import partdim
import partdim_cli
import partdim_partdown
import partdim_partup
from partdim import PartError, TextError
from partdim_partdown import MAX_TEXT, values

HERE = pathlib.Path(__file__).parent.parent
EXAMPLES = HERE / "examples"
BUSH = (EXAMPLES / "bush.dim").read_text(encoding="utf-8")
PART = (EXAMPLES / "bush.part").read_text(encoding="utf-8")
NUMBERS = {"d": 27.2, "da": 36, "dc": 45, "b": 6, "l": 30}


# --------------------------------------------------------- the drawing


def test_the_measures_of_the_example():
    b = partdim.read(BUSH, {**NUMBERS, "l": 35, "b": 5})
    assert {m["name"]: m["value"] for m in b.dimensions} == {
        "l": 35, "b": 5, "dc": 45, "d": 27.2, "da": 36}
    assert [m["kind"] for m in b.dimensions] == ["length"] * 2 + ["diameter"] * 3
    assert b.notes[0]["text"] == "Bush %%c36 / %%c27.2 x 35 mm"


def test_a_condition_leaves_a_statement_out():
    assert len(partdim.read(BUSH, {**NUMBERS, "b": 3}).notes) == 1


def test_a_wrong_text_names_its_line():
    with pytest.raises(TextError, match="line 9: no point \"X\""):
        partdim.read(BUSH.replace("dim b: A to C", "dim b: A to X"), NUMBERS)
    with pytest.raises(TextError, match="line 3: \"dc\" is not known"):
        partdim.read(BUSH, {"d": 1})


def test_a_name_must_measure_its_value():
    with pytest.raises(TextError, match="measures 45, the value is 36"):
        partdim.read(BUSH.replace("dim da: dia B", "dim da: dia A"), NUMBERS)


@pytest.mark.parametrize("version", ["0.1", "0.2"])
def test_a_name_is_the_same_in_either_case(version):
    text = f"partdim {version}\npoint A = [5, 0]\npoint B = [5, 30]\n"
    with pytest.raises(TextError,
                       match='"L" measures 30, the value is 31') as e:
        partdim.read(text + "dim L: A to B below", {"l": 31})
    assert e.value.rule == "D01"
    assert partdim.read(text + "dim L: A to B below", {"l": 30}).dimensions
    both = {"d": 8, "D": 10}
    b = partdim.read(text + "dim D: dia A left", both,
                     tolerances={"d": {"fit": "H7"}})
    assert b.dimensions[0]["tolerance"] is None and '"d"' in b.warnings[-1]
    b = partdim.read(text + "dim D: dia A left", {"d": 10},
                     tolerances={"d": {"fit": "H7"}})
    assert b.dimensions[0]["tolerance"] == {"fit": "H7"}
    with pytest.raises(TextError, match="measures 10, the value is 8"):
        partdim.read(text + "dim d: dia A left", both)
    with pytest.raises(TextError, match="da or dA"):
        partdim.read(text + "dim DA: dia A left", {"da": 10, "dA": 8})


def test_an_angle_around_is_compared_in_either_case():
    frames = {"f": {"origin": [20, 0, 0], "axis": [1, 0, 0]}}
    text = "partdim 0.2\ndim W: angle right to down"
    assert partdim.read(text, {"w": 270}, frames=frames).dimensions[0][
        "value"] == 270
    with pytest.raises(TextError, match='"W" measures 90, the value is 80'):
        partdim.read(text, {"w": 80}, frames=frames)


def test_a_binding_that_was_not_read_warns_in_either_case():
    v = values('partdown 2\npart "P" {\nlet l = [1, 2]\n}\n')[0]
    b = partdim.read("partdim 0.1\npoint A = [5, 0]\npoint B = [5, 30]\n"
                     "dim L: A to B below", v)
    assert len(b.warnings) == 1 and "is not checked" in b.warnings[0]


def test_the_list_does_not_round_a_long_size(tmp_path, capsys):
    (tmp_path / "x.dim").write_text(
        "partdim 0.1\npoint A = [5, 0]\npoint B = [5, l]\n"
        "dim l: A to B below")
    (tmp_path / "x.json").write_text('{"values": {"l": 1234.5678}}')
    assert partdim_cli.main([str(tmp_path / "x.dim")]) == 0
    assert "1234.5678" in capsys.readouterr().out
    with pytest.raises(TextError, match="measures 1234.5678, the value is 1"):
        partdim.read((tmp_path / "x.dim").read_text().replace(
            "[5, l]", "[5, 1234.5678]"), {"l": 1})


@pytest.mark.parametrize("value", [
    float("nan"), float("inf"), "30", "", True, None, [30], 10**400])
def test_a_dimension_cannot_measure_what_is_no_number(value):
    text = "partdim 0.1\npoint A = [5, 0]\npoint B = [5, 30]\n"
    with pytest.raises(TextError, match='line 4: the dimension "l" .*no number'):
        partdim.read(text + "dim l: A to B below", {"l": value})
    assert partdim.read(text + "dim x: A to B below", {"l": value}).dimensions


@pytest.mark.parametrize("first", ["", "partdim 9.0\n", "partdown 2\n",
                                   "dim {\n"])
def test_the_first_line_names_the_version(first):
    with pytest.raises(TextError, match='begins with "partdim 0.2"'):
        partdim.read(first + "point A = [1, 0]\n")


def test_points_may_come_with_the_values():
    b = partdim.read("partdim 0.1\ndim d: dia I right", {"d": 20},
                      {"I": [10, 50]})
    assert b.dimensions[0]["value"] == 20


def test_the_dimension_of_the_same_name_carries_the_tolerance():
    b = partdim.read(BUSH, NUMBERS, tolerances={
        "d": {"fit": "H7"}, "l": {"plus": 0, "minus": 0.1},
        "seat": {"fit": "h6"}})
    assert {m["name"]: partdim_cli.tolerance(m["tolerance"])
            for m in b.dimensions} == {
        "l": "+0/-0.1", "b": "", "dc": "", "d": "H7", "da": ""}
    assert ['"seat"' in w for w in b.warnings] == [False, True]
    assert "profile" in b.warnings[0]


@pytest.mark.parametrize("t", [{"fit": "seven"}, {"plus": 1}, "H7", {},
                               {"plus": 0, "minus": 0}])
def test_a_wrong_tolerance_is_refused(t):
    with pytest.raises(PartError, match='tolerance "d"'):
        partdim.read(BUSH, NUMBERS, tolerances={"d": t})


@pytest.mark.parametrize("bad", [
    "__import__('os')", "d.real", "d ** 2", "[1].append(2)", "(lambda: 1)()",
    "d if", "1e999", "open(d)"])
def test_an_expression_only_calculates(bad):
    with pytest.raises(TextError):
        partdim.read(f"partdim 0.1\npoint A = [{bad}, 0]", NUMBERS)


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
    with pytest.raises(TextError, match="line [34]: .*unit"):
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
    with pytest.raises(TextError, match="more than 500000 characters"):
        values(text.ljust(MAX_TEXT + 1))


def test_a_string_without_an_end_is_refused():
    with pytest.raises(TextError, match="line 4: .*does not end"):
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
        with pytest.raises(TextError, match=f'"{name}" stands in the part'):
            partdim.read(f"partdim 0.1\npoint P = [{name}, 0]", v)
    b = partdim.read("partdim 0.1\npoint P = [4, 0]\ndim a: dia P left", v)
    assert "is not checked" in b.warnings[0]
    assert values(f'partdown 2 part "P" {{ let a = {text} }}',
                  {"a": 5})[0] == {"a": 5}


@pytest.mark.parametrize("given, reason", [
    ({"x": 1}, "unknown inputs: x"), ({"h": 1}, "computed in the part"),
    ({"n": 1.5}, "no whole number"), ({"n": 9}, "only 1 to 4"),
    ({"n": "two"}, "no number")])
def test_a_refused_input_is_told_apart_from_a_wrong_text(given, reason):
    text = 'partdown 2\npart "P" { param n: count = 2 in 1..4 "N" let h = n/2 }'
    assert values(text)[0] == {"n": 2, "h": 1}
    with pytest.raises(PartError, match=reason) as e:
        values(text, given)
    assert not isinstance(e.value, TextError)


@pytest.mark.parametrize("text", [
    "", "partdown 4\npart \"P\" {}", 'partdown 2\nassembly "A" {}',
    'partdown 2\npart "P" {', 'partdown 2\npart "P" { param a: text = 1 }',
    'partdown 2\npart "P" { param a: length = b }'])
def test_a_part_it_cannot_read_is_refused(text):
    with pytest.raises(TextError):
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
    with pytest.raises(TextError, match='line 3: "a" needs a kind'):
        part3(text)


def test_partdown_2_keeps_its_own_rules():
    with pytest.raises(TextError, match="line 3: expected here: :"):
        part("param a = 8 mm")
    with pytest.raises(TextError, match="is no unit of Partdown 3"):
        part3("let a = 1 inches")


@pytest.mark.parametrize("read", [part, part3])
def test_a_bare_lower_bound_takes_the_unit_of_the_upper(read):
    assert read("param a: length = 10 in 1..2 cm")[0] == {"a": 10}
    with pytest.raises(PartError, match="only 10 to 20"):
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


def test_a_pair_in_the_part_is_whole():
    for text in ("plus: 1", "plus: 1, plus: 2", "minus: 1, fit: 2"):
        with pytest.raises(TextError, match="line 3: expected here"):
            part(f"tolerance da = size(body.sides, {text})")


def test_a_tolerance_of_no_size_is_a_warning():
    _, tolerances, warnings = part(
        "tolerance p = position(bore.wall, within: 0.05, from: [A])")
    assert not tolerances and '"p"' in warnings[0]


# ------------------------------------------------- command and cases


def test_the_command_gives_data_or_the_reason(tmp_path, capsys):
    f = str(EXAMPLES / "bush.dim")
    assert partdim_cli.main([f, "--json", "--no-shape"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["dimensions"][0] == {
        "name": "l", "kind": "length", "value": 30, "side": "below",
        "points": [[22.5, 0], [18, 30]], "holes": [None, None], "text": "",
        "sheet": None, "ref": False, "detail": None, "printed": "30.0",
        "tolerance": None}
    assert d["added"] == {} and d["open"] is None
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
    "[]", "{", '{"d": 1}', '{"values": {"d": [[1]]}}', '{"values": 1}',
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
    met, failed, planned, described = map(
        int, re.findall(r"\d+", r.stdout.splitlines()[-1]))
    cases = list((HERE / "conformance").glob("*.dim"))
    assert met + planned + described == len(cases) and not failed
    assert (planned, described) == (2, 1)       # as the README says in words
    readme = " ".join((HERE / "README.md").read_text("utf-8").split())
    assert f"holds {len(cases)} cases" in readme
    assert f"meets {met} of them" in readme


def test_a_wrong_expectation_fails_a_case():
    sys.path.insert(0, str(HERE / "conformance"))
    import run
    text = (HERE / "conformance" / "52-holes.dim").read_text("utf-8")
    head = re.findall(r"^// (\w+): (.*)$", text, re.M)
    assert run.check(run.Own(), text, head) == ""
    for i, (key, line) in enumerate(head):
        if key in ("shows", "adds"):
            wrong = [*head[:i], (key, line + "0"), *head[i + 1:]]
            assert run.check(run.Own(), text, wrong)


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.dim")),
                         ids=lambda p: p.name)
def test_every_example_reads(path):
    assert partdim_cli.read(path).dimensions


# ---------------------------------------------------------- the pages

PAGES = [HERE / "README.md", HERE / "SPEC.md", HERE / "SPEC-0.3.md",
         *(HERE / "docs").glob("*.md")]
BLOCKS = [(p, m[1], m[2]) for p in PAGES for m in
          re.finditer(r"^```(\w*)\n(.*?)^```$", p.read_text("utf-8"),
                      re.M | re.S)]
REFUSED = sorted(HERE.glob("conformance/parts/refused/*.part"))
PARTS = sorted(set(HERE.rglob("*.part")) - set(REFUSED))


def test_every_partdim_block_in_the_pages_is_an_example():
    """... and so is read, with the part it belongs to."""
    files = [p.read_text("utf-8") for p in EXAMPLES.rglob("*.dim")]
    shown = [(p, text) for p, lang, text in BLOCKS if lang == "partdim"]
    assert len({p for p, _ in shown}) >= 3
    for page, text in shown:
        assert text in files, f"{page.name}: {text}"


def test_a_block_says_what_it_is():
    for page, lang, text in BLOCKS:
        assert lang == "partdim" or not re.match(r"partdim 0.\d\n\n", text), page
        if text.startswith("partdim 0.3"):  # it has a "let" of its own
            continue
        assert lang == "partdown" or not re.search(
            r"^\s*(partdown \d|part \"|param |let |sketch )", text, re.M), page


def partup():
    exe = partdim_partup.program()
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
    with pytest.raises(TextError):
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


def test_a_value_does_not_part_a_cell():
    d = partdim.read('partdim 0.2\ntable t "T" columns "A|B"\n'
                     'row t "{x} | 2"\ntable u "U"\nrow u "a|b"',
                     {"x": "1|1"})
    assert d.tables[0]["columns"] == ["A", "B"]
    assert d.tables[0]["rows"][0]["cells"] == ["1|1", "2"]
    assert d.tables[1]["columns"] == []
    assert d.tables[1]["rows"][0]["cells"] == ["a|b"]
    with pytest.raises(TextError, match="D22"):
        partdim.read(f'partdim 0.2\ntable t "T" columns "{"|" * 20}"', {})


def test_the_reference_shows_the_tables_of_the_family(capsys):
    assert partdim_cli.main([str(EXAMPLES / "family.dim")]) == 0
    page = (HERE / "docs" / "reference.md").read_text("utf-8")
    assert f"```text\n{capsys.readouterr().out}```" in page


@pytest.mark.parametrize("text", ['dia da, d "<> x"', 'hole bolt_1 "<> x"'])
def test_a_text_belongs_to_one_size(text):
    data, _ = partdim_cli.read_part(EXAMPLES / "flange.json")
    with pytest.raises(TextError, match="belongs to one size.*D03"):
        partdim.read(f"partdim 0.2\ndim {text}", **data)


# -------------------------------------------------- the shape from PartUp


def solid(body, tmp_path, head="partdown 3", **inputs):
    """What PartDim takes from the solid PartUp builds of ``body``."""
    if not partdim_partup.program():
        pytest.skip("needs partup")
    f = tmp_path / "x.part"
    f.write_text(f'{head}\npart "P" {{\n{body}\n}}\n', encoding="utf-8")
    return partdim_partup.shape(f, inputs)


DISC = "sketch s on xy { c = circle(d: 40) }\nb = extrude(s, 20)\n"


def test_a_part_with_holes_needs_no_json():
    if not partdim_partup.program():
        pytest.skip("needs partup")
    cover = EXAMPLES / "partup" / "cover.dim"
    d = partdim_cli.read(cover, overrides={"n": 8.0, "da": 140.0})
    assert [(m["name"], m["printed"]) for m in d.dimensions] == [
        ("da", "⌀140.0 ground"), ("dk", "8x ⌀11.0 for M10"), ("d", "⌀50.0"),
        ("k", "⌀90.0"), ("l", "18.0"), ("rest", "25.0")]
    assert d.dimensions[2]["tolerance"] == {"fit": "H7"}
    assert d.notes[0]["at"] == (45, 18) and not d.warnings
    assert [r["text"] for r in d.tables[0]["rows"]] == [
        "Cover 140 x 18  1.4571", "8 x M10 on %%c90"]
    data, _ = partdim_cli.read_part(cover.with_suffix(".part"))
    data |= partdim_partup.shape(cover.with_suffix(".part"))
    d = partdim.read("partdim 0.2\nextra auto", **data)
    assert [m["printed"] for m in d.added["workshop"]] == [
        "⌀120.0", "⌀50.0", "18.0", "1.0x45°", "6x ⌀11.0", "⌀90.0", "60.0°"]
    assert d.open == {"workshop": [], "customer": []}


def test_a_point_off_the_solid_is_refused(tmp_path):
    if not partdim_partup.program():
        pytest.skip("needs partup")
    f = tmp_path / "x.dim"
    f.write_text("partdim 0.2\npoint A = [da/2, 0]\npoint Q = [500, 999]\n"
                 "dim x: A to Q")
    part = EXAMPLES / "bush.part"
    with pytest.raises(TextError, match="line 4.*D10"):
        partdim_cli.read(f, part)
    assert partdim_cli.read(f, part, shape=False).dimensions


@pytest.mark.parametrize("body, corners, steps", [
    (DISC, [[0, 0], [20, 0], [20, 20], [0, 20]], []),
    (DISC + "h = hole(b.bottom, at: [[12, 0]], d: 4, depth: 6)", None,
     [([[0, 2, 6, 2]], True)]),
    (DISC + "h = hole(b.top, at: [[12, 0]], d: 4, countersink_d: 8, "
     "countersink_angle: 90 deg)", None,
     [([[0, 2, 18, 2], [18, 2, 20, 4]], False)]),
    (DISC + "h = hole(b.top, at: [[12, 0]], d: 4, depth: 6)\n"
     "k = hole(b.bottom, at: [[12, 0]], d: 4, depth: 5)", None,
     [([[0, 2, 5, 2]], True), ([[14, 2, 20, 2]], True)])])
def test_the_section_and_the_holes_of_a_solid(tmp_path, body, corners, steps):
    out = solid(body, tmp_path)
    corners = corners or [[0, 0], [20, 0], [20, 20], [0, 20]]
    assert sorted(p[:2] for p in out["profile"]) == sorted(corners)
    assert [(h["steps"], h["blind"]) for h in out["holes"]] == [
        ([pytest.approx(s) for s in run], blind) for run, blind in steps]


@pytest.mark.parametrize("corners", [
    # a shoulder that looks down: PartUp lists its plane as -z, minus the
    # height; above z = 0, below it, and with others beside it
    [[0, 0], [10, 0], [10, 30], [20, 30], [20, 40], [0, 40]],
    [[0, -60], [10, -60], [10, -30], [20, -30], [20, -20], [0, -20]],
    [[0, 5], [20, 5], [20, 15], [10, 15], [10, 30], [20, 30], [20, 40],
     [0, 40]],
    [[0, 0], [20, 0], [20, 10], [10, 10], [10, 40], [0, 40]]])
def test_a_shoulder_may_look_down_at_any_height(tmp_path, corners):
    out = solid(f"sketch h on xz {{ p = polygon({corners}) }}\n"
                "b = revolve(h, axis: y)", tmp_path)
    assert sorted(p[:2] for p in out["profile"]) == sorted(corners)


@pytest.mark.parametrize("body, radius", [
    (DISC + "f = fillet(edges(b.top), 3)", 3),
    ("sketch h on xz { p = polygon([[10,0],[30,0],[30,5],[20,5],[20,25],"
     "[10,25]]) }\nb = revolve(h, axis: y)\n"
     "f = fillet(edges(near: [20, 0, 5]), 2)", 2)])
def test_a_rounded_edge_of_a_solid_is_an_arc(tmp_path, body, radius):
    d = partdim.read("partdim 0.2\nextra auto", **solid(body, tmp_path))
    assert [m["value"] for m in d.added["workshop"]
            if m["kind"] == "radius"] == [pytest.approx(radius)]


@pytest.mark.parametrize("body, reason", [
    ("sketch c on xy(20) { q = move(circle(d:30), by:[8,0]) }\n"
     "x = cut(c, depth: 5)", "mm³|no hole"),
    ("x = nonsense(1)", "does not build")])
def test_what_is_no_turned_part_gives_no_shape(tmp_path, body, reason):
    with pytest.raises(partdim_partup.NoShape, match=reason):
        solid(DISC + body, tmp_path)


@pytest.mark.parametrize("body, unread", [
    ("sketch c on yz(-30) { q = move(circle(d:5), by:[3,10]) }\nx = cut(c)",
     1),                                # a hole past the axis
    ("sketch c on xy(10) { q = move(rect(10,60), by:[18,0]) }\nx = cut(c)",
     1),                                # a flat
    ("sketch c on xy(20) { q = move(circle(d:5), by:[10,0]) }\n"
     "x = extrude(c, 4)", 1)])          # a boss
def test_what_does_not_turn_is_left_out_and_said(tmp_path, body, unread):
    out = solid(DISC + body, tmp_path)
    assert out["unread"] >= unread and not out["holes"]
    assert max(r for r, _z, _b in out["profile"]) == 20
    d = partdim.read("partdim 0.2\nextra auto", **out)
    assert [w.code for w in d.warnings] == ["partial"]
    assert "⌀40.0" in [m["printed"] for m in d.added["workshop"]]
    with pytest.raises(partdim_partup.NoShape):     # strictly, it is no shape
        exe = partdim_partup.program()
        partdim_partup.turned(partdim_partup._run(
            exe, next(tmp_path.glob("*.part")), None))


def test_the_corner_of_a_pocket_is_no_hole():
    corner = {"area_mm2": math.pi * 3 * 5 / 2, "axial_span_mm": [0, 5],
              "axis": [0, 0, 1], "center_mm": [12, 0, 2], "radius_mm": 3,
              "sense": "concave"}
    data = FACES | {"cylinders": [*(
        {"area_mm2": 1e9, **f} for f in FACES["cylinders"]), corner],
        "counts": FACES["counts"] | {
            "cylinders": len(FACES["cylinders"]) + 1}}
    out = partdim_partup.turned(data, partial=True)
    assert out["unread"] == 1 and not out["holes"]


@pytest.mark.parametrize("key", ["values", "points", "tolerances"])
@pytest.mark.parametrize("bad", [1, "x", [[1, 2]]])
def test_data_of_the_wrong_sort_is_refused(key, bad):
    with pytest.raises(PartError, match=f'"{key}" is an object of names'):
        partdim.read("partdim 0.2", **{key: bad})


def test_the_release_is_named_once():
    import tomllib
    data = tomllib.loads((HERE / "pyproject.toml").read_text("utf-8"))
    assert data["project"]["version"] == partdim.RELEASE
    assert f"Version {partdim.RELEASE}," in (HERE / "README.md").read_text(
        "utf-8")


@pytest.mark.parametrize("value, tolerance, digits", [
    (30, None, 1), (1.25, None, 2), (13.862, None, 1), (0.1634, None, 2),
    (0.025, None, 3), (0.5, None, 1), (13.862, {"fit": "H7"}, 3),
    (30, {"fit": "H7"}, 1), (13.862, {"plus": 0.1, "minus": 0}, 1),
    (13.862, {"plus": 0.05, "minus": 0.05}, 2)])
def test_how_many_decimals(value, tolerance, digits):
    assert partdim.decimals(value, tolerance) == digits


def test_a_hole_is_not_counted_with_a_shaft_of_its_size():
    d = partdim.read("partdim 0.2\ndim dia d", {"d": 6}, profile=[
        [0, 0], [20, 0], [20, 5], [3, 5], [3, 9], [0, 9]], holes=[
        {"origin": [10, 0, 0], "axis": [0, 0, 1], "steps": [[0, 3, 5, 3]]}])
    assert [(m["name"], m["kind"], m["printed"]) for m in d.dimensions] == [
        ("d", "hole", "⌀6.0"), ("d.2", "diameter", "⌀6.0")]


def test_deviations_do_not_keep_partup_from_the_solid(tmp_path):
    assert solid(DISC + "tolerance d = size(b.sides, plus: 0,\n minus: 0.1)",
                 tmp_path)["profile"]


BORED = '''partdown 3
part "P" {
  param d = 50 mm
  param p = 8 mm
  sketch s on xy { o = circle(d: 100) }
  disc = extrude(s, 10)
  bore = hole(disc.top, at: [[0, 0]], d: 50)
  pin = hole(disc.top, at: [[35, 0]], d: 8)
  bolts = hole(disc.top, at: [[0, 35], [0, -35]], d: 8)
  // tolerance d = size(disc.sides, fit: "h6")
  %s
}'''


@pytest.mark.parametrize("tolerance, dims, shown", [
    ('d = size(bore.wall, fit: "H7")', "dia d", {"fit": "H7"}),
    ('bore = size(bore.wall, plus: (0.1), minus: 0)', "dia d",
     {"plus": 0.1, "minus": 0}),                    # found by the face
    ('d = size(disc.sides, fit: "h6")', "dia d", "holds for 100.*D01"),
    ('d = size(disc.sides, plus: 0, minus: 0.1)', "dia d",
     "holds for 100.*D01"),
    ('p = size(pin.wall, fit: "H7")', "dia p", "3 holes.*holds for one.*D20"),
    ('d = size(pin.wall, fit: "H7")', "dia d", "holds for 8.*D01")])
def test_a_tolerance_stands_at_its_own_face(tmp_path, tolerance, dims, shown):
    partup()
    f = tmp_path / "x.dim"
    f.write_text(f"partdim 0.2\ndim {dims}")
    f.with_suffix(".part").write_text(BORED % f"tolerance {tolerance}")
    if isinstance(shown, str):
        with pytest.raises(partdim.PartError, match=shown):
            partdim_cli.read(f)
        return
    d = partdim_cli.read(f)
    assert d.dimensions[0]["tolerance"] == shown and not d.warnings


def test_a_tolerance_without_a_known_face_is_a_warning(tmp_path):
    partup()
    f = tmp_path / "x.dim"
    f.write_text("partdim 0.2\ndim dia p")
    f.with_suffix(".part").write_text(
        BORED % 'tolerance p = size(bolts.wall, fit: "H7")')
    d = partdim_cli.read(f)
    assert d.dimensions[0]["tolerance"] == {"fit": "H7"}
    assert "not checked against its face: PartUp" in d.warnings[0]


def test_a_part_with_tolerances_may_import(tmp_path):
    partup()
    (tmp_path / "core.part").write_text(
        'partdown 3\npart "C" { sketch s on xy { o = circle(d: 100) }\n'
        "b = extrude(s, 20) }")
    f = tmp_path / "x.dim"
    f.write_text("partdim 0.2\ndim dia d")
    f.with_suffix(".part").write_text("""partdown 3
part "R" {
  param d = 50 mm
  core = import("core.part")
  bore = hole(core.top, at: [[0, 0]], d: d)
  tolerance d = size(bore.wall, plus: 0.1, minus: 0)
}""")
    d = partdim_cli.read(f)
    assert d.dimensions[0]["tolerance"]["plus"] == 0.1 and not d.warnings


def test_deviations_may_hold_brackets_and_comments(tmp_path):
    partup()
    f = tmp_path / "x.dim"
    f.write_text("partdim 0.2\ndim dia d")
    for size in ("plus: max(0.1, (0.2 + 0.1)), minus: 0",
                 "// not (\n plus: 0.3, minus: 0"):
        f.with_suffix(".part").write_text(
            BORED % f"tolerance d = size(bore.wall, {size})")
        d = partdim_cli.read(f)
        assert d.dimensions[0]["tolerance"]["plus"] == pytest.approx(0.3)
        assert not d.warnings


def test_a_number_for_an_unread_let_keeps_the_shape(tmp_path):
    partup()
    f = tmp_path / "x.dim"
    f.write_text('partdim 0.2\ndim dia d\nnote "{r}"')
    f.with_suffix(".part").write_text(BORED % "let r = [1, 2]")
    d = partdim_cli.read(f, overrides={"r": 3.0})
    assert d.notes[0]["text"] == "3.0" and not d.warnings


@pytest.mark.parametrize("line, reason", [
    ("param d = 40 mm", "exists already"), ("let d = 4", "exists already"),
    ("let r = [1]\nlet r = 2", "exists already"),
    ("param x: length = 5 deg", "unit of angle"),
    ("param x: count = 5 mm", "unit of length"),
    ("param x: length = 5 mm in 1 deg..9 mm", "unit of angle"),
    ("param x: length = 5 mm in 1..9 kg", "unit of mass")])
def test_what_partup_refuses_is_no_input(tmp_path, line, reason):
    part = f'partdown 3\npart "P" {{\nparam d = 50 mm\n{line}\n}}'
    with pytest.raises(TextError, match=f"{reason}.*D24"):
        partdim_partdown.values(part)
    if exe := partdim_partup.program():
        f = tmp_path / "x.part"
        f.write_text(part)
        assert subprocess.run([exe, "check", str(f)],
                              capture_output=True).returncode


def test_a_half_is_not_rounded():
    values, _, _ = partdim_partdown.values(
        'partdown 3\npart "P" { let a = round(4.5) let b = round(4.6) }')
    assert values == {"b": 5} and "half" in values.unread["a"]


def test_names_that_are_words_elsewhere():
    values = {"class": 5, "is": 1, "True": 7, "t": [{"from": 2}]}
    d = partdim.read("""partdim 0.2
point A = [class + is, True]
point B = [t[0].from, len(t[from: 2])]
note "x" when "class" == "class" and class > 4""", values)
    assert d.points == {"A": (6, 7), "B": (2, 1)} and d.notes
    with pytest.raises(TextError, match="word of the language"):
        partdim.read("partdim 0.2\npoint A = [true, 0]", {"true": 5})
    with pytest.raises(TextError, match='"lambda" is not known'):
        partdim.read("partdim 0.2\npoint A = [lambda, 0]", {})


def test_a_table_of_each_sheet_has_its_own_columns():
    d = partdim.read("""partdim 0.2
table t "T" columns "A|B" on workshop
table t "T" columns "A" on customer
row t "1|2" on workshop
row t "1" on customer
table u "U" on workshop
row u "lost" on customer""", {})
    assert [[r["cells"] for r in t["rows"]] for t in d.tables] == [
        [["1", "2"]], [["1"]], []]
    assert len(d.warnings) == 1 and "stands on no sheet" in d.warnings[0]


def test_files_of_a_windows_editor(tmp_path, capsys):
    f = tmp_path / "x.dim"
    f.write_text("partdim 0.2\nnote \"{d:g}\"", "utf-8-sig")
    f.with_suffix(".part").write_text(BORED % "", "utf-8-sig")
    assert partdim_cli.read(f).notes[0]["text"] == "50"
    f.write_bytes(b'partdim 0.2\nnote "\xfc"')
    assert partdim_cli.main([str(f)]) == 1
    assert "x.dim: this is no UTF-8 text" in capsys.readouterr().err


def test_material_and_thread_come_from_the_part():
    part = """partdown 3
part "P" {
  material "1.4404" (density: 7.9 g/cm3)
  param n = 6 mm
  bolts = hole(disc.top, at: ring(center: [0, 0], d: 70 mm, count: 6),
               thread: "M8", depth: 9 mm)
  n = hole(disc.top, at: [0, 0], thread: "M4")
  plain = hole(disc.top, at: [0, 0], d: 5 mm)
}"""
    values, _, _ = partdim_partdown.values(part)
    assert values == {"n": 6, "material": "1.4404",
                      "bolts": {"thread": "M8"}}
    d = partdim.read('partdim 0.2\nnote "{bolts.thread} {material}"', values)
    assert d.notes[0]["text"] == "M8 1.4404"
    with pytest.raises(partdim.PartError, match="unknown inputs"):
        partdim_partdown.values(part, {"material": 5})


FACES = {
    "ok": True, "solids": 1, "volume_mm3": 8000 * 3.141592653589793,
    "counts": {"cylinders": 1, "cones": 0, "tori": 0, "planes": 2,
               "spheres": 0, "other": 0},
    "cylinders": [{"axis": [0, 0, 1], "center_mm": [0, 0, 10], "radius_mm": 20,
                   "axial_span_mm": [0, 20], "sense": "convex"}],
    "cones": [], "tori": [],
    "planes": [{"normal": [0, 0, -1], "offset_mm": 0},
               {"normal": [0, 0, 1], "offset_mm": 20}]}


def test_the_offset_of_a_plane_counts_along_its_normal():
    # the disc between z = 5 and 25; without PartUp, so it runs anywhere
    up = FACES | {
        "cylinders": [FACES["cylinders"][0] | {"center_mm": [0, 0, 15],
                                               "axial_span_mm": [5, 25]}],
        "planes": [{"normal": [0, 0, -1], "offset_mm": -5},
                   {"normal": [0, 0, 1], "offset_mm": 25}]}
    assert {z for _r, z, _b in partdim_partup.turned(up)["profile"]} == {5, 25}


def test_faces_that_miss_the_volume_are_no_shape():
    assert len(partdim_partup.turned(FACES)["profile"]) == 4
    for change, reason in [({"volume_mm3": 25000}, "25000 mm³"),
                           ({"planes": []}, "do not join"),
                           ({"cylinders": [{}]}, "differently"),
                           ({"solids": 2}, "not one solid")]:
        with pytest.raises(partdim_partup.NoShape, match=reason):
            partdim_partup.turned(FACES | change)


def test_without_partup_a_part_gives_its_numbers(tmp_path, monkeypatch):
    monkeypatch.setattr(partdim_partup, "program", lambda: None)
    d = partdim_cli.read(EXAMPLES / "bush.dim")
    assert len(d.dimensions) == 5 and "not installed" in d.warnings[0]
    f = tmp_path / "x.dim"
    f.write_text("partdim 0.2\ndim l")
    with pytest.raises(TextError, match="not installed.*D21"):
        partdim_cli.read(f, EXAMPLES / "bush.part")
    f.write_text("// old\npartdim 0.1\n")
    assert not any("shape" in w for w in partdim_cli.read(
        f, EXAMPLES / "bush.part").warnings)


@pytest.mark.parametrize("i, start", [(0, "`partdim "), (1, "partdim ")])
def test_the_readme_shows_what_the_command_prints(capsys, i, start):
    readme = (HERE / "README.md").read_text("utf-8")
    command = re.search(rf"^{start}(examples[^`\n]*)", readme, re.M)[1]
    if "partup" in command:
        partup()
    file, *rest = shlex.split(command)
    assert partdim_cli.main([str(HERE / file), *rest]) == 0
    shown = re.findall(r"^```text\n(da .*?)^```$", readme, re.M | re.S)[i]
    assert capsys.readouterr().out == shown


def test_the_links_between_the_pages_lead_somewhere():
    def anchors(p):
        return {re.sub(r"[^\w -]", "", h.lower()).strip().replace(" ", "-")
                for h in re.findall(r"^#+ (.+)$", p.read_text("utf-8"), re.M)}
    for page in PAGES:
        for link in re.findall(r"\]\(([^)]+)\)", page.read_text("utf-8")):
            if link.startswith("http"):
                continue
            file, _, anchor = link.partition("#")
            p = (page.parent / file).resolve() if file else page
            assert p.exists(), f"{page.name}: {link}"
            assert not anchor or anchor in anchors(p), f"{page.name}: {link}"


def test_every_rule_checked_here_has_a_case():
    spec = (HERE / "SPEC.md").read_text("utf-8")
    checked = set(re.findall(r"^\| (D\d\d) \|.*\| yes[^|]*\|$", spec, re.M))
    cases = "".join(p.read_text("utf-8")
                    for p in (HERE / "conformance").glob("*.dim"))
    # D13 is refused as D03; D12 shows in what is printed
    assert checked - set(re.findall(r"^// expect: error (D\d\d)$", cases,
                                    re.M)) == {"D12", "D13"}


# ------------------------------------------------------------ the shape

RING = {"profile": [[10, 0], [20, 0], [20, 50], [10, 50]]}


def on_ring(text, values=None, **more):
    return partdim.read("partdim 0.2\n" + text,
                        {"d": 20, "da": 40, "l": 50, **(values or {})},
                        **{**RING, **more})


def measured(b):
    return {m["name"]: m["value"] for m in b.dimensions}


@pytest.mark.parametrize("turn", [
    lambda p: p, lambda p: p[::-1], lambda p: p[2:] + p[:2]])
def test_the_profile_may_run_either_way_and_begin_anywhere(turn):
    b = on_ring("dim dia d, da\ndim l\nextra auto",
                profile=turn(RING["profile"]))
    assert measured(b) == {"d": 20, "da": 40, "l": 50}
    assert b.added == {"workshop": [], "customer": []}
    assert b.open == {"workshop": [], "customer": []}


def test_a_size_that_occurs_twice_is_shown_twice():
    b = on_ring("dim c", {"c": 5}, profile=[
        [10, 5], [12, 5], [12, 0], [20, 0], [20, 50], [12, 50], [12, 45],
        [10, 45]])
    assert measured(b) == {"c": 5, "c.2": 5}


@pytest.mark.parametrize("data, reason", [
    ({"profile": [[0, 0], [1, 0]]}, "encloses nothing"),
    ({"profile": [[0, 0], [1, 0], [1, "2"]]}, "no number"),
    ({"profile": [[0, 0], [1, 0], [1, True]]}, "no number"),
    ({"profile": {"a": 1}}, "no list"),
    ({"frames": {"f": {"origin": [0, 0, 0]}}}, "axis"),
    ({"frames": {"f": {"origin": [0, 0, 0], "axis": [0, 0, 0]}}},
     "no direction"),
    ({"holes": [{"origin": [0, 0, 5], "axis": [1, 0, 0], "steps": []}]},
     "no steps"),
    ({"holes": [{"origin": [0, 0, 5], "axis": [1, 0, 0],
                 "steps": [[0, 0, 9, 0]]}]}, "no radius"),
    ({"holes": [{"origin": [0, 0, 5], "axis": [1, 0, 0],
                 "steps": [[0, 1, 9, 1]], "blind": "no"}]}, "blind"),
    ({"threads": [{"crest": 20}]}, "root"),
    ({"profile": None, "holes": [{}]}, "need the profile"),
    ({"points": {"P": [1]}}, "2 numbers"),
    ({"tolerances": {"d": {"fit": "H7", "where": 1}}}, "where it holds"),
    ({"tolerances": {"l": {"fit": "h9", "distance": [[20, 0], [20, 50]]}}},
     "needs a diameter")])
def test_wrong_data_of_the_shape_is_refused(data, reason):
    with pytest.raises(PartError, match=reason) as e:
        on_ring("dim l", **data)
    assert e.value.rule == "D24" and not isinstance(e.value, TextError)


@pytest.mark.parametrize("text, data", [
    ("dim l", "profile"), ("dim dia d", "profile"), ("extra auto", "profile"),
    ("point P = [20, 0]\ndim c: chamfer P", "profile"),
    ("dim hole f", "frames"), ("dim w: angle f to up", "frames"),
    ("dim w: angles around f_# from up", "frames")])
def test_missing_data_is_named(text, data):
    with pytest.raises(TextError, match=f'"{data}"') as e:
        partdim.read("partdim 0.2\n" + text, {"d": 20, "l": 50})
    assert e.value.rule == "D21" and e.value.line


def test_without_a_shape_one_warning_says_so():
    text = "partdim 0.2\npoint P = [7, 3]\ndim a: dia P\ndim b: dia P"
    b = partdim.read(text)
    assert measured(b) == {"a": 14, "b": 14} and len(b.warnings) == 1
    assert "profile" in b.warnings[0] and b.open is None
    assert not partdim.read("partdim 0.2\nnote \"x\"").warnings


@pytest.mark.parametrize("path", sorted(
    p for p in [*EXAMPLES.glob("*.dim"), *HERE.glob("conformance/0*.dim")]
    if p.stem not in ("flange", "family")), ids=lambda p: p.stem)
def test_0_1_and_0_2_measure_the_same(path):
    """A text of 0.1 with either header, the shape being of no concern."""
    text = path.read_text("utf-8")
    part = re.search(r"^// part: (.*)$", text, re.M)
    part = (HERE / "conformance" / "parts" / part[1] if part
            else partdim_cli.part_of(path))
    data, _ = partdim_cli.read_part(part)
    old, new = (partdim.read(re.sub(r"(?m)^partdim 0..$", f"partdim {v}",
                                    text), **data) for v in ("0.1", "0.2"))
    assert old.dimensions == new.dimensions and old.notes == new.notes
    assert old.lines == new.lines and not old.warnings


@pytest.mark.parametrize("text", [
    "extra auto", "dim l", "dim l: A to B", "dim d: dia A", "table t \"x\"",
    "dim l: A to B below on workshop", "dim l: A to B below ref",
    "each i in 1..2 {\nnote \"x\"\n}", "dim l: A to B left"])
def test_0_1_does_not_know_what_is_new(text):
    with pytest.raises(TextError):
        partdim.read("partdim 0.1\npoint A = [20, 0]\npoint B = [20, 50]\n"
                     + text, {"l": 50, "d": 40}, **RING)


def test_what_is_added_depends_on_the_sheet():
    b = on_ring("extra auto on customer\ndim l")
    assert b.extra == {"workshop": False, "customer": True}
    assert not b.added["workshop"]
    assert [m["name"] for m in b.added["customer"]] == ["auto.d1", "auto.d2"]
    assert [o["value"] for o in b.open["workshop"]] == [20, 40]
    assert not b.open["customer"]


def test_a_tolerance_finds_its_faces():
    b = on_ring("dim dia d, da\ndim l", tolerances={
        "bore": {"fit": "H7", "size": [10, 25]},
        "rim": {"fit": "H7", "size": [20, 25]},
        "width": {"plus": 0.3, "minus": 0, "nominal": 49.8,
                  "distance": [[15, 0], [20, 50]]}})
    assert [m["tolerance"] for m in b.dimensions] == [
        {"fit": "H7"}, {"fit": "H7"}, {"plus": 0.3, "minus": 0}]
    assert b.dimensions[2]["printed"] == "49.8"
    assert len(b.warnings) == 1 and "outside face" in b.warnings[0]


def test_a_hole_is_measured_to_a_frame():
    data = json.loads((HERE / "conformance" / "parts" / "flange.json")
                      .read_text("utf-8"))
    b = partdim.read("partdim 0.2\ndim h: tap_1 to face\ndim q: dia tap_1",
                     **data)
    assert measured(b) == {"h": 28, "q": 6}
    assert b.dimensions[0]["holes"] == [6, None]


@pytest.mark.parametrize("body", [
    "each i in 1..200 {\neach j in 1..200 {\nnote \"x\" when i == 0\n}\n}",
    "each i in 1..200 {\n" + "note \"x\" when i == sum([k for k in l])\n" * 90
    + "}"])
def test_repeating_has_an_end(body):
    start = time.process_time()
    with pytest.raises(TextError, match="computes too much") as e:
        partdim.read("partdim 0.2\n" + body, {"l": list(range(1000))})
    assert e.value.rule == "D22"
    assert time.process_time() - start < 10


def test_everything_in_the_result_is_plain_data(capsys):
    for path in EXAMPLES.glob("*.dim"):
        assert partdim_cli.main([str(path), "--json"]) == 0
        d = json.loads(capsys.readouterr().out)
        spec = (HERE / "SPEC.md").read_text("utf-8")
        for key in d:
            assert f"| `{key}` |" in spec
        for m in d["dimensions"]:
            assert f"`{m['kind']}`" in spec


def test_the_repository_is_in_english():
    """Letters and quotation marks German has and English does not."""
    names = subprocess.run(["git", "-C", str(HERE), "ls-files"],
                           capture_output=True, text=True).stdout.split()
    if not names:
        pytest.skip("needs git")
    german = re.compile("[\u00e4\u00f6\u00fc\u00c4\u00d6\u00dc\u00df"
                        "\u201e\u201c]")
    for name in names:
        if (HERE / name).exists():
            text = (HERE / name).read_text("utf-8")
            assert not german.search(text), name


# ------------------------------- holes of a Partdown part, sinks and threads

PIPE = '''partdown 3
part "T" {
  param d = 30 mm
  sketch s on xy { o = circle(d: 80) }
  tube = extrude(s, 40)
  bore = hole(tube.top, at: [[0, 0]], d: d)
  %s
}'''
THREE = "at: ring(center: [0, 0], d: 60, count: 3)"
ACROSS = "sketch q on yz%s { c = move(circle(d: 6), by: [0, 12]) }\nport = cut(q%s)"


def of_tube(tmp_path, body, text):
    partup()
    f = tmp_path / "t.dim"
    f.write_text(f"partdim 0.2\n{text}")
    f.with_suffix(".part").write_text(PIPE % body)
    d = partdim_cli.read(f)
    return d, {m["name"]: m["printed"] for m in [
        *d.dimensions, *d.added.get("workshop", ())]}


@pytest.mark.parametrize("face", ["top", "bottom"])
@pytest.mark.parametrize("size, printed", [
    ("d: 6", "3x ⌀6.0"), ("d: 6, depth: 15", "3x ⌀6.0x15.0"),
    ("d: 6, counterbore_d: 11, counterbore_depth: 6",
     "3x ⌀6.0 / ⌀11.0x6.0"),
    ("d: 6, depth: 15, countersink_d: 11", "3x ⌀6.0x15.0 / ⌀11.0x90°"),
    ('thread: "M8"', "3x M8"),
    ('thread: "M8", depth: 12', "3x M8 / ⌀6.8x12.0")])
def test_a_hole_of_a_part_says_all_of_it(tmp_path, face, size, printed):
    body = f"h = hole(tube.{face}, {THREE}, {size})"
    d, auto = of_tube(tmp_path, body, "extra auto")
    assert auto["auto.hole1"] == printed and not d.warnings
    assert d.open["workshop"] == []
    d, named = of_tube(tmp_path, body, "dim hole h\ndim w: angle h_1 to h_2")
    assert named == {"h.d": printed, "h.circle": "⌀60.0",
                     "h.pitch": "120.0°", "w": "120.0°"}


@pytest.mark.parametrize("at, how, printed", [
    ("", ", both: true", "2x ⌀6.0"), ("(30)", ", depth: 20", "⌀6.0x15.0")])
def test_holes_across_the_axis_of_a_part(tmp_path, at, how, printed):
    d, m = of_tube(tmp_path, ACROSS % (at, how), "dim hole port\nextra auto")
    assert m["port.d"] == printed and m["port.position"] == "12.0"
    assert m["auto.d1"] == "⌀80.0" and m["auto.d2"] == "⌀30.0"
    assert not d.warnings and d.open["workshop"] == []


def test_a_hole_that_meets_one_across_stays_one(tmp_path):
    d, m = of_tube(tmp_path, f"h = hole(tube.top, {THREE}, d: 5)\n"
                   + ACROSS % ("", ", both: true"), "dim hole h, port")
    assert m["h.d"] == "3x ⌀5.0" and m["port.d"] == "2x ⌀6.0"


def test_a_slanted_hole_of_a_part(tmp_path):
    d, m = of_tube(
        tmp_path, "sketch w on place(origin: [0, 0, 20], z: [0, 0.8, 0.6], "
        "x: [1, 0, 0]) { c = circle(d: 5) }\nlean = cut(w, both: true)",
        "extra auto")
    assert "⌀5.0" in m["auto.hole1"] and not d.warnings


def test_a_name_of_the_text_goes_before_one_of_the_part(tmp_path):
    d, m = of_tube(tmp_path, f"h = hole(tube.top, {THREE}, thread: \"M5\")",
                   "point h = [40, 0]\ndim q: dia h")
    assert m == {"q": "⌀80.0"}


def test_a_bore_is_no_hole_beside_the_axis(tmp_path):
    with pytest.raises(partdim.PartError, match="dim dia"):
        of_tube(tmp_path, "", "dim hole bore")


@pytest.mark.parametrize("thread", [8, "", "M" * 41])
def test_the_thread_of_a_hole_is_a_text(thread):
    with pytest.raises(partdim.PartError, match="thread of hole 1"):
        partdim.read("partdim 0.2\nextra auto", {}, profile=[
            [0, 0], [40, 0], [40, 10], [0, 10]], holes=[
            {"origin": [30, 0, 0], "axis": [0, 0, 1],
             "steps": [[0, 2, 10, 2]], "thread": thread}])


@pytest.mark.parametrize("way", [10, 55, 80])
def test_a_hole_across_in_any_direction_through_another(tmp_path, way):
    c, s = math.cos(math.radians(way)), math.sin(math.radians(way))
    for size in ("both: true", "depth: 20"):
        start = 0 if size[0] == "b" else 38
        d, m = of_tube(
            tmp_path, f"h = hole(tube.top, at: [[{35 * c!r}, {35 * s!r}]], "
            "d: 4)\nsketch q on place(origin: "
            f"[{start * c!r}, {start * s!r}, 24], z: [{c!r}, {s!r}, 0], "
            f"x: [0, 0, 1]) {{ c = circle(d: 3) }}\nport = cut(q, {size})",
            "dim hole h, port")
        assert m["h.d"] == "⌀4.0" and "⌀3.0" in m["port.d"], m
