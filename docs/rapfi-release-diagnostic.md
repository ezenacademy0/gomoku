# Rapfi 배포판과 개발판의 별도 진단

`tools/rapfi_release_match.py`는 **비교 진단 전용**이다. 기존
[동일 기반 대국](rapfi-match.md)의 `acceptance`와 합치지 않는다.
후보 성능이 더 좋더라도, 원본 버전·컴파일러·고전 평가 모델까지 다르므로
개량 패치 하나의 효과로 해석할 수 없다. 패치의 효과는 같은 소스 버전·빌드 옵션의
원본과 따로 비교한다.

| 항목 | 원본 역할 | 후보 역할 |
|---|---|---|
| 코드 | [정식 250615](https://github.com/dotb1ue/rapfi/releases/tag/250615), 0.43.01 | [개발판 기준 커밋](https://github.com/dotb1ue/rapfi/tree/1387d11312190ec66665d361ff07a7c70221b78a), 0.44.01 또는 그 개량판 |
| 실행 파일 | Linux Clang AVX-512 VNNI 공식 실행 파일, SHA-256 `b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801` | 비교할 각각의 빌드를 별도 해시로 기록 |
| `model210901.bin` | SHA-256 `2fa08cb15cf240d9533548c3e011b03d46809f6858362e97ee873d0632aa2015` | SHA-256 `b3425ab5dbb73b25aad6f1c816e4700438c1fca265bf7a9c42aa3c2c006444af` |

**고전 평가 파일이 다른 이유:** 위 두 버전은 이 파일의 이름이 같지만 형식이 다르다.
상대 버전의 파일을 쓰면 실제 설정 검사에서 양쪽 모두 모델 로드에 실패한다.
`config.toml`과 Mix9SVQ 신경망 가중치 4개는 **양쪽 모두 동일한 바이트**여야 한다.
각 역할에 맞는 별도 설정 폴더를 지정한다. 통신 단계에서 버전, 해당 규칙 가중치 로드,
실제 신경망 평가 출력을 확인한다. 후보의 기준 커밋은 빌드 입력에 대한 선언이다.
실행 파일의 SHA-256과 소스·패치·컴파일 기록을 따로 대조해야 한다.

## 실행 예시

Linux, Python 3.11 이상, 위 실행 파일 명령어 집합을 지원하는 호스트가 필요하다.
오프닝 파일은 [기존 도구의 입력 형식](rapfi-match.md#입력)을 그대로 사용한다.
코드 버전 혼입을 막기 위해 동봉된 `rapfi_match.py`와 `renju_referee.py`의
SHA-256을 확인하므로 원본의 줄바꿈도 보존한다.

```sh
set -- --baseline ./release/pbrain-rapfi-linux-clang-avx512vnni \
  --candidate ./variant --baseline-config-dir ./release \
  --candidate-config-dir ./dev-runtime --rule standard \
  --openings openings/standard-smoke.json --threads 2 \
  --turn-ms 500 --margin-ms 150 --output ./release-smoke-01
taskset -c 0-1 python3 -B tools/rapfi_release_match.py "$@" --prepare-only
PIN='PASTE_THE_PREMATCH_SHA256_HERE'
taskset -c 0-1 python3 -B tools/rapfi_release_match.py "$@" --resume --manifest-sha256 "$PIN"
```

위 예시는 통신 진단을 위해 양쪽 모두 착수당 500ms 외부 제한, 350ms 엔진 요청으로 실행한다.
기본값은 각각 20,000ms·19,500ms다. 준비 명령 없이 처음부터 실행할 수도 있지만
재개에는 기존 매니페스트 해시가 필요하다. `--stop-after`는 확정된 게임 경계에서만 중지한다.
진행 중 중단·무효·종료 후에는 재경기하지 않는다.

## 기록

`schema: 2`, `mode: release-diagnostic`만 생성한다. `manifest.json`에
`assets.baseline`과 `assets.candidate`를 나눠 기록하고, 각 역할의 실제 모델 해시를
시작·종료 시 대조한다. 기존 스키마의 성적표로 읽거나 정식 9승 기준에 포함시키지 않는다.
`.lock`(숨김 파일), `openings.json`, `manifest.json`, 모든 `game-NNN.jsonl`,
`summary.json`을 원래 바이트 그대로 보존한다. 매판 기록 파일의 전체 SHA-256을
영수증과 결과 요약에 각각 기재한다. 좌표와 진단 메시지는 프로토콜 수준에서
기록하며, 실행 환경의 절대 경로는 설정·가중치 파일명으로 정리한다.
외부 기록용 해시는 준비 직후와 종료 직후 각각 출력한다. 유효한 대국에 한해
승·무·패를 보고하고, 같은 조건에서 실행해도 다중 스레드의 착수 결과는 달라질 수 있다.

```sh
python3 -B -m unittest discover -s tests -p 'test_rapfi_release_match.py'
```

별도 검증기는 같은 폴더의 기록과 외부에서 확보한 해시, 선택적으로 실행 파일과
설정 폴더까지 읽어 대조한다. 실행 파일을 시작하지 않는다.

```sh
python3 -B tools/verify_release_match.py ./release-smoke-01 \
  --manifest-sha256 "$PIN" --summary-sha256 "$POSTMATCH_SHA256" \
  --baseline ./release/pbrain-rapfi-linux-clang-avx512vnni --candidate ./variant \
  --baseline-assets ./release --candidate-assets ./dev-runtime --code tools
```

## Lab 1 대 정식 250615: 표준룰 단축 진단 결과

[전체 기보](../benchmarks/lab1-release-500-2t) · [독립 감사](../analysis/lab1-release-500-2t-audit.json) · [공식 배포판 설정 확인](../analysis/lab1-release-baseline.json) · [Lab 1 설정 확인](../analysis/lab1-release-candidate.json)

**개량판 3승 0패 5무**입니다. 무효는 없었습니다. [같은 개발판과의 단축 대국](lab1-matches.md)에서 사용한 공개 개발 국면 네 개를 그대로 사용했습니다. 15×15 표준룰, CPU 7·8, 각 엔진 2스레드, 해시 128 MiB, 강도 100, 상대 시간 탐색과 외부 DB 없이 통신 포함 착수당 최대 500ms(내부 350ms)입니다.

| 고정 수순 | Lab 1 흑 | Lab 1 백 |
|---|---|---|
| 7수 | 225수 무 | 92수 승 |
| 10수 | 117수 승 | 225수 무 |
| 11수 | 225수 무 | 225수 무 |
| 14수 | 57수 승 | 225수 무 |

정식 **배포판** 상대라는 뜻이지 정식 **20초 대국**이 아닙니다. 5무를 승리로 보지 않습니다. 네 쌍 중 세 쌍에서 1승 1무였지만, 컴파일러와 기준 코드 자체가 다른 만큼 이 차이를 Lab 1 패치가 만든 효과라고 볼 수 없습니다. 별도의 동일 기반 진단은 1승 1패 6무였습니다.

```sh
python3 -B tools/verify_release_match.py benchmarks/lab1-release-500-2t \
 --manifest-sha256 56d8a8c2aa1227705537d3b58069641458db10e78c29ab84814d08258de2967b \
 --summary-sha256 9287f4ea5bd089c5b4822619e6c9e1e24e81885f39d7711ca96b732718405bb5 \
 --openings-sha256 e729b5659fe46b80d14b44d262b449ab43e11d9b33235f522c08e9832c4e0a4d
```
