# Windows에서 오목 엔진 빌드하고 첫 수 확인하기

이 프로그램은 창이 뜨는 오목판이 아니라, 표준 입력으로 명령을 받고
표준 출력으로 좌표를 주는 **PBrain 엔진**입니다. 아래는 Windows 실행 파일을
소스에서 만드는 방법입니다. **Windows에서 직접 빌드하거나 실행한 결과는
아직 없습니다.** Linux에서 같은 소스와 Windows가 사용할 단일 스레드
대체 경로를 각각 빌드해 프로토콜을 확인했습니다.

## 1. 실행 파일 만들기: Visual Studio C++ 도구가 있는 경우

1. 저장소에서 `src\main.cpp`와 `tools\build-windows.cmd`가 있는 버전을
   엽니다. 소스 검증 기준은 [이 커밋의 src 폴더](https://github.com/ezenacademy0/gomoku/tree/e22463c3eda72a584ab52530c0c0509887e10b8b/src)입니다.
2. 시작 메뉴에서 **x64 Native Tools Command Prompt for VS 2022**(또는
   사용하는 Visual Studio의 같은 종류의 개발자 명령 프롬프트)를 엽니다.
   일반 터미널에서 `cl.exe`가 안 보이는 것과 컴파일러가 설치되지 않은 것은
   다릅니다. [Microsoft의 개발자 명령 프롬프트 안내](https://learn.microsoft.com/en-us/cpp/build/walkthrough-compiling-a-native-cpp-program-on-the-command-line?view=msvc-170)
3. `cd /d "저장소를 푼 실제 경로"`로 이동한 뒤 다음 한 줄을 실행합니다.

```bat
tools\build-windows.cmd
```

성공 메시지 후 실행 파일 위치는 **`build\windows-msvc\pbrain-gomoku.exe`**입니다.
배치 파일은 같은 폴더에 빌드 중간 파일도 둡니다. CMake, GNU Make,
Python, Rapfi나 신경망 가중치는 이 엔진을 빌드하는 데 필요하지 않습니다.
자동 설치나 다운로드도 하지 않습니다.
MSVC의 [C++17 옵션](https://learn.microsoft.com/en-us/cpp/build/reference/std-specify-language-standard-version?view=msvc-170)과
[정적 런타임 옵션 /MT](https://learn.microsoft.com/en-us/cpp/build/reference/md-mt-ld-use-run-time-library?view=msvc-170)을 씁니다.

배치 파일 대신 직접 빌드하려면, 저장소 루트의 **개발자 명령 프롬프트**에서:

```bat
if not exist build\windows-msvc mkdir build\windows-msvc
pushd build\windows-msvc
cl /nologo /std:c++17 /permissive- /EHsc /O2 /MT /utf-8 /I"..\..\src" "..\..\src\main.cpp" "..\..\src\search.cpp" "..\..\src\board.cpp" /Fepbrain-gomoku.exe
popd
```

## 2. 첫 수 확인하기: Python 없이

저장소 루트에서 **PowerShell**로 다음 명령을 실행합니다.

```powershell
@('START 15', 'INFO rule 1', 'BEGIN', 'END') | & .\build\windows-msvc\pbrain-gomoku.exe
```

정상 응답은 두 줄입니다. 좌표는 0부터 세므로 `7,7`은 15×15 판의 중앙입니다.

```text
OK
7,7
```

.py를 실행할 환경이 있다면 `py -3 tools\smoke_pbrain_portable.py build\windows-msvc\pbrain-gomoku.exe`로 한 걸음 더 검사할 수 있습니다. 이 테스트는 실제
프로세스에 CRLF 명령을 보내 첫 수, 상대 수에 대한 합법 응답, 재시작,
자유·표준·렌주·Caro 각 규칙에서의 유일한 승리 수를 확인합니다. 대국을
시작하거나 외부 엔진을 내려받지 않습니다.

## 다른 빌드 환경과 지원 범위

- Linux에서 확인한 소스 빌드(GCC 14.2): `mkdir -p build` 후 아래를
  실행하면 됩니다. Clang++를 쓸 때도 같은 형태지만 이번에는 Clang으로
  컴파일하지 않았습니다.
  ```sh
  g++ -std=c++17 -O2 -pthread -Isrc src/main.cpp src/search.cpp src/board.cpp -o build/pbrain-gomoku
  python3 tools/smoke_pbrain_portable.py build/pbrain-gomoku
  ```
- 이미 **MinGW-w64**의 C++17·`std::thread` 지원 g++가 있다면, 해당
  도구의 셸에서 `build` 폴더를 만든 뒤 같은 소스 파일로 빌드할 수 있는
  경로입니다. 예시: `g++ -std=c++17 -O2 -pthread -Isrc src/main.cpp src/search.cpp src/board.cpp -o build/pbrain-gomoku.exe`.
  이 조합은 이번에 직접 검증하지 않았습니다. 배포판에 따라 GCC/C++/스레드
  런타임 DLL이 필요할 수 있으므로 다른 PC에서도 실행된다고 단정하지 않습니다.
- Linux 코드는 CPU 선호도·cgroup 한도를 **읽을 뿐** 엔진이 CPU 고정을
  강제하지 않습니다. 타 OS에서는 이 탐지를 건너뛰고 보수적으로 단일
  스레드를 사용합니다. Windows에서 `INFO thread_num 3`을 보내더라도
  이번 소스가 세 스레드를 쓴다는 뜻은 아닙니다.
- 엔진의 입력·출력 동작과 연구 환경은 별개입니다. Linux에서 기록한
  Rapfi 배치 대국, CPU 고정, 프로세스 감독·중단 복구, 연구용 공유 라이브러리는
  Windows 네이티브 지원 범위가 아닙니다. Linux용 ELF를 `.exe`로 이름만
  바꿔 쓰지 마세요. Windows용 네이티브 빌드·실행 확인과 기력 검증은
  모두 별도 단계입니다.
