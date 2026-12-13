import argparse
from pathlib import Path


def strip_trailing_tabs(input_path: str, output_path: str) -> None:
    src = Path(input_path)
    dst = Path(output_path)

    with src.open("r", encoding="utf-8", newline="") as infile, dst.open(
        "w", encoding="utf-8", newline=""
    ) as outfile:
        for line in infile:
            # 줄 끝의 개행 문자(\r\n 또는 \n)를 분리한 뒤 본문 끝의 탭(\t)만 제거
            if line.endswith("\r\n"):
                body, eol = line[:-2], "\r\n"
            elif line.endswith("\n"):
                body, eol = line[:-1], "\n"
            else:
                body, eol = line, ""

            outfile.write(body.rstrip("\t") + eol)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="파일을 줄 단위로 읽어 줄 끝에 있는 탭(\t)을 제거합니다."
    )
    parser.add_argument("input_file", help="읽을 원본 파일 경로")
    parser.add_argument(
        "-o",
        "--output",
        default="output.tsv",
        help="저장할 출력 파일 경로 (기본값: output.tsv)",
    )

    args = parser.parse_args()
    strip_trailing_tabs(args.input_file, args.output)


if __name__ == "__main__":
    main()