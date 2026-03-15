from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class OCRBaseException(Exception):
    """Base exception for the OCR pipeline."""
    status_code: int = 500
    detail: str = "An internal error occurred."

    def __init__(self, detail: str = None):
        self.detail = detail or self.__class__.detail
        super().__init__(self.detail)


class FileAlreadyProcessedException(OCRBaseException):
    status_code = 200
    detail = "This file has already been processed."


class FileAlreadyProcessingException(OCRBaseException):
    status_code = 200
    detail = "This file is currently being processed."


class FileDownloadException(OCRBaseException):
    status_code = 502
    detail = "Failed to download the file from the provided URL."


class PDFConversionException(OCRBaseException):
    status_code = 422
    detail = "Failed to convert the PDF to images."


class LayoutDetectionException(OCRBaseException):
    status_code = 500
    detail = "Layout detection failed."


class OCRException(OCRBaseException):
    status_code = 500
    detail = "OCR processing failed."


class PipelineException(OCRBaseException):
    status_code = 500
    detail = "Pipeline processing failed."


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(FileAlreadyProcessedException)
    async def file_already_processed_handler(
        request: Request, exc: FileAlreadyProcessedException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"message": exc.detail},
        )

    @app.exception_handler(FileAlreadyProcessingException)
    async def file_already_processing_handler(
        request: Request, exc: FileAlreadyProcessingException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"message": exc.detail},
        )

    @app.exception_handler(FileDownloadException)
    async def file_download_handler(
        request: Request, exc: FileDownloadException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"message": exc.detail},
        )

    @app.exception_handler(PDFConversionException)
    async def pdf_conversion_handler(
        request: Request, exc: PDFConversionException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"message": exc.detail},
        )

    @app.exception_handler(LayoutDetectionException)
    async def layout_detection_handler(
        request: Request, exc: LayoutDetectionException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"message": exc.detail},
        )

    @app.exception_handler(OCRException)
    async def ocr_handler(
        request: Request, exc: OCRException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"message": exc.detail},
        )

    @app.exception_handler(PipelineException)
    async def pipeline_handler(
        request: Request, exc: PipelineException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"message": exc.detail},
        )

    @app.exception_handler(OCRBaseException)
    async def base_exception_handler(
        request: Request, exc: OCRBaseException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"message": exc.detail},
        )