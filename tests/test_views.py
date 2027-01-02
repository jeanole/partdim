"""Version 0.3: views, and what each of them shows (SPEC-0.3.md)."""
import json
import math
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
    (HEAD + "dim r: radius B about A in F\nchamfer A", "D04"),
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


BENT = """view F = look(from: z)
point P = [0, 50, 0]
point P9 = [0, 50, 9]
point Q = [50 * sin(60), 50 * cos(60), 0]
point Q9 = [50 * sin(60), 50 * cos(60), 9]
point Q2 = [20 * sin(60), 20 * cos(60), 9]
point O = [0, 0, 0]
point X = [30, 0, 4]
frame t = place(origin: Q9, z: [sin(60), cos(60), 0])
view A = section(from: x, up: y, through: P, about: z, to: Q)
view Z = detail(of: A, at: Q9, d: 8)
"""


def test_a_bent_section_turns_its_second_half():
    d = read(BENT + "axis O to Q in A\nnote \"x\" at Q9 in A")
    a, z = d.views[1:]
    assert a["bend"] == pytest.approx(-120)
    for v in (a, z):
        cam = views.camera(d, v)
        assert cam.flat(d.points["P"]) == pytest.approx((0, 50))
        assert cam.flat(d.points["Q9"]) == pytest.approx((-9, -50))
        assert [cam.bend.half(d.points[n]) for n in "OPQX"] == [0, 1, 2, None]
        with pytest.raises(PartError, match="D31"):
            cam.flat(d.points["X"])


def test_what_a_bent_section_measures():
    d = read(BENT + "dim a: Q to Q9 below in A\ndim b: Q2 to Q9 in A\n"
             "dim c: P to Q9 above in A\ndim e: Q2 to Q9 left in Z\n"
             "dim f: dia Q about z0 in A\ndim g: radius Q2 about O in A\n"
             "dim h: angle Q9 from Q to Q2 in A\n"
             "point W = [50 * sin(60), 50 * cos(60), 12]\n"
             "dim i: dia W about t in A".replace("about z0 ", ""))
    assert [round(m["value"], 6) for m in d.dimensions] == pytest.approx(
        [9, 30, 9, 30, 100, math.hypot(20, 9), 90, 6], abs=1e-5)


@pytest.mark.parametrize("about, angle", [("z", 60), ("x", 200), ("y", 35)])
def test_a_hole_in_a_turned_half(about, angle):
    """Its wall is looked for in the cut, whatever axis that bends at."""
    u, v = {"x": ("y", "z"), "y": ("z", "x"), "z": ("x", "y")}[about]

    def along(r):
        p = dict.fromkeys("xyz", 0.0)
        p[u] = r * math.cos(math.radians(angle))
        p[v] = r * math.sin(math.radians(angle))
        return [p[n] for n in "xyz"]
    for start in (40, 0):               # a frame may stand on the axis
        face = {"axis": along(1), "center_mm": along(0), "radius_mm": 3,
                "axial_span_mm": [20, 40], "sense": "concave"}
        d = views.read(
            f"partdim 0.3\nview A = section(from: {v}, through: P, "
            f"up: {u}, about: {about}, to: Q)\ndim d: hole t in A", {},
            {"t": {"origin": along(start), "axis": along(1)}},
            form={"cylinders": [face]},
            points={"P": [float(n == u) for n in "xyz"], "Q": along(30)})
        m = d.dimensions[0]
        flat = views.camera(d, d.views[0]).flat(m["points"][0])
        assert m["printed"] == "⌀6.0"
        assert flat == pytest.approx(
            (flat[0], -start)) and abs(flat[0]) == pytest.approx(3)


