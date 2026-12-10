"""
FoodVault Database Layer
SQLite connection management, table schemas, and parameterized queries.
Enhanced with Role-Based User Authentication & User Settings.
"""

import os
import sqlite3
from typing import List, Dict, Any, Optional

DB_DIR = os.path.join(os.path.dirname(__file__), "database")
DB_PATH = os.path.join(DB_DIR, "foodpulse.db")


def get_db_connection() -> sqlite3.Connection:
    """Creates a connection to the SQLite database with row factory and foreign keys enabled."""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Initializes database tables and safe schema migrations if they do not exist."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            storage_type TEXT NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            batch_number TEXT UNIQUE NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity >= 0),
            manufacturing_date DATE,
            packaging_date DATE NOT NULL,
            expiry_date DATE NOT NULL,
            storage_condition TEXT NOT NULL,
            storage_notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS storage_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            observed_temperature REAL,
            condition TEXT NOT NULL,
            observation_date DATE NOT NULL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS disposal_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            quantity_disposed INTEGER NOT NULL CHECK(quantity_disposed > 0),
            disposal_reason TEXT NOT NULL,
            disposal_date DATE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE
        );

        -- User Authentication & Role System
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('ADMIN', 'STORE_MANAGER')),
            avatar_color TEXT DEFAULT '#104638',
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        );

        -- User Preferences & Settings
        CREATE TABLE IF NOT EXISTS user_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            theme TEXT DEFAULT 'light',
            date_format TEXT DEFAULT 'YYYY-MM-DD',
            alert_days_threshold INTEGER DEFAULT 7,
            email_notifications INTEGER DEFAULT 1,
            in_app_alerts INTEGER DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_batches_product_id ON batches(product_id);
        CREATE INDEX IF NOT EXISTS idx_batches_expiry_date ON batches(expiry_date);
        CREATE INDEX IF NOT EXISTS idx_batches_batch_number ON batches(batch_number);
        CREATE INDEX IF NOT EXISTS idx_storage_logs_batch_id ON storage_logs(batch_id);
        CREATE INDEX IF NOT EXISTS idx_disposal_records_batch_id ON disposal_records(batch_id);
        CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
        CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
    """)

    conn.commit()
    conn.close()


# ==========================================
# PRODUCT QUERIES
# ==========================================

def get_all_products() -> List[Dict[str, Any]]:
    """Fetches all products ordered by name."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT p.*, COUNT(b.id) as batch_count, COALESCE(SUM(b.quantity), 0) as total_stock
        FROM products p
        LEFT JOIN batches b ON p.id = b.product_id
        GROUP BY p.id
        ORDER BY p.product_name ASC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_product_by_id(product_id: int) -> Optional[Dict[str, Any]]:
    """Fetches a single product by ID."""
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_product(product_name: str, category: str, storage_type: str, description: str = "") -> int:
    """Inserts a new product and returns its new ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO products (product_name, category, storage_type, description)
        VALUES (?, ?, ?, ?)
    """, (product_name.strip(), category.strip(), storage_type.strip(), description.strip()))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id


# ==========================================
# BATCH QUERIES
# ==========================================

