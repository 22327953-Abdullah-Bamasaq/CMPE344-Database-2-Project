-- =====================================================
-- FILE: Add_Password.sql   (run once in the Supabase SQL Editor)
-- Adds the password column used for login authentication.
-- The password is stored as a salted hash, never as plain text.
-- =====================================================
ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS password_hash TEXT;
