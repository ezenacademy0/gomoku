# 동일 조건으로 다시 검사하기

Python 3.11+, Linux x86-64, git, GCC/G++ 14, taskset 기준입니다. **저장소 최상위**에서 실행합니다.
기준판은 [업스트림을 원본 그대로 가져온 커밋](https://github.com/ezenacademy0/gomoku/commit/8169a47ff88d04ab969d128e21bc51c7ed7c5ee4)입니다.
원본에 이미 포함된 제3자 라이브러리는 그대로 두고, GUI/학습용 프로그램과 외부 가중치는 커밋하지 않습니다.
버전 번호만으로 바이너리를 구분하지 말고 SHA-256과 빌드 명세를 확인하세요.

## 1. 네트워크 없이 기보 검사

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py'
python3 -B tools/verify_rapfi.py benchmarks/selfplay-500-2t \
  --manifest-sha256 ef34a680a3ca8b3730d21b29c1c0055b050086c9ea401acbfcef3683c6d28792 \
  --summary-sha256 d2be02931805aa03eccc63239dffc3b1b47be9faee65320e69f2cb0f07f590b5
```

원본 개발판끼리 2개 개국을 흑백 교환해 치른 **자가 대국 4판**입니다. 2스레드, 각 수 500ms 외부 제한과 350ms 내부 탐색 요청, 128MiB 해시, 강도 100 설정입니다. 두 번씩 각각 27수와 13수에 흑이 이겼습니다. 후보를 쓰지 않았으며 개선 증거가 아닙니다. 돌 배치 조건만으로는 공정한 개국이 되지 않는다는 점도 확인했습니다.
기보 감사는 일관성과 고정한 해시를 검사할 뿐, 실제 경기 실행이나 호스트의 성능을 증명하는 외부 공증은 아닙니다.
복사할 때는 숨김 파일인 `.lock`(완료 기보 영수증)도 포함하세요.

## 2. 원본과 개량판을 같은 방식으로 빌드

```sh
git worktree add --detach ../rapfi-stock 8169a47ff88d04ab969d128e21bc51c7ed7c5ee4
python3 tools/build_rapfi.py --source ../rapfi-stock --output build/stock --expect-upstream
python3 tools/build_rapfi.py --output build/candidate
python3 tools/prepare_networks.py --download --output runtime
```

두 빌드 모두 기본은 AVX2/FMA입니다. 기록한 Linux 검증 환경에서는 둘 다 `--isa avx512vnni`를 덧붙였습니다. 해당 명령어와 BMI2를 지원할 때만 선택하세요. 디렉터리는 새로 만들어지므로 기존 빌드를 덮어쓰지 않습니다.
필요한 설정과 가중치 여섯 개는 [이 커밋](https://github.com/dotb1ue/rapfi-networks/tree/7eeb19b55219a48138756293f92211a1539bab4d)에서 받습니다. 이미 있다면 `--download` 대신 `--source /path/to/rapfi-networks` 또는 동일한 파일을 모은 폴더를 지정해도 됩니다. 모델 형식이 다른 정식 250615의 `model210901.bin`을 대신 쓸 수 없습니다.
빌드는 원본의 CMake 목록 중 대국용 C++ 42개와 LZ4 C 파일 2개를 사용합니다. 명령행 학습 모듈은 끄되 멀티스레드와 신경망 평가는 유지합니다. 출력 폴더의 `build.json`에 소스 트리·컴파일러·플래그·실행 파일 해시가 남습니다.

## 3. 단축 대국으로 연동 확인

```sh
mkdir -p runs
python3 -B tools/rapfi_match.py \
  --baseline build/stock/pbrain-rapfi --candidate build/candidate/pbrain-rapfi \
  --config-dir runtime --rule standard --threads 2 --turn-ms 500 --margin-ms 150 \
  --openings openings/standard-smoke.json --output runs/smoke
```

위 명령은 정식 20초 시험이 아닙니다. 같은 실행 파일을 양쪽에 넣는 대조 실험은 `--allow-selfplay`를 명시해야 합니다. 수읽기에 불리한 쪽이 정해진 국면은 프로그램 동작을 확인하는 데 쓰고, 별도 경기력 검사와 섞지 않습니다. 엔진이 선호하는 수만 골라 강도를 판단하지 않습니다.
