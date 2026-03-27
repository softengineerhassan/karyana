
from typing import Optional, Generic, TypeVar, List, Any
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


# ============================================
# Base Response Models
# ============================================

T = TypeVar('T')


class StandardResponse(BaseModel, Generic[T]):
    
    success: bool = Field(True, description="Whether the operation was successful")
    message: Optional[str] = Field(None, description="Human-readable message")
    data: Optional[T] = Field(None, description="Response data")
    errors: Optional[List[str]] = Field(None, description="List of error messages")
    
    model_config = ConfigDict(from_attributes=True)


class ErrorResponse(BaseModel):
    
    success: bool = Field(False, description="Always false for errors")
    message: str = Field(..., description="Error message")
    errors: Optional[List[str]] = Field(None, description="Detailed error messages")
    details: Optional[dict] = Field(None, description="Additional error details")
    
    model_config = ConfigDict(from_attributes=True)


# ============================================
# Pagination Models
# ============================================

class PaginationParams(BaseModel):
    
    page: int = Field(1, ge=1, description="Page number (1-indexed)")
    page_size: int = Field(20, ge=1, le=100, description="Items per page")
    
    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size
    
    @property
    def limit(self) -> int:
        return self.page_size


class PaginationMeta(BaseModel):
    
    total: int = Field(..., description="Total number of items")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")
    has_next: bool = Field(..., description="Whether there is a next page")
    has_prev: bool = Field(..., description="Whether there is a previous page")


class PaginatedResponse(BaseModel, Generic[T]):
    
    success: bool = Field(True, description="Whether the operation was successful")
    message: Optional[str] = Field(None, description="Human-readable message")
    data: List[T] = Field(..., description="List of items")
    meta: PaginationMeta = Field(..., description="Pagination metadata")
    
    model_config = ConfigDict(from_attributes=True)
