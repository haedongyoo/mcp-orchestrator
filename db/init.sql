-- db/init.sql
-- Bootstrap script for PostgreSQL
-- Note: database is created by POSTGRES_DB env var in docker-compose
CREATE EXTENSION IF NOT EXISTS vector;  -- pgvector for future RAG
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
