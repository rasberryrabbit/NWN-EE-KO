#!/usr/bin/env python3
"""격조사 제거 단어를 정렬하고 인접 단어 간 자모 유사도를 측정 및 필터링하는 스크립트."""

from __future__ import annotations

import argparse
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
import re
import sys
from typing import Callable

try:
    from rapidfuzz.distance import Indel as _RapidIndel
    from rapidfuzz.distance import Levenshtein as _RapidLevenshtein

    HAS_RAPIDFUZZ = True
except ImportError:
    _RapidIndel = None
    _RapidLevenshtein = None
    HAS_RAPIDFUZZ = False

CHOSUNG = [
    "ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ",
    "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
]

JUNGSUNG = [
    "ㅏ", "ㅐ", "ㅑ", "ㅒ", "ㅓ", "ㅔ", "ㅕ", "ㅖ", "ㅗ", "ㅘ",
    "ㅙ", "ㅚ", "ㅛ", "ㅜ", "ㅝ", "ㅞ", "ㅟ", "ㅠ", "ㅡ", "ㅢ", "ㅣ",
]

JONGSUNG = [
    "", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ",
    "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ", "ㅅ",
    "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
]

# 긴 조사부터 먼저 매칭되도록 길이 내림차순 정렬 ("에서", "와" 포함)
CASE_PARTICLES = sorted(
    [
        "에서", "에게", "한테", "으로", "이랑",
        "은", "는", "이", "가", "을", "를",
        "에", "께", "로", "의", "도", "만",
        "와", "과", "랑",
    ],
    key=len,
    reverse=True,
)

HANGUL_WORD_PATTERN = re.compile(r"[가-힣]+")


def decompose_hangul(text: str) -> str:
    """한글 음절 문자열을 초성·중성·종성 자모 문자열로 분해합니다."""
    jamos: list[str] = []
    for ch in text:
        code = ord(ch) - 0xAC00
        if 0 <= code <= 11171:
            cho = code // (21 * 28)
            jung = (code % (21 * 28)) // 28
            jong = code % 28
            jamos.append(CHOSUNG[cho])
            jamos.append(JUNGSUNG[jung])
            if JONGSUNG[jong]:
                jamos.append(JONGSUNG[jong])
        else:
            jamos.append(ch)
    return "".join(jamos)


def match_case_particle(word: str, min_stem_len: int) -> tuple[str, str] | None:
    """단어 끝의 격조사/보조사를 찾아 (격조사를 뺀 어간, 격조사)를 반환합니다."""
    for particle in CASE_PARTICLES:
        if word.endswith(particle):
            stem = word[: -len(particle)]
            if len(stem) >= min_stem_len:
                return stem, particle
    return None


def extract_stems_without_particle(
    text: str,
    min_stem_len: int,
    allowed_particles: set[str] | None = None,
) -> list[tuple[str, str, str]]:
    """
    텍스트에서 격조사 결합 단어를 찾고 격조사를 제거한 어간 목록을 반환합니다.
    반환 튜플: (어간, 원본_단어, 제거된_격조사)
    """
    extracted: list[tuple[str, str, str]] = []
    for word in HANGUL_WORD_PATTERN.findall(text):
        matched = match_case_particle(word, min_stem_len=min_stem_len)
        if matched is None:
            continue
        stem, particle = matched
        if allowed_particles is not None and particle not in allowed_particles:
            continue
        extracted.append((stem, word, particle))
    return extracted


