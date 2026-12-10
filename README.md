# FoodVault – A Smart Shelf Life Management System

> **Tagline:** *"A Smart Shelf Life Management System"*

---

## 1. Executive Overview

**FoodVault** (formerly FoodPulse) is a commercial-grade food inventory management, real-time shelf-life tracking, and food waste reduction platform designed for supermarkets, grocery stores, food distributors, manufacturers, and commercial retailers.

FoodVault brings together:
- **Role-Based Access Control (RBAC):** Dedicated permissions for **Administrators** and **Store Managers**.
- **Secure Authentication & Session Management:** Password hashing via Werkzeug (`scrypt`/`pbkdf2`), session timeouts, and protected endpoints.
- **Operational Freshness Engine:** Consistent automated classification into **FRESH** (>3d), **USE SOON** (2–3d), **CRITICAL** (0–1d), and **EXPIRED** (<0d).
- **First Expiry, First Out (FEFO) Rotation:** Automatic batch dispatch queues grouped by product to minimize retail shrink.
- **Smart Packaging QR Barcodes:** Automated generation of 2D barcodes linking to consumer/retail verification portals with zero administrative exposure.
- **Waste & Risk Analytics:** Precise distinction between confirmed expired stock and at-risk inventory with logged disposal audit trails.
- **Distinctive Floating Food Preloader:** Lightweight, CSS-animated suspended food items (apple, milk, cheese, bread, greens) with zero blocking delay.
- **Optimized Responsive SaaS Layout:** Fully constrained layout preventing horizontal overflow across 1366×768, 1440×900, 1920×1080, tablet, and mobile displays.

---

## 2. Technology Stack

- **Backend:** Python 3.10+ with Flask (REST endpoints, Jinja2 template engine, session management)
- **Database:** SQLite with strict foreign key enforcement (`PRAGMA foreign_keys = ON;`)
- **Authentication & Security:** Werkzeug security (`generate_password_hash`, `check_password_hash`), `@login_required`, and `@role_required("ADMIN")` decorators
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5.3, Bootstrap Icons
- **Visualizations:** Chart.js 4.4 (Responsive Doughnut, Bar, and Line charts)
- **Barcodes:** Python `qrcode` & `Pillow` (PIL) for high-resolution 2D barcodes
- **Testing:** Python `unittest` framework (comprehensive test suite)

---

## 3. Brand Identity & Design System

The visual identity uses the uploaded FoodVault brand assets:

| Element | Hex Color | Functional Role |
| :--- | :--- | :--- |
| **Primary Dark Green** | `#104638` | Sidebar background, primary brand buttons, active cards |
| **Main Green** | `#20A464` | Status highlights, secondary buttons, success accents |
| **Light Green** | `#E8F5EE` | Badges, card headers, hover tinting |
| **Background** | `#F5F8F6` | Neutral dashboard canvas |
| **Surfaces** | `#FFFFFF` | Cards, modals, and container backgrounds |
| **Main Text** | `#20312B` | Dark charcoal high-contrast typography |
| **Secondary Text** | `#73817A` | Subtle metadata and labels |
| **Borders** | `#E3EBE6` | Thin, consistent card and table dividers |
| **Fresh** | `#20A464` | Batches with > 3 days safe window |
| **Use Soon** | `#D97706` | Batches with 2–3 days remaining |
| **Critical** | `#EA580C` | Batches with 0–1 days remaining (expires today/tomorrow) |
| **Expired** | `#DC2626` | Batches past expiration date |

---

## 4. Role-Based Permissions (RBAC)

FoodVault enforces two distinct user roles:

### A. Administrator (`ADMIN`)
- Full access to executive dashboard, KPIs, and analytics.
- View, register, edit, and **permanently delete** batches.
- View and action all expiry alerts and temperature excursions.
- Full access to FEFO queue and inventory dispatching.
- **User Management (`/users`):**
  - View all registered accounts.
  - Create new Store Manager and Administrator accounts.
  - Deactivate or reactivate user accounts.
  - Delete user accounts (with self-deletion protection).
- **System Information (`/settings`):** Access internal telemetry and database metrics.

