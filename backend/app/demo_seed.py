"""Idempotent, atomic demo seed command for stockwise_demo_db.

Usage (from backend/):
    python -m app.demo_seed

Prompts securely for demo account passwords via getpass (never hardcoded,
logged, or printed), validates DEMO_DATABASE_URL via load_demo_database_url(),
verifies the live PostgreSQL connection identity with
assert_connected_to_demo_database(), and seeds fictional inventory data inside
one atomic transaction.
"""

from __future__ import annotations

import getpass
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Callable

from pydantic import ValidationError
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.demo_database import (
    UnsafeDemoDatabaseError,
    assert_connected_to_demo_database,
    load_demo_database_url,
)
from app.core.security import hash_password
from app.models.category import Category
from app.models.product import Product
from app.models.stock_movement import MovementType, StockMovement
from app.models.supplier import Supplier
from app.models.user import User, UserRole
from app.schemas.category import CategoryCreate
from app.schemas.product import ProductCreate
from app.schemas.stock import StockInRequest, StockOutRequest
from app.schemas.supplier import SupplierCreate
from app.schemas.user import UserCreate
from app.services import stock_service

DEMO_USERS: tuple[dict[str, str], ...] = (
    {
        "full_name": "Asha Patel",
        "email": "admin.demo@example.com",
        "role": UserRole.ADMIN.value,
    },
    {
        "full_name": "Rohan Verma",
        "email": "rohan.staff@example.com",
        "role": UserRole.STAFF.value,
    },
    {
        "full_name": "Meera Nair",
        "email": "meera.staff@example.com",
        "role": UserRole.STAFF.value,
    },
)

DEMO_CATEGORIES: tuple[dict[str, str], ...] = (
    {
        "name": "Office Supplies",
        "description": "Paper, pens, binders, and everyday desk consumables.",
    },
    {
        "name": "Electronics",
        "description": "Keyboards, monitors, cables, and office peripherals.",
    },
    {
        "name": "Packaging",
        "description": "Shipping boxes, tape, labels, and protective wrap.",
    },
    {
        "name": "Cleaning",
        "description": "Sanitizers, surface sprays, wipes, and janitorial supplies.",
    },
    {
        "name": "Safety Equipment",
        "description": "Gloves, goggles, first-aid kits, and high-visibility gear.",
    },
    {
        "name": "Storage",
        "description": "Bins, shelving units, crates, and archive boxes.",
    },
)

DEMO_SUPPLIERS: tuple[dict[str, str], ...] = (
    {
        "name": "Northstar Office Co.",
        "contact_person": "Kavita Rao",
        "email": "orders.northstar@example.com",
        "phone": "+91 80 4100 1101",
        "address": "14 Residency Road, Bengaluru 560025",
    },
    {
        "name": "Bluewave Peripherals",
        "contact_person": "Arjun Mehta",
        "email": "sales.bluewave@example.com",
        "phone": "+91 22 4900 2202",
        "address": "82 MIDC Central Avenue, Mumbai 400093",
    },
    {
        "name": "KraftBox Packaging Ltd.",
        "contact_person": "Neha Kulkarni",
        "email": "dispatch.kraftbox@example.com",
        "phone": "+91 20 6700 3303",
        "address": "Plot 9, Chakan Industrial Area, Pune 410501",
    },
    {
        "name": "ClearShield Hygiene",
        "contact_person": "Vikram Iyer",
        "email": "supply.clearshield@example.com",
        "phone": "+91 44 2800 4404",
        "address": "27 Guindy Estate, Chennai 600032",
    },
    {
        "name": "SafeGrid Industrial",
        "contact_person": "Priya Deshmukh",
        "email": "support.safegrid@example.com",
        "phone": "+91 40 3900 5505",
        "address": "51 Balanagar Technopark, Hyderabad 500037",
    },
)

