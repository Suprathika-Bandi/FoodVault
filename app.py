"""
FoodVault – A Smart Shelf Life Management System
Flask Application entry point and route controllers with Role-Based Authentication.
"""

import os
from functools import wraps
from datetime import date, datetime, timedelta
from flask import (
    Flask, render_template, request, redirect, url_for, 
    flash, jsonify, send_from_directory, session, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

from database import (
    init_db, get_all_products, get_product_by_id, add_product,
    get_all_batches, get_batch_by_id, get_batch_by_number,
    add_batch, update_batch, delete_batch,
    get_storage_logs_for_batch, add_storage_log,
    get_disposal_records, add_disposal_record,
    get_user_by_id, get_user_by_username_or_email, get_all_users,
    count_users, create_user, update_user_profile, update_user_password,
    update_user_status, update_user_role, update_user_last_login,
    delete_user, get_user_settings, update_user_settings
)
from shelf_life import (
    enrich_batch_shelf_life, parse_date, calculate_remaining_days,
    STATUS_FRESH, STATUS_USE_SOON, STATUS_CRITICAL, STATUS_EXPIRED,
    STATUS_CONFIG
)
from analytics import (
    get_dashboard_kpis, get_chart_data, get_fefo_recommendations,
    get_expiry_alerts, get_food_waste_analytics
)
from seed_data import seed_database
from setup_admin import setup_initial_accounts
from qr_generator import generate_batch_qr

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "foodvault-commercial-grade-secret-key-2026")
app.permanent_session_lifetime = timedelta(days=7)

# Food categories and storage types for form options
CATEGORIES = [
    "Dairy",
    "Fruits",
    "Vegetables",
    "Bakery",
    "Meat and Seafood",
    "Packaged Foods",
    "Beverages",
    "Other"
]

STORAGE_TYPES = [
    "Refrigerated",
    "Frozen",
    "Room Temperature",
    "Dry Storage"
]

STORAGE_CONDITIONS = [
    "Normal",
    "Temperature Excursion",
    "Needs Inspection"
]

# Recommended temperature reference ranges for categories
TEMPERATURE_GUIDELINES = {
    "Dairy": "1°C to 4°C (Refrigerated)",
    "Meat and Seafood": "-1°C to 2°C (Strict Chilling)",
    "Fruits": "4°C to 12°C (or ambient for bananas/citrus)",
    "Vegetables": "4°C to 8°C (Cool & ventilated)",
    "Bakery": "15°C to 22°C (Dry room temperature)",
    "Packaged Foods": "15°C to 25°C (Cool, dry place)",
    "Beverages": "2°C to 6°C (Chilled)",
    "Other": "As specified on packaging"
}


# ==========================================
# AUTHENTICATION & ROLE-BASED ACCESS GUARDS
# ==========================================

def login_required(f):
    """Ensures user is authenticated before accessing the view."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            # If no users exist at all in database, guide to first-run setup
            if count_users() == 0:
                return redirect(url_for("setup_admin_view"))
            flash("Please sign in to access FoodVault.", "warning")
            return redirect(url_for("login", next=request.url))

        # Verify account still exists and is active
        user = get_user_by_id(session["user_id"])
        if not user or not user.get("is_active", 1):
            session.clear()
            flash("Your session has expired or your account has been deactivated.", "danger")
            return redirect(url_for("login"))

        return f(*args, **kwargs)
    return decorated_function


def role_required(*allowed_roles):
    """Restricts access to users holding specified roles (e.g. ADMIN)."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                flash("Please sign in to access FoodVault.", "warning")
                return redirect(url_for("login", next=request.url))

            user_role = session.get("role", "")
            if user_role not in allowed_roles:
                flash("Access Restricted: Administrator privileges are required for that operation.", "danger")
                return redirect(url_for("dashboard"))

            return f(*args, **kwargs)
        return decorated_function
    return decorator


