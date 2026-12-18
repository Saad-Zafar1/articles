"""Run with Python 3.9+ from any directory. Only synthetic records are used."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from tempfile import TemporaryDirectory
import sqlite3

article = Path(__file__).with_name("README.md").read_text(encoding="utf-8-sig")
grant = ("agent-7", "A", 4000, "USD")
expires = 60
cases = [
    ("original", grant, 10, True),
    ("retry", grant, 11, False),
    ("order", ("agent-7", "B", 4000, "USD"), 10, False),
    ("amount", ("agent-7", "A", 4900, "USD"), 10, False),
    ("caller", ("agent-8", "A", 4000, "USD"), 10, False),
    ("expired", grant, 60, False),
]
approved = True
used = False
for name, request, now, expected in cases:
    if name != "retry":
        used = False
    broad = approved
    bound = approved and request == grant and now < expires and not used
    if bound:
        used = True
    print(name, broad, bound)
    assert bound == expected

query = article.split("```sql\n")[-1].split("```")[0]
db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE refund_events(tenant_id, approval_id, provider_refund_id, outcome)")
for receipt, count in [("r1", 0), ("r1", 0), ("r2", 1)]:
    db.execute("INSERT INTO refund_events VALUES(1, 1, ?, 'succeeded')", (receipt,))
    assert len(db.execute(query).fetchall()) == count
    print(receipt, count, "alerts")

def race(path, atomic):
    gate = Barrier(2, timeout=10)
    def worker(_):
        conn = sqlite3.connect(path, isolation_level=None)
        try:
            ready = conn.execute("SELECT state FROM grants WHERE id=1").fetchone()[0]
            gate.wait()  # Force both readers to observe the same original state.
            if ready != "approved":
                return 0
            sql = "UPDATE grants SET state='pending' WHERE id=1"
            if atomic:
                sql += " AND state='approved'"
            return conn.execute(sql).rowcount
        finally:
            conn.close()
    with ThreadPoolExecutor(2) as pool:
        return sum(pool.map(worker, range(2)))

with TemporaryDirectory() as folder:
    path = Path(folder) / "lab.db"
    setup = sqlite3.connect(path, isolation_level=None)
    setup.execute("CREATE TABLE grants(id INTEGER PRIMARY KEY, state TEXT)")
    setup.execute("INSERT INTO grants VALUES(1, 'approved')")
    for atomic in (False, True):
        results = []
        for _ in range(100):
            setup.execute("UPDATE grants SET state='approved'")
            results.append(race(path, atomic))
        print("atomic", atomic, "double claims", results.count(2), "/ 100")
        assert results == [1 if atomic else 2] * 100
    setup.close()

