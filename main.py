from fastapi import FastAPI, Depends, HTTPException, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import create_engine, Column, Integer, String, Float
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from openai import OpenAI, OpenAIError
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
import os

# ==============================
# LOAD ENV
# ==============================
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
# ==============================
# DATABASE CONFIG
# ==============================
DATABASE_URL = "sqlite:///./students.db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

Base = declarative_base()

# ==============================
# MODEL
# ==============================
class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100))
    age = Column(Integer)
    department = Column(String(100))
    marks = Column(Float)

# Create table
Base.metadata.create_all(bind=engine)

# ==============================
# SCHEMA
# ==============================
class StudentCreate(BaseModel):
    name: str
    age: int
    department: str
    marks: float

class StudentResponse(StudentCreate):
    id: int

    class Config:
        from_attributes = True

class ChatRequest(BaseModel):
    message: str

def answer_from_student_data(message: str, students: list[Student]) -> str:
    if not students:
        return "No student records are available right now."

    msg = message.lower()

    # Greeting
    if "hi" in msg or "hello" in msg or "hey" in msg:
        return "Hello! I'm the student database assistant. How can I help you with student information today?"

    # Top student
    if "top" in msg or "highest" in msg or "best" in msg:
        top = max(students, key=lambda s: s.marks)
        return f"Top student is {top.name} from {top.department} with {top.marks} marks."

    # Lowest student
    if "lowest" in msg or "worst" in msg or "bottom" in msg:
        low = min(students, key=lambda s: s.marks)
        return f"Student with lowest marks is {low.name} from {low.department} with {low.marks} marks."

    # Average marks
    if "average" in msg or "mean" in msg:
        if "marks" in msg:
            avg = sum(s.marks for s in students) / len(students)
            return f"The average marks are {avg:.2f} across {len(students)} students."
        elif "age" in msg:
            avg_age = sum(s.age for s in students) / len(students)
            return f"The average age is {avg_age:.1f} years."

    # Count
    if "how many" in msg or "count" in msg or "number" in msg:
        if "department" in msg:
            counts = {}
            for s in students:
                counts[s.department] = counts.get(s.department, 0) + 1
            parts = [f"{dept}: {count}" for dept, count in counts.items()]
            return "Student count by department: " + ", ".join(parts) + "."
        return f"There are {len(students)} students in the database."

    # List students
    if "list" in msg or "names" in msg or "who" in msg:
        if "all" in msg:
            names = ", ".join(s.name for s in students)
            return f"All students: {names}."
        names = ", ".join(s.name for s in students[:10])
        more = " (showing first 10)" if len(students) > 10 else ""
        return f"Students include: {names}{more}."

    # Departments
    if "departments" in msg or "what departments" in msg:
        depts = sorted(set(s.department for s in students))
        return f"Available departments: {', '.join(depts)}."

    # Specific department
    if "marks" in msg and "department" in msg:
        dept = None
        for s in students:
            if s.department.lower() in msg:
                dept = s.department
                break
        if dept:
            dept_students = [s for s in students if s.department == dept]
            if dept_students:
                info = ", ".join(f"{s.name} ({s.marks})" for s in dept_students)
                return f"Students in {dept}: {info}."
            else:
                return f"No students found in {dept}."

    # Specific student
    for s in students:
        if s.name.lower() in msg:
            return f"{s.name} is {s.age} years old, in {s.department} department, with {s.marks} marks."

    return "I'm sorry, I can only provide information about the students in the database. Try asking about top students, averages, counts, or specific departments."

# ==============================
# FASTAPI APP
# ==============================
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==============================
# DB DEPENDENCY
# ==============================
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
templates = Jinja2Templates(directory="templates")

app.mount("/static", StaticFiles(directory="static"), name="static")
# ==============================
# CRUD APIs
# ==============================
@app.get("/")
def home(request: Request, db: Session = Depends(get_db), edit_id: int | None = None):
    students = db.query(Student).all()
    edit_student = None
    if edit_id is not None:
        edit_student = db.query(Student).filter(Student.id == edit_id).first()
    return templates.TemplateResponse(request, "index.html", {
        "request": request,
        "students": students,
        "edit_student": edit_student,
    }, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})

@app.get("/edit/{student_id}")
def edit_student_page(request: Request, student_id: int, db: Session = Depends(get_db)):
    students = db.query(Student).all()
    edit_student = db.query(Student).filter(Student.id == student_id).first()
    return templates.TemplateResponse(request, "index.html", {
        "request": request,
        "students": students,
        "edit_student": edit_student,
    }, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})

@app.post("/students/form")
def create_student_form(
    request: Request,
    name: str = Form(...),
    age: int = Form(...),
    department: str = Form(...),
    marks: float = Form(...),
    db: Session = Depends(get_db),
):
    new_student = Student(name=name, age=age, department=department, marks=marks)
    db.add(new_student)
    db.commit()
    db.refresh(new_student)
    return RedirectResponse(url="/", status_code=303)

@app.post("/students/edit/{student_id}")
def update_student_form(
    student_id: int,
    name: str = Form(...),
    age: int = Form(...),
    department: str = Form(...),
    marks: float = Form(...),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    student.name = name
    student.age = age
    student.department = department
    student.marks = marks
    db.commit()
    db.refresh(student)
    return RedirectResponse(url="/", status_code=303)

@app.get("/delete/{student_id}")
def delete_student_page(student_id: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if student:
        db.delete(student)
        db.commit()
    return RedirectResponse(url="/", status_code=303)

# Create Student
@app.post("/students", response_model=StudentResponse)
def create_student(student: StudentCreate, db: Session = Depends(get_db)):
    new_student = Student(**student.dict())
    db.add(new_student)
    db.commit()
    db.refresh(new_student)
    return new_student


# Get All Students
@app.get("/students", response_model=list[StudentResponse])
def get_students(db: Session = Depends(get_db)):
    return db.query(Student).all()


# Get Student by ID
@app.get("/students/{student_id}", response_model=StudentResponse)
def get_student(student_id: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return student


# Update Student
@app.put("/students/{student_id}", response_model=StudentResponse)
def update_student(student_id: int, updated: StudentCreate, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    student.name = updated.name
    student.age = updated.age
    student.department = updated.department
    student.marks = updated.marks

    db.commit()
    db.refresh(student)
    return student


# Delete Student
@app.delete("/students/{student_id}")
def delete_student(student_id: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    db.delete(student)
    db.commit()

    return {"message": "Student deleted successfully"}

# ==============================
# MINI AI CHATBOT
# ==============================
@app.post("/chat-mini")
def chat_mini(request: ChatRequest, db: Session = Depends(get_db)):
    try:
        students = db.query(Student).all()

        local_response = answer_from_student_data(request.message, students)
        return JSONResponse(status_code=200, content={"response": local_response})
    except Exception as e:
        return JSONResponse(status_code=500, content={"response": f"Error: {str(e)}"})