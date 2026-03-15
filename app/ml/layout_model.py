from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.config import Settings


class LayoutModel:
    def __init__(self, model):
        self._model = model

    @classmethod
    def load(cls, settings: "Settings") -> "LayoutModel":
        from paddleocr import LayoutDetection
        model = LayoutDetection(model_name="PP-DocLayoutV2")
        return cls(model)

    def predict(self, input_path: str, layout_nms: bool = True):
        return self._model.predict(input=input_path, layout_nms=layout_nms)