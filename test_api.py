"""
Integration Tests — REST API (Assignment 12)
=============================================
Run: pytest tests/api/test_api.py -v
Uses Flask test client — no server required.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "api"))

import pytest, json
from app import app as flask_app


@pytest.fixture
def client():
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as c:
        yield c

def jpost(client, url, data):
    return client.post(url, data=json.dumps(data), content_type="application/json")

def jput(client, url, data):
    return client.put(url, data=json.dumps(data), content_type="application/json")

def jget(client, url):
    r = client.get(url)
    return json.loads(r.data), r.status_code


# ════════════════════════════════════════════════════════════════════════════════
# System
# ════════════════════════════════════════════════════════════════════════════════

class TestHealth:
    def test_health(self, client):
        data, status = jget(client, "/api/health")
        assert status == 200 and data["success"] is True
        assert data["data"]["status"] == "healthy"


# ════════════════════════════════════════════════════════════════════════════════
# Students API
# ════════════════════════════════════════════════════════════════════════════════

class TestStudentsAPI:
    def test_get_all(self, client):
        data, status = jget(client, "/api/students")
        assert status == 200 and isinstance(data["data"], list)

    def test_create(self, client):
        r = jpost(client, "/api/students", {
            "student_id": "STU-T01", "full_name": "Test Student",
            "email": "t01@rpl.ac.za", "phone": "082-000-0001"
        })
        assert r.status_code == 201
        assert json.loads(r.data)["data"]["student_id"] == "STU-T01"

    def test_create_invalid_email(self, client):
        r = jpost(client, "/api/students", {
            "student_id": "STU-BAD", "full_name": "Bad", "email": "not-email"
        })
        assert r.status_code == 400

    def test_get_by_id(self, client):
        data, status = jget(client, "/api/students/STU-001")
        assert status == 200 and data["data"]["student_id"] == "STU-001"

    def test_not_found(self, client):
        _, status = jget(client, "/api/students/GHOST-999")
        assert status == 404

    def test_update(self, client):
        r = jput(client, "/api/students/STU-001", {"qualifications": ["BTech IT"]})
        assert r.status_code == 200

    def test_suspend(self, client):
        jpost(client, "/api/students", {
            "student_id": "STU-SUSP", "full_name": "Susp", "email": "susp@rpl.ac.za"
        })
        r = jpost(client, "/api/students/STU-SUSP/suspend", {})
        assert r.status_code == 200
        assert json.loads(r.data)["data"]["status"] == "Suspended"

    def test_reactivate(self, client):
        jpost(client, "/api/students", {
            "student_id": "STU-REACT", "full_name": "React", "email": "react@rpl.ac.za"
        })
        jpost(client, "/api/students/STU-REACT/suspend", {})
        r = jpost(client, "/api/students/STU-REACT/reactivate", {})
        assert r.status_code == 200
        assert json.loads(r.data)["data"]["status"] == "Active"

    def test_delete(self, client):
        jpost(client, "/api/students", {
            "student_id": "STU-DEL", "full_name": "Del", "email": "del@rpl.ac.za"
        })
        r = client.delete("/api/students/STU-DEL")
        assert r.status_code == 200
        _, status = jget(client, "/api/students/STU-DEL")
        assert status == 404

    def test_filter_by_status(self, client):
        data, status = jget(client, "/api/students?status=Active")
        assert status == 200


# ════════════════════════════════════════════════════════════════════════════════
# Applications API
# ════════════════════════════════════════════════════════════════════════════════

class TestApplicationsAPI:
    def _submit(self, client, app_id):
        return jpost(client, "/api/applications", {
            "application_id": app_id,
            "student_id": "STU-001",
            "module_requests": [{
                "module_request_id": f"MR-{app_id}",
                "module_code": "CS301",
                "module_name": "Data Structures",
                "credits": 16,
                "justification": "5 years experience."
            }]
        })

    def test_get_all(self, client):
        data, status = jget(client, "/api/applications")
        assert status == 200

    def test_stats(self, client):
        data, status = jget(client, "/api/applications/stats")
        assert status == 200 and "total" in data["data"]

    def test_submit(self, client):
        r = self._submit(client, "APP-API-01")
        assert r.status_code == 201
        assert json.loads(r.data)["data"]["status"] == "Pending"

    def test_submit_br002_empty(self, client):
        r = jpost(client, "/api/applications", {
            "application_id": "APP-EMPTY", "student_id": "STU-001",
            "module_requests": []
        })
        assert r.status_code == 400
        assert "BR-002" in json.loads(r.data)["error"]

    def test_get_by_id(self, client):
        self._submit(client, "APP-API-02")
        data, status = jget(client, "/api/applications/APP-API-02")
        assert status == 200 and data["data"]["application_id"] == "APP-API-02"

    def test_not_found(self, client):
        _, status = jget(client, "/api/applications/GHOST-APP")
        assert status == 404

    def test_withdraw(self, client):
        self._submit(client, "APP-API-03")
        r = jpost(client, "/api/applications/APP-API-03/withdraw", {})
        assert r.status_code == 200
        assert json.loads(r.data)["data"]["status"] == "Withdrawn"

    def test_br004_withdraw_approved(self, client):
        self._submit(client, "APP-API-04")
        jput(client, "/api/applications/APP-API-04/status", {"status": "Approved"})
        r = jpost(client, "/api/applications/APP-API-04/withdraw", {})
        assert r.status_code == 400
        assert "BR-004" in json.loads(r.data)["error"]

    def test_update_status(self, client):
        self._submit(client, "APP-API-05")
        r = jput(client, "/api/applications/APP-API-05/status", {"status": "UnderReview"})
        assert r.status_code == 200
        assert json.loads(r.data)["data"]["status"] == "UnderReview"

    def test_invalid_status(self, client):
        # APP-API-04 was approved in test_br004, so it exists and is not active
        # Try setting an invalid status string on it
        r = jput(client, "/api/applications/APP-API-04/status", {"status": "Flying"})
        assert r.status_code == 400
        assert json.loads(r.data)["success"] is False

    def test_upload_evidence(self, client):
        # Withdraw earlier apps first to free BR-001 slots
        for aid in ["APP-API-01", "APP-API-02", "APP-API-05"]:
            jpost(client, f"/api/applications/{aid}/withdraw", {})
        self._submit(client, "APP-API-07")
        app_data, status = jget(client, "/api/applications/APP-API-07")
        assert status == 200, f"Expected 200, got {status}"
        mr_id = app_data["data"]["module_requests"][0]["module_request_id"]
        r = jpost(client, "/api/applications/APP-API-07/evidence", {
            "module_request_id": mr_id,
            "document_id": "D-API-01",
            "file_name": "Transcript.pdf",
            "file_type": "pdf"
        })
        assert r.status_code == 201
        assert json.loads(r.data)["data"]["verification_status"] == "Uploaded"

    def test_verify_evidence(self, client):
        self._submit(client, "APP-API-08")
        app_data, status = jget(client, "/api/applications/APP-API-08")
        assert status == 200, f"Expected 200, got {status}"
        mr_id = app_data["data"]["module_requests"][0]["module_request_id"]
        jpost(client, "/api/applications/APP-API-08/evidence", {
            "module_request_id": mr_id, "document_id": "D-API-02",
            "file_name": "Cert.pdf", "file_type": "pdf"
        })
        r = jpost(client, "/api/applications/APP-API-08/evidence/D-API-02/verify",
                  {"action": "verify"})
        assert r.status_code == 200
        assert json.loads(r.data)["data"]["verification_status"] == "Verified"

    def test_filter_by_student(self, client):
        data, status = jget(client, "/api/applications?student_id=STU-001")
        assert status == 200

    def test_filter_by_status(self, client):
        data, status = jget(client, "/api/applications?status=Pending")
        assert status == 200


# ════════════════════════════════════════════════════════════════════════════════
# Assessors API
# ════════════════════════════════════════════════════════════════════════════════

class TestAssessorsAPI:
    def test_get_all(self, client):
        data, status = jget(client, "/api/assessors")
        assert status == 200 and len(data["data"]) >= 2

    def test_get_available(self, client):
        data, status = jget(client, "/api/assessors?available=true")
        assert status == 200

    def test_get_by_id(self, client):
        data, status = jget(client, "/api/assessors/ASSR-001")
        assert status == 200 and data["data"]["assessor_id"] == "ASSR-001"

    def test_not_found(self, client):
        _, status = jget(client, "/api/assessors/GHOST")
        assert status == 404

    def test_create(self, client):
        r = jpost(client, "/api/assessors", {
            "assessor_id": "ASSR-T01", "full_name": "Dr. Test",
            "email": "test@rpl.ac.za", "department": "Math", "qualification": "PhD"
        })
        assert r.status_code == 201

    def test_update_availability(self, client):
        r = jput(client, "/api/assessors/ASSR-001/availability", {"status": "OnLeave"})
        assert r.status_code == 200
        assert json.loads(r.data)["data"]["availability_status"] == "OnLeave"
        jput(client, "/api/assessors/ASSR-001/availability", {"status": "Available"})

    def test_invalid_availability(self, client):
        r = jput(client, "/api/assessors/ASSR-001/availability", {"status": "Napping"})
        assert r.status_code == 400

    def test_submit_report(self, client):
        jpost(client, "/api/applications", {
            "application_id": "APP-RPT-01", "student_id": "STU-001",
            "module_requests": [{
                "module_request_id": "MR-RPT-01",
                "module_code": "CS301", "module_name": "DS",
                "credits": 16, "justification": "exp"
            }]
        })
        r = jpost(client, "/api/assessors/ASSR-001/reports", {
            "application_id": "APP-RPT-01",
            "recommendation": "Approve all modules",
            "comments": "Strong evidence.",
            "decision": "Approved"
        })
        assert r.status_code == 201
        assert json.loads(r.data)["data"]["final_decision"] == "Approved"

    def test_get_reports(self, client):
        data, status = jget(client, "/api/assessors/ASSR-001/reports")
        assert status == 200


# ════════════════════════════════════════════════════════════════════════════════
# Modules API
# ════════════════════════════════════════════════════════════════════════════════

class TestModulesAPI:
    def test_get_all(self, client):
        data, status = jget(client, "/api/modules")
        assert status == 200 and len(data["data"]) >= 5

    def test_get_active_only(self, client):
        data, status = jget(client, "/api/modules?active_only=true")
        assert status == 200

    def test_get_by_code(self, client):
        data, status = jget(client, "/api/modules/CS301")
        assert status == 200 and data["data"]["module_code"] == "CS301"

    def test_not_found(self, client):
        _, status = jget(client, "/api/modules/GHOST999")
        assert status == 404

    def test_create(self, client):
        r = jpost(client, "/api/modules", {
            "module_code": "ML501", "module_name": "Machine Learning",
            "credits": 20, "faculty": "Engineering", "nqf_level": 7
        })
        assert r.status_code == 201
        assert json.loads(r.data)["data"]["module_code"] == "ML501"

    def test_create_duplicate(self, client):
        r = jpost(client, "/api/modules", {
            "module_code": "CS301", "module_name": "Dupe",
            "credits": 12, "faculty": "Eng", "nqf_level": 6
        })
        assert r.status_code == 400

    def test_update(self, client):
        r = jput(client, "/api/modules/CS301", {"module_name": "Advanced DS", "credits": 20})
        assert r.status_code == 200

    def test_deactivate(self, client):
        jpost(client, "/api/modules", {
            "module_code": "TEMP001", "module_name": "Temp",
            "credits": 12, "faculty": "Test", "nqf_level": 5
        })
        r = client.delete("/api/modules/TEMP001")
        assert r.status_code == 200
        assert json.loads(r.data)["data"]["is_active"] is False

    def test_eligibility_pass(self, client):
        data, status = jget(client, "/api/modules/NET101/eligibility?student_nqf_level=6")
        assert status == 200 and data["data"]["eligible"] is True

    def test_eligibility_fail(self, client):
        data, status = jget(client, "/api/modules/CS301/eligibility?student_nqf_level=4")
        assert status == 200 and data["data"]["eligible"] is False

    def test_eligibility_missing_param(self, client):
        _, status = jget(client, "/api/modules/CS301/eligibility")
        assert status == 400

    def test_filter_by_faculty(self, client):
        data, status = jget(client, "/api/modules?faculty=Business")
        assert status == 200

    def test_filter_by_nqf(self, client):
        data, status = jget(client, "/api/modules?nqf_level=6")
        assert status == 200
