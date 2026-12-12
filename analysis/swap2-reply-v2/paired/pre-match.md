# Swap2 Reply v2 · 실제 단축 진단 전 마지막 지문

[약속한 조건](../../../docs/swap2-reply-v2-pair.md)에서 빈 판 두 판의 명세와 실제
설정 파일 읽기만 확인했습니다. **이때 대국은 아직 0판입니다.**

```text
421c72d5a99142e57263a50fb5e131d68581ec6c80846d2a1a73933963c49e2d  manifest.json
ee6d36105e749b70011f6e48c07df631031a57f0e781a2f4989937df31d5fcea  setup.json
89cb54f7fd9de8b6fbb8348b3064c0471e2f0a62f595e35d06e77e85a8d7eae9  openings.json
```

첫 자리를 서로 한 번씩 맡습니다. 최종 흑백을 강제하지 않습니다. 두 엔진은
같은 CPU 2, 한 스레드, 표준룰 15×15 신경망을 사용하며, 초기화 과정에서
자유룰 파일도 읽습니다. 설정 검사만으로 경기 결과를 주장하지 않습니다.
