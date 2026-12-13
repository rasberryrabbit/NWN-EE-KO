import argparse
import re
from pathlib import Path

# 히라가나, 가타카나, 가타카나 확장, 반각 가타카나 범위
JP_KANA_PATTERN = re.compile(r"[\u3040-\u309F\u30A0-\u30FF\u31F0-\u31FF\uFF65-\uFF9F]")


def has_japanese_kana(text: str) -> bool:
    return bool(JP_KANA_PATTERN.search(text))


def extract_jp_field_with_empty(
    input_path: str, field_num: int, output_path: str = "output.tsv"
) -> None:
    if field_num < 1:
        raise ValueError("필드 번호(n)는 1 이상의 정수여야 합니다.")

    field_idx = field_num - 1
    src = Path(input_path)
    dst = Path(output_path)
    matched_count = 0

    with src.open("r", encoding="utf-8", newline="") as infile, dst.open(
        "w", encoding="utf-8", newline=""
    ) as outfile:
        for line_num, raw_line in enumerate(infile, start=1):
            line = raw_line.rstrip("\r\n")
            if line == "":
                continue

            fields = line.split("\t")
            target_val = fields[field_idx] if len(fields) > field_idx else ""

            if has_japanese_kana(target_val):
                matched_count += 1
                out_line = "\t".join([target_val, ""])
                outfile.write(out_line + "\n")
                print(f"[{line_num}행] {target_val}")

    print(
        f"\n총 {matched_count}개 행을 '{dst}'에 '{field_num}번째 필드 + 빈 필드' 형식으로 저장했습니다."
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="TSV 파일의 n번째 필드에 일본어 자소가 있는 행을 찾아 (n번째 필드 + 빈 필드) 형식으로 출력 파일을 생성합니다."
    )
    parser.add_argument("input_tsv", help="검사할 TSV 파일 경로")
    parser.add_argument("field_num", type=int, help="검사 및 추출할 필드 번호 n (1부터 시작)")
    parser.add_argument(
        "-o",
        "--output",
        default="output.tsv",
        help="생성할 출력 TSV 파일 경로 (기본값: output.tsv)",
    )

    args = parser.parse_args()
    extract_jp_field_with_empty(args.input_tsv, args.field_num, args.output)


if __name__ == "__main__":
    main()