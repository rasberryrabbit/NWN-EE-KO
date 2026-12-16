#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tlk_tsv.py — NWN EE TLK V3.0 ↔ TSV 상호 변환 도구

TLK V3.0 규격 (실측: dialog_kr.tlk / JP 원본 dialog.tlk 기준)
  헤더 20B : sig(8)='TLK V3.0' | unknown(4) | strref 수(u32)@12 | 문자열 데이터 오프셋(u32)@16
  엔트리 40B×n @20 :
    flags(u32)  bit0=텍스트, bit1=사운드, bit2=사운드길이 (실측상 비표준 값도 존재 → 원본 보존)
    sound resref(16B, NUL 패딩) | volume(u32) | pitch(u32)
    문자열 오프셋(u32, 데이터 오프셋 기준 상대) | 문자열 길이(u32, NUL 미포함 UTF-8 바이트 수)
    사운드 길이(f32, 초)
  문자열 : 데이터 오프셋 위치부터 strref 순서대로 백투백 저장(NUL 종료 없음)
  참고: dataoff는 항상 20 + n*40 (실측 112,228 엔트리 → 4,489,140 일치)

TSV 형식 (탭 구분, UTF-8)
  strref  flags  sound  snd_len  volume  pitch  text
  - 실제 개행/탭/CR만 이스케이프: 실제 개행→'\n', 실제 탭→'\t', 실제 CR→'\r'
    (문자열 안의 '\n' 원문 등 백슬래시 시퀀스는 그대로 유지)
  - snd_len은 float32 비트 왕복 보존을 위해 repr 형식(예: 1.0420000553131104, 0.0)
  - strref 건너뜀(sparse) 허용 — 누락 번호는 빈 엔트리로 생성
  - volume/pitch 열은 생략 가능(없으면 0), flags 열 생략 시 내용에서 재계산

사용법
  python tlk_tsv.py tlk2tsv <in.tlk> <out.tsv> [--enc utf-8]
  python tlk_tsv.py tsv2tlk <in.tsv> <out.tlk> [--base <ref.tlk>] [--fix-flags] [--enc utf-8]
      텍스트 열 자동 감지: 'text' → 'ko' → 'jp' → 마지막 열 (기존 6열 워크플로 TSV 무지원 아님)
      --base    : 참조 TLK의 헤더 unknown 필드 + TSV에 없는 strref를 원본 값으로 채움
                  (예: 107,746행 TSV로 112,228엔트리 TLK 재조립)
      --fix-flags : flags를 텍스트/사운드/사운드길이 유무에서 재계산(내용 편집 후 사용).
                    기본은 TSV 값 보존 — 원본 TLK의 비표준 flags까지 그대로 유지.
  python tlk_tsv.py verify <a.tlk> <b.tlk>     # 엔트리 단위 비교 + sha256
  python tlk_tsv.py roundtrip <in.tlk> [--keep]  # tlk→tsv→tlk 자기검증(임시파일 자동 삭제)
