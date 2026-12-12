# 표준룰: 수비와 동시에 이기는 수를 패배로 본 오류

Rapfi 개발 소스 `1387d11312190ec66665d361ff07a7c70221b78a`의
`Rapfi/game/wincheck.h`만 변경합니다. 렌주 수비점 패치와 별도로
컴파일하고 비교했습니다. **실제 첫 선택과 승패가 바뀐 사례가 아닙니다.**
표준룰에서 두 번째 이하 후보의 강제승을 강제패로 판정한 오류입니다.

## 원인과 수정

현재 쪽에 사삼이 있고 상대에게 단순 사 공격이 없으면 즉시 5수 승으로
반환하던 빠른 판정 경로에서, 활사 또는 서로 다른 두 사를 동시에 만드는
수(`B_FLEX4`)는 단순 사 개수에 포함되지 않았습니다. 상대방이 반드시
막아야 하는 바로 그 지점에서 역으로 두 곳에 오목을 노릴 수 있습니다.

패치는 상대에게 `B_FLEX4`가 있으면 무조건 승리를 선언하지 않고 기존
후속 검사로 넘깁니다. 사삼 후보를 가상으로 두고 실제 의무 방어점에서 상대가
역공할 수 있는지 확인합니다. 공유 판정 코드라 다른 룰의 같은 조건에도
적용되며, 아래의 독립 증명과 새 점수 비교는 표준룰만 해당합니다.

## 독립 증명과 결과

`verify_standard_counterfour.py`는 중앙 흑돌로 시작하는 합성 20수 국면을
사용합니다. 각 착수의 빈칸과 조기 종국 여부를 확인한 뒤, 모든 방향의
연속 다섯 칸에서 양옆에 같은 돌이 붙은 경우를 제외하고 승리점을 직접 셉니다.
0부터 세는 (7,6), 즉 **흑 H7** 후에 백의 모든 첫 응수 204개와 필요한
추가 응수 202개를 검사해 흑이 7수 이내에 이긴다는 것을 보입니다.
백 L8로 사삼을 두면 흑 K7로 막는 동시에 흑에게 G7과 L7 두 승리점이
생깁니다. 백 K7이면 흑 L8로 막은 뒤 다시 백의 모든 응수를 확인합니다.

- 같은 한 국면을 회전·반사한 8개에서 원본은 해당 후보를 모두 `-M6`,
  수정본은 모두 `+M7`로 평가했습니다.
- 두 엔진 모두 더 빠른 승착을 선택했고, 대칭별 최종 선택은 8개 모두
  같았습니다. H7이 유일한 승착이라는 주장이나 승률 증거가 아닙니다.
- 별도 프로세스로 `START 15`, `INFO RULE 1`, `INFO THREAD_NUM 1`,
  `INFO MAX_DEPTH 12`, `INFO TIMEOUT_TURN 20000`, `YXBOARD`,
  `YXNBEST 11`을 사용했습니다. 루트 착수 제한은 없습니다. 리눅스 x86-64,
  GCC 14, AVX512 VNNI, 동일한 Mix9SVQ 설정입니다.

## 재현

인수 없이 실행하면 독립 증명만 수행합니다. 점수를 대조하려면
`message_mode = "normal"`, 좌표 변환 `none`인 설정과 동일한 가중치를 사용합니다.

```sh
python3 -B tools/verify_standard_counterfour.py
python3 -B tools/verify_standard_counterfour.py --base /path/to/clean-rapfi \
  --candidate /path/to/improved-rapfi --config /path/to/runtime/config.toml
```

[원본에 적용하는 개별 패치](../patches/standard-counterfour.patch) · [실제 응답 기록](../analysis/standard-counterfour-results.json)
