CREATE TABLE IF NOT EXISTS antoine_coefficients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    component TEXT NOT NULL,
    t_min_k REAL NOT NULL,
    t_max_k REAL NOT NULL,
    A REAL NOT NULL,
    B REAL NOT NULL,
    C REAL NOT NULL,
    UNIQUE(component, t_min_k, t_max_k, A, B, C)
);

CREATE INDEX IF NOT EXISTS idx_component_temp
ON antoine_coefficients (component, t_min_k, t_max_k);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
