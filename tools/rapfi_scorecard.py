#!/usr/bin/env python3
"""Offline audit of published series. Never run a binary, score partial ledgers, or pool trials."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import verify_rapfi as wire
import verify_empty_match as empty
from verify_rapfi import require, fields

ROOT = Path(__file__).resolve().parents[1]
DEV = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
RELEASE = "b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801"
LAB1 = "6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b"
RANKED = "7d0b1e31848bf2819ad67ac4b921c648d57d25b782cfd071cbfcd68b722260be"
V3 = "e729b5659fe46b80d14b44d262b449ab43e11d9b33235f522c08e9832c4e0a4d"
RULES = ("taraguchi10", "swap2", "soosyrv8", "yamaguchi", "rif", "renju",
         "standard", "freestyle", "caro", "pro", "long-pro")


@dataclass(frozen=True)
class Series:
    path: str
    label: str
    kind: str
    rule: str
    pre: str
    split: str
    post: str | None = None


# These seals were captured separately. Reading a fresh hash from a results
# folder as its own expected digest would not detect a rewritten history.
SERIES = (
    Series("selfplay-500-2t", "원본 자가 대국", "selfplay", "standard",
           "ef34a680a3ca8b3730d21b29c1c0055b050086c9ea401acbfcef3683c6d28792",
           "ff59b5204c46bfd439b2e2134d3e0485e0798f189b16cdc2c3a56612f9af3547",
           "d2be02931805aa03eccc63239dffc3b1b47be9faee65320e69f2cb0f07f590b5"),
    Series("lab1-dev-500-2t", "표준 개발판 · 단축", "diagnostic", "standard",
           "7f05996a99125e04a34bd8d32efedcec5a7bc46c6669c43553a06dbb30b39379", V3,
           "58a5ccb57ad13d4621d92b324ded713df99a42c97f637066948f76dc654850de"),
    Series("lab1-release-500-2t", "표준 정식 250615 · 단축", "release", "standard",
           "56d8a8c2aa1227705537d3b58069641458db10e78c29ab84814d08258de2967b", V3,
           "9287f4ea5bd089c5b4822619e6c9e1e24e81885f39d7711ca96b732718405bb5"),
    Series("lab1-standard-20s", "표준 A · 흑 편향 예비", "pilot", "standard",
           "9505166dab55e367c125f89de05c8f9c32bed3a9cf56c7bd9f1dbbf4f45c6f07",
           "22dd1c8f1e4968742d5a78c68df3decdc4ea0be8ae92b2c47a61c7064d68d582",
           "7b2fb4edb05257056247b019a54bc90a59f0da79a055e8c5ebe220e9ebbb64d4"),
    Series("lab1-standard-b-20s", "표준 B · 별도 비교", "comparison", "standard",
           "e1fbcd26fdd41ff682c422d5354923245a41d544d0c76606a560cdafa3c27ca4",
           "3c764472f14d955878af2879893af464ce3677d3215fc25328f2580da23a2ece",
           "abd498375844f23d0d838ff372d8521f9e0266569d83ca7fd2cec51c1ae820e7"),
    Series("lab1-freestyle-f1-20s", "자유 F1", "comparison", "freestyle",
           "f26c5eb2fb077d6ad2c0cdbe0d2f56dbf9f73347c96c977b8927b2d79833e70c",
           "ade10752b2c1e1ced3b4b3351088f9cc6e7a8523cd8473e55758dcd1aaafe488",
           "99f6e36afda7daf550c396d7a1ce3780eee3b091f6d4cd7c70eeae1d79d5c867"),
    Series("lab1-pro-500-2t", "Pro · 외부 제한", "empty", "pro",
           "9700c1cf8cd194e6535aba08707961d5780cd7c41a889609a10bb43c17f7862e",
           "1b43619d348b768c19b364fa21d47864d2c0af683bf57de554643a99223c3e8f",
           "f61c57d7eb925d031f2dd78e74f8324ee6b3554144e6e21063a1938ebdb0aaaf"),
    Series("lab1-long-pro-500-2t", "Long Pro · 외부 제한", "empty", "long-pro",
           "ad5119f9cdc28b620768e7e637b79d586f1791d22b37c9d117d06bbeb3b36be3",
           "35189a96e2e2076b4ab203c94163e0196f8852db1514a51b3a0bda0362d30993",
           "525c4d3195f86de2b881aaeff5bca114857e6147f59d5947e169e7b534c1957d"),
    Series("lab1-ranked-swap2-500-2t", "Swap2 · 제안 패치", "empty", "swap2",
           "3e88c70f8868e3ac3dddc042dd462174c91c179472545d359881f16ff61df205",
           "89cb54f7fd9de8b6fbb8348b3064c0471e2f0a62f595e35d06e77e85a8d7eae9",
           "fdea371faa8a646608a02dc061b572ee3930a5a7bdfda7d688d2f0cc5e8aaedb"),
)


def by_color(games, color):
    actual = Counter(g["result"] for g in games if g.get("candidate_color") == color
                     and g["result"] != "invalid")
    return [actual[k] for k in ("win","loss","draw")]


def checked_pass(series, report, m):
    # Pilot A is always reported, never pooled with or substituted for B.
    return bool(wire.is_sha(series.post) and series.kind == "comparison" and series.rule in ("standard","freestyle")
                and report.get("pinned_threshold_met") is True
                and m["mode"] == "acceptance" and m["turn_ms"] == 20000
                and m["strength"] == 100 and m["threads"]==9 and m["hash_kib"]==1048576
                and m["baseline_sha256"]==DEV and m["candidate_sha256"]==LAB1
                and report["completed"]==10 and not report["invalid"]
                and report["wins"]>=9 and report["black"]==report["white"]==5)


def series_row(s, root):
    require(s.rule in RULES and wire.is_sha(s.pre) and wire.is_sha(s.split), "unknown entry")
    folder = root/"benchmarks"/s.path
    row = dict(id=s.path, label=s.label, rule=s.rule, category=s.kind,
               manifest_sha256=s.pre, openings_sha256=s.split, summary_sha256=s.post,
               qualified=False)
    if not s.post:
        require(not folder.exists() and not folder.is_symlink(), "unreviewed result directory")
        return dict(row, status="no-published-score")
    require(wire.is_sha(s.post), "bad summary seal")
    data = wire.read(folder/"manifest.json")
    require(wire.digest(data)==s.pre, "manifest changed")
    m = wire.parse(data)
    fields(m, baseline_sha256=RELEASE if s.kind=="release" else DEV,
           candidate_sha256=DEV if s.kind=="selfplay" else RANKED if s.rule=="swap2" else LAB1,
           openings_sha256=s.split)
    if s.kind=="empty":
        fields(m, variant=s.rule)
        report=empty.audit(folder,s.pre,s.post,code=root/"tools")
    else:
        fields(m, rule=s.rule)
        report=wire.audit(folder,s.pre,s.post,s.split,release=s.kind=="release",code=root/"tools")
    games = report["games"]
    black, white = by_color(games,1), by_color(games,2)
    record = [report[k] for k in ("wins","losses","draws")]
    require([b+w for b,w in zip(black,white)]==record, "colour total mismatch")
    return dict(row, qualified=checked_pass(s,report,m), status="quarantined" if report["invalid"]
                else "verified", turn_ms=m["turn_ms"], completed=report["completed"],
                invalid=report["invalid"], candidate_record=None if s.kind=="selfplay" else record,
                candidate_black=None if s.kind=="selfplay" else black,
                candidate_white=None if s.kind=="selfplay" else white,
                sweeps=report.get("pairs"), max_elapsed_ns=max((g["peak_turn_ns"] for g in games
                    if g["result"]!="invalid"),default=None))


def scorecard(root=ROOT):
    require(len({s.path for s in SERIES})==len(SERIES), "duplicate series")
    rows = [series_row(s,root) for s in SERIES]
    listed = {row["id"] for row in rows if row["summary_sha256"]}
    inventory = {p.name for p in (root/"benchmarks").iterdir() if p.is_dir()}
    require(inventory==listed, "unregistered or missing result directories")
    return dict(execution_attested=False, pooled=False, strength_multiple=None,
                passed_series=[r["id"] for r in rows if r["qualified"]],
                uncovered_variants=[name for name in RULES if not any(
                    r["rule"]==name and r["category"]=="comparison" and r["status"]=="verified"
                    for r in rows)], series=rows)


def markdown(report):
    def record(values):
        return "·".join(map(str,values))
    lines = ["# Rapfi 대국 검증표", "",
             "완료한 기보만 독립 검증기로 다시 셉니다. 표기의 순서는 **승·패·무**입니다. "
             "미공개는 이 커밋에 최종 점수가 없다는 뜻이며 0승이나 0패가 아닙니다.", "",
             "| 비교 | 착수 상한 | 개량판 승·패·무 | 흑 | 백 | 무효 |",
             "|---|---:|---:|---:|---:|---:|"]
    for row in report["series"]:
        label=row["label"]
        if row["status"]=="no-published-score":
            lines.append(f"| {label} |  | 최종 점수 미공개 |  |  |  |")
            continue
        label=f"[{label}](../benchmarks/{row['id']})"
        seconds=row["turn_ms"]/1000
        if row["candidate_record"] is None:
            lines.append(f"| {label} | {seconds:g}초 | 개량판 미참여 · {row['completed']}판 |  |  | {row['invalid']} |")
            continue
        count,black,white=[record(row[k]) for k in ("candidate_record","candidate_black","candidate_white")]
        lines.append(f"| {label} | {seconds:g}초 | {count} | {black} | {white} | {row['invalid']} |")
    qualified=", ".join(report["passed_series"]) or "없음"
    lines += ["", f"**검증된 본 비교 중 9승 기준 통과:** {qualified}.", "",
              "- 서로 다른 자료를 합치거나 더 좋은 결과만 선택하지 않습니다. A 예비 세트는 "
              "흑이 모두 이겼습니다. [A와 개발용 기보](lab1-matches.md), [별도 B 조건](standard-b.md), "
              "[자유 F1 조건](freestyle-f1.md).",
              "- 20초는 상한입니다. 9승 기준은 동일한 개발판 계열에서 5개 시작 국면의 색을 바꾸어 "
              "흑 5판·백 5판을 모두 마쳐야 합니다. 실제 승리만 세고 무효는 격리합니다. "
              "10판 결과로 기력이 수학적으로 열 배라고 판정하지 않습니다.",
              "- [정식 릴리스](rapfi-release-diagnostic.md)는 개발판과 별도입니다. "
              "[Pro·Long Pro·Swap2](empty-diagnostics.md)는 빈 판에서 시작하는 단축 진단입니다. "
              "Swap2는 첫 좌석이 최종 흑백을 보장하지 않습니다.",
              "- [일반 렌주](renju-moves.md)의 착수만 보는 시험은 별도 규약입니다. "
              "Taraguchi-10·Soosõrv-8·Yamaguchi·RIF는 원본에 전용 교섭 기능이 없고, "
              "Caro도 전용 모드가 없습니다. [원본 지원 범위](pro-opening.md).",
              "", "## 오프라인 재검사", "",
              "저장소 루트에서 Python 3.11 이상으로 실행합니다. 외부 패키지나 엔진 설치는 필요 없습니다.", "",
              "```sh", "python3 -B tools/rapfi_scorecard.py --check",
              "python3 -B tools/rapfi_scorecard.py --json", "```", "",
              "코드에 고정한 각 자료의 SHA-256과 공개한 실행기 코드·기보·종국·시간·색상·결과를 대조합니다. "
              "실행 당시 환경을 공증하거나 시드를 다시 선별하는 절차는 아닙니다. "
              "JSON에는 후보 승패의 흑백 내역과 같은 국면에서 같은 색이 두 번 이긴 쌍 수도 따로 표시합니다."]
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    opts=parser.add_mutually_exclusive_group()
    opts.add_argument("--json",action="store_true")
    opts.add_argument("--check",action="store_true",help="compare docs/scorecard.md to verified ledgers")
    args=parser.parse_args()
    try:
        report=scorecard()
        if args.check:
            require((ROOT/"docs/scorecard.md").read_text(encoding="utf-8")==markdown(report),
                    "published scorecard does not match verified logs")
            print("Verified",sum(r["status"]!="no-published-score" for r in report["series"]),
                  "archived series; qualifying trials:",report["passed_series"])
        elif args.json:
            print(json.dumps(report,ensure_ascii=False,indent=2))
        else:
            sys.stdout.write(markdown(report))
    except (ValueError, OSError, IndexError, KeyError, TypeError) as exc:
        parser.error(str(exc))
