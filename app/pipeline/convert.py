import os
import concurrent.futures
from functools import partial
from pathlib import Path

import fitz
from pdf2image import convert_from_path


def _convert_page_worker(page_num: int, pdf_path: str, output_folder: str, dpi: int, use_cropbox: bool) -> str | None:
    try:
        image = convert_from_path(
            pdf_path,
            dpi=dpi,
            first_page=page_num,
            last_page=page_num,
            use_cropbox=use_cropbox,
            grayscale=True,
        )[0]
        file_name = f"page_{page_num}.png"
        save_path = os.path.join(output_folder, file_name)
        image.save(save_path, "PNG")
        return save_path
    except Exception:
        print(f">>> [Error] Page {page_num} failed to convert to PNG.")
        return None


def convert_pdf_to_png(pdf_path: str, temp_dir: Path, output_folder: str = None) -> None:
    if not os.path.exists(pdf_path):
        print(">>> [Error] File doesn't exist.")
        return

    folder_name = os.path.basename(pdf_path).split(".")[0]
    if output_folder is None:
        output_folder = str(temp_dir / folder_name)

    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    try:
        with fitz.open(pdf_path) as doc:
            page_count = doc.page_count
    except Exception:
        print(">>> [Error] Fail to convert PDF to PNG.")
        return

    dpi = 300
    use_cropbox = True

    worker = partial(
        _convert_page_worker,
        pdf_path=pdf_path,
        output_folder=output_folder,
        dpi=dpi,
        use_cropbox=use_cropbox,
    )

    with concurrent.futures.ThreadPoolExecutor() as executor:
        list(executor.map(worker, range(1, page_count + 1)))
