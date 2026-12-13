import argparse
import csv
import re
from pathlib import Path

def read_tsv_strict_tab(file_path: str) -> list[list[str]]:
    rows: list[list[str]] = []
    with Path(file_path).open("r", encoding="utf-8", newline="") as f:
        for raw_line in f:
            # 줄 끝 개행 문자(\r\n 또는 \n)만 제거하고 내부 탭·따옴표는 그대로 유지
            line = raw_line.rstrip("\r\n")
            fields = line.split("\t")
            rows.append(fields)
    return rows

def replace_substrings_from_tsv(
    first_path: str, second_tsv_path: str, output_path: str
) -> None:
    src1 = Path(first_path)
    src2 = Path(second_tsv_path)
    dst = Path(output_path)

    # 1. 두 번째 TSV에서 (1번 필드, 2번 필드) 매핑 수집
    replacement_map: dict[str, str] = {}
    #with src2.open("r", encoding="utf-8", newline="") as f2:
    #    reader2 = csv.reader(f2, delimiter="\t")
    #    for row in reader2:
    #        if len(row) >= 2 and row[0] != "":
    #            replacement_map[row[0]] = row[1]
    rows = read_tsv_strict_tab(src2)
    for row in rows:
        if len(row) >= 2 and row[0] != "":
            replacement_map[row[0]] = row[1]

    # 2. 긴 문자열(문장/구절)부터 먼저 매칭되도록 길이 내림차순 정렬
    sorted_keys = sorted(replacement_map.keys(), key=len, reverse=True)
    pattern = (
        re.compile("|".join(re.escape(key) for key in sorted_keys))
        if sorted_keys
        else None
    )

    # 3. 첫 번째 파일을 줄 단위로 읽어 '#' 시작 줄 제외 후 치환
    with src1.open("r", encoding="utf-8", newline="") as f1, dst.open(
        "w", encoding="utf-8", newline=""
    ) as out:
        for line in f1:
            if line.endswith("\r\n"):
                body, eol = line[:-2], "\r\n"
            elif line.endswith("\n"):
                body, eol = line[:-1], "\n"
            else:
                body, eol = line, ""

            if body.startswith("#") or pattern is None:
                out.write(body + eol)
                continue

            patched_body = pattern.sub(
                lambda match: replacement_map[match.group(0)], body
            )
            out.write(patched_body + eol)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="긴 문자열부터 우선으로 첫 번째 파일의 줄('#' 제외)을 두 번째 TSV 기준으로 치환합니다."
    )
    parser.add_argument("first_file", help="줄 단위로 읽을 첫 번째 파일 경로")
    parser.add_argument("second_tsv", help="매핑 기준이 될 두 번째 TSV 파일 경로")
    parser.add_argument(
        "-o",
        "--output",
        default="output.txt",
        help="저장할 출력 파일 경로 (기본값: output.txt)",
    )

    args = parser.parse_args()
    replace_substrings_from_tsv(args.first_file, args.second_tsv, args.output)


if __name__ == "__main__":
    main()