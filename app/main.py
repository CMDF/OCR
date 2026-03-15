import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

import pysbd
from symspellpy import SymSpell

from fastapi import FastAPI

from app.api.v1.router import router as v1_router
from app.config import get_settings
from app.exceptions import register_exception_handlers
from app.ml.crf_model import CRFModel
from app.ml.layout_model import LayoutModel
from app.ml.ocr_model import OCRModel
from app.services.dedup import FileDeduplicator


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.settings = settings

    # Ensure required directories exist
    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    settings.debug_dir.mkdir(parents=True, exist_ok=True)

    # Load ML models
    app.state.layout_model = LayoutModel.load(settings)
    app.state.ocr_model = OCRModel.load(settings)
    app.state.crf_model = CRFModel.load(settings)

    # Load SymSpell dictionary
    sym_spell = SymSpell(max_dictionary_edit_distance=0, prefix_length=7)
    sym_spell.load_dictionary(settings.dict_path, term_index=0, count_index=1)
    app.state.sym_spell = sym_spell

    # Load sentence segmenter
    app.state.seg = pysbd.Segmenter(language="en", clean=False)

    # Concurrency primitives
    app.state.gpu_lock = asyncio.Lock()
    app.state.executor = ThreadPoolExecutor(max_workers=settings.gpu_executor_workers)

    # File deduplication tracker
    app.state.deduplicator = FileDeduplicator()

    yield

    app.state.executor.shutdown(wait=True)


def create_app() -> FastAPI:
    fastapi_app = FastAPI(
        title="DOCent OCR API",
        description="OCR API server for DOCent",
        version="1.0",
        lifespan=lifespan,
    )
    fastapi_app.include_router(v1_router, prefix="/v1")
    register_exception_handlers(fastapi_app)
    return fastapi_app


app = create_app()
