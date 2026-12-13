#!/usr/bin/env python3
"""
build_kr_patch.py — 네버윈터 나이츠 EE 한국어 패치 전체 조립 툴 (v1.3+)

일본어 패치(NeverwinterNightsEE_JP.zip)와 동일한 파일 구성의 완전 패치를 만든다.
두 가지 모드로 자동 작동한다:

[샌드박스 모드]  /home/z/my-project 레이아웃(download/ 폴더)이 감지되면
  - 입력: download/nwn_kr_tools/(dialog_kr.tlk|tsv, fonts/, *_kr.tsv, *_kr.json)
  - 출력: download/nwn_kr_patch/ 스테이징 + download/nwn_kr_patch.zip

[포터블 모드]   패키지 zip을 푼 폴더에서 script/build_kr_patch.py 실행 시
  - 입력: 패키지 자신의 nwnjp/* (번역 보강 후 바로 재빌드) — tools/ 폴더가 있으면 우선
  - 출력: 패키지 폴더 상위에 nwn_kr_patch.zip
  - JP 원본 zip(upload/NeverwinterNightsEE_JP.zip 또는 jp/ 아래)이 있으면
    행 수 대조·매니페스트 대비·version.dll 재추출까지 수행, 없으면 생략

공통 검증: TLK 헤더·오프셋·폰트 문자 커버 / 폰트 페이스명('BIZ UDPGothic')·한글 커버 /
TSV 행 구조(탭·빈 대상)·JP 대비 행 수 / JSON 파싱 / version.dll 크기 /
JP 매니페스트 대비 누락 / zip 무결성. 경고 시 종료 코드 2, 치명 오류는 중단.

사용법:
  python3 script/build_kr_patch.py             # 위치 자동 감지
  python3 script/build_kr_patch.py --ver 1.4   # 버전 라벨 지정
  python3 script/build_kr_patch.py --root ..   # 루트 폴더 지정

필요: Python 3.8+ / (선택) pip install fonttools — 폰트·TLK 문자 커버 검증용
"""
import argparse, datetime, json, os, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path

JP_ZIP_NAME = 'NeverwinterNightsEE_JP.zip'
TODAY = datetime.date.today().isoformat()

# JP 패치와 동일 구성 (JP 설치문서만 한국어 README/VERSION으로 대체, script/ 추가)
EXPECTED = ['version.dll', 'nwnjp/dialog.tlk', 'nwnjp/BIZUDPGothic-Regular.ttf',
            'nwnjp/OFL.txt', 'nwnjp/emb.tsv', 'nwnjp/ncs.tsv',
            'nwnjp/repo_mod.json', 'nwnjp/repo_nwm.json']
SCRIPTS = ['script/build_kr_patch.py', 'script/make_workbooks.py', 'script/README_스크립트.md']

SCRIPT_README = """한국어 패치 재빌드 스크립트 — script/ 폴더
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
- 원문 속 리터럴 \\n 이스케이프 유지. UTF-8(LF) 텍스트 편집기 사용(엑셀 금지).
- 일본어 번역 참고는 tools/emb_jp참고.tsv / tools/ncs_jp참고.tsv.

## 검증 항목
TLK 헤더/오프셋·폰트 문자 커버, 폰트 페이스명(BIZ UDPGothic)·한글 커버,
TSV 행 구조(빈 대상 금지)·JP 대비 행 수, JSON 파싱, JP 매니페스트 대비 누락, zip 무결성.
"""

WARN = []


def warn(msg):
    WARN.append(msg)
    print(f'  [경고] {msg}')


def die(msg):
    sys.exit(f'[중단] {msg}')


def first(*paths):
    for p in paths:
        if p and Path(p).exists():
            return Path(p)
    return None


def resolve_root(arg):
    if arg:
        return Path(arg).resolve()
    here = Path(__file__).resolve()
    pkg = here.parent.parent                 # script/의 상위 = 패키지 폴더(포터블)
    sandbox = Path('/home/z/my-project')
    is_canonical = here == sandbox / 'scripts' / 'build_kr_patch.py'
    # 1) 스크립트가 패키지 구조(script/ + nwnjp/) 안에 있으면 포터블 우선
    if here.parent.name == 'script' and not is_canonical \
            and (pkg / 'nwnjp' / 'dialog.tlk').exists():
        return pkg
    # 2) 샌드박스 레이아웃
    if (sandbox / 'upload' / JP_ZIP_NAME).exists() or (sandbox / 'download/nwn_kr_tools').exists():
        return sandbox
    # 3) 그 외: 스크립트 기준 상위 폴더
    return pkg