# 24 products across all 6 categories and 5 suppliers.
DEMO_PRODUCTS: tuple[dict[str, object], ...] = (
    # Office Supplies (4)
    {
        "name": "A4 Copier Paper (500 Sheets)",
        "sku": "OFF-101",
        "category": "Office Supplies",
        "supplier": "Northstar Office Co.",
        "unit_price": Decimal("320.00"),
        "reorder_level": 15,
        "description": "80 GSM bright white multipurpose copy paper.",
    },
    {
        "name": "Gel Ink Pens (Box of 20)",
        "sku": "OFF-102",
        "category": "Office Supplies",
        "supplier": "Northstar Office Co.",
        "unit_price": Decimal("240.00"),
        "reorder_level": 10,
        "description": "0.5mm blue archival gel pens.",
    },
    {
        "name": "Ring Binder Folders (Pack of 6)",
        "sku": "OFF-103",
        "category": "Office Supplies",
        "supplier": "Northstar Office Co.",
        "unit_price": Decimal("540.00"),
        "reorder_level": 8,
        "description": "2-inch spine polypropylene A4 ring binders.",
    },
    {
        "name": "Sticky Notes Cube (12 Pads)",
        "sku": "OFF-104",
        "category": "Office Supplies",
        "supplier": "Northstar Office Co.",
        "unit_price": Decimal("185.00"),
        "reorder_level": 12,
        "description": "76x76mm assorted pastel adhesive notes.",
    },
    # Electronics (4)
    {
        "name": "Wireless Optical Mouse",
        "sku": "ELC-201",
        "category": "Electronics",
        "supplier": "Bluewave Peripherals",
        "unit_price": Decimal("799.00"),
        "reorder_level": 10,
        "description": "2.4 GHz ergonomic wireless mouse with USB receiver.",
    },
    {
        "name": "Mechanical Office Keyboard",
        "sku": "ELC-202",
        "category": "Electronics",
        "supplier": "Bluewave Peripherals",
        "unit_price": Decimal("2450.00"),
        "reorder_level": 6,
        "description": "Full-size tactile keyboard with quiet switches.",
    },
    {
        "name": "USB-C Multiport Hub",
        "sku": "ELC-203",
        "category": "Electronics",
        "supplier": "Bluewave Peripherals",
        "unit_price": Decimal("1890.00"),
        "reorder_level": 8,
        "description": "HDMI, Gigabit Ethernet, and 3x USB 3.0 hub.",
    },
    {
        "name": "24-Inch IPS Monitor",
        "sku": "ELC-204",
        "category": "Electronics",
        "supplier": "Bluewave Peripherals",
        "unit_price": Decimal("11499.00"),
        "reorder_level": 4,
        "description": "1080p anti-glare display with height-adjustable stand.",
    },
    # Packaging (4)
    {
        "name": "Corrugated Mailer Boxes (25 Pack)",
        "sku": "PKG-301",
        "category": "Packaging",
        "supplier": "KraftBox Packaging Ltd.",
        "unit_price": Decimal("875.00"),
        "reorder_level": 12,
        "description": "3-ply recyclable medium shipping cartons.",
    },
    {
        "name": "Heavy-Duty Packing Tape (6 Rolls)",
        "sku": "PKG-302",
        "category": "Packaging",
        "supplier": "KraftBox Packaging Ltd.",
        "unit_price": Decimal("410.00"),
        "reorder_level": 14,
        "description": "48mm x 65m clear acrylic carton sealing tape.",
    },
    {
        "name": "Bubble Wrap Roll (50m)",
        "sku": "PKG-303",
        "category": "Packaging",
        "supplier": "KraftBox Packaging Ltd.",
        "unit_price": Decimal("680.00"),
        "reorder_level": 6,
        "description": "10mm air-cushion protective wrapping roll.",
    },
    {
        "name": "Thermal Shipping Labels (1000 Roll)",
        "sku": "PKG-304",
        "category": "Packaging",
        "supplier": "KraftBox Packaging Ltd.",
        "unit_price": Decimal("520.00"),
        "reorder_level": 10,
        "description": "4x6 inch direct thermal perforated labels.",
    },
    # Cleaning (4)
    {
        "name": "Surface Disinfectant Spray (5L)",
        "sku": "CLN-401",
        "category": "Cleaning",
        "supplier": "ClearShield Hygiene",
        "unit_price": Decimal("620.00"),
        "reorder_level": 8,
        "description": "Hospital-grade quaternary ammonium surface cleaner.",
    },
    {
        "name": "Microfiber Cleaning Cloths (20 Pack)",
        "sku": "CLN-402",
        "category": "Cleaning",
        "supplier": "ClearShield Hygiene",
        "unit_price": Decimal("490.00"),
        "reorder_level": 10,
        "description": "Lint-free reusable 40x40cm cloths.",
    },
    {
        "name": "Foaming Hand Sanitizer Refill (1L)",
        "sku": "CLN-403",
        "category": "Cleaning",
        "supplier": "ClearShield Hygiene",
        "unit_price": Decimal("350.00"),
        "reorder_level": 12,
        "description": "Alcohol-based dispenser refill cartridge.",
    },
    {
        "name": "Floor Degreaser Concentrate (5L)",
        "sku": "CLN-404",
        "category": "Cleaning",
        "supplier": "ClearShield Hygiene",
        "unit_price": Decimal("740.00"),
        "reorder_level": 5,
        "description": "Low-foam warehouse floor cleaning concentrate.",
    },
    # Safety Equipment (4)
    {
        "name": "Nitrile Grip Work Gloves (12 Pairs)",
        "sku": "SAF-501",
        "category": "Safety Equipment",
        "supplier": "SafeGrid Industrial",
        "unit_price": Decimal("960.00"),
        "reorder_level": 10,
        "description": "Cut-resistant palms for warehouse handling.",
    },
    {
        "name": "Anti-Fog Safety Goggles",
        "sku": "SAF-502",
        "category": "Safety Equipment",
        "supplier": "SafeGrid Industrial",
        "unit_price": Decimal("280.00"),
        "reorder_level": 12,
        "description": "EN166-rated clear polycarbonate eye protection.",
    },
    {
        "name": "High-Visibility Safety Vest",
        "sku": "SAF-503",
        "category": "Safety Equipment",
        "supplier": "SafeGrid Industrial",
        "unit_price": Decimal("340.00"),
        "reorder_level": 8,
        "description": "Reflective mesh vest with front zipper.",
    },
    {
        "name": "Industrial First-Aid Kit (50-Person)",
        "sku": "SAF-504",
        "category": "Safety Equipment",
        "supplier": "SafeGrid Industrial",
        "unit_price": Decimal("1650.00"),
        "reorder_level": 4,
        "description": "Wall-mountable stocked trauma and burn kit.",
    },
    # Storage (4)
    {
        "name": "Stackable Parts Bin (Set of 8)",
        "sku": "STR-601",
        "category": "Storage",
        "supplier": "Northstar Office Co.",
        "unit_price": Decimal("1120.00"),
        "reorder_level": 6,
        "description": "Heavy-duty polypropylene picking bins with label slots.",
    },
    {
        "name": "5-Tier Steel Shelving Unit",
        "sku": "STR-602",
        "category": "Storage",
        "supplier": "SafeGrid Industrial",
        "unit_price": Decimal("4850.00"),
        "reorder_level": 3,
        "description": "Powder-coated boltless rack, 175kg per shelf.",
    },
    {
        "name": "Heavy-Duty Archive Crates (4 Pack)",
        "sku": "STR-603",
        "category": "Storage",
        "supplier": "KraftBox Packaging Ltd.",
        "unit_price": Decimal("1380.00"),
        "reorder_level": 7,
        "description": "60L lidded plastic storage totes.",
    },
    {
        "name": "ESD Component Organizer Case",
        "sku": "STR-604",
        "category": "Storage",
        "supplier": "Bluewave Peripherals",
        "unit_price": Decimal("920.00"),
        "reorder_level": 5,
        "description": "24-compartment anti-static parts case.",
    },
)

