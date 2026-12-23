-- A small profile picture (made smaller in the browser first), shown in the account menu.
ALTER TABLE users ADD COLUMN picture bytea CHECK (octet_length(picture) <= 300000);
ALTER TABLE users ADD COLUMN picture_type text CHECK (picture_type IN ('image/jpeg', 'image/png', 'image/webp'));
