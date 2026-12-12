# 완료 깊이 투표 · 같은 탐색의 두 선택

[설계](commit-vote.md) · [실험 패치](../patches/commit-vote.patch) ·
[관측 원문](../analysis/commit-vote/positions.jsonl) · [재생 결과](../analysis/commit-vote/results.json)

**64회 중 4회 반환 수가 달라졌습니다.** 기존 개발용 네 국면에 두 규칙과
여러 자원 제한을 반복 적용했습니다. 각 탐색이 끝났을 때 마지막 완료 깊이의
수와 점수로 만든 표와 종료 직전 기록으로 만든 표를 비교했습니다.
원본과 실험판을 따로 실행한 경기도, 서로 독립인 64국도 아닙니다.

| 규칙·스레드 | 투표 관측 | 다음 반복 미완료 | 수 또는 점수가 다른 표 | 수가 다른 표 | 최종 수 변경 |
|---|---:|---:|---:|---:|---:|
| 표준룰 2 | 16/16 | 30/32 | 26/32 | 1/32 | 0/16 |
| 표준룰 9 | 16/16 | 136/144 | 107/144 | 11/144 | 1/16 |
| 자유룰 2 | 16/16 | 32/32 | 22/32 | 4/32 | 2/16 |
| 자유룰 9 | 16/16 | 140/144 | 95/144 | 6/144 | 1/16 |

전체 352개 표 중 250개의 수 또는 점수가 달랐고, 수 자체가 달라진 표는
22개였습니다. **완료한 깊이의 선택이 더 강하다는 근거는 아닙니다.**
기록에 쓰인 빌드가 스레드 순서에 영향을 줄 수 있습니다. 기본 엔진에
적용하지 않았습니다.

## 최초 기록 보존

첫 응답을 파일에 동기화한 직후 [최초 집계기](../analysis/commit-vote/helper-prior.py.txt)의
`check_record`가 중복된 `threads` 키를 합치다가 `TypeError`로 멈췄습니다.
엔진 응답이나 탐색에는 오류가 없었습니다. 중복 키를 없애고, [첫 기록](../analysis/commit-vote/initial.jsonl)의
앞 두 줄을 지문으로 재검사하는 경로를 추가했습니다. 첫 응답은 바이트 그대로
이어 붙여 **한 번만 집계**했고 남은 63회만 같은 바이너리로 실행했습니다.
두 번째 기록의 첫 줄에는 새 집계기 해시와 원래 기록의 해시가 있습니다.
패치·검사 순서·바이너리·시간 조건은 바꾸지 않았습니다. 64회 모두 투표를
독립적으로 재계산했고 실제 반환 수와 일치했습니다.

## 재생과 재빌드

아래는 Linux와 GCC 14.2, AVX-512 VNNI 기준입니다. 재생은 바이너리가
필요 없습니다. 로그를 정확히 대조하려면 아래 값을 고정하세요.

```sh
AUDIT=26a575106b05a7d97c88d5c3fc5199802c7a9bae7c375da3949d950ce15f36ea
POST=8cee30890d19c3b41623773e1e9874648dffb01f0e0e43daf1b638e1acadc665
P=analysis/commit-vote
python3 -B tools/commit_vote_probe.py --candidate-sha256 "$AUDIT" \
  --log "$P/positions.jsonl" verify --log-sha256 "$POST" | cmp - "$P/results.json"
```

[일반 빌드](../analysis/commit-vote/build-release.json)와
[기록용 빌드](../analysis/commit-vote/build-audit.json)는 같은 수정 소스입니다.
일반 빌드의 [실제 자산 확인](../analysis/commit-vote/release-profile.json)은
시작 절차만 시험했습니다. 기록용 빌드만 아래 정의를 켜서 두 표를 출력합니다.

```sh
git worktree add --detach ../vote 4822c4812faaa5c6cfda48d677b050ef4db592d5
git -C ../vote apply "$PWD/patches/commit-vote.patch"
mkdir -p build/vote-bin
printf '%s\n' '#!/bin/sh' 'exec g++-14 -DGOMOKU_ROOT_AUDIT "$@"' > build/vote-bin/g++-vote-audit
chmod +x build/vote-bin/g++-vote-audit
PATH="$PWD/build/vote-bin:$PATH" python3 -B tools/build_rapfi.py \
  --source ../vote --output build/vote-audit --isa avx512vnni --jobs 2 --cxx g++-vote-audit
python3 -B tools/build_rapfi.py --source ../vote --output build/vote --isa avx512vnni --jobs 2
```

새로 실행하려면 [원본 개발판과 개발용 자산](reproduce.md)을 준비한 후 실제
기록용 바이너리 해시를 사용합니다. 새 관측값은 위의 로그와 다를 수 있습니다.
새 실행에서는 이전 관측을 섞지 않으며 `--first` 옵션을 쓰지 않습니다.

```sh
BIN=build/vote-audit/pbrain-rapfi
NEW=$(sha256sum "$BIN" | cut -d' ' -f1)
taskset -c 0-8 python3 -B tools/commit_vote_probe.py --candidate-sha256 "$NEW" \
  --log vote-fresh.jsonl run --stock build/stock/pbrain-rapfi --candidate "$BIN" --runtime runtime
```

## 후속 검산

[기존 기록에 남은 경고를 별도로 검증](vote-losses-results.md)한 결과, 완료 기록만 사용한 선택 중 한 수에서 상대의 5수 이내 강제승을 확인했습니다.
