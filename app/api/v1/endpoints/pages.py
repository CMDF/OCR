import asyncio
import hashlib
import os
from pathlib import Path

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse

from app.dependencies import (
    get_crf_model,
    get_deduplicator,
    get_layout_model,
    get_ocr_model,
    get_settings,
)
from app.exceptions import PipelineException
from app.ml.crf_model import CRFModel
from app.ml.layout_model import LayoutModel
from app.ml.ocr_model import OCRModel
from app.schemas.requests import ProcessPDFRequest
from app.schemas.responses import PDFProcessResponse
from app.services.dedup import FileDeduplicator
from app.services.pdf_processor import extract_infos_from_pdf
from app.config import Settings
from app.utils.s3 import download_file_from_presigned_url

router = APIRouter()


@router.post("/pages", response_model=PDFProcessResponse, status_code=status.HTTP_201_CREATED, tags=["pages"])
async def process_pdf(
    request: Request,
    body: ProcessPDFRequest,
    settings: Settings = Depends(get_settings),
    layout_model: LayoutModel = Depends(get_layout_model),
    ocr_model: OCRModel = Depends(get_ocr_model),
    crf_model: CRFModel = Depends(get_crf_model),
    deduplicator: FileDeduplicator = Depends(get_deduplicator),
):
    filename = hashlib.sha256((body.file_url.split("Faws4")[0]).encode()).hexdigest() + ".pdf"
    temp_path = settings.temp_dir / filename

    if await deduplicator.is_done(filename):
        print(">>> [INFO] This file has already been processed", flush=True)
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "message": "This file has already been processed.",
                "s3_url": body.file_url,
            },
        )

    if await deduplicator.is_in_progress(filename):
        print(">>> [INFO] This file has been processing", flush=True)
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "message": "This file has been processing.",
                "s3_url": body.file_url,
            },
        )

    await deduplicator.mark_processing(filename)

    temp_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        print(">>> [INFO] Downloading file...", flush=True)
        await asyncio.to_thread(download_file_from_presigned_url, body.file_url, temp_path)

        print(">>> [INFO] Waiting for GPU lock...", flush=True)
        async with request.app.state.gpu_lock:
            print(">>> [INFO] GPU lock acquired. Processing...", flush=True)
            output = await asyncio.get_running_loop().run_in_executor(
                request.app.state.executor,
                lambda: extract_infos_from_pdf(
                    pdf_path=str(temp_path),
                    layout_model=layout_model,
                    ocr_model=ocr_model,
                    crf_model=crf_model,
                    sym_spell=request.app.state.sym_spell,
                    seg=request.app.state.seg,
                    temp_dir=settings.temp_dir,
                    debug=settings.debug,
                    debug_dir=settings.debug_dir if settings.debug else None,
                ),
            )

        await deduplicator.mark_done(filename)
        print(">>> [INFO] Processing done", flush=True)

        return output

    except Exception as e:
        print(f"Error processing {filename}: {e}", flush=True)
        raise PipelineException(detail=f"Processing failed: {e}")

    finally:
        print(">>> [INFO] Cleaning temporary files...", flush=True)
        await deduplicator.unmark_processing(filename)

        if temp_path.exists():
            try:
                os.remove(temp_path)
            except OSError as e:
                print(f"Error deleting file {filename}: {e}", flush=True)
