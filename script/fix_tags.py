import argparse
import csv
import re
from pathlib import Path

TAG_PATTERN = re.compile(r"<[^>]*>")


def replace_tags_in_order(field1: str, field2: str) -> tuple[str, bool]:
    tags1 = TAG_PATTERN.findall(field1)
    tags2 = TAG_PATTERN.findall(field2)

    if len(tags1) != len(tags2):
        return field1, False

    if not tags1:
        return field1, True

    tag_iter = iter(tags2)
    replaced = TAG_PATTERN.sub(lambda _: next(tag_iter), field1)
    return replaced, True


def process_tsv_tags(
    input_path: str, output_path: str, report_mismatch: bool = False
) -> None:
    src = Path(input_path)
    dst = Path(output_path)

    with src.open("r", encoding="utf-8", newline="") as infile, dst.open(
        "w", encoding="utf-8", newline=""
    ) as outfile:
        reader = csv.reader(infile, delimiter="\t")

        for line_num, row in enumerate(reader, start=1):
            if not row:
                continue

            updated_row = list(row)
            while len(updated_row) < 2:
                updated_row.append("")

            field1 = updated_row[0]
            field2 = updated_row[1]

            replaced_field1, matched = replace_tags_in_order(field1, field2)
            updated_row[0] = replaced_field1

            if not matched and report_mismatch:
                print(
                    f"[불일치 - 미치환] {line_num}행: "
                    f"필드1 태그 {len(TAG_PATTERN.findall(field1))}개 != "
                    f"필드2 태그 {len(TAG_PATTERN.findall(field2))}개"
                )

            outfile.write("\t".join(updated_row) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="필드1과 필드2의 <> 태그 개수가 같으면 필드1의 태그를 필드2의 태그로 순서대로 치환합니다."
    )
    parser.add_argument("input_tsv", help="처리할 TSV 파일 경로")
    parser.add_argument(
        "-o",
        "--output",
        default="output.tsv",
        help="저장할 출력 TSV 파일 경로 (기본값: output.tsv)",
    )
    parser.add_argument(
        "--report-mismatch",
        action="store_true",
        help="태그 개수가 달라 치환하지 못한 행을 터미널에 출력합니다.",
    )

    args = parser.parse_args()
    process_tsv_tags(args.input_tsv, args.output, args.report_mismatch)


if __name__ == "__main__":
    main()