@pytest.mark.parametrize("line, rule, code", [
    ("dim a: Q2 to P in A", "D28", "across_bend"),
    ("dim a: Q2 to P left in A", "D28", "across_bend"),
    ("dim a: Q2 to P true in A", "D28", "across_bend"),
    ("dim a: radius Q about P in A", "D28", "across_bend"),
    ("dim a: angle O from P to Q in A", "D28", "across_bend"),
    ("dim a: O to X in A", "D31", "off_halves"),
    ("dim a: O to X below in Z", "D31", "off_halves"),
    ('note "x" at X in A', "D31", "off_halves"),
    ("finish X ra 1 in A", "D31", "off_halves"),
    ("line thin O to X in A", "D31", "off_halves"),
    ("axis ring(center: X, d: 4) in A", "D31", "off_halves"),
    ("flow O to X in A", "D31", "off_halves"),
    ("view Y = detail(of: A, at: X, d: 4)", "D31", "off_halves"),
    ("view B = section(from: x, through: P, about: z)", "D03", "arguments"),
    ("view B = section(from: x, about: z, to: Q)", "D03", "arguments"),
    ("view B = section(from: x, through: O, about: z, to: Q)", "D31",
     "bend_on_axis"),
    ("view B = section(from: x, through: P, about: z, to: O)", "D31",
     "bend_on_axis"),
    ("view B = section(from: y, through: P, about: z, to: Q)", "D31",
     "bend_plane"),
    ("view B = section(from: x, through: P, about: x, to: Q)", "D31",
     "bend_plane"),
    ("view B = section(from: x, through: P, about: z, to: P9)", "D31",
     "bend_same"),
    ("view S = look(from: y)\nview B = section(from: x, through: P, "
     "about: z, to: Q, mark: S)", "D28", "mark_bend"),
    ("view B = section(from: y, through: O, mark: A)", "D28", "mark_bend")])
def test_what_a_bent_section_refuses(line, rule, code):
    with pytest.raises(PartError) as e:
        read(BENT + line)
    assert (e.value.rule, e.value.code) == (rule, code)
    assert e.value.line == 13 + line.count("\n")


def test_the_lines_of_bent_sections():
    read(BENT + "view B = section(from: x, through: P, about: z, to: Q, "
         "mark: F)\nview C = section(from: z, through: P9, mark: A)")
    opposite = read("point P = [0, 5, 0]\npoint Q = [0, -5, 0]\n"
                    "view A = section(from: x, through: P, about: z, to: Q)")
    assert opposite.views[0]["bend"] == pytest.approx(0)


FOLDED = """view F = look(from: z)
point O = [0, 0, 0]
point P = [0, 50, 9]
point R = [0, -50, 0]
point X = [30, 0, 4]
point Q0 = [50 * sin(60), 50 * cos(60), 0]
point Q = [50 * sin(60), 50 * cos(60), 9]
point Q2 = [20 * sin(60), 20 * cos(60), 9]
point S = [50 * sin(150), 50 * cos(150), 20]
frame a = place(origin: Q, z: [sin(60), cos(60), 0])
frame b = place(origin: S, z: [sin(150), cos(150), 1])
frame c = place(origin: X, z: x)
frame low = place(origin: Q0, z: [sin(60), cos(60), 0])
frame bolt = place(origin: Q2, z: z)
frame skew = place(origin: Q, z: x)
frame mid = place(origin: O, z: x)
frame there = place(origin: P, z: y)
view A = section(from: x, through: O, about: z, fold: [a, b, c left], mark: F)
view Z = detail(of: A, at: Q, d: 8)
"""
B = "view B = section(from: x, through: O, about: z, fold: [%s])"


def test_holes_are_turned_into_a_section():
    d = read(FOLDED + "axis Q2 to Q in A")
    a, z = d.views[1:]
    assert "about" not in a and "bend" not in a      # it is not a bent one
    assert a["fold"]["about"] == ((0, 0, 0), (0, 0, 1))
    assert [(h["hole"], h["side"]) for h in a["fold"]["holes"]] == [
        ("a", "right"), ("b", "left"), ("c", "left")]
    assert [h["angle"] for h in a["fold"]["holes"]] == pytest.approx(
        [60, -30, -90])
    for v in (a, z):
        cam = views.camera(d, v)
        assert cam.flat(d.points["P"]) == pytest.approx((50, 9))
        assert cam.flat(d.points["R"]) == pytest.approx((-50, 0))
        assert cam.flat(d.points["Q"]) == pytest.approx((50, 9))
        assert cam.flat(d.points["S"]) == pytest.approx((-50, 20))
        assert cam.flat(d.points["X"]) == pytest.approx((-30, 4))
        assert [cam.fold.half(d.points[n]) for n in "OPRQSX"] == [
            0, 1, 1, 2, 3, 4]
        assert cam.fold.half((10, 1, 0)) is None


