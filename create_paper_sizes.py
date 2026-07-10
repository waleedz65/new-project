import sqlite3

conn = sqlite3.connect("database.db")

cursor = conn.cursor()

# ================= TABLE =================
cursor.execute("""
CREATE TABLE IF NOT EXISTS paper_sizes (

    id INTEGER PRIMARY KEY AUTOINCREMENT,

    name TEXT,

    width REAL,

    height REAL,

    size_type TEXT,

    notes TEXT

)
""")

# ================= DEFAULT SIZES =================
sizes = [

    ("A4", 21, 29.7, "final", ""),
    ("A3", 29.7, 42, "final", ""),
    ("A5", 14.8, 21, "final", ""),

    ("66×82.5", 66, 82.5, "parent", ""),
    ("70×100", 70, 100, "parent", ""),
    ("50×70", 50, 70, "parent", ""),

]

for s in sizes:

    cursor.execute("""
        INSERT INTO paper_sizes (

            name,
            width,
            height,
            size_type,
            notes

        )

        VALUES (?, ?, ?, ?, ?)
    """, s)

conn.commit()
conn.close()

print("✅ paper_sizes created")