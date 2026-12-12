# YXCAROPROOF: 증명 가능한 연속 사 탐색

[Lab 1의 Caro 착수 검사기](caro-root.md) 위에 **따로 적용**하는
[실험 패치](../patches/caro-proof.patch)다. 기존 `YXCARO`는 그대로 사용하며,
새 명령 `YXCAROPROOF`는 같은 형식의 15×15 전체 수순을 받는다. 식별자는
`Gomoku-Lab 1 Caro-proof-v2`다.

## 무엇을 증명하는가

- Standard 탐색은 합법적인 최초 제안만 제공한다. 새 탐색은 그 점수·예상 수순·전이표를
  승리 근거로 사용하지 않는다. 별도 C++ 판에서 매 수마다 정확한 Caro 규칙을 적용한다.
  **정확히 다섯**이면서 양끝에 모두 상대 돌이 놓이지 않은 축이 하나라도 있으면 승리다.
  판 밖은 상대 돌이 아니다. 장목과 양끝이 막힌 오목 자체는 승리도 금수도 아니다.
- 먼저 v1의 즉승·3수 승리를 검사한다. 없으면 5·7·9수 한도로 순차 탐색한다.
  공격자는 상대가 막지 않으면 다음 수에 이길 수 있는 수만 둔다. 현재 즉승이 없다면
  새 위협의 오목에는 이번 돌과 다음 돌이 모두 들어가므로 내 돌 3개, 빈칸 2개인
  모든 5칸 구간에서 후보를 수집할 수 있다. 실제 위협은 돌을 두고 다시 판 전체에서 판정한다.
- 수비자는 어디든 한 수로 먼저 끝낼 수 있으면 그 공격을 반박한다. 그렇지 않으면
  각 즉승 줄별로 **빈칸을 막거나 반대편 끝까지 닫는 수**를 모아 교집합을 낸다.
  교집합 밖의 응수는 그 다음 착수에 패한다. 교집합 안의 수가 두 개라면 **두 분기
  모두** 다음 공격 증명이 있어야 한다. 하나라도 확인하지 못하면 그 공격으로는 교정하지 않는다.
- 깊이는 양쪽 착수를 합해 최대 9수다. 공격 노드 방문 또는 공격 후보 한 개 전개를
  1회로 세어 세 반복 합계 160회로 제한한다. 깊이 제한이나 작업량 제한에 닿으면
  증명되지 않은 결과는 버리고 v1 수를 사용한다. 작업량 제한은 밀리초 보장이 아니다.
  호스트는 Standard 탐색 이후의 증명 비용까지 실제 착수 시간에 포함해야 한다.

이는 **연속 사로 이기는 충분조건**이다. 조용한 준비 수, 모든 승리 전략, 장기 방어,
강제 무승부를 판정하는 완전한 Caro 엔진이 아니다. `open`은 패배·무승부·안전을 뜻하지
않으며 `limit`은 탐색 예산이 부족했다는 뜻이다. `proved`여도 실제로 오목이 놓이기 전에는
대국을 끝내지 않는다.

## 응답과 독립 검증

다음 형식의 한 줄과 실제 반영된 좌표 한 줄이 온다. 원래 `INFO`는 여전히 Standard 정보다.

```text
MESSAGE CARO proof-v2 standard <원제안 x,y> <사유> <즉승 0|1> <작업량> <수순 상한> <상태> <증명 JSON>
x,y
```

사유는 v1의 사유에 `forced-vcf`가 추가된다. 최종 선택으로 즉시 승리할 때만
즉승 표시가 1이다. 상태가 `proved`이면 JSON은
`[공격점,[[응수1,하위증명1],[응수2,하위증명2]]]` 형식이며 점 번호는
0부터 시작하는 `x + 15*y`다. 다음 수에 바로 이길 수 있는 응수는 생략한다.
즉승하거나 모든 응수에 직접 다음 수로 이기면 빈 배열을 쓴다. 증명하지 못하면
수순 상한 0과 JSON `null`을 보낸다.

