"""Isolated unit tests for backend/app/demo_seed.py.

These tests verify dataset invariants, password prompting/validation,
fail-closed database identity checks, and atomic transaction rollback without
connecting to any PostgreSQL database.
"""

from __future__ import annotations

from collections import defaultdict
from unittest.mock import MagicMock

import pytest

from sqlalchemy import create_engine, text

from app import demo_seed
from app.core.demo_database import UnsafeDemoDatabaseError
from app.models.stock_movement import MovementType
from app.models.user import UserRole


def test_demo_dataset_counts_and_inventory_invariants() -> None:
    roles = [u["role"] for u in demo_seed.DEMO_USERS]
    assert roles.count(UserRole.ADMIN.value) == 1
    assert roles.count(UserRole.STAFF.value) == 2
    assert all(u["email"].endswith("@example.com") for u in demo_seed.DEMO_USERS)

    category_names = [c["name"] for c in demo_seed.DEMO_CATEGORIES]
    assert category_names == [
        "Office Supplies",
        "Electronics",
        "Packaging",
        "Cleaning",
        "Safety Equipment",
        "Storage",
    ]
    assert len(demo_seed.DEMO_SUPPLIERS) == 5
    assert all(
        s["email"].endswith("@example.com") for s in demo_seed.DEMO_SUPPLIERS
    )

    assert len(demo_seed.DEMO_PRODUCTS) == 24
    skus = {str(p["sku"]).strip().upper() for p in demo_seed.DEMO_PRODUCTS}
    assert len(skus) == 24

    assert len(demo_seed.DEMO_MOVEMENTS) == 50
    refs = [m[5] for m in demo_seed.DEMO_MOVEMENTS]
    assert len(set(refs)) == 50

    user_emails = {u["email"] for u in demo_seed.DEMO_USERS}
    stock_levels: dict[str, int] = defaultdict(int)
    stock_in_totals: dict[str, int] = defaultdict(int)
    stock_out_totals: dict[str, int] = defaultdict(int)

    for sku, mtype, qty, days_ago, actor_email, _ref, _note in demo_seed.DEMO_MOVEMENTS:
        assert sku in skus
        assert actor_email in user_emails
        assert 0 <= days_ago <= 89
        assert qty > 0
        if mtype is MovementType.STOCK_IN:
            stock_levels[sku] += qty
            stock_in_totals[sku] += qty
        else:
            stock_levels[sku] -= qty
            stock_out_totals[sku] += qty
            assert stock_levels[sku] >= 0, f"Negative stock simulated for {sku}"

    for sku in skus:
        assert stock_levels[sku] == stock_in_totals[sku] - stock_out_totals[sku]

    reorder_by_sku = {
        str(p["sku"]): int(p["reorder_level"]) for p in demo_seed.DEMO_PRODUCTS
    }
    low_stock = [
        sku for sku in skus if 0 < stock_levels[sku] <= reorder_by_sku[sku]
    ]
    out_of_stock = [sku for sku in skus if stock_levels[sku] == 0]
    normal_stock = [
        sku for sku in skus if stock_levels[sku] > reorder_by_sku[sku]
    ]
    assert len(low_stock) >= 4
    assert len(out_of_stock) >= 3
    assert len(normal_stock) >= 10


def test_prompt_demo_passwords_validates_match_and_strength() -> None:
    inputs = iter(["AdminPass1", "AdminPass1", "StaffPass1", "StaffPass1"])
    admin_pw, staff_pw = demo_seed.prompt_demo_passwords(
        prompt_fn=lambda _msg: next(inputs)
    )
    assert admin_pw == "AdminPass1"
    assert staff_pw == "StaffPass1"

    mismatch = iter(["AdminPass1", "AdminPass2"])
    with pytest.raises(ValueError, match="do not match"):
        demo_seed.prompt_demo_passwords(prompt_fn=lambda _msg: next(mismatch))

    weak = iter(["onlyletters", "onlyletters"])
    with pytest.raises(ValueError, match="letter and one number"):
        demo_seed.prompt_demo_passwords(prompt_fn=lambda _msg: next(weak))


def test_run_demo_seed_aborts_before_write_when_identity_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        demo_seed,
        "load_demo_database_url",
        lambda: "postgresql+psycopg://stockwise_demo:Pass1@localhost:5432/stockwise_demo_db",
    )
    monkeypatch.setattr(
        demo_seed,
        "prompt_demo_passwords",
        lambda prompt_fn=None: ("AdminPass1", "StaffPass1"),
    )

    fake_tx = MagicMock()
    fake_conn = MagicMock()
    fake_conn.in_transaction.return_value = False
    fake_conn.begin.return_value = fake_tx
    fake_engine = MagicMock()
    fake_engine.connect.return_value.__enter__.return_value = fake_conn
    monkeypatch.setattr(demo_seed, "create_engine", lambda *a, **kw: fake_engine)

    def fail_identity(_conn: object) -> None:
        raise UnsafeDemoDatabaseError("Refusing to continue.")

    monkeypatch.setattr(demo_seed, "assert_connected_to_demo_database", fail_identity)
    seed_called = False

    def fake_seed(*_a: object, **_kw: object) -> None:
        nonlocal seed_called
        seed_called = True

    monkeypatch.setattr(demo_seed, "seed_demo_data", fake_seed)

    with pytest.raises(UnsafeDemoDatabaseError, match="Refusing to continue"):
        demo_seed.run_demo_seed()

    assert not seed_called
    fake_conn.begin.assert_called_once()
    fake_tx.rollback.assert_called_once()
    fake_tx.commit.assert_not_called()
    fake_engine.dispose.assert_called_once()


