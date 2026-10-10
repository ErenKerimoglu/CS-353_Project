# CS-353 Database Systems — Project

## Multi-modal Travel Ticket Booking and Management System (MTTBMS)

**Course:** CS-353 Database Systems — Fall 2026  
**Team:** Eren Kerimoğlu

---

## Overview

MTTBMS is a unified web-based platform that lets customers search, compare, book, and manage tickets across **bus, train, and airplane** services from a single interface. Transportation companies publish and manage their offerings; platform administrators oversee the ecosystem and generate analytical reports.

---

## Key Features

| Role | Capabilities |
|---|---|
| **Customer** | Register, search trips, book & cancel tickets, seat selection, reviews, loyalty rewards |
| **Transportation Company** | Manage fleet/routes/schedules, set pricing & discounts, define cancellation policies |
| **Platform Admin** | Manage accounts, moderate content, generate platform-wide analytics |

**Additional Functionality:** Company Loyalty Program with tiered rewards (Bronze/Silver/Gold), point earning/redemption, and full transaction ledger.

---

## Repository Structure

```
CS-353_Project/
├── docs/                   # Design documents and ER diagrams
│   ├── proposal.md         # Full project proposal
│   └── er_diagram/         # E/R diagram source and exports
├── db/                     # SQL scripts
│   ├── schema.sql          # DDL — table definitions
│   ├── triggers.sql        # Trigger definitions
│   └── seed.sql            # Sample data
├── backend/                # Application server (to be added)
├── frontend/               # Web UI (to be added)
└── README.md
```

---

## E/R Design Summary

- **23 entities** — 5 weak entities, 2 ISA hierarchies (USER → CUSTOMER/ADMIN; VEHICLE → AIRCRAFT/TRAIN/BUS)
- **1 ternary relationship** — WRITES (CUSTOMER, TRIP, REVIEW)
- **1 aggregation** — ENROLLS (CUSTOMER ↔ LOYALTY_PROGRAM) as parent of POINT_TRANSACTION
- **M:N relationships with attributes** — APPLIED_TO (discount + booking), ENROLLS

See [`docs/proposal.md`](docs/proposal.md) for the full entity/relationship specification.

---

## Tech Stack (planned)

- **Database:** PostgreSQL
- **Backend:** Python / Flask or Node.js / Express
- **Frontend:** React or plain HTML/CSS/JS

---

## Deliverables

| Phase | Description | Status |
|---|---|---|
| Phase 1 | Project Proposal + E/R Diagram | ✅ Done |
| Phase 2 | Relational Schema + Normalization | 🔲 Upcoming |
| Phase 3 | Implementation + Queries/Triggers | 🔲 Upcoming |
| Phase 4 | Final Report + Demo | 🔲 Upcoming |
