# 블러드 오멘: 레거시 오브 케인 (플레이스테이션 북미판) 한글 패치

Blood Omen: Legacy of Kain 의 시험 단계(v0.9) 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: Blood Omen - Legacy of Kain (USA) (트랙 1개 bin)
- 원본 md5: `9515B7C88E003088CDFD818DAF9231FC`

## 바뀌는 것

- 게임 중 음성 자막 460개(케인 독백·인물 대사·마법/아이템 설명) — 상주 적재기 + 모듈 훅, 자막 덩이는 PILL.BIG 음성 파일 바로 뒤
- 컷신 동영상 대사 자막(16개 영상, STR 다시 인코드)
- 메뉴·옵션·상태·메모리 카드 화면·세계 지도 등 그림 글자 36장

## 폴더

- `tools/` — 빌더(`build.py`)·자막 조판(`subpack.py`)·모듈 빌드(`build_mod.py`)·흉내 검산(`sim_sub.py`)·그림 글자(`gfx_kr.py`)·동영상 자막(`movie_kr.py`)·받아쓰기·배포(`make_dist.py`)
- `src/` — 자막 훅 모듈(C·MIPS 어셈블리)
- `data/` — PILL.BIG 이름표, 동영상 자막 번역
- `docs/` — 조사·작업 기록

원본 게임 데이터(ROM·그림·음성·영상)와 음성 번역 원문은 들어 있지 않습니다.
