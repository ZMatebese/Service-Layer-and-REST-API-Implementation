"""
RPL System — REST API (Assignment 12)
=======================================
Flask application exposing the full service layer via RESTful endpoints.

Run:
    pip install flask flask-cors flasgger
    python api/app.py

Swagger UI: http://localhost:5000/apidocs/
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, jsonify, request
from flask_cors import CORS
from flasgger import Swagger

from factories.repository_factory import RepositoryFactory
from services.student_service import (
    StudentService, StudentNotFoundError, DuplicateEmailError,
    ValidationError as SValError
)
from services.application_service import (
    RPLApplicationService, ApplicationNotFoundError,
    BusinessRuleViolationError, ValidationError as AValError
)
from services.assessor_service import (
    AssessorService, AcademicModuleService,
    AssessorNotFoundError, ModuleNotFoundError,
    ValidationError as AsValError, BusinessRuleViolationError as AssBRError
)

# ─── App setup ────────────────────────────────────────────────────────────────

app = Flask(__name__)
CORS(app)

swagger_template = {
    "swagger": "2.0",
    "info": {
        "title": "RPL System API",
        "description": (
            "## Recognition of Prior Learning — REST API\n\n"
            "Full CRUD + business workflow endpoints for:\n"
            "- **Students** — registration, profile, status management\n"
            "- **Applications** — submit, withdraw, evidence upload/verify, decisions\n"
            "- **Assessors** — register, assign, submit reports\n"
            "- **Academic Modules** — configure, eligibility checks (BR-007)\n\n"
            "### Business Rules Enforced\n"
            "| Rule | Description |\n"
            "|------|-------------|\n"
            "| BR-001 | Max 3 active applications per student |\n"
            "| BR-002 | At least one module request per application |\n"
            "| BR-003 | Verified evidence required before module approval |\n"
            "| BR-004 | Only Pending/UnderReview apps can be withdrawn |\n"
            "| BR-007 | Student NQF level must meet module requirement |\n"
            "| BR-008 | Assessors cannot review their own department's apps |"
        ),
        "version": "1.0.0",
        "contact": {"email": "admin@rpl.ac.za"},
        "license": {"name": "MIT"},
    },
    "basePath": "/api",
    "schemes": ["http"],
    "consumes": ["application/json"],
    "produces": ["application/json"],
    "tags": [
        {"name": "Students",     "description": "Student registration and profile management"},
        {"name": "Applications", "description": "RPL application lifecycle management"},
        {"name": "Assessors",    "description": "Assessor management and report submission"},
        {"name": "Modules",      "description": "Academic module configuration and eligibility"},
        {"name": "System",       "description": "Health and system info"},
    ],
    "definitions": {
        "SuccessResponse": {
            "type": "object",
            "properties": {
                "success": {"type": "boolean", "example": True},
                "data":    {"type": "object"},
            }
        },
        "ErrorResponse": {
            "type": "object",
            "properties": {
                "success": {"type": "boolean", "example": False},
                "error":   {"type": "string", "example": "Resource not found"},
            }
        },
        "Student": {
            "type": "object",
            "properties": {
                "student_id":        {"type": "string", "example": "STU-001"},
                "full_name":         {"type": "string", "example": "Thabo Nkosi"},
                "email":             {"type": "string", "example": "thabo@rpl.ac.za"},
                "phone":             {"type": "string", "example": "082-111-2222"},
                "status":            {"type": "string", "example": "Active"},
                "registration_date": {"type": "string"},
                "profile":           {"type": "object"},
            }
        },
        "Application": {
            "type": "object",
            "properties": {
                "application_id":  {"type": "string", "example": "APP-001"},
                "student_id":      {"type": "string", "example": "STU-001"},
                "status":          {"type": "string", "example": "Pending"},
                "application_fee": {"type": "number", "example": 650.0},
                "module_requests": {"type": "array", "items": {"type": "object"}},
            }
        },
        "Assessor": {
            "type": "object",
            "properties": {
                "assessor_id":         {"type": "string", "example": "ASSR-001"},
                "full_name":           {"type": "string", "example": "Prof. Moosa"},
                "email":               {"type": "string", "example": "moosa@rpl.ac.za"},
                "department":          {"type": "string", "example": "Computer Science"},
                "qualification":       {"type": "string", "example": "PhD"},
                "availability_status": {"type": "string", "example": "Available"},
            }
        },
        "Module": {
            "type": "object",
            "properties": {
                "module_code": {"type": "string", "example": "CS301"},
                "module_name": {"type": "string", "example": "Data Structures"},
                "credits":     {"type": "integer", "example": 16},
                "faculty":     {"type": "string", "example": "Engineering"},
                "nqf_level":   {"type": "integer", "example": 6},
                "is_active":   {"type": "boolean", "example": True},
            }
        },
    }
}

swagger = Swagger(app, template=swagger_template)

# ─── Dependency wiring ────────────────────────────────────────────────────────

student_repo  = RepositoryFactory.get_student_repository("memory")
app_repo      = RepositoryFactory.get_application_repository("memory")
mr_repo       = RepositoryFactory.get_module_request_repository("memory")
ev_repo       = RepositoryFactory.get_evidence_repository("memory")
assr_repo     = RepositoryFactory.get_assessor_repository("memory")
mod_repo      = RepositoryFactory.get_academic_module_repository("memory")
rpt_repo      = RepositoryFactory.get_assessment_report_repository("memory")
notif_repo    = RepositoryFactory.get_notification_repository("memory")

student_svc   = StudentService(student_repo)
app_svc       = RPLApplicationService(app_repo, mr_repo, ev_repo, notif_repo, student_repo)
assessor_svc  = AssessorService(assr_repo, app_repo, rpt_repo)
module_svc    = AcademicModuleService(mod_repo)

# ─── Seed data ────────────────────────────────────────────────────────────────

def seed():
    try:
        student_svc.register_student("STU-001", "Thabo Nkosi",   "thabo@rpl.ac.za",   "082-111-2222")
        student_svc.register_student("STU-002", "Lerato Dlamini","lerato@rpl.ac.za",  "083-222-3333")
        assessor_svc.register_assessor("ASSR-001","Prof. Fatima Moosa","fatima@rpl.ac.za","Computer Science","PhD CS")
        assessor_svc.register_assessor("ASSR-002","Dr. James Sithole","james@rpl.ac.za","Engineering","MEng")
        module_svc.create_module("CS301","Data Structures & Algorithms",16,"Engineering",6)
        module_svc.create_module("CS401","Software Engineering",        16,"Engineering",6)
        module_svc.create_module("NET101","Computer Networks",          12,"Engineering",5)
        module_svc.create_module("DB201","Database Design",             16,"Engineering",6)
        module_svc.create_module("PM301","Project Management",          12,"Business",   6)
    except Exception:
        pass

seed()

# ─── Response helpers ─────────────────────────────────────────────────────────

def ok(data, status=200):
    return jsonify({"success": True, "data": data}), status

def err(message, status=400):
    return jsonify({"success": False, "error": message}), status


# ═══════════════════════════════════════════════════════════════════════════════
# SYSTEM
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/health", methods=["GET"])
def health():
    """
    API health check.
    ---
    tags: [System]
    summary: Check that the API is running
    responses:
      200:
        description: API is healthy
        schema: {$ref: '#/definitions/SuccessResponse'}
    """
    return ok({"status": "healthy", "service": "RPL System API", "version": "1.0.0"})


# ═══════════════════════════════════════════════════════════════════════════════
# STUDENTS
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/students", methods=["GET"])
def get_students():
    """
    List all students.
    ---
    tags: [Students]
    summary: Retrieve all registered students
    parameters:
      - name: status
        in: query
        type: string
        description: Filter by status (Active, Suspended, Graduated, Withdrawn)
    responses:
      200:
        description: List of students
        schema:
          type: object
          properties:
            success: {type: boolean}
            data:
              type: array
              items: {$ref: '#/definitions/Student'}
    """
    status = request.args.get("status")
    try:
        students = (student_svc.get_students_by_status(status)
                    if status else student_svc.get_all_students())
        return ok([student_svc.to_dict(s) for s in students])
    except SValError as e:
        return err(str(e), 400)


@app.route("/api/students/<student_id>", methods=["GET"])
def get_student(student_id):
    """
    Get a student by ID.
    ---
    tags: [Students]
    summary: Retrieve a single student record
    parameters:
      - name: student_id
        in: path
        type: string
        required: true
        description: The student's unique ID (e.g. STU-001)
    responses:
      200:
        description: Student found
        schema: {$ref: '#/definitions/SuccessResponse'}
      404:
        description: Student not found
        schema: {$ref: '#/definitions/ErrorResponse'}
    """
    try:
        return ok(student_svc.to_dict(student_svc.get_student_by_id(student_id)))
    except StudentNotFoundError as e:
        return err(str(e), 404)


@app.route("/api/students", methods=["POST"])
def create_student():
    """
    Register a new student.
    ---
    tags: [Students]
    summary: Register a new student account
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [student_id, full_name, email]
          properties:
            student_id: {type: string, example: STU-003}
            full_name:  {type: string, example: Sipho Mokoena}
            email:      {type: string, example: sipho@rpl.ac.za}
            phone:      {type: string, example: "084-333-4444"}
    responses:
      201:
        description: Student created successfully
        schema: {$ref: '#/definitions/SuccessResponse'}
      400:
        description: Validation error or duplicate email
        schema: {$ref: '#/definitions/ErrorResponse'}
    """
    body = request.json or {}
    try:
        s = student_svc.register_student(
            body.get("student_id", ""), body.get("full_name", ""),
            body.get("email", ""), body.get("phone", ""),
        )
        return ok(student_svc.to_dict(s), 201)
    except (DuplicateEmailError, SValError) as e:
        return err(str(e), 400)


@app.route("/api/students/<student_id>", methods=["PUT"])
def update_student(student_id):
    """
    Update student profile.
    ---
    tags: [Students]
    summary: Update a student's prior learning profile
    parameters:
      - name: student_id
        in: path
        type: string
        required: true
      - in: body
        name: body
        schema:
          type: object
          properties:
            phone:
              type: string
            qualifications:
              type: array
              items: {type: string}
              example: ["BSc Computer Science"]
            work_experience:
              type: array
              items: {type: string}
              example: ["5 years software developer at ABC Corp"]
            institutions:
              type: array
              items: {type: string}
              example: ["University of KwaZulu-Natal"]
    responses:
      200:
        description: Student updated
      404:
        description: Student not found
    """
    try:
        s = student_svc.update_profile(student_id, request.json or {})
        return ok(student_svc.to_dict(s))
    except StudentNotFoundError as e:
        return err(str(e), 404)
    except SValError as e:
        return err(str(e), 400)


@app.route("/api/students/<student_id>/suspend", methods=["POST"])
def suspend_student(student_id):
    """
    Suspend a student.
    ---
    tags: [Students]
    summary: Suspend a student account
    parameters:
      - name: student_id
        in: path
        type: string
        required: true
    responses:
      200:
        description: Student suspended
      400:
        description: Student already suspended
      404:
        description: Student not found
    """
    try:
        return ok(student_svc.to_dict(student_svc.suspend_student(student_id)))
    except StudentNotFoundError as e:
        return err(str(e), 404)
    except SValError as e:
        return err(str(e), 400)


@app.route("/api/students/<student_id>/reactivate", methods=["POST"])
def reactivate_student(student_id):
    """
    Reactivate a suspended student.
    ---
    tags: [Students]
    summary: Reactivate a suspended student account
    parameters:
      - name: student_id
        in: path
        type: string
        required: true
    responses:
      200:
        description: Student reactivated
      400:
        description: Student is not suspended
      404:
        description: Student not found
    """
    try:
        return ok(student_svc.to_dict(student_svc.reactivate_student(student_id)))
    except StudentNotFoundError as e:
        return err(str(e), 404)
    except SValError as e:
        return err(str(e), 400)


@app.route("/api/students/<student_id>", methods=["DELETE"])
def delete_student(student_id):
    """
    Delete a student.
    ---
    tags: [Students]
    summary: Permanently delete a student record
    parameters:
      - name: student_id
        in: path
        type: string
        required: true
    responses:
      200:
        description: Student deleted
      404:
        description: Student not found
    """
    try:
        student_svc.delete_student(student_id)
        return ok({"message": f"Student '{student_id}' deleted."})
    except StudentNotFoundError as e:
        return err(str(e), 404)


# ═══════════════════════════════════════════════════════════════════════════════
# APPLICATIONS
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/applications", methods=["GET"])
def get_applications():
    """
    List all applications.
    ---
    tags: [Applications]
    summary: Retrieve applications, with optional filters
    parameters:
      - name: status
        in: query
        type: string
        description: "Filter by status: Pending | UnderReview | Approved | Rejected | Withdrawn"
      - name: student_id
        in: query
        type: string
        description: Filter by student ID
    responses:
      200:
        description: List of applications
    """
    status     = request.args.get("status")
    student_id = request.args.get("student_id")
    try:
        if student_id:
            apps = app_svc.get_applications_by_student(student_id)
        elif status:
            apps = app_svc.get_applications_by_status(status)
        else:
            apps = app_svc.get_all_applications()
        return ok([app_svc.to_dict(a) for a in apps])
    except AValError as e:
        return err(str(e), 400)


@app.route("/api/applications/stats", methods=["GET"])
def application_stats():
    """
    Application statistics.
    ---
    tags: [Applications]
    summary: Dashboard summary stats across all applications
    responses:
      200:
        description: Statistics object with counts by status
    """
    return ok(app_svc.get_stats())


@app.route("/api/applications/<application_id>", methods=["GET"])
def get_application(application_id):
    """
    Get an application by ID.
    ---
    tags: [Applications]
    summary: Retrieve full application details including module requests
    parameters:
      - name: application_id
        in: path
        type: string
        required: true
        example: APP-001
    responses:
      200:
        description: Application details
        schema: {$ref: '#/definitions/Application'}
      404:
        description: Application not found
        schema: {$ref: '#/definitions/ErrorResponse'}
    """
    try:
        return ok(app_svc.to_dict(app_svc.get_application(application_id)))
    except ApplicationNotFoundError as e:
        return err(str(e), 404)


@app.route("/api/applications", methods=["POST"])
def submit_application():
    """
    Submit a new application.
    ---
    tags: [Applications]
    summary: Submit a new RPL application — enforces BR-001 and BR-002
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [application_id, student_id, module_requests]
          properties:
            application_id:
              type: string
              example: APP-001
            student_id:
              type: string
              example: STU-001
            module_requests:
              type: array
              items:
                type: object
                required: [module_request_id, module_code, module_name, credits]
                properties:
                  module_request_id: {type: string, example: MR-001}
                  module_code:       {type: string, example: CS301}
                  module_name:       {type: string, example: Data Structures}
                  credits:           {type: integer, example: 16}
                  justification:     {type: string, example: "5 years industry exp."}
    responses:
      201:
        description: Application submitted successfully
      400:
        description: "BR-001 (max 3 active) or BR-002 (no module requests)"
        schema: {$ref: '#/definitions/ErrorResponse'}
    """
    body = request.json or {}
    try:
        app_obj = app_svc.submit_application(
            body.get("application_id", ""),
            body.get("student_id", ""),
            body.get("module_requests", []),
        )
        return ok(app_svc.to_dict(app_obj), 201)
    except (BusinessRuleViolationError, AValError) as e:
        return err(str(e), 400)


@app.route("/api/applications/<application_id>/withdraw", methods=["POST"])
def withdraw_application(application_id):
    """
    Withdraw an application.
    ---
    tags: [Applications]
    summary: Withdraw an application — only Pending or UnderReview allowed (BR-004)
    parameters:
      - name: application_id
        in: path
        type: string
        required: true
    responses:
      200:
        description: Application withdrawn
      400:
        description: BR-004 — cannot withdraw in current status
      404:
        description: Application not found
    """
    try:
        return ok(app_svc.to_dict(app_svc.withdraw_application(application_id)))
    except ApplicationNotFoundError as e:
        return err(str(e), 404)
    except BusinessRuleViolationError as e:
        return err(str(e), 400)


@app.route("/api/applications/<application_id>/status", methods=["PUT"])
def update_status(application_id):
    """
    Update application status.
    ---
    tags: [Applications]
    summary: Update an application's status (admin/assessor action)
    parameters:
      - name: application_id
        in: path
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [status]
          properties:
            status:
              type: string
              enum: [Pending, UnderReview, Approved, Rejected, PartiallyApproved, Withdrawn]
    responses:
      200:
        description: Status updated
      400:
        description: Invalid status value
      404:
        description: Application not found
    """
    body = request.json or {}
    try:
        updated = app_svc.update_status(application_id, body.get("status", ""))
        return ok(app_svc.to_dict(updated))
    except ApplicationNotFoundError as e:
        return err(str(e), 404)
    except AValError as e:
        return err(str(e), 400)


@app.route("/api/applications/<application_id>/evidence", methods=["POST"])
def upload_evidence(application_id):
    """
    Upload evidence document.
    ---
    tags: [Applications]
    summary: Upload an evidence document to a specific module request
    parameters:
      - name: application_id
        in: path
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [module_request_id, document_id, file_name, file_type]
          properties:
            module_request_id: {type: string, example: MR-001}
            document_id:       {type: string, example: D001}
            file_name:         {type: string, example: UKZN_Transcript.pdf}
            file_type:         {type: string, example: pdf}
            file_url:          {type: string, example: "http://storage/D001.pdf"}
    responses:
      201:
        description: Evidence uploaded (status Uploaded)
      400:
        description: Invalid file type or module request not found
      404:
        description: Application not found
    """
    body = request.json or {}
    try:
        doc = app_svc.upload_evidence(
            application_id,
            body.get("module_request_id", ""),
            body.get("document_id", ""),
            body.get("file_name", ""),
            body.get("file_type", "pdf"),
            body.get("file_url", ""),
        )
        return ok(doc.get_file_metadata(), 201)
    except ApplicationNotFoundError as e:
        return err(str(e), 404)
    except AValError as e:
        return err(str(e), 400)
    except ValueError as e:
        return err(str(e), 400)


@app.route("/api/applications/<application_id>/evidence/<document_id>/verify", methods=["POST"])
def verify_evidence(application_id, document_id):
    """
    Verify or reject evidence.
    ---
    tags: [Applications]
    summary: Verify or reject an evidence document (supports BR-003)
    parameters:
      - name: application_id
        in: path
        type: string
        required: true
      - name: document_id
        in: path
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [action]
          properties:
            action:
              type: string
              enum: [verify, reject]
              description: verify = mark as Verified; reject = mark as Rejected
            reason:
              type: string
              description: Required when action is reject
              example: Document is illegible
    responses:
      200:
        description: Document status updated
      400:
        description: Invalid action or document not found
      404:
        description: Application not found
    """
    body = request.json or {}
    try:
        doc = app_svc.verify_evidence(
            application_id, document_id,
            body.get("action", ""), body.get("reason", "")
        )
        return ok(doc.get_file_metadata())
    except ApplicationNotFoundError as e:
        return err(str(e), 404)
    except AValError as e:
        return err(str(e), 400)


@app.route("/api/applications/<application_id>/module-requests/<mr_id>/approve", methods=["POST"])
def approve_module_request(application_id, mr_id):
    """
    Approve a module request.
    ---
    tags: [Applications]
    summary: Approve a module request — requires verified evidence (BR-003)
    parameters:
      - name: application_id
        in: path
        type: string
        required: true
      - name: mr_id
        in: path
        type: string
        required: true
    responses:
      200:
        description: Module request approved
      400:
        description: BR-003 — no verified evidence attached
      404:
        description: Application or module request not found
    """
    try:
        updated = app_svc.approve_module_request(application_id, mr_id)
        return ok(app_svc.to_dict(updated))
    except ApplicationNotFoundError as e:
        return err(str(e), 404)
    except (BusinessRuleViolationError, AValError) as e:
        return err(str(e), 400)


# ═══════════════════════════════════════════════════════════════════════════════
# ASSESSORS
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/assessors", methods=["GET"])
def get_assessors():
    """
    List assessors.
    ---
    tags: [Assessors]
    summary: Retrieve all assessors, optionally filtered by availability
    parameters:
      - name: available
        in: query
        type: boolean
        description: If true, return only Available assessors
    responses:
      200:
        description: List of assessors
    """
    available_only = request.args.get("available", "false").lower() == "true"
    assessors = (assessor_svc.get_available_assessors() if available_only
                 else assessor_svc.get_all_assessors())
    return ok([assessor_svc.to_dict(a) for a in assessors])


@app.route("/api/assessors/<assessor_id>", methods=["GET"])
def get_assessor(assessor_id):
    """
    Get assessor by ID.
    ---
    tags: [Assessors]
    summary: Retrieve a single assessor record
    parameters:
      - name: assessor_id
        in: path
        type: string
        required: true
        example: ASSR-001
    responses:
      200:
        description: Assessor found
      404:
        description: Assessor not found
    """
    try:
        return ok(assessor_svc.to_dict(assessor_svc.get_assessor(assessor_id)))
    except AssessorNotFoundError as e:
        return err(str(e), 404)


@app.route("/api/assessors", methods=["POST"])
def create_assessor():
    """
    Register a new assessor.
    ---
    tags: [Assessors]
    summary: Register a new assessor account
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [assessor_id, full_name, email, department]
          properties:
            assessor_id:   {type: string, example: ASSR-003}
            full_name:     {type: string, example: "Dr. Priya Naidoo"}
            email:         {type: string, example: priya@rpl.ac.za}
            department:    {type: string, example: Mathematics}
            qualification: {type: string, example: PhD Mathematics}
    responses:
      201:
        description: Assessor created
      400:
        description: Validation error or duplicate ID
    """
    body = request.json or {}
    try:
        a = assessor_svc.register_assessor(
            body.get("assessor_id", ""), body.get("full_name", ""),
            body.get("email", ""), body.get("department", ""),
            body.get("qualification", ""),
        )
        return ok(assessor_svc.to_dict(a), 201)
    except AsValError as e:
        return err(str(e), 400)


@app.route("/api/assessors/<assessor_id>/assign", methods=["POST"])
def assign_assessor(assessor_id):
    """
    Assign assessor to application.
    ---
    tags: [Assessors]
    summary: Assign an assessor to an application (moves app to UnderReview)
    parameters:
      - name: assessor_id
        in: path
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [application_id]
          properties:
            application_id: {type: string, example: APP-001}
    responses:
      200:
        description: Assignment confirmed
      400:
        description: Assessor unavailable or application not found
      404:
        description: Assessor not found
    """
    body = request.json or {}
    try:
        result = assessor_svc.assign_to_application(
            assessor_id, body.get("application_id", "")
        )
        return ok(result)
    except AssessorNotFoundError as e:
        return err(str(e), 404)
    except (AsValError, AssBRError) as e:
        return err(str(e), 400)


@app.route("/api/assessors/<assessor_id>/reports", methods=["POST"])
def submit_report(assessor_id):
    """
    Submit assessment report.
    ---
    tags: [Assessors]
    summary: Submit an assessment decision for an application
    parameters:
      - name: assessor_id
        in: path
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [application_id, recommendation, comments, decision]
          properties:
            application_id: {type: string, example: APP-001}
            recommendation: {type: string, example: "Approve all module requests"}
            comments:       {type: string, example: "Strong evidence portfolio presented"}
            decision:
              type: string
              enum: [Approved, Rejected, PartiallyApproved, Deferred]
    responses:
      201:
        description: Report submitted; application status updated
      400:
        description: Validation error
      404:
        description: Assessor not found
    """
    body = request.json or {}
    try:
        report = assessor_svc.submit_assessment_report(
            assessor_id,
            body.get("application_id", ""),
            body.get("recommendation", ""),
            body.get("comments", ""),
            body.get("decision", ""),
        )
        return ok(assessor_svc.report_to_dict(report), 201)
    except AssessorNotFoundError as e:
        return err(str(e), 404)
    except AsValError as e:
        return err(str(e), 400)


@app.route("/api/assessors/<assessor_id>/availability", methods=["PUT"])
def update_availability(assessor_id):
    """
    Update assessor availability.
    ---
    tags: [Assessors]
    summary: Change an assessor's availability status
    parameters:
      - name: assessor_id
        in: path
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [status]
          properties:
            status:
              type: string
              enum: [Available, Unavailable, OnLeave]
    responses:
      200:
        description: Availability updated
      400:
        description: Invalid status
      404:
        description: Assessor not found
    """
    body = request.json or {}
    try:
        a = assessor_svc.update_availability(assessor_id, body.get("status", ""))
        return ok(assessor_svc.to_dict(a))
    except AssessorNotFoundError as e:
        return err(str(e), 404)
    except AsValError as e:
        return err(str(e), 400)


@app.route("/api/assessors/<assessor_id>/reports", methods=["GET"])
def get_assessor_reports(assessor_id):
    """
    Get reports by assessor.
    ---
    tags: [Assessors]
    summary: Retrieve all assessment reports written by an assessor
    parameters:
      - name: assessor_id
        in: path
        type: string
        required: true
    responses:
      200:
        description: List of reports
      404:
        description: Assessor not found
    """
    try:
        reports = assessor_svc.get_reports_by_assessor(assessor_id)
        return ok([assessor_svc.report_to_dict(r) for r in reports])
    except AssessorNotFoundError as e:
        return err(str(e), 404)


# ═══════════════════════════════════════════════════════════════════════════════
# MODULES
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/modules", methods=["GET"])
def get_modules():
    """
    List academic modules.
    ---
    tags: [Modules]
    summary: Retrieve all academic modules with optional filters
    parameters:
      - name: active_only
        in: query
        type: boolean
        description: Return only active modules
      - name: faculty
        in: query
        type: string
        description: Filter by faculty name
      - name: nqf_level
        in: query
        type: integer
        description: Filter by NQF level (1-10)
    responses:
      200:
        description: List of modules
    """
    active_only = request.args.get("active_only", "false").lower() == "true"
    faculty     = request.args.get("faculty")
    nqf_level   = request.args.get("nqf_level")
    try:
        if faculty:
            modules = module_svc.get_modules_by_faculty(faculty)
        elif nqf_level:
            modules = module_svc.get_modules_by_nqf_level(int(nqf_level))
        elif active_only:
            modules = module_svc.get_active_modules()
        else:
            modules = module_svc.get_all_modules()
        return ok([module_svc.to_dict(m) for m in modules])
    except (AsValError, ValueError) as e:
        return err(str(e), 400)


@app.route("/api/modules/<module_code>", methods=["GET"])
def get_module(module_code):
    """
    Get module by code.
    ---
    tags: [Modules]
    summary: Retrieve a single academic module
    parameters:
      - name: module_code
        in: path
        type: string
        required: true
        example: CS301
    responses:
      200:
        description: Module found
        schema: {$ref: '#/definitions/Module'}
      404:
        description: Module not found
    """
    try:
        return ok(module_svc.to_dict(module_svc.get_module(module_code)))
    except ModuleNotFoundError as e:
        return err(str(e), 404)


@app.route("/api/modules", methods=["POST"])
def create_module():
    """
    Create a module.
    ---
    tags: [Modules]
    summary: Create a new academic module
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [module_code, module_name, credits, faculty, nqf_level]
          properties:
            module_code:  {type: string, example: ML501}
            module_name:  {type: string, example: "Machine Learning Fundamentals"}
            credits:      {type: integer, example: 20}
            faculty:      {type: string, example: Engineering}
            nqf_level:    {type: integer, example: 7}
    responses:
      201:
        description: Module created
      400:
        description: Validation error or duplicate code
    """
    body = request.json or {}
    try:
        m = module_svc.create_module(
            body.get("module_code", ""), body.get("module_name", ""),
            body.get("credits", 12), body.get("faculty", ""),
            body.get("nqf_level", 6),
        )
        return ok(module_svc.to_dict(m), 201)
    except AsValError as e:
        return err(str(e), 400)


@app.route("/api/modules/<module_code>", methods=["PUT"])
def update_module(module_code):
    """
    Update a module.
    ---
    tags: [Modules]
    summary: Update module name, credits, faculty, or NQF level
    parameters:
      - name: module_code
        in: path
        type: string
        required: true
      - in: body
        name: body
        schema:
          type: object
          properties:
            module_name: {type: string}
            credits:     {type: integer}
            faculty:     {type: string}
            nqf_level:   {type: integer}
    responses:
      200:
        description: Module updated
      404:
        description: Module not found
    """
    try:
        m = module_svc.update_module(module_code, request.json or {})
        return ok(module_svc.to_dict(m))
    except ModuleNotFoundError as e:
        return err(str(e), 404)
    except AsValError as e:
        return err(str(e), 400)


@app.route("/api/modules/<module_code>", methods=["DELETE"])
def deactivate_module(module_code):
    """
    Deactivate a module.
    ---
    tags: [Modules]
    summary: Soft-delete (deactivate) an academic module
    parameters:
      - name: module_code
        in: path
        type: string
        required: true
    responses:
      200:
        description: Module deactivated (is_active set to false)
      400:
        description: Module already inactive
      404:
        description: Module not found
    """
    try:
        m = module_svc.deactivate_module(module_code)
        return ok(module_svc.to_dict(m))
    except ModuleNotFoundError as e:
        return err(str(e), 404)
    except AsValError as e:
        return err(str(e), 400)


@app.route("/api/modules/<module_code>/eligibility", methods=["GET"])
def check_eligibility(module_code):
    """
    Check module eligibility.
    ---
    tags: [Modules]
    summary: Check if a student's NQF level qualifies for this module (BR-007)
    parameters:
      - name: module_code
        in: path
        type: string
        required: true
      - name: student_nqf_level
        in: query
        type: integer
        required: true
        description: Student's NQF level (1-10)
        example: 6
    responses:
      200:
        description: Eligibility result with explanation
      400:
        description: Missing or invalid NQF level
      404:
        description: Module not found
    """
    try:
        nqf = request.args.get("student_nqf_level")
        if not nqf:
            return err("student_nqf_level query parameter is required.", 400)
        return ok(module_svc.check_eligibility(module_code, int(nqf)))
    except ModuleNotFoundError as e:
        return err(str(e), 404)
    except (AsValError, ValueError) as e:
        return err(str(e), 400)


if __name__ == "__main__":
    print("🎓 RPL System REST API")
    print("   Endpoints : http://localhost:5000/api")
    print("   Swagger UI: http://localhost:5000/apidocs/")
    app.run(debug=True, port=5000)
