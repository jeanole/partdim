"""Spherical faces: domed caps and dished ends (SPEC.md, section 2.3)."""
import math

import pytest

import partdim
import partdim_partup


def solid(path, tmp_path, more=""):
    if not partdim_partup.program():
        pytest.skip("PartUp is not installed")
    f = tmp_path / "p.part"
    f.write_text('partdown 3\npart "P" {\n  sketch half on xz {\n    p = path('
                 f"{path})\n  }}\n  body = revolve(half, axis: y)\n{more}\n}}\n")
    return partdim_partup.shape(f)


def radii(out):
    """The arcs of a section: their radius and where their centre lies."""
    c = [tuple(p) for p in out["profile"]]
    return sorted((round(r, 3), round(m[0], 3) + 0.0, round(m[1], 3) + 0.0)
                  for p, q in zip(c, c[1:] + c[:1]) if p[2]
                  for m, r in [partdim.centre(p[:2], q[:2], p[2])])


DOME = ("[0, 0], arc([30, 10], radius: 50, way: ccw), line([30, 20]), "
        "line([0, 20]), line([0, 0])")


def test_a_dome_has_its_arc_and_its_height(tmp_path):
    out = solid(DOME, tmp_path)
    assert radii(out) == [(50, 0, 50)] and "unread" not in out
    d = partdim.read("partdim 0.2\ndim h\nextra auto", {"h": 20}, **out)
    assert [m["printed"] for m in d.dimensions] == ["20.0"]
    assert "R50.0" in [m["printed"] for m in d.added["workshop"]]


def test_a_dished_end_with_its_knuckles(tmp_path):
    """Two spheres about one centre, tori between them and the cylinders:
    the volume is held against PartUp's in ``turned``."""
    z = math.sqrt(40 ** 2 - 30 ** 2)
    (a, b), (c, e) = ((r * 0.75, r * z / 40) for r in (50, 45))
    out = solid(f"[0, 45], line([0, 50]), arc([{a}, {b}], radius: 50, way: cw),"
                f" arc([40, {z}], radius: 10, way: cw), line([40, 10]),"
                f" line([35, 10]), line([35, {z}]),"
                f" arc([{c}, {e}], radius: 5, way: ccw),"
                " arc([0, 45], radius: 45, way: ccw)", tmp_path)
    assert radii(out) == [(5, 30, round(z, 3)), (10, 30, round(z, 3)),
                          (45, 0, 0), (50, 0, 0)]
    d = partdim.read("partdim 0.2\ndim h\ndim s", {"h": 40, "s": 5}, **out)
    assert [m["printed"] for m in d.dimensions] == ["40.0", "5.0"]


@pytest.mark.parametrize("path, arc", [
    # more than half a ball on a stem: the volume tells the side
    ("[0, 0], line([15, 0]), line([15, 10]), arc([0, 55], radius: 25, "
     "way: ccw), line([0, 0])", (25, 0, 30)),
    # hollowed out, and a bore through the crown: a sphere with two edges
    ("[0, 0], line([40, 0]), line([40, 30]), line([30, 30]), "
     "arc([0, 20], radius: 50, way: cw), line([0, 0])", (50, 0, 70)),
    ("[14, 2], arc([30, 10], radius: 50, way: ccw), line([30, 20]), "
     "line([14, 20]), line([14, 2])", (50, 0, 50))])
def test_which_side_of_its_edge_a_sphere_is(tmp_path, path, arc):
    assert radii(solid(path, tmp_path)) == [arc]


def ball(**edge):
    """The dome as PartUp gives it, with another edge at its sphere."""
    face = {"axis": [0, 0, 1], "area_mm2": 600 * math.pi, "face_id": 1,
            "axial_span_mm": [10, 20], "center_mm": [0, 0, 15],
            "radius_mm": 30, "sense": "convex"}
    return {
        "counts": {"cones": 0, "cylinders": 1, "other": 0, "planes": 1,
                   "spheres": 1, "tori": 0},
        "solids": 1, "cylinders": [face], "cones": [], "tori": [],
        "planes": [{"normal": [0, 0, 1], "offset_mm": 20, "face_ids": [0]}],
        "volume_mm3": 42935.0996, "edges": [{
            "adjacent_face_ids": [1, 2], "curve_kind": "circle",
            "adjacent_normals": [[-1, 0, 0], [-0.6, 0, -0.8]],
            "start_mm": [30, 0, 10], "midpoint_mm": [-30, 0, 10],
            "end_mm": [30, 0, 10], **edge}]}


@pytest.mark.parametrize("edge, reason", [
    ({"start_mm": [40, 0, 10], "end_mm": [40, 0, 10]}, "does not turn"),
    ({"curve_kind": "other"}, "does not turn"),
    ({"adjacent_normals": [[-1, 0, 0], [-0.48, 0.36, -0.8]]}, "not on the z"),
    ({"adjacent_face_ids": [0, 1]}, "without an edge")])
def test_a_sphere_off_the_axis_is_refused(edge, reason):
    assert partdim_partup.turned(ball())["profile"]
    with pytest.raises(partdim_partup.NoShape, match=reason):
        partdim_partup.turned(ball(**edge))
