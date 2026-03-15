import json
import os
import re
from pathlib import Path

import fitz

from app.ml.layout_model import LayoutModel
from app.ml.ocr_model import OCRModel
from app.utils.image import crop_image_by_bbox
from app.utils.text import group_and_sort_by_proximity


def _calculate_distance(box1: dict, box2: dict, flag: bool) -> float:
    coord1 = box1["coordinate"]
    coord2 = box2["coordinate"]
    if flag:
        if coord1[0] > coord2[2]:
            return abs(coord1[1] - coord2[1]) + abs(coord1[3] - coord2[3])
        else:
            return abs(coord2[1] - coord1[1]) + abs(coord2[3] - coord1[3])
    if coord1[1] > coord2[3]:
        return 2 * (coord1[1] - coord2[3]) + abs(coord1[0] - coord2[0]) + abs(coord1[2] - coord2[2])
    else:
        return 2 * (coord2[1] - coord1[3]) + abs(coord1[0] - coord2[0]) + abs(coord1[2] - coord2[2])


def _group_adjacent_targets(boxes: list) -> list:
    if not boxes:
        return []

    target_labels = ["image", "table", "figure", "algorithm", "chart", "display_formula"]
    result_boxes = []
    i = 0
    n = len(boxes)

    while i < n:
        current_box = boxes[i]
        if current_box.get("label") in target_labels:
            group_to_merge = [current_box]
            j = i + 1
            while j < n and (
                boxes[j].get("label") in target_labels
                or (
                    boxes[j].get("label") != "formula_number"
                    and boxes[j].get("coordinate")[2] - boxes[j].get("coordinate")[0] < 0.05
                )
            ):
                group_to_merge.append(boxes[j])
                j += 1

            if len(group_to_merge) == 1:
                result_boxes.append(group_to_merge[0])
            else:
                first_box = group_to_merge[0]
                min_x1 = min(box["coordinate"][0] for box in group_to_merge)
                min_y1 = min(box["coordinate"][1] for box in group_to_merge)
                max_x2 = max(box["coordinate"][2] for box in group_to_merge)
                max_y2 = max(box["coordinate"][3] for box in group_to_merge)

                merged_box = {
                    "cls_id": first_box.get("cls_id"),
                    "label": first_box.get("label"),
                    "score": first_box.get("score"),
                    "coordinate": [min_x1, min_y1, max_x2, max_y2],
                }
                result_boxes.append(merged_box)
            i = j
        else:
            result_boxes.append(current_box)
            i += 1

    return result_boxes


def _is_contained(inner_box: dict, outer_box: dict) -> bool:
    inner_coord = inner_box["coordinate"]
    outer_coord = outer_box["coordinate"]

    is_x_contained = outer_coord[0] - 0.0086 <= inner_coord[0] and inner_coord[2] <= outer_coord[2] + 0.0086
    is_y_contained = outer_coord[1] - 0.0077 <= inner_coord[1] and inner_coord[3] <= outer_coord[3] + 0.0077

    return is_x_contained and is_y_contained


def remove_nested_boxes(page_data: dict) -> dict:
    boxes = page_data["boxes"]
    if not boxes:
        return page_data

    boxes = _group_adjacent_targets(boxes)

    indices_to_remove = set()

    for i in range(len(boxes)):
        for j in range(len(boxes)):
            if i == j:
                continue
            if _is_contained(boxes[i], boxes[j]):
                indices_to_remove.add(i)

    boxes_to_keep = [box for i, box in enumerate(boxes) if i not in indices_to_remove]

    result_data = page_data.copy()
    result_data["boxes"] = boxes_to_keep

    return result_data


