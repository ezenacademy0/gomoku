"""Independent descriptive summary of a verified, immutable Swap2 Reply-v2 run."""
import collections
import json
from hashlib import sha256
from pathlib import Path
import sys


def query(h, answer, judge):
    add = [] if answer == "SWAP" else [list(map(int,s.split(","))) for s in answer.split()]
    assert judge["pos"] == h+add and judge["depth"] == 14-len(add)
    return [-abs(data[0]) if len(add)==2 else -data[0] for data in judge["window"][-2:]]


def tally(file):
    records = [json.loads(line) for line in file.read_bytes().splitlines()]
    assert records[-1]["t"] == "result" and not records[-1]["qualification"]
    primary = records[1:65]
    anchors = records[65:74]
    extra = records[74:-3]
    assert all(x["group"]=="familiar" for x in anchors)
    assert all(x["group"]=="coverage" for x in extra)
    changes, pairs, by_group = [], [], {}
    for group in ("geometry","stock-balanced","familiar","coverage"):
        rows = [x for x in primary+anchors+extra if x["group"]==group]
        by_group[group] = dict(locks=sum("lock" in r["ref"] for r in rows),
            balance=sum("balance" in r["ref"] for r in rows),
            confirmations=sum("confirm" in r["ref"] for r in rows),
            outcomes=dict(collections.Counter(r["on"]["events"][-1][2] for r in rows)),
            n=len(rows), offers=sum(r["kind"]=="offer" for r in rows))
        for x in rows:
            h=x["h"]
            a=x["on"]["answer"]
            if x["kind"]=="offer":
                assert len(h)==3 and len(a.split())==2
                cmd=x["handoff"]["command"]
                other=x["handoff"]["opponent"]["answer"]
                assert cmd==("YXNBEST 1" if other=="SWAP" else "TURN "+other)
                assert x["owner"]==dict(seat=2,final_color="white" if other=="SWAP" else "black")
                assert x["handoff"]["retained"]["window"]==x["handoff"]["cold"]["window"]
                pairs.append(dict(group=group,index=x["index"], seat=2, color=x["owner"]["final_color"],
                                  answer=a, opponent=other, continuation_command=cmd))
            else:
                assert x["owner"]==dict(seat=2 if len(h)==3 else 1,
                                        final_color="black" if a=="SWAP" else "white")
            if group in ("geometry","stock-balanced") and x["base"]["answer"]!=a:
                s,t=[query(h,x[role]["answer"],x["judge"][role]) for role in ("base","on")]
                changes.append(dict(group=group,index=x["index"],stones=len(h),before=x["base"]["answer"],
                                    after=a,delta13=t[0]-s[0],delta14=t[1]-s[1]))
    result = records[-1]
    assert len(changes)==result["primary"]["changed"]
    for d in [13,14]:
        values=[x[f"delta{d}"] for x in changes]
        count=result["primary"]["by_depth"][str(d)]
        assert count["net"]==sum(values) and count["better"]==sum(v>0 for v in values) \
                    and count["worse"]==sum(v<0 for v in values)
    interrupt=records[-3]["trial"]
    return dict(receipt_sha256=sha256(file.read_bytes()).hexdigest(), games=0,qualification=False,
                changed_primary=changes,actual_pairs=pairs,stages=by_group,
                lock_stop_observed=interrupt and interrupt["stopped"],
                short_clock_ms=[round(x["ns"]/1e6,3) for x in records[-2]["timed"]],
                primary_stop_ms=round(records[-2]["stopped"]["ns"]/1e6,3),
                max_primary_ms=round(max(x["on"]["ns"] for x in primary)/1e6,3),
                positive_screen=result["positive_screen"])


if __name__=="__main__":
    print(json.dumps(tally(Path(sys.argv[1])),sort_keys=True,indent=2))
