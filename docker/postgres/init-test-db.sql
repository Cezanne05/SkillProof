SELECT 'CREATE DATABASE skillproof_test'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'skillproof_test')\gexec