def group_image_with_caption(
    page_data: dict,
    folder_name: str,
    temp_dir: Path,
    ocr_model: OCRModel,
) -> dict:
    boxes = page_data.get("boxes", [])
    if not boxes:
        return page_data

    target_boxes = []
    title_boxes = []
    other_boxes = []
    for i, box in enumerate(boxes):
        if box.get("label") in ["image", "table", "figure", "algorithm", "chart", "display_formula"]:
            target_boxes.append((i, box))
        elif box.get("label") in [
            "figure_title", "figure_caption", "table_caption", "table_title",
            "chart_caption", "chart_title", "formula_number",
        ]:
            title_boxes.append((i, box))
        else:
            other_boxes.append((i, box))

    merged_boxes = []
    used_title_indices = set()

    def sub_y(box1, box2):
        coord1 = box1["coordinate"]
        coord2 = box2["coordinate"]
        if coord1[1] > coord2[3]:
            return coord1[1] - coord2[3]
        else:
            return coord2[1] - coord1[3]

    for i, title_box in title_boxes:
        title_coord = title_box["coordinate"]
        filename = "page_" + str(page_data["page_index"] + 1) + ".png"
        image_path = str(temp_dir / folder_name / filename)

        if title_box["label"] != "formula_number":
            figure_title_output = ocr_model.predict(crop_image_by_bbox(image_path, title_coord))
            figure_title_output = group_and_sort_by_proximity(figure_title_output[0])
        else:
            figure_title_output = ocr_model.predict(crop_image_by_bbox(image_path, title_coord))

        if not figure_title_output[0]:
            figure_title_output = [""]

        cal_flag = title_box["label"] == "formula_number"

        closest = min(
            (
                (idx, target, _calculate_distance(title_box, target, cal_flag))
                for idx, target in target_boxes
                if idx not in used_title_indices and sub_y(title_box, target) < 0.05
            ),
            key=lambda x: x[2],
            default=(None, None, float("inf")),
        )

        if closest[1]:
            idx, target_box, _ = closest
            used_title_indices.add(idx)
            img_coord = target_box["coordinate"]
            new_coord = [
                min(img_coord[0], title_coord[0]),
                min(img_coord[1], title_coord[1]),
                max(img_coord[2], title_coord[2]),
                max(img_coord[3], title_coord[3]),
            ]

            figure_title = ""
            if title_box["label"] != "formula_number":
                for res in figure_title_output:
                    figure_title = figure_title + res[0]
            else:
                for res in figure_title_output:
                    try:
                        figure_title = figure_title + res["rec_texts"][0]
                    except Exception:
                        figure_title = ""

            def image_to_figure(a):
                if a["label"] == "image":
                    return "figure"
                else:
                    return a["label"]

            def bigger(a, b):
                return a if a > b else b

            merged_boxes.append(
                (
                    bigger(i, idx),
                    {
                        "cls_id": 99,
                        "label": image_to_figure(target_box),
                        "score": target_box["score"],
                        "coordinate": new_coord,
                        "text": figure_title,
                    },
                )
            )

    unmatched_targets = [(idx, t) for idx, t in target_boxes if idx not in used_title_indices]
    for idx, target in unmatched_targets:
        target["label"] = "None"

    final_boxes = other_boxes + merged_boxes + unmatched_targets
    final_boxes.sort(key=lambda x: x[0])
    final_boxes = [fb[1] for fb in final_boxes]

    result_data = page_data.copy()
    result_data["boxes"] = final_boxes

    return result_data


class HeaderParser:
    def __init__(self):
        self.patterns = {
            "part": re.compile(r"^(Part|PART)\s*([IVX0-9]+|[A-Z])\s*(.*)", re.IGNORECASE),
            "chapter": re.compile(r"^(Chapter|CHAPTER)\s*([0-9]+)\s*(.*)", re.IGNORECASE),
            "section_explicit": re.compile(r"^(Section|§)\s*([0-9]+)\s*(.*)", re.IGNORECASE),
            "section_numeric": re.compile(r"^([0-9]+\.[0-9]+)\s+(.*)"),
            "special": re.compile(
                r"^(Preface|Contents|Index|Bibliography|Appendix|Problems|Notes|Exercises)",
                re.IGNORECASE,
            ),
        }

        self.state = {
            "part": None,
            "chapter": None,
            "section_num": None,
            "section_title": None,
        }

    def _get_priority(self, text: str) -> int:
        if self.patterns["part"].match(text):
            return 1
        if self.patterns["chapter"].match(text):
            return 2
        return 3

    def feed_page(self, header_list: list) -> str:
        if not header_list:
            return self._format_output()

        sorted_headers = sorted(header_list, key=lambda x: self._get_priority(x))

        for text in sorted_headers:
            clean_text = text.strip()

            if self.patterns["part"].match(clean_text):
                self.state["part"] = clean_text
                continue

            if self.patterns["chapter"].match(clean_text):
                self.state["chapter"] = clean_text
                self.state["section_num"] = None
                self.state["section_title"] = None
                continue

            sec_num, sec_title = None, None

            m_sec_exp = self.patterns["section_explicit"].match(clean_text)
            m_sec_num = self.patterns["section_numeric"].match(clean_text)

            if m_sec_exp:
                sec_num = m_sec_exp.group(2)
                sec_title = m_sec_exp.group(3).strip()
            elif m_sec_num:
                sec_num = m_sec_num.group(1)
                sec_title = m_sec_num.group(2).strip()

            if sec_num:
                if (self.state["section_num"] != sec_num) or (
                    sec_title
                    and (
                        not self.state["section_title"]
                        or len(sec_title) > len(self.state["section_title"])
                    )
                ):
                    self.state["section_num"] = sec_num
                    self.state["section_title"] = sec_title
                continue

            if self.patterns["special"].match(clean_text):
                self.state["section_title"] = clean_text

        return self._format_output()

    def _format_output(self) -> str:
        full_title = self.state["section_num"] if self.state["section_num"] else ""
        return full_title