def get_all_batches(search: str = "", category: str = "", storage_type: str = "", sort_by: str = "expiry_asc") -> List[Dict[str, Any]]:
    """
    Fetches all batches joined with their product details.
    Supports filtering and sorting.
    """
    conn = get_db_connection()
    
    query = """
        SELECT 
            b.*,
            p.product_name,
            p.category,
            p.storage_type,
            p.description as product_description
        FROM batches b
        JOIN products p ON b.product_id = p.id
        WHERE 1=1
    """
    params = []

    if search:
        query += " AND (b.batch_number LIKE ? OR p.product_name LIKE ?)"
        pattern = f"%{search.strip()}%"
        params.extend([pattern, pattern])

    if category:
        query += " AND p.category = ?"
        params.append(category.strip())

    if storage_type:
        query += " AND p.storage_type = ?"
        params.append(storage_type.strip())

    if sort_by == "expiry_asc":
        query += " ORDER BY b.expiry_date ASC"
    elif sort_by == "expiry_desc":
        query += " ORDER BY b.expiry_date DESC"
    elif sort_by == "quantity_desc":
        query += " ORDER BY b.quantity DESC"
    elif sort_by == "quantity_asc":
        query += " ORDER BY b.quantity ASC"
    elif sort_by == "batch_asc":
        query += " ORDER BY b.batch_number ASC"
    else:
        query += " ORDER BY b.expiry_date ASC"

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_batch_by_id(batch_id: int) -> Optional[Dict[str, Any]]:
    """Fetches a single batch by ID with product details."""
    conn = get_db_connection()
    row = conn.execute("""
        SELECT 
            b.*,
            p.product_name,
            p.category,
            p.storage_type,
            p.description as product_description
        FROM batches b
        JOIN products p ON b.product_id = p.id
        WHERE b.id = ?
    """, (batch_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_batch_by_number(batch_number: str) -> Optional[Dict[str, Any]]:
    """Fetches a batch by unique batch_number."""
    conn = get_db_connection()
    row = conn.execute("""
        SELECT 
            b.*,
            p.product_name,
            p.category,
            p.storage_type,
            p.description as product_description
        FROM batches b
        JOIN products p ON b.product_id = p.id
        WHERE b.batch_number = ?
    """, (batch_number.strip(),)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_batch(product_id: int, batch_number: str, quantity: int, 
              packaging_date: str, expiry_date: str, 
              storage_condition: str, manufacturing_date: str = None, 
              storage_notes: str = "") -> int:
    """Inserts a new batch and returns its ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO batches (
            product_id, batch_number, quantity, manufacturing_date,
            packaging_date, expiry_date, storage_condition, storage_notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        product_id,
        batch_number.strip(),
        quantity,
        manufacturing_date if manufacturing_date else None,
        packaging_date,
        expiry_date,
        storage_condition.strip(),
        storage_notes.strip() if storage_notes else None
    ))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id


def update_batch(batch_id: int, quantity: int, packaging_date: str, 
                 expiry_date: str, storage_condition: str, 
                 manufacturing_date: str = None, storage_notes: str = "") -> bool:
    """Updates batch details."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE batches
        SET quantity = ?,
            packaging_date = ?,
            expiry_date = ?,
            storage_condition = ?,
            manufacturing_date = ?,
            storage_notes = ?
        WHERE id = ?
    """, (
        quantity,
        packaging_date,
        expiry_date,
        storage_condition.strip(),
        manufacturing_date if manufacturing_date else None,
        storage_notes.strip() if storage_notes else None,
        batch_id
    ))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def delete_batch(batch_id: int) -> bool:
    """Deletes a batch and cascades to storage logs and disposal records."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM batches WHERE id = ?", (batch_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


# ==========================================
# STORAGE LOG QUERIES
# ==========================================

def get_storage_logs_for_batch(batch_id: int) -> List[Dict[str, Any]]:
    """Fetches all storage condition logs for a batch."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT * FROM storage_logs
        WHERE batch_id = ?
        ORDER BY observation_date DESC, id DESC
    """, (batch_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_storage_excursions() -> List[Dict[str, Any]]:
    """Fetches all storage logs marked with Temperature Excursion or Needs Inspection."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT 
            sl.*,
            b.batch_number,
            b.expiry_date,
            p.product_name,
            p.category,
            p.storage_type
        FROM storage_logs sl
        JOIN batches b ON sl.batch_id = b.id
        JOIN products p ON b.product_id = p.id
        WHERE sl.condition IN ('Temperature Excursion', 'Needs Inspection')
        ORDER BY sl.observation_date DESC, sl.id DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_storage_log(batch_id: int, observed_temperature: Optional[float], 
                    condition: str, observation_date: str, notes: str = "") -> int:
    """Adds an observed storage log for a batch and updates batch condition."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO storage_logs (batch_id, observed_temperature, condition, observation_date, notes)
        VALUES (?, ?, ?, ?, ?)
    """, (batch_id, observed_temperature, condition, observation_date, notes.strip() if notes else None))
    new_id = cursor.lastrowid

    # Also update batch storage condition if an excursion is logged
    if condition in ("Temperature Excursion", "Needs Inspection"):
        cursor.execute("UPDATE batches SET storage_condition = ? WHERE id = ?", (condition, batch_id))
    
    conn.commit()
    conn.close()
    return new_id


# ==========================================
# DISPOSAL RECORD QUERIES
# ==========================================

def get_disposal_records() -> List[Dict[str, Any]]:
    """Fetches all disposal records with product and batch information."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT 
            dr.*,
            b.batch_number,
            b.expiry_date,
            p.product_name,
            p.category
        FROM disposal_records dr
        JOIN batches b ON dr.batch_id = b.id
        JOIN products p ON b.product_id = p.id
        ORDER BY dr.disposal_date DESC, dr.id DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_disposal_record(batch_id: int, quantity_disposed: int, disposal_reason: str, disposal_date: str) -> int:
    """
    Logs a disposal record and reduces the batch quantity accordingly.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO disposal_records (batch_id, quantity_disposed, disposal_reason, disposal_date)
        VALUES (?, ?, ?, ?)
    """, (batch_id, quantity_disposed, disposal_reason.strip(), disposal_date))
    new_id = cursor.lastrowid

    # Decrement batch quantity safely (cannot go below 0)
    cursor.execute("""
        UPDATE batches 
        SET quantity = MAX(0, quantity - ?)
        WHERE id = ?
    """, (quantity_disposed, batch_id))

    conn.commit()
    conn.close()
    return new_id


# ==========================================
# USER AUTHENTICATION & MANAGEMENT QUERIES
# ==========================================

def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    """Fetches user record by ID."""
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_username_or_email(identifier: str) -> Optional[Dict[str, Any]]:
    """Fetches user record by username or email (case-insensitive)."""
    conn = get_db_connection()
    clean_id = identifier.strip().lower()
    row = conn.execute("""
        SELECT * FROM users 
        WHERE LOWER(username) = ? OR LOWER(email) = ?
    """, (clean_id, clean_id)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_users() -> List[Dict[str, Any]]:
    """Fetches all registered users ordered by creation date."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT id, username, email, full_name, role, avatar_color, is_active, created_at, last_login 
        FROM users 
        ORDER BY created_at ASC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_users() -> int:
    """Returns the total number of registered users."""
    conn = get_db_connection()
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    return count


def create_user(username: str, email: str, password_hash: str, full_name: str, 
                role: str = "STORE_MANAGER", avatar_color: str = "#104638") -> int:
    """Creates a new user and initializes their default settings."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO users (username, email, password_hash, full_name, role, avatar_color, is_active)
        VALUES (?, ?, ?, ?, ?, ?, 1)
    """, (username.strip().lower(), email.strip().lower(), password_hash, full_name.strip(), role.strip(), avatar_color))
    user_id = cursor.lastrowid

    # Create default settings
    cursor.execute("""
        INSERT INTO user_settings (user_id, theme, date_format, alert_days_threshold, email_notifications, in_app_alerts)
        VALUES (?, 'light', 'YYYY-MM-DD', 7, 1, 1)
    """, (user_id,))

    conn.commit()
    conn.close()
    return user_id


def update_user_profile(user_id: int, full_name: str, email: str, avatar_color: Optional[str] = None) -> bool:
    """Updates user profile information (name, email, avatar). Role cannot be modified here."""
    conn = get_db_connection()
    cursor = conn.cursor()
    if avatar_color:
        cursor.execute("""
            UPDATE users
            SET full_name = ?, email = ?, avatar_color = ?
            WHERE id = ?
        """, (full_name.strip(), email.strip().lower(), avatar_color.strip(), user_id))
    else:
        cursor.execute("""
            UPDATE users
            SET full_name = ?, email = ?
            WHERE id = ?
        """, (full_name.strip(), email.strip().lower(), user_id))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def update_user_password(user_id: int, new_password_hash: str) -> bool:
    """Updates user password hash."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE users
        SET password_hash = ?
        WHERE id = ?
    """, (new_password_hash, user_id))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def update_user_status(user_id: int, is_active: int) -> bool:
    """Enables or disables user account."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET is_active = ? WHERE id = ?", (is_active, user_id))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def update_user_role(user_id: int, role: str) -> bool:
    """Updates user role (Admin only action)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def update_user_last_login(user_id: int) -> bool:
    """Updates last login timestamp to CURRENT_TIMESTAMP."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?", (user_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def delete_user(user_id: int) -> bool:
    """Deletes user account (cascades settings)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


# ==========================================
# USER PREFERENCES & SETTINGS QUERIES
# ==========================================

def get_user_settings(user_id: int) -> Dict[str, Any]:
    """Fetches user preferences or returns default settings if none found."""
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO user_settings (user_id, theme, date_format, alert_days_threshold, email_notifications, in_app_alerts)
            VALUES (?, 'light', 'YYYY-MM-DD', 7, 1, 1)
        """, (user_id,))
        conn.commit()
        row = conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else {
        "theme": "light",
        "date_format": "YYYY-MM-DD",
        "alert_days_threshold": 7,
        "email_notifications": 1,
        "in_app_alerts": 1
    }


def update_user_settings(user_id: int, theme: str, date_format: str, 
                         alert_days_threshold: int, email_notifications: int, 
                         in_app_alerts: int) -> bool:
    """Updates user preferences and settings."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO user_settings (user_id, theme, date_format, alert_days_threshold, email_notifications, in_app_alerts, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(user_id) DO UPDATE SET
            theme = excluded.theme,
            date_format = excluded.date_format,
            alert_days_threshold = excluded.alert_days_threshold,
            email_notifications = excluded.email_notifications,
            in_app_alerts = excluded.in_app_alerts,
            updated_at = CURRENT_TIMESTAMP
    """, (user_id, theme, date_format, alert_days_threshold, email_notifications, in_app_alerts))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0

