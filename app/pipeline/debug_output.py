import os
from pathlib import Path

from PIL import Image, ImageDraw


def det_debug(output: dict, folder_name: str, temp_dir: Path, debug_dir: Path) -> None:
    import img2pdf
    import math

    def draw_bounding_box(image_path: str, rel_coord: list) -> None:
        try:
            with Image.open(image_path).convert("RGB") as img:
                width, height = img.size
                draw = ImageDraw.Draw(img)
                bbox_coords = [
                    (math.ceil(rel_coord[0] * width), math.ceil(rel_coord[1] * height)),
                    (math.ceil(rel_coord[2] * width), math.ceil(rel_coord[3] * height)),
                ]
                draw.rectangle(bbox_coords, outline="red", width=4)
                img.save(image_path)
        except FileNotFoundError:
            print(f">>> Error: Image not found at {image_path}")
        except Exception as e:
            print(f">>> An error occurred: {e}")

    images_path = str(temp_dir / folder_name)
    imgs = [
        os.path.join(images_path, f)
        for f in os.listdir(images_path)
        if f.lower().endswith(".png")
    ]

    for pair in output["matches"]:
        filename = "page_" + str(pair["page_num"] + 1) + ".png"
        path = str(temp_dir / folder_name / filename)
        coord = pair["text_box"]
        draw_bounding_box(path, coord)
        filename = "page_" + str(pair["figure_page"] + 1) + ".png"
        path = str(temp_dir / folder_name / filename)
        coord = pair["figure_box"]
        draw_bounding_box(path, coord)

    imgs.sort(key=lambda p: int(((p.split("/")[-1]).split(".")[0]).split("_")[-1]))

    with open(temp_dir / folder_name / "output.pdf", "wb") as f:
        f.write(img2pdf.convert(imgs))

    debug_images_path = str(debug_dir)
    debug_imgs = [
        os.path.join(debug_images_path, f)
        for f in os.listdir(debug_images_path)
        if f.lower().endswith(".png")
    ]
    debug_imgs.sort(key=lambda p: int(p.split("_")[1].split("_")[0]))

    with open(debug_dir / "debug.pdf", "wb") as f:
        f.write(img2pdf.convert(debug_imgs))