### B. Store Manager (`STORE_MANAGER`)
- Access to executive dashboard, inventory table, and batch details.
- Register new catalog batches.
- Edit permitted batch inventory details (e.g., quantities, storage notes).
- Record storage condition observations and temperature checks.
- View expiry alerts and execute FEFO stock picks/dispatches.
- Log stock disposals and view waste analytics.
- **Restricted from:** User account management, changing user roles, deactivating accounts, and deleting batches.

---

## 5. Directory Structure

```text
foodpulse/ (FoodVault)
│
├── app.py                  # Flask route controllers & authentication decorators
├── database.py             # SQLite schemas, connection factory & user/batch queries
├── shelf_life.py           # Centralized shelf-life engine & freshness classifiers
├── analytics.py            # Dashboard KPIs, chart datasets, FEFO engine & waste metrics
├── qr_generator.py         # Pillow & qrcode image generator
├── seed_data.py            # Demonstration dataset generator (relative to today's date)
├── setup_admin.py          # Account provisioning script (CLI and programmatic)
├── test_app.py             # Automated unit & integration test suite
├── requirements.txt        # Python package dependencies
├── README.md               # Documentation & execution guide
│
├── database/
│   ├── foodpulse.db        # Live SQLite database file
│   └── foodpulse.db.bak    # Backup copy of original database
│
├── templates/
│   ├── base.html           # Master layout with preloader, logo, sidebar & user menu
│   ├── login.html          # Professional sign-in page with show/hide password
│   ├── setup_admin.html    # First-run administrator creation wizard
│   ├── profile.html        # User profile, metadata, and verified password change
│   ├── settings.html       # Application preferences, shelf-life rules, and system info
│   ├── users.html          # User account directory & creation modal (Admin only)
│   ├── dashboard.html      # 8 KPI cards, Chart.js graphs, FEFO preview
│   ├── inventory.html      # Searchable & filterable batch inventory table
│   ├── add_product.html    # Product & batch registration form
│   ├── edit_batch.html     # Batch modification form
│   ├── batch_details.html  # Batch lifecycle, storage logs, QR & disposal modals
│   ├── alerts.html         # Actionable expiry & temperature warning cards
│   ├── fefo.html           # First Expiry, First Out priority queue
│   ├── analytics.html      # Waste percentage, risk breakdown & disposal audit log
│   └── qr_public.html      # Consumer smart packaging verification portal
│
└── static/
    ├── css/
    │   └── style.css       # FoodVault commercial design system & preloader animation
    ├── js/
    │   └── script.js       # Preloader dismissal, Chart.js & date validation
    ├── img/
    │   ├── foodvault_logo.jpg  # Primary uploaded brand asset
    │   ├── favicon.png         # Generated 64x64 PNG favicon
    │   └── favicon.ico         # Standard browser icon
    └── qr_codes/           # Generated batch QR code PNG images
```

---

## 6. Installation & Execution Guide

### Prerequisites
- Python 3.10+ (tested on Python 3.14)
- Modern web browser (Chrome, Edge, Firefox, Safari)

### Step 1: Navigate to Project Directory
```powershell
cd C:\Users\DELL\.gemini\antigravity\scratch\foodpulse
```

### Step 2: Install Dependencies
```powershell
pip install -r requirements.txt
```

### Step 3: Initialize Database & Provision Accounts
*FoodVault automatically initializes database tables on startup. You can also run the provisioning script:*
```powershell
python setup_admin.py
```

### Step 4: Start the Web Application
```powershell
python app.py
```

### Step 5: Open in Web Browser
Navigate to:
👉 **`http://127.0.0.1:5000/`**

---

## 7. Default Credentials for Testing

| Role | Username | Password | Email |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `Admin@FoodVault2026!` | `admin@foodvault.local` |
| **Store Manager** | `manager` | `Manager@FoodVault2026!` | `manager@foodvault.local` |

*Note: You can easily change passwords or create custom Store Manager accounts at any time inside the application.*

---

## 8. Automated Testing

Run the automated test suite anytime using:
```powershell
python -m unittest test_app.py -v
```

All authentication, session, role authorization, and existing inventory operations are covered.

---

*FoodVault – Built for commercial retail excellence. Smarter Packaging. Longer Freshness. Less Food Waste.*
