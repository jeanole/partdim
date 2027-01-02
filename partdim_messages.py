"""What PartDim says, by code.

:data:`MESSAGES` is a format string over the ``params`` of an error, or a
function of them. A program that speaks another language keeps a table of its
own with the same codes and asks :func:`say`; codes and the names of their
params stay, the words here may change.
"""
from __future__ import annotations


def _where(p: dict) -> str:
    return (f'no point "{p["name"]}"'
            + (f' and no frame "{p["name"]}"' if p["frames"] else ""))


def _unread(p: dict) -> str:
    return (f'"{p["name"]}" stands in the part but could not be read '
            f'({p["reason"]}); give it with --set {p["name"]}=…')


MESSAGES = {
    # the text: its lines, blocks and statements
    "header": 'a PartDim file begins with "partdim 0.2" (or "partdim 0.1"; '
              '"partdim 0.3" is read by partdim_views.read)',
    "text_long": "the text has more than {limit} lines",
    "statement_long": "more than {limit} characters",
    "statement_open": "the statement does not end",
    "block_end": '"}}" ends nothing',
    "block_open": 'the block does not end: a "}}" is missing',
    "blocks_nested": "more than {limit} blocks inside one another",
    "statement": '"{word}" is no statement of PartDim{version}: {known}',
    "syntax": '"{text}" cannot be read',
    "syntax_text": '"{text}" cannot be read: a text belongs to one size, '
                   "dim l or dim dia d",
    "syntax_side": '"{name}: … {side}" cannot be read: above and below '
                   "belong to a length, left and right to a diameter or a "
                   "distance across the axis",
    "two_when": 'more than one "when"',
    "each": '"each … in" goes over rows, a list or 1..n',
    "each_count": "a count is first..last, whole numbers, at most {limit}",
    "name_number": '"{{{text}}}" is no number of a name',
    "work": "the text computes too much: too many repetitions",
    "too_many": "more than {limit} {what}: no drawing carries that",
    # expressions and the texts they stand in
    "name": '"{name}" is not known',
    "unread": _unread,
    "word": '"{name}" is a word of the language and a value of the part',
    "column": 'there is no column "{column}"',
    "table_column": 'the table has no column "{column}"',
    "key": '{value!r} cannot be looked up in the column "{column}"',
    "select": "a row is looked up as table[column: value]",
    "for": '"for … in" goes over rows or a list',
    "entry": "there is no entry {index}",
    "list_nested": "a list is nested too deep",
    "expression": '"{text}" is no expression',
    "expression_long": "the expression computes too long",
    "not_allowed": "this is not allowed in an expression",
    "comparison": "this comparison is not allowed",
    "finite": "this is no finite number up to 1e15",
    "compute": '"{text}" cannot be computed ({reason})',
    # why something cannot be computed: ``reason_code`` of "compute"
    "times_text": "a text cannot be multiplied",
    "too_long": "too long",
    "digits": "12 digits at most",
    "placeholder": '"{text}" is no placeholder: {{name}}, {{name:g}} or '
                   "{{name:.1f}}",
    "placeholder_value": '"{name}" is no single value',
    "placeholder_format": '"{text}" does not fit its value',
    "message_long": "the text is too long",
    "number": "{what}: {value!r} is no number up to {limit:g}",
    "point": "a point is [r, z], two numbers",
    # version 0.3: views (partdim_views)
    "header_views": 'here a file begins with "partdim 0.3"',
    "view_first": 'there is no view yet: first view S = section(from: front)',
    "view": 'there is no view "{name}" yet',
    "front_once": '"front" stands once, before the first view',
    "place_2_3": "{what} has two numbers [r, z] or three [x, y, z]",
    "plane_point": '"on" takes a point [u, v]',
    "direction": "a direction is x, y or z, a frame, or [x, y, z] as in "
                 "Partdown; a view may also look from front, back, left, "
                 "right, top or bottom",
    "up_along": "what is up may not run along the view",
    "detail_detail": "a detail of a detail",
    "tolerance_text": '"{name}" states a tolerance: it belongs to the part, '
                      "the dimension of its name prints it",
    "nominal_size": "nominal(…) has a value above 0 and a within above 0",
    "nominal_kind": '"{name}": nominal(…) belongs to a length, a diameter or '
                    "a radius",
    "nominal_off": 'the dimension "{name}" measures {measured:.10g}, more '
                   "than {within:.10g} off its nominal {nominal:.10g}",
    "nominal_value": 'the dimension "{name}" has the nominal {nominal:.10g}, '
                     "the value is {value:.10g}",
    "nominal_two": 'the dimension "{name}" has the nominal {nominal:.10g}, '
                   "the tolerance of this name {tolerance:.10g}",
    "hole_member": '"{name}": the holes of one part of an assembly are not '
                   "counted yet",
    "hole_none": 'the part has no hole at "{name}"',
    "axis_aslant": '"{name}": the view {view} looks at the axis at a slant',
    "foreshortened": '"{name}": the view {view} shows {shown:.2f} of '
                     "{length:.2f} mm, foreshortened",
    "off_halves": "the place {place} lies on neither half of the section "
                  "{view}",
    "across_bend": '"{name}" reaches from one half of the section {view} into '
                   "the other: only a length along its axis is true there",
    "bend_on_axis": "the section {name}: {argument} lies on the axis it bends "
                    "at",
    "bend_plane": "the section {name}: the axis it bends at and through have "
                  "to lie in one plane, square to the direction it is seen "
                  "from",
    "bend_same": "the section {name}: through and to lie in the same half",
    "mark_bend": "the line of the section {name} cannot stand in the view "
                 "{view}: that of a bent one needs a view along its axis, and "
                 "on a bent or folded one stands only a line square to its "
                 "axis",
    "off_fold": "the place {place} lies neither in the plane of the section "
                "{view} nor in that of a hole turned into it",
    "across_fold": '"{name}" joins places that the section {view} turns by '
                   "different angles: only a length along its axis is true "
                   "there",
    "fold_bent": "the section {name}: fold and to do not go together",
    "fold_plane": "the section {name}: the axis its holes are turned about "
                  "has to lie in its plane",
    "fold_on_axis": "the section {name}: the hole {hole} starts on the axis it "
                    "would be turned about, so it lies on no side of it",
    "fold_skew": "the section {name}: the axis of the hole {hole} does not "
                 "lie in one plane with the axis it would be turned about",
    "fold_between": "the section {name}: the hole {hole} is as near to one "
                    "half as to the other: say which, {sides}",
    "fold_side": "the section {name}: the hole {hole} cannot be turned "
                 "{side}, its halves are {sides}",
    "fold_across": "the section {name}: the hole {hole} lies in its plane "
                   "already, on the other side",
    "fold_apart": "the section {name}: the holes {other} and {hole} lie in "
                  "one half plane and cannot be turned to different sides",
    "mark_aslant": "the section {name} does not stand square to the view "
                   "{view}",
    # what a statement names or says
    "sheet": 'there is no sheet "{name}": on workshop or on customer',
    "exists": 'the {what} "{name}" exists already',
    "table": 'there is no table "{name}" yet: first table {name} "Title"',
    "cells": 'the row has {cells} cells, the table "{name}" has {count} '
             "columns: {columns}",
    "detail": 'there is no detail "{name}" yet: first view {name} = '
              "detail(at: P, dia: 8)",
    "detail_size": "a detail has a dia above 0 and a scale above 1",
    "detail_note": 'in a detail a note needs its place: note "…" at P in '
                   "{detail}",
    "detail_kind": 'the dimension "{name}" cannot stand in a detail: only a '
                   "length or an angle can",
    "detail_outside": lambda p: (
        ("the dimension " if p["dimension"] else "")
        + f'"{p["name"]}" does not stand in the detail {p["detail"]}'),
    "mark": "mark ring has a dia above 0 and a count from 1 to {limit}",
    "ra": "ra is above 0",
    "flow": "the flow runs along the axis; both stand at the same height "
            "here",
    "argument": '"{text}" has no place in these brackets',
    "arguments": "the brackets need {needed}",
    "extra_host": '"{word}": this program adds nothing by itself',
    "extra_kind": "this program adds no {kind}",
    "extra_name": 'this program adds nothing called "{name}"',
    "item_kind": '"{word}": this program hands over no {kind}',
    "item_name": '"{word}": this program has nothing called "{name}"',
    "item_twice": 'the {word} "{name}" stands in the view {view} already',
    "overall_side": 'the dimension "{name}": overall needs its side: above, '
                    "below, left or right",
    "overall_detail": 'the dimension "{name}": the detail {view} does not '
                      "show the whole body",
    "overall_aslant": 'the dimension "{name}": in the view {view} this side '
                      "runs along none of x, y and z, and only along those "
                      "the size of the whole body is known",
    # what the shape has
    "place": _where,
    "frame": 'no frame "{name}"',
    "frame_numbered": 'the shape has no frame "{name}"',
    "frame_off": '"{name}" stands on no plane face and no hole of the shape',
    "frame_axis": '"{name}" stands on the axis and points along it: it has '
                  "no angle around it",
    "hole": 'the shape has no hole at "{name}"',
    "chamfer": 'the shape has no chamfer at "{name}"',
    "off_shape": '"{name}" [{r:g}, {z:g}] does not lie on the shape',
    "no_face": lambda p: (f'[{p["r"]:g}, {p["z"]:g}] lies on no '
                          f'{"cylinder" if p["cylinder"] else "plane face"} '
                          "of the shape"),
    "value": '"{name}" is no value of the part',
    "size": lambda p: ("the shape has no "
                       f'{"diameter" if p["diameter"] else "length"} '
                       f'{p["name"]} = {p["value"]:.10g}'),
    "missing": '{what} needs "{data}" of the part, which was not given',
    # what a dimension measures
    "nothing": 'the dimension "{name}" measures nothing: its points lie on '
               "one another or on one line",
    "nothing_around": 'the dimension "{name}" measures nothing: {who} point '
                      "the same way",
    "differs": 'the dimension "{name}" measures {measured:.10g}, the value '
               "is {value:.10g}",
    "differs_number": 'the dimension "{name}" measures {measured:.10g}, the '
                      "value {value!r} is no number",
    "spelling": lambda p: (f'"{p["name"]}" can mean '
                           f'{" or ".join(p["names"])}: spell it as the part '
                           "does"),
    # tolerances
    "tolerance": 'the tolerance "{name}": {cause}',
    "tolerance_form": 'the tolerance "{name}" is neither a fit nor a pair of '
                      "plus and minus",
    "tolerance_place": 'the tolerance "{name}" says beside fit or plus and '
                       "minus where it holds: size or distance, and with "
                       "plus and minus perhaps nominal",
    "tolerance_fit": 'the tolerance "{name}": a fit needs a diameter',
    "tolerance_ends": 'the tolerance "{name}": a distance has two ends',
    "tolerance_shape": 'the tolerance "{name}" says where it holds: that '
                       'needs "profile" of the part, which was not given',
    "tolerance_hole": 'the tolerance "{name}": the diameter of a hole beside '
                      "or across the axis is not covered",
    "tolerance_nothing": 'the tolerance "{name}" holds for nothing',
    "tolerance_two": '"{other}" and "{name}" give one size different '
                     "tolerances",
    "tolerance_holes": 'the dimension "{name}" stands for {count} holes, the '
                       "tolerance of this name holds for one",
    "tolerance_other": 'the dimension "{name}" does not measure what the '
                       "tolerance of this name holds for",
    "tolerance_outside": '"{name}" measures {measured:.10g}, outside its '
                         "tolerance around {nominal:.10g}",
    "tolerance_value": 'the tolerance "{name}" holds for {measured:.10g}, '
                       "the value is {value:.10g}",
    # the data of the part
    "data": "{reason}",
    "data_many": "more than {limit} {what}",
    "past_axis": "hole {number} runs past the axis of the part: that is not "
                 "covered",
    # warnings
    "unchecked": "not checked against the shape: the part gives no "
                 '"profile"',
    "partial": "faces of the part that the half section and the holes do not "
               "show: {count}; their sizes are neither checked nor open",
    "unsure": '"{name}" lies on nothing the half section shows, perhaps on '
              "one of the other faces: not checked",
    "rounded": 'the dimension "{name}" prints {printed}, the value is '
               '{value:.10g}: "{{{name}:g}}" in its text prints it whole',
    "unchecked_value": 'the dimension "{name}" is not checked: its value '
                       "could not be read ({reason})",
    "row_unseen": 'a row of the table "{name}" stands on no sheet: the table is '
                  "on {table}, the row on {row}",
    "unshown": 'the tolerance "{name}" stands in no drawing: no dimension '
               "measures it",
    "no_balloon": '"{name}" has no position number on this sheet: balloon '
                  "{name}, or without {name}",
    "no_weld": 'the weld "{name}" stands nowhere on this sheet: weld {name}, '
               "or without {name}",
    "wrong_fit": lambda p: (
        f'"{p["name"]}": {p["fit"]} is a fit for '
        + ("a shaft, but this is a bore" if p["bore"]
           else "a bore, but this is an outside face")),
}


class Message(str):
    """A text that knows its ``code`` and ``params``: a warning."""

    code: str
    params: dict

    def __new__(cls, code: str, **params):
        self = super().__new__(cls, text(code, params, MESSAGES))
        self.code, self.params = code, params
        return self


def text(code: str, params: dict, messages: dict) -> str:
    p = params
    if p.get("reason_code"):
        p = {**p, "reason": messages[p["reason_code"]]}
    if "cause" in p:
        p = {**p, "cause": say(p["cause"], messages)}
    m = messages[code]
    return m(p) if callable(m) else m.format(**p)


def say(what, messages: dict) -> str:
    """What an error or a warning says in the words of ``messages``, a table
    like :data:`MESSAGES`, without its line and rule. What has no code, or
    one the table lacks, stays English."""
    code = getattr(what, "code", None)
    if code in messages:
        return text(code, what.params, messages)
    return getattr(what, "message", str(what))
