import argparse
from pathlib import Path


def load_replacements(map_path: Path) -> dict[str, str]:
    """두 번째 파일에서 (필드1 -> 필드2) 치환 딕셔너리를 로드합니다."""
    replacements: dict[str, str] = {}

    with map_path.open("r", encoding="utf-8") as f:
        for line_no, raw_line in enumerate(f, start=1):
            line = raw_line.rstrip("\r\n")
            if not line:
                continue

            parts = line.split("\t")
            if len(parts) < 2:
                print(f"경고: {map_path} {line_no}행에 탭 구분 필드가 2개 미만이라 건너뜁니다.")
                continue

            source_text, target_text = parts[0], parts[1]
            # 빈 키는 의도치 않은 전체 치환을 유발할 수 있으므로 주의
            if source_text == "":
                continue

            if source_text in replacements and replacements[source_text] != target_text:
                print(
                    f"주의: '{source_text}' 키가 중복되어 나중 값으로 덮어씁니다 "
                    f"({line_no}행)."
                )
            replacements[source_text] = target_text

    return replacements


def transform_lines(target_path: Path, replacements: dict[str, str]) -> list[str]:
    """첫 번째 파일을 줄 단위로 읽으며 치환을 수행합니다."""
    # 긴 문장부터 먼저 치환해 부분 문자열 충돌을 줄입니다.
    sorted_keys = sorted(replacements.keys(), key=len, reverse=True)
    output_lines: list[str] = []

    with target_path.open("r", encoding="utf-8") as f:
        for raw_line in f:
            # 원래 줄바꿈(\n 또는 \r\n)을 보존하면서 본문만 치환
            if raw_line.endswith("\r\n"):
                body, ending = raw_line[:-2], "\r\n"
            elif raw_line.endswith("\n"):
                body, ending = raw_line[:-1], "\n"
            else:
                body, ending = raw_line, ""

            for src in sorted_keys:
                if src in body:
                    body = body.replace(src, replacements[src])

            output_lines.append(body + ending)

    return output_lines


def main() -> None:
    parser = argparse.ArgumentParser(
        description="첫 번째 파일의 각 줄에서 두 번째 파일의 필드1 문장을 찾아 필드2로 치환합니다."
    )
    parser.add_argument("target_file", type=Path, help="치환 대상 텍스트 파일(첫 번째 인자)")
    parser.add_argument("mapping_file", type=Path, help="필드1\\t필드2 매핑 파일(두 번째 인자)")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="결과 저장 파일 경로 (미지정 시 표준 출력으로 출력)",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="첫 번째 파일을 직접 덮어씁니다.",
    )

    args = parser.parse_args()

    if args.in_place and args.output is not None:
        parser.error("--in-place 와 --output 은 함께 사용할 수 없습니다.")

    replacements = load_replacements(args.mapping_file)
    result_lines = transform_lines(args.target_file, replacements)
    result_text = "".join(result_lines)

    if args.in_place:
        args.target_file.write_text(result_text, encoding="utf-8")
    elif args.output is not None:
        args.output.write_text(result_text, encoding="utf-8")
    else:
        print(result_text, end="")


if __name__ == "__main__":
    main()