# 50 chronological movements distributed across the last 90 days (days_ago 88 -> 0).
# Tuples: (sku, movement_type, quantity, days_ago, actor_email, ref, note)
DEMO_MOVEMENTS: tuple[
    tuple[str, MovementType, int, int, str, str, str], ...
] = (
    # Normal stock items + history across 90 days
    ("OFF-101", MovementType.STOCK_IN, 40, 88, "admin.demo@example.com", "DEMO-REF-001", "Quarterly paper restock"),
    ("OFF-101", MovementType.STOCK_OUT, 12, 65, "admin.demo@example.com", "DEMO-REF-002", "Admin wing allocation"),
    ("OFF-101", MovementType.STOCK_IN, 20, 32, "admin.demo@example.com", "DEMO-REF-003", "Mid-quarter replenishment"),
    ("OFF-101", MovementType.STOCK_OUT, 18, 10, "admin.demo@example.com", "DEMO-REF-004", "Operations print batch"),
    ("OFF-102", MovementType.STOCK_IN, 30, 84, "admin.demo@example.com", "DEMO-REF-005", "Initial pen carton"),
    ("OFF-102", MovementType.STOCK_OUT, 12, 44, "admin.demo@example.com", "DEMO-REF-006", "Branch office dispatch"),
    ("OFF-103", MovementType.STOCK_IN, 18, 80, "admin.demo@example.com", "DEMO-REF-007", "Binder stock arrival"),
    ("OFF-103", MovementType.STOCK_OUT, 12, 22, "admin.demo@example.com", "DEMO-REF-008", "Audit archive setup (low stock)"),
    ("OFF-104", MovementType.STOCK_IN, 25, 76, "admin.demo@example.com", "DEMO-REF-009", "Stationery batch"),
    ("OFF-104", MovementType.STOCK_OUT, 25, 15, "admin.demo@example.com", "DEMO-REF-010", "Workshop kit issue (out of stock)"),
    ("ELC-201", MovementType.STOCK_IN, 35, 74, "admin.demo@example.com", "DEMO-REF-011", "Peripheral shipment"),
    ("ELC-201", MovementType.STOCK_OUT, 15, 50, "admin.demo@example.com", "DEMO-REF-012", "Onboarding batch 1"),
    ("ELC-201", MovementType.STOCK_IN, 10, 20, "admin.demo@example.com", "DEMO-REF-013", "Buffer restock"),
    ("ELC-201", MovementType.STOCK_OUT, 8, 5, "admin.demo@example.com", "DEMO-REF-014", "Onboarding batch 2"),
    ("ELC-202", MovementType.STOCK_IN, 15, 71, "admin.demo@example.com", "DEMO-REF-015", "Keyboard lot"),
    ("ELC-202", MovementType.STOCK_OUT, 11, 18, "admin.demo@example.com", "DEMO-REF-016", "Engineering desk refresh (low stock)"),
    ("ELC-203", MovementType.STOCK_IN, 20, 68, "admin.demo@example.com", "DEMO-REF-017", "Docking hub delivery"),
    ("ELC-203", MovementType.STOCK_OUT, 12, 12, "admin.demo@example.com", "DEMO-REF-018", "Laptop bundle issue (at reorder)"),
    ("ELC-204", MovementType.STOCK_IN, 12, 64, "admin.demo@example.com", "DEMO-REF-019", "Display shipment"),
    ("ELC-204", MovementType.STOCK_OUT, 4, 28, "admin.demo@example.com", "DEMO-REF-020", "QA lab setup"),
    ("PKG-301", MovementType.STOCK_IN, 50, 61, "admin.demo@example.com", "DEMO-REF-021", "Carton pallet"),
    ("PKG-301", MovementType.STOCK_OUT, 22, 35, "admin.demo@example.com", "DEMO-REF-022", "Fulfillment run"),
    ("PKG-301", MovementType.STOCK_OUT, 10, 7, "admin.demo@example.com", "DEMO-REF-023", "Dispatch line B"),
    ("PKG-302", MovementType.STOCK_IN, 30, 58, "admin.demo@example.com", "DEMO-REF-024", "Tape case delivery"),
    ("PKG-302", MovementType.STOCK_OUT, 24, 14, "admin.demo@example.com", "DEMO-REF-025", "Peak week packing (low stock)"),
    ("PKG-303", MovementType.STOCK_IN, 16, 55, "admin.demo@example.com", "DEMO-REF-026", "Protective wrap arrival"),
    ("PKG-303", MovementType.STOCK_OUT, 7, 21, "admin.demo@example.com", "DEMO-REF-027", "Fragile order run"),
    ("PKG-304", MovementType.STOCK_IN, 20, 52, "admin.demo@example.com", "DEMO-REF-028", "Thermal label rolls"),
    ("PKG-304", MovementType.STOCK_OUT, 20, 9, "admin.demo@example.com", "DEMO-REF-029", "Carrier label changeover (out of stock)"),
    ("CLN-401", MovementType.STOCK_IN, 24, 49, "admin.demo@example.com", "DEMO-REF-030", "Hygiene bulk order"),
    ("CLN-401", MovementType.STOCK_OUT, 10, 19, "admin.demo@example.com", "DEMO-REF-031", "Monthly floor sanitize"),
    ("CLN-402", MovementType.STOCK_IN, 28, 46, "admin.demo@example.com", "DEMO-REF-032", "Microfiber restock"),
    ("CLN-402", MovementType.STOCK_OUT, 12, 16, "admin.demo@example.com", "DEMO-REF-033", "Maintenance crew issue"),
    ("CLN-403", MovementType.STOCK_IN, 30, 42, "admin.demo@example.com", "DEMO-REF-034", "Sanitizer refills"),
    ("CLN-403", MovementType.STOCK_OUT, 23, 8, "admin.demo@example.com", "DEMO-REF-035", "Building refill cycle (low stock)"),
    ("CLN-404", MovementType.STOCK_IN, 14, 39, "admin.demo@example.com", "DEMO-REF-036", "Warehouse degreaser"),
    ("CLN-404", MovementType.STOCK_OUT, 5, 11, "admin.demo@example.com", "DEMO-REF-037", "Loading bay wash"),
    ("SAF-501", MovementType.STOCK_IN, 36, 36, "admin.demo@example.com", "DEMO-REF-038", "PPE glove shipment"),
    ("SAF-501", MovementType.STOCK_OUT, 14, 13, "admin.demo@example.com", "DEMO-REF-039", "Shift PPE issue"),
    ("SAF-502", MovementType.STOCK_IN, 22, 33, "admin.demo@example.com", "DEMO-REF-040", "Safety eyewear batch"),
    ("SAF-502", MovementType.STOCK_OUT, 22, 6, "admin.demo@example.com", "DEMO-REF-041", "Plant audit kit issue (out of stock)"),
    ("SAF-503", MovementType.STOCK_IN, 20, 30, "admin.demo@example.com", "DEMO-REF-042", "Hi-vis vest batch"),
    ("SAF-503", MovementType.STOCK_OUT, 7, 4, "admin.demo@example.com", "DEMO-REF-043", "Dock contractor issue"),
    ("SAF-504", MovementType.STOCK_IN, 10, 27, "admin.demo@example.com", "DEMO-REF-044", "First-aid kit restock"),
    ("SAF-504", MovementType.STOCK_OUT, 3, 3, "admin.demo@example.com", "DEMO-REF-045", "Bay 2 & 3 stations"),
    ("STR-601", MovementType.STOCK_IN, 20, 24, "admin.demo@example.com", "DEMO-REF-046", "Picking bin sets"),
    ("STR-602", MovementType.STOCK_IN, 8, 20, "admin.demo@example.com", "DEMO-REF-047", "Shelving rack delivery"),
    ("STR-602", MovementType.STOCK_OUT, 6, 2, "admin.demo@example.com", "DEMO-REF-048", "Aisle C expansion (low stock)"),
    ("STR-603", MovementType.STOCK_IN, 18, 17, "admin.demo@example.com", "DEMO-REF-049", "Archive crate batch"),
    ("STR-604", MovementType.STOCK_IN, 14, 1, "admin.demo@example.com", "DEMO-REF-050", "ESD organizer restock"),
)