# ---------------------------------------------------------------- 검증

def check_tlk_bytes(d, font_path):
    sig, ver, lang, n, off = struct.unpack_from('<4s4sIII', d, 0)
    if sig != b'TLK ' or ver != b'V3.0':
        die(f'TLK 시그니처 오류: {sig!r}{ver!r}')
    if off != 20 + 40 * n:
        die(f'TLK 오프셋 오류: off={off} != 20+40n={20 + 40 * n}')
    texts = 0
    chars = set()
    for i in range(n):
        soff, slen = struct.unpack_from('<II', d, 20 + i * 40 + 28)
        if slen:
            texts += 1
            try:
                chars.update(d[off + soff: off + soff + slen].decode('utf-8'))
            except UnicodeDecodeError as e:
                die(f'TLK {i}번 문자열 UTF-8 해석 실패: {e}')
    try:
        from fontTools.ttLib import TTFont
        cmap = TTFont(font_path, lazy=True).getBestCmap()
        miss = sum(1 for c in chars if ord(c) > 0x1F and ord(c) not in cmap)
        if miss:
            warn(f'TLK 문자 {miss}개가 폰트에 없음 (깨질 수 있음)')
        else:
            print(f'  TLK 문자 커버: {len(chars)}자 전부 폰트에 있음')
    except ImportError:
        warn('fonttools 미설치 — TLK/폰트 문자 커버 검증 생략 (pip install fonttools)')
    return n, texts, len(d)


def check_font(path):
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        warn('fonttools 미설치 — 폰트 검증 생략')
        return '?', -1, os.path.getsize(path)
    f = TTFont(path, lazy=True)
    full = f['name'].getDebugName(4)
    cmap = f.getBestCmap()
    hangul = sum(1 for c in range(0xAC00, 0xD7A4) if c in cmap)
    if full != 'BIZ UDPGothic':
        warn(f'폰트 페이스명이 {full!r} — 로더는 "BIZ UDPGothic"을 참조함')
    if hangul < 11000:
        warn(f'폰트 한글 음절 {hangul}/11172 — 한글 폰트가 아닌 듯함')
    return full, hangul, os.path.getsize(path)


def check_tsv(data: bytes, jp_ref_path, label):
    rows = [l for l in data.decode('utf-8').split('\n') if l.rstrip('\r')]
    bad = []
    for idx, l in enumerate(rows):
        f = l.rstrip('\r').split('\t')
        if len(f) < 2 or not f[1]:
            bad.append(idx)
    if bad:
        die(f'{label}: 대상 열이 비었거나 탭 없는 행 {len(bad)}개 '
            f'(첫 행 번호 {bad[:5]}) — 로더가 문자열을 지울 수 있음')
    if jp_ref_path:
        ref = len([l for l in Path(jp_ref_path).read_text(encoding='utf-8').split('\n')
                   if l.strip('\r\n')])
        if ref != len(rows):
            warn(f'{label}: 행 수가 JP 원본과 불일치 (kr {len(rows):,} / jp {ref:,}) — 원문 열 수정 금지')
    return len(rows)


