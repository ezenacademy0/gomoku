# FastThreat-1 재현 절차

Lab 1의 `Rapfi/` 트리 `4fa323e8b9d04193f994b6a90325d7d33fee9462`에 각각 별도
복사본을 만듭니다. [사전 등록](https://github.com/ezenacademy0/gomoku/commit/7b0712a1)과
[파일 식별 정보](../analysis/fast-threat/manifest.json)를 참고하세요.
기존 실행은 GCC 14.2, AVX-512 VNNI에서 Lab 1의 변경 없는 오브젝트를
재사용하여 수정된 두 번역 단위만 원래 컴파일 옵션으로 다시 만들었습니다.
아래는 전체 빌드이므로 바이너리 해시나 시간은 환경에 따라 달라질 수 있습니다.

## 1. 엔진을 실행하기 전 자료와 검사기

[새 자료](../analysis/fast-threat/stream.json)의 SHA-256:
`c5190e8cc810311a83558161011f06c858030d780d8f883f7bb3f33ecbf19186`.
고정 시드로 48개를 만들고 모든 첫 수비 9,128개를 먼저 확인했습니다.
이전 합성 자료와 돌 개수가 다르며 회전·반사·색 반전 중복을 뺐습니다.

```sh
set -eu
DATA=analysis/fast-threat
TMP=$(mktemp -d)
python3 -B tests/fast_threat_stream.py --verify "$DATA/stream.json"
python3 -B tests/fast_threat_stream.py --verify "$DATA/stream.json" --emit > "$TMP/inputs.txt"
cmp "$DATA/inputs.txt" "$TMP/inputs.txt"
for variant in lab cert2 fast; do
  mkdir "$TMP/$variant"
  cp -R Rapfi "$TMP/$variant/Rapfi"
done
git -C "$TMP/cert2" apply "$PWD/patches/standard-proof-v2.patch"
git -C "$TMP/fast" apply "$PWD/patches/fast-threat.patch"
g++-14 -O2 -std=c++17 -I"$TMP/fast/Rapfi/search/ab" tests/verify_fast_threat.cpp -o "$TMP/check"
"$TMP/check" < "$TMP/inputs.txt" > "$TMP/cases.jsonl"
cmp "$DATA/cases.jsonl" "$TMP/cases.jsonl"
"$TMP/check" --ordinary > "$TMP/ordinary.jsonl"
```

[독립 검사 기록](../analysis/fast-threat/cases-report.txt)은 기하 비교
944,784개와 거절 조건 44개, 별도 후보 검사에서 재생한 첫 수비 15,742개를
구분합니다. 마지막 수는 실제 엔진 실행에서 재구성한 8,070개와 중복될 수
있으므로 두 수를 합산하지 않습니다. 실행시간을 측정할 때는 한 코어에 고정하고
다른 빌드와 겹치지 않게 하세요. 예: `taskset -c 1 "$TMP/check" --ordinary`.

## 2. 후보와 비교 엔진

`FastThreat-1S`는 표준룰만, `FastThreat-1SF`는 두 규칙 모두 활성화합니다.
`FastThreat-1 disabled`는 전용 탐색을 끕니다. 무제한 분석, 노드 제한,
약화·다중 PV·데이터베이스·제한 개국·금지점 등은 건너뜁니다. 설정은
[가중치 준비 방법](reproduce.md)에 따라 일반 메시지 모드와 좌표 변환 없음으로
맞춥니다. AVX-512 VNNI를 지원하지 않는 환경에서는 공통으로 지원하는 ISA를
선택하세요.

```sh
CONFIG=/absolute/path/to/runtime/config.toml
for variant in lab cert2 fast; do
  python3 -B tools/build_rapfi.py --source "$TMP/$variant" --output "$TMP/bin-$variant" --isa avx512vnni
done
cat > "$TMP/sf-cxx" <<'SH'
#!/bin/sh
exec g++-14 -DRAPFI_FAST_THREAT_FREESTYLE "$@"
SH
cat > "$TMP/off-cxx" <<'SH'
#!/bin/sh
exec g++-14 -DRAPFI_DISABLE_FAST_THREAT "$@"
SH
for variant in sf off; do
  chmod +x "$TMP/$variant-cxx"
  python3 -B tools/build_rapfi.py --source "$TMP/fast" --output "$TMP/bin-$variant" \
    --isa avx512vnni --cxx "$TMP/$variant-cxx"
done
python3 -B tests/verify_fast_threat_protocol.py --fast "$TMP/bin-sf/pbrain-rapfi" \
  --standard "$TMP/bin-fast/pbrain-rapfi" --off "$TMP/bin-off/pbrain-rapfi" \
  --cert2 "$TMP/bin-cert2/pbrain-rapfi" --lab "$TMP/bin-lab/pbrain-rapfi" \
  --config "$CONFIG" --checker "$TMP/check" --manifest "$DATA/stream.json" > "$TMP/entry.json"
```

드라이버는 양성 판정마다 실제로 고른 착수로 다시 구성한 증명을 검사기에
전달합니다. 지정 목표나 참고 수순을 대국 엔진에 전달하지 않습니다.
후보 순서나 시간 영향으로 실측 결과는 달라질 수 있습니다.

## 3. 사후 분석과 집계

아래는 저장한 원본 기록을 대상으로 수행합니다. 사전에 정한 목표 수와
다른 수의 승리 근거를 분리합니다.

```sh
python3 -B tests/explain_fast_threat.py "$DATA" > "$TMP/earlier-forks.json"
cmp "$DATA/earlier-forks.json" "$TMP/earlier-forks.json"
python3 -B tests/summarize_fast_threat.py "$DATA" > "$TMP/summary.json"
cmp "$DATA/summary.json" "$TMP/summary.json"
```