@dataclass(frozen=True)
class SeedSummary:
    """Counts of created vs existing records and total database counts."""

    users_created: int
    categories_created: int
    suppliers_created: int
    products_created: int
    movements_created: int
    total_users: int
    total_categories: int
    total_suppliers: int
    total_products: int
    total_movements: int


def _validate_password(password: str) -> str:
    """Validate password strength against the UserCreate schema."""
    try:
        validated = UserCreate(
            full_name="Demo Check",
            email="check@example.com",
            password=password,
        )
    except ValidationError as exc:
        messages = [err.get("msg", "Invalid password.") for err in exc.errors()]
        raise ValueError("; ".join(messages)) from None
    return validated.password


def prompt_demo_passwords(
    prompt_fn: Callable[[str], str] = getpass.getpass,
) -> tuple[str, str]:
    """Prompt securely for ADMIN and STAFF demo passwords without echoing."""
    admin_password = prompt_fn("Demo ADMIN password (admin.demo@example.com): ")
    admin_confirm = prompt_fn("Confirm Demo ADMIN password: ")
    if admin_password != admin_confirm:
        raise ValueError("Demo ADMIN passwords do not match.")
    _validate_password(admin_password)

    staff_password = prompt_fn("Demo STAFF password (shared by both staff demo users): ")
    staff_confirm = prompt_fn("Confirm Demo STAFF password: ")
    if staff_password != staff_confirm:
        raise ValueError("Demo STAFF passwords do not match.")
    _validate_password(staff_password)

    return admin_password, staff_password


