"""Run the conformance cases.

    python run.py                 the interpreter in this repository
    python run.py --host MODULE   a host that also reads the shape and draws

The header of a case (comment lines) says what must happen:

    expect   ok | error [id] | finding [id]
    status   today      the interpreter must meet the expectation
             proposed   rule not implemented; ``today`` says what happens now
    message  part of the message
    needs    host       only a host can tell: it takes the shape or the
                        finished drawing; left out without one

A host module has ``run(text) -> list``: the findings on the drawing. It
raises ``partparam.TeilFehler`` (or a ``REJECTED`` of its own) for a text it
refuses.
"""
import argparse
import importlib
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent


def interpreter():
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "partparam")]
    import partdim
    import partparam

    return partparam.TeilFehler, lambda text: partdim.lesen(text) and []


def outcome(run, rejected, text):
    """``(outcome, message)``: accepted, finding, rejected or crash."""
    try:
        found = run(text)
    except rejected as e:
        return "rejected", str(e)
    except Exception as e:
        return f"crash {type(e).__name__}", str(e)
    return ("finding", "; ".join(found)) if found else ("accepted", "")


def results(host=None):
    """``(case, good, what happened)`` for every case that applies."""
    if host:
        sys.path.insert(0, "")
        m = importlib.import_module(host)
        rejected, run = m.REJECTED, m.run
    else:
        rejected, run = interpreter()
    for path in sorted(HERE.glob("*.part")):
        text = path.read_text(encoding="utf-8")
        head = dict(re.findall(r"^// (\w+): (.*)$", text, re.M))
        if head.get("needs") == "host" and not host:
            continue
        got, message = outcome(run, rejected, text)
        if head["status"] == "today":
            want = {"ok": "accepted", "error": "rejected",
                    "finding": "finding"}[head["expect"].split()[0]]
            good = got == want and head.get("message", "") in message
        else:
            good = got == head["today"]
        yield path.stem, good, f"{head['status']} | {got} | {message}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host")
    bad = 0
    for case, good, was in results(ap.parse_args().host):
        bad += not good
        print("ok  " if good else "FAIL", case, "|", was)
    sys.exit(bool(bad))
