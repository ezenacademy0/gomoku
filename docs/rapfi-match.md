# Rapfi 대국 실행 및 복구

이 도구는 **상대와 개량판의 실제 대국**과 **통신·시간 점검**을 구별한다.
실행에 Linux, Python 3.11 이상과 **신뢰할 수 있는** Rapfi 실행 파일 두 개가 필요하다.
별도 작업 폴더를 쓰지만 악성 실행 파일을 격리하는 보안 샌드박스는 아니다.
파이썬용 추가 패키지나 네트워크는 사용하지 않는다.

## 입력

- `--baseline`은 수정하지 않은 Rapfi, `--candidate`는 같은 버전을 기반으로 한 개량판이다.
  변형별로 새 실행 폴더를 사용한다. 동일 실행 파일은 진단 모드에서 명시적으로
  `--allow-selfplay`를 넘길 때만 허용한다.
- `--config-dir`에는 `config.toml`, `model210901.bin`, 표준·자유룰 및 렌주 흑백의
  Mix9SVQ 가중치 4개가 필요하다. 코드 상단의 SHA-256 목록을 대조한다. 0.43.01과
  0.44.01은 고전 평가 모델의 **이름은 같아도 파일이 호환되지 않는다**.
  두 버전 간 혼합 대국은 지원하지 않는다.
- `--openings`은 UTF-8 JSON이다. 아래 예시는 오프닝 하나를 두 번, 개량판이 흑인 판과
  백인 판으로 실행한다. 각 좌표는 0부터 시작하는 `[x,y]`, 첫 돌은 흑이다.
  15×15 판에서 선수가 착수할 차례는 주어진 돌 수로 결정한다.

```json
{"rule":"standard","size":15,"openings":[{"id":"example","moves":[[7,7],[8,7],[6,6],[8,8]]}]}
```

규칙은 `standard`(정확히 오목), `freestyle`(장목도 승리), `renju`(진단 전용)
중 하나다. 렌주는 금수 및 흑·백 승리 조건을 별도 판정하나 개국 교환 절차나 패스를
구현한 것이 아니다. 금수는 판정 불일치를 보수적으로 격리하기 위해 무효 처리한다.
**주어진 수순을 두는 것은 오프닝 제안·교환 능력을 시험한 것이 아니다.**

## 실행

다음은 **진단** 예시다. CPU 번호와 스레드 수를 실제 호스트에 맞춘다.
출력 폴더의 상위 폴더가 존재해야 하며, 새 실행에서 출력 폴더 자체는 없어야 한다.

```sh
taskset -c 0-1 python3 -B tools/rapfi_match.py \
  --baseline ./stock --candidate ./variant --config-dir ./runtime \
  --rule standard --openings openings/standard-smoke.json \
  --threads 2 --turn-ms 500 --margin-ms 150 --output ./smoke-01
```

**정식 조건**은 독립적으로 준비한 서로 다른 오프닝 다섯 개를 흑백 교대로 총 열 판 둔다.
개량판과 원본의 출처, 빌드 조건, 가중치, CPU와 다른 작업의 간섭 여부,
개발에 쓰지 않은 오프닝인지 확인한다. 고정된 수순의 좌우·상하 대칭, 회전 및 같은 색 안의
착수 순서만 다른 판은 거부한다. 위치 이동·색 교환 중복 여부는 별도 검증에서도 확인한다.
사전에 먼저 매니페스트 해시를 **실행 폴더 밖**에 보관한 다음 실제로 시작한다.

```sh
set -- --baseline ./stock --candidate ./variant --config-dir ./runtime \
  --rule standard --openings ./fresh-five.json --mode acceptance \
  --threads 4 --turn-ms 20000 --margin-ms 500 --output ./trial-01
taskset -c 0-3 python3 -B tools/rapfi_match.py "$@" --prepare-only
# 아래 값은 준비 단계에서 출력된 manifest_sha256으로 교체한다.
PIN='PASTE_THE_PREMATCH_SHA256_HERE'
taskset -c 0-3 python3 -B tools/rapfi_match.py "$@" --resume --manifest-sha256 "$PIN"
```

`acceptance`는 위 조건으로 실행하는 모드이지 성능 인증이 아니다.
성적 기준은 완료한 열 판에서 흑 5판·백 5판, 무효 0판, 개량판 승리 9판 이상이다.
무승부를 승리로 치지 않으며, 다른 실행 폴더의 수를 합치지 않는다.
열 판의 결과만으로 실제 승률이나 ‘10배’의 강함이 증명되지 않는다.

## 시간과 실행 무결성

