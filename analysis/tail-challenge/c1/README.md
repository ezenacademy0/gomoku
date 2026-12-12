# C1 합성 종반 진단 결과

**착수의 질은 동률이었습니다.** 독립 심판이 판정한 승·무·패와 최적 거리까지
두 엔진이 모두 24개 사례에서 일치했습니다. Tail-1이 더 빨리 답한 사례는
19개였습니다. 한 사례에 한 번씩만 시간을 잰 결과이며, 승률이나 전체 기력의
향상을 입증하지 않습니다. **대국은 0판**입니다.

| 규칙 | 엔진 | 최적 결과 | 최적 거리 | 응답 중앙값 | 최대 응답 | Tail 표시 일치/출력 |
|---|---|---:|---:|---:|---:|---:|
| 표준 | Lab 1 | 12/12 | 12/12 | 21.455 ms | 57.821 ms | 해당 없음 |
| 표준 | Tail-1 | 12/12 | 12/12 | 2.150 ms | 9.932 ms | 12/12 |
| 자유 | Lab 1 | 12/12 | 12/12 | 6.675 ms | 114.989 ms | 해당 없음 |
| 자유 | Tail-1 | 12/12 | 12/12 | 2.060 ms | 9.375 ms | 10/10 |

- 표준룰의 7수 승리 문제 2개에서는 두 엔진이 서로 다른 최선의 수를 골랐습니다.
  나머지 22개는 같은 좌표였습니다. 같은 판형 2개를 각각 표준룰·자유룰로
  검사했으므로 서로 다른 판형은 22개입니다.
- 자유룰에서 가장자리 6목으로 즉시 이길 수 있는 두 사례에는 Tail 표시가
  없었습니다. 반환한 좌표만 정답으로 확인했으며 Tail 탐색 성공에는 넣지
  않았습니다. 표시된 22개에서는 빈점 수와 주장한 거리, 실제 선택한 수의
  거리, 최적 거리가 모두 일치했습니다.
- 표준룰 10/12, 자유룰 9/12에서 Tail-1이 더 빨랐습니다. 매번 새 프로세스에서
  초기화와 가중치 로드 후 BOARD 명령부터 좌표 수신까지 측정했습니다. 동일한
  논리 CPU 1개, 1스레드, 해시 128 MiB, 내부 350 ms·외부 500 ms였습니다.
- 22개 생성 항목은 전부 첫 시도에 조건을 만족했습니다. 기준값별 사례 수는
  +1 2개, +5·+7·+9 각 4개, 0 6개, −6 4개입니다. −6은 패배를 피할 수
  없으나 최선으로 두면 총 여섯 수까지 늦출 수 있다는 뜻입니다.
  독립 심판은 첫 수 전부를 포함해 17,633,595회 자식 수를 검토했습니다.
  이는 고유 상태 수가 아닙니다.

## 재검증

[사전 규약](../../../docs/tail-challenge.md)과 등록 목록은 커밋
`a665d5d42a85f8094c16d8f7e04a8965023c583c` 기준입니다. 등록 목록 SHA-256은
`fcffa9944bb64d8f49d020db429497e836a202b23e54ff800dea4a6623e78751`입니다.
등록 소스 9개, 사전 검사 7개가 통과했습니다. 다음 세 해시를 실제 엔진
실행 전에 별도로 고정했습니다.

- 독립 심판 바이너리: `a2aac840b6f6a8fcf02a4d8050191a22a464e0568e8b25202531faa0b95d8eb2`
- 선별 기록: `32c95cfd4e03f97829aaf247c2f7e4d1653a5cd6c9bffd0d77dc7d8a48121d03`
- 국면 파일: `ec2bf62091fb5600964a94f75362b2edf266f65366d2b5e7085f374941c289af`

엔진 응답 48개를 기록한 후 `replay`로 전체 선별을 다시 계산했고,
`verify`로 기록과 보고서를 대조했습니다. 아래 명령은 엔진을 부르지
않습니다. Linux 저장소 최상위에서 `CPU`에는 사용 가능한 논리 CPU 한 개를
지정합니다. 다른 빌드 환경에서는 심판 바이너리 해시가 다를 수 있으므로
신뢰하는 등록 소스로 직접 빌드합니다. 해시와 로그는 내용의 일관성을
점검할 뿐 실행 환경 자체를 인증하지 않습니다.

```sh
D=analysis/tail-challenge/c1
sha256sum -c analysis/tail-challenge/registration.sha256
(cd "$D" && sha256sum -c evidence.sha256)
mkdir -p build/c1-replay
taskset -c "$CPU" g++-14 -std=gnu++17 -O3 tests/tail_reference.cpp -o build/c1-replay/reference
REF=$(sha256sum build/c1-replay/reference | cut -d ' ' -f 1)
J=32c95cfd4e03f97829aaf247c2f7e4d1653a5cd6c9bffd0d77dc7d8a48121d03
P=ec2bf62091fb5600964a94f75362b2edf266f65366d2b5e7085f374941c289af
S=df9609b6af9a6923359c3e1ed9113e216f8b6593fabd0afc8f7cafb3cc3bd4a2
taskset -c "$CPU" python3 -B tools/tail_challenge.py replay \
  --literal build/c1-replay/reference --literal-sha256 "$REF" \
  --journal "$D/selection.jsonl" --journal-sha256 "$J" \
  --split "$D/positions.json" --split-sha256 "$P"
taskset -c "$CPU" python3 -B tools/tail_challenge_study.py verify \
  --journal "$D/selection.jsonl" --journal-sha256 "$J" \
  --split "$D/positions.json" --split-sha256 "$P" \
  --log "$D/study.jsonl" --log-sha256 "$S" > build/c1-replay/report.json
cmp "$D/study-report.json" build/c1-replay/report.json
```