def test_run_demo_seed_rolls_back_outer_transaction_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        demo_seed,
        "load_demo_database_url",
        lambda: "postgresql+psycopg://stockwise_demo:Pass1@localhost:5432/stockwise_demo_db",
    )
    monkeypatch.setattr(
        demo_seed,
        "prompt_demo_passwords",
        lambda prompt_fn=None: ("AdminPass1", "StaffPass1"),
    )
    monkeypatch.setattr(
        demo_seed, "assert_connected_to_demo_database", lambda _conn: None
    )

    fake_tx = MagicMock()
    fake_conn = MagicMock()
    fake_conn.in_transaction.return_value = False
    fake_conn.begin.return_value = fake_tx
    fake_engine = MagicMock()
    fake_engine.connect.return_value.__enter__.return_value = fake_conn
    monkeypatch.setattr(demo_seed, "create_engine", lambda *a, **kw: fake_engine)

    fake_session = MagicMock()
    monkeypatch.setattr(demo_seed, "Session", lambda *a, **kw: fake_session)

    def boom(*_a: object, **_kw: object) -> None:
        raise RuntimeError("Simulated seed failure")

    monkeypatch.setattr(demo_seed, "seed_demo_data", boom)

    with pytest.raises(RuntimeError, match="Simulated seed failure"):
        demo_seed.run_demo_seed()

    fake_tx.rollback.assert_called_once()
    fake_tx.commit.assert_not_called()
    fake_session.close.assert_called_once()
    fake_engine.dispose.assert_called_once()


def test_run_demo_seed_begins_transaction_before_identity_selects_and_commits_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Real SQLAlchemy Connection: identity SELECTs must not conflict with begin()."""
    in_memory_engine = create_engine("sqlite:///:memory:")
    events: list[str] = []

    monkeypatch.setattr(
        demo_seed,
        "load_demo_database_url",
        lambda: "postgresql+psycopg://stockwise_demo:Pass1@localhost:5432/stockwise_demo_db",
    )
    monkeypatch.setattr(
        demo_seed,
        "prompt_demo_passwords",
        lambda prompt_fn=None: ("AdminPass1", "StaffPass1"),
    )
    monkeypatch.setattr(demo_seed, "create_engine", lambda *a, **kw: in_memory_engine)

    def fake_identity(conn: object) -> None:
        # Triggers real SQLAlchemy 2.x autobegin if begin() was not already called.
        assert conn.in_transaction()  # type: ignore[attr-defined]
        conn.execute(text("SELECT 1"))  # type: ignore[attr-defined]
        events.append("identity")

    monkeypatch.setattr(demo_seed, "assert_connected_to_demo_database", fake_identity)

    expected_summary = demo_seed.SeedSummary(1, 6, 5, 24, 50, 3, 6, 5, 24, 50)

    def fake_seed(session: object, **_kw: object) -> demo_seed.SeedSummary:
        assert session.connection().in_transaction()  # type: ignore[attr-defined]
        session.execute(text("SELECT 1"))  # type: ignore[attr-defined]
        session.commit()  # type: ignore[attr-defined]
        assert session.connection().in_transaction()  # type: ignore[attr-defined]
        events.append("seed")
        return expected_summary

    monkeypatch.setattr(demo_seed, "seed_demo_data", fake_seed)

    result = demo_seed.run_demo_seed()
    assert result == expected_summary
    assert events == ["identity", "seed"]


def test_run_demo_seed_reuses_already_active_transaction_without_calling_begin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If a connection already has an active transaction, do not call begin()."""
    in_memory_engine = create_engine("sqlite:///:memory:")
    raw_conn = in_memory_engine.connect()
    # Trigger SQLAlchemy 2.x autobegin before run_demo_seed inspects the connection.
    raw_conn.execute(text("SELECT 1"))
    assert raw_conn.in_transaction()

    class _ConnWrapper:
        def __enter__(self):
            return raw_conn

        def __exit__(self, *_args: object) -> None:
            raw_conn.close()

    fake_engine = MagicMock()
    fake_engine.connect.return_value = _ConnWrapper()

    monkeypatch.setattr(
        demo_seed,
        "load_demo_database_url",
        lambda: "postgresql+psycopg://stockwise_demo:Pass1@localhost:5432/stockwise_demo_db",
    )
    monkeypatch.setattr(
        demo_seed,
        "prompt_demo_passwords",
        lambda prompt_fn=None: ("AdminPass1", "StaffPass1"),
    )
    monkeypatch.setattr(demo_seed, "create_engine", lambda *a, **kw: fake_engine)
    monkeypatch.setattr(
        demo_seed,
        "assert_connected_to_demo_database",
        lambda conn: conn.execute(text("SELECT 1")),
    )

    expected_summary = demo_seed.SeedSummary(1, 6, 5, 24, 50, 3, 6, 5, 24, 50)
    monkeypatch.setattr(
        demo_seed, "seed_demo_data", lambda *_a, **_kw: expected_summary
    )

    result = demo_seed.run_demo_seed()
    assert result == expected_summary
    in_memory_engine.dispose()
