"""Version 0.3: views, and what each of them shows (SPEC-0.3.md)."""
import json
import pathlib

import pytest

import partdim
import partdim_cli
import partdim_partup
import partdim_views as views
from partdim import PartError, TextError

VIEWS = pathlib.Path(__file__).parent.parent / "examples" / "views"
HEAD = ("view F = look(from: front)\npoint A = [0, 0, 0]\n"
        "point B = [30, 0, 40]\n")


def read(text, frames=None, **values):
    return views.read("partdim 0.3\n" + text, values, frames)


def cameras(head=""):
    d = read(head + "\n".join(f"view {s} = look(from: {s})"
                              for s in views.SIX_VIEWS))
    return {v["name"]: (v["from"], v["up"]) for v in d.views}


def test_the_six_views_are_partdowns():
    found = cameras()
    assert found == {
        "front": ((0, -1, 0), (0, 0, 1)), "back": ((0, 1, 0), (0, 0, 1)),
        "left": ((-1, 0, 0), (0, 0, 1)), "right": ((1, 0, 0), (0, 0, 1)),
        "top": ((0, 0, 1), (0, 1, 0)), "bottom": ((0, 0, -1), (0, -1, 0))}
    for name, (start, up) in found.items():
        assert views.default_up(start) == up, name


def test_a_part_may_state_another_front():
    found = cameras("front from left up y\n")
    assert found["front"] == ((-1, 0, 0), (0, 1, 0))
    assert found["right"] == ((0, 0, 1), (0, 1, 0))
    assert views.front_of(read("front up x")) == ((0, -1, 0), (1, 0, 0))
    assert views.front_of(read("")) == views.FRONT


@pytest.mark.parametrize("text, rule", [
    ("front up y", "D23"), ("front from [0, 0, 0]", "D23"),
    ("front from top\nfront from right", "D06"),
    ("view S = look(from: left, up: x)", "D23"),
    ("view S = look(from: left, up: y, up: z)", "D03"),
    ("view S = detail(at: A, d: 5)", "D02"),
    (HEAD + "view S = detail(at: A, d: 0)", "D23"),
    (HEAD + "view S = section(from: top, mark: X)", "D02"),
    (HEAD + "dim l: A to B in X", "D02"),
    (HEAD + "dim l: A to B in F\ndim L: A to B in F", "D06"),
    (HEAD + "dim r: radius B about A in F\nextra auto", "D04"),
    (HEAD + 'dim l: A to B "<> %%p0.1" in F', "D29"),
    (HEAD + "point C = [1, 2, 3] on yz", "D23"),
    (HEAD + "dim h: hole bolt in F", "D02"),
    ("frame g = place(origin: [0, 0, 0], z: x, x: x)", "D23")])
def test_what_is_refused(text, rule):
    with pytest.raises(PartError) as e:
        read(text)
    assert e.value.rule == rule and e.value.line


def test_only_a_file_of_its_version():
    for text in ("", "partdim 0.2\n"):
        with pytest.raises(TextError) as e:
            views.read(text, {})
        assert e.value.code == "header_views"
    with pytest.raises(TextError, match="partdim_views"):
        partdim.read("partdim 0.3\n")


def test_a_message_names_the_line_of_the_dimension():
    with pytest.raises(PartError) as e:
        read(HEAD + "// here\ndim l: A to B in F\npoint C = [1, 1]", l=51)
    assert (e.value.code, e.value.line) == ("differs", 6)


def test_a_frame_is_placed_as_in_partdown():
    d = read("point O = [1, 0, 0]\n"
             "frame f = place(origin: O, z: [2, 0, 0], x: [1, 1, 0])\n"
             "point A = [5, 2] on f\n"
             "point B = [5, 2] on place(origin: [0, 0, 1], z: z)\n"
             "view S = look(from: f)")
    assert d.points["A"] == pytest.approx((1, 5, 2))
    assert d.points["B"] == pytest.approx((5, 2, 1))
    assert d.views[0]["from"] == (1, 0, 0)


