-- A keyed digest identifies a request. No plaintext email, code or IP is stored here.
CREATE TABLE IF NOT EXISTS requests (
  proof TEXT PRIMARY KEY,
  recipient TEXT NOT NULL,
  network TEXT NOT NULL,
  created INTEGER NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('pending','in_progress','failed','done'))
);
CREATE INDEX IF NOT EXISTS req_time ON requests(created);
CREATE TABLE IF NOT EXISTS consents (
  recipient TEXT PRIMARY KEY,
  notice TEXT NOT NULL,
  confirmed INTEGER NOT NULL
);
