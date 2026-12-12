# YXCARO: 착수 직전 검사하는 Caro 실험판

**Lab 1에 따로 적용하는 패치**다. `ABOUT`의 버전 끝은
`Gomoku-Lab 1 Caro-root-v1`이다. [패치](../patches/caro-root.patch)는 기존
일반 착수 명령에는 검사기를 켜지 않는다. [외부 어댑터](caro-adapter.md)와 같은 변형을
대상으로 하지만 실행할 때 Python이나 외부 심판 코드를 불러오지 않는다.

## 어디까지 처리하는가

- 15×15, 흑이 먼저 두고 패스·교환·금수 없음. 정확히 5개가 이어져야 하며 양쪽
  바로 옆이 모두 상대 돌인 줄은 승리가 아니다. 경계는 상대 돌이 아니다. 6개 이상은
  합법이지만 승리가 아니다. 한 축이 장목이어도 다른 축의 유효한 오목은 승리다.
- `INFO rule 1`로 띄운 **Standard 탐색은 착수 제안자**다. 기존 Standard의
  [판형 분류](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/game/pattern.cpp#L259-L268)와
  [즉승 처리](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/search/searchengine.cpp#L399-L417)는
  양끝이 막힌 정확한 오목을 승리로 볼 수 있다. 이 실험은 엔진 내부의 모든 탐색 노드,
  예상 수순, 평가값, 전이표나 학습 가중치를 Caro에 맞춰 바꾸지 않는다.
- 새 명령은 탐색을 한 번만 실행한다. 결과를 내보내기 직전 C++ 코드가 직선 양방향을
  직접 세어 **실제 즉승 → 상대의 모든 즉승을 막으면서 3수 이내 강제 승리 → 즉시
  필요한 방어 → 원래 제안** 순으로 고른다. 한쪽 끝이 이미 막혔다면 반대쪽 끝을
  막는 것도 방어다. 위협 하나마다 허용되는 응수를 구해 교집합을 취한다.
- 내 즉승이 없었다면 첫 수 다음에 생기는 즉승 줄은 그 돌을 포함한다. 따라서 첫 수를
  기준으로 네 축 양쪽 네 칸씩만 본다. 상대가 다음 수에 이기지 못하고 모든 즉승을
  함께 지우는 응수가 없을 때만 3수 필승이다. 수비 불가와 3수 필승은 아직 종국이 아니다.
- 원래 제안이 검사를 통과한 선택지라면 유지한다. 대체할 때는 중심까지의 거리 제곱,
  y, x 순서다. 양끝이 막힌 오목이나 장목은 합법이므로 더 급한 수가 없을 때 그대로
  둘 수 있다. 따라서 거짓 승리 선언을 막는 것과 거짓 위협에 반응하는 모든 약점을
  고치는 것은 다르다.

## 호출

`YXCARO` 한 번에 과거 **전체 수순**을 보낸다. `YXBOARD` 뒤에 인수 없이 부르는
명령이 아니다. 줄마다 0부터 시작하는 x,y와 1(지금 둘 사람) 또는 2(상대방)를
쓴다. 빈 판은 바로 `DONE`이다. 위아래 좌표 변환 없음, 알파베타, 외부 DB·루트
제외점·상대 시간 탐색·매 착수 설정 재로딩 없음이 전제다. 잘못된 좌표, 반복 착수,
상대색 불일치, 패스, 벽, 이미 승리한 수순 및 가득 찬 판은 거절한다.

```text
START 15
INFO rule 1
INFO thread_num 1
INFO pondering 0
INFO usedatabase 0
INFO strength 100
INFO timeout_turn 500
YXCARO
7,7,1
8,7,2
DONE
```

응답 `MESSAGE CARO root-v1 standard x,y <reason> <0|1>`에서 좌표는 **Standard
제안**이다. 사유는 `win-now`, `forced-win-in-three`, `parry`, `proposal`,
`no-parry` 중 하나다. 마지막 숫자가 1이면 최종 선택으로 지금 이긴다. 뒤따르는
단독 `x,y`가 **실제 반영한 착수**다. 진단용 `INFO` 예상 수순이나 점수는 Standard
제안에 해당한다. 다음에도 Caro를 적용하려면 갱신한 전 수순으로 다시 `YXCARO`를
호출한다. `TURN`, `BOARD` 등은 자동으로 Caro 명령이 되지 않는다. 호스트도
실제 착수의 승패를 별도 검증해야 한다.

## 재현

[동일 빌드 환경](reproduce.md)으로 타일·Pro 등 Lab 1 변경이 들어 있는
[Lab 1](https://github.com/ezenacademy0/gomoku/commit/4822c4812faaa5c6cfda48d677b050ef4db592d5)을
복제한다. Lab 2 예고판 등 다른 버전 변경 패치와 중복 적용하지 않는다.

```sh
git worktree add --detach ../lab1 4822c4812faaa5c6cfda48d677b050ef4db592d5
git worktree add --detach ../caro-root 4822c4812faaa5c6cfda48d677b050ef4db592d5
git -C ../caro-root apply --check "$PWD/patches/caro-root.patch"
git -C ../caro-root apply "$PWD/patches/caro-root.patch"
python3 -B tools/build_rapfi.py --source ../lab1 --output build/lab1 --isa avx512vnni
python3 -B tools/build_rapfi.py --source ../caro-root --output build/caro --isa avx512vnni
python3 -B tools/check_caro_guard.py --source ../caro-root
ASAN_OPTIONS=detect_leaks=0 python3 -B tools/check_caro_guard.py --source ../caro-root --sanitize
python3 -B tools/check_caro_native.py --baseline build/lab1/pbrain-rapfi \
  --candidate build/caro/pbrain-rapfi --runtime runtime > root-check.json
python3 -B tools/check_caro_native.py --replay root-check.json
```

AVX-512 VNNI가 없으면 두 빌드 모두 지원하는 동일 옵션으로 변경한다.
[커널 검사](../tools/check_caro_guard.py)는 헤더를 따로 빌드해
[Python 판정기](../tools/caro_adapter.py)와 비교한다. [프로토콜 검사](../tools/check_caro_native.py)는
실제 실행 파일의 응답, 이미 양끝이 막힌 오목 이후 탐색, 잘못된 입력 뒤 복구와 기존 명령의
전후 수순을 비교한다. [경합 국면](../openings/caro-root-race.json)은 막힌 오목을
승리로 잘못 읽게 유도한 인위적인 예이며 대국 성능 표본이 아니다.

## 2026-12-12 확인 결과

Linux/GCC 14.2.0, AVX-512 VNNI, CPU 4, 한 스레드, 강도 100, 최대 깊이 6에서
[실행 기록](../analysis/caro-native.json)을 얻었다. Lab 1의 변경되지 않은 오브젝트를
재사용하고 `command/gomocup.cpp` 및 `core/version.cpp`만 다시 컴파일해 링크했다.

- **13개 국면에서 원 제안과 탐색 기록이 Lab 1과 같았고 4개 착수를 교정했다.**
  예를 들어 두 위협을 한 번에 막는 (8,7)을 (8,4) 대신 뒀다. 양끝이 막힌 오목을
  만들던 (6,3)은 실제 3수 필승인 (7,10)으로 교정했다. 반면 긴급한 대안이 없는
  `capped-gap`에서는 (6,7)을 그대로 두되 승리로 표시하지 않았다.
- 양끝이 막힌 오목이 **이미 입력 판에 있는 경우**에도 깊이 2~6을 거쳐 (12,3)을
  돌려줬다. 잘못된 입력·설정 21종은 거부했다. 오류 뒤에도 (8,7)은 점유된 칸이고
  (8,4)는 착수 가능한 칸이었다. 초기화 후 정상 입력에 대한 재응답도 같았다.
- 일반 Standard·Pro·Long Pro·Freestyle·Renju·Standard 복귀의 6개 요청에서,
  Lab 1과 실험판의 검사 전후 착수 및 비교 대상 탐색 기록이 일치했다.
  시간·초당 노드 수는 비교하지 않았다.
- [C++ 단독 검사](../analysis/caro-guard.json)는 13개 국면의 빈칸 전체를 제안한
  2,796건, 대칭·색 교환 208건, 무작위 288건, 마지막 한 칸 1건, 잘못된 요청
  19건으로 **3,312건 모두** Python 기대값과 일치했다.
  [ASan·UBSan 재검사](../analysis/caro-guard-sanitized.json)에서도 같은 출력이다.
  진단 범위는 검사기이며 전체 엔진의 메모리 안전성 증명은 아니다.
- 패치 SHA-256: `4f1bff234e051169105df26d2595cbb06754f4f8e47e5d5911b37429e1084a3e`
- 적용 후 `Rapfi/` Git 트리: `97153419bc16f978203d0c53724576d3c6563939`
- 실험판 SHA-256: `c57cb2f87e728a002643090a32be873217b0a939bc5f328c9660161bade467d6`

저장된 기록은 `python3 -B tools/check_caro_native.py --replay analysis/caro-native.json`으로
다시 대조할 수 있다. 이 검사는 **정식 대국 0판**이다. 외부 정책 두 판은 별도 실험이다.
