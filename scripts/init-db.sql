
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

GRANT ALL PRIVILEGES ON DATABASE nids_db TO postgres;

DO $$
BEGIN
    RAISE NOTICE 'Enhanced NIDS Database Initialized successfully with UUID and PGCrypto extensions.';
END $$;
