from typing import Any, Generic, List, Optional, TypeVar
from pydantic import BaseModel, Field
T = TypeVar('T')

class APIResponse(BaseModel, Generic[T]):
    success: bool = True
    data: Optional[T] = None
    message: Optional[str] = None

class PaginatedResponse(BaseModel, Generic[T]):
    total: int
    page: int
    page_size: int
    items: List[T]

class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[dict] = Field(default_factory=dict)

class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail
