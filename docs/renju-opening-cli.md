# 렌주 고급 오프닝 4종: 빈 판에서 시작하기

두 자리 **A와 B가 각각 같은 후보 정책**을 실행해 결정합니다. 심판은 수를 대신 정하지 않고, 순서와 권리·금수·제안 수를 검사합니다. 6수가 확정되면 실제 흑·백이 누구인지와 일반 렌주를 이어 둘 흑 차례를 보여줍니다. **Rapfi 대국이나 승패 기록은 아닙니다.** 인터넷·가중치·상대 엔진은 필요 없습니다.

### 가장 빠른 실행 (저장소 최상위 폴더, Linux 또는 WSL)

Python 3.9 이상, C++17 컴파일러와 GNU Make가 있는 환경에서:

```sh
make opening-actors
python3 tools/renju_opening.py rif
python3 tools/renju_opening.py yamaguchi
python3 tools/renju_opening.py soosyrv8
python3 tools/renju_opening.py taraguchi10
```

한 번에 빌드하고 실행하려면 `make renju-opening RULE=rif`. `Soosõrv-8`, `Taraguchi-10`, `RIF`, `Yamaguchi` 표기도 인식합니다. 타라구치만 쓸 경우 C++ 빌드 없이 Python 명령 한 줄로 충분합니다.

**실제 RIF 예:** 첫 세 돌 뒤 B가 백을 유지했습니다. 흑 A가 5수 후보 (5,5)와 (8,5)를 냈고, 백 B가 (8,5)를 골라 흑돌로 확정한 뒤 백 6수 (4,9)를 뒀습니다. *거절된* (5,5)는 빈 곳입니다. 여기서 일반 렌주 다음 차례는 **흑 A의 7수**입니다. 좌표는 모두 0부터 세므로 (7,7)이 중앙입니다.

### 기록 저장·검사 또는 일반 엔진으로 전달하기

```sh
python3 tools/renju_opening.py soosyrv8 --format json --out opening.json
python3 tools/renju_opening.py verify opening.json
python3 tools/renju_opening.py verify opening.json --check-local-build build
make
python3 tools/renju_opening.py rif --b7
python3 tools/renju_opening.py verify opening.json --format wire | ./build/pbrain-gomoku
```

- `--out`은 기존 파일을 덮어쓰지 않고 UTF-8 새 파일을 만듭니다. `verify`는 빈 판부터 이벤트를 재생하며 저장된 외부 프로그램을 실행하지 않습니다. `--check-local-build`는 실행 파일 해시까지 로컬 빌드와 대조합니다. 기본 재생 검사는 절차·색 배정의 일관성을 검사하지, 제3자가 만든 파일의 작성자를 인증하지는 않습니다.
- JSON의 `participants`는 **사람 자리 A/B에 대응하는 정책·소스 SHA와 실제 실행 파일 SHA**입니다. 타라구치의 두 독립 정책 객체는 Python 소스를 사용하므로 실행 파일 SHA가 `null`입니다. `handoff.colors`는 최종 색 주인, `handoff.stones`는 시간순 여섯 돌, `handoff.next.seat`는 다음에 착수할 자리입니다. 교환은 자리의 색을 바꿀 뿐 이미 놓인 돌 색은 바꾸지 않습니다.
- `handoff.pbrain.board_command`는 **받는 엔진 기준**(내 돌=1, 상대 돌=2)입니다. 이 인계는 항상 흑 차례라 여기서는 흑=1, 백=2입니다. `--format wire`는 START·일반 렌주 `INFO rule 4`·500ms 제한·ABOUT·BOARD·END를 포함하며 **선택된 5수만** 보냅니다. 출력은 수신 엔진에서 `OK`, 신원, B7 좌표 순입니다. `--b7`은 반대로 로컬 후보 엔진을 직접 한 번만 실행해 B7 소유권·금수·500ms 제한까지 확인합니다. 대국을 이어 두지 않습니다. 실패 시 임의의 수로 대체하지 않습니다.
- 각 실제 오프닝 결정의 한도는 500ms입니다. C++ 정책은 한 단계 전체를 450ms 내부 한도에서 처리합니다. 저장한 기록은 합법성 확인용이며, 기기별 소요 시간·시간 제한 탐색의 B7은 달라질 수 있습니다.

### Windows

WSL에서는 위 명령을 그대로 사용하세요. 네이티브 Windows에서는 Visual Studio **x64 Native Tools Command Prompt**에서 다음 경로도 제공합니다.

```bat
py -3 tools\build_renju_actors.py --cxx cl --output build\windows-msvc\opening-actors
tools\build-windows.cmd
py -3 tools\renju_opening.py RIF --build-dir build\windows-msvc --b7
```

오프닝만 보려면 두 번째 줄과 `--b7`은 생략해도 됩니다. 네이티브 Windows/MSVC 실행은 실제로 확인하지 않았고, Linux에서 4개 진입점·실제 엔진 인계·금수와 손상 기록 거부를 시험했습니다. `make test-renju-openings`로 재현할 수 있습니다.

### 정책의 범위

RIF는 26개 시작형을 검토하지만 모든 4·5수까지 전폭 탐색하지 않습니다. 야마구치 정책은 최초 선언을 1…12에서 선택합니다(이것이 공식 규칙의 상한은 아닙니다). 소시르프-8은 백의 4수와 1…8 선언, **그 뒤 현재 흑의 두 번째 교환 선택**을 구분합니다. 이번 자체 실행에서는 두 선언형 모두 N=1을 택했습니다. 타라구치는 양측의 흑 선호도 0에서 제한된 미리보기로 유지·교환·10개 제안을 비교합니다. 네 정책의 점수는 5칸 선분의 휴리스틱이지 승률이나 최적 오프닝 증명이 아닙니다.

자세한 근거: [RIF](../analysis/rif-policy/README.md), [야마구치·소시르프-8](../analysis/renju-declarations/README.md), [타라구치-10](taraguchi-actors.md).
