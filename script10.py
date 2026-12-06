import sqlite3
c = sqlite3.connect("./demo_data/risk_full.db")
for t in ["customers","stores","deals","transactions","payment_events","risk_scores","users","shipments","lifecycle_deals","event_log","warning"]:
    print(f"{t:20s} {c.execute(f'select count(*) from {t}').fetchone()[0]:>12,}")
print()
for row in c.execute("select status, count(*) from deals group by status"):
    print(row)