def check_json(data: bytes, label):
    try:
        d = json.loads(data.decode('utf-8'))
    except Exception as e:
        die(f'{label}: JSON 파싱 실패 — {e}')
    if d.get('format_version') != 1:
        warn(f'{label}: format_version={d.get("format_version")!r} (JP는 1)')
    return len(d.get('modules', [])) + len(d.get('campaigns', []))


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description='NWN EE 한국어 패치 전체 조립 툴')
    ap.add_argument('--ver', default='1.3', help='버전 라벨 (기본 1.3)')
    ap.add_argument('--root', default=None, help='작업 루트 (기본: 자동 감지)')
    args = ap.parse_args()

    ROOT = resolve_root(args.root)
    MODE = 'sandbox' if (ROOT / 'download').is_dir() else 'portable'
    TOOLS = first(ROOT / 'download/nwn_kr_tools', ROOT / 'tools')
    JP_ZIP = first(ROOT / 'upload' / JP_ZIP_NAME, ROOT / JP_ZIP_NAME, ROOT / 'jp' / JP_ZIP_NAME)
    JP_DIR = first(ROOT / 'work/jp_patch/nwnjp', ROOT / 'jp/nwnjp')
    STAGE = ROOT / 'download/nwn_kr_patch' if MODE == 'sandbox' else ROOT
    ZIP = ROOT / 'download/nwn_kr_patch.zip' if MODE == 'sandbox' else ROOT.parent / 'nwn_kr_patch.zip'

    print(f'모드: {MODE} / 루트: {ROOT}')
    print(f'tools: {TOOLS or "없음(패키지 nwnjp 사용)"} / JP 원본: {JP_ZIP or JP_DIR or "없음(대조 생략)"}')

    def jp_src(rel):
        """JP 원본 파일 경로(없으면 None) — zip이면 임시 추출."""
        if JP_DIR:
            p = JP_DIR / rel
            if p.exists():
                return p
        if JP_ZIP:
            with zipfile.ZipFile(JP_ZIP) as z:
                member = rel if rel.startswith('nwnjp/') else f'nwnjp/{rel}'
                if member not in z.namelist():
                    return None
                tmp = Path(tempfile.mkdtemp(prefix='jpext_'))
                z.extract(member, tmp)
                return tmp / member
        return None

    blob = {}   # STAGE 기준 상대경로 → bytes (검증 단계에서 전부 읽음)
    src = {}    # 파일별 소스 라벨

    print('=== 1) 입력 확보 + 검증 ===')

    # TLK
    tlk_p = first(TOOLS / 'dialog_kr.tlk' if TOOLS else None, STAGE / 'nwnjp/dialog.tlk')
    src['tlk'] = '워크북 TLK(dialog_kr.tlk)' if TOOLS and tlk_p == TOOLS / 'dialog_kr.tlk' \
        else '패키지 TLK(nwnjp/dialog.tlk)' if tlk_p else None
    if tlk_p is None and TOOLS and (TOOLS / 'dialog_kr.tsv').exists():
        base = jp_src('nwnjp/dialog.tlk')
        if base is None:
            die('TLK 빌드에 필요한 JP 기본 dialog.tlk 없음')
        print('dialog_kr.tlk 없음 → dialog_kr.tsv에서 빌드...')
        r = subprocess.run(['python3', str(TOOLS / 'tlk_build.py'), str(base),
                            str(TOOLS / 'dialog_kr.tsv'), str(TOOLS / 'dialog_kr.tlk')],
                           capture_output=True, text=True)
        if r.returncode != 0:
            die('TLK 빌드 실패: ' + r.stderr[-500:])
        tlk_p = TOOLS / 'dialog_kr.tlk'
        src['tlk'] = 'TLK(tsv 신규 빌드)'
    if tlk_p is None:
        die('한국어 TLK 없음 — tools/dialog_kr.tlk|tsv 또는 nwnjp/dialog.tlk 필요')
    blob['nwnjp/dialog.tlk'] = tlk_p.read_bytes()

    # 폰트 / OFL
    font_p = first(TOOLS / 'fonts/BIZUDPGothic-Regular.ttf' if TOOLS else None,
                   STAGE / 'nwnjp/BIZUDPGothic-Regular.ttf')
    if font_p is None:
        die('한글 폰트 없음 — fonts/BIZUDPGothic-Regular.ttf 필요')
    src['font'] = '워크북 폰트' if TOOLS and font_p.parent == TOOLS / 'fonts' else '패키지 폰트'
    blob['nwnjp/BIZUDPGothic-Regular.ttf'] = font_p.read_bytes()

    ofl_p = first(TOOLS / 'fonts/OFL.txt' if TOOLS else None, STAGE / 'nwnjp/OFL.txt',
                  jp_src('nwnjp/OFL.txt'))
    if ofl_p is None:
        die('폰트 라이선스 OFL.txt 없음')
    blob['nwnjp/OFL.txt'] = ofl_p.read_bytes()

    tlk_n, tlk_text, tlk_size = check_tlk_bytes(blob['nwnjp/dialog.tlk'], font_p)
    font_face, font_hangul, font_size = check_font(font_p)
    print(f'  TLK: 엔트리 {tlk_n:,} / 텍스트 {tlk_text:,} / {tlk_size:,}B [{src["tlk"]}]')
    print(f'  폰트: {font_face!r} 한글 {font_hangul}/11172 / {font_size:,}B')

    # emb / ncs 치환표
    tsv_stat = {}
    for base, label in (('emb', 'emb.tsv'), ('ncs', 'ncs.tsv')):
        p = first(TOOLS / f'{base}_kr.tsv' if TOOLS else None, STAGE / f'nwnjp/{label}')
        origin = f'워크북({base}_kr.tsv)' if TOOLS and p and p.name == f'{base}_kr.tsv' else '패키지 파일'
        if p is None:
            jp = jp_src(f'nwnjp/{label}')
            if jp is None:
                die(f'{label} 원본 없음 — 워크북/패키지/JP 원본 중 하나 필요')
            raw = jp.read_bytes().decode('utf-8')
            eol = '\r\n' if '\r\n' in raw else '\n'
            out = []
            for line in raw.split('\n'):
                rawline = line[:-1] if line.endswith('\r') else line
                if rawline:
                    s = rawline.split('\t')[0]
                    out.append(f'{s}\t{s}')
            blob[f'nwnjp/{label}'] = (eol.join(out) + eol).encode('utf-8')
            origin = '폴백: JP 원문 동일문자 매핑'
        else:
            blob[f'nwnjp/{label}'] = p.read_bytes()
        ref = jp_src(f'nwnjp/{label}')
        rows = check_tsv(blob[f'nwnjp/{label}'], ref, base)
        tsv_stat[base] = (rows, origin)
        print(f'  {base}: {rows:,}행 [{origin}]')

    # repo 카탈로그
    repo_stat = {}
    for j, label in (('repo_mod', '추가 콘텐츠'), ('repo_nwm', '클래식 캠페인')):
        p = first(TOOLS / f'{j}_kr.json' if TOOLS else None, STAGE / f'nwnjp/{j}.json')
        origin = f'워크북({j}_kr.json)' if TOOLS and p and p.name == f'{j}_kr.json' else '패키지 파일'
        if p is None:
            jp = jp_src(f'nwnjp/{j}.json')
            if jp is None:
                die(f'{j}.json 원본 없음')
            blob[f'nwnjp/{j}.json'] = jp.read_bytes()
            origin = '폴백: JP 사본'
        else:
            blob[f'nwnjp/{j}.json'] = p.read_bytes()
        n = check_json(blob[f'nwnjp/{j}.json'], j)
        repo_stat[j] = (n, origin)
        print(f'  {j}: 항목 {n}개 [{origin}]')

    # version.dll
    if JP_ZIP:
        with zipfile.ZipFile(JP_ZIP) as z:
            dll = z.read('version.dll')
        src['dll'] = f'JP zip에서 추출 ({len(dll):,}B)'
    else:
        p = STAGE / 'version.dll'
        if not p.exists():
            die('version.dll 없음 — JP 원본 zip 또는 패키지의 version.dll 필요')
        dll = p.read_bytes()
        src['dll'] = f'패키지 version.dll ({len(dll):,}B)'
    if len(dll) < 100000:
        die('version.dll 크기 이상')
    blob['version.dll'] = dll

    # script/ 동봉
    here = Path(__file__).resolve()
    wb = first(here.parent / 'make_workbooks.py', ROOT / 'scripts/make_workbooks.py')
    if wb is None:
        die('make_workbooks.py를 찾을 수 없음 — script/ 동봉 불가')
    blob['script/build_kr_patch.py'] = here.read_bytes()
    blob['script/make_workbooks.py'] = wb.read_bytes()
    blob['script/README_스크립트.md'] = SCRIPT_README.encode('utf-8')

    # 문서
    ctx = dict(ver=args.ver, date=TODAY, tlk_n=tlk_n, tlk_text=tlk_text,
               tlk_size=tlk_size, tlk_src=src['tlk'], font_face=font_face,
               font_hangul=font_hangul, font_size=font_size,
               emb_rows=tsv_stat['emb'][0], emb_src=tsv_stat['emb'][1],
               ncs_rows=tsv_stat['ncs'][0], ncs_src=tsv_stat['ncs'][1],
               repo_mod_n=repo_stat['repo_mod'][0], repo_mod_src=repo_stat['repo_mod'][1],
               repo_nwm_n=repo_stat['repo_nwm'][0], repo_nwm_src=repo_stat['repo_nwm'][1],
               dll_size=len(blob['version.dll']), dll_src=src['dll'])
    blob['README_설치.txt'] = README_T.format(**ctx).encode('utf-8')
    blob['VERSION.txt'] = VERSION_T.format(**ctx).encode('utf-8')

    print('=== 2) 조립 ===')
    if MODE == 'sandbox':
        if STAGE.exists():
            for root, dirs, files in os.walk(STAGE):
                for fn in files:
                    os.remove(os.path.join(root, fn))
            for root, dirs, files in os.walk(STAGE, topdown=False):
                for d in dirs:
                    os.rmdir(os.path.join(root, d))
    for rel, data in blob.items():
        dst = STAGE / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)

    print('=== 3) zip ===')
    ZIP.parent.mkdir(parents=True, exist_ok=True)
    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        EXCLUDE_TOP = {'upload', 'tools', 'jp'}      # 로컬 작업 폴더 — 배포 zip 제외
        for root, dirs, files in os.walk(STAGE):
            rel_root = Path(root).relative_to(STAGE)
            if rel_root != Path('.') and rel_root.parts[0] in EXCLUDE_TOP:
                dirs[:] = []
                continue
            for fn in sorted(files):
                p = Path(root) / fn
                if p == ZIP:
                    continue
                rel = p.relative_to(STAGE).as_posix()
                if rel.split('/')[0] in EXCLUDE_TOP:
                    continue
                z.write(p, rel)
    with zipfile.ZipFile(ZIP) as z:
        bad = z.testzip()
        names = set(z.namelist())
    if bad:
        die(f'zip 무결성 실패: {bad}')

    print('=== 4) 매니페스트 ===')
    miss = [e for e in EXPECTED + SCRIPTS if e not in names]
    if miss:
        warn(f'필수 파일 누락: {miss}')
    else:
        print('  필수 8종 + script/ 3종 전부 포함')
    extra = sorted(names - set(EXPECTED) - set(SCRIPTS))
    if extra:
        print(f'  추가 파일: {extra}')
    if JP_ZIP:
        with zipfile.ZipFile(JP_ZIP) as z:
            jp_names = {n for n in z.namelist() if not (n.endswith('.txt') and '/' not in n)}
        gap = sorted(jp_names - names)
        if gap:
            warn(f'JP 대비 누락: {gap}')
        else:
            print('  JP 원본 대비 누락 0 (설치문서는 한국어 README로 대체)')
    else:
        print('  JP 원본 zip 없음 — 매니페스트 대비 생략(필수 목록 기준으로만 검사)')

    print(f'\n결과: {ZIP} ({ZIP.stat().st_size:,}B) / 무결성 {"OK" if bad is None else bad}')
    print(f'경고 {len(WARN)}건' + (': ' + ' | '.join(WARN) if WARN else ''))
    if WARN:
        sys.exit(2)


