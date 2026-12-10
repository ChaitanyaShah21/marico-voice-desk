"""SQLite persistence for a single simulated campaign."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from .catalogue import IST, Purchase, rupees


CALLBACK_WINDOW = timedelta(minutes=30)


class Conflict(Exception):
    """The requested operation conflicts with the current call or order."""


SCHEMA = """
CREATE TABLE IF NOT EXISTS workbook (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    fingerprint TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory (
    distributor TEXT NOT NULL,
    sku TEXT NOT NULL,
    units INTEGER NOT NULL CHECK (units >= 0),
    PRIMARY KEY (distributor, sku)
);
CREATE TABLE IF NOT EXISTS calls (
    id TEXT PRIMARY KEY,
    retailer TEXT NOT NULL,
    started_at TEXT NOT NULL,
    status TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_call ON calls(retailer)
    WHERE status IN ('ringing', 'connected');
CREATE INDEX IF NOT EXISTS calls_by_retailer_time ON calls(retailer, started_at);
CREATE TABLE IF NOT EXISTS turns (
    call_id TEXT NOT NULL REFERENCES calls(id),
    request_id TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    result TEXT NOT NULL,
    PRIMARY KEY (call_id, request_id)
);
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY,
    call_id TEXT NOT NULL REFERENCES calls(id),
    role TEXT NOT NULL,
    text TEXT NOT NULL,
    locale TEXT NOT NULL,
    detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS activity_by_call ON activity(call_id, id);
CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    call_id TEXT NOT NULL UNIQUE REFERENCES calls(id),
    retailer TEXT NOT NULL,
    distributor TEXT NOT NULL,
    revision INTEGER NOT NULL,
    confirmed_at TEXT NOT NULL,
    effective_at TEXT NOT NULL,
    total_paise INTEGER NOT NULL CHECK (total_paise > 0)
);
CREATE TABLE IF NOT EXISTS order_lines (
    order_id TEXT NOT NULL REFERENCES orders(id),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_paise INTEGER NOT NULL CHECK (unit_price_paise >= 0),
    PRIMARY KEY (order_id, sku)
);
CREATE TABLE IF NOT EXISTS followups (
    id TEXT PRIMARY KEY,
    call_id TEXT NOT NULL REFERENCES calls(id),
    retailer TEXT NOT NULL,
    kind TEXT NOT NULL,
    detail TEXT NOT NULL,
    due_at TEXT,
    status TEXT NOT NULL DEFAULT 'queued',
    UNIQUE (call_id, kind)
);
CREATE INDEX IF NOT EXISTS followups_by_retailer ON followups(retailer, kind, status, due_at);
CREATE TABLE IF NOT EXISTS suppressions (
    retailer TEXT PRIMARY KEY,
    call_id TEXT NOT NULL REFERENCES calls(id)
);
"""


class Store:
    def __init__(self, path, catalogue):
        self.path = Path(path)
        self.catalogue = catalogue
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)
        with self.write() as db:
            source = db.execute("SELECT fingerprint FROM workbook WHERE id = 1").fetchone()
            if source and source["fingerprint"] != catalogue.fingerprint:
                raise ValueError("This database was initialized with a different workbook. Use a new --db path.")
            if source is None:
                # Older demo databases had no fingerprint. Check their inventory keys and adopt this workbook.
                keys = {(row["distributor"], row["sku"]) for row in db.execute("SELECT distributor, sku FROM inventory")}
                if keys and keys != catalogue.inventory.keys():
                    raise ValueError("Existing inventory keys differ from the workbook. Use a new --db path.")
                db.execute("INSERT INTO workbook VALUES (1, ?)", (catalogue.fingerprint,))
            db.executemany(
                "INSERT OR IGNORE INTO inventory VALUES (?, ?, ?)",
                [(distributor, sku, entry.units) for (distributor, sku), entry in catalogue.inventory.items()],
            )

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            yield db
        finally:
            db.close()

    @contextmanager
    def write(self):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    @staticmethod
    def stock(db, distributor):
        return dict(db.execute("SELECT sku, units FROM inventory WHERE distributor = ?", (distributor,)))

    @staticmethod
    def is_suppressed(db, retailer):
        return retailer.suppressed or db.execute(
            "SELECT 1 FROM suppressions WHERE retailer = ?", (retailer.id,),
        ).fetchone() is not None

    def purchase_history(self, db, retailer, as_of):
        purchases = dict(self.catalogue.history[retailer.id])
        latest = db.execute(
            """SELECT l.sku, l.quantity, o.effective_at
               FROM orders o JOIN order_lines l ON o.id = l.order_id
               WHERE o.retailer = ? AND o.effective_at <= ?
               ORDER BY o.effective_at, o.confirmed_at""",
            (retailer.id, as_of.isoformat()),
        )
        for line in latest:
            existing = purchases.get(line["sku"])
            purchases[line["sku"]] = Purchase(
                line["sku"], datetime.fromisoformat(line["effective_at"]).date(),
                line["quantity"], existing.last_quantity if existing else 0,
                existing.monthly_quantity if existing else line["quantity"],
            )
        return purchases

    @staticmethod
    def latest_retailer_call(db, retailer):
        return db.execute(
            """SELECT id, started_at, status FROM calls WHERE retailer = ?
               ORDER BY started_at DESC, rowid DESC LIMIT 1""",
            (retailer.id,),
        ).fetchone()

    def eligibility(self, db, retailer, now, *, retry_of=None):
        if self.is_suppressed(db, retailer):
            return False, "Do not call", 0
        if db.execute(
            "SELECT 1 FROM calls WHERE retailer = ? AND status IN ('ringing', 'connected')",
            (retailer.id,),
        ).fetchone():
            return False, "Call in progress", 0
        recent = self.latest_retailer_call(db, retailer)
        retry = bool(retry_of and recent and recent["id"] == retry_of and recent["status"] == "hangup")
        if retry_of and not retry:
            return False, "Rehearse again from the most recent ended call for this retailer.", 0
        if recent and recent["started_at"] > now.isoformat():
            return False, "Clock precedes retailer’s last call", 0
        if db.execute(
            "SELECT 1 FROM followups WHERE retailer = ? AND kind = 'human' AND status = 'queued'",
            (retailer.id,),
        ).fetchone():
            return False, "Human follow-up pending", 0
        callback = db.execute(
            """SELECT due_at FROM followups WHERE retailer = ? AND kind = 'callback'
               AND status = 'queued' ORDER BY due_at LIMIT 1""",
            (retailer.id,),
        ).fetchone()
        if callback:
            due = datetime.fromisoformat(callback["due_at"])
            if due <= now <= due + CALLBACK_WINDOW:
                return True, "Agreed callback due", 1000
            if now < due:
                return False, f"Callback scheduled {due:%d %b, %H:%M}", 0
            return False, "Callback window missed · review needed", 0
        if not retailer.window_start <= now.time() < retailer.window_end:
            return False, "Outside preferred window", 0
        if recent:
            age = now - datetime.fromisoformat(recent["started_at"])
            if recent["status"] == "no_answer":
                weekly_misses = db.execute(
                    """SELECT COUNT(*) FROM calls WHERE retailer = ? AND status = 'no_answer'
                       AND started_at BETWEEN ? AND ?""",
                    (retailer.id, (now - timedelta(days=7)).isoformat(), now.isoformat()),
                ).fetchone()[0]
                if age < timedelta(days=1) or weekly_misses >= 2:
                    return False, "No-answer retry limit", 0
            elif not retry and age < timedelta(days=retailer.cadence_days):
                return False, "Recent contact", 0
        stock = self.stock(db, retailer.distributor)
        purchases = self.purchase_history(db, retailer, now)
        candidates = self.catalogue.reorder_candidates(retailer, stock, now.date(), purchases)
        if candidates:
            days = (now.date() - candidates[0].ordered_on).days
            if days >= retailer.cadence_days:
                return True, "Replenishment due", days / retailer.cadence_days
        return False, "Replenishment not due", 0

    @staticmethod
    def get_call(db, call_id):
        return db.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone()

    @staticmethod
    def save_call(db, call_id, status, state):
        db.execute(
            "UPDATE calls SET version = version + 1, status = ?, state = ? WHERE id = ?",
            (status, json.dumps(state, ensure_ascii=False), call_id),
        )

    @staticmethod
    def log(db, call_id, role, text, locale, detail):
        db.execute(
            "INSERT INTO activity(call_id, role, text, locale, detail) VALUES (?, ?, ?, ?, ?)",
            (call_id, role, text, locale, json.dumps(detail)),
        )

    @staticmethod
    def timeline(db, call_id):
        return [
            {"role": row["role"], "text": row["text"], "locale": row["locale"], **json.loads(row["detail"])}
            for row in db.execute(
                "SELECT role, text, locale, detail FROM activity WHERE call_id = ? ORDER BY id", (call_id,),
            )
        ]

    @staticmethod
    def latest_reply(db, call_id):
        row = db.execute(
            "SELECT text, detail FROM activity WHERE call_id = ? AND role = 'agent' ORDER BY id DESC LIMIT 1",
            (call_id,),
        ).fetchone()
        return {"text": row["text"], **json.loads(row["detail"])} if row else None

    @staticmethod
    def turn_already_applied(db, call_id, request_id, fingerprint):
        turn = db.execute(
            "SELECT fingerprint FROM turns WHERE call_id = ? AND request_id = ?",
            (call_id, request_id),
        ).fetchone()
        if turn and turn["fingerprint"] != fingerprint:
            raise Conflict("That turn ID was already used for different input.")
        return turn is not None

    @staticmethod
    def record_turn(db, call_id, request_id, fingerprint, version):
        db.execute(
            "INSERT INTO turns (call_id, request_id, fingerprint, result) VALUES (?, ?, ?, ?)",
            # The old schema requires result. Keep a small applied-version marker for existing databases.
            (call_id, request_id, fingerprint, json.dumps({"version": version})),
        )

    @staticmethod
    def complete_callback_attempt(db, call, status):
        started_at = datetime.fromisoformat(call["started_at"])
        db.execute(
            """UPDATE followups SET status = ? WHERE retailer = ? AND kind = 'callback'
               AND status = 'queued' AND due_at BETWEEN ? AND ?""",
            (status, call["retailer"], (started_at - CALLBACK_WINDOW).isoformat(), call["started_at"]),
        )

    @staticmethod
    def suppress(db, call_id, retailer):
        db.execute("INSERT OR IGNORE INTO suppressions VALUES (?, ?)", (retailer.id, call_id))
        db.execute(
            """UPDATE followups SET status = 'cancelled'
               WHERE retailer = ? AND kind = 'callback' AND status = 'queued'""", (retailer.id,),
        )

    @staticmethod
    def followup(db, call_id, retailer, kind, detail, due_at=None):
        task_id = "TASK-" + uuid4().hex[:12].upper()
        db.execute(
            "INSERT INTO followups(id, call_id, retailer, kind, detail, due_at) VALUES (?, ?, ?, ?, ?, ?)",
            (task_id, call_id, retailer.id, kind, detail, due_at.isoformat() if due_at else None),
        )
        return task_id

    @staticmethod
    def followups(db, call_id):
        return [
            dict(row) for row in db.execute(
                "SELECT id, kind, detail, due_at, status FROM followups WHERE call_id = ?", (call_id,),
            )
        ]

    def commit_order(self, db, call, retailer, basket, revision, summary_prices):
        """All lines are checked under one write lock before stock or orders change."""
        prior = self.find_order(db, call["id"])
        if prior:
            return prior, []
        balances = self.stock(db, retailer.distributor)
        shortages = [sku for sku, qty in basket.items() if qty > balances.get(sku, 0)]
        if shortages:
            return None, shortages
        for sku, qty in basket.items():
            product = self.catalogue.products[sku]
            if type(qty) is not int or qty < product.minimum or product.price != summary_prices.get(sku):
                raise Conflict("The basket changed. Ask for a fresh read-back.")
        order_id = "ORD-" + uuid4().hex[:12].upper()
        total = sum(self.catalogue.products[sku].price * qty for sku, qty in basket.items())
        db.execute(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (order_id, call["id"], retailer.id, retailer.distributor, revision,
             datetime.now(IST).isoformat(timespec="seconds"), call["started_at"], total),
        )
        for sku, qty in basket.items():
            product = self.catalogue.products[sku]
            db.execute("INSERT INTO order_lines VALUES (?, ?, ?, ?)", (order_id, sku, qty, product.price))
            db.execute(
                "UPDATE inventory SET units = units - ? WHERE distributor = ? AND sku = ?",
                (qty, retailer.distributor, sku),
            )
        return self.find_order(db, call["id"]), []

    def find_order(self, db, call_id):
        row = db.execute("SELECT * FROM orders WHERE call_id = ?", (call_id,)).fetchone()
        if not row:
            return None
        lines = []
        for line in db.execute("SELECT * FROM order_lines WHERE order_id = ? ORDER BY sku", (row["id"],)):
            product = self.catalogue.products[line["sku"]]
            saved_price = line["unit_price_paise"]
            lines.append({
                **product.line(line["quantity"]),
                "unit_billing_price_inr": rupees(saved_price),
                "line_value_inr": rupees(saved_price * line["quantity"]),
            })
        return {
            "order_id": row["id"], "call_id": call_id, "retailer_id": row["retailer"],
            "distributor_id": row["distributor"], "confirmation_status": "confirmed",
            "confirmed_at": row["confirmed_at"], "basket_revision": row["revision"],
            "integration_status": "captured_in_simulator", "currency": "INR",
            "lines": lines, "order_value_inr": rupees(row["total_paise"]),
        }
