#!/usr/bin/env python3
"""One view of the requested rules. Validate receipts, do not execute engines or pool scores."""
import argparse
import json
from pathlib import Path
import sys

import caro_match
import rapfi_scorecard
import verify_rapfi as wire
import verify_renju_bridge as bridge
import verify_reply2_match as reply
from verify_rapfi import require, fields

ROOT = Path(__file__).resolve().parents[1]
OPENINGS = {
    "rif": ("a6e6cf18ab0323867353c5d2840892ceb0dd716b0a63e644f4f77326d48ec365",
            "c2563f282da4849a885bfa8eeb4a6e0bb7712fe3c0a869a45df3c613f1159259"),
    "yamaguchi": ("520b84f137701cc2fb9035379852186bb4f40aabf97863f0d5b131f0de48ecc2",
                  "51ce7853d2c7b656ca3aebba7c5f5c623b958cdf5e828800a803b0a2943eb17e"),
    "soosyrv8": ("29257d76d464c5f69bb8b7bea8844ebff317ecc98c18e1e80667cc47e5dd418a",
                 "6b3a8d6f2c232ea7596fb51c45fc2e881e1354999a1bd17430d367c7894c6a9a"),
    "taraguchi10": ("ce3267382d8d783887e485753994dc3b14e35a6f8a0b62e05fc5910c3c13e5f1",
                    "1d859d56672663e1b7cdc6709f3dc0991ef528abd3f418196322f7421a349870")
}
REPLY_PRE = "421c72d5a99142e57263a50fb5e131d68581ec6c80846d2a1a73933963c49e2d"
REPLY_POST = "a515ad4d9fec9b03225cc425b4c4accab0f102334999a4583de4cbdc04e129fe"
CARO_RACE = "d1a65ce7da50a07b53bb4da0847fca2ead42f2416795d453e2ef89b552947355"
B, F, R = "lab1-standard-b-20s", "lab1-freestyle-f1-20s", "lab1-renju-r1-20s"
D = "lab2-standard-d1-3s"
S, PRO, LONG = "lab1-ranked-swap2-500-2t", "lab1-pro-500-2t", "lab1-long-pro-500-2t"


def check_record(record, total):
    require(type(record) is list and len(record)==3 and
            all(type(n) is int and n>=0 for n in record) and sum(record)==total,
            "missing, combined or malformed outcomes")
    return record


def diagnostic(report, black, white):
    fields(report, completed=2, invalid=0, qualification=False, planned=2)
    require(all(type(n) is int and n>=0 for n in (black,white)) and black+white==2,
            "initial seats are not stone colours")
    return dict(record=check_record([report[k] for k in ("wins","losses","draws")],2),
                black=black,white=white,qualifies=False)


def threshold(row):
    # An unknown or incomplete result must never be turned into a loss, draw or win.
    if not row or row["status"]=="no-published-score":
        return dict(status="pending")
    fields(row,status="verified",turn_ms=20000,completed=10,invalid=0)
    expected = {B:("standard","comparison"), F:("freestyle","comparison"),
                R:("renju","renju-moves-20s")}
    require(row["id"] in expected and (row["rule"],row["category"])==expected[row["id"]],
            "only reviewed 20-second comparisons belong in this column")
    raw = check_record(row["candidate_record"],10)
    black = check_record(row["candidate_black"],5)
    white = check_record(row["candidate_white"],5)
    require([x+y for x,y in zip(black,white)]==raw,"unbalanced game colours")
    move_only = row["id"]==R
    flag=row["pinned_move_only_threshold_met"] if move_only else row["qualified"]
    require(flag is (raw[0]>=9),"threshold mismatch")
    return dict(status="met" if flag else "missed",record=raw,move_only=move_only,
                black=black,white=white)


def audit():
    official=rapfi_scorecard.scorecard(ROOT)
    rows={r["id"]:r for r in official["series"]}
    require(set(official["passed_series"])<={B,F},"new comparison requires review")
    tests={k:threshold(rows.get(k)) for k in (B,F,R)}
    short={}
    for k,n in ((S,2),(PRO,2),(LONG,2),(D,8)):
        if k==D and k not in rows:
            continue
        r=rows[k]
        fields(r,completed=n,turn_ms=3000 if k==D else 500,status="verified",qualified=False,invalid=0)
        short[k]=check_record(r["candidate_record"],n)
    other={}
    sequences=set()
    for rule,(pre,post) in OPENINGS.items():
        data=bridge.audit(ROOT/"analysis/renju-bridge"/rule,pre,post)
        fields(data,rule=rule,native=False,state="complete")
        other[rule]=diagnostic(data,data["black"],data["white"])
        sequences.update(g["position_sha256"] for g in data["games"])
    repl=reply.audit(ROOT/"analysis/swap2-reply-v2/paired",REPLY_PRE,REPLY_POST,code=ROOT/"tools")
    fields(repl,audit="consistent")
    second=diagnostic(repl,repl["candidate_black"],repl["candidate_white"])
    second["changed"]=repl["candidate_overrides"]
    race=caro_match.audit(ROOT/"analysis/caro-race.jsonl")
    fields(race,native_caro=False,qualified=False,mode="pair",games=2,log_sha256=CARO_RACE)
    return dict(main=tests,short=short,adapters=other,distinct_six_stone_histories=len(sequences),
                reply2=second,caro_same_engine_control=True,pooled=False,strength_multiple=None,
                attested_execution=False)


