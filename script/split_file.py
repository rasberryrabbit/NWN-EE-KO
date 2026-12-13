import argparse
from pathlib import Path

MAX_BYTES = 500 * 1024  # 512,000 bytes (500KB)


def split_file_by_size(
    input_path: str,
    output_prefix: str | None = None,
    max_bytes: int = MAX_BYTES,
    encoding: str = "utf-8",
) -> None:
    src = Path(input_path)
    prefix = output_prefix if output_prefix is not None else src.stem
    suffix = src.suffix if src.suffix else ".txt"
    out_dir = src.parent

    part_index = 1
    current_bytes = 0
    outfile = None

    def open_next_part(idx: int):
        part_path = out_dir / f"{prefix}_part{idx:03d}{suffix}"
        return part_path.open("w", encoding=encoding, newline="")

    try:
        with src.open("r", encoding=encoding, newline="") as infile:
            for line in infile:
                line_bytes = len(line.encode(encoding))

                # 한 줄 자체가 max_bytes 이상인 경우 별도 파일로 단독 저장
                if line_bytes >= max_bytes:
                    if outfile is not None and current_bytes > 0:
                        outfile.close()
                        outfile = None
                        part_index += 1
                        current_bytes = 0

                    solo_out = open_next_part(part_index)
                    with solo_out:
                        solo_out.write(line)
                    part_index += 1
                    continue

                if outfile is None:
                    outfile = open_next_part(part_index)

                # 현재 파일에 이 줄을 추가했을 때 max_bytes 이상이 되면 새 파일로 전환
                if current_bytes > 0 and (current_bytes + line_bytes) >= max_bytes:
                    outfile.close()
                    part_index += 1
                    current_bytes = 0
                    outfile = open_next_part(part_index)

                outfile.write(line)
                current_bytes += line_bytes
    finally:
        if outfile is not None:
            outfile.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="파일을 줄 단위로 읽어 각 파일 크기가 500KB 미만이 되도록 분할합니다."
    )
    parser.add_argument("input_file", help="분할할 원본 파일 경로")
    parser.add_argument(
        "-p",
        "--prefix",
        default=None,
        help="출력 파일 접두사 (기본값: 원본 파일명)",
    )
    parser.add_argument(
        "--max-kb",
        type=int,
        default=500,
        help="분할 파일 최대 기준 KB (기본값: 500, 1KB = 1024바이트)",
    )

    args = parser.parse_args()
    split_file_by_size(
        input_path=args.input_file,
        output_prefix=args.prefix,
        max_bytes=args.max_kb * 1024,
    )


if __name__ == "__main__":
    main()