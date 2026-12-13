import argparse
from pathlib import Path


def extract_lines_without_tab(input_path: str, output_path: str) -> None:
    src = Path(input_path)
    dst = Path(output_path)

    with src.open("r", encoding="utf-8", newline="") as infile, dst.open(
        "w", encoding="utf-8", newline=""
    ) as outfile:
        for line in infile:
            if "\t" not in line:
                outfile.write(line)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="파일을 줄 단위로 읽어 탭(\t) 구분자가 없는 줄만 추출합니다."
    )
    parser.add_argument("input_file", help="읽을 TSV/TXT 파일 경로")
    parser.add_argument(
        "-o",
        "--output",
        default="no_tab_lines.txt",
        help="추출한 줄을 저장할 파일 경로 (기본값: no_tab_lines.txt)",
    )

    args = parser.parse_args()
    extract_lines_without_tab(args.input_file, args.output)


if __name__ == "__main__":
    main()