[독립 검증기](../tools/verify_caro_proof.py)는 C++ 코드나 v1 판정기를 불러오지 않는다.
빈 경계열을 둔 비트판으로 네 방향을 병렬 계산한다. 매 공격 후 **합법적인 상대 응수
전부**를 하나씩 실제 반영하고, 그때마다 판 전체에서 즉승하는 칸을 다시 구한다.
증명서에서 빠진 응수 중 하나라도 즉승이 남지 않으면 거부한다. 순서가 불법이거나
상대가 먼저 이기거나 종국 뒤에 착수를 덧붙여도 거부한다.

예를 들어 [새 합성 국면](../openings/caro-proof.json) 중 `two-replies-five`의
검증용 증명은 `[111,[[113,[126,[]]],[114,[126,[]]]]]`다. 흑 (6,7)에 백이
(8,7)을 막거나 바깥 (9,7)을 닫아도 흑 (6,8)로 수직 양쪽이 열린 사를 만든다.
반대로 `outer-cap-refutes`에서는 같은 (9,7)이 백의 양쪽 열린 사까지 만들어
이 증명이 성립하지 않는다. `countercheck-five`에서는 (9,7)에 흑이 (6,8)이
아니라 (6,4)를 둬야 역공을 막으며 이길 수 있다.

## 재현

[재현 환경](reproduce.md)과 동일하다. Lab 1의 독립 작업 사본 두 개에 v1 패치를
적용하고 한쪽에만 v2를 더한다. 아래 예시의 ISA는 실제 CPU에 맞춰 양쪽 동일하게 바꾼다.

```sh
git worktree add --detach ../caro-v1 4822c4812faaa5c6cfda48d677b050ef4db592d5
git worktree add --detach ../caro-v2 4822c4812faaa5c6cfda48d677b050ef4db592d5
git -C ../caro-v1 apply "$PWD/patches/caro-root.patch"
git -C ../caro-v2 apply "$PWD/patches/caro-root.patch"
git -C ../caro-v2 apply "$PWD/patches/caro-proof.patch"
python3 -B tools/build_rapfi.py --source ../caro-v1 --output build/caro-v1 --isa avx512vnni
python3 -B tools/build_rapfi.py --source ../caro-v2 --output build/caro-v2 --isa avx512vnni
python3 -B -m unittest discover -s tests -p 'test_caro_proof.py' -v
python3 -B tools/check_caro_proof.py --source ../caro-v2
ASAN_OPTIONS=detect_leaks=0 python3 -B tools/check_caro_proof.py --source ../caro-v2 --sanitize
python3 -B tools/check_caro_proof_native.py --baseline build/caro-v1/pbrain-rapfi \
  --candidate build/caro-v2/pbrain-rapfi --runtime runtime > proof-live.json
python3 -B tools/check_caro_proof_native.py --replay proof-live.json
```

[단위 시험](../tests/test_caro_proof.py)은 모든 착수와 모든 응수를 훑는 별도 탐색으로
합성 국면에서 더 짧은 연속 사가 있는지도 검사한다. [커널 대조](../tools/check_caro_proof.py)는
대칭·색 교환, 제한 중단, 거의 찬 판, 무작위 합법 수순과 잘못된 입력을 포함한다.
[실제 프로토콜 대조](../tools/check_caro_proof_native.py)는 선택한 방어를 다음 수순에
반영해 엔진이 실제 오목까지 따라가는지 확인한다. 합성 국면은 전술 검사용이고 실제
대국 전적이나 승률 검증에 포함하지 않는다.

## 2026-12-12 실행 기록

Linux, GCC 14.2.0, AVX-512 VNNI로 빌드했다. Lab 1의 영향을 받지 않는 오브젝트를
재사용하고 명령 처리부와 버전 표시부만 다시 컴파일해 링크했다. CPU 4에서 실엔진을
한 번에 하나씩 실행했다. 양쪽 한 스레드, 강도 100, Standard 제안 최대 깊이 6이다.
CPU 5에서 단위 시험과 C++ 단독 검사를 진행했다.

