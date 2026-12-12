# RC1 독립 국소 검사

실행 대상은 Lab 1 기본 소스가 아니라 제안한 RC1 소스 트리
`a48e99d8de28587bf5c6bc3659156d6e34fa8aeb`의
`Rapfi/search/ab` 헤더들입니다. 이 검사는 렌주 금수 복구와 별개이며
실제 엔진이나 대국을 실행하지 않았습니다.

- [검사 소스](../../tests/verify_rc1_witness.cpp)는 바뀐 돌 부근의
  두 빈점을 실제로 채우고 연속된 길이를 셉니다. 중심·모서리, 양쪽 색과
  네 방향에 걸쳐 478,232개 선 상태를 조사했고, 마스크에 반드시 있어야
  하는 78,048개 쌍에서 누락을 찾지 못했습니다.
- 뒤늦은 강제 방어에서 양쪽 승리점이 열리는 경우와 한쪽 또는 양쪽이
  장목인 경우를 나눠 검사했습니다. 종반의 조기 무승부에서는 남은 두
  칸 중 서로 다른 한 칸씩만 우선하도록 요청해 그 칸을 선택하는지
  표준룰과 자유룰에서 확인했습니다.
- [실행 기록](test.log)과 [헤더 해시](headers.sha256)를 보존했습니다.
  독립적인 국소 속성 검사이지, 전체 증명 탐색의 무오류나 승률을
  보장하는 검사는 아닙니다.

원본 헤더가 있는 `RC`와 사용 가능한 논리 CPU 하나를 지정하고 이 저장소
최상위에서 실행합니다. 헤더 해시를 먼저 확인합니다.

```sh
D="$PWD/analysis/rc1-witness"
(cd "$RC/Rapfi/search/ab" && sha256sum -c "$D/headers.sha256")
taskset -c "$CPU" g++-14 -std=gnu++17 -O2 -I "$RC/Rapfi/search/ab" \
  tests/verify_rc1_witness.cpp -o check-rc1
taskset -c "$CPU" ./check-rc1
```
