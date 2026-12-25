# SupportIQ Database Entity Relationship Diagram

**Database:** `support_ticket_intelligence`  
**Schema:** `public`  
**Source of truth:** PostgreSQL schema inspected in pgAdmin 4 and the live foreign-key constraint query shared during documentation review.

## 1. Entity relationship diagram

The diagram below represents the 13 tables visible in the active database. The ERD marks foreign keys with `FK`, primary keys with `PK`, and unique identifiers with `UK`; the `resolution_id` fields in the two resolution-extension tables are also unique, as described in the relationship notes below. The nine connected tables are linked using the foreign-key constraints returned by PostgreSQL. Four tables are intentionally shown as independent because no foreign-key constraints connect them to the other tables.

```mermaid
erDiagram
    USERS {
        bigint id PK
        varchar name
        varchar email
        varchar role
    }

    UPLOAD_BATCHES {
        varchar batch_id PK
        bigint uploaded_by FK
    }

    SUBMITTED_TICKETS {
        bigint id PK
        varchar ticket_id UK
        bigint confirmation_id FK
        varchar upload_batch_id FK
        bigint client_id FK
        bigint assigned_to FK
    }

    CLASSIFICATION_CONFIRMATIONS {
        bigint id PK
        text ticket_description
        varchar confirmed_primary_category
    }

    TICKET_RESOLUTIONS {
        bigint id PK
        varchar ticket_id FK
        bigint created_by FK
        bigint verified_by FK
        boolean is_current
    }

    RESOLVED_TICKET_KNOWLEDGE {
        bigint id PK
        bigint resolution_id FK
        bigint reviewed_by FK
        varchar approval_status
    }

    APPROVED_TICKET_RESOLUTIONS {
        bigint id PK
        bigint resolution_id FK
        varchar source_ticket_id FK
        bigint approved_by FK
    }

    TICKET_RESOLUTION_FEEDBACK {
        bigint id PK
        varchar ticket_id FK
        varchar source_ticket_id FK
        bigint source_resolution_id FK
        bigint acted_by FK
    }

    RECOMMENDATION_FEEDBACK {
        bigint id PK
        varchar ticket_id FK
        bigint acted_by FK
    }

    CLASSIFICATION_CATEGORIES {
        bigint id PK
        varchar name
        text description
    }

    KNOWLEDGE_BASE {
    }

    SCHEMA_AUDIT_SNAPSHOTS {
    }

    SUPPORT_TICKETS {
    }

    USERS ||--o{ UPLOAD_BATCHES : uploaded_by
    USERS ||--o{ SUBMITTED_TICKETS : client_id
    USERS ||--o{ SUBMITTED_TICKETS : assigned_to
    USERS ||--o{ TICKET_RESOLUTIONS : created_by
    USERS o|--o{ TICKET_RESOLUTIONS : verified_by
    USERS o|--o{ RESOLVED_TICKET_KNOWLEDGE : reviewed_by
    USERS ||--o{ APPROVED_TICKET_RESOLUTIONS : approved_by
    USERS ||--o{ TICKET_RESOLUTION_FEEDBACK : acted_by
    USERS o|--o{ RECOMMENDATION_FEEDBACK : acted_by

    UPLOAD_BATCHES ||--o{ SUBMITTED_TICKETS : upload_batch_id
    CLASSIFICATION_CONFIRMATIONS ||--o{ SUBMITTED_TICKETS : confirmation_id
    SUBMITTED_TICKETS ||--o{ TICKET_RESOLUTIONS : ticket_id
    TICKET_RESOLUTIONS ||--o| RESOLVED_TICKET_KNOWLEDGE : resolution_id
    TICKET_RESOLUTIONS ||--o| APPROVED_TICKET_RESOLUTIONS : resolution_id
    SUBMITTED_TICKETS ||--o{ APPROVED_TICKET_RESOLUTIONS : source_ticket_id
    SUBMITTED_TICKETS ||--o{ TICKET_RESOLUTION_FEEDBACK : ticket_id
    SUBMITTED_TICKETS o|--o{ TICKET_RESOLUTION_FEEDBACK : source_ticket_id
    TICKET_RESOLUTIONS o|--o{ TICKET_RESOLUTION_FEEDBACK : source_resolution_id
    SUBMITTED_TICKETS o|--o{ RECOMMENDATION_FEEDBACK : ticket_id
```

