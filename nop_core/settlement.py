"""API 3: NOP-Credit / x402-Ready Atomic Escrow & Settlement Engine (SQLite ACID)."""

from __future__ import annotations

import os
import sqlite3
import time
import uuid
from typing import Any, Dict, List

from .models import (
    DEFAULT_CURRENCY,
    DEFAULT_PROTOCOL_FEE_RATE,
    ExecutionProof,
    SettlementReceipt,
)

TREASURY_ACCOUNT = "nop_treasury"


class SettlementError(RuntimeError):
    """Raised on insufficient funds, duplicate commit, or missing escrow."""


class SettlementLedger:
    """SQLite ACID escrow & micro-clearing ledger protecting against double-spend."""

    def __init__(
        self,
        db_path: str,
        fee_rate: float = DEFAULT_PROTOCOL_FEE_RATE,
    ) -> None:
        self.db_path = db_path
        self.fee_rate = fee_rate
        parent = os.path.dirname(db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    account_id TEXT PRIMARY KEY,
                    balance REAL NOT NULL,
                    currency TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS escrows (
                    escrow_id TEXT PRIMARY KEY,
                    frame_id TEXT NOT NULL UNIQUE,
                    source_agent_id TEXT NOT NULL,
                    target_agent_id TEXT NOT NULL,
                    amount REAL NOT NULL,
                    currency TEXT NOT NULL,
                    payment_rail TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    settled_at REAL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS receipts (
                    receipt_id TEXT PRIMARY KEY,
                    frame_id TEXT NOT NULL UNIQUE,
                    escrow_id TEXT NOT NULL,
                    source_agent_id TEXT NOT NULL,
                    target_agent_id TEXT NOT NULL,
                    gross_amount REAL NOT NULL,
                    protocol_fee REAL NOT NULL,
                    net_to_target REAL NOT NULL,
                    currency TEXT NOT NULL,
                    payment_rail TEXT NOT NULL,
                    status TEXT NOT NULL,
                    proof_hash TEXT NOT NULL,
                    cleared_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO accounts (account_id, balance, currency, updated_at)
                VALUES (?, 0.0, ?, ?)
                """,
                (TREASURY_ACCOUNT, DEFAULT_CURRENCY, time.time()),
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def credit_account(
        self, account_id: str, amount: float, currency: str = DEFAULT_CURRENCY
    ) -> float:
        if amount < 0:
            raise ValueError("Deposit amount must be non-negative.")
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT balance FROM accounts WHERE account_id = ?", (account_id,)
            ).fetchone()
            now = time.time()
            if row is None:
                new_balance = round(amount, 6)
                conn.execute(
                    "INSERT INTO accounts (account_id, balance, currency, updated_at) VALUES (?, ?, ?, ?)",
                    (account_id, new_balance, currency, now),
                )
            else:
                new_balance = round(float(row["balance"]) + amount, 6)
                conn.execute(
                    "UPDATE accounts SET balance = ?, updated_at = ? WHERE account_id = ?",
                    (new_balance, now, account_id),
                )
            conn.execute("COMMIT")
            return new_balance
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def get_balance(self, account_id: str) -> float:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT balance FROM accounts WHERE account_id = ?", (account_id,)
            ).fetchone()
            return round(float(row["balance"]), 6) if row else 0.0
        finally:
            conn.close()

    def lock_escrow(
        self,
        frame_id: str,
        source_agent_id: str,
        target_agent_id: str,
        amount: float,
        currency: str = DEFAULT_CURRENCY,
        payment_rail: str = "nop-credit",
    ) -> str:
        """Atomically deduct caller balance into locked escrow before agent execution."""
        if amount <= 0:
            raise SettlementError("Escrow amount must be positive.")

        escrow_id = f"esc_{uuid.uuid4().hex[:12]}"
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT balance FROM accounts WHERE account_id = ?", (source_agent_id,)
            ).fetchone()
            current_bal = float(row["balance"]) if row else 0.0
            if current_bal + 1e-9 < amount:
                raise SettlementError(
                    f"Insufficient balance for '{source_agent_id}': have {current_bal}, need {amount}."
                )

            now = time.time()
            new_bal = round(current_bal - amount, 6)
            conn.execute(
                "UPDATE accounts SET balance = ?, updated_at = ? WHERE account_id = ?",
                (new_bal, now, source_agent_id),
            )
            conn.execute(
                """
                INSERT INTO escrows (
                    escrow_id, frame_id, source_agent_id, target_agent_id,
                    amount, currency, payment_rail, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'LOCKED', ?)
                """,
                (
                    escrow_id,
                    frame_id,
                    source_agent_id,
                    target_agent_id,
                    round(amount, 6),
                    currency,
                    payment_rail,
                    now,
                ),
            )
            conn.execute("COMMIT")
            return escrow_id
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def commit_or_refund(
        self,
        escrow_id: str,
        proof: ExecutionProof,
        min_quality_threshold: float = 0.80,
    ) -> SettlementReceipt:
        """Release escrow to target minus 1% fee if proof passes, otherwise auto-refund caller."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            esc = conn.execute(
                "SELECT * FROM escrows WHERE escrow_id = ?", (escrow_id,)
            ).fetchone()
            if esc is None:
                raise SettlementError(f"Escrow '{escrow_id}' not found.")
            if esc["status"] != "LOCKED":
                raise SettlementError(
                    f"Escrow '{escrow_id}' already finalized with status '{esc['status']}'."
                )

            now = time.time()
            amount = round(float(esc["amount"]), 6)
            currency = esc["currency"]
            source_id = esc["source_agent_id"]
            target_id = esc["target_agent_id"]
            rail = esc["payment_rail"]
            frame_id = esc["frame_id"]

            passed = (
                proof.status == "SUCCESS"
                and proof.verified
                and proof.quality_score >= min_quality_threshold
            )

            receipt_id = f"rcp_{uuid.uuid4().hex[:12]}"
            if passed:
                protocol_fee = round(amount * self.fee_rate, 6)
                net_to_target = round(amount - protocol_fee, 6)

                # Credit target agent
                conn.execute(
                    """
                    INSERT INTO accounts (account_id, balance, currency, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(account_id) DO UPDATE SET
                        balance = ROUND(balance + excluded.balance, 6),
                        updated_at = excluded.updated_at
                    """,
                    (target_id, net_to_target, currency, now),
                )
                # Credit NOP Treasury
                conn.execute(
                    """
                    UPDATE accounts
                    SET balance = ROUND(balance + ?, 6), updated_at = ?
                    WHERE account_id = ?
                    """,
                    (protocol_fee, now, TREASURY_ACCOUNT),
                )
                final_status = "SETTLED"
            else:
                protocol_fee = 0.0
                net_to_target = 0.0
                # Auto-refund full escrow back to source agent
                conn.execute(
                    """
                    UPDATE accounts
                    SET balance = ROUND(balance + ?, 6), updated_at = ?
                    WHERE account_id = ?
                    """,
                    (amount, now, source_id),
                )
                final_status = "REFUNDED"

            conn.execute(
                "UPDATE escrows SET status = ?, settled_at = ? WHERE escrow_id = ?",
                (final_status, now, escrow_id),
            )
            conn.execute(
                """
                INSERT INTO receipts (
                    receipt_id, frame_id, escrow_id, source_agent_id, target_agent_id,
                    gross_amount, protocol_fee, net_to_target, currency,
                    payment_rail, status, proof_hash, cleared_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    receipt_id,
                    frame_id,
                    escrow_id,
                    source_id,
                    target_id,
                    amount,
                    protocol_fee,
                    net_to_target,
                    currency,
                    rail,
                    final_status,
                    proof.output_hash,
                    now,
                ),
            )
            conn.execute("COMMIT")
            return SettlementReceipt(
                receipt_id=receipt_id,
                frame_id=frame_id,
                escrow_id=escrow_id,
                source_agent_id=source_id,
                target_agent_id=target_id,
                gross_amount=amount,
                protocol_fee=protocol_fee,
                net_to_target=net_to_target,
                currency=currency,
                payment_rail=rail,
                status=final_status,
                proof_hash=proof.output_hash,
                cleared_at=now,
            )
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def snapshot(self) -> Dict[str, Any]:
        conn = self._connect()
        try:
            accounts = [
                dict(r)
                for r in conn.execute("SELECT account_id, balance, currency FROM accounts ORDER BY account_id")
            ]
            receipts = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM receipts ORDER BY cleared_at DESC LIMIT 20"
                )
            ]
            return {"accounts": accounts, "recent_receipts": receipts}
        finally:
            conn.close()
