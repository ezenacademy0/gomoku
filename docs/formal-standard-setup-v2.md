# Standard 20초 설정 검증 v2: 대국을 여는 도구가 아니다

공식 250615 Rapfi 안정판과 통합 후보 `08b0e60f…`에 한정한다. [첫 감독기의 실패](../analysis/formal-preflight/README.md)와 [별도 유휴 계측 11→13→13](../analysis/formal-idle-observation/README.md)을 바꾸지 않는다. 새 범위에는 경쟁 기보, 승패 또는 이어서 대국을 실행할 명령이 없다.

### 사전 명시한 검사

1. 공개 릴리스 아카이브 해시, 후보와 Rapfi 실행 파일 해시, 배포 설정·모델·가중치 6개 및 감독기 소스 해시를 고정한다. Rapfi의 [소스 커밋](https://github.com/dotb1ue/rapfi/tree/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230)은 별도로 기록한다. 개발 빌드를 섞지 않는다. PC에 있는 다른 북이나 모델을 자동 탐색하지 않는다.
2. 양쪽 모두 동일한 공유 CPU 4·5·6, 1 GiB 가상 주소공간 상한이다. 상대 차례 탐색을 꺼 둔다. 정식 대국용 명목 시간 20,000 ms, Standard 15×15, 후보 깊은 탐색 요청(최대 깊이 16, 팀 예산 3), Rapfi 수치 실력 100(약화 없음)·`max_memory 134217728`을 전송한다. 128 MiB는 명령의 요청값이며, 실제 TT 또는 RSS 측정값이 아니다. 이 **3-CPU 고정 비교**는 가용 전체 하드웨어에서의 최강, 전용 코어 또는 실제 검색 병렬성을 인증하지 않는다.
3. 두 엔진 모두 동일한 강제 승리 준비 국면 한 번만 받는다. 이 응답은 대국 수가 아니다. 후보는 준비 전·재시작 뒤의 **완전 일치** `YXSEARCHPROFILE`을, Rapfi는 원래 릴리스 ABOUT 및 준비 과정의 평가기·정확한 Standard NNUE·TT 삭제 응답을 검사한다. 한 수라도 재요청하지 않는다. 재시작 뒤 모델 활성 상태나 실제 도달 깊이는 후속 탐색을 하지 않으므로 별도 측정값이 없다.
4. 매 측정 때 운영체제의 두 정보원(작업 디렉터리와 상태의 Threads)을 대조하고 각 작업 CPU 마스크와 가상 주소공간 soft/hard를 직접 확인한다. 작업 식별은 한 프로세스에서만 비교할 수 있는 HMAC(작업 번호 + 시작 시각 tick)이다. 임의 키·실제 작업 번호·파일 경로는 공개하지 않는다. 측정 전후 동일한 식별 집합을 요구한다. 읽기가 거절되거나 두 결과가 다르면 미검증이다.
5. 워밍업·초기화 직후 스레드 요청 3인 상태를 기록한다. **같은 유휴 Rapfi 프로세스**에 `thread_num 1→3→1→3`만 순서대로 바꿔 보내고 매번 동일한 ABOUT/TT 점유율 회신 뒤 측정한다. 두 1 요청 때의 총수와 세 3 요청 때의 총수가 각각 같고 차가 정확히 2여야 한다. [고정 소스의 풀 교체](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/search/searchthread.cpp#L249-L269)에 맞춰, 변하지 않는 주변 작업을 제외하고 각 단계에서 이전 3/1개가 사라지고 새 1/3개가 나타나는지 확인한다. 3과 1 간의 단순 총수 차만으로는 통과하지 않는다. 이 검사는 요청에 반응해 바뀐 **유휴 작업 집합**의 증거다. 실제 탐색에 투입된 작업 수나 각 작업의 업무 이름을 증명하지는 않는다. 착수 없이 CPU tick을 기력/속도처럼 보고하지 않는다.
6. 결정 전에 수신 바이트는 비공개 stdout에, 공개 허용 응답·그 외 출력의 해시·OS 관측은 별도 원장에 즉시 기록한다. 한쪽이라도 오류/규칙 불일치/원장 변경/실패한 종료이면 점수를 주지 않고 닫는다. 한 번 시작한 범위에는 재시도가 없다. 기대하는 매우 드문 검색 메시지를 강제로 유도하지 않는다.

### 실제 엔진을 시작하지 않는 명령

```sh
python3 -B tools/formal_setup_gate_v2.py plan
python3 -B tests/test_formal_setup_gate_v2.py -v
```

테스트는 생성한 **가짜** Linux 프로세스와 합성 자료만 사용한다. OS 측정에 3개 CPU를 노출하지 않는 환경에서는 관련 진짜 프로세스/가짜 엔진 테스트만 건너뛴다. 예전 계측기나 과거 해시를 갱신하지 않는다.

### 별도 승인 후에만 사용하는 인터페이스

```sh
python3 -B tools/formal_setup_gate_v2.py stage --state NEW --candidate CANDIDATE --distribution RELEASE_DIR --archive RELEASE_ARCHIVE
python3 -B tools/formal_setup_gate_v2.py setup --state NEW --scope EXTERNAL_MANIFEST_SHA256
python3 -B tools/formal_setup_gate_v2.py audit --evidence NEW/evidence --scope EXTERNAL_MANIFEST_SHA256 --receipt EXTERNAL_RECEIPT_SHA256
```

각 엔진은 한 번씩 순차적으로 실행하고 한 프로세스 준비 제한은 30초다. 시작 전에 새 범위 해시를 외부에 보관하고 종료 후에도 영수증 해시를 별도로 고정한다. `SETUP_OBSERVED_NO_GAMES`여도 대국은 0판이며 9/10 성적이 아니다. `QUARANTINED_NO_RETRY`이면 부분 원장을 보존하고, 증거 무결성 확인을 설정 성공으로 바꾸지 않는다.

### 실측 결과

[별도 실제 사전점검과 오프라인 검증기](../analysis/formal-setup-v2/README.md)에서 공유 CPU 3개 설정을 확인했습니다. 실제 대국·승패는 없으며 예전 실패 기록을 소급해 통과시킨 것이 아닙니다. [스레드 관련 소스 검토](rapfi-thread-evidence.md).
