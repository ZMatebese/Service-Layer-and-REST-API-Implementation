# CHANGELOG — RPL System

## [2.0.0] — Assignment 11: Repository Layer

### Added — Repository Interfaces (`/repositories/interfaces.py`)
- Generic `Repository[T, ID]` abstract base class with 6 CRUD methods
- 8 entity-specific interfaces: `StudentRepository`, `RPLApplicationRepository`,
  `ModuleRequestRepository`, `EvidenceDocumentRepository`, `AssessorRepository`,
  `AcademicModuleRepository`, `AssessmentReportRepository`, `NotificationRepository`
- Each interface adds domain-specific query methods (e.g. `find_by_student_id`)

### Added — In-Memory Implementations (`/repositories/inmemory/`)
- `InMemoryStudentRepository` — HashMap + `find_by_email`, `find_by_status`
- `InMemoryRPLApplicationRepository` — HashMap + active application filter (BR-001)
- `InMemoryModuleRequestRepository` — HashMap with application-ID index
- `InMemoryEvidenceDocumentRepository` — HashMap with module-request-ID index
- `InMemoryAssessorRepository` — HashMap + availability filter
- `InMemoryAcademicModuleRepository` — HashMap + NQF level, faculty, active filters
- `InMemoryAssessmentReportRepository` — HashMap + assessor/application lookup
- `InMemoryNotificationRepository` — HashMap + unread filter

### Added — Filesystem Implementations (`/repositories/filesystem/`)
- `FileSystemStudentRepository` — JSON file persistence with full serialisation/deserialisation
- `FileSystemRPLApplicationRepository` — JSON file persistence including nested module requests

### Added — Database Stubs (`/repositories/database_stub/`)
- `DatabaseStudentRepository` — documented stub with SQL schema comments
- `DatabaseRPLApplicationRepository` — documented stub with SQL schema comments

### Added — Repository Factory (`/factories/repository_factory.py`)
- `RepositoryFactory` static factory for all 8 entity repositories
- Supports `"memory"`, `"filesystem"`, `"database"` storage types
- Raises `ValueError` for unknown storage types
- Raises `NotImplementedError` for backends not yet fully implemented

### Added — DI Container (`/di/container.py`)
- `RPLServiceContainer` — creates all repos via factory, injects into services
- `ApplicationService` — register student, submit/withdraw application, query by status
- `AssessorService` — register assessor, assign to application, write report

### Added — Tests (`/tests/test_repositories.py`)
- 87 new unit tests across 12 test classes
- Covers CRUD, domain queries, filesystem persistence, factory, and DI container
- **87/87 passed**

### GitHub Issues — Assignment 11
| Issue | Title | Status |
|---|---|---|
| #14 | Design generic Repository interface | ✅ Done |
| #15 | Create 8 entity-specific repository interfaces | ✅ Done |
| #16 | Implement InMemory repositories for all 8 entities | ✅ Done |
| #17 | Implement FileSystem repositories (Student, Application) | ✅ Done |
| #18 | Create database repository stubs with SQL schema docs | ✅ Done |
| #19 | Implement RepositoryFactory for backend selection | ✅ Done |
| #20 | Implement DI container with ApplicationService and AssessorService | ✅ Done |
| #21 | Write 87 unit tests for all repository layer components | ✅ Done |

---

## [1.0.0] — Assignment 10: Class Implementation & Creational Patterns

### Added
- Core domain classes: Student, StudentProfile, ModuleRequest, EvidenceDocument,
  RPLApplication, Notification, Assessor, Admin, AcademicModule,
  AssessmentReport, AssessmentPanel
- All 6 creational patterns: Simple Factory, Factory Method, Abstract Factory,
  Builder, Prototype, Singleton
- 89 unit tests — 89/89 passed

---

## [3.0.0] — Assignment 12: Service Layer & REST API

### Added — Service Layer (`/services`)
- `student_service.py` — StudentService: register, update profile, suspend/reactivate, delete; email validation, duplicate check
- `application_service.py` — RPLApplicationService: submit (BR-001/BR-002), withdraw (BR-004), upload/verify evidence (BR-003), approve module requests, stats
- `assessor_service.py` — AssessorService: register, assign to application (BR-008), submit reports, availability management
- `assessor_service.py` — AcademicModuleService: create/update/deactivate modules, NQF eligibility check (BR-007)

### Added — REST API (`/api/app.py`)
- 30+ RESTful endpoints across 4 resource groups (Students, Applications, Assessors, Modules)
- Swagger/OpenAPI UI at http://localhost:5000/apidocs/ via Flasgger
- Consistent JSON response envelope: `{"success": bool, "data": ...}` / `{"success": false, "error": "..."}`
- Seed data loaded on startup (2 students, 2 assessors, 5 modules)
- Health check endpoint: `GET /api/health`

### Added — OpenAPI Documentation (`/docs/openapi.yaml`)
- Full OpenAPI 2.0 specification for all 30+ endpoints
- Request/response schemas with examples
- Business rule annotations (BR-001 through BR-008)
- Error response schemas for all 400/404 cases

### Added — Tests
- `tests/services/test_services.py` — 58 unit tests for all 4 service classes
- `tests/api/test_api.py` — 41 integration tests using Flask test client

### GitHub Issues — Assignment 12
| Issue | Title | Status |
|---|---|---|
| #22 | Implement StudentService with validation | ✅ Done |
| #23 | Implement RPLApplicationService (BR-001 to BR-004) | ✅ Done |
| #24 | Implement AssessorService (BR-008) | ✅ Done |
| #25 | Implement AcademicModuleService (BR-007) | ✅ Done |
| #26 | Build Flask REST API with 30+ endpoints | ✅ Done |
| #27 | Add Swagger/OpenAPI documentation via Flasgger | ✅ Done |
| #28 | Write 58 service unit tests | ✅ Done |
| #29 | Write 41 API integration tests | ✅ Done |
| #30 | Generate openapi.yaml specification | ✅ Done |

### Test Summary (All Assignments)
| Assignment | Tests | Result |
|---|---|---|
| Assignment 10 — Creational Patterns | 89 | ✅ Passed |
| Assignment 11 — Repository Layer | 87 | ✅ Passed |
| Assignment 12 — Services & API | 99 | ✅ Passed |
| **Total** | **275** | **✅ 275 passed** |
