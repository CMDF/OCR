from pydantic import BaseModel
from typing import Any, Optional


class PageTextResponse(BaseModel):
    page_num: int
    text: str


class FigureResponse(BaseModel):
    page_num: int
    figure_box: list[float]
    figure_type: str


class MatchResponse(BaseModel):
    figure_box: list[float]
    figure_page: int
    page_num: int
    raw_text: list[str]
    figure_text: str
    text_box: list[float]


class PDFProcessResponse(BaseModel):
    pages: list[PageTextResponse]
    figures: list[FigureResponse]
    matches: list[MatchResponse]


class AlreadyProcessedResponse(BaseModel):
    message: str
    s3_url: str


class StatusResponse(BaseModel):
    status: str
