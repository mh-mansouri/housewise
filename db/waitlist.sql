-- The Housewise test list (functions/api/waitlist.js). Run once in the D1 database's console.
-- The database is created with jurisdiction "eu" (stored and processed in the EU only).
-- A row holds the day (no time of day), the email, the optional answer and the page language.

CREATE TABLE IF NOT EXISTS signups (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  day   TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  idea  TEXT NOT NULL DEFAULT '',
  lang  TEXT NOT NULL DEFAULT 'en' CHECK (lang IN ('en', 'fa', 'sv'))
);

CREATE INDEX IF NOT EXISTS signups_day ON signups (day);
