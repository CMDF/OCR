import json
import os
from pathlib import Path

import pysbd
from symspellpy import SymSpell

from app.ml.crf_model import CRFModel
from app.ml.layout_model import LayoutModel
from app.ml.ocr_model import OCRModel
from app.pipeline.convert import convert_pdf_to_png
from app.pipeline.debug_output import det_debug
from app.pipeline.graph_builder import (
    build_document_graph,
    create_reference_pairs,
    load_and_transform_data,
)
from app.pipeline.layout import run_layout_detection
from app.pipeline.ocr_stage import extract_text
from app.pipeline.reference_extraction import predict_from_text
from app.pipeline.text_correction import correct, correct_segmentation_and_typos
from app.schemas.responses import (
    FigureResponse,
    MatchResponse,
    PDFProcessResponse,
    PageTextResponse,
)
from app.utils.image import crop_image_by_bbox
from app.utils.text import find_start_in_line, find_start_line_for_string


def extract_infos_from_pdf(
    pdf_path: str,
    layout_model: LayoutModel,
    ocr_model: OCRModel,
    crf_model: CRFModel,
    sym_spell: SymSpell,
    seg: pysbd.Segmenter,
    temp_dir: Path,
    debug: bool = False,
    debug_dir: Path = None,
) -> PDFProcessResponse:
    folder_name = os.path.basename(pdf_path).split(".")[0]

    convert_pdf_to_png(pdf_path, temp_dir)
    run_layout_detection(
        path=pdf_path,
        layout_model=layout_model,
        ocr_model=ocr_model,
        temp_dir=temp_dir,
        debug=debug,
        debug_dir=debug_dir,
    )

    try:
        filename = os.path.basename(pdf_path).split(".")[0] + ".json"
        with open(temp_dir / filename, "r", encoding="utf-8") as f:
            data = json.load(f)

        pages = data["pages"]

        text_result = []
        figure_result = []
        for page in pages:
            page_text = ""
            boxes = page["boxes"]
            texts = [t for t in boxes if t["label"] == "text"]
            figures = [
                f for f in boxes
                if f["label"] in ["image", "table", "figure", "chart", "algorithm", "display_formula"]
            ]

            for text in texts:
                coord = text["coordinate"]
                img_filename = "page_" + str(page["page_index"] + 1) + ".png"
                path = temp_dir / folder_name / img_filename
                output = extract_text(crop_image_by_bbox(str(path), coord), ocr_model)
                try:
                    lines = correct(output[0], sym_spell)
                except Exception:
                    lines = [""]
                paragraph = " ".join(lines)

                if paragraph != "":
                    height = (coord[3] - coord[1]) / len(lines)
                    paragraph = paragraph.replace("Eq.", "EqⒹ")
                    sentences = seg.segment(paragraph)
                    sentences = [s.replace("EqⒹ", "Eq.") for s in sentences]
                    for sentence in sentences:
                        sentence = correct_segmentation_and_typos(sentence, sym_spell)
                        sentence = sentence.replace("E q", "Eq")
                        predict_output, _, _ = predict_from_text(sentence, crf_model)
                        if predict_output.ref_info:
                            if "ref_info" not in text:
                                text["ref_info"] = []
                            for ref_info in predict_output.ref_info:
                                line_no = find_start_line_for_string(lines, ref_info)
                                num_char = len(lines[line_no])
                                avg_char_width = (coord[2] - coord[0]) / num_char
                                new_coord = [
                                    coord[0] + find_start_in_line(lines[line_no], ref_info) * avg_char_width,
                                    coord[1] + line_no * height,
                                    coord[0] + (find_start_in_line(lines[line_no], ref_info) + len(ref_info)) * avg_char_width,
                                    coord[1] + (line_no + 1) * height,
                                ]
                                text["ref_info"].append(
                                    {
                                        "figure_text": ref_info,
                                        "text_box": new_coord,
                                        "raw_text": predict_output.raw_texts,
                                        "section_info": predict_output.section_info,
                                    }
                                )

                paragraph = paragraph.replace("EqⒹ", "Eq.")
                page_text += paragraph

            for figure in figures:
                figure_result.append(
                    FigureResponse(
                        page_num=page["page_index"],
                        figure_box=figure["coordinate"],
                        figure_type=figure["label"],
                    )
                )

            page_data = PageTextResponse(page_num=page["page_index"], text=page_text)
            text_result.append(page_data)

        graph = build_document_graph(load_and_transform_data(data))
        pairs = create_reference_pairs(graph)

        pair_result = []
        for pair in pairs:
            pair_result.append(
                MatchResponse(
                    figure_box=pair["ref"]["bbox"],
                    figure_page=pair["ref"]["page"],
                    page_num=pair["page"],
                    raw_text=pair["raw_text"],
                    figure_text=pair["figure_text"],
                    text_box=pair["text_box"],
                )
            )

        final_result_dict = {
            "pages": [p.model_dump() for p in text_result],
            "figures": [f.model_dump() for f in figure_result],
            "matches": [m.model_dump() for m in pair_result],
        }

        if debug and debug_dir is not None:
            det_debug(final_result_dict, folder_name, temp_dir, debug_dir)

        return PDFProcessResponse(
            pages=text_result,
            figures=figure_result,
            matches=pair_result,
        )

    except FileNotFoundError:
        print(">>> [Error] Structured json file not found.")
        raise

    finally:
        json_filename = os.path.basename(pdf_path).split(".")[0] + ".json"
        if not debug:
            json_path = temp_dir / json_filename
            if json_path.exists():
                os.remove(json_path)

            folder_path = temp_dir / folder_name
            if folder_path.exists():
                for file_name in os.listdir(folder_path):
                    file_path = os.path.join(str(folder_path), file_name)
                    try:
                        os.remove(file_path)
                    except OSError as e:
                        print(f"Error deleting file {file_name}: {e}", flush=True)
                try:
                    os.removedirs(folder_path)
                except OSError as e:
                    print(f"Error removing directory {folder_path}: {e}", flush=True)

            if debug_dir is not None and debug_dir.exists():
                for file_name in os.listdir(debug_dir):
                    file_path = os.path.join(str(debug_dir), file_name)
                    try:
                        os.remove(file_path)
                    except OSError as e:
                        print(f"Error deleting debug file {file_name}: {e}", flush=True)
