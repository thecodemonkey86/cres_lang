"""Checks of the places model (M55, steps and operations of M59).

Run:  python -X utf8 fr-model/places/test_model.py

  (a) the hand-checked core table of "Cres Rule Catalog.md", section 2.1, cell by cell
  (b) invariants over all admissible cases of cres-compiler/combos.py
  (c) every statement id the model cites exists in the catalog
  (d) hand-checked cells and invariants of results.py over the cases of combos.py --results
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "fr-model"))
sys.path.insert(0, os.path.join(ROOT, "cres-compiler"))

import combos  # noqa: E402
from places.model import judge, analyse, root_write, CLASS_UNDETERMINED, CLASS_CONTRADICTORY, \
    CLASS_UNDESIRED  # noqa: E402
from places import results  # noqa: E402

CATALOG = os.path.join(ROOT, "Cres Rule Catalog.md")
CATALOG_DE = os.path.join(ROOT, "Cres Rule Catalog.de.md")

failures = []


def fail(msg):
    failures.append(msg)


def cases():
    return [c for c in combos.all_cases() if not combos.excluded(c)]


def key(c):
    return {k: c[k] for k in combos.DIM_NAMES}


def section(text, title_rx):
    m = re.search(title_rx, text, re.M)
    assert m, title_rx
    rest = text[m.end():]
    level = m.group(0).split(" ")[0]
    n = re.search(r"^#{1,%d} " % len(level), rest, re.M)
    return rest[:n.start()] if n else rest


def catalog_ids(path):
    text = open(path, encoding="utf-8").read()
    sec = section(text, r"^## 1\. ")
    return [m.group(1) for m in re.finditer(r"^\| (R-\d+\.\d+/[a-z]+) \|", sec, re.M)]


def check_catalog():
    en, de = catalog_ids(CATALOG), catalog_ids(CATALOG_DE)
    if en != de:
        fail(f"catalog: English and German ids differ ({len(en)} vs {len(de)})")
    if len(set(en)) != len(en):
        fail("catalog: duplicate statement ids")
    words_en = {"accepted", "rejected", "runtime"}
    text = open(CATALOG, encoding="utf-8").read()
    for line in section(text, r"^## 1\. ").splitlines():
        m = re.match(r"^\| (R-\d+\.\d+/[a-z]+) \| .* \| ([^|]+) \|$", line)
        if not m:
            continue
        # a reason is a sentence and may contain commas
        duties = [m.group(2)] if m.group(2).startswith("none: ") else m.group(2).split(",")
        for w in [x.strip() for x in duties]:
            if w not in words_en and not w.startswith("none: "):
                fail(f"catalog: {m.group(1)} has obligation {w!r}")
    return set(en)


def check_hand_table(verdicts):
    text = open(CATALOG, encoding="utf-8").read()
    sec = section(text, r"^### 2\.1 ")
    cells = 0
    for line in sec.splitlines():
        if not line.startswith("| ") or "`" not in line:
            continue
        for cell in line.strip().strip("|").split("|")[1:]:
            m = re.search(r"`([a-z_]+/[a-z_]+/[a-z_]+/[a-z0-9_]+/[a-z_]+)`", cell)
            if not m or not re.search(r"[✓✗]", cell):
                continue
            cid = m.group(1)
            cells += 1
            v = verdicts.get(cid)
            if v is None:
                fail(f"hand table: {cid} is no admissible case")
                continue
            want = "ok" if "✓" in cell else "error"
            if v["verdict"] != want:
                fail(f"hand table: {cid} table {want}, model {v['verdict']} ({v.get('reason')})")
            if want == "error":
                rule = re.search(r"✗ (R-\d+\.\d+)", cell).group(1)
                if rule not in v.get("rules", []):
                    fail(f"hand table: {cid} names {rule}, model rules {v.get('rules')}")
                for st in re.findall(r"R-\d+\.\d+/[a-z]+", cell):
                    if st not in v.get("statements", []):
                        fail(f"hand table: {cid} cites {st}, model statements {v.get('statements')}")
    if cells != 28:
        fail(f"hand table: {cells} cells found, expected 28")
    return cells


READ_ONLY_ROOTS = {"param_ro", "ref_bind", "loop_ro", "field_this_ro", "field_ref_obj", "call_ref",
                   "static_const", "const_local"}
WRITE_OPS = {"assign", "compound", "incdec", "mut_arg", "refmut_bind", "mut_method", "tuple_target",
             "replace", "take", "loop_mut", "range_mut"}
# M59: operations that need the place itself; none of them reaches through ?. (R-6.16)
PLACE_OPS = {"assign", "compound", "incdec", "mut_arg", "refmut_bind", "tuple_target", "replace", "take"}
SAFE_ACCESSES = {"safe", "safefield", "safeindex", "as"}
TEMP_OPS = {"assign", "compound", "incdec", "tuple_target", "mut_arg", "replace", "take", "refmut_bind",
            "ref_bind"}
# The element types a mutable borrow can replace (R-5.26), and its roots
COPYABLE = {"i64", "f64", "string", "ni64", "enum", "sbox", "pair"}
BORROW_ROOTS = {"param_mut", "refmut_bind", "loop_mut", "map_at", "call_refmut"}


def check_invariants(all_cases, verdicts, ids):
    for c in all_cases:
        cid = c["id"]
        v = verdicts[cid]
        # structure
        if v["verdict"] == "error" and not v.get("rules"):
            fail(f"{cid}: error without rules")
        if v["verdict"] == "ok" and not v.get("output"):
            fail(f"{cid}: ok without output")
        if v["verdict"] == "open" and not any(k in v["reason"] for k in
                                              (CLASS_UNDETERMINED, CLASS_CONTRADICTORY, CLASS_UNDESIRED)):
            fail(f"{cid}: open without class")
        for st in v.get("statements", []):
            if st not in ids:
                fail(f"{cid}: statement {st} not in the catalog")

        # a read-only root never permits a write; the object behind a shared reference that the root
        # itself holds is not the root (R-5.24/f, R-4.52/f, R-8.18/g), one in a field or element is
        # as read-only as the path (R-5.24/t)
        behind = c["elem"] == "sbox" and c["op"] == "mut_method"
        if behind and c["root"] in READ_ONLY_ROOTS:
            holds = c["access"] == "self" and c["root"] not in ("field_this_ro", "field_ref_obj")
            if (v["verdict"] == "ok") != holds:
                fail(f"{cid}: object behind a shared reference under a read-only root ({v['verdict']})")
        elif c["root"] in READ_ONLY_ROOTS and (c["op"] in WRITE_OPS or c["effect"] in ("rhs_same",)) \
                and v["verdict"] == "ok":
            fail(f"{cid}: write accepted under a read-only root")
        if c["root"] in READ_ONLY_ROOTS and c["effect"] == "rhs_sibling" and c["access"] != "self" \
                and v["verdict"] == "ok":
            fail(f"{cid}: neighbour written under a read-only root")

        # an access never grants more than its root
        if c["access"] != "self":
            _, caps = analyse(key(c))
            for name in ("mutate", "replace"):
                if caps[name].state == "yes" and not root_write(c["root"]):
                    fail(f"{cid}: {name} granted below a root without write permission")

        # a temporary is never a writable place, a mut argument or bound
        if c["root"] in ("call_value", "literal") and c["access"] not in ("field", "shared") \
                and c["op"] in TEMP_OPS \
                and v["verdict"] != "error":
            fail(f"{cid}: temporary used as a place ({v['verdict']})")

        # through a mutable borrow exactly a copyable value is replaced, whatever the borrow is
        if c["root"] in BORROW_ROOTS and c["access"] == "self" and c["effect"] == "none" \
                and (c["op"] in ("replace", "take") or c["op"] == "assign" and c["root"] not in ("map_at", "call_refmut")) \
                and (v["verdict"] == "ok") != (c["elem"] in COPYABLE):
            fail(f"{cid}: value behind a mutable borrow replaced ({v['verdict']})")

        # M59: no write, no mut argument and no ref mut binding reaches through ?.
        if c["access"] in SAFE_ACCESSES and c["op"] in PLACE_OPS and v["verdict"] != "error":
            fail(f"{cid}: place behind ?. written ({v['verdict']})")

        # M59: a binding followed by a write of its root is rejected in one of the two statements
        # (F-16: unter einem Zwischenwert durch einen shared-Wert leiht die Bindung keinen Ort)
        temp_shared = c["root"] in ("call_value", "literal") and c["access"] == "shared"
        if c["op"] == "bind_write" and not temp_shared \
                and (v["verdict"] != "error" or v.get("opline") not in (0, 1)):
            fail(f"{cid}: binding and write of the root accepted or without statement")

        # M59: a range of a place has the permission of the place; a choice only for elements
        if c["access"] == "index" and c["op"] in PLACE_OPS | {"ref_bind"}:
            other = verdicts.get(cid.replace("/index/", "/elem/"))
            if other and other["verdict"] == "ok" and v["verdict"] != "ok" \
                    and c["root"] not in ("static_const",):
                fail(f"{cid}: R[0] rejected where R.0 is accepted")

        # parentheses do not change the verdict
        if c["access"] == "paren":
            other = verdicts[cid.replace("/paren/", "/elem/")]
            for k in ("verdict", "rules", "output"):
                if v.get(k) != other.get(k):
                    fail(f"{cid}: {k} differs from (R).0 -> R.0: {v.get(k)} vs {other.get(k)}")

        # every ok output ends with the a line (then s or k), except move
        if v["verdict"] == "ok":
            out = v["output"]
            if c["op"] == "move":
                if any(x.startswith("a ") for x in out):
                    fail(f"{cid}: a line after move")
            else:
                tail = {"rhs_sibling": "s ", "index": "k "}.get(c["effect"])
                a = out[-2] if tail else out[-1]
                if not a.startswith("a ") or (tail and not out[-1].startswith(tail)):
                    fail(f"{cid}: output does not end with the a line: {out}")


# (d) Results `ref T` with T = shared Box (R-5.24), judged by hand from Chapter 5, 4.4 and Chapter 8:
# verdict, a rule of the error, what an accepted case prints
RESULT_CELLS = {
    "rs/get/direct/-/bump/none": ("ok", [0, 11, 11, 0, 1]),             # R-5.24/f: the object is a place of its own
    "rs/get/direct/-/next/changeh": ("error", "R-5.24"),                # R-5.24/b: h is lent to the end of the statement
    "rs/get/left/var/next/changex": ("ok", [51, 11, 11, 40, 1]),        # next returns a value: x is free again
    "rs/get/left/var/step/changex": ("error", "R-5.24"),                # step returns a borrow of x
    "rs/get/left/var/slotarg/readx": ("error", "R-5.24"),               # slot lends x mutably
    "rs/get/direct/-/slotarg/none": ("ok", [5, 5, 5, 0, 1]),            # R-5.24/q: the result is a mut argument
    "rs/get/direct/-/slotbindmut/none": ("ok", [11, 6, 6, 0, 1]),       # R-5.24/i
    "rs/get/direct/-/memove/none": ("error", "R-5.24"),                 # R-5.24/c: a borrow is not moved
    "rs/get/direct/-/argref/none": ("error", "R-5.24"),                 # R-5.24/d: the slot is only readable
    "rs/at/direct/-/argref/none": ("ok", [15, 10, 15, 0, 1]),           # R-5.24/q: here it is replaced
    "rs/get/left/rofield/bump/none": ("error", "R-8.19"),               # R-5.24/t: behind a field the path decides
    "rs/get/left/var/fset/changex": ("error", "R-8.4"),                 # R-8.4/n: the choice at the start stays lent
    "rs/var/direct/-/fset/changeh": ("ok", [0, 10, 40, 0, 0]),          # R-8.4/l: written into the new object
    "rs/bound/direct/-/bump/none": ("error", "R-8.19"),                 # R-8.19/ab: a ref variable is only readable
    "rs/boundmut/direct/-/bump/none": ("ok", [0, 11, 11, 0, 1]),        # R-8.19/ac
    "rs/get/direct/-/argobj/none": ("ok", [15, 15, 15, 0, 1]),          # R-8.19/q, F-33: the object is the argument
    "rs/get/direct/-/argobj/changeh": ("error", "R-5.24"),              # R-5.24/b: h stays lent while the call runs
    "rs/get/direct/-/bindmut/none": ("ok", [16, 11, 11, 0, 1]),         # R-5.24/i, F-33
    "rs/get/direct/-/bindmut/changeh": ("error", "R-5.24"),             # R-5.24/k: until the end of the block
    "rs/get/left/var/bindmut/none": ("error", "R-5.17"),                # R-5.17/e: a choice is no place to bind
}
# what needs the slot of the reference: impossible below a result `ref T`, whatever T is (R-5.24/d)
SLOT_USES = {"argref", "repl", "assign"}


def check_results(ids):
    all_cases = [c for c in combos.rs_all_cases() if not combos.rs_excluded(c)]
    verdicts = {c["id"]: results.judge(c) for c in all_cases}
    for cid, (want, detail) in RESULT_CELLS.items():
        v = verdicts.get(cid)
        if v is None or v["verdict"] != want:
            fail(f"{cid}: by hand {want}, model {v and v['verdict']} ({v and v['reason']})")
        elif want == "error" and detail not in v["rules"] or want == "ok" and detail != v["output"]:
            fail(f"{cid}: by hand {detail}, model {v.get('rules') or v.get('output')}")
    for c in all_cases:
        cid, v = c["id"], verdicts[c["id"]]
        for st in v["statements"]:
            if st not in ids:
                fail(f"{cid}: statement {st} not in the catalog")
        if v["verdict"] == "error" and not v["rules"]:
            fail(f"{cid}: error without rules")
        if c["origin"] in ("get", "turn", "first", "chain") and c["use"] in SLOT_USES and v["verdict"] != "error":
            fail(f"{cid}: slot below a result ref T replaced ({v['verdict']})")
        if v["verdict"] not in ("ok", "error"):
            fail(f"{cid}: no verdict ({v['verdict']})")

        def weaker(other, what):
            if other and v["verdict"] == "ok" and other["verdict"] == "error":
                fail(f"{cid}: accepted, but not {what}")

        # a second operand never makes a statement legal, neither does a choice; parentheses change nothing
        weaker(verdicts[cid.rsplit("/", 1)[0] + "/none"], "without the second operand")
        if c["form"] in ("left", "right", "other") and c["second"] in ("none", "readh", "changeh"):
            weaker(verdicts.get(f"rs/{c['origin']}/direct/-/{c['use']}/{c['second']}"), "without the choice")
        if c["form"] == "paren":
            other = verdicts[cid.replace("/paren/", "/direct/")]
            for k in ("verdict", "rules", "output"):
                if v.get(k) != other.get(k):
                    fail(f"{cid}: {k} differs without parentheses: {v.get(k)} vs {other.get(k)}")
        # a changing operand is rejected wherever a reading one is
        if c["second"] in ("changeh", "changex"):
            weaker(verdicts.get(cid.replace("/change", "/read")), "with a reading operand")
    kinds = {}
    for v in verdicts.values():
        kinds[v["verdict"]] = kinds.get(v["verdict"], 0) + 1
    return kinds


def main():
    ids = check_catalog()
    all_cases = cases()
    verdicts = {c["id"]: judge(key(c)) for c in all_cases}
    cells = check_hand_table(verdicts)
    check_invariants(all_cases, verdicts, ids)
    rs_kinds = check_results(ids)
    kinds = {}
    for v in verdicts.values():
        kinds[v["verdict"]] = kinds.get(v["verdict"], 0) + 1
    print(f"{len(all_cases)} cases: " + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())))
    print(f"{sum(rs_kinds.values())} cases of --results: " + ", ".join(f"{k} {n}" for k, n in sorted(rs_kinds.items()))
          + f"; {len(RESULT_CELLS)} cells by hand")
    print(f"catalog: {len(ids)} statements; hand table: {cells} cells")
    for f in failures[:100]:
        print("FAIL", f)
    if len(failures) > 100:
        print(f"... {len(failures) - 100} more")
    print("ok" if not failures else f"{len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