## 2. Connected and independent tables

### Connected tables

These nine tables participate in the database's declared foreign-key relationships:

- `users`
- `upload_batches`
- `submitted_tickets`
- `classification_confirmations`
- `ticket_resolutions`
- `resolved_ticket_knowledge`
- `approved_ticket_resolutions`
- `ticket_resolution_feedback`
- `recommendation_feedback`

### Independent tables

The following four tables have no foreign-key relationships to the other tables in the inspected schema:

| Table | Purpose |
|---|---|
| `classification_categories` | Stores the configurable ticket classification categories. |
| `knowledge_base` | Stores knowledge-base issue records and their retrieval embeddings. |
| `schema_audit_snapshots` | Stores captured database-schema audit snapshots. |
| `support_tickets` | Separate support-ticket dataset/table; it is not connected to the submitted-ticket workflow by a declared foreign key. |

Independent means there is no declared foreign-key constraint connecting the table; it does not mean the table is unused or unrelated at the application level.

## 3. Foreign-key relationship reference

The following relationships were returned by querying PostgreSQL's `information_schema` for foreign-key constraints in the `public` schema.

| Referencing table.column | Referenced table.column |
|---|---|
| `approved_ticket_resolutions.source_ticket_id` | `submitted_tickets.ticket_id` |
| `approved_ticket_resolutions.approved_by` | `users.id` |
| `approved_ticket_resolutions.resolution_id` | `ticket_resolutions.id` |
| `recommendation_feedback.acted_by` | `users.id` |
| `recommendation_feedback.ticket_id` | `submitted_tickets.ticket_id` |
| `resolved_ticket_knowledge.resolution_id` | `ticket_resolutions.id` |
| `resolved_ticket_knowledge.reviewed_by` | `users.id` |
| `submitted_tickets.confirmation_id` | `classification_confirmations.id` |
| `submitted_tickets.upload_batch_id` | `upload_batches.batch_id` |
| `submitted_tickets.client_id` | `users.id` |
| `submitted_tickets.assigned_to` | `users.id` |
| `ticket_resolution_feedback.ticket_id` | `submitted_tickets.ticket_id` |
| `ticket_resolution_feedback.source_ticket_id` | `submitted_tickets.ticket_id` |
| `ticket_resolution_feedback.source_resolution_id` | `ticket_resolutions.id` |
| `ticket_resolution_feedback.acted_by` | `users.id` |
| `ticket_resolutions.verified_by` | `users.id` |
| `ticket_resolutions.created_by` | `users.id` |
| `ticket_resolutions.ticket_id` | `submitted_tickets.ticket_id` |
| `upload_batches.uploaded_by` | `users.id` |

**Total: 19 declared foreign-key constraints.**

## 4. Interpretation notes

- `submitted_tickets` is the central operational ticket table for the current ticket workflow.
- A submitted ticket can be associated with an upload batch and a classification-confirmation record through its declared foreign keys.
- A ticket can have multiple resolution attempts in `ticket_resolutions`.
- `resolved_ticket_knowledge` is linked one-to-one with a resolution through its unique `resolution_id`; it represents the review candidate.
- `approved_ticket_resolutions` is linked to a resolution through a unique `resolution_id` and records the approved retrieval entry.
- Resolution feedback can refer to the ticket receiving the recommendation and, when applicable, the source ticket and source resolution.
- User relationships represent ownership, assignment, creation, verification, review, approval, or feedback attribution according to the referencing column.
- The diagram shows declared database foreign keys. It does not add inferred links based only on matching values or application logic.

## 5. Scope and accuracy

This document describes the 13 tables and 19 foreign-key constraints observed in the active `public` schema during the pgAdmin inspection. The diagram focuses on primary keys, foreign keys, and unique relationship fields so that the overall model remains readable. For independent tables whose full column definitions were not confirmed in the inspected schema output, the diagram intentionally omits attributes rather than guessing. It is not a complete column-by-column DDL export. For exact live column definitions, constraints, indexes, and data types, the connected PostgreSQL database remains authoritative.
