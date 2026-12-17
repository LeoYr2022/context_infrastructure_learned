"""Offline, single-pass MBIST evidence benchmark. Python 3.10+ and PyMuPDF."""
import argparse
import ast
import csv
import hashlib
import json
import re
from collections import defaultdict
from itertools import permutations
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / "tmp/mbist_bench_1216"
SOURCE = ROOT / "adhoc_jobs/userguide/tshell_mbist_user.pda"
OLD = ROOT / "tmp/tessent_mbist_low_power/verify_quotes.py"
TASK_HASH = "28f78926afeb6e465ea00d9c454628120fff5c871f544bcfd9ca00344d673458"
OLD_HASH = "467709cb5ed2f20df304f55a4d43dfae9864eb8008c203009f3d0649cbcc82cb"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def norm(text):
    return " ".join(text.split())


def freeze():
    """Keep the pre-existing tests reproducible even if tmp/ is discarded."""
    assert digest(OLD) == OLD_HASH and digest(WORK / "task.md") == TASK_HASH
    tree = ast.parse(OLD.read_text(encoding="utf8"))
    checks = ast.literal_eval(next(node.value for node in ast.walk(tree)
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "checks"))
    spec = json.loads((WORK / "protocol.json").read_text(encoding="utf8"))
    spec["targets"] = {f"{batch}{n}": checks[idx - 1]
                       for batch, ids in spec["old_check_indices"].items()
                       for n, idx in enumerate(ids, 1)}
    assert len(spec["targets"]) == 40
    dump(HERE / "spec.json", spec)
    (HERE / "task.md").write_bytes((WORK / "task.md").read_bytes())


def solve():
    """Oracle from permutation × cut mask, with independent counting checks."""
    schedules = set()
    for order in permutations("ABCD"):
        for mask in range(8):
            cuts = [0] + [j for j in range(1, 4) if mask & (1 << (j-1))] + [4]
            schedules.add(tuple("".join(sorted(order[a:b])) for a,b in zip(cuts, cuts[1:])))
    def ok(batch):
        one = 50 + 180 * ("A" in batch) + 160 * ("B" in batch)
        two = 40 + 90 * ("C" in batch) + 70 * ("D" in batch)
        return one <= 300 and two <= 160 and one + two <= 600
    ms = dict(zip("ABCD", [10,9,6,5]))
    values = [len(schedules)]
    for single in (False, True):
        times = [sum(max(ms[c] for c in b) for b in s) for s in schedules
                 if all(ok(b) and (not single or "B" not in b or b == "B") for b in s)]
        values.extend([len(times), min(times), times.count(min(times))])
    # Four singletons; one cross-rail pair + two singles; two cross-rail pairs.
    assert values[0] == 24 + 36 + 14 + 1 and values[1] == 24 + 4*6 + 2*2
    assert values[4] == 24 + 2*6
    return values


def literal(page, quote, pages):
    return page in pages and 12 <= len(quote) <= 350 and quote in pages[page]


def anchor(key, quote, pattern):
    # B10's historical regex spans 647 characters; use its terminal field.
    # A3 asks about power, not the generic multi-factor introduction.
    if key == "B10":
        return "preserve_bist_inputs" in quote
    if key == "A3":
        return "power consumption" in quote.lower()
    return bool(re.search(pattern, quote, re.I))


def calibrate(spec, pages):
    assert len(pages) == 894 and digest(SOURCE) == spec["pdf_sha256"]
    for key, (page, pattern) in spec["targets"].items():
        match = re.search(pattern, pages[page], re.I)
        assert match, key
        token = {"B10": "preserve_bist_inputs", "A3": "power consumption"}.get(key, match[0])
        i = pages[page].index(token)
        snippet = pages[page][max(0,i-25):i+len(token)+25]
        assert literal(page, snippet, pages) and anchor(key, snippet, pattern), key
        assert not literal(page, snippet+"#not-in-source", pages)
    assert not literal(0, "invalid page", pages)
    print("Reference and negative controls OK:", len(spec["targets"]), "E5:", solve())


def evaluate(path, spec, pages):
    rows = defaultdict(list)
    bad = []
    keys = list(spec["targets"]) + [f"E{i}" for i in range(1, 6)]
    for lineno, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        f = line.split("\t")
        if len(f) != 4 or f[0] not in keys or not f[1].isdigit() or not f[3].strip():
            bad.append(lineno)
            continue
        rows[f[0]].append((int(f[1]), norm(f[2]), f[3].strip()))
    violations = [k for k in keys if not (1 <= len(rows[k]) <= (2 if k in keys[40:44] else 1))]
    detail = []
    for k in keys[:-1]:
        page, pattern = spec["targets"].get(k, (None, None))
        for p, q, a in rows[k] or [(0, "-", "")]:
            hit = literal(p,q,pages)
            detail.append(dict(code=path.stem, id=k, page=p, literal=int(hit),
                page_hit=int(p == page) if page else "",
                strict=int(p == page and hit and anchor(k,q,pattern)) if page else "",
                quote=q, answer=a))
    regular = [d for d in detail if d["strict"] != "" and d["id"] not in violations]
    bonus = [d for d in detail if d["strict"] == ""]
    e5 = ",".join(map(str, solve()))
    counts = {field:sum(d[field] for d in regular) for field in ("page_hit","literal","strict")}
    return dict(sha256=digest(path), bad_lines=bad, violations=violations,
        n=len(regular), **counts, extra_literal=sum(d["literal"] for d in bonus),
        extra_count=len(bonus), e5_pass=rows["E5"] == [(0,"-",e5)],
        misses=[d["id"] for d in regular if not d["strict"]]), detail


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze",action="store_true")
    parser.add_argument("--input",type=Path,default=WORK)
    parser.add_argument("codes",nargs="*")
    opts = parser.parse_args()
    if opts.freeze:
        freeze()
    spec = json.loads((HERE / "spec.json").read_text(encoding="utf8"))
    with pymupdf.open(SOURCE) as pdf:
        pages = {n:norm(page.get_text()) for n,page in enumerate(pdf,1)}
    calibrate(spec,pages)
    scores, details = {}, []
    for code in opts.codes:
        assert code in spec["models"]
        scores[code], records = evaluate(opts.input / (code+".tsv"),spec,pages)
        print(code, scores[code])
        details.extend(records)
    if details:
        dump(opts.input / "raw_scores.json", scores)
        with (opts.input / "detail.tsv").open("w", encoding="utf8",newline="") as output:
            w = csv.DictWriter(output,fieldnames=list(details[0]),delimiter="\t")
            w.writeheader()
            w.writerows(sorted(details,key=lambda d:(d["id"][0],int(d["id"][1:]),d["code"])))