def run_layout_detection(
    path: str,
    layout_model: LayoutModel,
    ocr_model: OCRModel,
    temp_dir: Path,
    debug: bool = False,
    debug_dir: Path = None,
) -> None:
    doc = fitz.open(path)

    output = layout_model.predict(input_path=path, layout_nms=True)

    if debug and debug_dir is not None:
        for res in output:
            res.save_to_img(debug_dir)

    structured_document = {
        "document_path": None,
        "total_pages": 0,
        "pages": [],
    }

    parser = HeaderParser()
    folder_name = os.path.basename(path).split(".")[0]

    for i, res in enumerate(output):
        data = res.json["res"]
        page = doc.load_page(data["page_index"])
        width_pnt = page.rect.width
        height_pnt = page.rect.height
        width_px = width_pnt / 72 * 144
        height_px = height_pnt / 72 * 144

        if structured_document["document_path"] is None:
            structured_document["document_path"] = data.get("input_path", "Unknown")

        for box in data["boxes"]:
            coord = box["coordinate"]
            coord = [
                coord[0] / width_px,
                coord[1] / height_px,
                coord[2] / width_px,
                coord[3] / height_px,
            ]
            box["coordinate"] = coord

        processed_data_1 = remove_nested_boxes(data)
        final_page_data = group_image_with_caption(processed_data_1, folder_name, temp_dir, ocr_model)

        section_nos = []
        if i > 0:
            previous_page_data = output[i - 1].json["res"]
            for j, box in enumerate(previous_page_data["boxes"]):
                if box["label"] in ["header", "paragraph_title"] and box["coordinate"][1] / height_px < 0.17:
                    section_coord = [
                        box["coordinate"][0] / width_px,
                        box["coordinate"][1] / height_px,
                        box["coordinate"][2] / width_px,
                        box["coordinate"][3] / height_px,
                    ]
                    filename = "page_" + str(previous_page_data["page_index"] + 1) + ".png"
                    try:
                        section = ocr_model.predict(
                            crop_image_by_bbox(str(temp_dir / folder_name / filename), section_coord)
                        )
                        section_no = ""
                        for sec_res in section:
                            section_no = section_no + sec_res["rec_texts"][0]
                        section_nos.append(section_no)
                    except Exception:
                        pass

        data = res.json["res"]
        for j, box in enumerate(data["boxes"]):
            if box["label"] in ["header", "paragraph_title"] and box["coordinate"][1] / height_px < 0.17:
                section_coord = [
                    box["coordinate"][0] / width_px,
                    box["coordinate"][1] / height_px,
                    box["coordinate"][2] / width_px,
                    box["coordinate"][3] / height_px,
                ]
                filename = "page_" + str(data["page_index"] + 1) + ".png"
                try:
                    section_no = ""
                    section = ocr_model.predict(
                        crop_image_by_bbox(str(temp_dir / folder_name / filename), section_coord)
                    )
                    for sec_res in section:
                        section_no = section_no + sec_res["rec_texts"][0]
                    section_nos.append(section_no)
                except Exception:
                    pass

        page_section = parser.feed_page(section_nos)
        if page_section != "":
            for box in final_page_data["boxes"]:
                box["section_info"] = page_section

        structured_document["pages"].append(
            {
                "page_index": final_page_data["page_index"],
                "boxes": final_page_data["boxes"],
            }
        )

    doc.close()
    structured_document["pages"].sort(key=lambda p: p["page_index"])
    structured_document["total_pages"] = len(structured_document["pages"])

    filename = os.path.basename(path).split(".")[0] + ".json"

    try:
        with open(temp_dir / filename, "w", encoding="utf-8") as f:
            json.dump(structured_document, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f">>> [Error] Failed to save structured json.({e})")
