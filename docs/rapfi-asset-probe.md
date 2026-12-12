# Rapfi 모델 로딩 증거: 대국과 분리한 추가 검사

`tools/probe_rapfi_assets.py`는 [v1 대국](rapfi-match.md)과
[v2 배포판 진단](rapfi-release-diagnostic.md)의 공통 초기화 절차를 **새 프로세스에** 재현한다.
승패를 매기지 않으며 과거 대국을 소급 인증하지 않는다. 원본 러너와 결과 폴더를 고치지 않는다.

## 사용법

Linux, Python 3.11 이상, inotify와 자식의 `/proc` 경로를 확인할 수 있는 환경이 필요하다.
신뢰하는 Rapfi 실행 파일만 실행한다. 별도 임시 폴더는 보안 샌드박스가 아니다.
결과는 기존 대국 폴더 **밖에**, 아직 없는 파일명으로 저장한다.

```sh
# 기존 manifest에서 한 역할의 바이너리·설정·가중치·규칙·실행 조건을 대조한다.
# 원래 사용한 CPU 집합으로 실행하고, 사전에 확인한 manifest의 SHA-256을 넣는다.
taskset -c "$CPUS" python3 -B tools/probe_rapfi_assets.py \
  --role candidate --engine "$BIN" --config-dir "$CONFIG_DIR" \
  --manifest "$RUN/manifest.json" --manifest-sha256 "$MANIFEST_SHA256" \
  --output ./candidate-setup.json

# 독립 진단: 신뢰하는 실행 파일 해시를 직접 지정한다. 대국 설정과 일치한다는 뜻이 아니다.
python3 -B tools/probe_rapfi_assets.py \
  --role baseline --engine "$BIN" --config-dir "$CONFIG_DIR" \
  --rule renju --engine-sha256 "$ENGINE_SHA256" --output ./renju-setup.json
```

- v1은 양쪽 공통 설정, v2는 해당 역할의 설정 디렉터리를 사용한다. 양쪽 증거가 필요하면 각각 실행한다.
- 첫 명령에 추가하는 `--assets-only` 옵션은 CPU 집합·스레드 수·해시 크기만 대회 설정과 달라도 허용한다.
  검사 자체는 현재 CPU 집합, 1스레드, 128 MiB 해시로 실행하며 결과에 `binding=assets-only`를 남긴다.
  이 모드나 독립 진단을 실제 대국 부하에서의 검증으로 해석하지 않는다.
- 고정된 v1/v2 소스 해시가 다르거나 이 검사의 전제 조건이 맞지 않으면 중단한다.
  프로필 일치는 게임 로그나 결과표의 별도 검증을 대신하지 않는다.

## 무엇을 확인하나

1. 고정된 바이트를 비공개 임시 폴더에 복사하고 v1과 같은 `./engine --config config.toml`을 실행한다.
   자식의 실제 실행 파일과 현재 폴더를 확인하고, 모든 파일의 원본 SHA-256을 실행 전후 비교한다.
   `files`의 `raw_sha256`은 디스크의 전체 파일(신경망은 압축 상태)의 해시이지
   메모리에 풀린 가중치의 해시가 아니다.
2. 임시 폴더에 대한 Linux inotify의 열기·접근·읽기 전용 닫기 이벤트를 수집한다.
   이 구간에 검사기는 해당 파일 내용을 읽지 않는다. 설정, 고전 모델, 규칙별 활성 가중치는 모두
   읽기 흔적이 있어야 한다. 변경·삭제·큐 손실이나 누락은 실패다. 이벤트는 읽은 바이트 수나
   접근한 PID까지 알려주지 않으므로 신뢰하는 엔진 한 개를 별도 폴더에서 검사한다.
3. 대국 로그가 경로를 파일명으로 줄이기 **전**, 원래의 설정·가중치 경로를 검사한다.
   작업 폴더의 정확한 절대 경로 또는 해당 파일명만 허용한다. 공개 기록에는 절대 경로 대신
   `<cwd>/`를 남긴다. 0.43.01은 상대 경로, 0.44.01은 절대 경로와 로드 완료 시간을 출력했다.
   Rapfi는 규칙이 다른 가중치도 헤더를 확인하려고 열 수 있다. `other_weights_accessed`는
   이런 추가 접근이고, `selected_weights`는 실제 Mix9SVQ 로드 메시지에 나온 대상이다.
4. 원본 초기화의 흑 차례와 추가한 백 차례에서 각각 `YXBOARD`와 `TRACESEARCH`를 실행한다.
   신경망 평가의 승·패·무 확률과 클리어·초기화·정상 종료를 요구한다.
   두 출력 모두 `Eval[Black]`인 것은 표기 관점이 흑으로 고정되기 때문이다.
   `Static Eval`만으로는 통과하지 않는다. 탐색 노드마다 어느 평가기를 썼는지는 검증하지 않는다.

개발판의 근거: [설정 및 모델 경로 찾기](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/command/command.cpp#L149-L232),
[가중치 헤더 검사와 실제 로드](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/eval/mixcommon.h#L387-L427),
[TRACESEARCH 평가기 호출](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/command/gomocup.cpp#L741-L775).
