import argparse
from pathlib import Path


def read_rows_by_tab(file_path: str) -> list[list[str]]:
    rows: list[list[str]] = []
    with Path(file_path).open("r", encoding="utf-8", newline="") as infile:
        for raw_line in infile:
            line = raw_line.rstrip("\r\n")
            if line == "":
                continue
            rows.append(line.split("\t"))
    return rows


def get_field(row: list[str], one_based_index: int) -> str:
    zero_based_idx = one_based_index - 1
    return row[zero_based_idx] if len(row) > zero_based_idx else ""


def compare_and_collect_fields(
    file1_path: str,
    file2_path: str,
    output_path: str,
    match_field_num: int,
    target_field_num: int,
) -> None:
    if match_field_num < 1 or target_field_num < 1:
        raise ValueError("필드 번호(n, m)는 1 이상의 정수여야 합니다.")

    rows1 = read_rows_by_tab(file1_path)
    rows2 = read_rows_by_tab(file2_path)

    # 2번째 파일의 n번째 필드를 키로 하여 m번째 필드 값을 매핑
    # 동일 키가 여러 개 있을 수 있으므로 순서대로 리스트에 보관
    map2_by_nth: dict[str, list[str]] = {}
    for row2 in rows2:
        key2 = get_field(row2, match_field_num)
        val2_m = get_field(row2, target_field_num)
        map2_by_nth.setdefault(key2, []).append(val2_m)

    used_counts: dict[str, int] = {}
    dst = Path(output_path)

    with dst.open("w", encoding="utf-8", newline="") as outfile:
        for row1 in rows1:
            key1 = get_field(row1, match_field_num)
            val1_m = get_field(row1, target_field_num)

            matched_list = map2_by_nth.get(key1)
            idx = used_counts.get(key1, 0)

            if matched_list is not None and idx < len(matched_list):
                val2_m = matched_list[idx]
                used_counts[key1] = idx + 1
                out_fields = [val1_m, val2_m]
            else:
                out_fields = [val1_m, ""]

            outfile.write("\t".join(out_fields) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "두 TSV 파일의 n번째 필드를 비교해 같으면 (1번 m번째, 2번 m번째)를, "
            "다르면 (1번 m번째, 빈 필드)를 출력합니다."
        )
    )
    parser.add_argument("first_tsv", help="첫 번째 TSV 파일 경로")
    parser.add_argument("second_tsv", help="두 번째 TSV 파일 경로")
    parser.add_argument(
        "match_field_num", type=int, help="비교 기준 필드 번호 n (1부터 시작)"
    )
    parser.add_argument(
        "target_field_num", type=int, help="추출할 필드 번호 m (1부터 시작)"
    )
    parser.add_argument(
        "-o",
        "--output",
        default="output.tsv",
        help="저장할 출력 TSV 파일 경로 (기본값: output.tsv)",
    )

    args = parser.parse_args()
    compare_and_collect_fields(
        args.first_tsv,
        args.second_tsv,
        args.output,
        args.match_field_num,
        args.target_field_num,
    )


if __name__ == "__main__":
    main()