def test_what_is_measured_beside_a_folded_hole():
    d = read(FOLDED + "dim a: Q0 to Q right in A\ndim b: Q2 to Q in Z\n"
             "dim c: Q to S right in A\ndim d: P to R above in A\n"
             "dim e: dia Q in A\n"
             "point W = [50 * sin(60), 50 * cos(60), 12]\n"
             "dim f: dia W about a in A")
    assert [round(m["value"], 6) for m in d.dimensions] == pytest.approx(
        [9, 30, 11, 100, 100, 6], abs=1e-5)


@pytest.mark.parametrize("about", "xyz")
@pytest.mark.parametrize("angle", [20, 110, 200, 290])
def test_a_hole_is_turned_about_any_axis_to_the_nearer_side(about, angle):
    u, v = {"x": "yz", "y": "zx", "z": "xy"}[about]

    def at(r, h=0.0):
        p = {about: h, u: r * math.cos(math.radians(angle)),
             v: r * math.sin(math.radians(angle))}
        return [p[n] for n in "xyz"]
    face = {"axis": at(1), "center_mm": at(0, 7), "radius_mm": 3,
            "axial_span_mm": [20, 40], "sense": "concave"}
    d = views.read(
        f"partdim 0.3\npoint O = [0, 0, 0]\nview A = section(from: {v}, "
        f"up: {about}, through: O, about: {about}, fold: [t])\n"
        "dim d: hole t in A", {}, {"t": {"origin": at(40, 7), "axis": at(1)}},
        form={"cylinders": [face]})
    cam = views.camera(d, d.views[0])
    flat = cam.flat(at(40, 7))
    side = d.views[0]["fold"]["holes"][0]["side"]
    assert flat == pytest.approx((40 if side == "right" else -40, 7))
    # the nearer one: it was on this side before the turn
    assert flat[0] * sum(p * q for p, q in zip(at(40), cam.right)) > 0
    wall = cam.flat(d.dimensions[0]["points"][0])
    assert wall[0] == pytest.approx(flat[0]) and abs(
        wall[1] - 7) == pytest.approx(3)


def test_the_sides_follow_the_axis_in_the_picture():
    d = read(FOLDED + "view B = section(from: x, up: y, through: O, about: z, "
             "fold: [a below, bolt below, b])")
    assert [h["side"] for h in d.views[-1]["fold"]["holes"]] == [
        "below", "below", "below"]
    # what lies in the plane already stays there
    d = read(FOLDED + B % "there, a")
    assert [h["angle"] for h in d.views[-1]["fold"]["holes"]] == (
        pytest.approx([0, 60]))


@pytest.mark.parametrize("line, rule, code", [
    ("dim t: Q to P in A", "D28", "across_fold"),
    ("dim t: Q to S above in A", "D28", "across_fold"),
    ("dim t: angle O from P to Q in A", "D28", "across_fold"),
    ("dim t: O to [X] in A".replace("[X]", "Y"), "D31", "off_fold"),
    ('note "x" at Y in A', "D31", "off_fold"),
    ("view Y1 = detail(of: A, at: Y, d: 4)", "D31", "off_fold"),
    (B % "c", "D32", "fold_between"), (B % "a above", "D32", "fold_side"),
    (B % "skew", "D32", "fold_skew"), (B % "mid", "D32", "fold_on_axis"),
    (B % "there left", "D32", "fold_across"),
    (B % "a, low left", "D32", "fold_apart"),
    (B % "a, a", "D03", "argument"), (B % "a down", "D03", "argument"),
    (B % "nix", "D02", "frame"),
    ("view B = section(from: x, through: P, about: z, to: Q, fold: [a])",
     "D32", "fold_bent"),
    ("view B = section(from: x, through: O, fold: [a])", "D03", "arguments"),
    ("view B = section(from: x, about: z, fold: [a])", "D03", "arguments"),
    ("view B = section(from: x, through: X, about: z, fold: [a])", "D32",
     "fold_plane"),
    ("view B = section(from: z, through: O, about: z, fold: [a])", "D32",
     "fold_plane"),
    ("view B = section(from: y, through: O, mark: A)", "D28", "mark_bend")])
def test_what_a_folded_section_refuses(line, rule, code):
    with pytest.raises(PartError) as e:
        read(FOLDED + "point Y = [10, 1, 0]\n" + line)
    assert (e.value.rule, e.value.code) == (rule, code)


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