def resolve_similarity_scorer(
    requested_engine: str, metric: str
) -> tuple[str, Callable[[str, str], float]]:
    """유사도 계산 엔진과 지표를 결정합니다 (rapidfuzz 우선, 미설치 시 difflib 폴백)."""
    if requested_engine == "rapidfuzz" and not HAS_RAPIDFUZZ:
        raise RuntimeError(
            "rapidfuzz가 설치되어 있지 않습니다. 'pip install rapidfuzz'로 설치하거나 "
            "--similarity-engine auto(또는 difflib)를 사용하세요."
        )

    use_rapidfuzz = requested_engine in {"auto", "rapidfuzz"} and HAS_RAPIDFUZZ
    if use_rapidfuzz:
        if metric == "levenshtein" and _RapidLevenshtein is not None:
            return "rapidfuzz", lambda a, b: float(
                _RapidLevenshtein.normalized_similarity(a, b)
            )
        if _RapidIndel is not None:
            return "rapidfuzz", lambda a, b: float(
                _RapidIndel.normalized_similarity(a, b)
            )

    return "difflib", lambda a, b: float(SequenceMatcher(None, a, b).ratio())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="격조사를 제거한 단어를 정렬하고 인접 단어 간 자모 유사도를 측정 및 필터링합니다."
    )
    parser.add_argument("file_path", type=Path, help="읽을 텍스트 파일 경로")
    parser.add_argument(
        "--min-stem-len",
        type=int,
        default=1,
        help="격조사를 뺀 어간의 최소 글자 수 (기본값: 1, '집에서'->'집', '나와'->'나' 포함)",
    )
    parser.add_argument(
        "--particles",
        type=str,
        default="",
        help="특정 격조사 결합 단어만 대상으로 할 때 쉼표로 구분해 지정 (예: 와,에서,은,는,이,가,을,를)",
    )
    parser.add_argument(
        "--keep-duplicates",
        action="store_true",
        help="중복 어간을 제거하지 않고 등장 순서대로 모두 포함합니다 (기본값: 고유 어간만 사용).",
    )
    parser.add_argument(
        "--sort-by",
        choices=["jamo", "alpha", "count", "order"],
        default="jamo",
        help="정렬 기준: jamo(자모순, 기본값), alpha(가나다순), count(빈도순), order(등장순)",
    )
    parser.add_argument(
        "--similarity-engine",
        choices=["auto", "rapidfuzz", "difflib"],
        default="auto",
        help="유사도 엔진: auto(rapidfuzz 우선 후 difflib 폴백, 기본값), rapidfuzz, difflib",
    )
    parser.add_argument(
        "--metric",
        choices=["indel", "levenshtein"],
        default="indel",
        help="유사도 지표: indel(기본값) 또는 levenshtein",
    )
    parser.add_argument(
        "--min-similarity",
        type=float,
        default=0.0,
        help="1차 출력할 인접 단어 쌍의 최소 유사도 임계값 (0.0 ~ 1.0, 기본값: 0.0)",
    )
    parser.add_argument(
        "--filter-adjacent",
        action="store_true",
        help="측정된 인접 유사도 결과 중 --adjacent-threshold 이상인 자소/단어 쌍만 필터링해 표시합니다.",
    )
    parser.add_argument(
        "--adjacent-threshold",
        type=float,
        default=0.7,
        help="인접 유사도 2차 필터링 기준값 (0.0 ~ 1.0, 기본값: 0.7)",
    )
    parser.add_argument(
        "--show-original",
        action="store_true",
        help="각 단어의 원본 결합 형태와 제거된 격조사를 함께 표시합니다.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="1차 인접 단어 유사도 결과를 저장할 파일 경로",
    )
    parser.add_argument(
        "--filtered-output",
        type=Path,
        default=None,
        help="2차 필터링된 인접 유사도 결과를 저장할 파일 경로",
    )
    parser.add_argument(
        "--encoding",
        default="utf-8",
        help="파일 인코딩 (기본값: utf-8)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if not args.file_path.exists() or not args.file_path.is_file():
        print(f"오류: 파일을 찾을 수 없습니다 -> {args.file_path}", file=sys.stderr)
        return 1

    if args.min_stem_len < 1:
        print("오류: --min-stem-len 값은 1 이상이어야 합니다.", file=sys.stderr)
        return 1

    if not 0.0 <= args.min_similarity <= 1.0:
        print("오류: --min-similarity 값은 0.0 이상 1.0 이하여야 합니다.", file=sys.stderr)
        return 1

    if not 0.0 <= args.adjacent_threshold <= 1.0:
        print("오류: --adjacent-threshold 값은 0.0 이상 1.0 이하여야 합니다.", file=sys.stderr)
        return 1

    try:
        active_engine, scorer = resolve_similarity_scorer(
            requested_engine=args.similarity_engine, metric=args.metric
        )
    except RuntimeError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1

    allowed_particles: set[str] | None = None
    if args.particles.strip():
        allowed_particles = {p.strip() for p in args.particles.split(",") if p.strip()}

    text = args.file_path.read_text(encoding=args.encoding)
    matches = extract_stems_without_particle(
        text=text,
        min_stem_len=args.min_stem_len,
        allowed_particles=allowed_particles,
    )

    counts: Counter[str] = Counter(stem for stem, _, _ in matches)
    sources_by_stem: dict[str, list[str]] = {}
    first_index: dict[str, int] = {}
    ordered_stems: list[str] = []

    for idx, (stem, orig_word, particle) in enumerate(matches):
        if stem not in first_index:
            first_index[stem] = idx
        sources_by_stem.setdefault(stem, [])
        tag = f"{orig_word}(+{particle})"
        if tag not in sources_by_stem[stem]:
            sources_by_stem[stem].append(tag)

        if args.keep_duplicates:
            ordered_stems.append(stem)
        elif stem not in ordered_stems:
            ordered_stems.append(stem)

    jamo_cache: dict[str, str] = {s: decompose_hangul(s) for s in set(ordered_stems)}

    if args.sort_by == "jamo":
        ordered_stems.sort(key=lambda s: (jamo_cache[s], s, first_index[s]))
    elif args.sort_by == "alpha":
        ordered_stems.sort(key=lambda s: (s, first_index[s]))
    elif args.sort_by == "count":
        ordered_stems.sort(key=lambda s: (-counts[s], jamo_cache[s], s))

    engine_label = f"{active_engine} ({args.metric})"
    if args.similarity_engine == "auto" and not HAS_RAPIDFUZZ:
        engine_label += " [rapidfuzz 미설치 폴백]"

    print(f"파일: {args.file_path} | 엔진: {engine_label}")
    print(
        f"필터링 단어 수: {len(ordered_stems)}개 "
        f"(전체 매칭 {len(matches)}건, 고유 어간 {len(counts)}개) | "
        f"정렬: {args.sort_by}"
    )

    if args.show_original and ordered_stems:
        print("\n[정렬된 필터 단어 목록]")
        for i, stem in enumerate(ordered_stems, start=1):
            orig_desc = ", ".join(sources_by_stem[stem])
            print(
                f"  {i:3d}. {stem} ({counts[stem]}회) | "
                f"자모: [{jamo_cache[stem]}] | 원본: {orig_desc}"
            )

    adjacent_count = max(0, len(ordered_stems) - 1)
    all_lines: list[str] = []
    filtered_lines: list[str] = []
    filtered_jamos: list[str] = []

    print(
        f"\n[인접 단어 자모 유사도 (총 {adjacent_count}개 인접 쌍, "
        f"표시 기준 >= {args.min_similarity:.2f})]"
    )
    for i in range(adjacent_count):
        w1 = ordered_stems[i]
        w2 = ordered_stems[i + 1]
        j1 = jamo_cache[w1]
        j2 = jamo_cache[w2]
        sim = scorer(j1, j2)

        if sim >= args.min_similarity:
            line = (
                f"  {len(all_lines) + 1:3d}. [{i + 1}↔{i + 2}] {w1} <-> {w2} | "
                f"유사도: {sim:.4f} | 자모: [{j1}] vs [{j2}]"
            )
            print(line)
            all_lines.append(line)

        if args.filter_adjacent and sim >= args.adjacent_threshold:
            f_line = (
                f"  {len(filtered_lines) + 1:3d}. [{i + 1}↔{i + 2}] {w1} <-> {w2} | "
                f"유사도: {sim:.4f} | 자모: [{j1}] vs [{j2}]"
            )
            filtered_lines.append(f_line)
            filtered_jamos.append(f"{j1} <-> {j2} ({sim:.4f})")

    if not all_lines:
        print("  조건에 맞는 인접 단어 유사도 쌍이 없습니다.")

    if args.filter_adjacent:
        print(
            f"\n[2차 필터링: 인접 유사도 >= {args.adjacent_threshold:.2f} "
            f"({len(filtered_lines)}건)]"
        )
        if filtered_lines:
            for f_line in filtered_lines:
                print(f_line)
            print("\n[필터링된 자소 쌍 목록]")
            for idx, j_pair in enumerate(filtered_jamos, start=1):
                print(f"  {idx:3d}. {j_pair}")
        else:
            print(
                f"  인접 유사도 {args.adjacent_threshold:.2f} 이상인 자소/단어 쌍이 없습니다."
            )

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "\n".join(all_lines) + ("\n" if all_lines else ""),
            encoding=args.encoding,
        )
        print(f"\n1차 결과 저장 완료: {args.output}")

    if args.filtered_output is not None:
        args.filtered_output.parent.mkdir(parents=True, exist_ok=True)
        args.filtered_output.write_text(
            "\n".join(filtered_lines) + ("\n" if filtered_lines else ""),
            encoding=args.encoding,
        )
        print(f"2차 필터링 결과 저장 완료: {args.filtered_output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
