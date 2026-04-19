# BillMaster Cloud ERP — PRD

## Original Problem Statement
Build a high-performance, secure, web-based ERP (BillMaster Cloud) for the logistics industry. The system requires a 3-tier RBAC (SUPER_ADMIN, ADMIN, BROKER), automated PDF generation with watermarks, email triggers for order status updates, and intelligent frontend behavior (linked dropdowns, smart inventory filtering).

## Product Vision
Role-specific data visibility, specific DO number generation, centralized Master Data Management, Multi-Party Delivery Order (4x4 matrix) structure reflecting physical truck logistics.

## User Personas
- **SUPER_ADMIN**: Full system control — manage all users, override anything
- **ADMIN**: Day-to-day operations — finalize orders, approve truck edits, assign brokers
- **BROKER**: Field user — create DRAFT orders for assigned parties, request truck changes

## Core Architecture
```
/app/
├── backend/
│   ├── routers/
│   │   ├── locations.py
│   │   ├── masters.py       (parties filtered by linked_party_ids for BROKER)
│   │   └── orders.py        (truck edit request flow, broker cancel)
│   ├── services/
│   │   ├── email_service.py (SMTP - requires GMAIL_USER + GMAIL_APP_PASSWORD)
│   │   ├── id_generator.py
│   │   └── pdf_engine.py    (ReportLab, 4x4 matrix DO structure)
│   ├── auth.py              (JWT, linked-parties endpoint)
│   ├── database.py
│   ├── models.py            (User.linked_party_ids, TruckEditRequest)
│   └── server.py            (auto-seeds test users on startup)
├── frontend/
│   ├── src/pages/
│   │   ├── BillingForm.js   (broker UI: no mill col, transport at top, no delivery dest)
│   │   ├── Dashboard.js     (truck edit notifications, history modal, print button)
│   │   ├── Login.js
│   │   └── Settings.js      (linked parties modal for broker users)
│   └── .env
└── memory/
```

## Tech Stack
- Frontend: React, Tailwind CSS, Shadcn UI
- Backend: Python FastAPI
- Database: MongoDB
- PDF: ReportLab (inline modal via `<embed>`)
- Auth: JWT Bearer Tokens (email/password only; Google OAuth removed)

## Key DB Schema
- **Users**: user_id, email, name, role (SUPER_ADMIN|ADMIN|BROKER), is_active, linked_party_ids[], created_at
- **MasterEntities**: SelfCompany, Factory, Party, Mill (linked_party_id), Truck, Grade
- **Orders**: do_number, status (DRAFT|FINAL|MODIFIED|CANCELLED), truck_no, created_by_user_id, assigned_to_broker_id, items[]
- **OrderItem**: mill_id, grade_id, quantity, price, bgn_number, bill_to_name, ship_to_name, ship_to_address
- **TruckEditRequest**: request_id, order_id, do_number, requested_by_user_id, current_truck_no, new_truck_no, status (PENDING|APPROVED|REJECTED)
- **OrderHistory**: history_id, order_id, snapshot, action, changed_by_user_id

## Key API Endpoints
- POST /api/auth/login
- GET/POST /api/auth/users
- PATCH /api/auth/users/{id}/linked-parties  ← NEW
- GET /api/masters/parties  (filters for BROKER by linked_party_ids)
- POST /api/orders
- PUT /api/orders/{id}
- POST /api/orders/{id}/finalize
- POST /api/orders/{id}/cancel  (broker can cancel own DRAFT)
- GET /api/orders/{id}/pdf
- GET /api/orders/{id}/history
- GET /api/orders/truck-edit-requests  ← NEW
- GET /api/orders/{id}/truck-edit-requests  ← NEW
- POST /api/orders/{id}/request-truck-edit  ← NEW (broker only)
- POST /api/orders/{id}/approve-truck-edit/{req_id}  ← NEW (admin)
- POST /api/orders/{id}/reject-truck-edit/{req_id}  ← NEW (admin)

---

## What's Been Implemented

### Phase 1 — Core MVP
- Full FastAPI + React + MongoDB stack
- 3-tier RBAC (SUPER_ADMIN, ADMIN, BROKER)
- JWT email/password authentication (Google OAuth removed for self-hosting)
- Master Data Management: SelfCompany, Factory, Party, Mill, Truck, Grade, States/Districts/Pincodes
- Order CRUD with DRAFT/FINAL/MODIFIED/CANCELLED status
- 4x4 matrix Multi-Party DO structure (4 parties × 4 grades = 16 sub-rows)
- Automated DO number generation
- PDF generation with ReportLab (inline modal, download)
- Email service (SMTP trigger on finalize/cancel — requires GMAIL credentials)
- Party → Mill smart filtering (selecting a Bill To party shows only its linked mills)
- Search orders by party name, DO number, truck

### Phase 2 — Deployment Prep
- Removed Emergent branding ("Made with Emergent")
- Removed Google OAuth, purely local JWT
- Dynamic CORS configuration
- Auto-seeding test users on server startup
- Deployment guide for Vercel + Render + MongoDB Atlas

### Phase 3 — Broker Workflow Overhaul (COMPLETED 2026-02)
- **Broker UI adjustments**: Transport Details moved to top (before Parties), Delivery Destination section hidden, Mill column removed from grade rows
- **Mill auto-detection**: When broker selects a Bill-To party, the linked mill is auto-set on all sub-items behind the scenes
- **Broker-Party Linkage**: `linked_party_ids` field on User model; PATCH endpoint for admin to assign; GET /parties filters for broker
- **Settings UI**: "Manage Parties" (Link2 icon) button per Broker row → LinkedPartiesModal with checkboxes
- **Broker cancel own DRAFT**: Backend cancel_order updated to allow broker to cancel their own DRAFT orders
- **Truck Edit Approval Flow**: Broker can request truck number change on FINAL orders; Admin sees amber notification panel; Approve/Reject inline
- **Order History Viewer**: Clock icon on each order row → modal showing JSON snapshots (Admin/SuperAdmin only)
- **Print button**: Added to PDF viewer modal toolbar (calls window.print())

---

## Prioritized Backlog

### P0 — Nothing (all P0 features complete)

### P1 — Minor Enhancements
- None remaining

### P2 — Future / Nice-to-Have
- Gmail SMTP configuration (requires user to add GMAIL_USER + GMAIL_APP_PASSWORD to backend/.env)
- Mobile-responsive improvements for BillingForm on small screens
- Bulk order export (CSV/Excel)
- Dashboard date range filter
- Broker can see status of their own truck edit requests (currently they see "Edit Pending" badge)
- Notification email to broker when truck edit request is approved/rejected

### Backlog
- Role-specific dashboard analytics (charts for Admin)
- Audit log viewer with filtering by user/action/date
- Order attachment uploads (delivery proofs)
