import argparse
from pathlib import Path


def read_tsv_strict_tab(file_path: str) -> list[list[str]]:
    rows: list[list[str]] = []
    with Path(file_path).open("r", encoding="utf-8", newline="") as f:
        for raw_line in f:
            # 줄 끝 개행 문자(\r\n 또는 \n)만 제거하고 내부 탭·따옴표는 그대로 유지
            line = raw_line.rstrip("\r\n")
            if line == "":
                continue
            fields = line.split("\t")
            rows.append(fields)
    return rows


def replace_nth_field_from_second_file(
    file1_path: str, file2_path: str, output_path: str, field_index: int
) -> None:
    if field_index < 1:
        raise ValueError("필드 번호(n)는 1 이상의 정수여야 합니다.")

    src1 = Path(file1_path)
    src2 = Path(file2_path)
    dst = Path(output_path)
    zero_based_idx = field_index - 1

    # 1. 두 번째 파일에서 {1번째 필드(인덱스 0): 2번째 필드(인덱스 1)} 매핑 테이블 생성
    replacement_map: dict[str, str] = {}
    rows2 = read_tsv_strict_tab(str(src2))
    for row in rows2:
        if len(row) >= 2:
            replacement_map[row[0]] = row[1]

    # 2. 첫 번째 파일도 큰따옴표 무시·탭 기준으로 읽고, 직접 탭 결합으로 출력
    rows1 = read_tsv_strict_tab(str(src1))
    with dst.open("w", encoding="utf-8", newline="") as out:
        for row in rows1:
            updated_row = list(row)
            while len(updated_row) <= zero_based_idx:
                updated_row.append("")

            target_val = updated_row[zero_based_idx]
            if target_val in replacement_map:
                updated_row[zero_based_idx] = replacement_map[target_val]

            out.write("\t".join(updated_row) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="첫 번째 TSV의 n번째 필드를 두 번째 TSV의 1번째 필드와 매칭해 2번째 필드로 치환합니다."
    )
    parser.add_argument("first_tsv", help="첫 번째 TSV 파일 경로")
    parser.add_argument("field_num", type=int, help="치환할 필드 번호 (1부터 시작)")
    parser.add_argument("second_tsv", help="매핑 기준이 될 두 번째 TSV 파일 경로")
    parser.add_argument(
        "-o",
        "--output",
        default="output.tsv",
        help="저장할 출력 TSV 파일 경로 (기본값: output.tsv)",
    )

    args = parser.parse_args()
    replace_nth_field_from_second_file(
        args.first_tsv, args.second_tsv, args.output, args.field_num
    )


if __name__ == "__main__":
    main()