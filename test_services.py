"""
Unit Tests — Service Layer (Assignment 12)
==========================================
Run: pytest tests/services/test_services.py -v
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import pytest
from factories.repository_factory import RepositoryFactory
from services.student_service import StudentService, StudentNotFoundError, DuplicateEmailError, ValidationError
from services.application_service import RPLApplicationService, ApplicationNotFoundError, BusinessRuleViolationError, ValidationError as AValError
from services.assessor_service import AssessorService, AcademicModuleService, AssessorNotFoundError, ModuleNotFoundError, ValidationError as AsValError


@pytest.fixture
def student_svc():
    return StudentService(RepositoryFactory.get_student_repository("memory"))

@pytest.fixture
def app_svc():
    student_repo = RepositoryFactory.get_student_repository("memory")
    from src.student import Student
    student_repo.save(Student("STU-001", "Thabo Nkosi", "thabo@rpl.ac.za"))
    return RPLApplicationService(
        RepositoryFactory.get_application_repository("memory"),
        RepositoryFactory.get_module_request_repository("memory"),
        RepositoryFactory.get_evidence_repository("memory"),
        RepositoryFactory.get_notification_repository("memory"),
        student_repo,
    )

@pytest.fixture
def assessor_svc():
    return AssessorService(
        RepositoryFactory.get_assessor_repository("memory"),
        RepositoryFactory.get_application_repository("memory"),
        RepositoryFactory.get_assessment_report_repository("memory"),
    )

@pytest.fixture
def module_svc():
    return AcademicModuleService(RepositoryFactory.get_academic_module_repository("memory"))

def _mr(n=1):
    return [{"module_request_id": f"MR-00{i}", "module_code": f"CS{300+i}",
             "module_name": f"Module {i}", "credits": 16,
             "justification": "Industry exp."} for i in range(1, n+1)]


# ════════════════════════════════════════════════════════════════════════════════
# StudentService
# ════════════════════════════════════════════════════════════════════════════════

class TestStudentService:
    def test_register(self, student_svc):
        s = student_svc.register_student("STU-001", "Thabo", "t@test.com")
        assert s.student_id == "STU-001"

    def test_duplicate_email(self, student_svc):
        student_svc.register_student("STU-001", "A", "dup@test.com")
        with pytest.raises(DuplicateEmailError):
            student_svc.register_student("STU-002", "B", "dup@test.com")

    def test_invalid_email(self, student_svc):
        with pytest.raises(ValidationError, match="Invalid email"):
            student_svc.register_student("STU-001", "A", "not-email")

    def test_empty_name(self, student_svc):
        with pytest.raises(ValidationError, match="name cannot be empty"):
            student_svc.register_student("STU-001", "  ", "a@test.com")

    def test_get_by_id(self, student_svc):
        student_svc.register_student("STU-001", "A", "a@test.com")
        assert student_svc.get_student_by_id("STU-001").email == "a@test.com"

    def test_not_found(self, student_svc):
        with pytest.raises(StudentNotFoundError):
            student_svc.get_student_by_id("GHOST")

    def test_get_all(self, student_svc):
        student_svc.register_student("STU-001", "A", "a@test.com")
        student_svc.register_student("STU-002", "B", "b@test.com")
        assert len(student_svc.get_all_students()) == 2

    def test_invalid_status(self, student_svc):
        with pytest.raises(ValidationError):
            student_svc.get_students_by_status("Flying")

    def test_suspend(self, student_svc):
        student_svc.register_student("STU-001", "A", "a@test.com")
        s = student_svc.suspend_student("STU-001")
        assert s.status == "Suspended"

    def test_suspend_twice_raises(self, student_svc):
        student_svc.register_student("STU-001", "A", "a@test.com")
        student_svc.suspend_student("STU-001")
        with pytest.raises(ValidationError, match="already suspended"):
            student_svc.suspend_student("STU-001")

    def test_reactivate(self, student_svc):
        student_svc.register_student("STU-001", "A", "a@test.com")
        student_svc.suspend_student("STU-001")
        s = student_svc.reactivate_student("STU-001")
        assert s.status == "Active"

    def test_delete(self, student_svc):
        student_svc.register_student("STU-001", "A", "a@test.com")
        student_svc.delete_student("STU-001")
        with pytest.raises(StudentNotFoundError):
            student_svc.get_student_by_id("STU-001")

    def test_delete_nonexistent(self, student_svc):
        with pytest.raises(StudentNotFoundError):
            student_svc.delete_student("GHOST")

    def test_update_profile(self, student_svc):
        student_svc.register_student("STU-001", "A", "a@test.com")
        s = student_svc.update_profile("STU-001", {"qualifications": ["BSc CS"]})
        assert "BSc CS" in s.profile.qualifications

    def test_update_unknown_field(self, student_svc):
        student_svc.register_student("STU-001", "A", "a@test.com")
        with pytest.raises(ValidationError, match="Unknown profile fields"):
            student_svc.update_profile("STU-001", {"zodiac": "Aries"})

    def test_to_dict(self, student_svc):
        student_svc.register_student("STU-001", "A", "a@test.com")
        d = student_svc.to_dict(student_svc.get_student_by_id("STU-001"))
        assert "profile" in d and "qualifications" in d["profile"]

    def test_count(self, student_svc):
        assert student_svc.count_students() == 0
        student_svc.register_student("STU-001", "A", "a@test.com")
        assert student_svc.count_students() == 1


# ════════════════════════════════════════════════════════════════════════════════
# RPLApplicationService
# ════════════════════════════════════════════════════════════════════════════════

class TestRPLApplicationService:
    def test_submit(self, app_svc):
        app = app_svc.submit_application("APP-001", "STU-001", _mr(1))
        assert app.status == "Pending"

    def test_submit_unknown_student(self, app_svc):
        with pytest.raises(AValError, match="does not exist"):
            app_svc.submit_application("APP-001", "GHOST", _mr(1))

    def test_br002_no_modules(self, app_svc):
        with pytest.raises(BusinessRuleViolationError, match="BR-002"):
            app_svc.submit_application("APP-001", "STU-001", [])

    def test_br001_max_three(self, app_svc):
        for i in range(3):
            app_svc.submit_application(f"APP-00{i+1}", "STU-001", _mr(1))
        with pytest.raises(BusinessRuleViolationError, match="BR-001"):
            app_svc.submit_application("APP-004", "STU-001", _mr(1))

    def test_get_application(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        assert app_svc.get_application("APP-001").student_id == "STU-001"

    def test_get_not_found(self, app_svc):
        with pytest.raises(ApplicationNotFoundError):
            app_svc.get_application("GHOST")

    def test_withdraw(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        w = app_svc.withdraw_application("APP-001")
        assert w.status == "Withdrawn"

    def test_br004_cannot_withdraw_approved(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        app_svc.update_status("APP-001", "Approved")
        with pytest.raises(BusinessRuleViolationError, match="BR-004"):
            app_svc.withdraw_application("APP-001")

    def test_upload_evidence(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        mr_id = app_svc.get_application("APP-001").module_requests[0].module_request_id
        doc = app_svc.upload_evidence("APP-001", mr_id, "D001", "Cert.pdf", "pdf")
        assert doc.verification_status == "Uploaded"

    def test_verify_evidence(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        mr_id = app_svc.get_application("APP-001").module_requests[0].module_request_id
        app_svc.upload_evidence("APP-001", mr_id, "D001", "Cert.pdf", "pdf")
        doc = app_svc.verify_evidence("APP-001", "D001", "verify")
        assert doc.verification_status == "Verified"

    def test_reject_evidence(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        mr_id = app_svc.get_application("APP-001").module_requests[0].module_request_id
        app_svc.upload_evidence("APP-001", mr_id, "D001", "Cert.pdf", "pdf")
        doc = app_svc.verify_evidence("APP-001", "D001", "reject", "Illegible")
        assert doc.verification_status == "Rejected"

    def test_br003_no_evidence(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        mr_id = app_svc.get_application("APP-001").module_requests[0].module_request_id
        with pytest.raises(BusinessRuleViolationError, match="BR-003"):
            app_svc.approve_module_request("APP-001", mr_id)

    def test_approve_with_verified_evidence(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        mr_id = app_svc.get_application("APP-001").module_requests[0].module_request_id
        app_svc.upload_evidence("APP-001", mr_id, "D001", "Cert.pdf", "pdf")
        app_svc.verify_evidence("APP-001", "D001", "verify")
        updated = app_svc.approve_module_request("APP-001", mr_id)
        assert updated is not None

    def test_stats(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        stats = app_svc.get_stats()
        assert stats["total"] == 1 and stats["pending"] == 1

    def test_invalid_status(self, app_svc):
        app_svc.submit_application("APP-001", "STU-001", _mr(1))
        with pytest.raises(AValError):
            app_svc.update_status("APP-001", "Flying")


# ════════════════════════════════════════════════════════════════════════════════
# AssessorService
# ════════════════════════════════════════════════════════════════════════════════

class TestAssessorService:
    def test_register(self, assessor_svc):
        a = assessor_svc.register_assessor("ASSR-001", "Prof A", "a@test.com", "CS", "PhD")
        assert a.availability_status == "Available"

    def test_duplicate_id(self, assessor_svc):
        assessor_svc.register_assessor("ASSR-001", "A", "a@test.com", "CS", "PhD")
        with pytest.raises(AsValError):
            assessor_svc.register_assessor("ASSR-001", "B", "b@test.com", "CS", "PhD")

    def test_get_not_found(self, assessor_svc):
        with pytest.raises(AssessorNotFoundError):
            assessor_svc.get_assessor("GHOST")

    def test_get_available(self, assessor_svc):
        assessor_svc.register_assessor("ASSR-001", "A", "a@test.com", "CS", "PhD")
        assessor_svc.register_assessor("ASSR-002", "B", "b@test.com", "Eng", "MSc")
        assessor_svc.update_availability("ASSR-002", "OnLeave")
        assert len(assessor_svc.get_available_assessors()) == 1

    def test_invalid_availability(self, assessor_svc):
        assessor_svc.register_assessor("ASSR-001", "A", "a@test.com", "CS", "PhD")
        with pytest.raises(AsValError):
            assessor_svc.update_availability("ASSR-001", "Napping")

    def test_to_dict(self, assessor_svc):
        assessor_svc.register_assessor("ASSR-001", "A", "a@test.com", "CS", "PhD")
        d = assessor_svc.to_dict(assessor_svc.get_assessor("ASSR-001"))
        assert "availability_status" in d


# ════════════════════════════════════════════════════════════════════════════════
# AcademicModuleService
# ════════════════════════════════════════════════════════════════════════════════

class TestAcademicModuleService:
    def test_create(self, module_svc):
        m = module_svc.create_module("CS301", "Data Structures", 16, "Eng", 6)
        assert m.is_active is True

    def test_duplicate(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Eng", 6)
        with pytest.raises(AsValError, match="already exists"):
            module_svc.create_module("CS301", "DS2", 12, "Eng", 5)

    def test_invalid_credits(self, module_svc):
        with pytest.raises(AsValError, match="Credits"):
            module_svc.create_module("CS999", "X", 0, "Eng", 6)

    def test_invalid_nqf(self, module_svc):
        with pytest.raises(AsValError, match="NQF"):
            module_svc.create_module("CS999", "X", 12, "Eng", 15)

    def test_get_not_found(self, module_svc):
        with pytest.raises(ModuleNotFoundError):
            module_svc.get_module("GHOST")

    def test_eligibility_pass(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Eng", 6)
        assert module_svc.check_eligibility("CS301", 6)["eligible"] is True

    def test_eligibility_fail(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Eng", 6)
        assert module_svc.check_eligibility("CS301", 4)["eligible"] is False

    def test_deactivate(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Eng", 6)
        m = module_svc.deactivate_module("CS301")
        assert m.is_active is False

    def test_deactivate_twice(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Eng", 6)
        module_svc.deactivate_module("CS301")
        with pytest.raises(AsValError, match="already inactive"):
            module_svc.deactivate_module("CS301")

    def test_update(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Eng", 6)
        m = module_svc.update_module("CS301", {"module_name": "Advanced DS", "credits": 20})
        assert m.module_name == "Advanced DS"

    def test_update_unknown_field(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Eng", 6)
        with pytest.raises(AsValError, match="Unknown fields"):
            module_svc.update_module("CS301", {"colour": "blue"})

    def test_get_active_only(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Eng", 6)
        module_svc.create_module("CS401", "SE", 16, "Eng", 6)
        module_svc.deactivate_module("CS401")
        assert len(module_svc.get_active_modules()) == 1

    def test_filter_by_faculty(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Engineering", 6)
        module_svc.create_module("PM301", "PM", 12, "Business", 6)
        assert len(module_svc.get_modules_by_faculty("Engineering")) == 1

    def test_filter_by_nqf(self, module_svc):
        module_svc.create_module("CS301", "DS", 16, "Eng", 6)
        module_svc.create_module("ML501", "ML", 20, "Eng", 7)
        assert len(module_svc.get_modules_by_nqf_level(6)) == 1
