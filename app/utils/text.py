import re


def find_start_line_for_string(lines: list[str], search_string: str) -> int:
    pattern = r"\s*".join(re.escape(char) for char in search_string.replace(" ", ""))
    paragraph = " ".join(lines)
    match = re.search(pattern, paragraph, re.IGNORECASE)

    if not match:
        return -1

    start_index = match.start()

    current_pos = 0
    for i, line in enumerate(lines):
        line_content_end_pos = current_pos + len(line)

        if current_pos <= start_index < line_content_end_pos:
            return i

        current_pos += len(line) + 1

    return -1


def find_start_in_line(line: str, search_string: str) -> int:
    pattern = r"\s*".join(re.escape(char) for char in search_string.replace(" ", ""))
    match = re.search(pattern, line, re.IGNORECASE)

    if not match:
        return -1

    return match.start()


def group_and_sort_by_proximity(items: dict) -> list:
    if not items:
        return []

    text = items["rec_texts"]
    box = items["rec_boxes"]

    if not text or not box:
        return []

    coord = box[0]
    y_tolerance = (coord[3] - coord[1]) * 0.5
    zipped_items = list(zip(text, box))

    if not zipped_items:
        return []

    lines = []

    try:
        current_line_y_ref = zipped_items[0][1][1]
    except Exception as e:
        raise e
    current_line = [zipped_items[0]]

    for item in zipped_items[1:]:
        y_value = item[1][1]

        if abs(y_value - current_line_y_ref) <= y_tolerance:
            current_line.append(item)
            current_line_y_ref = sum(i[1][1] for i in current_line) / len(current_line)
        else:
            lines.append(current_line)
            current_line = [item]
            current_line_y_ref = item[1][1]

    if current_line:
        lines.append(current_line)

    sorted_lines = []
    for line in lines:
        line.sort(key=lambda a: a[1][0])
        for box_item in line:
            sorted_lines.append(box_item)

    return sorted_lines