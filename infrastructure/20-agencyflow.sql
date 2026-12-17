\getenv app_password APP_DB_PASSWORD
\getenv reporting_password APP_REPORTING_PASSWORD

CREATE ROLE agencyflow_app
LOGIN PASSWORD :'app_password';

CREATE ROLE agencyflow_reporting
LOGIN PASSWORD :'reporting_password';

CREATE DATABASE agencyflow_app
OWNER agencyflow_app;

\connect agencyflow_app

SET ROLE agencyflow_app;

\i /opt/agencyflow/schema.sql

CREATE OR REPLACE VIEW public.inquiry_summary AS
SELECT
    COUNT(*) AS total_inquiries,
    COUNT(*) FILTER (
        WHERE status = 'pending_approval'
    ) AS pending_approval,
    COUNT(*) FILTER (
        WHERE status = 'completed'
    ) AS completed,
    COUNT(*) FILTER (
        WHERE status = 'rejected'
    ) AS rejected,
    COUNT(*) FILTER (
        WHERE status = 'needs_reconciliation'
    ) AS needs_attention,
    COUNT(*) FILTER (
        WHERE status = 'expired'
    ) AS expired,
    COUNT(*) FILTER (
        WHERE status IN ('analyzing', 'executing')
    ) AS processing
FROM public.inquiries;

RESET ROLE;

GRANT CONNECT ON DATABASE agencyflow_app
TO agencyflow_reporting;

GRANT USAGE ON SCHEMA public
TO agencyflow_reporting;

GRANT SELECT ON public.inquiry_summary
TO agencyflow_reporting;