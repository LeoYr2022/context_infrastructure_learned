"""Aggregate adjudicated items and session counters; no model calls."""
import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def summarize(folder):
    spec = read(HERE / "spec.json")
    scores = read(folder/"raw_scores.json")
    usage = read(folder/"usage.json")
    audit = read(folder/"audit.json")
    base = set(spec["targets"])
    cond = set(spec["condition_ids"].split())
    bonus = {"E1","E2","E3","E4"}
    assert len(cond) == 19 and cond <= base
    assert set(scores) == set(audit) and set(scores) <= set(usage)
    with (folder / "detail.tsv").open(encoding="utf8") as f:
        detail = list(csv.DictReader(f,delimiter="\t"))
    items = []
    for code,raw in scores.items():
        meta = usage[code]
        assert meta["match"] and meta["model"] == spec["models"][code]
        assert meta["consistent_messages"] and meta["complete_page"]
        a = audit[code]
        missed = set(a["evidence_gaps"])
        omitted = set(a["omitted_conditions"])
        unsupported = set(a["overclaims"])
        assert missed <= base and omitted <= cond and unsupported <= base|bonus
        assert set(a["extra_gaps"]) <= bonus
        extra_bad = set(a["extra_gaps"]) | (unsupported & bonus)
        assert set(a["alternate"]) == set(raw["misses"]) - missed
        relevant = [d for d in detail if d["code"] == code and d["id"] in base]
        invalid = {d["id"] for d in relevant if d["literal"] != "1"}
        assert invalid <= missed
        assert raw["n"] == len(relevant) == len(base) and not raw["bad_lines"] and not raw["violations"]
        rework = missed | omitted | extra_bad | unsupported
        if not raw["e5_pass"]:
            rework.add("E5")
        tok = meta["tokens"]
        item = dict(code=code, model=meta["model"], target_page=raw["page_hit"],
                    literal=raw["literal"], strict=raw["strict"], supported=len(base-missed),
                    conditions_retained=len(cond-omitted), overclaims=len(unsupported),
                    cross=len(bonus-extra_bad), arithmetic=raw["e5_pass"],
                    recheck=len(rework), recheck_ids=sorted(rework),
                    seconds=meta["elapsed_s"], turns=meta["turns"], tools=meta["tools"],
                    tool_errors=meta["tool_errors"], input=tok["input"], output=tok["output"],
                    reasoning=tok["reasoning"], cache_read=tok["cache"]["read"],
                    cache_write=tok["cache"]["write"], cost_field=meta["cost_field"])
        items.append(item)
    return items


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--snapshot",type=Path,help="Save aggregate results without raw quotes or session IDs")
    args = parser.parse_args()
    summary = summarize(args.folder)
    with (args.folder/"summary.csv").open("w",encoding="utf8",newline="") as out:
        writer = csv.DictWriter(out,fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    for row in summary:
        print(*row.values())
    if args.snapshot:
        args.snapshot.mkdir(exist_ok=False,parents=True)
        audit = read(args.folder/"audit.json")
        scores = read(args.folder/"raw_scores.json")
        for row in summary:
            code = row["code"]
            row.update(audit[code], **scores[code])
        data = {"input":"Tessent MemoryBIST 2023.1 Doc Rev 28",
                "scope":"one collector session per model; not a production route change",
                "runs":summary}
        (args.snapshot/"results.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
