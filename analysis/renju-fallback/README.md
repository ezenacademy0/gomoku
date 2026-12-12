# 일반 렌주 금수 복구 실측

[재현 국면과 패치 설명](../../docs/renju-fallback.md) ·
[패치](../../patches/renju-fallback.patch) ·
[수정한 Lab 1 빌드 정보](build.json)

이번 검사는 **합성 1수 진단**입니다. 같은 모서리 문제의 여덟 방향은
독립된 표본이 아닙니다. 실전 기보를 선별하지 않았으며 정식 대국은 0판입니다.

| 빌드 | 모서리 8방향에서 금수 선택 | 원방향에서 고른 칸 | 나머지 공통 대조군 |
|---|---:|---|---|
| 개발 원본 1387d113 (0.44.01) | 2/8 | (0,0) 금수 | 7/7 일치 |
| Lab 1 | 2/8 | (0,0) 금수 | 7/7 일치 |
| Lab 1 + 금수 복구 패치 | 0/8 | (4,0) 합법 | 7/7 일치 |

- 세 빌드 모두 `YXSHOWFORBID`로 금수 집합을 올바르게 돌려주었습니다.
  그런데 원본과 Lab 1은 `BOARD`에서 `corner-0`과 `corner-4`에
  금수 (0,0)을 반환했습니다. 세 독립 판정 방식으로 원방향 빈점 209개를
  전부 대조했습니다. 사사 금수 1개 외에 나머지 208개는 모두 합법이지만
  어느 곳을 두어도 백이 다음 수로 (0,0)에 놓으면 이깁니다.
- 공통 대조군 7개는 합법적인 유일 방어와 장목 동시 발생 시의 정확한 오목
  우선 착수 2개, 금수 목록만 대조하는 5개입니다. 목록 검사에는 한 축의 사사,
  장목, 기본 삼삼, 재귀 판정이 반대인 두 가지 삼삼이 포함됩니다.
- 수정본 전용 6개 중 한 곳만 허용한 두 경우는 각각 (4,0), (0,14)를
  반환했습니다. 224수 뒤 금수 한 칸만 남은 실제 배치, 금수만 허용한 마스크,
  전체 차단, 첫 중앙 차단은 모두 `ERROR No eligible placement.`를
  돌려주었으며 전후 금수 목록이 일치했습니다. 이는 정상 대국에서 허용되는
  착수 응답이 아니라 잘못된 요청을 명시하는 음성 대조군입니다.
- 먼저 Lab 1과 수정본 36개 프로세스, 다음으로 개발 원본 15개 프로세스를
  별도로 검사했습니다. 각 프로세스의 설정, 금수 목록, 실제 응답, 종료 상태를
  검증했습니다. 전체 51개에는 좌표를 요구하지 않은 목록 전용 검사도
  포함되며, 51번의 대국이 아닙니다. 오류가 없는 전체 엔진을 증명하지 않습니다.

## 출처와 변경 내역

- 미수정 개발 원본은 커밋 `1387d11312190ec66665d361ff07a7c70221b78a`이며
  공식 배포본 250615와 다릅니다. Lab 1 기준은
  `4822c4812faaa5c6cfda48d677b050ef4db592d5`입니다.
- 패치 SHA-256: `cc8ef6c264535f02c108773aa40bd9d32c1841f33e99a5df0a174db2aa5f2ed1`.
  먼저 같은 44개 객체를 다시 연결해 기존 Lab 1 실행 파일 해시 일치를
  확인했습니다. 사본에 패치를 적용해 `search/searchengine.cpp`와
  `command/gomocup.cpp`만 다시 컴파일하고 나머지 42개 객체는 재사용했습니다.
  수정본은 이름 대신 SHA-256으로 구분합니다. GCC 14가 기존 Pattern2x
  비트필드와 RootMove 내부 벡터 복사 경고를 출력했으며 빌드는 완료됐습니다.
  경고 자체를 해소했다는 뜻은 아닙니다.
- 첫 사전 검사에서 이력 배열을 객체 전용 파서로 읽어 `expected a JSON object`
  오류가 났습니다. 아직 엔진을 실행하기 전이었습니다. 진단기
  `diagram`의 한 줄을 `history = v.parse(raw)`에서
  `history = core.parse(raw)`로 바꿨습니다. 첫 SHA-256은
  `2205224a36263c9a74b5825f94d5ada796c6c2c01559ef617d4c39ab33fc2a94`,
  수정 SHA-256은 `2ce7846769e8fc2fd377d79622ab35b01a162a9d0faf78926a4edce0afc1387d`입니다.
  패치와 판정 기준, 국면은 그대로 유지했고 [사전 검사](preflight.log)
  6개가 모두 통과한 뒤 두 엔진을 비교했습니다. 개발 원본 검사에는 같은
  기준 15개를 사용하는 [별도 도구](../../tools/probe_renju_fallback_stock.py)를
  추가했습니다.

## 엔진 없는 검산

저장소 최상위에서 실행합니다. `verify`는 들여온 명령이나 엔진을 실행하지
않고 고정된 소스로 국면을 다시 만들고 등록 해시와 기록을 대조합니다.
원본의 기록된 응답과 현재 코드가 그 응답에 주는 판정을 확인할 수 있지만
실행 환경의 진본성은 해시만으로 입증되지 않습니다.

```sh
D=analysis/renju-fallback
P=a66ddec8ebd345dc1422f289c9b37cc65c868379a3f74fd6299a4b802f05a9e3
F=ea348e80419b50faabcbb7c8f4921a423fc7c9877b2c027fda9b98be79b1dde8
L=61dd3bbc75d348429c6a3b3a1d24949a31e2ae9359f9dc8542d8b51d9b11a664
S=b30676b815c6ce67cfb7220a5cb33528a65e6d0b04eb0583a452b04718b79e9e
sha256sum -c "$D/evidence.sha256"
mkdir -p build/renju-fallback-check
python3 -B tools/renju_fallback.py verify --plan-sha256 "$P" --candidate-sha256 "$F" \
  --log "$D/observed.jsonl" --log-sha256 "$L" > build/renju-fallback-check/report.json
python3 -B tools/probe_renju_fallback_stock.py verify --plan-sha256 "$P" \
  --log "$D/stock.jsonl" --log-sha256 "$S" > build/renju-fallback-check/stock-report.json
cmp "$D/report.json" build/renju-fallback-check/report.json
cmp "$D/stock-report.json" build/renju-fallback-check/stock-report.json
```

새 개발 원본 측정은 사용 가능한 `CPU`, 실행 파일 `STOCK`, 가중치와
설정 폴더 `RUNTIME`을 직접 지정한 뒤 실행합니다.

```sh
taskset -c "$CPU" python3 -B tools/probe_renju_fallback_stock.py run \
  --plan-sha256 "$P" --stock "$STOCK" --runtime "$RUNTIME" --log stock-new.jsonl
```
