# Swap2 Reply v2 · 두 자리 단축 진단 결과

**개량판 1승 1무, 무효 0판. 두 판 모두 실제로 둔 색은 백입니다.**
자리를 바꾼 두 판이지 동일 시작도를 흑백만 바꾼 대국이 아닙니다.
[대국 전 규약](swap2-reply-v2-pair.md) ·
[사전 고정한 설정](../analysis/swap2-reply-v2/paired/pre-match.md) ·
[기록 요약](../analysis/swap2-reply-v2/paired/summary.json)

| 대국 | 개량판 자리 | 세 돌을 받은 쪽의 선택 | 개량판 결과 | 한 응답 최장 |
|---|---|---|---|---:|
| [1](../analysis/swap2-reply-v2/paired/game-001.jsonl) | 처음 제안 | 수정 전 개발판이 교환해 흑 선택 | 백 76수 승 | 324.15ms |
| [2](../analysis/swap2-reply-v2/paired/game-002.jsonl) | 두 번째 | 개량판이 백4 (9,8) 착수 | 백 225수 무승부 | 326.93ms |

좌표는 0부터 셉니다. 두 판의 첫 세 돌은 달랐습니다. 개량판이 세 돌을
직접 받고 판단한 기회는 둘째 판 한 번뿐입니다. 깊이 20까지 읽고 기존
결정 그대로 백을 택했습니다. 별도 추가 검사, 두 돌 제안, 기존 선택 변경,
시계·미완료로 인한 원래 동작 복귀는 모두 0건이었습니다. 두 자리에서
프로토콜이 작동했다는 증거지만 **새 수락 정책의 개선 효과는 확인하지 못했습니다.**
기존 추첨판이나 다른 룰과 합산하지 않았으며, 1스레드·0.5초 한도에서
얻은 진단이라 20초·흑백 5판씩의 정식 기준으로 세지 않습니다.

## 다시 확인하기

- [실행 파일·자산·검증 코드까지 확인한 기록](../analysis/swap2-reply-v2/paired/full-audit.json)
- [검증 코드·장부·기보만으로 다시 확인한 기록](../analysis/swap2-reply-v2/paired/offline-replay.json)

아래 절차는 엔진 실행 없이 공개한 기보를 확인합니다. `.lock`도 필요합니다.
실제 CPU 사용이나 실행 경위를 외부 서명으로 입증하지는 않습니다.

```sh
P=analysis/swap2-reply-v2/paired
PRE=421c72d5a99142e57263a50fb5e131d68581ec6c80846d2a1a73933963c49e2d
POST=a515ad4d9fec9b03225cc425b4c4accab0f102334999a4583de4cbdc04e129fe
mkdir -p build
python3 -B tools/verify_reply2_match.py "$P" --manifest-sha256 "$PRE" \
  --summary-sha256 "$POST" --code tools >build/reply2-replayed.json
cmp "$P/offline-replay.json" build/reply2-replayed.json
```