def _get_or_create_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    role: UserRole,
    password: str,
) -> tuple[User, bool]:
    validated = UserCreate(full_name=full_name, email=email, password=password)
    normalized_email = str(validated.email).strip().lower()
    existing = db.scalar(
        select(User).where(func.lower(User.email) == normalized_email)
    )
    if existing is not None:
        return existing, False

    user = User(
        full_name=validated.full_name,
        email=normalized_email,
        hashed_password=hash_password(validated.password),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user, True


def _get_or_create_category(
    db: Session, *, name: str, description: str
) -> tuple[Category, bool]:
    validated = CategoryCreate(name=name, description=description)
    existing = db.scalar(
        select(Category).where(
            func.lower(func.btrim(Category.name)) == validated.name.lower()
        )
    )
    if existing is not None:
        return existing, False

    category = Category(name=validated.name, description=validated.description)
    db.add(category)
    db.flush()
    return category, True


def _get_or_create_supplier(
    db: Session, payload: dict[str, str]
) -> tuple[Supplier, bool]:
    validated = SupplierCreate(**payload)
    existing = db.scalar(
        select(Supplier).where(
            func.lower(func.btrim(Supplier.name)) == validated.name.lower()
        )
    )
    if existing is not None:
        return existing, False

    supplier = Supplier(
        name=validated.name,
        contact_person=validated.contact_person,
        email=str(validated.email) if validated.email else None,
        phone=validated.phone,
        address=validated.address,
    )
    db.add(supplier)
    db.flush()
    return supplier, True


def _get_or_create_product(
    db: Session,
    payload: dict[str, object],
    *,
    category_id: int,
    supplier_id: int,
) -> tuple[Product, bool]:
    validated = ProductCreate(
        name=str(payload["name"]),
        sku=str(payload["sku"]),
        description=str(payload["description"]),
        category_id=category_id,
        supplier_id=supplier_id,
        unit_price=payload["unit_price"],  # type: ignore[arg-type]
        reorder_level=int(payload["reorder_level"]),  # type: ignore[arg-type]
    )
    existing = db.scalar(
        select(Product).where(
            func.lower(func.btrim(Product.sku)) == validated.sku.lower()
        )
    )
    if existing is not None:
        return existing, False

    product = Product(
        name=validated.name,
        sku=validated.sku,
        description=validated.description,
        category_id=validated.category_id,
        supplier_id=validated.supplier_id,
        unit_price=validated.unit_price,
        reorder_level=validated.reorder_level,
        quantity_on_hand=0,
    )
    db.add(product)
    db.flush()
    return product, True


def seed_demo_data(
    db: Session,
    *,
    admin_password: str,
    staff_password: str,
    now: datetime | None = None,
) -> SeedSummary:
    """Populate demo users, categories, suppliers, products, and movements."""
    anchor_now = now or datetime.now(timezone.utc)

    users_created = 0
    users_by_email: dict[str, User] = {}
    for entry in DEMO_USERS:
        role = UserRole(entry["role"])
        password = admin_password if role is UserRole.ADMIN else staff_password
        user, created = _get_or_create_user(
            db,
            full_name=entry["full_name"],
            email=entry["email"],
            role=role,
            password=password,
        )
        users_by_email[user.email] = user
        if created:
            users_created += 1

    categories_created = 0
    categories_by_name: dict[str, Category] = {}
    for entry in DEMO_CATEGORIES:
        category, created = _get_or_create_category(
            db, name=entry["name"], description=entry["description"]
        )
        categories_by_name[category.name] = category
        if created:
            categories_created += 1

    suppliers_created = 0
    suppliers_by_name: dict[str, Supplier] = {}
    for entry in DEMO_SUPPLIERS:
        supplier, created = _get_or_create_supplier(db, entry)
        suppliers_by_name[supplier.name] = supplier
        if created:
            suppliers_created += 1

    products_created = 0
    products_by_sku: dict[str, Product] = {}
    for entry in DEMO_PRODUCTS:
        category = categories_by_name[str(entry["category"])]
        supplier = suppliers_by_name[str(entry["supplier"])]
        product, created = _get_or_create_product(
            db, entry, category_id=category.id, supplier_id=supplier.id
        )
        products_by_sku[product.sku] = product
        if created:
            products_created += 1

    movements_created = 0
    for sku, movement_type, quantity, days_ago, actor_email, ref, note in DEMO_MOVEMENTS:
        existing_movement = db.scalar(
            select(StockMovement.id).where(StockMovement.reference_number == ref)
        )
        if existing_movement is not None:
            continue

        product = products_by_sku[sku]
        actor = users_by_email[actor_email]
        if movement_type is MovementType.STOCK_IN:
            movement = stock_service.stock_in(
                db,
                StockInRequest(
                    product_id=product.id,
                    quantity=quantity,
                    reference_number=ref,
                    notes=note,
                ),
                user_id=actor.id,
            )
        else:
            movement = stock_service.stock_out(
                db,
                StockOutRequest(
                    product_id=product.id,
                    quantity=quantity,
                    reference_number=ref,
                    notes=note,
                ),
                user_id=actor.id,
            )
        movement.created_at = anchor_now - timedelta(days=days_ago)
        db.flush()
        movements_created += 1

    return SeedSummary(
        users_created=users_created,
        categories_created=categories_created,
        suppliers_created=suppliers_created,
        products_created=products_created,
        movements_created=movements_created,
        total_users=int(db.scalar(select(func.count()).select_from(User)) or 0),
        total_categories=int(db.scalar(select(func.count()).select_from(Category)) or 0),
        total_suppliers=int(db.scalar(select(func.count()).select_from(Supplier)) or 0),
        total_products=int(db.scalar(select(func.count()).select_from(Product)) or 0),
        total_movements=int(db.scalar(select(func.count()).select_from(StockMovement)) or 0),
    )


def run_demo_seed(
    *,
    prompt_fn: Callable[[str], str] = getpass.getpass,
) -> SeedSummary:
    """Validate demo DB, prompt for passwords, and seed in one atomic transaction."""
    demo_url = load_demo_database_url()
    admin_password, staff_password = prompt_demo_passwords(prompt_fn=prompt_fn)

    engine = create_engine(
        demo_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        with engine.connect() as connection:
            # Begin the single outer transaction before running identity SELECTs;
            # in SQLAlchemy 2.x, executing SELECT first triggers autobegin and
            # makes a subsequent connection.begin() raise InvalidRequestError.
            outer_tx = (
                connection.get_transaction()
                if connection.in_transaction()
                else connection.begin()
            )
            try:
                assert_connected_to_demo_database(connection)
                session = Session(
                    bind=connection,
                    join_transaction_mode="create_savepoint",
                    autoflush=False,
                    expire_on_commit=False,
                )
                try:
                    summary = seed_demo_data(
                        session,
                        admin_password=admin_password,
                        staff_password=staff_password,
                    )
                    session.flush()
                finally:
                    session.close()
                if outer_tx is not None:
                    outer_tx.commit()
                return summary
            except Exception:
                if outer_tx is not None:
                    outer_tx.rollback()
                raise
    finally:
        engine.dispose()


def main() -> int:
    try:
        summary = run_demo_seed()
    except (UnsafeDemoDatabaseError, ValueError, EOFError, KeyboardInterrupt) as exc:
        message = (
            "Cancelled."
            if isinstance(exc, (EOFError, KeyboardInterrupt))
            else str(exc)
        )
        print(f"Error: {message}", file=sys.stderr)
        return 1

    print(
        "Demo seed complete: "
        f"created(users={summary.users_created}, categories={summary.categories_created}, "
        f"suppliers={summary.suppliers_created}, products={summary.products_created}, "
        f"movements={summary.movements_created}) | "
        f"totals(users={summary.total_users}, categories={summary.total_categories}, "
        f"suppliers={summary.total_suppliers}, products={summary.total_products}, "
        f"movements={summary.total_movements})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
