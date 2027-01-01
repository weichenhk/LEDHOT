-- Nothing else is stored: no IP address, browser or name.
CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, time TEXT NOT NULL DEFAULT (datetime('now')), page TEXT NOT NULL, country TEXT NOT NULL, message TEXT NOT NULL, contact TEXT NOT NULL, mailed INTEGER NOT NULL DEFAULT 0);
