"""Check a survey's coverage and evidence links offline, not the truth of its prose."""
import argparse
import json
from pathlib import Path


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"重复字段或问题编号：{key}")
        obj[key] = value
    return obj


def load(path):
    obj = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    if not isinstance(obj, dict):
        raise ValueError(f"{path.name} 须为 JSON 对象")
    return obj


def text(obj, key):
    value = obj.get(key) if isinstance(obj, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"缺少非空文本：{key}")
    return value.strip()


def check(folder):
    questions = load(folder / "questions.json")
    progress = load(folder / "progress.json")
    if not questions or progress.keys() - questions.keys():
        raise ValueError("必答清单为空或进度中存在未登记编号")
    audit = (folder / "fact_check.md").read_text(encoding="utf-8-sig").splitlines()
    report = (folder / "draft.md").read_text(encoding="utf-8-sig")
    pending = False
    for key, spec in questions.items():
        question = text(spec, "question")
        required = spec.get("requires")
        if not isinstance(required, list) or not required or not all(
            isinstance(k, str) and k.strip() for k in required
        ):
            raise ValueError(f"{key}: requires 须列出必要的证据类型")
        if key not in progress:
            print(f"{key} OPEN: {question}")
            pending = True
            continue
        item = progress[key]
        state = text(item, "status")
        if state in ("open", "blocked", "conflict"):
            print(f"{key} {state.upper()}: {text(item, 'next')}")
            pending = True
            continue
        if state != "checked":
            raise ValueError(f"{key}: 未知状态 {state}")
        text(item, "challenge")
        if text(item, "claim") not in report:
            raise ValueError(f"{key}: 稿件中找不到已核查的原句，重新比对")
        evidence = item.get("evidence")
        if not isinstance(evidence, dict):
            raise ValueError(f"{key}: 缺证据清单")
        for kind in required:
            if kind not in evidence:
                raise ValueError(f"{key}: 缺 {kind}，请补证或降级为 blocked")
            source = text(evidence[kind], "source")
            quote = text(evidence[kind], "quote")
            if source not in report or not any(source in row and quote in row for row in audit):
                raise ValueError(f"{key}: {kind} 来源未入稿，或核查表中来源与摘录不在同一行")
        print(f"{key} LINKED: {question}")
    print("PARTIAL：有未决问题" if pending else "READY_FOR_REVIEW：待核对原文含义与结论强度")
    return 2 if pending else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="调研工作目录")
    args = parser.parse_args()
    try:
        raise SystemExit(check(args.folder))
    except (OSError, ValueError) as exc:
        print(f"INVALID：{exc}")
        raise SystemExit(1)
