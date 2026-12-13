한국어 패치 재빌드 스크립트 — script/ 폴더
============================================================

이 패키지는 번역 보강 → 재빌드가 가능한 자기완결 패치입니다.

필요: Python 3.8+ / (선택) fonttools — `pip install fonttools`
      (없으면 폰트·문자 커버 검증만 생략하고 빌드는 계속됩니다)

## 패키지 폴더 구성
  nwnjp/   패치 본체 — emb.tsv / ncs.tsv / repo_*.json을 직접 편집(번역 보강)
  script/  이 스크립트들
  tools/   (선택) 워크북: emb_kr.tsv, ncs_kr.tsv, repo_*_kr.json, dialog_kr.tsv/tlk,
           fonts/ — 있으면 nwnjp/보다 우선 사용
  upload/NeverwinterNightsEE_JP.zip 또는 jp/
           (선택) 일본어 원본 — 행 수 대조·매니페스트 대비·version.dll 재추출용

## 재빌드 (패키지 폴더 안에서)
  python script/build_kr_patch.py
  → 상위 폴더에 nwn_kr_patch.zip 재생성 + 전체 검증

## 워크북 재생성 (일본어 원본이 있을 때 — 동일문자 매핑 초기화)
  python script/make_workbooks.py

## 편집 규칙 (emb / ncs 치환표)
- 첫 번째 열(원문)·행 수·탭 구조를 바꾸지 말 것. 두 번째 열만 번역.
- 원문 속 리터럴 \n 이스케이프 유지. UTF-8(LF) 텍스트 편집기 사용(엑셀 금지).
- 일본어 번역 참고는 tools/emb_jp참고.tsv / tools/ncs_jp참고.tsv.

## 검증 항목
TLK 헤더/오프셋·폰트 문자 커버, 폰트 페이스명(BIZ UDPGothic)·한글 커버,
TSV 행 구조(빈 대상 금지)·JP 대비 행 수, JSON 파싱, JP 매니페스트 대비 누락, zip 무결성.