@app.context_processor
def inject_global_data():
    """Provides current date, alert count, current user, and branding helpers to all templates."""
    today = date.today()
    alerts_data = get_expiry_alerts(today)

    current_user = None
    user_settings = {
        "theme": "light",
        "date_format": "YYYY-MM-DD",
        "alert_days_threshold": 7,
        "email_notifications": 1,
        "in_app_alerts": 1
    }

    if "user_id" in session:
        current_user = get_user_by_id(session["user_id"])
        if current_user:
            current_user["is_admin"] = (current_user["role"] == "ADMIN")
            user_settings = get_user_settings(current_user["id"])

    # Date formatting according to user preferences
    date_fmt = user_settings.get("date_format", "YYYY-MM-DD")
    if date_fmt == "DD/MM/YYYY":
        formatted_date = today.strftime("%d/%m/%Y")
    elif date_fmt == "MM/DD/YYYY":
        formatted_date = today.strftime("%m/%d/%Y")
    elif date_fmt == "Full":
        formatted_date = today.strftime("%A, %B %d, %Y")
    else:
        formatted_date = today.strftime("%Y-%m-%d")

    return {
        "current_date_obj": today,
        "current_date_formatted": formatted_date,
        "current_date_verbose": today.strftime("%A, %B %d, %Y"),
        "global_alert_count": alerts_data["total_alert_count"],
        "status_config": STATUS_CONFIG,
        "current_user": current_user,
        "user_settings": user_settings,
        "app_name": "FoodVault",
        "app_subtitle": "A Smart Shelf Life Management System",
        "tagline": "A Smart Shelf Life Management System"
    }


# ==========================================
# AUTHENTICATION ROUTES
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():
    # If no users exist, redirect to initial setup wizard
    if count_users() == 0:
        return redirect(url_for("setup_admin_view"))

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        remember_me = request.form.get("remember_me")

        if not identifier or not password:
            flash("Please enter both username/email and password.", "danger")
            return render_template("login.html", identifier=identifier)

        user = get_user_by_username_or_email(identifier)

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid credentials. Please verify your username/email and password.", "danger")
            return render_template("login.html", identifier=identifier)

        if not user.get("is_active", 1):
            flash("Your account has been deactivated. Please contact your system administrator.", "danger")
            return render_template("login.html", identifier=identifier)

        # Successful login: set up session
        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["full_name"] = user["full_name"]
        session["email"] = user["email"]
        session["role"] = user["role"]
        session["avatar_color"] = user.get("avatar_color", "#104638")

        if remember_me:
            session.permanent = True
        else:
            session.permanent = False

        update_user_last_login(user["id"])

        flash(f"Welcome back, {user['full_name']}!", "success")
        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("dashboard"))

    return render_template("login.html", identifier=request.args.get("username", ""))


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out successfully. Thank you for using FoodVault.", "info")
    return redirect(url_for("login"))


