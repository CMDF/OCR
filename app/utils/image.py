import math
import os

import cv2


def crop_image_by_bbox(image_path: str, bbox: list):
    l_padding = 40
    r_padding = 59
    u_padding = 17
    d_padding = 16

    img = cv2.imread(str(image_path))
    if img is None:
        print(f">>> [Error] {os.path.basename(image_path)} not found.")
        return None

    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    height, width, _ = img_rgb.shape
    bbox_scaled = [
        bbox[0] * width,
        bbox[1] * height,
        bbox[2] * width,
        bbox[3] * height,
    ]
    xmin, ymin, xmax, ymax = [math.ceil(box) for box in bbox_scaled]

    img_cropped = img_rgb[ymin - u_padding : ymax + d_padding, xmin - l_padding : xmax + r_padding]

    return img_cropped
