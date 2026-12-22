-- SupportIQ: database-managed ticket classification categories.
-- Apply after migration 007.

BEGIN;

CREATE TABLE IF NOT EXISTS classification_categories (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT classification_categories_name_not_blank CHECK (BTRIM(name) <> ''),
    CONSTRAINT classification_categories_description_not_blank CHECK (BTRIM(description) <> '')
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_classification_categories_name_ci
    ON classification_categories (LOWER(name));

INSERT INTO classification_categories (name, description)
VALUES
    (
        'Technical Issue',
        'A software malfunction involving application crashes, unexpected system errors, failed file uploads, broken operations, or software functionality not working as intended, excluding slow response and login problems.'
    ),
    (
        'Payment / Billing',
        'A problem involving subscription payments, duplicate charges, invoices, refunds, payment failures, or incorrect billing amounts.'
    ),
    (
        'Account / Authentication',
        'A problem involving user account access, login failures, incorrect credentials, locked accounts, password resets, authentication failures, or user permissions.'
    ),
    (
        'Application Performance',
        'A problem involving slow application response, long loading times, system latency, freezing, timeouts, or application availability under workload.'
    ),
    (
        'Feature Request',
        'A request to introduce new software functionality, add capabilities, improve existing features, or enhance the product.'
    ),
    (
        'Data / Reporting Issue',
        'A problem involving incorrect, missing, inconsistent, incomplete, or inaccessible business data, reports, or analytics.'
    ),
    (
        'General Inquiry',
        'A question asking how to use an existing software feature, perform an operation in the application, navigate its interface, or understand available software functionality, without reporting a malfunction or requesting a new feature.'
    ),
    (
        'Other',
        'An organizational support request that falls outside the defined software-related categories, including non-software operational, physical equipment, hardware, and administrative support.'
    )
ON CONFLICT DO NOTHING;

COMMIT;
