# gateway/main.py
from datetime import datetime, timedelta, timezone
from typing import Optional, Any

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.responses import Response, JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
import bcrypt
from pydantic import BaseModel, Field
import httpx
import logging
from starlette.middleware.base import BaseHTTPMiddleware
import time
from fastapi import Request

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

# ---------------------------------------------------------------------------
# JWT configuration
# ---------------------------------------------------------------------------

SECRET_KEY = "09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")

# Hardcoded user store (pre-hashed with bcrypt)
FAKE_USERS = {
    "admin": bcrypt.hashpw(b"admin123", bcrypt.gensalt()),
}


def verify_password(plain: str, hashed: bytes) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed)


def create_access_token(data: dict) -> str:
    payload = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload.update({"exp": expire})
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme)) -> str:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        return username
    except JWTError:
        raise credentials_exception

app = FastAPI(
    title="API Gateway",
    description="Central gateway that proxies requests to student-service and course-service.",
    version="1.0.0",
)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    logging.info(f"Incoming request: {request.method} {request.url}")
    response = await call_next(request)
    logging.info(f"Response: {request.method} {request.url} - Status {response.status_code}")
    return response

# ---------------------------------------------------------------------------
# Custom logging middleware
# ---------------------------------------------------------------------------

class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start_time = time.time()
        response = await call_next(request)
        process_time = int((time.time() - start_time) * 1000)
        log_msg = f"[INFO] {request.method} {request.url.path} - {response.status_code} - {process_time}ms"
        logging.info(log_msg)
        return response

app.add_middleware(LoggingMiddleware)


# ---------------------------------------------------------------------------
# Auth schemas
# ---------------------------------------------------------------------------

class Token(BaseModel):
    access_token: str
    token_type: str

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

            return Response(
                content=response.content,
                status_code=response.status_code,
                media_type=response.headers.get("content-type", "application/json"),
            )
        except httpx.RequestError as e:
            raise HTTPException(status_code=503, detail=f"Service unavailable: {str(e)}")


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

@app.post("/login", response_model=Token, tags=["Auth"])
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Authenticate with username/password and receive a JWT bearer token."""
    hashed = FAKE_USERS.get(form_data.username)
    if not hashed or not verify_password(form_data.password, hashed):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(data={"sub": form_data.username})
    return {"access_token": token, "token_type": "bearer"}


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
async def get_all_students(current_user: str = Depends(get_current_user)):
    """Get all students"""
    return await forward_request("student", "/api/students", "GET")


@app.get("/gateway/students/{student_id}", tags=["Students"])
async def get_student(student_id: int, current_user: str = Depends(get_current_user)):
    """Get a student by ID"""
    return await forward_request("student", f"/api/students/{student_id}", "GET")


@app.post("/gateway/students", tags=["Students"])
async def create_student(student: StudentCreate, current_user: str = Depends(get_current_user)):
    """Create a new student"""
    return await forward_request("student", "/api/students", "POST", json=student.model_dump())


@app.put("/gateway/students/{student_id}", tags=["Students"])
async def update_student(student_id: int, student: StudentUpdate, current_user: str = Depends(get_current_user)):
    """Update a student"""
    return await forward_request(
        "student", f"/api/students/{student_id}", "PUT",
        json=student.model_dump(exclude_unset=True),
    )


@app.delete("/gateway/students/{student_id}", tags=["Students"])
async def delete_student(student_id: int, current_user: str = Depends(get_current_user)):
    """Delete a student"""
    return await forward_request("student", f"/api/students/{student_id}", "DELETE")


# ---------------------------------------------------------------------------
# Course Service Routes
# ---------------------------------------------------------------------------

@app.get("/gateway/courses", tags=["Courses"])
async def get_all_courses(current_user: str = Depends(get_current_user)):
    """Get all courses"""
    return await forward_request("course", "/api/courses", "GET")


@app.get("/gateway/courses/{course_id}", tags=["Courses"])
async def get_course(course_id: int, current_user: str = Depends(get_current_user)):
    """Get a course by ID"""
    return await forward_request("course", f"/api/courses/{course_id}", "GET")


@app.post("/gateway/courses", tags=["Courses"])
async def create_course(course: CourseCreate, current_user: str = Depends(get_current_user)):
    """Create a new course"""
    return await forward_request("course", "/api/courses", "POST", json=course.model_dump())


@app.put("/gateway/courses/{course_id}", tags=["Courses"])
async def update_course(course_id: int, course: CourseUpdate, current_user: str = Depends(get_current_user)):
    """Update a course"""
    return await forward_request(
        "course", f"/api/courses/{course_id}", "PUT",
        json=course.model_dump(exclude_unset=True),
    )


@app.delete("/gateway/courses/{course_id}", tags=["Courses"])
async def delete_course(course_id: int, current_user: str = Depends(get_current_user)):
    """Delete a course"""
    return await forward_request("course", f"/api/courses/{course_id}", "DELETE")


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": exc.status_code,
                "message": exc.detail,
            },
        },
    )

@app.exception_handler(httpx.RequestError)
async def httpx_exception_handler(request: Request, exc: httpx.RequestError):
    return JSONResponse(
        status_code=503,
        content={
            "success": False,
            "error": {
                "code": 503,
                "message": f"Service unavailable: {str(exc)}",
            },
        },
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": 500,
                "message": "Internal server error",
            },
        },
    )