@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run inside an x64 Developer Command Prompt for Visual Studio.
rem Only the standard-library engine is compiled; no network, packages or tests.
where cl.exe >nul 2>nul
if errorlevel 1 (
    echo ERROR: cl.exe was not found. Use the x64 Native Tools Command Prompt for Visual Studio. 1>&2
    exit /b 1
)
pushd "%~dp0.." || exit /b 1
if not exist "src\main.cpp" (
    echo ERROR: src\main.cpp not found next to tools. 1>&2
    popd
    exit /b 1
)
if not exist "build\windows-msvc\" mkdir "build\windows-msvc"
if not exist "build\windows-msvc\" (
    echo ERROR: cannot create the build directory. 1>&2
    popd
    exit /b 1
)
pushd "build\windows-msvc" || (popd & exit /b 1)
cl.exe /nologo /std:c++17 /permissive- /EHsc /O2 /MT /utf-8 /I"..\..\src" "..\..\src\main.cpp" "..\..\src\search.cpp" "..\..\src\board.cpp" /Fepbrain-gomoku.exe
set "rc=%ERRORLEVEL%"
popd
popd
if not "%rc%"=="0" exit /b %rc%
echo Built build\windows-msvc\pbrain-gomoku.exe
exit /b 0