@app.route("/setup-admin", methods=["GET", "POST"])
def setup_admin_view():
    """First-run administrator setup wizard when no accounts exist."""
    user_count = count_users()
    if user_count > 0:
        flash("FoodVault administrator account already exists. Please log in.", "info")
        return redirect(url_for("login"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip().lower()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not username or not email or not password:
            flash("All fields are mandatory for administrator provisioning.", "danger")
            return render_template("setup_admin.html")

        if len(password) < 8:
            flash("Administrator password must be at least 8 characters long.", "danger")
            return render_template("setup_admin.html")

        if password != confirm_password:
            flash("Passwords do not match. Please re-enter carefully.", "danger")
            return render_template("setup_admin.html")

        pw_hash = generate_password_hash(password)
        new_uid = create_user(
            username=username,
            email=email,
            password_hash=pw_hash,
            full_name=full_name,
            role="ADMIN",
            avatar_color="#104638"
        )

        # Auto login
        session.clear()
        session["user_id"] = new_uid
        session["username"] = username
        session["full_name"] = full_name
        session["email"] = email
        session["role"] = "ADMIN"
        session["avatar_color"] = "#104638"

        flash("Primary Administrator account created successfully! Welcome to FoodVault.", "success")
        return redirect(url_for("dashboard"))

    return render_template("setup_admin.html")


# ==========================================
# USER PROFILE & SETTINGS
# ==========================================

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile_view():
    user = get_user_by_id(session["user_id"])
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        action = request.form.get("action", "update_info")

        if action == "update_info":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            avatar_color = request.form.get("avatar_color", user.get("avatar_color", "#104638"))

            if not full_name or not email:
                flash("Full name and email cannot be blank.", "danger")
                return redirect(url_for("profile_view"))

            # Check if email is taken by another user
            existing = get_user_by_username_or_email(email)
            if existing and existing["id"] != user["id"]:
                flash("This email address is already in use by another account.", "danger")
                return redirect(url_for("profile_view"))

            update_user_profile(user["id"], full_name, email, avatar_color)
            session["full_name"] = full_name
            session["email"] = email
            session["avatar_color"] = avatar_color

            flash("Profile information updated successfully.", "success")
            return redirect(url_for("profile_view"))

        elif action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")

            if not check_password_hash(user["password_hash"], current_pw):
                flash("Current password verification failed. Please try again.", "danger")
                return redirect(url_for("profile_view"))

            if len(new_pw) < 8:
                flash("New password must be at least 8 characters long.", "danger")
                return redirect(url_for("profile_view"))

            if new_pw != confirm_pw:
                flash("New password and confirmation do not match.", "danger")
                return redirect(url_for("profile_view"))

            new_hash = generate_password_hash(new_pw)
            update_user_password(user["id"], new_hash)
            flash("Your password has been changed successfully.", "success")
            return redirect(url_for("profile_view"))

    settings = get_user_settings(user["id"])
    return render_template("profile.html", user=user, settings=settings)


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings_view():
    user = get_user_by_id(session["user_id"])
    if not user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        theme = request.form.get("theme", "light")
        date_format = request.form.get("date_format", "YYYY-MM-DD")
        try:
            alert_threshold = int(request.form.get("alert_days_threshold", 7))
        except ValueError:
            alert_threshold = 7

        email_notifications = 1 if request.form.get("email_notifications") else 0
        in_app_alerts = 1 if request.form.get("in_app_alerts") else 0

        update_user_settings(
            user["id"],
            theme=theme,
            date_format=date_format,
            alert_days_threshold=alert_threshold,
            email_notifications=email_notifications,
            in_app_alerts=in_app_alerts
        )

        flash("Application preferences saved successfully.", "success")
        return redirect(url_for("settings_view"))

    settings = get_user_settings(user["id"])
    
    # System info stats for Admins
    system_stats = {}
    if user["role"] == "ADMIN":
        system_stats = {
            "total_users": count_users(),
            "total_products": len(get_all_products()),
            "total_batches": len(get_all_batches()),
            "db_path": "database/foodpulse.db (SQLite)",
            "app_version": "2.0 Commercial Release"
        }

    return render_template("settings.html", user=user, settings=settings, system_stats=system_stats)


# ==========================================
# USER MANAGEMENT (ADMIN ONLY)
# ==========================================

@app.route("/users")
@login_required
@role_required("ADMIN")
def user_management():
    users = get_all_users()
    return render_template("users.html", users=users)


@app.route("/users/create", methods=["POST"])
@login_required
@role_required("ADMIN")
def create_user_action():
    full_name = request.form.get("full_name", "").strip()
    username = request.form.get("username", "").strip().lower()
    email = request.form.get("email", "").strip().lower()
    role = request.form.get("role", "STORE_MANAGER").strip()
    password = request.form.get("password", "")

    if not full_name or not username or not email or not password:
        flash("All fields are required to create a new user account.", "danger")
        return redirect(url_for("user_management"))

    if role not in ("ADMIN", "STORE_MANAGER"):
        flash("Invalid role specified.", "danger")
        return redirect(url_for("user_management"))

    if get_user_by_username_or_email(username):
        flash(f"Username '{username}' is already in use.", "danger")
        return redirect(url_for("user_management"))

    if get_user_by_username_or_email(email):
        flash(f"Email '{email}' is already in use.", "danger")
        return redirect(url_for("user_management"))

    if len(password) < 8:
        flash("Password must be at least 8 characters long.", "danger")
        return redirect(url_for("user_management"))

    avatar_color = "#104638" if role == "ADMIN" else "#20A464"
    pw_hash = generate_password_hash(password)
    create_user(username, email, pw_hash, full_name, role=role, avatar_color=avatar_color)

    flash(f"Account for {full_name} ({role.replace('_', ' ').title()}) created successfully.", "success")
    return redirect(url_for("user_management"))


@app.route("/users/<int:user_id>/toggle-status", methods=["POST"])
@login_required
@role_required("ADMIN")
def toggle_user_status_action(user_id: int):
    target_user = get_user_by_id(user_id)
    if not target_user:
        flash("User not found.", "danger")
        return redirect(url_for("user_management"))

    if target_user["id"] == session["user_id"]:
        flash("You cannot deactivate your own administrative account.", "danger")
        return redirect(url_for("user_management"))

    new_status = 0 if target_user.get("is_active", 1) else 1
    update_user_status(user_id, new_status)
    status_msg = "activated" if new_status else "deactivated"
    flash(f"User '{target_user['username']}' has been {status_msg}.", "info")
    return redirect(url_for("user_management"))


@app.route("/users/<int:user_id>/delete", methods=["POST"])
@login_required
@role_required("ADMIN")
def delete_user_action(user_id: int):
    target_user = get_user_by_id(user_id)
    if not target_user:
        flash("User not found.", "danger")
        return redirect(url_for("user_management"))

    if target_user["id"] == session["user_id"]:
        flash("Security protection: You cannot delete your own active administrator account.", "danger")
        return redirect(url_for("user_management"))

    delete_user(user_id)
    flash(f"User account '{target_user['username']}' has been permanently deleted.", "info")
    return redirect(url_for("user_management"))


# ==========================================
# MODULE 1: DASHBOARD
# ==========================================

@app.route("/")
@login_required
def dashboard():
    today = date.today()
    kpis = get_dashboard_kpis(today)
    
    # Recent batches
    all_batches = get_all_batches(sort_by="expiry_asc")
    enriched = [enrich_batch_shelf_life(b, today) for b in all_batches]
    
    # Active batches approaching expiry (0 to 3 days remaining)
    approaching = [b for b in enriched if b.get("quantity", 0) > 0 and 0 <= b["remaining_days"] <= 3][:5]
    
    # Urgent FEFO preview (top 3 products needing earliest dispatch)
    fefo_list = get_fefo_recommendations(today)[:3]

    # Recent 6 added batches
    recent_batches = sorted(enriched, key=lambda x: x.get("created_at") or "", reverse=True)[:6]

    return render_template(
        "dashboard.html",
        kpis=kpis,
        approaching_batches=approaching,
        fefo_preview=fefo_list,
        recent_batches=recent_batches
    )


@app.route("/api/charts")
@login_required
def api_charts():
    """Returns dynamic JSON datasets for Chart.js rendering on Dashboard and Analytics."""
    today = date.today()
    data = get_chart_data(today)
    return jsonify(data)


# ==========================================
# MODULE 2 & 3: INVENTORY & CRUD
# ==========================================

@app.route("/inventory")
@login_required
def inventory():
    today = date.today()
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    freshness = request.args.get("freshness", "").strip()
    storage_type = request.args.get("storage_type", "").strip()
    sort_by = request.args.get("sort_by", "expiry_asc")

    raw_batches = get_all_batches(
        search=search,
        category=category,
        storage_type=storage_type,
        sort_by=sort_by
    )

    enriched_batches = [enrich_batch_shelf_life(b, today) for b in raw_batches]

    # Filter by freshness status if requested
    if freshness:
        enriched_batches = [b for b in enriched_batches if b["freshness_status"] == freshness]

    # Generate QR codes if any batch is missing them
    host_url = request.host_url
    for b in enriched_batches:
        bnum = b["batch_number"]
        qr_file = os.path.join(os.path.dirname(__file__), "static", "qr_codes", f"{bnum}.png")
        if not os.path.exists(qr_file):
            try:
                generate_batch_qr(bnum, host_url)
            except Exception:
                pass

    return render_template(
        "inventory.html",
        batches=enriched_batches,
        categories=CATEGORIES,
        storage_types=STORAGE_TYPES,
        selected_category=category,
        selected_freshness=freshness,
        selected_storage=storage_type,
        selected_sort=sort_by,
        search_query=search,
        total_count=len(enriched_batches)
    )


@app.route("/add-product", methods=["GET", "POST"])
@login_required
def add_product_and_batch():
    today = date.today()
    existing_products = get_all_products()

    if request.method == "POST":
        registration_mode = request.form.get("registration_mode", "new_product")

        # 1. Product details
        if registration_mode == "new_product":
            product_name = request.form.get("product_name", "").strip()
            category = request.form.get("category", "").strip()
            storage_type = request.form.get("storage_type", "").strip()
            description = request.form.get("description", "").strip()

            if not product_name:
                flash("Product name is mandatory.", "danger")
                return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

            if category not in CATEGORIES:
                flash("Please select a valid food category.", "danger")
                return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

            if storage_type not in STORAGE_TYPES:
                flash("Please select a valid storage type.", "danger")
                return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

            product_id = add_product(product_name, category, storage_type, description)
        else:
            try:
                product_id = int(request.form.get("existing_product_id"))
            except (TypeError, ValueError):
                flash("Please select an existing product.", "danger")
                return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

        # 2. Batch details
        batch_number = request.form.get("batch_number", "").strip().upper()
        quantity_str = request.form.get("quantity", "").strip()
        packaging_date_str = request.form.get("packaging_date", "").strip()
        expiry_date_str = request.form.get("expiry_date", "").strip()
        manufacturing_date_str = request.form.get("manufacturing_date", "").strip()
        storage_condition = request.form.get("storage_condition", "Normal").strip()
        storage_notes = request.form.get("storage_notes", "").strip()

        # Validations
        if not batch_number:
            flash("Batch number is mandatory.", "danger")
            return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

        # Unique batch number check
        if get_batch_by_number(batch_number):
            flash(f"Batch number '{batch_number}' already exists in inventory. Batch numbers must be unique.", "danger")
            return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

        try:
            quantity = int(quantity_str)
            if quantity < 1:
                raise ValueError()
        except (TypeError, ValueError):
            flash("Quantity must be a positive integer greater than zero.", "danger")
            return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

        # Date validations
        try:
            pkg_d = parse_date(packaging_date_str)
            exp_d = parse_date(expiry_date_str)
        except Exception:
            flash("Packaging date and Expiry date must be valid dates in YYYY-MM-DD format.", "danger")
            return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

        if pkg_d > exp_d:
            flash("Validation error: Packaging date cannot be after the expiry date.", "danger")
            return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

        mfg_d = None
        if manufacturing_date_str:
            try:
                mfg_d = parse_date(manufacturing_date_str)
                if mfg_d > pkg_d:
                    flash("Validation error: Manufacturing date cannot be after the packaging date.", "danger")
                    return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)
            except Exception:
                flash("Invalid manufacturing date format.", "danger")
                return render_template("add_product.html", products=existing_products, categories=CATEGORIES, storage_types=STORAGE_TYPES)

        # Insert batch
        new_batch_id = add_batch(
            product_id=product_id,
            batch_number=batch_number,
            quantity=quantity,
            packaging_date=pkg_d.isoformat(),
            expiry_date=exp_d.isoformat(),
            storage_condition=storage_condition,
            manufacturing_date=mfg_d.isoformat() if mfg_d else None,
            storage_notes=storage_notes
        )

        # Generate QR Code
        try:
            generate_batch_qr(batch_number, request.host_url)
        except Exception as e:
            print(f"Warning: Could not generate QR code: {e}")

        flash(f"Success! Batch '{batch_number}' registered successfully with {quantity} units.", "success")
        return redirect(url_for("batch_details", batch_id=new_batch_id))

    return render_template(
        "add_product.html",
        products=existing_products,
        categories=CATEGORIES,
        storage_types=STORAGE_TYPES,
        storage_conditions=STORAGE_CONDITIONS,
        today_date=today.isoformat()
    )


@app.route("/batch/<int:batch_id>")
@login_required
def batch_details(batch_id: int):
    today = date.today()
    batch = get_batch_by_id(batch_id)
    if not batch:
        flash("Batch not found.", "danger")
        return redirect(url_for("inventory"))

    enriched = enrich_batch_shelf_life(batch, today)
    storage_logs = get_storage_logs_for_batch(batch_id)
    
    # Ensure QR exists
    try:
        generate_batch_qr(enriched["batch_number"], request.host_url)
    except Exception:
        pass

    category = enriched.get("category", "Other")
    guideline = TEMPERATURE_GUIDELINES.get(category, "Maintain recommended packaging temperature.")

    return render_template(
        "batch_details.html",
        batch=enriched,
        storage_logs=storage_logs,
        temp_guideline=guideline,
        today_date=today.isoformat()
    )


@app.route("/batch/<int:batch_id>/edit", methods=["GET", "POST"])
@login_required
def edit_batch_view(batch_id: int):
    today = date.today()
    batch = get_batch_by_id(batch_id)
    if not batch:
        flash("Batch not found.", "danger")
        return redirect(url_for("inventory"))

    if request.method == "POST":
        quantity_str = request.form.get("quantity", "").strip()
        packaging_date_str = request.form.get("packaging_date", "").strip()
        expiry_date_str = request.form.get("expiry_date", "").strip()
        manufacturing_date_str = request.form.get("manufacturing_date", "").strip()
        storage_condition = request.form.get("storage_condition", "Normal").strip()
        storage_notes = request.form.get("storage_notes", "").strip()

        try:
            quantity = int(quantity_str)
            if quantity < 0:
                raise ValueError()
        except (TypeError, ValueError):
            flash("Quantity must be a non-negative integer.", "danger")
            return render_template("edit_batch.html", batch=batch, storage_conditions=STORAGE_CONDITIONS)

        try:
            pkg_d = parse_date(packaging_date_str)
            exp_d = parse_date(expiry_date_str)
        except Exception:
            flash("Packaging date and Expiry date must be valid dates.", "danger")
            return render_template("edit_batch.html", batch=batch, storage_conditions=STORAGE_CONDITIONS)

        if pkg_d > exp_d:
            flash("Packaging date cannot be after the expiry date.", "danger")
            return render_template("edit_batch.html", batch=batch, storage_conditions=STORAGE_CONDITIONS)

        mfg_d = None
        if manufacturing_date_str:
            try:
                mfg_d = parse_date(manufacturing_date_str)
                if mfg_d > pkg_d:
                    flash("Manufacturing date cannot be after packaging date.", "danger")
                    return render_template("edit_batch.html", batch=batch, storage_conditions=STORAGE_CONDITIONS)
            except Exception:
                flash("Invalid manufacturing date format.", "danger")
                return render_template("edit_batch.html", batch=batch, storage_conditions=STORAGE_CONDITIONS)

        update_batch(
            batch_id=batch_id,
            quantity=quantity,
            packaging_date=pkg_d.isoformat(),
            expiry_date=exp_d.isoformat(),
            storage_condition=storage_condition,
            manufacturing_date=mfg_d.isoformat() if mfg_d else None,
            storage_notes=storage_notes
        )

        flash(f"Batch '{batch['batch_number']}' details successfully updated.", "success")
        return redirect(url_for("batch_details", batch_id=batch_id))

    return render_template(
        "edit_batch.html",
        batch=batch,
        storage_conditions=STORAGE_CONDITIONS
    )


@app.route("/batch/<int:batch_id>/delete", methods=["POST"])
@login_required
@role_required("ADMIN")
def delete_batch_action(batch_id: int):
    """Batch deletion is restricted to Administrators."""
    batch = get_batch_by_id(batch_id)
    if not batch:
        flash("Batch not found.", "danger")
        return redirect(url_for("inventory"))

    bnum = batch["batch_number"]
    delete_batch(batch_id)
    flash(f"Batch '{bnum}' has been permanently deleted from inventory.", "info")
    return redirect(url_for("inventory"))


# ==========================================
# MODULE 7: STORAGE CONDITION MONITORING
# ==========================================

@app.route("/batch/<int:batch_id>/storage-log", methods=["POST"])
@login_required
def log_storage_condition(batch_id: int):
    batch = get_batch_by_id(batch_id)
    if not batch:
        flash("Batch not found.", "danger")
        return redirect(url_for("inventory"))

    temp_str = request.form.get("observed_temperature", "").strip()
    condition = request.form.get("condition", "Normal").strip()
    obs_date_str = request.form.get("observation_date", "").strip() or date.today().isoformat()
    notes = request.form.get("notes", "").strip()

    observed_temp = None
    if temp_str:
        try:
            observed_temp = float(temp_str)
        except ValueError:
            flash("Observed temperature must be a valid number.", "danger")
            return redirect(url_for("batch_details", batch_id=batch_id))

    add_storage_log(
        batch_id=batch_id,
        observed_temperature=observed_temp,
        condition=condition,
        observation_date=obs_date_str,
        notes=notes
    )

    if condition == "Temperature Excursion":
        flash(f"Warning: Storage temperature excursion recorded for batch '{batch['batch_number']}'. Batch flagged for food safety inspection.", "warning")
    elif condition == "Needs Inspection":
        flash(f"Batch '{batch['batch_number']}' flagged for inspection.", "info")
    else:
        flash(f"Normal storage observation recorded for batch '{batch['batch_number']}'.", "success")

    return redirect(url_for("batch_details", batch_id=batch_id))


# ==========================================
# MODULE 5: EXPIRY ALERTS
# ==========================================

@app.route("/alerts")
@login_required
def alerts():
    today = date.today()
    alert_data = get_expiry_alerts(today)
    return render_template(
        "alerts.html",
        alerts=alert_data,
        temp_guidelines=TEMPERATURE_GUIDELINES
    )


# ==========================================
# MODULE 6: FEFO MANAGEMENT
# ==========================================

@app.route("/fefo")
@login_required
def fefo():
    today = date.today()
    fefo_products = get_fefo_recommendations(today)
    return render_template(
        "fefo.html",
        fefo_products=fefo_products
    )


@app.route("/fefo/dispatch/<int:batch_id>", methods=["POST"])
@login_required
def fefo_dispatch(batch_id: int):
    """Quick inventory dispatch action to pick/ship units from a FEFO batch."""
    batch = get_batch_by_id(batch_id)
    if not batch:
        flash("Batch not found.", "danger")
        return redirect(url_for("fefo"))

    dispatch_qty_str = request.form.get("dispatch_quantity", "1").strip()
    try:
        dispatch_qty = int(dispatch_qty_str)
        if dispatch_qty <= 0:
            raise ValueError()
    except ValueError:
        flash("Dispatch quantity must be a positive number.", "danger")
        return redirect(url_for("fefo"))

    current_qty = batch["quantity"]
    if dispatch_qty > current_qty:
        flash(f"Cannot dispatch {dispatch_qty} units. Only {current_qty} units remain in this batch.", "warning")
        return redirect(url_for("fefo"))

    new_qty = current_qty - dispatch_qty
    update_batch(
        batch_id=batch_id,
        quantity=new_qty,
        packaging_date=batch["packaging_date"],
        expiry_date=batch["expiry_date"],
        storage_condition=batch["storage_condition"],
        manufacturing_date=batch["manufacturing_date"],
        storage_notes=batch["storage_notes"]
    )

    flash(f"Successfully dispatched {dispatch_qty} units from FEFO Batch '{batch['batch_number']}' ({batch['product_name']}). Remaining stock: {new_qty}.", "success")
    return redirect(url_for("fefo"))


# ==========================================
# MODULE 8: PUBLIC QR CODE INSPECTION (NO LOGIN REQUIRED)
# ==========================================

@app.route("/public/batch/<batch_number>")
def public_batch_info(batch_number: str):
    """
    Public QR code consumer/retail verification page.
    Accessible publicly WITHOUT authentication.
    IMPORTANT: Exposes NO administrative controls, delete actions, user info, or internal cost data.
    """
    today = date.today()
    batch = get_batch_by_number(batch_number)
    if not batch:
        return render_template("qr_public.html", batch=None, batch_number=batch_number), 404

    enriched = enrich_batch_shelf_life(batch, today)
    return render_template("qr_public.html", batch=enriched, batch_number=batch_number)


@app.route("/batch/<batch_number>/qr-download")
@login_required
def download_qr(batch_number: str):
    """Downloads the generated PNG QR code for print packaging labels."""
    safe_name = "".join(c for c in batch_number if c.isalnum() or c in ("-", "_"))
    qr_dir = os.path.join(os.path.dirname(__file__), "static", "qr_codes")
    filename = f"{safe_name}.png"
    filepath = os.path.join(qr_dir, filename)

    if not os.path.exists(filepath):
        generate_batch_qr(batch_number, request.host_url)

    return send_from_directory(qr_dir, filename, as_attachment=True, download_name=f"FoodVault-QR-{safe_name}.png")


# ==========================================
# MODULE 9: FOOD WASTE ANALYTICS & DISPOSAL
# ==========================================

@app.route("/analytics")
@login_required
def analytics_view():
    today = date.today()
    waste_data = get_food_waste_analytics(today)
    all_batches = get_all_batches()
    expired_or_critical_batches = [
        enrich_batch_shelf_life(b, today) for b in all_batches 
        if b.get("quantity", 0) > 0
    ]

    return render_template(
        "analytics.html",
        waste=waste_data,
        active_batches=expired_or_critical_batches,
        today_date=today.isoformat()
    )


@app.route("/batch/<int:batch_id>/disposal", methods=["POST"])
@login_required
def log_disposal(batch_id: int):
    batch = get_batch_by_id(batch_id)
    if not batch:
        flash("Batch not found.", "danger")
        return redirect(url_for("analytics_view"))

    qty_str = request.form.get("quantity_disposed", "").strip()
    reason = request.form.get("disposal_reason", "").strip()
    disposal_date_str = request.form.get("disposal_date", "").strip() or date.today().isoformat()

    try:
        qty = int(qty_str)
        if qty <= 0:
            raise ValueError()
    except ValueError:
        flash("Disposal quantity must be a positive integer.", "danger")
        return redirect(request.referrer or url_for("batch_details", batch_id=batch_id))

    if qty > batch["quantity"]:
        flash(f"Cannot dispose {qty} units. Current stock is only {batch['quantity']}.", "warning")
        return redirect(request.referrer or url_for("batch_details", batch_id=batch_id))

    add_disposal_record(batch_id, qty, reason, disposal_date_str)
    flash(f"Logged disposal of {qty} units for batch '{batch['batch_number']}'. Remaining stock updated.", "success")
    return redirect(request.referrer or url_for("batch_details", batch_id=batch_id))


# ==========================================
# SEEDING & RESET HELPER (ADMIN ONLY)
# ==========================================

@app.route("/seed-demo-data", methods=["GET", "POST"])
@login_required
@role_required("ADMIN")
def seed_demo_data():
    seed_database(force=True)
    setup_initial_accounts(force=False)
    flash("Demo database successfully re-calibrated with 15 products and 18 diverse batches calibrated to today's date!", "success")
    return redirect(url_for("dashboard"))


# ==========================================
# APPLICATION ENTRYPOINT
# ==========================================

if __name__ == "__main__":
    init_db()
    # Provision sample accounts and data if database is empty
    setup_initial_accounts(force=False)
    seed_database(force=False)
    app.run(host="127.0.0.1", port=5000, debug=True)
