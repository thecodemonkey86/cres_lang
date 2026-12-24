"""Checks of the places model (M55, steps and operations of M59).

Run:  python -X utf8 fr-model/places/test_model.py

  (a) the hand-checked core table of "Cres Rule Catalog.md", section 2.1, cell by cell
  (b) invariants over all admissible cases of cres-compiler/combos.py
  (c) every statement id the model cites exists in the catalog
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
        for w in [x.strip() for x in m.group(2).split(",")]:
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
SAFE_ACCESSES = {"safe", "safefield", "as"}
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

        # a read-only root never permits a write
        if c["root"] in READ_ONLY_ROOTS and (c["op"] in WRITE_OPS or c["effect"] in ("rhs_same",)) \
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


def main():
    ids = check_catalog()
    all_cases = cases()
    verdicts = {c["id"]: judge(key(c)) for c in all_cases}
    cells = check_hand_table(verdicts)
    check_invariants(all_cases, verdicts, ids)
    kinds = {}
    for v in verdicts.values():
        kinds[v["verdict"]] = kinds.get(v["verdict"], 0) + 1
    print(f"{len(all_cases)} cases: " + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())))
    print(f"catalog: {len(ids)} statements; hand table: {cells} cells")
    for f in failures[:100]:
        print("FAIL", f)
    if len(failures) > 100:
        print(f"... {len(failures) - 100} more")
    print("ok" if not failures else f"{len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
