"""What a host application builds on: SPEC.md, section 6.1."""
import ast
import pathlib
import re
import string

import pytest

import partdim
from partdim_expr import MAX_WORK

HERE = pathlib.Path(__file__).parent.parent
BLOCK = {"values": {"d": 20, "da": 40, "l": 30},
         "profile": [[10, 0], [20, 0], [20, 30], [10, 30]],
         "frames": {"tap": {"origin": [20, 0, 15], "axis": [1, 0, 0]}},
         "holes": [{"origin": [0, 0, 15], "axis": [1, 0, 0],
                    "steps": [[10, 3, 20, 3]]}]}


def read(text, **more):
    return partdim.read("partdim 0.2\n" + text, **{**BLOCK, **more})


def used_codes() -> dict:
    """``{code: names of its params}`` of all that the sources say."""
    out = {}
    for path in HERE.glob("partdim*.py"):
        for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(n, ast.Call):
                continue
            names = {k.arg: k.value for k in n.keywords}
            code = names.pop("code", None)
            if code is None and getattr(n.func, "id", "") in (
                    "Message", "_Cannot"):
                code = n.args[0]
            if isinstance(code, ast.Constant):
                out.setdefault(code.value, []).append(
                    set(names) - {"rule", "line"})
    return out


def test_every_code_has_its_words_and_its_params():
    used = used_codes()
    assert set(used) == set(partdim.MESSAGES)
    for code, calls in used.items():
        assert len(set(map(frozenset, calls))) == 1, code
        words = partdim.MESSAGES[code]
        if isinstance(words, str):
            assert {f for _t, f, _s, _c in string.Formatter().parse(words)
                    if f} <= calls[0], code


def test_no_message_of_the_language_lacks_a_code():
    """A host shows its own words for them: the files a part is read from
    (partdim_partdown, partdim_partup, the command line) are not for hosts."""
    for name in ("partdim", "partdim_auto", "partdim_expr", "partdim_shape"):
        text = (HERE / f"{name}.py").read_text(encoding="utf-8")
        assert not re.findall(r"(?:PartError|TextError|warnings\.append)"
                              r"""\(\s*f?["']""", text), name


def test_a_host_says_it_in_its_own_words():
    with pytest.raises(partdim.TextError) as e:
        read("\ndim l: A to B below", points={"A": [10, 0], "B": [10, 30]},
             values={"l": 31})
    e = e.value
    assert (e.code, e.line, e.params) == (
        "differs", 3, {"name": "l", "measured": 30, "value": 31})
    own = {"differs": "{name} is {measured:g} and not {value:g}"}
    assert partdim.say(e, own) == "l is 30 and not 31"
    assert partdim.say(e, {}) == e.message
    assert str(e) == f"line 3: {e.message} [D01]"


def test_a_reason_inside_a_message_is_said_too():
    with pytest.raises(partdim.TextError) as e:
        read('note "{x:g}" when "a" * 3 == "aaa"')
    table = {**partdim.MESSAGES, "compute": "refused: {reason}",
             "times_text": "text times number"}
    assert partdim.say(e.value, table) == "refused: text times number"
    with pytest.raises(partdim.PartError) as e:
        read("", tolerances={"t": {"plus": 1, "minus": 1, "size": "Q"}})
    table = {**partdim.MESSAGES, "place": "where is {name}?"}
    assert partdim.say(e.value, table) == 'the tolerance "t": where is Q?'


def test_a_warning_is_a_text_with_a_code():
    d = read("", tolerances={"other": {"fit": "H7"}})
    w = d.warnings[0]
    assert isinstance(w, str) and "stands in no drawing" in w
    assert (w.code, w.params) == ("unshown", {"name": "other"})
    assert partdim.say(w, {"unshown": "{name} is missing"}) == "other is missing"
    assert partdim.say("plain", {}) == "plain"


def test_the_shape_answers_a_drawing():
    s = read("").shape
    assert s.ends == (0, 30)
    assert sorted(s.cylinders) == [(10, 0, 30, True), (20, 0, 30, False)]
    assert s.hole_of("tap") == 0 and s.name_of(0) == "tap"
    g, = s.groups
    assert not g.axial and g.diameter == 6 and g.angles == [0]
    assert partdim.Shape(profile=BLOCK["profile"]).corners == s.corners


def test_a_value_is_looked_up_on_the_shape():
    s = read("").shape
    d, = partdim.lookup(s, 20, True)
    assert d["kind"] == "diameter" and d["points"][0][0] == 10
    assert partdim.lookup(s, 30)[0]["kind"] == "length"
    assert partdim.lookup(s, 31) == [] == partdim.lookup(s, 30, True)


def test_an_added_dimension_carries_the_tolerance_of_its_faces():
    fit = {"bore": {"fit": "H7", "size": [10, 0]}}
    d = read("extra auto on workshop", tolerances=fit)
    bore = next(m for m in d.added["workshop"] if m["value"] == 20)
    assert bore["tolerance"] == {"fit": "H7"}
    assert all(m["tolerance"] is None for m in d.added["workshop"]
               if m is not bore)
    # it may find no room, so the text should still name it
    assert [w.code for w in d.warnings] == ["unshown"]
    assert not read("dim dia d", tolerances=fit).warnings


def test_what_points_at_the_shape_keeps_its_order():
    d = read('note "x" at A\nfinish A ra 3.2\nnote "beside"',
             points={"A": [20, 0]})
    assert [e["name"] for e in d.at_shape] == ["note.a", "ra.a"]
    assert d.at_shape[1] is d.finishes[0] and len(d.notes) == 2


def test_the_table_of_a_host_keeps_its_columns():
    class Rows(list):
        columns = ("nr", "d")

    text = "each b in rows[nr: 1] {\nnote \"{b.d:g}\"\n}"
    assert not read(text, values={"rows": Rows()}).notes
    assert read(text, values={"rows": Rows([{"nr": 1, "d": 5}])}).notes[0][
        "text"] == "5"
    with pytest.raises(partdim.TextError, match='no column "x"'):
        read("note \"a\" when rows.x == 1", values={"rows": Rows()})


def test_a_host_learns_what_a_text_took():
    small = read('note "a"').work
    large = read('each i in 1..90 {\nnote "a"\n}').work
    assert 0 < small < large < MAX_WORK


def test_the_documented_names_are_the_public_ones():
    text = (HERE / "SPEC.md").read_text(encoding="utf-8")
    part = text.split("### 6.1")[1].split("\n## ")[0]
    for name in partdim.__all__:
        assert hasattr(partdim, name)
        assert re.search(rf"\b{name}s?\b", part), name
