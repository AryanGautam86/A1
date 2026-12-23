-- Admins can open the admin dashboard: activity of all users, never the text of their chats.
ALTER TABLE users ADD COLUMN is_admin boolean NOT NULL DEFAULT false;
-- A second password, only for the dashboard. Stored scrambled, like the login password.
ALTER TABLE users ADD COLUMN admin_password text;
