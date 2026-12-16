import json
from pathlib import Path


def clean_text(value) -> str:
    """설명 값을 문자열로 변환하고 줄바꿈/탭을 정리합니다."""
    if value is None or value == 0:
        return ""
    text = str(value)
    # TSV 구조가 깨지지 않도록 탭은 공백으로, 줄바꿈은 '\\n' 문자열로 변환
    # (실제 공백으로 합치려면 text.replace("\n", " ") 로 변경하세요)
    text = text.replace("\t", " ").replace("\r\n", "\n").replace("\r", "\n")
    return text.replace("\n", "\\n")


def extract_items(data: dict, source_name: str) -> list[tuple[str, str, str]]:
    """JSON 데이터에서 (출처, 제목, 설명) 목록을 추출합니다."""
    rows: list[tuple[str, str, str]] = []

    # 1. 최상위 항목
    if "name" in data or "description" in data:
        rows.append((
            source_name,
            clean_text(data.get("name", "")),
            clean_text(data.get("description", "")),
        ))

    # 2. campaigns 및 modules 배열 순회
    for section in ("campaigns", "modules"):
        items = data.get(section)
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    rows.append((
                        f"{source_name}:{section}",
                        clean_text(item.get("name", "")),
                        clean_text(item.get("description", "")),
                    ))

    return rows


def main():
    input_files = ["repo_mod.json", "repo_nwm.json"]
    output_file = Path("output.tsv")

    all_rows: list[tuple[str, str, str]] = []
    for file_path in input_files:
        path = Path(file_path)
        if not path.exists():
            print(f"경고: {file_path} 파일을 찾을 수 없어 건너뜁니다.")
            continue
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            all_rows.extend(extract_items(data, path.name))

    # TSV 파일 작성 (엑셀/스프레드시트 호환을 위해 utf-8-sig 사용 가능, 일반 TSV는 utf-8 권장)
    with output_file.open("w", encoding="utf-8", newline="") as f:
        f.write("source\ttitle\tdescription\n")
        for source, title, desc in all_rows:
            f.write(f"{source}\t{title}\t{desc}\n")

    print(f"총 {len(all_rows)}개 항목을 {output_file}에 저장했습니다.")


if __name__ == "__main__":
    main()
