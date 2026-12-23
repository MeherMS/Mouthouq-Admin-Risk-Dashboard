import sqlite3
c = sqlite3.connect("data/lifecycle_check.db")
c.execute("INSERT INTO event_log (deal_id, event_type, actor, source, occurred_at_utc) VALUES (1, 'order_created', 'customer', 'test', '2026-01-01 00:00:00')")
c.commit()
try:
    c.execute("UPDATE event_log SET source = 'x'")
    print("UPDATE NOT BLOCKED")
except sqlite3.DatabaseError as e:
    print("blocked:", e)