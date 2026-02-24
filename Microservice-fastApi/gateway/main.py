# gateway/main.py
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Any
import httpx

app = FastAPI(
    title="API Gateway",
    description="Central gateway that proxies requests to student-service and course-service.",
    version="1.0.0",
)

# Service base URLs
SERVICES = {
    "student": "http://localhost:8001",
    "course":  "http://localhost:8002",
}


# ---------------------------------------------------------------------------
# Request body schemas (mirrors the individual service schemas)
# ---------------------------------------------------------------------------

class StudentCreate(BaseModel):
    name: str
    age: int
    email: str
    course: str

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Alice Wonder",
                "age": 21,
                "email": "alice@example.com",
                "course": "Computer Science",
            }
        }


class StudentUpdate(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = None
    email: Optional[str] = None
    course: Optional[str] = None


class CourseCreate(BaseModel):
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    credits: int = Field(..., ge=1, le=12)
    instructor: str = Field(..., min_length=1)

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Machine Learning",
                "description": "Introduction to ML algorithms and applications.",
                "credits": 4,
                "instructor": "Dr. Jane Doe",
            }
        }


class CourseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    credits: Optional[int] = Field(None, ge=1, le=12)
    instructor: Optional[str] = None


# ---------------------------------------------------------------------------
# Internal proxy helper
# ---------------------------------------------------------------------------

async def forward_request(service: str, path: str, method: str, **kwargs) -> Any:
    """Forward an HTTP request to the appropriate microservice."""
    if service not in SERVICES:
        raise HTTPException(status_code=404, detail="Service not found")

    url = f"{SERVICES[service]}{path}"

    async with httpx.AsyncClient() as client:
        try:
            if method == "GET":
                response = await client.get(url, **kwargs)
            elif method == "POST":
                response = await client.post(url, **kwargs)
            elif method == "PUT":
                response = await client.put(url, **kwargs)
            elif method == "DELETE":
                response = await client.delete(url, **kwargs)
            else:
                raise HTTPException(status_code=405, detail="Method not allowed")

            return JSONResponse(
                content=response.json() if response.text else None,
                status_code=response.status_code,
            )
        except httpx.RequestError as e:
            raise HTTPException(status_code=503, detail=f"Service unavailable: {str(e)}")


# ---------------------------------------------------------------------------
# Root
# ---------------------------------------------------------------------------

@app.get("/", tags=["Gateway"])
def read_root():
    return {"message": "API Gateway is running", "available_services": list(SERVICES.keys())}


# ---------------------------------------------------------------------------
# Student Service Routes
# ---------------------------------------------------------------------------

@app.get("/gateway/students", tags=["Students"])
async def get_all_students():
    """Get all students"""
    return await forward_request("student", "/api/students", "GET")


@app.get("/gateway/students/{student_id}", tags=["Students"])
async def get_student(student_id: int):
    """Get a student by ID"""
    return await forward_request("student", f"/api/students/{student_id}", "GET")


@app.post("/gateway/students", tags=["Students"])
async def create_student(student: StudentCreate):
    """Create a new student"""
    return await forward_request("student", "/api/students", "POST", json=student.model_dump())


@app.put("/gateway/students/{student_id}", tags=["Students"])
async def update_student(student_id: int, student: StudentUpdate):
    """Update a student"""
    return await forward_request(
        "student", f"/api/students/{student_id}", "PUT",
        json=student.model_dump(exclude_unset=True),
    )


@app.delete("/gateway/students/{student_id}", tags=["Students"])
async def delete_student(student_id: int):
    """Delete a student"""
    return await forward_request("student", f"/api/students/{student_id}", "DELETE")


# ---------------------------------------------------------------------------
# Course Service Routes
# ---------------------------------------------------------------------------

@app.get("/gateway/courses", tags=["Courses"])
async def get_all_courses():
    """Get all courses"""
    return await forward_request("course", "/api/courses", "GET")


@app.get("/gateway/courses/{course_id}", tags=["Courses"])
async def get_course(course_id: int):
    """Get a course by ID"""
    return await forward_request("course", f"/api/courses/{course_id}", "GET")


@app.post("/gateway/courses", tags=["Courses"])
async def create_course(course: CourseCreate):
    """Create a new course"""
    return await forward_request("course", "/api/courses", "POST", json=course.model_dump())


@app.put("/gateway/courses/{course_id}", tags=["Courses"])
async def update_course(course_id: int, course: CourseUpdate):
    """Update a course"""
    return await forward_request(
        "course", f"/api/courses/{course_id}", "PUT",
        json=course.model_dump(exclude_unset=True),
    )


@app.delete("/gateway/courses/{course_id}", tags=["Courses"])
async def delete_course(course_id: int):
    """Delete a course"""
    return await forward_request("course", f"/api/courses/{course_id}", "DELETE")


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)