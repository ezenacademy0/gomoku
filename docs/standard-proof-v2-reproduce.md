# Cert-2 재현 절차

아래는 기본 Lab 1 소스 트리 `4fa323e8b9d04193f994b6a90325d7d33fee9462`를
별도 디렉터리에 복사하는 방법입니다. 현재 체크아웃의 `Rapfi/`를 수정하지
않습니다. [기존 Cert-1 패치](../patches/standard-proof.patch)와
[Cert-2 전체 패치](../patches/standard-proof-v2.patch)는 각각 Lab 1에 적용합니다.
[차이 패치](../patches/standard-proof-v2-from-cert1.patch)는 Cert-1에서
Cert-2로 넘어갈 때 쓰는 **대안**으로, 전체 패치와 중복 적용하지 않습니다.

측정은 GCC 14.2와 AVX-512 VNNI를 쓰는 환경에서 변경된 두 번역 단위만 다시
컴파일하고 Lab 1의 나머지 오브젝트를 원래 순서로 연결했습니다.
아래 방법은 별도 전체 빌드이므로 빌드 경로나 설정에 따라 해시와 시간은
달라질 수 있습니다. 모든 엔진은 같은 [가중치와 설정](reproduce.md)을
사용합니다. 메시지 모드는 `normal`, 좌표 변환은 없음입니다. 측정 중에는
한 코어에 고정하고 다른 작업과 겹치지 않게 하세요.

## 자료와 두 엔진

```sh
set -eu
TMP=$(mktemp -d)
DATA=analysis/standard-proof-v2
CONFIG=/absolute/path/to/runtime/config.toml
python3 -B tests/standard_proof_synthetic.py --verify "$DATA/cases.json"
for s in c1 c2; do mkdir "$TMP/$s"; cp -R Rapfi "$TMP/$s/Rapfi"; done
git -C "$TMP/c1" apply "$PWD/patches/standard-proof.patch"
git -C "$TMP/c2" apply "$PWD/patches/standard-proof-v2.patch"
c++ -std=c++17 -O2 -I"$TMP/c2/Rapfi/search/ab" tests/verify_standard_pressure.cpp -o "$TMP/pressure"
"$TMP/pressure"
for s in c1 c2; do
  python3 -B tools/build_rapfi.py --source "$TMP/$s" --output "$TMP/bin-$s" --isa avx512vnni
done
cat > "$TMP/audit-cxx" <<'SH'
#!/bin/sh
exec g++-14 -DRAPFI_STANDARD_PRESSURE_AUDIT "$@"
SH
chmod +x "$TMP/audit-cxx"
python3 -B tools/build_rapfi.py --source "$TMP/c2" --output "$TMP/bin-shadow" \
  --isa avx512vnni --cxx "$TMP/audit-cxx"
python3 -B tests/verify_standard_cert2.py --cert1 "$TMP/bin-c1/pbrain-rapfi" \
  --cert2 "$TMP/bin-c2/pbrain-rapfi" --audit "$TMP/bin-shadow/pbrain-rapfi" \
  --config "$CONFIG" --synthetic "$DATA/cases.json" > "$TMP/root.json"
python3 -B tools/verify_renju_endpoint.py --candidate "$TMP/bin-c2/pbrain-rapfi" --config "$CONFIG"
```

이 검사는 합성 자료를 같은 시드로 다시 만든 뒤 일치 여부부터 확인합니다.
누락 감시 빌드는 최적화로 건너뛴 검사를 재수행하고 모순을 발견하면 종료합니다.
정상 엔진과 속도를 직접 비교할 빌드가 아닙니다.

## 사후 대체 수 증명

기록된 대체 수를 독립적으로 다시 검사하는 절차입니다. 아래 결과의 각 행은
국면 번호, 엔진 상한, 독립 검사기 상한, 상대 첫 수비 수, 전체 공격 차례
호출 수, 저장한 수비 국면 수입니다. 독립 상한 0은 미확인입니다. 재현에
쓴 원본 로그를 고정해 시간 차이로 검사할 수가 바뀌지 않도록 했습니다.

```sh
python3 -B tests/standard_alternate_inputs.py "$DATA" > "$TMP/alternate-input.txt"
cmp "$DATA/alternate-input.txt" "$TMP/alternate-input.txt"
c++ -O3 -std=c++17 tests/verify_standard_alternates.cpp -o "$TMP/check-alternates"
"$TMP/check-alternates" < "$TMP/alternate-input.txt" > "$TMP/alternate-check.txt"
cmp "$DATA/alternate-check.txt" "$TMP/alternate-check.txt"
```

## 별도 수비 질의 검사

**검사용 실행 파일만 생성합니다.** 훅은 한 번의 반복을 끝낸 자리에서
질의 후 탐색을 멈추므로 대국에 사용하지 않습니다. 시간 검사 훅은
`STANDARD_QUERY_TEST` 환경 변수로 테스트 드라이버가 준 후보만 확인합니다.
엔진 패치에는 이 경로나 진단용 좌표가 없습니다.

```sh
instrument() {
  source_name=$1
  output_name=$2
  hook=$3
  cp -R "$TMP/$source_name" "$TMP/$output_name"
  python3 -B - "$TMP/$output_name/Rapfi/search/ab/search.cpp" "$hook" <<'PY'
from pathlib import Path
import sys
source, hook = map(Path, sys.argv[1:])
s = source.read_text()
mark = '            sd.completedDepth = sd.rootDepth;'
assert s.count(mark) == 1
source.write_text('#include <cstdlib>\n' + s.replace(mark, mark + '\n' + hook.read_text()))
PY
  python3 -B tools/build_rapfi.py --source "$TMP/$output_name" \
    --output "$TMP/bin-$output_name" --isa avx512vnni
}
instrument c1 q1 tests/standard_query_clock.inc
instrument c2 q2 tests/standard_query_clock.inc
python3 -B tests/verify_standard_query_clock.py --cert1 "$TMP/bin-q1/pbrain-rapfi" \
  --cert2 "$TMP/bin-q2/pbrain-rapfi" --config "$CONFIG"
instrument c2 qall tests/standard_query_audit.inc
python3 -B tests/verify_standard_query.py --engine "$TMP/bin-qall/pbrain-rapfi" --config "$CONFIG"
```