- **최초 검사는 실패했다.** 7수·9수용으로 만든 두 국면에 모두 (8,7) 다음 (7,6)의
  **더 빠른 5수 승리**가 있었다. 별도 전수 탐색과 실제 엔진이 처음 7수 기대값을
  거부했다. 원본에서 두 국면 모두
  `[113,[[111,[97,[]]],[114,[97,[]]]]]`로 5수에 이긴다. 이를 별도 회귀 시험으로
  남겼다. 기존 국면을 복구하려면 각각 마지막 백돌을 (2,12), (0,10)으로 되돌리면 된다.
  수정판은 두 국면 모두 그 백돌만 (7,6)에 뒀다. **엔진이나 증명 검증기를 고치거나
  판정 조건을 완화한 것이 아니다.** 같은 실행 파일을 다시 사용했다.
- 수정 후 단위 시험 7개 통과. 모든 공격점과 수비점을 훑는 별도 탐색에서 새 5·7·9수
  예시의 더 짧은 **연속 사**는 없었다. 연속 사 이외의 승리 방식까지 배제한 것은 아니다.
- [C++ 단독 검사](../analysis/caro-proof-kernel.json) 305건:
  대칭·색 교환 144, 깊이 제한 7, 작업량 제한 20, v1 국면 13, 무작위 합법 수순 96,
  마지막 한 칸 1, 잘못된 입력 24건이다. 128건의 증명에서 상대 응수 94,410개를
  재판정했다. 작업량 제한에 닿은 22건은 증명 없이 v1 수를 유지했다.
  [ASan·UBSan 검사](../analysis/caro-proof-sanitized.json)의 입력·출력 해시도 일치했다.
  ASan·UBSan은 전체 엔진이 아니라 해당 C++ 검사기에만 적용했다.
- [실제 실행 파일 대조](../analysis/caro-proof-live.json) 22국면에서 v1과 같은 제안과
  탐색 기록을 확인했다. 즉승 4개, 3수 2개, **5수 2개·7수 1개·9수 1개**를 증명했다.
  루트 증명서의 합법 응수 6,206개 중 6,182개는 다음에 바로 이겼고, 나머지 24개는
  하위 분기로 검사했다. 미증명 12개를 패배나 무승부로 간주하지 않는다.
- v1보다 첫 수가 바뀐 국면은 세 개다. `two-replies-five`는 (10,1)에서 (6,7)로,
  `two-bridges-seven`은 (6,8)에서 (6,7)로, `three-bridges-nine`은 (8,8)에서
  (6,7)로 바뀌었다. `countercheck-five`의 첫 수는 그대로였고 백이 (9,7)에 두자
  흑은 (6,4)로 역공을 막았다. 네 국면 모두 선택한 한 방어 수순을 반복 입력해
  즉승 착수까지 확인했다. 잘못된 입력·설정 21종 거부, 오류 뒤 판 보존, 기본 명령과
  기존 `YXCARO` 동작도 확인했다. **정식 대국은 0판**이다.

저장된 실엔진 기록은 `python3 -B tools/check_caro_proof_native.py --replay analysis/caro-proof-live.json`으로 대조한다.

### 식별자

- 최초 국면 파일 SHA-256: `09a69d558b5459b3626c1a8090357af5119182ec25779018222840cdfc14ad25`
- 최초 단위 시험 실패 로그 SHA-256: `c77578b57a65099d52324b77038b5788fb52fdcd5b20cd603cbd671dd53b630f`
- 최초 프로토콜 실패 로그 SHA-256: `bb6d5f814ec2e5e8e6df9c40220d1624b634c45892857aa1bad3835eb11705ca`
- 수정 국면 파일 SHA-256: `9ef2ebc5e40f31dca1ba7d5756c6c361475ee8f341a3732697c3091d5c3a9f75`
- 추가 패치 SHA-256: `e885458c745f59657cee259d60605c9739a8e813a0f737baad77e3f141c2faa5`
- v2 적용 후 `Rapfi/` Git 트리: `9abf6f470ec6805fc8d42f7bd02deb2c5a863576`
- v2 실행 파일 SHA-256: `058d982f57a73e88777fd8ccbb7bde1c26f1731db22804287a37219bf9b3e3c1`
