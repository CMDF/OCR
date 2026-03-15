from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.config import Settings


class OCRModel:
    def __init__(self, model):
        self._model = model

    @classmethod
    def load(cls, settings: "Settings") -> "OCRModel":
        from paddleocr import PaddleOCR
        model = PaddleOCR(
            use_doc_unwarping=False,
            use_doc_orientation_classify=False,
            use_textline_orientation=True,
            text_detection_model_name="PP-OCRv5_server_det",
            text_recognition_model_name="PP-OCRv5_server_rec",
        )
        return cls(model)

    def predict(self, image):
        return self._model.predict(input=image)
