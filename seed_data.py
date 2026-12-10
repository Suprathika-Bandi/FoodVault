"""
FoodVault Sample Data Seeder
Populates realistic demonstration products, batches, storage condition logs,
and disposal records calculated relative to current date (date.today()).

Guarantees coverage across:
- More than 7 days remaining (>7d)
- 4-7 days remaining (4-7d)
- 2-3 days remaining (USE SOON)
- 0-1 days remaining (CRITICAL, including today)
- Expired dates (<0d)
"""

from datetime import date, timedelta
import sqlite3
from database import get_db_connection, init_db, add_product, add_batch, add_storage_log, add_disposal_record


def seed_database(force: bool = False):
    """
    Seeds database with at least 15 realistic food batches across diverse categories
    if database is empty or force=True.
    """
    init_db()
    conn = get_db_connection()
    product_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    batch_count = conn.execute("SELECT COUNT(*) FROM batches").fetchone()[0]
    conn.close()

    if not force and (product_count > 0 or batch_count > 0):
        print("Database already contains records. Skipping seed (use force=True to re-seed).")
        return False

    today = date.today()

    # Clear existing data if force
    if force:
        conn = get_db_connection()
        conn.execute("DELETE FROM disposal_records")
        conn.execute("DELETE FROM storage_logs")
        conn.execute("DELETE FROM batches")
        conn.execute("DELETE FROM products")
        conn.commit()
        conn.close()

    print(f"Seeding FoodPulse database with reference date: {today}")

    # 1. Register Products
    products_data = [
        # (Name, Category, Storage Type, Description)
        ("Organic Whole Milk 1L", "Dairy", "Refrigerated", "Farm fresh whole pasteurized cow milk in cartons."),
        ("Aged Cheddar Cheese 250g", "Dairy", "Refrigerated", "Sharp aged mature block cheddar cheese."),
        ("Greek Probiotic Yogurt 500g", "Dairy", "Refrigerated", "Creamy unsweetened strained natural yogurt."),
        ("Crisp Fuji Apples 1kg", "Fruits", "Room Temperature", "Sweet and crunchy local orchard harvest apples."),
        ("Cavendish Bananas (Bunch)", "Fruits", "Room Temperature", "Ripe yellow tropical bananas, ethylene sensitive."),
        ("Vine-Ripened Roma Tomatoes", "Vegetables", "Room Temperature", "Fresh plump red culinary cooking tomatoes."),
        ("Fresh Sourdough Loaf 400g", "Bakery", "Room Temperature", "Artisanal crusty sourdough baked daily."),
        ("Whole Wheat Sandwich Bread", "Bakery", "Dry Storage", "Sliced fiber-rich sandwich bread."),
        ("Fresh Atlantic Salmon Fillet", "Meat and Seafood", "Refrigerated", "Premium skin-on raw fresh salmon portions."),
        ("Free-Range Chicken Breast 500g", "Meat and Seafood", "Refrigerated", "Tender skinless fresh poultry breasts."),
        ("Fresh Pressed Orange Juice 750ml", "Beverages", "Refrigerated", "100% pure squeezed citrus juice, no preservatives."),
        ("Cold Brew Iced Coffee 330ml", "Beverages", "Refrigerated", "Slow-steeped organic arabica ready-to-drink."),
        ("Frozen Garden Sweet Peas 500g", "Packaged Foods", "Frozen", "Quick-frozen tender green sweet peas."),
        ("Artisan Egg Pasta 500g", "Packaged Foods", "Dry Storage", "Traditional durum wheat semolina dry tagliatelle."),
        ("Organic Granola Crunch 350g", "Packaged Foods", "Dry Storage", "Toasted oat clusters with seeds and dried berries.")
    ]

    product_id_map = {}
    for name, cat, stype, desc in products_data:
        pid = add_product(name, cat, stype, desc)
        product_id_map[name] = pid

    # 2. Register Batches with relative dates
    # We will create 18 realistic batches spanning all statuses
    batches_data = [
        # 1. Milk Batches for FEFO demonstration (3 batches of the same product with staggered expiries!)
        {
            "product": "Organic Whole Milk 1L",
            "batch_number": "MLK-2611-A",
            "qty": 35,
            "mfg_offset": -8,
            "pkg_offset": -6,
            "exp_offset": 1,   # 1 day left -> CRITICAL
            "condition": "Normal",
            "notes": "Fast-moving retail cooler shelf A2."
        },
        {
            "product": "Organic Whole Milk 1L",
            "batch_number": "MLK-2611-B",
            "qty": 50,
            "mfg_offset": -5,
            "pkg_offset": -4,
            "exp_offset": 3,   # 3 days left -> USE SOON
            "condition": "Normal",
            "notes": "Secondary stock in walk-in cold room."
        },
        {
            "product": "Organic Whole Milk 1L",
            "batch_number": "MLK-2611-C",
            "qty": 65,
            "mfg_offset": -2,
            "pkg_offset": -1,
            "exp_offset": 7,   # 7 days left -> FRESH
            "condition": "Normal",
            "notes": "Latest supplier intake."
        },

        # 2. Aged Cheddar Cheese
        {
            "product": "Aged Cheddar Cheese 250g",
            "batch_number": "CHD-2609-01",
            "qty": 40,
            "mfg_offset": -45,
            "pkg_offset": -30,
            "exp_offset": 25,  # >7 days -> FRESH
            "condition": "Normal",
            "notes": "Vacuum sealed deli counter section."
        },

        # 3. Greek Probiotic Yogurt
        {
            "product": "Greek Probiotic Yogurt 500g",
            "batch_number": "YGT-2610-04",
            "qty": 22,
            "mfg_offset": -15,
            "pkg_offset": -12,
            "exp_offset": 2,   # 2 days left -> USE SOON
            "condition": "Normal",
            "notes": "Refrigerated dairy aisle bay 3."
        },

        # 4. Fuji Apples
        {
            "product": "Crisp Fuji Apples 1kg",
            "batch_number": "APL-2611-F1",
            "qty": 80,
            "mfg_offset": -6,
            "pkg_offset": -5,
            "exp_offset": 10,  # 10 days left -> FRESH
            "condition": "Normal",
            "notes": "Ambient produce display bin."
        },

        # 5. Bananas
        {
            "product": "Cavendish Bananas (Bunch)",
            "batch_number": "BAN-2611-X4",
            "qty": 45,
            "mfg_offset": -6,
            "pkg_offset": -5,
            "exp_offset": 0,   # Expires TODAY -> CRITICAL (0 days)
            "condition": "Needs Inspection",
            "notes": "High ethylene production, rapid browning observed."
        },

        # 6. Tomatoes
        {
            "product": "Vine-Ripened Roma Tomatoes",
            "batch_number": "TOM-2611-R2",
            "qty": 30,
            "mfg_offset": -8,
            "pkg_offset": -6,
            "exp_offset": 5,   # 5 days left -> FRESH
            "condition": "Normal",
            "notes": "Stored in ventilated vegetable crates."
        },

        # 7. Sourdough Bread (2 batches for FEFO)
        {
            "product": "Fresh Sourdough Loaf 400g",
            "batch_number": "BRD-SD-088",
            "qty": 18,
            "mfg_offset": -3,
            "pkg_offset": -3,
            "exp_offset": -1,  # Expired 1 day ago -> EXPIRED
            "condition": "Normal",
            "notes": "Artisan bakery rack, crust drying."
        },
        {
            "product": "Fresh Sourdough Loaf 400g",
            "batch_number": "BRD-SD-089",
            "qty": 25,
            "mfg_offset": -1,
            "pkg_offset": -1,
            "exp_offset": 1,   # 1 day left -> CRITICAL
            "condition": "Normal",
            "notes": "Fresh batch from morning bake."
        },

        # 8. Whole Wheat Sandwich Bread
        {
            "product": "Whole Wheat Sandwich Bread",
            "batch_number": "BRD-WW-102",
            "qty": 32,
            "mfg_offset": -4,
            "pkg_offset": -4,
            "exp_offset": 3,   # 3 days left -> USE SOON
            "condition": "Normal",
            "notes": "Standard bakery shelf."
        },

        # 9. Atlantic Salmon Fillet
        {
            "product": "Fresh Atlantic Salmon Fillet",
            "batch_number": "SEA-SAL-401",
            "qty": 15,
            "mfg_offset": -4,
            "pkg_offset": -3,
            "exp_offset": 0,   # Expires TODAY -> CRITICAL
            "condition": "Temperature Excursion",
            "notes": "Chiller tray ice partially melted during morning restocking."
        },
        {
            "product": "Fresh Atlantic Salmon Fillet",
            "batch_number": "SEA-SAL-402",
            "qty": 20,
            "mfg_offset": -1,
            "pkg_offset": -1,
            "exp_offset": 2,   # 2 days left -> USE SOON
            "condition": "Normal",
            "notes": "Chilled display case B at 1.5°C."
        },

        # 10. Free-Range Chicken Breast
        {
            "product": "Free-Range Chicken Breast 500g",
            "batch_number": "PLT-CHK-771",
            "qty": 12,
            "mfg_offset": -6,
            "pkg_offset": -5,
            "exp_offset": -2,  # Expired 2 days ago -> EXPIRED
            "condition": "Normal",
            "notes": "Marked for immediate quarantine/disposal."
        },

        # 11. Fresh Pressed Orange Juice
        {
            "product": "Fresh Pressed Orange Juice 750ml",
            "batch_number": "BEV-OJ-912",
            "qty": 28,
            "mfg_offset": -7,
            "pkg_offset": -6,
            "exp_offset": 4,   # 4 days left -> FRESH
            "condition": "Normal",
            "notes": "Cold beverage cooler rack 2."
        },

        # 12. Cold Brew Coffee
        {
            "product": "Cold Brew Iced Coffee 330ml",
            "batch_number": "BEV-CB-305",
            "qty": 40,
            "mfg_offset": -12,
            "pkg_offset": -10,
            "exp_offset": 14,  # >7 days -> FRESH
            "condition": "Normal",
            "notes": "Grab-and-go refrigerated station."
        },

        # 13. Frozen Sweet Peas
        {
            "product": "Frozen Garden Sweet Peas 500g",
            "batch_number": "FRZ-PEA-88",
            "qty": 90,
            "mfg_offset": -60,
            "pkg_offset": -55,
            "exp_offset": 120, # >7 days -> FRESH
            "condition": "Normal",
            "notes": "Deep freezer chest unit #4 (-19°C)."
        },

        # 14. Artisan Egg Pasta
        {
            "product": "Artisan Egg Pasta 500g",
            "batch_number": "DRY-PST-110",
            "qty": 60,
            "mfg_offset": -90,
            "pkg_offset": -85,
            "exp_offset": 180, # >7 days -> FRESH
            "condition": "Normal",
            "notes": "Aisle 4 dry shelf goods."
        },

        # 15. Organic Granola Crunch
        {
            "product": "Organic Granola Crunch 350g",
            "batch_number": "GRN-CRN-55",
            "qty": 35,
            "mfg_offset": -40,
            "pkg_offset": -35,
            "exp_offset": 45,  # >7 days -> FRESH
            "condition": "Normal",
            "notes": "Dry breakfast cereal bay."
        }
    ]

    batch_id_map = {}
    for item in batches_data:
        pid = product_id_map[item["product"]]
        mfg = (today + timedelta(days=item["mfg_offset"])).isoformat() if item["mfg_offset"] else None
        pkg = (today + timedelta(days=item["pkg_offset"])).isoformat()
        exp = (today + timedelta(days=item["exp_offset"])).isoformat()
        
        bid = add_batch(
            product_id=pid,
            batch_number=item["batch_number"],
            quantity=item["qty"],
            packaging_date=pkg,
            expiry_date=exp,
            storage_condition=item["condition"],
            manufacturing_date=mfg,
            storage_notes=item["notes"]
        )
        batch_id_map[item["batch_number"]] = bid

    # 3. Add Storage Logs (including excursions)
    storage_logs_data = [
        ("SEA-SAL-401", 6.8, "Temperature Excursion", (today - timedelta(days=1)).isoformat(), "Walk-in refrigeration door left ajar during freight unloader check; temp reached 6.8°C."),
        ("BAN-2611-X4", 24.5, "Needs Inspection", today.isoformat(), "Room ambient temperature elevated due to HVAC maintenance; accelerated ripening check needed."),
        ("MLK-2611-A", 3.2, "Normal", (today - timedelta(days=2)).isoformat(), "Routine digital thermometer check in dairy display."),
        ("FRZ-PEA-88", -19.4, "Normal", (today - timedelta(days=5)).isoformat(), "Deep freezer sensor verify: steady sub-zero temperature maintained.")
    ]

    for bnum, temp, cond, obs_date, notes in storage_logs_data:
        if bnum in batch_id_map:
            add_storage_log(batch_id_map[bnum], temp, cond, obs_date, notes)

    # 4. Add Sample Disposal Records (historic waste logs)
    if "PLT-CHK-771" in batch_id_map:
        add_disposal_record(
            batch_id=batch_id_map["PLT-CHK-771"],
            quantity_disposed=8,
            disposal_reason="Past Expiry Date - Microbiological safety risk",
            disposal_date=(today - timedelta(days=1)).isoformat()
        )

    if "BRD-SD-088" in batch_id_map:
        add_disposal_record(
            batch_id=batch_id_map["BRD-SD-088"],
            quantity_disposed=5,
            disposal_reason="Stale / Texture hardening beyond retail standard",
            disposal_date=today.isoformat()
        )

    print("Database seeding completed successfully! Inserted 15 products, 18 batches, storage logs and disposal records.")
    return True


if __name__ == "__main__":
    seed_database(force=True)