def test_the_frames_of_the_part_are_checked_and_kept():
    frames = {"bore": {"origin": [0, 0, 5], "axis": [0, 2, 0]}}
    d = read("point A = [1, 2] on bore", frames)
    assert frames["bore"] == {"origin": [0, 0, 5], "axis": [0, 2, 0]}
    assert d.points["A"] == pytest.approx((1, 0, 3))
    d = read("point A = [1, 2] on bore",
             {"bore": {"origin": [0, 0, 5], "axis": [0, 1, 0],
                       "x": [0, 0, 3]}})
    assert d.points["A"] == pytest.approx((2, 0, 6))
    for bad in ({"origin": [0, 0]}, {"origin": [0, 0, 0], "axis": [0, 0, 0]},
                {"origin": [0, 0, 0], "axis": [0, 0, 1], "x": "z"}, 5):
        with pytest.raises(PartError, match="D24"):
            read("", {"bore": bad})


def test_the_camera_says_where_a_point_lies():
    d = read(HEAD + "view Z = detail(of: F, at: B, d: 5)")
    for v in d.views:                   # a detail looks as what it enlarges
        assert views.camera(d, v).flat((30, 7, 40)) == (30, 40)


def test_sides_radii_and_brackets():
    d = read(HEAD + "point C = [30, 9, 40]\ndim a: A to B below in F\n"
             "dim c: A to B in F\ndim r: radius B about A ref in F\n"
             "dim t: A to C true in F")
    assert [m["printed"] for m in d.dimensions] == [
        "30.0", "50.0", "(R50.0)", "50.8"]


def test_a_nominal_is_printed_and_checked():
    line = 'dim w: A to B left nominal(w, within: 1) "<> high" ref in F'
    d = read(HEAD + line, w=40.9)
    m = d.dimensions[0]
    assert (m["value"], m["nominal"], m["printed"]) == (
        40, 40.9, "(40.9 high)")
    assert "within" not in m
    d = read(HEAD + "dim a: dia B nominal(61, within: 1) in F\n"
             "dim r: radius B about A nominal(max(50.5, 1), within: 2 / 4) "
             "in F\ndim b: A to B below in F")
    assert [m["printed"] for m in d.dimensions] == ["⌀61.0", "R50.5", "30.0"]
    assert "nominal" not in d.dimensions[2]


@pytest.mark.parametrize("line, rule, code", [
    ("left nominal(w, within: 1)", "D30", "nominal_off"),
    ("left nominal(40.5, within: 1)", "D01", "nominal_value"),
    ("left nominal(w)", "D03", "arguments"),
    ("left nominal(w, 1)", "D03", "arguments"),
    ("left nominal(w, within: 1, within: 2)", "D03", "arguments"),
    ("left nominal(w, within: 0)", "D23", "nominal_size"),
    ("nominal(w, within: 1) left", "D03", "syntax"),
    ("left nominal", "D03", "syntax")])
def test_a_nominal_that_is_refused(line, rule, code):
    with pytest.raises(PartError) as e:
        read(HEAD + f"dim w: A to B {line} in F", w=42)
    assert (e.value.rule, e.value.code, e.value.line) == (rule, code, 5)
    assert "\0" not in str(e.value)


def test_a_nominal_belongs_to_no_angle():
    with pytest.raises(PartError) as e:
        read(HEAD + "point C = [30, 0, 0]\n"
             "dim w: angle A from B to C nominal(53, within: 1) in F")
    assert e.value.code == "nominal_kind"


def test_a_nominal_and_the_tolerance_of_the_part():
    def one(line, **t):
        return views.read(f"partdim 0.3\n{HEAD}dim h: A to B left {line}in F",
                          {}, tolerances={"h": t}).dimensions[0]
    wide, own = {"plus": 1, "minus": 1}, "nominal(40.9, within: 2) "
    assert one("", nominal=40.9, **wide)["printed"] == "40.9"
    assert one(own, **wide)["printed"] == "40.9"
    assert one(own, nominal=40.9, **wide)["nominal"] == 40.9
    assert one("nominal(40, within: 1) ", fit="H7")["printed"] == "40.0"
    for line, t, code in (
            ("", {"nominal": 42, **wide}, "tolerance_outside"),
            (own, {"plus": 0.1, "minus": 0.1}, "tolerance_outside"),
            (own, {"fit": "H7"}, "tolerance_outside"),
            (own, {"nominal": 40.5, **wide}, "nominal_two"),
            ("", {"nominal": 40, "fit": "H7"}, "tolerance_place"),
            ("", {"nominal": "x", **wide}, "tolerance")):
        with pytest.raises(PartError) as e:
            one(line, **t)
        assert e.value.code == code


