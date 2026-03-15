from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.config import Settings


class CRFModel:
    def __init__(self, model, nlp):
        self._model = model
        self._nlp = nlp

    @classmethod
    def load(cls, settings: "Settings") -> "CRFModel":
        import joblib
        import spacy
        nlp = spacy.load("en_core_web_sm")
        model = joblib.load(settings.crf_model_path)
        return cls(model, nlp)

    def predict(self, features: list) -> list:
        return self._model.predict([features])[0]

    @property
    def nlp(self):
        return self._nlp