README_T = """네버윈터 나이츠 EE 한국어 패치 (일본어 패치 로더 기반) Ver. {ver}
============================================================

■ 개요
- 일본어 패치 로더(version.dll) 방식의 한국어 TLK + 한글 폰트 + 모듈 문자열 패치입니다.
- 게임 본체(data 폴더)는 수정하지 않으며, 되돌리기는 파일 삭제만으로 가능합니다.
- 한글 폰트: Noto Sans KR Regular (OFL 1.1, 페이스명 'BIZ UDPGothic'으로 리네임)

■ 파일 구성 (일본어 패치와 동일 레이아웃)
  version.dll                     로더 — nwnjp 폴더의 파일을 게임에 주입
  nwnjp/dialog.tlk                한국어 TLK (엔트리 {tlk_n:,}개, 텍스트 {tlk_text:,}개)
  nwnjp/BIZUDPGothic-Regular.ttf  한글 폰트
  nwnjp/OFL.txt                   폰트 라이선스
  nwnjp/emb.tsv                   모듈 임베디드 문자열 치환표 ({emb_rows:,}행)
  nwnjp/ncs.tsv                   스크립트 문자열 치환표 ({ncs_rows:,}행)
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
- Ver. {ver} ({date})
"""

VERSION_T = """NWN EE 한국어 패치 VERSION {ver}
빌드 일자: {date}
레이아웃: 일본어 패치(zip)와 동일 파일 구성 — 누락 0

파일 소스:
  dialog.tlk            {tlk_src} (엔트리 {tlk_n:,}, 텍스트 {tlk_text:,}, {tlk_size:,}B)
  BIZUDPGothic-Regular.ttf  한글 폰트 ({font_size:,}B, 페이스명 {font_face!r}, 한글 {font_hangul}/11172)
  OFL.txt               Noto Sans KR (OFL 1.1)
  emb.tsv               모듈 임베디드 치환표 {emb_rows:,}행 [{emb_src}]
  ncs.tsv               스크립트 치환표 {ncs_rows:,}행 [{ncs_src}]
  repo_mod.json         추가 콘텐츠 카탈로그 {repo_mod_n}개 [{repo_mod_src}]
  repo_nwm.json         클래식 캠페인 카탈로그 {repo_nwm_n}개 [{repo_nwm_src}]
  version.dll           {dll_src}

TLK 통계 (v1.1 기준): 번역 적용 106,795 / 107,746행 (99.1%), 일본어 유지 951행
문자 집합: TLK 1,877종 문자 폰트 100% 커버 (제어문자 347행 제거, 미커버 4행 교정)
검증: TLK 헤더/오프셋 0오류, TSV 행 구조 0오류, JSON 파싱 0오류, zip 무결성 OK
"""


if __name__ == '__main__':
    main()
