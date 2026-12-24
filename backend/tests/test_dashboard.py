from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.models.stock_movement import StockMovement
from app.models.user import User

DASHBOARD_URL = "/api/v1/dashboard"
CATEGORIES_URL = "/api/v1/categories"
PRODUCTS_URL = "/api/v1/products"
SUPPLIERS_URL = "/api/v1/suppliers"
STOCK_URL = "/api/v1/stock"

DASHBOARD_PATHS = (
    "/overview",
    "/stock-movements",
    "/category-distribution",
    "/low-stock",
    "/recent-activity",
)


def as_decimal(value: object) -> Decimal:
    return Decimal(str(value))


def make_category(client: TestClient, headers: dict, name: str) -> int:
    response = client.post(
        CATEGORIES_URL, json={"name": name}, headers=headers
    )
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def make_supplier(client: TestClient, headers: dict, name: str) -> int:
    response = client.post(SUPPLIERS_URL, json={"name": name}, headers=headers)
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def make_product(
    client: TestClient,
    headers: dict,
    sku: str,
    *,
    name: str | None = None,
    unit_price: str = "10.00",
    reorder_level: int = 0,
    category_id: int | None = None,
    supplier_id: int | None = None,
) -> dict:
    payload = {
        "name": name or f"Product {sku}",
        "sku": sku,
        "unit_price": unit_price,
        "reorder_level": reorder_level,
    }
    if category_id is not None:
        payload["category_id"] = category_id
    if supplier_id is not None:
        payload["supplier_id"] = supplier_id

    response = client.post(PRODUCTS_URL, json=payload, headers=headers)
    assert response.status_code == 201, response.json()
    return response.json()


def do_stock_in(
    client: TestClient,
    headers: dict,
    product_id: int,
    quantity: int,
    *,
    reference_number: str | None = None,
) -> dict:
    payload: dict = {"product_id": product_id, "quantity": quantity}
    if reference_number is not None:
        payload["reference_number"] = reference_number
    response = client.post(f"{STOCK_URL}/in", json=payload, headers=headers)
    assert response.status_code == 201, response.json()
    return response.json()


def do_stock_out(
    client: TestClient,
    headers: dict,
    product_id: int,
    quantity: int,
    *,
    reference_number: str | None = None,
) -> dict:
    payload: dict = {"product_id": product_id, "quantity": quantity}
    if reference_number is not None:
        payload["reference_number"] = reference_number
    response = client.post(f"{STOCK_URL}/out", json=payload, headers=headers)
    assert response.status_code == 201, response.json()
    return response.json()


def set_movement_timestamps(
    db_session: Session, product_id: int, timestamps: list[datetime]
) -> None:
    movements = list(
        db_session.scalars(
            select(StockMovement)
            .where(StockMovement.product_id == product_id)
            .order_by(StockMovement.id)
        )
    )
    assert len(movements) == len(timestamps)
    for movement, timestamp in zip(movements, timestamps):
        movement.created_at = timestamp
    db_session.commit()


def dashboard_utc_today(db_session: Session) -> date:
    today = db_session.scalar(
        select(cast(func.timezone("UTC", func.now()), Date))
    )
    assert today is not None
    return today


# --- Authorization ---


def test_dashboard_endpoints_require_authentication(client: TestClient) -> None:
    for path in DASHBOARD_PATHS:
        response = client.get(f"{DASHBOARD_URL}{path}")
        assert response.status_code == 401, path
        assert response.json()["detail"] == "Could not validate credentials."


