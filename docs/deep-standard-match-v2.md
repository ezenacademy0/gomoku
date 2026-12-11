# 깊은 탐색 Standard: 2.5초 진단과 20초 로컬 목표를 분리하는 감독기

공식 Rapfi 250615 안정판과 통합 후보 `08b0e60f…`만 대상이다. 500ms 이하 기존 대국은 후보의 깊이 16 모드를 켜지 않는다. 이 새 진단에서는 2,500ms에 후보가 모드 활성화를 직접 확인해야 한다. 프로세스가 깊이 16에 **도달**한다는 뜻은 아니다. [이미 확인한 실제 설정 전용 영수증](../analysis/formal-setup-v2/README.md)은 대국에 사용할 수 없다.

| 독립 프로필 | 사전 정한 대국 | 해석 |
|---|---|---|
| `standard-deep-2500ms-pair-shared3` | 15×15, 수당 명목·하드 2,500ms. (0 기반 좌표) 흑 (7,7), 백 (8,7), 흑 (7,9), 백 (9,8) 배치에서 후보 흑/백 순서로 2판. 배당이 같을 뿐 이론적 균형을 주장하지 않는다. | 둘 다 이겨도 9/10이나 90% 기력의 증거가 아니다. 기존 시험과 합산하지 않는다. |
| `standard-deep-20000ms-10-shared3` | 수당 20,000ms, 사전 등록된 5개 시작점 각각 후보 흑/백으로 10판. 패·무승부가 합쳐 2개면 9승이 불가능해 종료. 9승에서 10번째 슬롯을 생략해서도 안 된다. | 성공해도 **공유 CPU 3개 프로필에서만** 9/10이라고 말할 수 있다. 장비의 최대 코어 수·최고 하드웨어 인증과 다르다. |

**공통 조건:** Standard 정확히 다섯 목(장목 자체는 승리 아님), 지정된 두 파일의 SHA-256, 외부 배포 압축/설정/가중치 해시, 양쪽 실제 CPU 마스크 4·5·6, 각 주소공간 1GiB, Rapfi 명목 실력 100·`INFO max_memory 134217728`·상대 차례 탐색 끔·경기 전체 시간 제한 없음. 기록되는 것은 요청값·실제 NNUE/프로필/운영체제 응답이지 실제 TT 할당량 또는 CPU 사용률이 아니다.

**별도 범위만 실행:** 각 프로필의 새 폴더/난수/매치별 ID부터 만든다. 소스·엔진·자원·오프닝의 범위 해시를 실행 전 외부에 고정한다. 해당 범위 사전점검 영수증 없이는 첫 게임을 시작하지 않는다. 이전 실패나 설정 전용 영수증, 다른 2.5/20초 프로필의 영수증을 불러오지 않는다. 사전점검 및 각 실제 게임마다 새 두 프로세스, 동일 강제 준비 수, 후보 `deep_search=1/ceiling=16/team_limit=3` 전후 확인, Rapfi Standard NNUE/TT 초기화, 작업 식별 집합의 가역적 3→1→3→1→3 교체 및 OS 실제 상한을 검사한다. 승인받은 범위가 아니거나 미검증이면 점수는 없다.

**하드 시계:** 처음 준비 확인부터 실제 결정 입력, 좌표 수신, 마지막 FIFO 확인까지 하나의 단조시계 안이다. 명목 시간을 줄여 주거나 운송 여유를 더하지 않는다. 좌표 결정은 한 번만 전송한다. Rapfi의 유휴 확인에서만 멱등적인 ABOUT 재확인을 허용하며, 별도의 읽기 전용 TT 응답으로 출력 순서를 확인한다. 시간 초과, 잘못된 좌표, 외부 종료, 다른 입력, 위조·중단 원장에는 승패가 없다. 합법적인 결과는 실제 판정과 별개의 정확히 다섯 목 재생기가 일치해야 한다. 두 번의 기술 실패를 허용하는 장치가 아니라 **첫 실패에서 전체 중단**한다. 비무결성 상태를 새 시도나 상대방 몰수패로 처리하지 않는다.

### 읽기 전용/가짜 엔진 테스트

```sh
python3 -B tools/deep_standard_match_v2.py plan --profile standard-deep-2500ms-pair-shared3
python3 -B tests/test_deep_standard_match_v2.py -v
```

실행 테스트에는 직접 생성한 모의 프로그램과 모의 자산만 쓴다. 실제 대국을 자동 실행하지 않는다. 2.5초 큐 확인 시간 초과, 비정상 종료, 감독기 강제 중단, 원장 변경 및 기존 설정 영수증 재활용 거부를 검사한다.

### 인터페이스 예시 (실제 시작은 명시적으로 분리)

```sh
python3 -B tools/deep_standard_match_v2.py stage --profile PROFILE --state NEW --candidate CANDIDATE --distribution RELEASE_DIR --archive RELEASE_ARCHIVE
python3 -B tools/deep_standard_match_v2.py preflight --state NEW --scope EXTERNAL_SCOPE
python3 -B tools/deep_standard_match_v2.py games --state NEW --scope EXTERNAL_SCOPE --preflight-receipt THIS_SCOPE_PREFLIGHT_SHA
python3 -B tools/deep_standard_match_v2.py audit --evidence NEW/evidence --scope EXTERNAL_SCOPE --receipt FINAL_RECEIPT_SHA
```

마지막 명령에는 엔진·가중치·네트워크가 필요 없다. 미봉인 상태에서 `audit`는 완료 또는 적격으로 판정하지 않는다. 배포 아카이브·엔진·가중치·비공개 입력은 공개 저장소에 포함하지 않는다.
