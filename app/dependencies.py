from fastapi import Request
from app.ml.layout_model import LayoutModel
from app.ml.ocr_model import OCRModel
from app.ml.crf_model import CRFModel
from app.services.dedup import FileDeduplicator
from app.config import Settings


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_layout_model(request: Request) -> LayoutModel:
    return request.app.state.layout_model


def get_ocr_model(request: Request) -> OCRModel:
    return request.app.state.ocr_model


def get_crf_model(request: Request) -> CRFModel:
    return request.app.state.crf_model


def get_deduplicator(request: Request) -> FileDeduplicator:
    return request.app.state.deduplicator