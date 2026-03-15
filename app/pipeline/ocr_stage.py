import cv2

from app.ml.ocr_model import OCRModel


def extract_text(cropped_image, ocr_model: OCRModel) -> list:
    """Run OCR on a cropped image and return the raw output."""
    try:
        img = cv2.cvtColor(cropped_image, cv2.COLOR_BGR2GRAY)
    except Exception:
        raise

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    img = clahe.apply(img)
    img = cv2.copyMakeBorder(img, 40, 40, 20, 20, cv2.BORDER_CONSTANT, value=255)
    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

    output = ocr_model.predict(img)

    return output