def test_a_dimension_of_the_other_sheet_shows_its_tolerance_there():
    text = "partdim 0.3\n" + HEAD + "dim l: A to B in F on customer"
    fit = {"l": {"plus": 0.1, "minus": 0}}
    for sheet, count in (("workshop", 0), ("customer", 1)):
        d = views.read(text, {}, sheet=sheet, tolerances=fit)
        assert len(d.dimensions) == count and not d.warnings
    d = views.read("partdim 0.3", {}, tolerances=fit)
    assert [w.code for w in d.warnings] == ["unshown"]


def test_holes_of_a_part_that_does_not_turn():
    def face(x, long=8):
        return {"axis": [0, 0, 1], "center_mm": [x, 0, 4], "radius_mm": 4.5,
                "axial_span_mm": [0, long], "sense": "concave"}
    text = ("partdim 0.3\nview T = look(from: top)\n"
            "frame h = place(origin: [20, 0, 0], z: z)\ndim d: hole h in T")
    d = views.read(text, {"d": 9}, form={
        "cylinders": [face(20), face(-20), face(40, 5)]})
    assert d.dimensions[0]["printed"] == "2x ⌀9.0"
    with pytest.raises(PartError, match="no hole"):
        views.read(text, {}, form={"cylinders": [face(40)]})


def test_a_text_is_limited():
    with pytest.raises(TextError, match="D22"):
        read('each i in 1..150 {\nnote "a"\n}')
    with pytest.raises(TextError, match="D22"):
        read("\n".join(f"view V{i} = look(from: top)" for i in range(13)))


@pytest.mark.parametrize("name, holes", [("bracket", True), ("bush", False)])
def test_the_examples(name, holes, capsys):
    if holes and not partdim_partup.program():
        pytest.skip("PartUp is not installed")
    file = str(VIEWS / f"{name}.dim")
    assert partdim_cli.main([file]) == 0
    out = capsys.readouterr()
    assert "view: F  look from" in out.out and not out.err
    if holes:
        assert "2x ⌀9.0" in out.out
    assert partdim_cli.main([file, "--json", "--sheet", "customer"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["sheet"] == "customer" and data["dimensions"][0]["value"]


def test_the_examples_fit_another_size():
    d = partdim_cli.read_views(VIEWS / "bush.dim", overrides={"l": 55.0})
    assert d.dimensions[0]["printed"] == "55.0"


DOCS = VIEWS.parent.parent / "docs"


def test_the_card_names_every_statement():
    card = (DOCS / "cheatsheet.md").read_text("utf-8")
    text = card.split("## Version 0.3")[1].split("\n## ")[0]
    for word in views.STATEMENTS:
        assert f"\n{word}" in text or f", {word}" in text, word
    for names in views.ARGUMENTS.values():
        for name in names:
            assert f"{name}:" in text, name


@pytest.mark.parametrize("line", [
    'dim a: A to B below "<> x" ref in F', "dim a: A to B true in F",
    'dim a: A to B left nominal(40.2, within: 1) "<> x" ref in F',
    "dim a: dia P about h in F", "dim a: radius P about A in F",
    "dim a: angle A from P to B in F", "axis A to B", "axis A to B about P",
    "axis ring(d: 9) in F", "line hidden A to B in F", 'note "x" at A in F',
    'finish A ra 3.2 to 6.3 "x" in F on workshop when 1 < 2',
    "flow A to B in F", "point Q = [1, 2] on xy(5)", "let k = 3 * 2",
    "view S = section(from: right, through: A, mark: F, behind: false)",
    'view S = look(from: h, turn: 30, title: "x", hidden: true, under: F)'])
def test_what_the_card_shows_is_read(line):
    read(HEAD + "point P = [5, 0, 0]\n"
         "frame h = place(origin: A, z: y, x: x)\n" + line)


def test_the_message_in_the_reference():
    page = (DOCS / "reference.md").read_text("utf-8")
    message = page.split("shows foreshortened is refused:\n\n```text\n")[1]
    text = ("view F = look(from: front)\n" + "\n" * 4
            + "point A = [0, 0, 0]\npoint T = [80, 50, 0]\n"
            "dim t: A to T in F")
    with pytest.raises(PartError) as e:
        read(text)
    assert str(e.value) == message.split("\n")[0]


def test_the_list_in_the_reference_is_what_is_printed(capsys):
    assert partdim_cli.main([str(VIEWS / "bush.dim")]) == 0
    page = (DOCS / "reference.md").read_text("utf-8")
    assert capsys.readouterr().out in page
