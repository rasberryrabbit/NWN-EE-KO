네버윈터 나이츠 EE 한국어 패치 (일본어 패치 로더 기반) Ver. 1.9
============================================================

■ 개요
- 일본어 패치 로더(version.dll) 방식의 한국어 TLK + 한글 폰트 + 모듈 문자열 패치입니다.
- 게임 본체(data 폴더)는 수정하지 않으며, 되돌리기는 파일 삭제만으로 가능합니다.
- 한글 폰트: Noto Sans KR / 나눔고딕 Regular 기반 - (OFL 1.1, 페이스명 'BIZ UDPGothic'으로 리네임,
  가나·한자 등 필요 문자는 Noto Sans KR(OFL 1.1)에서 이식)

■ 파일 구성 (일본어 패치와 동일 레이아웃)
  version.dll                     로더 — nwnjp 폴더의 파일을 게임에 주입
  nwnjp/dialog.tlk                한국어 TLK (엔트리 112,228개, 텍스트 107,746개)
  nwnjp/dialog_ts.tlk                한국어 TLK (엔트리 112,228개, 텍스트 107,746개)
  nwnjp/dla.tlk
  nwnjp/emb_mn.tsv
  nwnjp/idtmpl.tsv
  nwnjp/ossian.tlk
  nwnjp/tyrants.tlk
  nwnjp/ui_text.tsv
  nwnjp/BIZUDPGothic-Regular.ttf  한글 폰트
  nwnjp/OFL.txt                   폰트 라이선스
  nwnjp/emb.tsv                   모듈 임베디드 문자열 치환표 (17,356행)
  nwnjp/ncs.tsv                   스크립트 문자열 치환표 (1,018행)
  nwnjp/repo_mod.json             추가 콘텐츠 모듈 카탈로그 (한국어화 가능)
  nwnjp/repo_nwm.json             클래식 캠페인 카탈로그 (한국어화 가능)
  script/                         재빌드 스크립트 (build_kr_patch.py, make_workbooks.py)

■ 설치 방법
1. nwmain.exe 등 게임 실행 파일이 있는 폴더를 찾습니다.
2. version.dll과 nwnjp 폴더를 그 폴더에 복사합니다.
3. 게임을 실행하면 TLK·폰트·모듈 문자열이 자동 적용됩니다.

※ 일본어 패치 사용 중이라면: version.dll은 동일하므로 nwnjp 폴더의
   파일만 교체하면 일본어 → 한국어로 전환됩니다.

■ 되돌리기
- version.dll 삭제(또는 일본어 패치 원본 복구) + nwnjp 폴더 삭제.

■ 번역 보강 → 재빌드
- nwnjp/emb.tsv, nwnjp/ncs.tsv: 탭 앞 원문(영어)은 그대로 두고 탭 뒤를 한국어로 편집
  (현재는 동일문자 매핑 — 게임 표시는 영문 그대로)
- nwnjp/repo_mod.json, repo_nwm.json: "name"/"description" 등 일본어 필드를 한국어로
- 편집 후 `python script/build_kr_patch.py` 실행 → 검증 + nwn_kr_patch.zip 재생성
- 자세한 규칙은 script/README_스크립트.md 참고

■ 주의
- version.dll은 일본어 패치에 포함된 프록시 DLL입니다. 일부 백신이 의심 파일으로
  분류할 수 있으니 신뢰 후 예외 처리해 주십시오.
- Ver. 1.9 (2026-12-14)
