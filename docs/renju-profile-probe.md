# R1 실제 대국 설정으로 로드 확인

`probe_renju_profile.py`는 일반 렌주 R1 사전 등록 **한 건**에만 연결된다.
종전 1스레드·128 MiB 검사와 달리 R1의 CPU 0~8, 9스레드, 해시 1 GiB,
강도 100, 20초 외부 상한과 500 ms 통신 여유를 사용한다.
원본과 Lab 1에 대해 **하나씩 차례로** [기존 관측기](rapfi-asset-probe.md)를 호출한다.
원본 도구의 스키마 1·2 제한이나 봉인된 파일을 바꾸지 않는다.

전용 검증 시간에만 실행한다. 결과 경로는 기존 파일이 아니어야 하며 대국 폴더·
설정 폴더 밖에 둔다. 실행 전에 원본 매니페스트의 고정 SHA-256을 대조하고
오프닝 배열을 역직렬화하지 않은 채 설정과 두 역할의 실행 파일을 검증한다.

```sh
taskset -c 0-8 python3 -B tools/probe_renju_profile.py --run-setup \
  --manifest "$RUN/manifest.json" --baseline "$STOCK" --candidate "$LAB1" \
  --config-dir "$RUNTIME" --output "$NEW_RECEIPT"
```

따로 보관한 출력 해시로 검산할 수 있다. 이 명령은 원본 매니페스트·실행 파일·
신경망 파일을 요구하지 않으며 엔진을 켜지 않는다.

```sh
python3 -B tools/probe_renju_profile.py --audit "$RECEIPT" --receipt-sha256 "$EXTERNAL_PIN"
```

두 프로세스의 실행 경로·현재 폴더, 읽기 이벤트, 실행 전후 파일 해시, 렌주 흑백
가중치 선택, 두 정적 평가 및 정상 종료를 확인한다. 다른 규칙 파일의 헤더를 읽었다고
그 모델을 사용한 것으로 세지 않는다. 설정만 검사하며 실제 착수나 탐색 부하,
동시 사용 스레드 수, CPU 독점 상태, 개별 대국의 실행 환경을 증명하지 않는다.
