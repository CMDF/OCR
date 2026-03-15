from pydantic import BaseModel


class ProcessPDFRequest(BaseModel):
    file_url: str
    timeout: int
