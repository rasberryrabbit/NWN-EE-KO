import argparse
import csv
from pathlib import Path


def extract_non_empty_nth_field(
    input_path: str, output_path: str, field_index: int
) -> None:
    if field_index < 1:
        raise ValueError("필드 번호(n)는 1 이상의 정수여야 합니다.")

    src = Path(input_path)
    dst = Path(output_path)
    zero_based_idx = field_index - 1

    with src.open("r", encoding="utf-8", newline="") as infile, dst.open(
        "w", encoding="utf-8", newline=""
    ) as outfile:
        reader = csv.reader(infile, delimiter="\t")
        writer = csv.writer(outfile, delimiter="\t", lineterminator="\n")

        for row in reader:
            if not row or len(row) <= zero_based_idx:
                continue

            nth_value = row[zero_based_idx]

            # n번째 필드가 비어 있거나 줄바꿈/공백만 있는 경우 건너뜀
            if nth_value == "" or nth_value.strip() == "":
                continue

            writer.writerow([nth_value, ""])


def main() -> None:
    parser = argparse.ArgumentParser(
        description="TSV 파일에서 비어 있지 않은 n번째 필드와 빈 필드를 추출합니다."
    )
    parser.add_argument("input_tsv", help="읽을 원본 TSV 파일 경로")
    parser.add_argument("field_num", type=int, help="추출할 필드 번호 (1부터 시작)")
    parser.add_argument(
        "-o",
        "--output",
        default="output.tsv",
        help="저장할 출력 TSV 파일 경로 (기본값: output.tsv)",
    )

    args = parser.parse_args()
    extract_non_empty_nth_field(args.input_tsv, args.output, args.field_num)


if __name__ == "__main__":
    main()