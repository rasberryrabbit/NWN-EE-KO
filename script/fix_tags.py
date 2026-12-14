import argparse
import re
from pathlib import Path

# <<...>>는 먼저 매칭해 무시하고, 단일 <...> 태그만 그룹(1)으로 추출
TAG_PATTERN = re.compile(r"<<[^>]*>>|(<[^>]*>)")


def read_tsv_strict_tab(file_path: str) -> list[list[str]]:
    rows: list[list[str]] = []
    with Path(file_path).open("r", encoding="utf-8", newline="") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            if line == "":
                continue
            rows.append(line.split("\t"))
    return rows


def extract_single_tags(text: str) -> list[str]:
    """<<...>>를 무시하고 단일 <...> 태그 목록만 순서대로 반환합니다."""
    return [m.group(1) for m in TAG_PATTERN.finditer(text) if m.group(1) is not None]


def sync_field2_tags(field1: str, field2: str) -> tuple[str, int, bool]:
    """
    <<...>>를 제외한 단일 <...> 태그 개수가 같으면 위치별로 비교해
    필드1의 태그에 맞춰 필드2의 태그만 교체합니다.

    반환값: (변환된_필드2, 교체된_태그_수, 개수_일치_여부)
    """
    tags1 = extract_single_tags(field1)
    tags2 = extract_single_tags(field2)

    if len(tags1) != len(tags2):
        return field2, 0, False

    if not tags2:
        return field2, 0, True

    replaced_count = 0
    idx = 0

    def _replace_match(match: re.Match[str]) -> str:
        nonlocal idx, replaced_count
        single_tag = match.group(1)
        if single_tag is None:
            # <<...>> 구간은 그대로 유지
            return match.group(0)

        t1 = tags1[idx]
        t2 = tags2[idx]
        idx += 1

        if t2 != t1:
            replaced_count += 1
            return t1
        return t2

    updated_field2 = TAG_PATTERN.sub(_replace_match, field2)
    return updated_field2, replaced_count, True


def build_mismatch_output_path(output_path: Path) -> Path:
    """출력 파일 경로(예: out.tsv) 기준으로 out_mismatch.tsv 경로를 생성합니다."""
    return output_path.with_name(f"{output_path.stem}_mismatch{output_path.suffix}")


def process_tsv(
    input_path: str, output_path: str = "output.tsv", report_mismatch: bool = False
) -> None:
    src = Path(input_path)
    dst = Path(output_path)
    mismatch_dst = build_mismatch_output_path(dst)
    rows = read_tsv_strict_tab(str(src))

    total_rows = 0
    modified_rows = 0
    total_replaced_tags = 0
    mismatched_count_rows = 0

    with dst.open("w", encoding="utf-8", newline="") as outfile, mismatch_dst.open(
        "w", encoding="utf-8", newline=""
    ) as mismatch_file:
        for line_num, row in enumerate(rows, start=1):
            total_rows += 1
            updated_row = list(row)
            while len(updated_row) < 2:
                updated_row.append("")

            field1 = updated_row[0]
            field2 = updated_row[1]

            new_field2, replaced_cnt, same_count = sync_field2_tags(field1, field2)
            rendered_row = "\t".join(updated_row) + "\n"

            if not same_count:
                mismatched_count_rows += 1
                mismatch_file.write(rendered_row)
                if report_mismatch:
                    print(
                        f"[개수 불일치] {line_num}행: "
                        f"필드1 {len(extract_single_tags(field1))}개 vs "
                        f"필드2 {len(extract_single_tags(field2))}개"
                    )
            elif replaced_cnt > 0:
                modified_rows += 1
                total_replaced_tags += replaced_cnt
                updated_row[1] = new_field2
                rendered_row = "\t".join(updated_row) + "\n"

            outfile.write(rendered_row)

    print(f"처리 완료: 총 {total_rows}행")
    print(f"필드2 태그 교체 행: {modified_rows}행 (총 {total_replaced_tags}개 태그 변경)")
    print(f"미매칭(태그 개수 불일치) 행: {mismatched_count_rows}행 -> '{mismatch_dst}'")
    print(f"결과 저장 위치: {dst}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="<<...>>를 무시하고 단일 <> 태그 개수가 같을 때 필드2의 <> 태그만 필드1 기준으로 수정하며, 미매칭 행은 _mismatch 파일에 저장합니다."
    )
    parser.add_argument("input_tsv", help="입력 TSV 파일 경로")
    parser.add_argument(
        "-o",
        "--output",
        default="output.tsv",
        help="출력 TSV 파일 경로 (기본값: output.tsv -> 미매칭 파일: output_mismatch.tsv)",
    )
    parser.add_argument(
        "--report-mismatch",
        action="store_true",
        help="단일 <> 태그 개수가 다른 행을 터미널에도 표시합니다.",
    )

    args = parser.parse_args()
    process_tsv(args.input_tsv, args.output, args.report_mismatch)


if __name__ == "__main__":
    main()