# 완료 깊이의 다수표가 고른 패착

[사전에 고정한 검증 범위](vote-losses.md) · [검증기](../tools/verify_vote_losses.py) ·
[전체 여섯 수와 재생 가능한 증명](../analysis/vote-losses/replay.json)

**마지막으로 완료된 반복의 표만 믿는 방식은 그대로 채택하지 않습니다.**
앞서 두 투표 방식의 선택이 달랐던 네 건을 모두 검사했습니다. 동일한 두 수가
서로 반대 방향으로 바뀐 중복을 제거하면 여섯 수입니다. 이 중 한 수에서
상대의 강제승이 증명됐습니다. 다른 다섯 수의 승패는 모릅니다.

공개 개발 국면 [stock-14-00050](../openings/standard-development-v3.json)의
표준룰 흑 15수입니다. 9스레드·요청 4,096노드에서 중단 순간의 기록으로
고른 수는 H12 `[7,11]`이고, 마지막 완료 기록만 모은 [실험판](commit-vote-results.md)은
J10 `[9,9]`을 택했습니다. 실행 중이던 한 작업자의 `-29992` 신호가
이전 반복의 양수 평가와 충돌했던 사례입니다. 수순을 직접 확인해 보니:

1. 흑 J10 뒤 백은 **G10** `[6,9]`에 둡니다.
2. 이어지는 흑의 209가지 합법 수비를 모두 확인했습니다.
   그중 206개에는 백 G7 `[6,6]`, 나머지 3개에는 백 F9 `[5,8]`로
   서로 다른 두 승리점을 엽니다. 흑이 먼저 이길 길도 없습니다.
3. 흑 한 수로 둘 다 막을 수 없으므로 **백 G10을 포함해 5수 이내에
   백이 이깁니다.** 개량판의 실전 패배 기록은 아닙니다. H12가 비기거나
   이긴다는 뜻도 아니며 미완료 평가를 항상 우선하자는 결론도 아닙니다.

사전 입력과 코드를 대조한 뒤 표준 라이브러리로 재현합니다.

```sh
POST=72d5fc1a1ce18bad632cfb551422b7c91c3951fe9233b4cff1d7044549cf1dba
python3 -B tools/verify_vote_losses.py --replay analysis/vote-losses/replay.json --receipt-sha256 "$POST"
python3 -B tools/verify_vote_losses.py | cmp - analysis/vote-losses/replay.json
```
