"""
Service Layer — StudentService
================================
Encapsulates all business logic for Student management.
Depends on StudentRepository interface only (never concrete classes).
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import List, Optional, Dict, Any
from src.student import Student
from repositories.interfaces import StudentRepository


class StudentServiceError(Exception): pass
class StudentNotFoundError(StudentServiceError): pass
class DuplicateEmailError(StudentServiceError): pass
class ValidationError(StudentServiceError): pass


class StudentService:
    """
    Business rules enforced:
      - Email must be unique
      - Email must be a valid format
      - Name cannot be empty
      - Max 1 account per email across all students
    """

    def __init__(self, student_repo: StudentRepository):
        self._repo = student_repo

    # ── Queries ───────────────────────────────────────────────────────────────

    def get_all_students(self) -> List[Student]:
        return self._repo.find_all()

    def get_student_by_id(self, student_id: str) -> Student:
        student = self._repo.find_by_id(student_id)
        if not student:
            raise StudentNotFoundError(f"Student '{student_id}' not found.")
        return student

    def get_student_by_email(self, email: str) -> Optional[Student]:
        return self._repo.find_by_email(email.lower().strip())

    def get_students_by_status(self, status: str) -> List[Student]:
        valid = {"Active", "Suspended", "Graduated", "Withdrawn"}
        if status not in valid:
            raise ValidationError(f"Invalid status '{status}'. Valid: {valid}")
        return self._repo.find_by_status(status)

    def count_students(self) -> int:
        return self._repo.count()

    # ── Commands ──────────────────────────────────────────────────────────────

    def register_student(self, student_id: str, full_name: str,
                         email: str, phone: str = "") -> Student:
        full_name = full_name.strip()
        email = email.lower().strip()
        if not full_name:
            raise ValidationError("Student name cannot be empty.")
        if not self._valid_email(email):
            raise ValidationError(f"Invalid email format: '{email}'")
        if self._repo.find_by_email(email):
            raise DuplicateEmailError(f"Email '{email}' is already registered.")
        if self._repo.exists(student_id):
            raise ValidationError(f"Student ID '{student_id}' already exists.")
        student = Student(student_id, full_name, email, phone)
        self._repo.save(student)
        return student

    def update_profile(self, student_id: str, updates: Dict[str, Any]) -> Student:
        student = self.get_student_by_id(student_id)
        allowed = {"qualifications", "work_experience", "institutions", "phone"}
        unknown = set(updates.keys()) - allowed
        if unknown:
            raise ValidationError(f"Unknown profile fields: {unknown}")
        if "phone" in updates:
            student._Student__phone = updates["phone"]
        if "qualifications" in updates:
            for q in updates["qualifications"]:
                student.profile.add_qualification(q)
        if "work_experience" in updates:
            for e in updates["work_experience"]:
                student.profile.add_work_experience(e)
        if "institutions" in updates:
            for i in updates["institutions"]:
                student.profile.add_institution(i)
        self._repo.save(student)
        return student

    def suspend_student(self, student_id: str) -> Student:
        student = self.get_student_by_id(student_id)
        if student.status == "Suspended":
            raise ValidationError(f"Student '{student_id}' is already suspended.")
        student.status = "Suspended"
        self._repo.save(student)
        return student

    def reactivate_student(self, student_id: str) -> Student:
        student = self.get_student_by_id(student_id)
        if student.status != "Suspended":
            raise ValidationError(f"Student '{student_id}' is not suspended.")
        student.status = "Active"
        self._repo.save(student)
        return student

    def delete_student(self, student_id: str) -> bool:
        if not self._repo.exists(student_id):
            raise StudentNotFoundError(f"Student '{student_id}' not found.")
        return self._repo.delete(student_id)

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _valid_email(email: str) -> bool:
        return bool(re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', email))

    def to_dict(self, student: Student) -> dict:
        return {
            "student_id": student.student_id,
            "full_name": student.full_name,
            "email": student.email,
            "phone": student.phone,
            "status": student.status,
            "registration_date": str(student.registration_date),
            "profile": {
                "qualifications": student.profile.qualifications,
                "work_experience": student.profile.work_experience,
                "institutions": student.profile.institutions,
            }
        }
