#!/usr/bin/env python3
"""
make_workbooks.py — 사용자 번역 워크북 생성 (이중 모드: 샌드박스/포터블)

TSV 번역은 사용자가 직접 수행하기 위한 워크북을 준비한다.
- emb_kr.tsv / ncs_kr.tsv      : 원문(영어)\t대상(동일문자 매핑=영어) — 두 번째 열을 한국어로 편집
- emb_jp참고.tsv / ncs_jp참고.tsv : 원문 + 일본어 번역 참고용 (패치에 포함되지 않음)
- repo_mod_kr.json / repo_nwm_kr.json : JP 카탈로그 사본 — 사용자가 jp 텍스트 필드를 한국어로 편집
- fonts/OFL.txt                : 폰트 라이선스

경로 자동 감지 (build_kr_patch.py와 동일 규칙):
- 샌드박스: /home/z/my-project → 워크북은 download/nwn_kr_tools/에 생성
- 포터블: 패키지 폴더 → 워크북은 tools/에 생성
JP 원본: work/jp_patch/nwnjp/ 또는 jp/nwnjp/ 추출본, 없으면
         upload/NeverwinterNightsEE_JP.zip / 패키지 폴더의 zip에서 추출.

검증: 행 수 일치, 모든 행에 탭 1개 이상·대상 비어있지 않음, 개행 스타일 리포트
"""
import json, os, shutil, sys, tempfile, zipfile
from pathlib import Path

JP_ZIP_NAME = 'NeverwinterNightsEE_JP.zip'


def resolve_root():
    here = Path(__file__).resolve()
    pkg = here.parent.parent
    sandbox = Path('/home/z/my-project')
    is_canonical = here == sandbox / 'scripts' / 'make_workbooks.py'
    if here.parent.name == 'script' and not is_canonical \
            and (pkg / 'nwnjp' / 'dialog.tlk').exists():
        return pkg
    if (sandbox / 'upload' / JP_ZIP_NAME).exists() or (sandbox / 'download/nwn_kr_tools').exists():
        return sandbox
    return pkg


def first(*paths):
    for p in paths:
        if p and Path(p).exists():
            return Path(p)
    return None


def main():
    ROOT = resolve_root()
    TOOLS = ROOT / 'download/nwn_kr_tools' if (ROOT / 'download').is_dir() else ROOT / 'tools'
    JP_DIR = first(ROOT / 'work/jp_patch/nwnjp', ROOT / 'jp/nwnjp')
    JP_ZIP = first(ROOT / 'upload' / JP_ZIP_NAME, ROOT / JP_ZIP_NAME, ROOT / 'jp' / JP_ZIP_NAME)

    def jp_src(rel):
        if JP_DIR:
            p = JP_DIR / rel
            if p.exists():
                return p
        if JP_ZIP:
            with zipfile.ZipFile(JP_ZIP) as z:
                if rel not in z.namelist():
                    return None
                tmp = Path(tempfile.mkdtemp(prefix='jpext_'))
                z.extract(rel, tmp)
                return tmp / rel
        return None

    os.makedirs(TOOLS, exist_ok=True)
    stats = {}
    for base in ('emb', 'ncs'):
        jp = jp_src(f'nwnjp/{base}.tsv')
        if jp is None:
            sys.exit(f'[중단] JP 원본 {base}.tsv 없음 — JP zip 또는 jp/ 폴더 필요')
        raw = jp.read_bytes().decode('utf-8')
        had_cr = '\r\n' in raw
        eol = '\r\n' if had_cr else '\n'
        rows_jp = sum(1 for l in raw.split('\n') if l.rstrip('\r'))
        # 워크북(동일문자 매핑)
        out = []
        for line in raw.split('\n'):
            rawline = line[:-1] if line.endswith('\r') else line
            if not rawline:
                continue
            src = rawline.split('\t')[0]
            out.append(f'{src}\t{src}')
        dst = TOOLS / f'{base}_kr.tsv'
        dst.write_bytes(eol.join(out).encode('utf-8'))
        # 참고용(원문+일본어) — JP 파일 그대로 복사
        shutil.copy(jp, TOOLS / f'{base}_jp참고.tsv')
        # 검증: 행 수 + 탭/빈 대상
        n = bad = 0
        for line in eol.join(out).split('\n'):
            if not line:
                continue
            f = line.split('\t')
            if len(f) < 2 or not f[1]:
                bad += 1
            n += 1
        stats[base] = (rows_jp, n, bad, had_cr, dst.stat().st_size)

    # repo 카탈로그 사본
    for j in ('repo_mod', 'repo_nwm'):
        jp = jp_src(f'nwnjp/{j}.json')
        if jp is None:
            sys.exit(f'[중단] JP 원본 {j}.json 없음')
        shutil.copy(jp, TOOLS / f'{j}_kr.json')
        d = json.loads((TOOLS / f'{j}_kr.json').read_text(encoding='utf-8'))
        stats[j] = ('OK', f'modules+campaigns {len(d.get("modules", [])) + len(d.get("campaigns", []))}',
                    (TOOLS / f'{j}_kr.json').stat().st_size)

    # OFL — 패키지/샌드박스의 Noto OFL 우선, 없으면 JP 폰트 라이선스(경고)
    ofl = first(ROOT / 'work/font_dl/OFL.txt',
                ROOT / 'download/nwn_kr_patch/nwnjp/OFL.txt', ROOT / 'nwnjp/OFL.txt',
                jp_src('nwnjp/OFL.txt'))
    if ofl is None:
        sys.exit('[중단] OFL.txt 원본 없음')
    os.makedirs(TOOLS / 'fonts', exist_ok=True)
    shutil.copy(ofl, TOOLS / 'fonts/OFL.txt')
    if 'Open Font License' not in ofl.read_text(encoding='utf-8', errors='ignore'):
        print(f'  [경고] OFL.txt가 SIL Open Font License 형식이 아닌 듯함: {ofl}')

    for k, v in stats.items():
        print(f'{k}: {v}')
    print(f'워크북 생성 완료 → {TOOLS} (루트: {ROOT})')


if __name__ == '__main__':
    main()
