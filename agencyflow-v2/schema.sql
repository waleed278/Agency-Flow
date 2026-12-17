-- Run against the dedicated agencyflow_app database, not the n8n database.
CREATE TABLE IF NOT EXISTS inquiries (
    inquiry_id text PRIMARY KEY,
    request_key uuid UNIQUE NOT NULL,
    payload_hash text NOT NULL,
    payload jsonb NOT NULL,
    status text NOT NULL CHECK (status IN ('analyzing','pending_approval','executing','completed','rejected','expired','needs_reconciliation')),
    review jsonb,
    approval_path text,
    expires_at timestamptz,
    decision text CHECK (decision IN ('approved','rejected')),
    result jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS inquiries_created_at_idx ON inquiries (created_at DESC);
