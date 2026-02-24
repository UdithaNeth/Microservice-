# course-service/models.py
from pydantic import BaseModel, Field
from typing import Optional


class Course(BaseModel):
    id: int
    title: str
    description: str
    credits: int
    instructor: str


class CourseCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    credits: int = Field(..., ge=1, le=12)
    instructor: str = Field(..., min_length=1, max_length=100)


class CourseUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, min_length=1)
    credits: Optional[int] = Field(None, ge=1, le=12)
    instructor: Optional[str] = Field(None, min_length=1, max_length=100)
