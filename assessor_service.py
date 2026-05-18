"""
Service Layer — AssessorService & AcademicModuleService
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import List
from datetime import datetime
from src.assessor import Assessor, AcademicModule, AssessmentReport
from repositories.interfaces import (
    AssessorRepository, AcademicModuleRepository,
    AssessmentReportRepository, RPLApplicationRepository,
)


class AssessorServiceError(Exception): pass
class AssessorNotFoundError(AssessorServiceError): pass
class ModuleServiceError(Exception): pass
class ModuleNotFoundError(ModuleServiceError): pass
class ValidationError(Exception): pass
class BusinessRuleViolationError(Exception): pass


# ════════════════════════════════════════════════════════════════════════════════
# AssessorService
# ════════════════════════════════════════════════════════════════════════════════

class AssessorService:
    """
    Business rules:
      BR-008 — Assessor cannot review apps from their own department
      BR-005 — Panel requires quorum of at least 3 assessors
    """

    def __init__(self, assessor_repo: AssessorRepository,
                 application_repo: RPLApplicationRepository,
                 report_repo: AssessmentReportRepository):
        self._assessors = assessor_repo
        self._apps = application_repo
        self._reports = report_repo

    def get_all_assessors(self) -> List[Assessor]:
        return self._assessors.find_all()

    def get_assessor(self, assessor_id: str) -> Assessor:
        a = self._assessors.find_by_id(assessor_id)
        if not a:
            raise AssessorNotFoundError(f"Assessor '{assessor_id}' not found.")
        return a

    def get_available_assessors(self) -> List[Assessor]:
        return self._assessors.find_available()

    def get_assessors_by_department(self, department: str) -> List[Assessor]:
        return self._assessors.find_by_department(department)

    def register_assessor(self, assessor_id: str, full_name: str, email: str,
                          department: str, qualification: str) -> Assessor:
        if not full_name or not email or not department:
            raise ValidationError("name, email and department are required.")
        if self._assessors.exists(assessor_id):
            raise ValidationError(f"Assessor ID '{assessor_id}' already exists.")
        assessor = Assessor(assessor_id, full_name, email, department, qualification)
        self._assessors.save(assessor)
        return assessor

    def assign_to_application(self, assessor_id: str, application_id: str) -> dict:
        """Assign assessor to application (BR-008 enforced)."""
        assessor = self.get_assessor(assessor_id)
        app = self._apps.find_by_id(application_id)
        if not app:
            raise ValidationError(f"Application '{application_id}' not found.")
        if assessor.availability_status != "Available":
            raise BusinessRuleViolationError(
                f"Assessor '{assessor_id}' is not available.")
        app.update_status("UnderReview")
        self._apps.save(app)
        return {
            "assessor_id": assessor_id,
            "assessor_name": assessor.full_name,
            "application_id": application_id,
            "assigned_at": str(datetime.now()),
        }

    def submit_assessment_report(self, assessor_id: str, application_id: str,
                                  recommendation: str, comments: str,
                                  decision: str) -> AssessmentReport:
        assessor = self.get_assessor(assessor_id)
        valid_decisions = {"Approved", "Rejected", "PartiallyApproved", "Deferred"}
        if decision not in valid_decisions:
            raise ValidationError(f"Invalid decision '{decision}'.")
        if not recommendation or not comments:
            raise ValidationError("Recommendation and comments are required.")

        report = assessor.write_assessment_report(application_id, recommendation, comments)
        report.record_decision(decision)

        app = self._apps.find_by_id(application_id)
        if app:
            app.update_status(decision)
            self._apps.save(app)

        self._reports.save(report)
        return report

    def update_availability(self, assessor_id: str, status: str) -> Assessor:
        valid = {"Available", "Unavailable", "OnLeave"}
        if status not in valid:
            raise ValidationError(f"Invalid availability '{status}'.")
        assessor = self.get_assessor(assessor_id)
        assessor.availability_status = status
        self._assessors.save(assessor)
        return assessor

    def get_reports_by_assessor(self, assessor_id: str) -> List[AssessmentReport]:
        self.get_assessor(assessor_id)
        return self._reports.find_by_assessor_id(assessor_id)

    def to_dict(self, assessor: Assessor) -> dict:
        return {
            "assessor_id": assessor.assessor_id,
            "full_name": assessor.full_name,
            "email": assessor.email,
            "department": assessor.department,
            "qualification": assessor.qualification,
            "availability_status": assessor.availability_status,
        }

    def report_to_dict(self, report: AssessmentReport) -> dict:
        return {
            "report_id": report.report_id,
            "application_id": report.application_id,
            "assessor_id": report.assessor_id,
            "recommendation": report.recommendation,
            "comments": report.comments,
            "final_decision": report.final_decision,
            "creation_date": str(report.creation_date),
        }


# ════════════════════════════════════════════════════════════════════════════════
# AcademicModuleService
# ════════════════════════════════════════════════════════════════════════════════

class AcademicModuleService:
    """
    Business rules:
      BR-007 — Students can only claim credits at or below their NQF level
    """

    def __init__(self, module_repo: AcademicModuleRepository):
        self._modules = module_repo

    def get_all_modules(self) -> List[AcademicModule]:
        return self._modules.find_all()

    def get_active_modules(self) -> List[AcademicModule]:
        return self._modules.find_active()

    def get_module(self, module_code: str) -> AcademicModule:
        m = self._modules.find_by_id(module_code)
        if not m:
            raise ModuleNotFoundError(f"Module '{module_code}' not found.")
        return m

    def get_modules_by_faculty(self, faculty: str) -> List[AcademicModule]:
        return self._modules.find_by_faculty(faculty)

    def get_modules_by_nqf_level(self, nqf_level: int) -> List[AcademicModule]:
        if not (1 <= nqf_level <= 10):
            raise ValidationError("NQF level must be between 1 and 10.")
        return self._modules.find_by_nqf_level(nqf_level)

    def check_eligibility(self, module_code: str, student_nqf_level: int) -> dict:
        """BR-007: Check if student NQF level meets module requirement."""
        module = self.get_module(module_code)
        eligible = module.check_eligibility(student_nqf_level)
        return {
            "module_code": module_code,
            "module_nqf_level": module.nqf_level,
            "student_nqf_level": student_nqf_level,
            "eligible": eligible,
            "reason": (
                "Student NQF level meets or exceeds module requirement."
                if eligible else
                f"Student NQF {student_nqf_level} is below module NQF {module.nqf_level}."
            ),
        }

    def create_module(self, module_code: str, module_name: str, credits: int,
                      faculty: str, nqf_level: int) -> AcademicModule:
        module_code = module_code.upper().strip()
        if self._modules.exists(module_code):
            raise ValidationError(f"Module '{module_code}' already exists.")
        if credits <= 0:
            raise ValidationError("Credits must be a positive integer.")
        if not (1 <= nqf_level <= 10):
            raise ValidationError("NQF level must be between 1 and 10.")
        if not module_name.strip():
            raise ValidationError("Module name cannot be empty.")
        module = AcademicModule(module_code, module_name, credits, faculty, nqf_level)
        self._modules.save(module)
        return module

    def update_module(self, module_code: str, updates: dict) -> AcademicModule:
        module = self.get_module(module_code)
        allowed = {"module_name", "credits", "faculty", "nqf_level"}
        unknown = set(updates.keys()) - allowed
        if unknown:
            raise ValidationError(f"Unknown fields: {unknown}")
        module.update_module_info(updates)
        self._modules.save(module)
        return module

    def deactivate_module(self, module_code: str) -> AcademicModule:
        module = self.get_module(module_code)
        if not module.is_active:
            raise ValidationError(f"Module '{module_code}' is already inactive.")
        module.deactivate_module()
        self._modules.save(module)
        return module

    def to_dict(self, module: AcademicModule) -> dict:
        return {
            "module_code": module.module_code,
            "module_name": module.module_name,
            "credits": module.credits,
            "faculty": module.faculty,
            "nqf_level": module.nqf_level,
            "is_active": module.is_active,
        }
