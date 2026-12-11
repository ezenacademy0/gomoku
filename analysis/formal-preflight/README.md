# 실제 엔진 사전점검: 대국 0판, 설정 검증 중단

통합 후보 `08b0e60f…`와 공식 Rapfi 250615 안정판 `b1e313a9…`으로 **시작 설정만** 확인했다. 양쪽이 같은 강제수 준비 국면에 `6,7`을 회신했고, 재시작에 각각 `OK`를 보냈다. 이후 Rapfi에서 운영체제 작업 수 검사가 불일치해 감독기가 멈췄다. 두 프로세스 모두 종료 코드 0, 표준 오류 출력은 비어 있었다. 이 범위에서는 대국 자체가 영구히 금지되어 있고, 재시도하거나 이전 점수에 합하지 않는다. 후보의 20초 기력이나 Rapfi에 대한 승패를 보여 주는 결과가 아니다.

| 구분 | 직접 남은 증거 |
|---|---|
| 후보 | ABOUT `name="Gomoku baseline", version="0.1"`. 준비 수 전·재시작 후 모두 `SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=3 team_limit=3`. 관측한 유휴 Linux 작업은 1개. 최대 깊이·팀 예산의 회신은 착수 중 실제 완료 깊이·코어 사용량이 아니다. |
| Rapfi | `START 15 → OK`, `INFO rule 1`, 턴 20,000 ms, 명목 실력 100, `thread_num 3`, 상대 차례 탐색 해제, `max_memory 134217728` 전송 기록. 준비 수 후 `RESTART → OK`. 실패 지점은 **예상한 유휴 작업 4개와의 불일치**다. 실제 개수는 남지 않았다. |
| 공유 자원 | 양쪽에 CPU 4·5·6과 프로세스당 가상 주소공간 1 GiB를 설정했다. 후보에서 직접 기록했고 Rapfi는 해당 검사 다음 줄에서 중단했다. 전용 코어·물리 RAM 예약이나 CPU 사용률은 측정하지 않았다. Rapfi의 128 MiB는 `max_memory` 요청값이다. [릴리스 소스](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L226-L246)는 규칙별 예약분을 뺀다. 고정 설정은 `memory_reserved_mb=0`이라 명목상 128 MiB 예산이지만, 실제 TT 할당량·RSS를 측정하지 않았다. |

**Rapfi에서 확인하지 못한 부분:** 고정된 v1 감독기 소스를 따라가면 정확한 ABOUT 일치, mix9svq 평가기·Standard 가중치 로드 메시지·TT 초기화 응답, affinity 및 주소공간 검사가 작업 수 비교보다 앞선다. 그러나 v1은 이 모든 값을 마지막 검사까지 통과해야 기록했다. 따라서 이 시도에서 Rapfi ABOUT·NNUE의 실제 원문, 실측 작업 수나 각 작업의 CPU 마스크를 기보에서 직접 꺼낼 수 없다. 원문이 보존된 것처럼 재구성하거나 정식 설정 검증에 성공했다고 해석하면 안 된다.

**왜 4개였나?** 고정 [명령 처리](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L342-L348)는 요청한 수로 검색 풀을 구성하고 [검색 풀 코드](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/search/searchthread.cpp#L249-L269)는 빌드 조건에 따라 검색 작업을 생성한다. 감독기는 검색 3 + 프로토콜 1 = 유휴 OS 작업 4로 가정했다. 가짜 엔진 테스트도 이 구성을 의도적으로 만들었다. 그 테스트는 불일치를 처리하는 로직은 검사하지만 실제 배포 엔진의 OS 구성을 입증하지는 않는다. **명목 스레드 요청 수, OS에서 관측한 유휴 작업 수, 실제 착수에 참여한 작업 수는 서로 다른 측정값이다.** 불일치의 구체적 원인은 이 증거만으로 정할 수 없다.

### 한 번에 확인

저장소 루트에서 실행한다. 엔진, 네트워크, 추가 패키지가 필요 없다.

```sh
python3 -B analysis/formal-preflight/verify.py
```

출력의 `evidence_integrity: verified`는 **실패 기록의 무결성**을 뜻한다. 실제 점검 결과는 `QUARANTINED`다. 독립 검증기는 범위·영수증·시작 기록·원본 JSONL의 SHA-256, 요청/회신 순서 전체, 양쪽 종료 코드, 경쟁 착수 0을 대조한다. 원래 감독기의 별도 읽기 전용 감사도 같은 중단을 복원한다(기대 종료 코드 **2**, 손상이 아니라 차단된 범위).

```sh
python3 -B tools/formal_standard_series.py audit --evidence analysis/formal-preflight/evidence --scope ac058bbdddb164b2b88b1657236599eeba80371b64fadebda31aaa5e24988f05
```

- 범위: `ac058bbdddb164b2b88b1657236599eeba80371b64fadebda31aaa5e24988f05`
- 영수증: `2a75e029c9c016a0ecff57c06bf9c4f28f220de8a99bee41f7ce1fd37396a139`
- 구성: [manifest](evidence/manifest.json), [시작](evidence/preflight-started.json), [원본 프로토콜](evidence/preflight.jsonl), [영수증](evidence/preflight-receipt.json). 경쟁 시도 파일·실행 파일·모델은 포함하지 않는다.

다음 계측을 하더라도 별도의 신원·범위·증거가 필요하다. 이전 범위는 재개하거나 소급 통과시킬 수 없다.