@pytest.mark.parametrize("name, holes", [("bracket", True), ("bush", False),
                                         ("taps", False), ("elbow", False),
                                         ("folded", False), ("nozzles", False)])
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


@pytest.mark.parametrize("name", ["bush", "taps", "folded"])
def test_the_list_in_the_reference_is_what_is_printed(name, capsys):
    assert partdim_cli.main([str(VIEWS / f"{name}.dim")]) == 0
    page = (DOCS / "reference.md").read_text("utf-8")
    assert capsys.readouterr().out in page


def test_the_rounded_size_in_the_reference():
    part = (DOCS / "reference.md").read_text("utf-8").split(
        "### A standard that rounds")[1]
    text = part.split("```partdim\n")[1].split("```")[0]
    m = views.read(text, {"R": 152, "da": 114.3, "w": 210}).dimensions[0]
    assert (round(m["value"], 6), m["printed"]) == (209.15, "210.0")
    with pytest.raises(PartError) as e:
        views.read(text, {"R": 190, "da": 114.3, "w": 210})
    assert str(e.value) == part.split("```text\n")[1].split("\n")[0]


NOZZLES = {n: {"origin": o, "axis": [0, 1, 0]} for n, o in {
    "a.p": [0, 0, 0], "a.q": [0, 30, 0], "g.b.p": [40, 0, 0]}.items()}


def of_assembly(lines, values=None, **more):
    return views.read("partdim 0.3\nview F = look(from: [0, 0, 1], up: y)\n"
                      + lines, values or {}, NOZZLES, **more)


@pytest.mark.parametrize("line", [
    "dim x: a.p to g.b.p below in F", "dim x: dia g.b.p about a.p in G",
    "dim x: radius g.b.p about a.p in F",
    "dim x: angle a.p from a.q to g.b.p in F", "axis a.p to g.b.p",
    "axis a.q to g.b.p about a.p in F", "axis ring(center: a.p, d: 5) in G",
    "line thin a.p to a.q in F", 'note "x" at g.b.p in F',
    "finish a.p ra 3.2 in F", "flow a.p to g.b.p in F",
    'lettering text("x", height: 3, at: a.p) in F',
    "frame f = place(origin: a.p, z: g.b.p)", "point P = [1, 2] on a.p",
    "view D = detail(of: F, at: g.b.p, d: 5)",
    "view S = section(from: z, through: a.p, about: x, to: a.p)",
    "view S = section(from: a.p, through: g.b.p, mark: F)"])
def test_a_place_of_a_member_is_read_wherever_a_place_is(line):
    if "about: x" in line:              # both on the axis: found, refused
        with pytest.raises(PartError) as e:
            of_assembly(line)
        assert e.value.rule == "D31"
        return
    of_assembly("view G = look(from: y)\n" + line)


def test_a_hole_of_a_member_is_folded():
    d = views.read("partdim 0.3\npoint O = [0, 0, 0]\nview S = section("
                   "from: x, through: O, about: z, fold: [m.tap])", {},
                   {"m.tap": {"origin": [30, 30, 5], "axis": [1, 1, 0]}})
    assert d.views[0]["fold"]["holes"][0]["hole"] == "m.tap"


def test_a_dimension_of_a_member_has_its_value_and_tolerance():
    line = "dim g.b.l: a.p to g.b.p below in F"
    d = of_assembly(line, {"g": {"b": {"l": 40}}},
                    tolerances={"g.b.l": {"plus": 1, "minus": 0}})
    assert d.dimensions[0]["tolerance"]["plus"] == 1 and not d.warnings
    for values in ({"g": {"b": {"L": 41}}}, {"g.b.l": 41}):
        with pytest.raises(PartError) as e:
            of_assembly(line, values)
        assert e.value.code == "differs" and '"g.b.l"' in str(e.value)
    # no number there, or nothing at all: nothing to compare
    for values in ({"g": None}, {"g": {"b": {"l": "x"}}}, {"g": [1]}):
        of_assembly(line, values)


@pytest.mark.parametrize("line, rule, code", [
    ("dim x: a.p to c.p below in F", "D02", "place"),
    ("view S = look(from: a.z)", "D02", "frame"),
    ("dim x: hole a.p in F", "D04", "hole_member"),
    ("point a.z = [0, 0]", "D03", "syntax")])
