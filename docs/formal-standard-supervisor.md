# 20초 Standard 감독기: 실행 절차와 검증 범위

`tools/formal_standard_series.py`는 이전 시리즈와 별개다. **상대는 250615 공식 Linux AVX512-VNNI 안정판 하나만**, 후보는 심화 검색을 포함한 통합 버전 `08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259`만 허용한다. 구형 심화 시제품 `bcf3b8d8…`, 1387d113 개발판 및 로컬 정책 후보는 거부한다. 신규 폴더에 이전 시도나 점수를 가져오는 기능은 없다.

실제 안정판 사전점검에서는 대기 중 OS 작업 수가 이 감독기의 예측과 달라 **대국 없이 중단했습니다**. 이 v1은 실패 기록을 재현하기 위해 그대로 보존합니다. 정식 시리즈 실행을 권하는 명령이 아닙니다. [원본 증거와 독립 검증](../analysis/formal-preflight/README.md)

### 안전한 공개 명령

```sh
python3 -B tools/formal_standard_series.py plan
python3 -B tests/test_formal_standard_series.py -v
```

첫 명령은 계획만 표시한다. 테스트는 임시 폴더에서 직접 생성한 **가짜** 엔진만 사용하며 진짜 엔진을 찾거나 받을 수 없다. 실제 20초를 재는 추가 대기 테스트는 Linux에서 `FORMAL_SLOW_FAKE=1 python3 -B tests/test_formal_standard_series.py -v`. 테스트의 합성 10승은 기력이 아니라 감독기의 정상 종료 판정을 검증한다. 감독기는 Python 3.10+를 대상으로 하며 실제 실행과 프로세스 자원 측정에는 Linux가 필요하다.

### 명시적으로 별도 승인된 경우의 인터페이스

아래는 자리표시자이며 이 문서를 작성하면서 공식 대국을 실행하지 않았다. `CANDIDATE`, `RELEASE_DIR`, `RELEASE_ARCHIVE`는 소유 권한이 있는 로컬 입력이다. 외부 가중치·코드·실행 파일은 이 프로젝트에 배포하지 않는다. 실제 시행 시 [공식 릴리스](https://github.com/dotb1ue/rapfi/releases)가 여전히 250615인지 먼저 확인한다. 버전이 바뀌면 이 코드가 자동으로 새 버전을 승인하지 않는다.

1. **stage:** 예를 들어 CPU 세 개가 공유되는 환경에서, 양쪽 프로세스 각각 주소공간 1 GiB, Rapfi에 대한 메모리 요청 128 MiB(단순히 가장 강한 설정이라는 뜻이 아니다):
```sh
python3 -B tools/formal_standard_series.py stage --purpose preflight-only --state NEW_PRIVATE_DIR --candidate CANDIDATE --distribution RELEASE_DIR --archive RELEASE_ARCHIVE --cpus 4,5,6 --address-space 1073741824 --tt-bytes 134217728
```
   실행 파일·모델 모두 사전 해시를 검사하고 원본 배포 아카이브 해시도 확인한다. 별도 비공개 런타임 폴더의 정확한 목록만 허용한다. 출력한 **범위 SHA-256을 폴더 밖에 따로 보관**한다. 이 단계는 엔진을 시작하지 않는다. `--purpose preflight-only`(기본값)는 대국을 영구히 금지한다. 다음 단계에서 게임을 허용하는 옵션은 없다. 향후 정식 시리즈가 별도로 승인되더라도 목적이 `competitive`인 **다른** 빈 상태에서 처음부터 준비해야 한다.

2. **run --phase preflight:** 외부에 저장한 범위 해시를 사용한다.
```sh
python3 -B tools/formal_standard_series.py run --state NEW_PRIVATE_DIR --scope SCOPE_SHA --phase preflight
```
   각 엔진을 한 번 시작해 15×15 Standard, 20초, 전체 대국 시간 무제한, 공유 CPU 목록 크기에 맞는 스레드 수, 상대 차례 탐색 없음으로 설정한다. 후보는 `INFO deep_search 1`과 `YXSEARCHPROFILE`의 긍정 회신을 중립 준비 국면 전후에 확인한다. Rapfi는 릴리스의 정확한 ABOUT·최대 명목 실력 100 요청·실제 Standard NNUE 메시지가 필요하다. 원래 배포 설정의 외부 DB는 비활성화 상태이고 비공개 북은 제공하지 않는다. Rapfi의 지시 설정과 OS상 실제 스레드 수를 구별한다. 동일한 중립 강제수 한 번씩, 검사된 해시 초기화와 재시작, 실제 OS affinity·주소공간 제한, 정상 종료까지 확인한다. 설정 확인용 착수는 대국이나 승패가 아니다. 최대 깊이 16/팀 한도 3이 실제 모든 착수의 도달 깊이·사용 코어 수라는 뜻도 아니다. 이 단계의 영수증 해시도 외부에 보관한다.

3. **정식 대국:** 별도 승인된 `competitive` 범위에서 그 범위 고유 사전 검사까지 성공한 경우에만 가능하다. `preflight-only` 결과를 붙이거나 실패한 프로필을 우회할 수 없다.
```sh
python3 -B tools/formal_standard_series.py run --state COMPETITIVE_PRIVATE_DIR --scope COMPETITIVE_SCOPE_SHA --phase games --preflight-receipt COMPETITIVE_PREFLIGHT_SHA
```
   매 판 새 두 프로세스에도 같은 검사를 수행한다. 실제 착수는 한 번만 보내고, 쓰기 전부터 응답 후 FIFO 확인까지 단조시계 기준 **20,000ms**를 초과하면 무효다. 기본 판정은 exact-five이며 overline 자체는 승리가 아니다. 5개의 사전 명시된 시작점마다 후보 흑·백이 한 판씩이다. G1–G10을 모두 채점하고 9승 이상이어야 범위 조건을 통과한다. 패 또는 무승부를 합해 2개가 되면 나머지를 시작하지 않는다. 모든 지연·오류·범위 불일치에 승패를 부여하지 않는다. 중단 시도는 처음부터 다시 두거나 다음 판으로 넘어갈 수 없고, 프로세스 비정상 종료 또는 감독기 강제 종료 뒤에도 자동으로 재개하지 않는다.

4. **공개 재검증:** 보호된 런타임이나 엔진 없이 범위와 최종 영수증 해시로 기보, 지시·회신, 흑백, 시계, occupancy 및 승리 구간을 독립적으로 재생한다. 완료 주장에 쓰려면 범위 해시와 **최종 영수증 해시를 둘 다 외부 원본과 대조**한다.
```sh
python3 -B tools/formal_standard_series.py audit --evidence EVIDENCE_ONLY_DIR --scope SCOPE_SHA --receipt FINAL_RECEIPT_SHA
```
   아직 실제 대국을 시작하지 않은 상태의 검사에서는 `--receipt`를 생략한다. `UNSEALED_NO_RESUME`나 기술 오류로는 통과할 수 없다. `QUALIFIED`가 나오더라도 지정한 공식 배포본·후보·규칙·실행 환경 한정이다. 서명된 외부 증명, 전용 물리 코어·RAM 또는 세계에서 가능한 가장 강한 하드웨어를 인증하지 않는다. `RLIMIT_AS`는 **가상 주소공간** 한도이며 예약 RAM이나 RSS 목표가 아니다. 호스트가 숨기는 상위 cgroup 한도는 알 수 없으므로 더 크게 단정하지 않는다. 실제 정식 대국을 장기간 수행하는 운영 안정성은 가짜 실행만으로 검증되지 않았다.
