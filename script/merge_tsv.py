import argparse
import re
from pathlib import Path

NUMBER_PATTERN = re.compile(r"(?:^|[_-])part(\d+)(?=\D|$)|(\d+)", re.IGNORECASE)


def sort_key_for_part(path: Path) -> tuple[int, int, str]:
    """파일명에서 분할 번호를 추출해 숫자 순 우선으로 정렬 키를 반환합니다."""
    stem = path.stem
    m = NUMBER_PATTERN.search(stem)
    if m:
        num_str = m.group(1) or m.group(2)
        if num_str is not None:
            return (0, int(num_str), path.name.lower())
    return (1, 0, path.name.lower())


def collect_tsv_fragments(folder: Path, output_file: Path) -> list[Path]:
    resolved_output = output_file.resolve()
    files: list[Path] = []

    for entry in folder.iterdir():
        if not entry.is_file():
            continue
        if entry.suffix.lower() != ".tsv":
            continue
        if entry.resolve() == resolved_output:
            continue
        if entry.name.startswith("."):
            continue
        files.append(entry)

    files.sort(key=sort_key_for_part)
    return files


def merge_folder_tsv(folder_path: str, encoding: str = "utf-8") -> Path:
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise NotADirectoryError(f"유효한 폴더 경로가 아닙니다: '{folder}'")

    folder_name = folder.name if folder.name else folder.resolve().name
    output_file = folder / f"{folder_name}.tsv"

    fragments = collect_tsv_fragments(folder, output_file)
    if not fragments:
        raise FileNotFoundError(
            f"'{folder}' 폴더 안에 합칠 .tsv 파일이 없습니다."
        )

    with output_file.open("w", encoding=encoding, newline="") as outfile:
        for idx, frag in enumerate(fragments, start=1):
            content = frag.read_text(encoding=encoding)
            if content:
                outfile.write(content)
                if not content.endswith(("\n", "\r\n")):
                    outfile.write("\n")
            print(f"[{idx}/{len(fragments)}] 병합: {frag.name}")

    print(f"\n총 {len(fragments)}개 .tsv 파일을 '{output_file}'로 합쳤습니다.")
    return output_file


def main() -> None:
    parser = argparse.ArgumentParser(
        description="지정한 폴더 안의 .tsv 파일만 골라 <폴더이름>.tsv 파일로 합칩니다."
    )
    parser.add_argument("folder", help="조각 .tsv 파일들이 들어 있는 폴더 경로")
    args = parser.parse_args()
    merge_folder_tsv(args.folder)


if __name__ == "__main__":
    main()