def test_what_is_refused_of_a_member(line, rule, code):
    with pytest.raises(PartError) as e:
        of_assembly(line, {"a": {"l": 1}})
    assert (e.value.rule, e.value.code) == (rule, code)


def test_a_member_that_is_absent():
    line = 'note "{g.b.l:g}" at g.b.p in F when g != none'
    assert not of_assembly(line, {"g": None}).notes
    assert of_assembly(line, {"g": {"b": {"l": 4}}}).notes[0]["text"] == "4"


def test_the_command_reads_an_assembly_within_an_assembly(tmp_path, capsys):
    def run(values):
        (tmp_path / "a.json").write_text(json.dumps({
            "values": values, "frames": NOZZLES}))
        return partdim_cli.main([str(tmp_path / "a.dim")])

    (tmp_path / "a.dim").write_text(
        "partdim 0.3\nview F = look(from: z)\n"
        'dim g.b.l: a.p to g.b.p below in F\nnote "{g.b.l:g}"\n')
    assert run({"g": {"b": {"l": 40}}}) == 0
    assert "note: 40" in capsys.readouterr().out
    deep = 1
    for _ in range(30):
        deep = {"b": deep}
    for wrong in ({"b": {"l": [[1]]}}, {"b": {"l": 1e99}}, deep):
        assert run({"g": wrong}) == 1
        assert '"g" is' in capsys.readouterr().err


EXTRAS = {"dims": ["n_1.l", "n_2.l", "n_2.angle"], "overall": ["L", "W"],
          "balloons": ["n_1", "n_2"]}


@pytest.mark.parametrize("lines, dims, overall, balloons", [
    ("", 0, 0, 0), ("extra auto", 3, 2, 2), ("extra none", 0, 0, 0),
    ("extra auto dims", 3, 0, 0), ("extra auto\nextra none dims", 0, 2, 2),
    ("extra none dims\nextra auto", 3, 2, 2),
    ("extra auto\nextra none dims on customer", 3, 2, 2),
    ("extra auto\nextra none dims on workshop", 0, 2, 2),
    ("extra auto when 1 > 2", 0, 0, 0),
    ("without n_2.angle\nextra auto", 2, 2, 2),
    ("extra auto\nwithout n_2", 3, 2, 1),
    ("extra auto\nwithout n_2 on customer", 3, 2, 2),
    ("extra auto\nwithout n_9 when 1 > 2", 3, 2, 2),
    ("extra auto\neach i in 1..2 {\nwithout n_#.l\n}", 1, 2, 2),
    # a dimension of the text comes first, where it stands
    ("extra auto\ndim N_1.l: a.p to a.q left in F", 2, 2, 2),
    ("extra auto\ndim l: a.p to a.q left in F", 3, 1, 2),
    ("extra auto\ndim n_1: a.p to a.q left in F", 3, 2, 2),
    ("extra auto\ndim n_1.l: a.p to a.q left in F on customer", 3, 2, 2)])
def test_what_the_host_is_to_add(lines, dims, overall, balloons):
    given = json.dumps(EXTRAS)
    d = of_assembly(lines, extras=EXTRAS)
    assert {k: len(v) for k, v in d.extra.items()} == {
        "dims": dims, "overall": overall, "balloons": balloons}
    assert json.dumps(EXTRAS) == given


@pytest.mark.parametrize("line, extras, rule, code", [
    ("extra auto", None, "D04", "extra_host"),
    ("extra none", None, "D04", "extra_host"),
    ("without n_1", None, "D04", "extra_host"),
    ("extra auto welds", EXTRAS, "D04", "extra_kind"),
    ("extra auto sizes", EXTRAS, "D03", "syntax"),
    ("extra", EXTRAS, "D03", "syntax"),
    ("without n_2.angel", EXTRAS, "D02", "extra_name"),
    ("", {"sizes": []}, "D24", "data"), ("", [], "D24", "data"),
    ("", {"dims": "n_1"}, "D24", "data"), ("", {"dims": ["a b"]}, "D24", "data")])
def test_what_is_refused_of_what_the_host_adds(line, extras, rule, code):
    with pytest.raises(PartError) as e:
        of_assembly(line, extras=extras)
    assert (e.value.rule, e.value.code) == (rule, code)


