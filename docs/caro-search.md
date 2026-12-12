# YXCAROSEARCH: 독립 Caro 탐색 실험

Lab 1에 [착수 검사](caro-root.md)와 [연속 사 증명](caro-proof.md)을 적용한 뒤
[추가하는 선택 패치](../patches/caro-search.patch)다. 기존 `YXCARO`와 `YXCAROPROOF`의
명령 형식을 바꾸지 않는다. 표시 버전은 `Gomoku-Lab 1 Caro-search-v3`다.

## 왜 별도 명령인가

원본 개발판의 [규칙 목록](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/core/types.h#L258-L264)은
Freestyle·Standard·Renju다. **비교할 원본 네이티브 Caro 모드는 없다.** 앞선 패치는
Standard 착수 제안이 필요했다. 새 명령은 최초 후보부터 평가·응수·종국까지 C++의
독립 Caro 판으로 처리한다. Rapfi의 Standard 후보, 신경망, 오프닝 북, 검색 점수나
전이표를 조회하거나 갱신하는 검색을 호출하지 않는다. `INFO rule 1` 설정은 전체
수순과 실제 착수를 원래 프로토콜 판에 보관하기 위한 조건이다. 일반 `BOARD`나
`TURN`을 부르면 원래의 Standard 동작으로 돌아간다.

## 선택과 중단

1. 15×15, 흑부터 번갈아 둔다. 정확한 오목이어야 하며 양끝이 모두 상대 돌이면
   승리가 아니다. 경계는 상대 돌이 아니며 장목은 합법이나 승리가 아니다.
   다른 축의 유효한 오목은 승리다. 모든 즉승은 판 전체에서 찾는다. 상대 위협에
   대응할 수 있으면 빈칸 방어와 외곽 막기를 포함한 모든 줄의 공통 응수만 허용한다.
2. 독립적으로 정렬한 첫 후보에 v2의 최대 9수 연속 사 증명을 먼저 적용한다.
   증명된 수는 바꾸지 않는다. 상대의 즉승을 막지 못하는 경우에도 현재 판을
   임의로 종국 처리하지 않는다.
3. 양끝이 막히지 않았고 장목으로 이어지지 않는 5칸 구간에 돌이 한 색으로만
   1~4개 있으면 개수에 따라 점수를 준다. 공격과 방어, 두 번째 끝을 막는 수,
   중심까지 거리로 정렬해 상위 12개를 추린다. 각 후보를 실제로 놓고 **상대의
   5수 이내 연속 사 증명**을 검사한다. 상대 승리가 증명된 후보는 다른 후보가
   남을 때만 제외한다. 증명이 없다고 안전이 보장되지는 않는다.
4. 남은 후보를 선택적 알파베타로 2수, 3수까지 읽는다. 내부 폭은 최대 6이다.
   내부에서도 평가 전에 판 전체의 즉승·상대 위협·반대편 막기를 검사한다.
   빈칸이 6개 이하면 폭 제한 안에 모든 합법 수가 들어가므로 깊이를 끝까지 늘린다.
   즉승할 수 없을 때 상대의 다음 승리를 방치하는 수는 어차피 패배이고, 증명된
   패배 후보를 제외해도 최선의 승·무·패는 변하지 않는다. 이 완전 탐색이 끝난 때만
   `wdl`을 1·0·-1로 표시한다. 그 외에는 `null`이다.
5. 알파베타는 최대 2,048노드다. 그와 별개로 최초 v2 증명은 최대 160회,
   상대 증명은 후보당 최대 24회 전개한다. 100ms의 내부 시간 예산을 후보 전환과
   알파베타 각 노드에서 검사한다. 개별 증명 호출 중에는 중단하지 못하므로
   100ms가 절대 응답 상한은 아니다. 중단되면 완료한 직전 반복만 사용하며, 완료한
   반복이 없으면 이미 선별된 후보를 쓴다. 시간 측정은 호스트도 별도로 해야 한다.

이 명령은 단일 스레드 동기식 진단이다. `STOP`은 응답이 끝나야 처리된다. DB,
제외점, 좌표 변환, 별도 경기 총시간, 상대 시간 탐색, 노드 지정, 100 미만 강도, 승패 지정
무승부 처리, 3 미만의 최대 깊이는 거부한다. 턴 제한은 해제하거나 200ms 이상이어야
한다. 일반 엔진의 최대 깊이는 위 독립 탐색 깊이나 증명 한도를 늘리지 않는다.

## 호출과 기록

```text
START 15
INFO rule 1
INFO pondering 0
INFO usedatabase 0
INFO timeout_match 0
INFO timeout_turn 500
INFO strength 100
YXCAROSEARCH
7,7,1
6,6,2
DONE
```

매번 전체 **시간순** 기록을 보낸다. 좌표는 0부터, 1은 현재 둘 쪽, 2는 상대다.
응답은 `MESSAGE CARO search-v3 {JSON}`과 실제 `x,y` 한 줄이다. JSON의 점 번호는
`x+15*y`다. `seed`는 독립 정렬 첫 수, `guard`는 v2 우선 수, `point`는 선택한 수다.
`proof`는 우리 쪽 증명이고, `screen`의 항목은 [후보점, 전개 수, 상태, 상대 증명]이다.
`mode`는 우선 수 유지(guard), 선별 중단(partial), 선별만 완료(screen), 선택적 검색
완료(selective), 완전 종반 판정(exact)이다. `stop`은 ok·clock·nodes 중 하나다.
게임을 끝내는 조건은 실제 착수에 의한 승리 또는 만판이다.

## 검증 구성

[합성 종반](../openings/caro-search.json)은 (8,4)의 간격과 (9,4)의 외곽을 모두
막을 수 있는 **서로 다른** 두 판이다. 한 판은 전자, 다른 판은 후자만 무승부인지를
[독립 검사기](../tools/verify_caro_search.py)가 가지치기 없이 남은 모든 수순으로 확인한다.
흑이 둘 차례인 판은 색을 뒤집은 뒤 멀리 한 돌을 더해 차례를 맞춘다. 별도로 빈칸 1~5개인 고정 난수 종반 20개도 검사한다. 회전·반사 여덟
방향도 별개 검사다. 초반 두 예시는 양쪽이 막힌 가짜 승리를 두면 상대의 3·5수 공격이
성립하는지 검사한다. 이때 방어 성공은 **5수 이내 연속 사**를 피했다는 의미뿐이다.
조용한 두 판은 선택적 검색이 고른 수를 같은 폭의 전체 미니맥스와 비교한다.

[프로토콜 검사](../tools/check_caro_search_native.py)는 실제 입력·응답, 기존 명령,
오류 복구, Standard 탐색 직후 재현성, 전이표 사용률 표시 전후를 대조한다.
사용률 표시는 반올림된 보조 지표이며 자체로 전이표 접근 부재를 증명하지는 않는다.
실험용 합성 국면은 승률 검증이나 정식 대국에 포함하지 않는다.

## 재현

[빌드 안내](reproduce.md)에 따라 런타임을 준비하고 CPU에 맞는 동일 ISA를 쓴다.

```sh
for dir in ../caro-v2 ../caro-v3; do
  git worktree add --detach "$dir" 4822c4812faaa5c6cfda48d677b050ef4db592d5
  git -C "$dir" apply "$PWD/patches/caro-root.patch"
  git -C "$dir" apply "$PWD/patches/caro-proof.patch"
done
git -C ../caro-v3 apply "$PWD/patches/caro-search.patch"
python3 -B tools/build_rapfi.py --source ../caro-v2 --output build/caro-v2 --isa avx512vnni
python3 -B tools/build_rapfi.py --source ../caro-v3 --output build/caro-v3 --isa avx512vnni
python3 -B -m unittest discover -s tests -p 'test_caro_search.py' -v
python3 -B tools/check_caro_search.py --source ../caro-v3
ASAN_OPTIONS=detect_leaks=0 python3 -B tools/check_caro_search.py --source ../caro-v3 --sanitize
python3 -B tools/check_caro_search_native.py --baseline build/caro-v2/pbrain-rapfi \
  --candidate build/caro-v3/pbrain-rapfi --runtime runtime > search-live.json
python3 -B tools/check_caro_search_native.py --replay search-live.json
```