def test_dashboard_endpoints_allow_admin_and_staff(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    for path in DASHBOARD_PATHS:
        for label, headers in (
            ("admin", admin_headers),
            ("staff", staff_headers),
        ):
            response = client.get(f"{DASHBOARD_URL}{path}", headers=headers)
            assert response.status_code == 200, (path, label, response.text)


# --- Empty database ---


def test_dashboard_empty_database_returns_safe_values(
    client: TestClient, staff_headers: dict, db_session: Session
) -> None:
    overview = client.get(f"{DASHBOARD_URL}/overview", headers=staff_headers)
    assert overview.status_code == 200
    body = overview.json()
    assert body == {
        "total_products": 0,
        "total_categories": 0,
        "total_suppliers": 0,
        "total_units_in_stock": 0,
        "total_inventory_value": body["total_inventory_value"],
        "low_stock_products": 0,
        "out_of_stock_products": 0,
    }
    assert as_decimal(body["total_inventory_value"]) == Decimal("0.00")

    distribution = client.get(
        f"{DASHBOARD_URL}/category-distribution", headers=staff_headers
    )
    assert distribution.status_code == 200
    assert distribution.json() == {"items": []}

    low_stock = client.get(
        f"{DASHBOARD_URL}/low-stock", headers=staff_headers
    )
    assert low_stock.status_code == 200
    assert low_stock.json() == {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
        "pages": 0,
    }

    recent = client.get(
        f"{DASHBOARD_URL}/recent-activity", headers=staff_headers
    )
    assert recent.status_code == 200
    assert recent.json() == {"items": [], "limit": 10}

    today = dashboard_utc_today(db_session)
    movements = client.get(
        f"{DASHBOARD_URL}/stock-movements", headers=staff_headers
    )
    assert movements.status_code == 200
    movement_body = movements.json()
    assert movement_body["start_date"] == str(today - timedelta(days=29))
    assert movement_body["end_date"] == str(today)
    assert len(movement_body["items"]) == 30
    assert all(
        item["stock_in"] == 0 and item["stock_out"] == 0
        for item in movement_body["items"]
    )


# --- Overview ---


def test_overview_statistics_and_inventory_value(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    electronics = make_category(client, admin_headers, "Electronics")
    office = make_category(client, admin_headers, "Office")
    make_category(client, admin_headers, "Empty")  # Counted even with no products.
    supplier_one = make_supplier(client, admin_headers, "Supplier One")
    make_supplier(client, admin_headers, "Supplier Two")

    p1 = make_product(
        client,
        admin_headers,
        "OV-1",
        name="Laptop",
        unit_price="19.99",
        reorder_level=5,
        category_id=electronics,
        supplier_id=supplier_one,
    )
    make_product(
        client,
        admin_headers,
        "OV-2",
        name="Mouse",
        unit_price="5.50",
        reorder_level=2,
        category_id=office,
    )
    p3 = make_product(
        client,
        admin_headers,
        "OV-3",
        name="Monitor",
        unit_price="100.00",
        reorder_level=3,
        category_id=electronics,
    )
    p4 = make_product(
        client,
        admin_headers,
        "OV-4",
        name="Cable",
        unit_price="2.00",
        reorder_level=5,
    )

    do_stock_in(client, admin_headers, p1["id"], 10)  # 199.90
    # OV-2 stays at 0: low stock and out of stock.
    do_stock_in(client, admin_headers, p3["id"], 5)  # 500.00
    do_stock_in(client, admin_headers, p4["id"], 5)  # 10.00, qty == reorder

    response = client.get(f"{DASHBOARD_URL}/overview", headers=staff_headers)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "total_products",
        "total_categories",
        "total_suppliers",
        "total_units_in_stock",
        "total_inventory_value",
        "low_stock_products",
        "out_of_stock_products",
    }
    assert body["total_products"] == 4
    assert body["total_categories"] == 3
    assert body["total_suppliers"] == 2
    assert body["total_units_in_stock"] == 20
    assert as_decimal(body["total_inventory_value"]) == Decimal("709.90")
    assert body["low_stock_products"] == 2  # OV-2 and OV-4 (boundary).
    assert body["out_of_stock_products"] == 1  # OV-2 only.


# --- Category distribution ---


def test_category_distribution_includes_uncategorized_and_zero_groups(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    electronics = make_category(client, admin_headers, "Electronics")
    office = make_category(client, admin_headers, "Office")
    make_category(client, admin_headers, "Empty")

    p1 = make_product(
        client,
        admin_headers,
        "CD-1",
        name="Router",
        unit_price="10.00",
        category_id=electronics,
    )
    p2 = make_product(
        client,
        admin_headers,
        "CD-2",
        name="Keyboard",
        unit_price="5.00",
        category_id=electronics,
    )
    p3 = make_product(
        client,
        admin_headers,
        "CD-3",
        name="Pen",
        unit_price="2.50",
        category_id=office,
    )
    p4 = make_product(
        client,
        admin_headers,
        "CD-4",
        name="Loose Item",
        unit_price="7.00",
    )

    do_stock_in(client, admin_headers, p1["id"], 4)
    do_stock_in(client, admin_headers, p2["id"], 3)
    do_stock_in(client, admin_headers, p3["id"], 2)
    do_stock_in(client, admin_headers, p4["id"], 6)

    response = client.get(
        f"{DASHBOARD_URL}/category-distribution", headers=staff_headers
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["category_name"] for item in items] == [
        "Electronics",
        "Empty",
        "Office",
        "Uncategorized",
    ]

    by_name = {item["category_name"]: item for item in items}
    assert by_name["Electronics"] == {
        "category_id": electronics,
        "category_name": "Electronics",
        "product_count": 2,
        "total_units": 7,
        "inventory_value": by_name["Electronics"]["inventory_value"],
    }
    assert as_decimal(by_name["Electronics"]["inventory_value"]) == Decimal("55.00")

    assert by_name["Empty"]["category_id"] > 0
    assert by_name["Empty"]["category_name"] == "Empty"
    assert by_name["Empty"]["product_count"] == 0
    assert by_name["Empty"]["total_units"] == 0
    assert as_decimal(by_name["Empty"]["inventory_value"]) == Decimal("0.00")

    assert by_name["Office"]["category_id"] == office
    assert by_name["Office"]["product_count"] == 1
    assert by_name["Office"]["total_units"] == 2
    assert as_decimal(by_name["Office"]["inventory_value"]) == Decimal("5.00")

    uncategorized = by_name["Uncategorized"]
    assert uncategorized["category_id"] is None
    assert uncategorized["product_count"] == 1
    assert uncategorized["total_units"] == 6
    assert as_decimal(uncategorized["inventory_value"]) == Decimal("42.00")


# --- Stock movement analytics ---


def test_stock_movement_analytics_aggregates_and_zero_fills_days(
    client: TestClient,
    admin_headers: dict,
    staff_headers: dict,
    db_session: Session,
) -> None:
    product = make_product(client, admin_headers, "SM-1", name="Movement Item")

    do_stock_in(client, admin_headers, product["id"], 10)
    do_stock_out(client, admin_headers, product["id"], 4)
    do_stock_in(client, admin_headers, product["id"], 5)
    do_stock_out(client, admin_headers, product["id"], 3)

    set_movement_timestamps(
        db_session,
        product["id"],
        [
            datetime(2026, 3, 1, 8, 0, tzinfo=timezone.utc),
            datetime(2026, 3, 1, 23, 30, tzinfo=timezone.utc),
            datetime(2026, 3, 2, 0, 15, tzinfo=timezone.utc),
            datetime(2026, 3, 4, 12, 0, tzinfo=timezone.utc),
        ],
    )

    response = client.get(
        f"{DASHBOARD_URL}/stock-movements",
        params={"start_date": "2026-03-01", "end_date": "2026-03-04"},
        headers=staff_headers,
    )
    assert response.status_code == 200
    assert response.json() == {
        "start_date": "2026-03-01",
        "end_date": "2026-03-04",
        "items": [
            {"date": "2026-03-01", "stock_in": 10, "stock_out": 4},
            {"date": "2026-03-02", "stock_in": 5, "stock_out": 0},
            {"date": "2026-03-03", "stock_in": 0, "stock_out": 0},
            {"date": "2026-03-04", "stock_in": 0, "stock_out": 3},
        ],
    }

    # Narrow range excludes days outside the filter.
    narrowed = client.get(
        f"{DASHBOARD_URL}/stock-movements",
        params={"start_date": "2026-03-02", "end_date": "2026-03-03"},
        headers=staff_headers,
    )
    assert narrowed.status_code == 200
    assert narrowed.json()["items"] == [
        {"date": "2026-03-02", "stock_in": 5, "stock_out": 0},
        {"date": "2026-03-03", "stock_in": 0, "stock_out": 0},
    ]

    # The day-1 23:30 UTC movement is not counted on day 2.
    day_two_only = client.get(
        f"{DASHBOARD_URL}/stock-movements",
        params={"start_date": "2026-03-02", "end_date": "2026-03-02"},
        headers=staff_headers,
    )
    assert day_two_only.status_code == 200
    assert day_two_only.json()["items"] == [
        {"date": "2026-03-02", "stock_in": 5, "stock_out": 0}
    ]


def test_stock_movement_analytics_validation_and_default_range(
    client: TestClient, staff_headers: dict, db_session: Session
) -> None:
    bad_range = client.get(
        f"{DASHBOARD_URL}/stock-movements",
        params={"start_date": "2026-03-05", "end_date": "2026-03-01"},
        headers=staff_headers,
    )
    assert bad_range.status_code == 422
    assert bad_range.json()["detail"] == "start_date must not be after end_date."

    bad_date = client.get(
        f"{DASHBOARD_URL}/stock-movements",
        params={"start_date": "not-a-date"},
        headers=staff_headers,
    )
    assert bad_date.status_code == 422

    today = dashboard_utc_today(db_session)
    response = client.get(
        f"{DASHBOARD_URL}/stock-movements", headers=staff_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["end_date"] == str(today)
    assert body["start_date"] == str(today - timedelta(days=29))
    assert len(body["items"]) == 30
    assert body["items"][0]["date"] == body["start_date"]
    assert body["items"][-1]["date"] == body["end_date"]


# --- Low-stock summary ---


def test_low_stock_summary_filters_categories_and_paginates(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    electronics = make_category(client, admin_headers, "Electronics")
    office = make_category(client, admin_headers, "Office")

    low = make_product(
        client,
        admin_headers,
        "LS-1",
        name="A Low",
        reorder_level=5,
        category_id=electronics,
    )
    equal = make_product(
        client,
        admin_headers,
        "LS-2",
        name="B Equal",
        reorder_level=5,
        category_id=office,
    )
    ok = make_product(
        client,
        admin_headers,
        "LS-3",
        name="C OK",
        reorder_level=5,
        category_id=office,
    )
    zero = make_product(
        client, admin_headers, "LS-4", name="D Zero", reorder_level=0
    )

    do_stock_in(client, admin_headers, low["id"], 2)
    do_stock_in(client, admin_headers, equal["id"], 5)
    do_stock_in(client, admin_headers, ok["id"], 6)
    # zero stays at 0 with reorder_level 0, so it is included.

    response = client.get(
        f"{DASHBOARD_URL}/low-stock", headers=staff_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["pages"] == 1
    assert [item["sku"] for item in body["items"]] == [
        "LS-1",
        "LS-2",
        "LS-4",
    ]
    assert body["items"][0] == {
        "id": low["id"],
        "name": "A Low",
        "sku": "LS-1",
        "quantity_on_hand": 2,
        "reorder_level": 5,
        "category_name": "Electronics",
    }
    assert body["items"][1] == {
        "id": equal["id"],
        "name": "B Equal",
        "sku": "LS-2",
        "quantity_on_hand": 5,
        "reorder_level": 5,
        "category_name": "Office",
    }
    assert body["items"][2] == {
        "id": zero["id"],
        "name": "D Zero",
        "sku": "LS-4",
        "quantity_on_hand": 0,
        "reorder_level": 0,
        "category_name": None,
    }
    assert ok["id"] not in {item["id"] for item in body["items"]}

    page_one = client.get(
        f"{DASHBOARD_URL}/low-stock",
        params={"page": 1, "page_size": 2},
        headers=staff_headers,
    ).json()
    assert page_one["total"] == 3
    assert page_one["pages"] == 2
    assert [item["sku"] for item in page_one["items"]] == ["LS-1", "LS-2"]

    page_two = client.get(
        f"{DASHBOARD_URL}/low-stock",
        params={"page": 2, "page_size": 2},
        headers=staff_headers,
    ).json()
    assert page_two["page"] == 2
    assert [item["sku"] for item in page_two["items"]] == ["LS-4"]

    for params in (
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
    ):
        bad = client.get(
            f"{DASHBOARD_URL}/low-stock", params=params, headers=staff_headers
        )
        assert bad.status_code == 422, params


# --- Recent activity ---


def test_recent_activity_ordering_limit_and_safe_user_fields(
    client: TestClient,
    admin_headers: dict,
    staff_headers: dict,
    admin_user: User,
    db_session: Session,
) -> None:
    product = make_product(
        client, admin_headers, "ACT-1", name="Activity Item"
    )
    do_stock_in(
        client, admin_headers, product["id"], 10, reference_number="REF-1"
    )
    do_stock_out(
        client, admin_headers, product["id"], 2, reference_number="REF-2"
    )
    do_stock_in(
        client, admin_headers, product["id"], 3, reference_number="REF-3"
    )
    do_stock_out(
        client, admin_headers, product["id"], 1, reference_number="REF-4"
    )

    base = datetime(2026, 4, 1, 10, 0, tzinfo=timezone.utc)
    set_movement_timestamps(
        db_session,
        product["id"],
        [base, base + timedelta(hours=1), base + timedelta(hours=2), base + timedelta(hours=2)],
    )

    response = client.get(
        f"{DASHBOARD_URL}/recent-activity",
        params={"limit": 2},
        headers=staff_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["limit"] == 2
    assert len(body["items"]) == 2
    assert [item["reference_number"] for item in body["items"]] == [
        "REF-4",
        "REF-3",
    ]
    assert body["items"][0]["movement_type"] == "STOCK_OUT"
    assert body["items"][0]["quantity"] == 1
    assert body["items"][1]["movement_type"] == "STOCK_IN"
    assert body["items"][1]["quantity"] == 3

    first = body["items"][0]
    assert set(first) == {
        "id",
        "product_name",
        "sku",
        "movement_type",
        "quantity",
        "reference_number",
        "created_by_user",
        "created_at",
    }
    assert first["product_name"] == "Activity Item"
    assert first["sku"] == "ACT-1"
    assert first["created_by_user"] == {
        "id": admin_user.id,
        "full_name": "Test Admin",
    }
    assert "email" not in first["created_by_user"]
    assert "hashed_password" not in first["created_by_user"]

    default_limit = client.get(
        f"{DASHBOARD_URL}/recent-activity", headers=staff_headers
    )
    assert default_limit.status_code == 200
    assert default_limit.json()["limit"] == 10
    assert len(default_limit.json()["items"]) == 4

    for limit in (0, -1, 101):
        bad = client.get(
            f"{DASHBOARD_URL}/recent-activity",
            params={"limit": limit},
            headers=staff_headers,
        )
        assert bad.status_code == 422, limit

    max_limit = client.get(
        f"{DASHBOARD_URL}/recent-activity",
        params={"limit": 100},
        headers=staff_headers,
    )
    assert max_limit.status_code == 200