def score(values):
    return "·".join(str(x) for x in values)


def verdict(data):
    if data["status"]=="pending":
        return "최종 기록 없음"
    result="통과" if data["status"]=="met" else "미달"
    return score(data["record"])+" ("+result+")"


def markdown(report):
    a=report["adapters"]
    ap=lambda k:"[공통 개국](renju-bridge.md) "+score(a[k]["record"])
    m=report["main"]
    q=report["short"]
    s=report["reply2"]
    d1="RC1 D1 결과 미공개" if D not in q else "[RC1 D1 · 3초](../analysis/lab2-d1/closed-v1) "+score(q[D])
    names={B:"표준룰 B",F:"자유룰 F1"}
    passed=[name for k,name in names.items() if m[k]["status"]=="met"]
    text=f"""# 목표별 대국 현황

**20초 대조군 비교에서 9승 통과: {', '.join(passed) or '없음'}.** 일반 렌주는 착수만 따로 판정합니다.
숫자 순서는 개량판 **승·패·무**입니다. 20초는 통신을 포함한 한 수의 상한입니다.
흑 5판과 백 5판을 모두 유효하게 마쳐야 하며 무승부는 승리가 아닙니다.

| 요청 규칙 | 20초 10판 기준 | 구분해서 볼 기록 |
|---|---|---|
| 1. Taraguchi-10 | 전용 원본 없음 | {ap("taraguchi10")} |
| 2. Swap2 | 본 비교 없음 | [첫 제안 변경](empty-diagnostics.md) {score(q[S])}, [응답 변경](swap2-reply-v2-pair-results.md) {score(s['record'])} |
| 3. Soosõrv-8 | 전용 원본 없음 | {ap("soosyrv8")} |
| 4. Yamaguchi | 전용 원본 없음 | {ap("yamaguchi")} |
| 5. 클래식 RIF | 전용 원본 없음 | {ap("rif")} |
| 6. 일반 렌주 | 착수만: {verdict(m[R])} | [R1은 개국 교섭·패스 제외](renju-moves.md) |
| 7. 표준룰 | [B](standard-b.md) {verdict(m[B])} | {d1} |
| 8. 자유룰 | [F1](freestyle-f1-results.md) {verdict(m[F])} | 5목 이상이면 승리, 표준룰과 별도 |
| 9. Caro | 전용 원본 없음 | [같은 원본끼리의 정책 대조](caro-adapter.md)는 개량판 대국에서 제외 |
| 10a. Pro | 전용 원본 없음 | [외부 제한](empty-diagnostics.md) {score(q[PRO])} |
| 10b. Long Pro | 전용 원본 없음 | [외부 제한](empty-diagnostics.md) {score(q[LONG])} |

## 비교 범위

- 대조군은 수정 전 개발판 1387d113입니다. 본 비교의 후보는 Lab 1입니다.
  [전체 기보 검증표](scorecard.md)에 정식 릴리스 250615, 원본 자가 대국, 흑 편향
  예비 세트 A와 다른 단축 기록을 따로 두었습니다. 후보·대조군·규칙·시간이
  다른 결과를 합산하지 않았습니다. 기력 배수는 확인할 수 없습니다.
- 전용 원본 없음은 해당 절차를 원본이 기본으로 처리하지 못한다는 뜻입니다.
  [규칙 지원 범위](pro-opening.md)와 실제 대국 여부를 구분합니다. 공통 개국은
  두 엔진에 같은 외부 협상 절차를 붙인 것입니다. 한 결정 20초, 흑 7수부터
  한 수 0.5초입니다. 네 절차에서 나온 첫 여섯 돌의 서로 다른 수순은
  {report["distinct_six_stone_histories"]}개뿐이므로 여덟 판을 독립 표본으로 보지 않습니다.
- Swap2와 Pro 계열의 단축 대국은 착수당 0.5초입니다. Swap2 응답 변경판은
  첫 자리와 둘째 자리를 한 번씩 맡았지만 최종 색은 흑 {s['black']}판·백 {s['white']}판이었습니다.
  실제로 기존 판단을 바꾼 횟수는 {s["changed"]}회입니다.
- 저장소 최상위에서 •python3 -B tools/rule_status.py --check•를 실행하면
  기보와 사전·사후 해시를 오프라인으로 다시 확인합니다. 공개 기록의 일관성
  검사이며, 실행 환경이나 실험 주체를 공증하는 것은 아닙니다.
"""
    return text.replace("•",chr(96))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--json",action="store_true")
    mode.add_argument("--check",action="store_true")
    args=cli.parse_args()
    try:
        report=audit()
        out=markdown(report)
        if args.check:
            require((ROOT/"docs/rule-status.md").read_bytes()==out.encode(),"stale rule-status.md")
            print("Verified coverage; no pooling, no strength multiple.")
        elif args.json:
            print(json.dumps(report,indent=2,sort_keys=True,ensure_ascii=False))
        else:
            sys.stdout.buffer.write(out.encode())
    except (ValueError,TypeError,KeyError,AttributeError,OSError,RuntimeError,ImportError,
            OverflowError,RecursionError,StopIteration) as exc:
        cli.error(str(exc))

