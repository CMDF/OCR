import os
from pathlib import Path


def get_folder_name(pdf_path: str) -> str:
    return os.path.basename(pdf_path).split(".")[0]


def get_json_filename(pdf_path: str) -> str:
    return os.path.basename(pdf_path).split(".")[0] + ".json"


def get_page_image_path(temp_dir: Path, folder_name: str, page_index: int) -> Path:
    filename = f"page_{page_index + 1}.png"
    return temp_dir / folder_name / filename
