"""
Service Layer — RPLApplicationService
========================================
Encapsulates all business logic for RPL application workflows.
Enforces BR-001 through BR-010.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import List, Optional, Dict
from src.rpl_application import RPLApplication, Notification
from src.module_request import ModuleRequest, EvidenceDocument
from repositories.interfaces import (
    RPLApplicationRepository, ModuleRequestRepository,
    EvidenceDocumentRepository, NotificationRepository, StudentRepository,
)


class ApplicationServiceError(Exception): pass
class ApplicationNotFoundError(ApplicationServiceError): pass
class BusinessRuleViolationError(ApplicationServiceError): pass
class ValidationError(ApplicationServiceError): pass


class RPLApplicationService:
    """
    Business rules enforced:
      BR-001 — Max 3 active applications per student
      BR-002 — At least one module request required
      BR-003 — Evidence must be verified before module approval
      BR-004 — Only Pending/UnderReview apps can be withdrawn
    """

    def __init__(self, application_repo: RPLApplicationRepository,
                 module_request_repo: ModuleRequestRepository,
                 evidence_repo: EvidenceDocumentRepository,
                 notification_repo: NotificationRepository,
                 student_repo: StudentRepository):
        self._apps = application_repo
        self._module_requests = module_request_repo
        self._evidence = evidence_repo
        self._notifications = notification_repo
        self._students = student_repo

    # ── Queries ───────────────────────────────────────────────────────────────

    def get_all_applications(self) -> List[RPLApplication]:
        return self._apps.find_all()

    def get_application(self, application_id: str) -> RPLApplication:
        app = self._apps.find_by_id(application_id)
        if not app:
            raise ApplicationNotFoundError(f"Application '{application_id}' not found.")
        return app

    def get_applications_by_student(self, student_id: str) -> List[RPLApplication]:
        return self._apps.find_by_student_id(student_id)

    def get_applications_by_status(self, status: str) -> List[RPLApplication]:
        valid = {"Draft","Pending","UnderReview","Approved",
                 "Rejected","PartiallyApproved","Withdrawn"}
        if status not in valid:
            raise ValidationError(f"Invalid status '{status}'.")
        return self._apps.find_by_status(status)

    def get_active_applications(self, student_id: str) -> List[RPLApplication]:
        return self._apps.find_active_by_student(student_id)

    def count_applications(self) -> int:
        return self._apps.count()

    def get_stats(self) -> dict:
        all_apps = self._apps.find_all()
        by_status = {}
        for app in all_apps:
            by_status[app.status] = by_status.get(app.status, 0) + 1
        return {
            "total": len(all_apps),
            "by_status": by_status,
            "pending": by_status.get("Pending", 0),
            "under_review": by_status.get("UnderReview", 0),
            "approved": by_status.get("Approved", 0),
            "rejected": by_status.get("Rejected", 0),
            "withdrawn": by_status.get("Withdrawn", 0),
        }

    # ── Commands ──────────────────────────────────────────────────────────────

    def submit_application(self, application_id: str, student_id: str,
                           module_requests_data: List[Dict]) -> RPLApplication:
        """Create and submit a new RPL application (BR-001, BR-002)."""
        if not self._students.exists(student_id):
            raise ValidationError(f"Student '{student_id}' does not exist.")

        # BR-001
        active = self._apps.find_active_by_student(student_id)
        if len(active) >= 3:
            raise BusinessRuleViolationError(
                "BR-001: Student already has 3 active applications.")

        # BR-002
        if not module_requests_data:
            raise BusinessRuleViolationError(
                "BR-002: Application must contain at least one module request.")

        app = RPLApplication(application_id, student_id)
        for mr_data in module_requests_data:
            mr = ModuleRequest(
                mr_data["module_request_id"],
                mr_data["module_code"],
                mr_data["module_name"],
                mr_data["credits"],
                mr_data.get("justification", ""),
            )
            app.add_module_request(mr)
            self._module_requests.save(mr, application_id)

        app.submit()
        self._apps.save(app)
        self._save_notifications(app)
        return app

    def withdraw_application(self, application_id: str) -> RPLApplication:
        """Withdraw application (BR-004)."""
        app = self.get_application(application_id)
        try:
            app.withdraw()
        except ValueError as e:
            raise BusinessRuleViolationError(str(e))
        self._apps.save(app)
        self._save_notifications(app)
        return app

    def update_status(self, application_id: str, new_status: str) -> RPLApplication:
        app = self.get_application(application_id)
        valid = {"Pending","UnderReview","Approved","Rejected",
                 "PartiallyApproved","Withdrawn"}
        if new_status not in valid:
            raise ValidationError(f"Invalid status '{new_status}'.")
        app.update_status(new_status)
        self._apps.save(app)
        self._save_notifications(app)
        return app

    def upload_evidence(self, application_id: str, module_request_id: str,
                        document_id: str, file_name: str,
                        file_type: str, file_url: str = "") -> EvidenceDocument:
        app = self.get_application(application_id)
        target_mr = next(
            (mr for mr in app.module_requests
             if mr.module_request_id == module_request_id), None
        )
        if not target_mr:
            raise ValidationError(
                f"Module request '{module_request_id}' not found in application.")
        doc = EvidenceDocument(document_id, file_name, file_type, file_url)
        doc.upload()
        target_mr.attach_evidence(doc)
        self._evidence.save(doc, module_request_id)
        self._apps.save(app)
        return doc

    def verify_evidence(self, application_id: str, document_id: str,
                        action: str, reason: str = "") -> EvidenceDocument:
        if action not in ("verify", "reject"):
            raise ValidationError("Action must be 'verify' or 'reject'.")
        app = self.get_application(application_id)
        for mr in app.module_requests:
            for doc in mr.evidence_documents:
                if doc.document_id == document_id:
                    if action == "verify":
                        doc.verify()
                    else:
                        doc.reject(reason or "Rejected by assessor.")
                    self._evidence.save(doc, mr.module_request_id)
                    self._apps.save(app)
                    return doc
        raise ValidationError(f"Document '{document_id}' not found.")

    def approve_module_request(self, application_id: str,
                                module_request_id: str) -> RPLApplication:
        """Approve a module request — requires verified evidence (BR-003)."""
        app = self.get_application(application_id)
        for mr in app.module_requests:
            if mr.module_request_id == module_request_id:
                if not mr.has_verified_evidence():
                    raise BusinessRuleViolationError(
                        "BR-003: Cannot approve — no verified evidence documents.")
                mr.update_request_status("Approved")
                self._apps.save(app)
                return app
        raise ValidationError(f"Module request '{module_request_id}' not found.")

    def get_notifications_for_student(self, student_id: str) -> List[Notification]:
        return self._notifications.find_by_recipient_id(student_id)

    # ── Serialisation ─────────────────────────────────────────────────────────

    def to_dict(self, app: RPLApplication) -> dict:
        return {
            "application_id": app.application_id,
            "student_id": app.student_id,
            "status": app.status,
            "submission_date": str(app.submission_date) if app.submission_date else None,
            "application_fee": app.application_fee,
            "payment_status": app.payment_status,
            "module_requests": [
                {
                    "module_request_id": mr.module_request_id,
                    "module_code": mr.module_code,
                    "module_name": mr.module_name,
                    "credits": mr.credits,
                    "status": mr.request_status,
                    "justification": mr.justification,
                    "evidence_count": len(mr.evidence_documents),
                    "has_verified_evidence": mr.has_verified_evidence(),
                }
                for mr in app.module_requests
            ],
        }

    def _save_notifications(self, app: RPLApplication) -> None:
        for notif in app.get_notifications():
            self._notifications.save(notif)
