import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "thermo.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"

ANTOINE_DATA = [
    ("benzene", 333.40, 373.50, 4.72583, 1660.652, -1.461),
    ("benzene", 297.90, 318.00, 0.14591, 39.165, -261.236),
    ("benzene", 421.56, 554.80, 4.60362, 1701.073, 20.806),
    ("benzene", 287.70, 354.07, 4.01814, 1203.835, -53.226),
    ("toluene", 273.13, 297.89, 4.23679, 1426.448, -45.957),
    ("toluene", 303.00, 343.00, 4.08245, 1346.382, -53.508),
    ("toluene", 420.00, 580.00, 4.54436, 1738.123, 0.394),
    ("toluene", 308.52, 384.66, 4.07827, 1343.943, -53.773),
    ("toluene", 273.00, 323.00, 4.14157, 1377.578, -50.507),
]


def init_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    with open(SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
        cursor.executescript(schema_file.read())

    cursor.execute("DELETE FROM antoine_coefficients")
    cursor.executemany(
        """
        INSERT INTO antoine_coefficients (component, t_min_k, t_max_k, A, B, C)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ANTOINE_DATA,
    )

    conn.commit()

    total = cursor.execute("SELECT COUNT(*) FROM antoine_coefficients").fetchone()[0]
    benzene_count = cursor.execute(
        "SELECT COUNT(*) FROM antoine_coefficients WHERE component = 'benzene'"
    ).fetchone()[0]
    toluene_count = cursor.execute(
        "SELECT COUNT(*) FROM antoine_coefficients WHERE component = 'toluene'"
    ).fetchone()[0]
    users_count = cursor.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    conn.close()

    print(f"Base prête : {DB_PATH}")
    print(f"Nombre total de lignes Antoine : {total}")
    print(f"Benzène : {benzene_count} lignes")
    print(f"Toluène : {toluene_count} lignes")
    print(f"Utilisateurs conservés : {users_count}")


if __name__ == "__main__":
    init_database()