def test_the_tolerance_of_an_added_dimension_is_not_missed():
    t = {"n_1.l": {"plus": 1, "minus": 1}}
    assert not of_assembly("extra auto", extras=EXTRAS, tolerances=t).warnings
    assert of_assembly("extra auto\nwithout n_1.l", extras=EXTRAS,
                       tolerances=t).warnings


def test_the_command_lists_what_is_to_be_added(capsys):
    case = str(DOCS.parent / "conformance" / "110-what-the-program-adds.dim")
    part = ["--part", str(DOCS.parent / "conformance/parts/extras.json")]
    assert partdim_cli.main([case, *part]) == 0
    out = capsys.readouterr().out
    assert "extra: dims  nozzle_2.l\n" in out and "extra: balloons" in out
    assert partdim_cli.main([case, *part, "--json", "--sheet", "customer"]) == 0
    assert json.loads(capsys.readouterr().out)["extra"] == {
        "dims": ["nozzle_2.l"], "balloons": []}


SEAMS = {"balloons": ["a", "g.b"], "welds": ["a.n1", "a.n2"]}


def test_position_numbers_and_welds_of_the_text():
    d = of_assembly("view L = look(from: left)\nballoon a in F\n"
                    "balloon a at a.q in L\nballoon g.b\n"
                    "each i in 1..2 {\nweld a.n# in L\n}", extras=SEAMS)
    assert d.balloons == [{"name": "a", "view": "F", "at": None},
                          {"name": "a", "view": "L", "at": (0, 30, 0)},
                          {"name": "g.b", "view": "F", "at": None}]
    assert d.welds == [{"name": "a.n1", "view": "L"},
                       {"name": "a.n2", "view": "L"}]
    assert d.extra == {"balloons": [], "welds": []}


@pytest.mark.parametrize("lines, written, balloons, welds", [
    ("extra auto\nballoon a in F", 1, ["g.b"], ["a.n1", "a.n2"]),
    ("weld a.n2 in F\nextra auto", 1, ["a", "g.b"], ["a.n1"]),
    ("extra auto\nballoon a in F on customer", 0, ["a", "g.b"],
     ["a.n1", "a.n2"]),
    ("extra auto\nweld a.n1 in F on workshop", 1, ["a", "g.b"], ["a.n2"]),
    ("extra auto\nballoon z at z.p in F when 1 > 2", 0, ["a", "g.b"],
     ["a.n1", "a.n2"]),
    # these speak only of what is added
    ("balloon a in F\nextra none\nwithout a", 1, [], []),
    # a dimension of that name is something else
    ("extra auto\ndim a.n1: a.p to a.q left in F", 0, ["a", "g.b"],
     ["a.n1", "a.n2"])])
def test_what_the_text_writes_is_not_added(lines, written, balloons, welds):
    d = of_assembly(lines, extras=SEAMS)
    assert len(d.balloons + d.welds) == written
    assert d.extra == {"balloons": balloons, "welds": welds}


@pytest.mark.parametrize("lines, extras, rule, code", [
    ("balloon a in F", None, "D04", "item_kind"),
    ("weld a.n1 in F", {"balloons": ["a"]}, "D04", "item_kind"),
    ("balloon b in F", SEAMS, "D02", "item_name"),
    ("weld a in F", SEAMS, "D02", "item_name"),
    ("balloon a at a.r in F", SEAMS, "D02", "place"),
    ("balloon a in X", SEAMS, "D02", "view"),
    ("weld a.n1 at a.p in F", SEAMS, "D03", "syntax"),
    ('balloon a "7" in F', SEAMS, "D03", "syntax"),
    ("balloon a in F\nballoon a at a.p in F", SEAMS, "D06", "item_twice"),
    ("weld a.n1 in F\nweld a.n1 in F", SEAMS, "D06", "item_twice"),
    # a place off the cut of a bent section
    ("view B = section(from: x, through: a.q, about: z, to: g.b.p)\n"
     "point O = [9, 9, 9]\nballoon a at O in B", SEAMS, "D31", "off_halves")])
def test_what_is_refused_of_position_numbers_and_welds(lines, extras, rule,
                                                       code):
    with pytest.raises(PartError) as e:
        of_assembly(lines, extras=extras)
    assert (e.value.rule, e.value.code) == (rule, code)


