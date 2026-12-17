import re
from pathlib import Path

# 각 줄에서 두 자모 시퀀스를 추출하기 위한 정규표현식
# 예: "... | 자모: [ㄱㅏㄴㅗㄹ] vs [ㄱㅏㄴㅗㄹㄱㅘ]"
JAMO_PATTERN = re.compile(r"자모:\s*\[([^\]]+)\]\s*vs\s*\[([^\]]+)\]")


def filter_contained_jamo_lines(lines: list[str]) -> tuple[list[str], list[str]]:
    """
    두 자모 중 더 짧은 자모가 더 긴 자모 안에 그대로 포함되는 경우 해당 줄을 제거합니다.
    반환값: (남은 줄 목록, 제거된 줄 목록)
    """
    kept_lines: list[str] = []
    removed_lines: list[str] = []

    for line in lines:
        stripped = line.rstrip("\r\n")
        if not stripped.strip():
            continue

        match = JAMO_PATTERN.search(stripped)
        if not match:
            # 형식이 다른 줄은 안전하게 유지
            kept_lines.append(stripped)
            continue

        jamo_left, jamo_right = match.group(1), match.group(2)

        # 길이가 다른 경우에만 '가장 짧은 유사 자소'가 존재
        if len(jamo_left) < len(jamo_right):
            shorter, longer = jamo_left, jamo_right
        elif len(jamo_right) < len(jamo_left):
            shorter, longer = jamo_right, jamo_left
        else:
            kept_lines.append(stripped)
            continue

        # 가장 짧은 자모가 다른 자모에 그대로 들어가 있으면 제거
        if shorter in longer:
            removed_lines.append(stripped)
        else:
            kept_lines.append(stripped)

    return kept_lines, removed_lines


def main() -> None:
    input_path = Path("filtered_adjacent.txt")
    output_path = Path("filtered_adjacent_removed_contained.txt")
    removed_log_path = Path("removed_items.txt")

    raw_lines = input_path.read_text(encoding="utf-8").splitlines()
    kept, removed = filter_contained_jamo_lines(raw_lines)

    output_path.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
    removed_log_path.write_text(
        "\n".join(removed) + ("\n" if removed else ""), encoding="utf-8"
    )

    print(f"전체 항목 수: {len(kept) + len(removed)}")
    print(f"제거된 항목 수: {len(removed)}")
    print(f"남은 항목 수: {len(kept)}")
    print(f"결과 저장 완료: {output_path}")
    print(f"제거 내역 저장 완료: {removed_log_path}")


if __name__ == "__main__":
    main()