"""
import argparse, hashlib, os, struct, sys, tempfile

SIG = b'TLK V3.0'
HDR = 20
ENTRY = 40


def err(msg):
    print(f'오류: {msg}', file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------- TLK 읽기/쓰기
def read_tlk(path, enc='utf-8'):
    d = open(path, 'rb').read()
    if len(d) < HDR or d[:8] != SIG:
        err(f'{path}: TLK V3.0 시그니처가 아님 ({d[:8]!r})')
    n = int.from_bytes(d[12:16], 'little')
    dataoff = int.from_bytes(d[16:20], 'little')
    if dataoff != HDR + n * ENTRY:
        print(f'경고: {path}: dataoff {dataoff:,} != 20+{n:,}*40 — 비표준 레이아웃',
              file=sys.stderr)
    if len(d) < dataoff:
        err(f'{path}: 헤더의 데이터 오프셋이 파일 크기보다 큼')
    entries = []
    for i in range(n):
        b = HDR + i * ENTRY
        flags, resref, vol, pitch, soff, slen = struct.unpack_from('<I16sIIII', d, b)
        (sndlen,) = struct.unpack_from('<f', d, b + 36)
        sb = d[dataoff + soff: dataoff + soff + slen]
        if len(sb) != slen:
            err(f'{path}: strref {i} 문자열이 파일 범위를 벗어남 (off {soff}, len {slen})')
        try:
            text = sb.decode(enc)
        except UnicodeDecodeError as e:
            err(f'{path}: strref {i} 텍스트 디코딩 실패({enc}): {e}')
        # resref는 ASCII가 정석이지만 바이트 보존을 위해 latin-1 왕복
        entries.append({'flags': flags, 'sound': resref.decode('latin-1').rstrip('\x00'),
                        'volume': vol, 'pitch': pitch, 'snd_len': sndlen, 'text': text})
    return d[8:12], entries


def write_tlk(path, entries, unknown=b'\x00\x00\x00\x00', enc='utf-8'):
    n = len(entries)
    blob = bytearray()
    recs = bytearray()
    for i, e in enumerate(entries):
        try:
            tb = e['text'].encode(enc)
        except UnicodeEncodeError as ex:
            err(f'strref {i}: 텍스트 인코딩 실패({enc}): {ex}')
        ref = e['sound']
        try:
            rb = ref.encode('latin-1')
        except UnicodeEncodeError:
            err(f'strref {i}: 사운드 resref가 latin-1 범위 밖: {ref!r}')
        if len(rb) > 16:
            err(f'strref {i}: 사운드 resref 16바이트 초과: {ref!r}')
        soff = len(blob) if tb else 0   # 관례(실측): 빈 문자열은 soff=0, 아니면 누적 오프셋
        blob += tb
        recs += struct.pack('<I16sIIII', e['flags'], rb.ljust(16, b'\x00'),
                            e['volume'], e['pitch'], soff, len(tb))
        recs += struct.pack('<f', e['snd_len'])
    with open(path, 'wb') as w:
        w.write(SIG + unknown + struct.pack('<II', n, HDR + n * ENTRY) + bytes(recs) + blob)


# ---------------------------------------------------------------- 이스케이프
def esc(s):
    """실제 줄바꿈(\n), 캐리지리턴(\r), 탭(\t)만 이스케이프하고 백슬래시 원문은 유지."""
    return (s.replace('\t', '\\t')
             .replace('\n', '\\n')
             .replace('\r', '\\r'))


def unesc(s):
    """이스케이프된 \n, \t, \r 제어 시퀀스만 복원하고 기존 백슬래시 원문은 그대로 둠."""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s) and s[i + 1] in 'ntr':
            out.append({'n': '\n', 't': '\t', 'r': '\r'}[s[i + 1]])
            i += 2
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def canonical_flags(e):
    """내용에서 flags 재계산: bit0 텍스트, bit1 사운드, bit2 사운드길이."""
    return ((1 if e['text'] else 0) | (2 if e['sound'] else 0)
            | (4 if e['snd_len'] else 0))


# ---------------------------------------------------------------- 하위 명령
def cmd_tlk2tsv(a):
    _, entries = read_tlk(a.tlk, a.enc)
    with open(a.tsv, 'w', encoding='utf-8', newline='') as w:
        w.write('strref\tflags\tsound\tsnd_len\tvolume\tpitch\ttext\n')
        for i, e in enumerate(entries):
            w.write('\t'.join((str(i), str(e['flags']), e['sound'],
                               repr(e['snd_len']), str(e['volume']), str(e['pitch']),
                               esc(e['text']))) + '\n')
    print(f'{a.tsv}: {len(entries):,}행 변환 완료 (enc={a.enc})')


def read_tsv(path):
    lines = open(path, encoding='utf-8', newline='').read().split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    hdr = lines[0].split('\t')
    cols = {name: k for k, name in enumerate(hdr)}

    def col(name, default=None):
        if name in cols:
            return cols[name]
        return default

    c_ref = col('strref', 0)
    c_fl = col('flags', 1 if len(hdr) > 1 else None)
    c_snd = col('sound', 2 if len(hdr) > 2 else None)
    c_len = col('snd_len', 3 if len(hdr) > 3 else None)
    c_vol, c_pitch = col('volume'), col('pitch')
    tcol = next((cols[c] for c in ('text', 'ko', 'jp') if c in cols), len(hdr) - 1)
    print(f'텍스트 열: \'{hdr[tcol]}\' (자동 감지)')

    rows = []
    for ln, line in enumerate(lines[1:], start=2):
        if line.endswith('\r'):
            line = line[:-1]
        f_ = line.split('\t')

        def _int(val, what, ln=ln):
            try:
                return int(val)
            except ValueError:
                err(f'{path}:{ln}행: {what}이(가) 정수가 아님: {val!r}')

        try:
            ref = int(f_[c_ref])
        except (ValueError, IndexError):
            err(f'{path}:{ln}행: strref가 정수가 아님: {line[:60]!r}')
        flags = None
        if c_fl is not None and len(f_) > c_fl and f_[c_fl] != '':
            flags = _int(f_[c_fl], 'flags')
        snd = f_[c_snd] if c_snd is not None and len(f_) > c_snd else ''
        snd_len = 0.0
        if c_len is not None and len(f_) > c_len and f_[c_len] != '':
            try:
                snd_len = float(f_[c_len])
            except ValueError:
                err(f'{path}:{ln}행: snd_len이 실수가 아님: {f_[c_len]!r}')
        vol = _int(f_[c_vol], 'volume') if c_vol is not None and len(f_) > c_vol and f_[c_vol] else 0
        pitch = _int(f_[c_pitch], 'pitch') if c_pitch is not None and len(f_) > c_pitch and f_[c_pitch] else 0
        rows.append({'strref': ref, 'flags': flags, 'sound': snd, 'snd_len': snd_len,
                     'volume': vol, 'pitch': pitch,
                     'text': unesc(f_[tcol]) if tcol < len(f_) else ''})
    seen = set()
    for r in rows:
        if r['strref'] in seen:
            err(f'{path}: strref {r["strref"]} 중복')
        seen.add(r['strref'])
    return rows


def cmd_tsv2tlk(a):
    rows = read_tsv(a.tsv)
    enc = a.enc
    if a.base:
        unknown, base = read_tlk(a.base, enc)
        n = max(len(base), max((r['strref'] for r in rows), default=-1) + 1)
        entries = [dict(e, strref=i) for i, e in enumerate(base)]
        entries += [{'flags': 0, 'sound': '', 'volume': 0, 'pitch': 0,
                     'snd_len': 0.0, 'text': '', 'strref': i}
                    for i in range(len(base), n)]
        print(f'--base {a.base}: {len(base):,}엔트리 기준, 최종 {n:,}엔트리')
    else:
        unknown = b'\x00\x00\x00\x00'
        n = max((r['strref'] for r in rows), default=-1) + 1
        entries = [{'flags': 0, 'sound': '', 'volume': 0, 'pitch': 0,
                    'snd_len': 0.0, 'text': '', 'strref': i} for i in range(n)]
    hint = read_tsv_cols_hint(a.tsv)
    kept = 0
    for r in rows:
        e = entries[r['strref']]
        # 워크플로 관례: --base 사용 시 텍스트 빈 칸 = "번역 없음, base 원문 유지"
        # (dialog_kr.tsv의 빈 ko 칸 951행이 TLK에서 원문 유지된 것과 동일 규칙)
        if a.base and r['text'] == '':
            kept += 1
            continue
        b_len = e['snd_len']
        e['text'] = r['text']
        if a.base and f'{b_len:.2f}' == f'{r["snd_len"]:.2f}':
            pass  # %.2f 반올림 동치 → base의 float32 정밀값 유지(워크플로 TSV의 snd_len은 %.2f)
        else:
            e['snd_len'] = r['snd_len']
        if 'sound' in hint:                      # sound 열이 있으면 TSV 값이 우선
            e['sound'] = r['sound']
        if 'volume' in hint:
            e['volume'] = r['volume']
        if 'pitch' in hint:
            e['pitch'] = r['pitch']
        if a.fix_flags or r['flags'] is None:
            e['flags'] = canonical_flags(e)
        else:
            e['flags'] = r['flags']
    if a.base and kept:
        print(f'빈 텍스트 행 {kept:,}개는 base 원문 유지')
    try:
        write_tlk(a.tlk, entries, unknown, enc)
    except (KeyError, IndexError) as ex:
        err(f'TLK 작성 실패: {ex}')
    print(f'{a.tlk}: {n:,}엔트리 작성 완료 (enc={enc})')


_COLS_CACHE = {}


def read_tsv_cols_hint(path):
    if path not in _COLS_CACHE:
        hdr = open(path, encoding='utf-8', newline='').readline().rstrip('\r\n').split('\t')
        _COLS_CACHE[path] = set(hdr)
    return _COLS_CACHE[path]


def cmp_tlk(pa, pb):
    ua, ea = read_tlk(pa)
    ub, eb = read_tlk(pb)
    diffs = []
    if len(ea) != len(eb):
        diffs.append(('엔트리 수', f'{len(ea):,}', f'{len(eb):,}'))
    for i in range(min(len(ea), len(eb))):
        x, y = ea[i], eb[i]
        for k in ('flags', 'sound', 'volume', 'pitch', 'snd_len', 'text'):
            if x[k] != y[k]:
                diffs.append((f'strref {i}.{k}', x[k], y[k]))
                if len(diffs) > 5000:
                    break
    sha = (hashlib.sha256(open(pa, 'rb').read()).hexdigest(),
           hashlib.sha256(open(pb, 'rb').read()).hexdigest())
    return len(ea), len(eb), diffs, sha


def cmd_verify(a):
    na, nb, diffs, (sa, sb) = cmp_tlk(a.a, a.b)
    print(f'엔트리 수: {na:,} vs {nb:,} / sha256 동일: {sa == sb}')
    if diffs:
        print(f'차이: {len(diffs):,}건')
        for d in diffs[:10]:
            print(f'  {d[0]}: {str(d[1])[:50]!r} vs {str(d[2])[:50]!r}')
        sys.exit(1)
    print('verify 통과 ✓ (내용 완전 일치)')


def cmd_roundtrip(a):
    tmp = os.path.dirname(os.path.abspath(a.tlk)) or '.'
    fd, tsv = tempfile.mkstemp(prefix='tlk_tsv_', suffix='.tsv', dir=tmp)
    os.close(fd)
    fd2, tlk2 = tempfile.mkstemp(prefix='tlk_tsv_', suffix='.tlk', dir=tmp)
    os.close(fd2)
    try:
        ns = argparse.Namespace(tlk=a.tlk, tsv=tsv, enc=a.enc)
        cmd_tlk2tsv(ns)
        ns2 = argparse.Namespace(tsv=tsv, tlk=tlk2, base=None, fix_flags=False, enc=a.enc)
        cmd_tsv2tlk(ns2)
        na, nb, diffs, (sa, sb) = cmp_tlk(a.tlk, tlk2)
        ok = not diffs
        print(f'\n[roundtrip] {a.tlk}')
        print(f'  엔트리: {na:,} → {nb:,} / 내용 일치: {ok} / 바이트 동일: {sa == sb}')
        if not ok:
            print(f'  차이 {len(diffs):,}건:')
            for d in diffs[:10]:
                print(f'    {d[0]}: {str(d[1])[:50]!r} vs {str(d[2])[:50]!r}')
            sys.exit(1)
        print('  roundtrip 통과 ✓ (무손실)')
    finally:
        if not a.keep:
            for p in (tsv, tlk2):
                if os.path.exists(p):
                    os.remove(p)


def main():
    ap = argparse.ArgumentParser(description='NWN EE TLK ↔ TSV 상호 변환 (무손실 라운드트립)',
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('사용법')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('tlk2tsv', help='TLK → TSV 변환')
    p.add_argument('tlk'); p.add_argument('tsv'); p.add_argument('--enc', default='utf-8')
    p.set_defaults(fn=cmd_tlk2tsv)

    p = sub.add_parser('tsv2tlk', help='TSV → TLK 변환')
    p.add_argument('tsv'); p.add_argument('tlk')
    p.add_argument('--base', help='참조 TLK: 없는 strref는 원본 값 유지, unknown 필드 복사')
    p.add_argument('--fix-flags', action='store_true',
                   help='flags를 내용(텍스트/사운드/사운드길이)에서 재계산')
    p.add_argument('--enc', default='utf-8')
    p.set_defaults(fn=cmd_tsv2tlk)

    p = sub.add_parser('verify', help='TLK 두 개를 엔트리 단위로 비교')
    p.add_argument('a'); p.add_argument('b')
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser('roundtrip', help='tlk→tsv→tlk 자기검증 (무손실 확인)')
    p.add_argument('tlk'); p.add_argument('--enc', default='utf-8')
    p.add_argument('--keep', action='store_true', help='임시 TSV/TLK 삭제 안 함')
    p.set_defaults(fn=cmd_roundtrip)

    a = ap.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()