def test_the_command_lists_position_numbers_and_welds(capsys):
    cases = DOCS.parent / "conformance"
    case = [str(cases / "113-position-numbers-and-welds.dim"), "--part",
            str(cases / "parts/seams.json")]
    assert partdim_cli.main(case) == 0
    out = capsys.readouterr().out
    assert ("balloon: nozzle_1  in F\nballoon: nozzle_1  at [0, 0, 0]  in L\n"
            "weld: nozzle_1.n1  in F\n") in out
    assert partdim_cli.main([*case, "--json", "--sheet", "customer"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert len(out["balloons"]) == 2 and out["welds"] == []
    assert out["extra"] == {"balloons": ["nozzle_2"],
                            "welds": ["nozzle_1.n1", "nozzle_2.n1"]}


def test_the_parts_list_of_the_example(capsys):
    case = str(DOCS.parent / "examples/views/parts_list.dim")
    assert partdim_cli.main([case]) == 0
    out = capsys.readouterr().out
    assert ("table: list  Parts list\n       Pos | Qty | Part | Material\n"
            "       1 | 1 | Pipe 168.3 x 4.5 | 1.4571\n") in out
    assert out.count("balloon: ") == 3
    assert partdim_cli.main([case, "--sheet", "customer"]) == 0
    assert "table" not in capsys.readouterr().out


def test_the_head_of_a_column_may_come_from_a_value():
    def heads(columns):
        return of_assembly(f'table t "T" columns "{columns}"',
                           {"a": "x | y"}).tables[0]["columns"]
    assert heads("{a} | B") == ["x | y", "B"]    # its | parts nothing
    with pytest.raises(PartError) as e:
        heads("{b} | B")
    assert e.value.rule == "D02"


BOX = {"box": [[-40, 0, 0], [40, 50, 60]]}


def overall(view, side, more="", **given):
    return views.read(
        f"partdim 0.3\npoint P = [20, 0, 10]\npoint Q = [0, 20, 10]\n"
        f"view F = {view}\ndim x: overall {side} in F\n{more}", {}, {},
        **{"form": BOX, **given})


@pytest.mark.parametrize("view, side, value, points", [
    ("look(from: front)", "below", 80, [(-40, 25, 0), (40, 25, 0)]),
    ("look(from: front)", "above", 80, [(-40, 25, 60), (40, 25, 60)]),
    ("look(from: front)", "left", 60, [(-40, 25, 0), (-40, 25, 60)]),
    ("look(from: back)", "below", 80, [(40, 25, 0), (-40, 25, 0)]),
    ("look(from: back)", "right", 60, [(-40, 25, 0), (-40, 25, 60)]),
    ("look(from: top)", "right", 50, [(40, 0, 30), (40, 50, 30)]),
    ("section(from: left, through: P)", "below", 50,
     [(0, 50, 0), (0, 0, 0)]),
    # upright it still runs along z
    ("look(from: front, turn: 30)", "left", 60, None),
    # along the axis of the turn, and on it
    ("section(from: front, through: P, about: z, to: Q)", "left", 60,
     [(0, 0, 0), (0, 0, 60)])])
def test_the_size_of_the_whole_body(view, side, value, points):
    m, = overall(view, side).dimensions
    assert (m["kind"], m["value"], m["overall"]) == ("length", value, True)
    if points:
        assert [tuple(round(c, 6) for c in p) for p in m["points"]] == [
            tuple(map(float, p)) for p in points]


@pytest.mark.parametrize("view, side, form, rule, code", [
    ("look(from: front)", "", BOX, "D03", "overall_side"),
    ("look(from: front)", "true", BOX, "D03", "overall_side"),
    ("look(from: front)", "below", {}, "D21", "missing"),
    ("look(from: front)", "below", {"box": None}, "D21", "missing"),
    ("look(from: front, turn: 30)", "below", BOX, "D28", "overall_aslant"),
    ("look(from: [1, 1, 1])", "left", BOX, "D28", "overall_aslant"),
    ("section(from: front, through: P, about: z, to: Q)", "below", BOX,
     "D28", "across_bend"),
    ("look(from: front)", "below", {"box": [[0, 0, 0], [0, 5, 5]]},
     "D07", "nothing"),
    ("look(from: front)", "below", {"box": [[1, 0, 0], [0, 5, 5]]},
     "D24", "data"),
    ("look(from: front)", "below", {"box": [0, 1]}, "D24", "data"),
    ("look(from: front)", "below", {"box": 5}, "D24", "data")])
def test_what_is_refused_of_the_whole_body(view, side, form, rule, code):
    with pytest.raises(PartError) as e:
        overall(view, side, form=form)
    assert (e.value.rule, e.value.code) == (rule, code)


def test_the_whole_body_stands_in_no_detail():
    with pytest.raises(PartError) as e:
        overall("look(from: front)", "below", "view Z = detail(of: F, at: P, "
                "d: 5)\ndim y: overall below in Z")
    assert e.value.code == "overall_detail"


def test_a_size_of_the_whole_body_is_a_dimension_like_others():
    d = overall("look(from: front)", 'below nominal(81, within: 1) "B <>" ref',
                "extra auto", extras={"overall": ["x", "y"]},
                tolerances={"x": {"plus": 2, "minus": 2}})
    m = d.dimensions[0]
    assert (m["printed"], m["tolerance"]) == ("(B 81.0)",
                                             {"plus": 2, "minus": 2})
    assert d.extra == {"overall": ["y"]} and not d.warnings


def test_the_box_disturbs_neither_a_hole_nor_version_0_2(tmp_path):
    shape = {"profile": [[5, 0], [20, 0], [20, 10], [5, 10]],
             "holes": [{"origin": [12, 0, 0], "axis": [0, 0, 1],
                        "steps": [[0, 2, 10, 2]]}],
             "frames": {"bolt": {"origin": [12, 0, 0], "axis": [0, 0, 1]}},
             "box": [[-20, -20, 0], [20, 20, 10]]}
    (tmp_path / "a.json").write_text(json.dumps(shape))
    (tmp_path / "a.dim").write_text("partdim 0.2\nextra auto\n")
    assert partdim_cli.main([str(tmp_path / "a.dim")]) == 0
    (tmp_path / "a.dim").write_text(
        "partdim 0.3\nview F = look(from: top)\ndim D: overall below in F\n"
        "dim b: hole bolt in F\n")
    assert partdim_cli.main([str(tmp_path / "a.dim")]) == 0


@pytest.mark.parametrize("name, sides", [("bush", (50, 40)),
                                         ("bracket", (80, 60))])
def test_partup_gives_the_box_of_a_part(name, sides, tmp_path):
    if not partdim_partup.program():
        pytest.skip("PartUp is not installed")
    (tmp_path / "a.dim").write_text(
        "partdim 0.3\nview F = look(from: [0, -1, 0], up: z)\n"
        "dim x1: overall below in F\ndim x2: overall left in F\n")
    d = partdim_cli.read_views(tmp_path / "a.dim",
                               DOCS.parent / f"examples/views/{name}.part")
    assert [round(m["value"], 6) for m in d.dimensions] == list(sides)


@pytest.mark.parametrize("lines, codes", [
    ("", []), ("extra none", []), ("balloon a in F\nballoon g.b in F", []),
    ("balloon a in F", [("no_balloon", "g.b")]),
    ("balloon g.b in F\nextra none balloons", [("no_balloon", "a")]),
    ("weld a.n2 in F", [("no_weld", "a.n1")]),
    ("balloon a in F\nweld a.n1 in F",
     [("no_balloon", "g.b"), ("no_weld", "a.n2")]),
    # the other is added, or left out on purpose
    ("balloon a in F\nextra auto", []), ("balloon a in F\nwithout g.b", []),
    ("balloon a in F\nextra auto\nwithout g.b", []),
    ("balloon a in F\nextra auto welds", [("no_balloon", "g.b")]),
    ("balloon a in F\nballoon g.b at a.p in F on customer", []),
    ("balloon a in F\nballoon g.b in F when 1 > 2", []),
    ("balloon a in F\nwithout g.b on customer", [("no_balloon", "g.b")]),
    # a line of another kind says nothing of it
    ("weld a.n1 in F\nballoon a.n2 in F on customer", [("no_weld", "a.n2")]),
    # this sheet writes none
    ("balloon a in F on customer", [])])
def test_what_is_missing_beside_what_the_text_writes(lines, codes):
    d = of_assembly(lines, extras=SEAMS)
    assert [(w.code, w.params["name"]) for w in d.warnings] == codes
