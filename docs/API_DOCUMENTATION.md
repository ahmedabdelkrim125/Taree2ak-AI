# Taree2ak AI — API Reference (`/api/v1`)

Interactive OpenAPI documentation is available live at:
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **OpenAPI JSON:** `http://127.0.0.1:8000/api/v1/openapi.json`

## Standard Response Envelopes

**Success:**
```json
{ "success": true, "data": {}, "message": "Optional message" }
```

**Error:**
```json
{ "success": false, "error": { "code": "ERROR_CODE", "message": "Human readable message", "details": [] } }
```

Protected routes require `Authorization: Bearer <access_token>`.

## Complete Endpoint Catalog (33 Endpoints)

### Authentication (4)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/api/v1/auth/register` | Public | Register a new citizen account (`201`) |
| POST | `/api/v1/auth/login` | Public | Sign in and receive access + refresh tokens (`200`) |
| POST | `/api/v1/auth/refresh` | Refresh token | Rotate refresh token and issue new access token (`200`) |
| GET | `/api/v1/auth/me` | Authenticated | Return current user's safe profile (`200`) |

### Chat (6)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/api/v1/chat/sessions` | Authenticated | Create a chat session (`201`) |
| GET | `/api/v1/chat/sessions` | Authenticated | Paginated list of own sessions (`200`) |
| GET | `/api/v1/chat/sessions/{session_id}` | Owner / Admin | Session metadata (`200`) |
| POST | `/api/v1/chat/sessions/{session_id}/messages` | Owner | Process citizen message with AI/RAG/safety (`200`) |
| GET | `/api/v1/chat/sessions/{session_id}/messages` | Owner / Admin | Paginated message history (`200`) |
| DELETE | `/api/v1/chat/sessions/{session_id}` | Owner | Archive session (`200`) |

### Reports (8)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/api/v1/reports` | Authenticated | Create report in `pending_review` (`201`) |
| GET | `/api/v1/reports` | Authenticated | List own reports with filters/pagination (`200`) |
| GET | `/api/v1/reports/{report_id}` | Owner / Staff | Report details by `TR-000xxx` or UUID (`200`) |
| PATCH | `/api/v1/reports/{report_id}` | Owner (editable state) | Edit permitted fields before lock (`200`) |
| POST | `/api/v1/reports/{report_id}/attachments` | Owner | Attach uploaded media item (`200`) |
| GET | `/api/v1/reports/{report_id}/timeline` | Owner / Staff | Chronological audit events (`200`) |
| POST | `/api/v1/reports/{report_id}/comments` | Owner / Staff | Add comment/note (`201`) |
| POST | `/api/v1/reports/{report_id}/cancel` | Owner (policy state) | Cancel report with reason (`200`) |

### Media (2)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/api/v1/media/upload` | Authenticated | Upload & validate image via Pillow (`201`) |
| GET | `/api/v1/media/{media_id}` | Owner / Staff | Safe metadata without storage path (`200`) |

### AI (2)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/api/v1/ai/analyze-image` | Authenticated | Assistive image analysis (`200`) |
| GET | `/api/v1/ai/analyses/{analysis_id}` | Owner / Staff | Retrieve saved analysis (`200`) |

### Locations & Duplicates (4)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/api/v1/locations/validate` | Authenticated | Validate coords & detect Egypt area (`200`) |
| GET | `/api/v1/locations/nearby-reports` | Authenticated | Nearby visible reports within radius (`200`) |
| POST | `/api/v1/reports/check-duplicates` | Authenticated | Hybrid geo + semantic duplicate candidates (`200`) |
| GET | `/api/v1/reports/map` | Public-safe | Privacy-rounded map summaries (`200`) |

### Admin (7)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/api/v1/admin/dashboard/summary` | Admin | Aggregate status & severity metrics (`200`) |
| GET | `/api/v1/admin/reports` | Reviewer / Admin | Search & filter all reports (`200`) |
| PATCH | `/api/v1/admin/reports/{report_id}/status` | Reviewer / Admin | Apply validated status transition (`200`) |
| PATCH | `/api/v1/admin/reports/{report_id}/severity` | Reviewer / Admin | Update severity with audit log (`200`) |
| POST | `/api/v1/admin/reports/{report_id}/assign` | Admin | Assign report to reviewer/admin (`200`) |
| GET | `/api/v1/admin/analytics/hazards` | Admin | Aggregate counts by hazard category (`200`) |
| GET | `/api/v1/admin/analytics/areas` | Admin | Aggregate counts by area (`200`) |