- 엔진별로 실행 파일과 같은 설정·평가 파일을 별도 임시 폴더로 복제한다.
  매판 전후 파일 목록과 SHA-256을 검사한다. 매판 새 프로세스를 띄운다.
  두 엔진이 같은 CPU 마스크를 상속하는지 확인한다. `INFO strength 100`, 같은
  `thread_num`과 `hash_size`(기본 131072 KiB), 매치 전체 제한 없음,
  상대 차례에 미리 생각하기와 외부 DB 꺼짐을 요청한다. 명령은 기록하나
  실시간 스레드 활용률이나 엔진의 모든 내부 설정을 직접 읽어 내지는 못한다.
  공유 호스트에서 하드웨어상 절대 최고 성능을 보장하지 않는다.
- `START 15` 후 양쪽에 동일한 정적 `YXBOARD`·`TRACESEARCH` 점검을 한다.
  해당 룰의 신경망이 로드되고 평가값이 출력됐는지 본 뒤
  `YXHASHCLEAR`·`RESTART`로 상태를 비운다. 이 단계는 대국 및 착수 시간이 아니다.
- 첫 결정은 각자의 관점에서 `BOARD`(1=자기 돌, 2=상대 돌), 빈 판이면 `BEGIN`,
  이후 상대의 마지막 수를 `TURN`으로 준다. 의도 기록을 디스크에 남긴 후
  명령 쓰기 직전부터 응답 한 줄을 완전히 읽은 시각까지 단조 시계로 잰다.
  좌표 한 건에 대해 두 번째 결정 요청을 하지 않는다. 착수당 외부 제한 20초,
  기본 500ms 여유를 빼면 양쪽에 실제 전달되는 `timeout_turn`은 19,500ms다.
  `--margin-ms 0`이면 엔진에도 20,000ms를 전달하지만 통신 여유가 없다.
  제한은 실행 파일이 보고하는 탐색 시간으로 대신할 수 없다.
- 좌표가 온 후 다음 명령을 받을 수 있는지 읽기 전용 `ABOUT`과
  `YXSHOWHASHUSAGE`로 확인한다. 이 동기화는 착수 시간 밖에서 한다.
  엔진이 응답 직후 명령을 버릴 수 있어, 이때에만 `ABOUT`을 반복할 수 있다.
  미처리 중복 좌표나 비정상 출력은 통과시키지 않는다.
- 통신·실행 실패, 불법 착수, 시간 초과, 비정상 종료 등은 **기권승이 아니라 무효**다.
  첫 무효에서 중지하며 기술적으로 무효인 판을 승패로 환산하지 않는다.

## 기록·일시 정지·재개

`manifest.json`은 실행 조건, 코드·두 엔진·평가 파일의 SHA-256,
오프닝과 식별자를 담는다. `openings.json`은 입력 파일의 원본 바이트다.
`game-NNN.jsonl`은 실제 시작, 설정, 착수 요청, 응답·경과 시간, 종료·결과를
순서대로 저장한다. `.lock`에는 확정된 각 게임의 해시가 기록되며 실행 중
동일 폴더의 경쟁 실행을 막는다. `status.json`은 덮어쓰는 진행 표시일 뿐이다.
`summary.json`은 종료 시 한 번 생성하고, 출력한 SHA-256을 외부에 보관한다.
이미지·실행 파일·모델 원본은 기록 폴더에 넣지 않는다.

- `--stop-after 2`는 두 번째 판을 끝낸 **경계**에서 중지한다. 재개할 때는
  이 옵션을 빼고 원래 인수와 함께 `--resume --manifest-sha256 "$PIN"`을 준다.
  매니페스트·CPU 마스크·평가 파일·코드 또는 이미 확정된 로그가 달라지면 거부한다.
- 진행 중 중단되어 확정되지 않은 판, 무효, 이미 끝난 시리즈는 덮어쓰거나 자동 재경기하지
  않는다. 사유가 해결된 뒤에도 원본을 보존하고 별도 시리즈로 구분한다.
- 엔진 없이도 아래처럼 독립 검증한다. 해시는 가능한 경우 폴더에 든 값을 다시 읽지 말고
  별도로 기록했던 것을 사용한다. 이 검사는 기록의 내부 일관성을 검증하며, 실행 기원이나
  위조되지 않았다는 사실 자체를 증명하지 않는다.

```sh
python3 -B tools/verify_rapfi.py ./trial-01 \
  --manifest-sha256 "$PIN" --summary-sha256 "$POSTMATCH_SHA256" \
  --baseline ./stock --candidate ./variant --assets ./runtime --code tools
python3 -B -m unittest discover -s tests -p 'test_rapfi_match.py'
python3 -B -m unittest discover -s tests -p 'test_renju_referee.py'
```

`tools/renju_referee.py`와 해당 테스트는 이전 독립 엔진 작업의
[동일 저장소 스냅샷](https://github.com/ezenacademy0/gomoku/tree/d840ba0a9badf0d3ecc5d48c283a6d51e696f283)
에서 가져왔다. 대국 승패나 엔진 자체는 가져오지 않는다.
