"""
FoodVault Admin & User Account Provisioning Script
Provides CLI and programmatic creation of initial administrator and store manager accounts.
"""

import sys
import argparse
from werkzeug.security import generate_password_hash
from database import init_db, count_users, create_user, get_user_by_username_or_email, update_user_password, update_user_profile


def setup_initial_accounts(force: bool = False):
    """
    Initializes default Admin and Store Manager accounts if no users exist or force=True.
    Passwords are automatically hashed securely using Werkzeug scrypt/pbkdf2.
    """
    init_db()
    existing_count = count_users()

    if existing_count > 0 and not force:
        print(f"Users already exist in database ({existing_count} user(s) found). Skipping default account seeding.")
        return False

    print("Provisioning FoodVault default accounts...")

    # 1. Administrator Account
    admin_user = get_user_by_username_or_email("admin")
    if not admin_user:
        create_user(
            username="admin",
            email="admin@foodvault.local",
            password_hash=generate_password_hash("Admin@FoodVault2026!"),
            full_name="Lead Administrator",
            role="ADMIN",
            avatar_color="#104638"
        )
        print(" -> Created Admin user: 'admin' (Password: Admin@FoodVault2026!)")
    elif force:
        update_user_password(admin_user["id"], generate_password_hash("Admin@FoodVault2026!"))
        update_user_profile(admin_user["id"], "Lead Administrator", "admin@foodvault.local", "#104638")
        print(" -> Reset Admin password and profile for 'admin'")

    # 2. Store Manager Account
    mgr_user = get_user_by_username_or_email("manager")
    if not mgr_user:
        create_user(
            username="manager",
            email="manager@foodvault.local",
            password_hash=generate_password_hash("Manager@FoodVault2026!"),
            full_name="Store Floor Manager",
            role="STORE_MANAGER",
            avatar_color="#20A464"
        )
        print(" -> Created Store Manager user: 'manager' (Password: Manager@FoodVault2026!)")
    elif force:
        update_user_password(mgr_user["id"], generate_password_hash("Manager@FoodVault2026!"))
        update_user_profile(mgr_user["id"], "Store Floor Manager", "manager@foodvault.local", "#20A464")
        print(" -> Reset Store Manager password and profile for 'manager'")

    print("Account provisioning completed successfully!")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="FoodVault User Account Setup")
    parser.add_argument("--username", help="Custom admin username")
    parser.add_argument("--email", help="Custom admin email")
    parser.add_argument("--password", help="Custom admin password")
    parser.add_argument("--fullname", help="Custom admin full name")
    parser.add_argument("--force", action="store_true", help="Force recreate/reset default accounts")

    args = parser.parse_args()

    if args.username and args.password:
        init_db()
        email = args.email or f"{args.username}@foodvault.local"
        fullname = args.fullname or args.username.title()
        pw_hash = generate_password_hash(args.password)
        uid = create_user(args.username, email, pw_hash, fullname, role="ADMIN")
        print(f"Created custom Administrator account #{uid}: {args.username} ({email})")
    else:
        setup_initial_accounts(force=args.force)
