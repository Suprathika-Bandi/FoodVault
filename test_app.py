"""
FoodVault Comprehensive Test Suite
Validates authentication, role-based authorization, profile management,
settings, and all existing inventory, shelf-life, and QR features.
"""

import unittest
from datetime import date, timedelta
from app import app
from database import (
    init_db, get_db_connection, add_product, add_batch,
    get_batch_by_id, get_batch_by_number, delete_batch,
    get_all_batches, get_all_products, get_user_by_username_or_email,
    get_user_settings, count_users
)
from shelf_life import (
    calculate_remaining_days, classify_freshness,
    STATUS_FRESH, STATUS_USE_SOON, STATUS_CRITICAL, STATUS_EXPIRED
)
from analytics import (
    get_dashboard_kpis, get_fefo_recommendations,
    get_expiry_alerts, get_food_waste_analytics
)
from seed_data import seed_database
from setup_admin import setup_initial_accounts


class FoodVaultTestSuite(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False

    def setUp(self):
        # Create a fresh client with clean session for each test
        self.client = app.test_client()
        seed_database(force=True)
        setup_initial_accounts(force=True)

    # 1. Unauthenticated users are redirected to login
    def test_01_unauthenticated_redirect_to_login(self):
        response = self.client.get("/", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    # 2. Login page renders FoodVault branding
    def test_02_login_page_renders_branding(self):
        response = self.client.get("/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"FoodVault", response.data)
        self.assertIn(b"A Smart Shelf Life Management System", response.data)
        self.assertIn(b"Welcome Back to FoodVault", response.data)

    # 3. Successful login as Admin
    def test_03_admin_login_success(self):
        response = self.client.post("/login", data={
            "identifier": "admin",
            "password": "Admin@FoodVault2026!"
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Executive Dashboard", response.data)
        self.assertIn(b"Lead Administrator", response.data)

    # 4. Successful login as Store Manager
    def test_04_store_manager_login_success(self):
        response = self.client.post("/login", data={
            "identifier": "manager",
            "password": "Manager@FoodVault2026!"
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Store Floor Manager", response.data)

    # 5. Invalid credentials rejection
    def test_05_invalid_credentials_rejected(self):
        response = self.client.post("/login", data={
            "identifier": "admin",
            "password": "WrongPassword123!"
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Invalid credentials", response.data)

    # 6. Logout ends session securely
    def test_06_logout_clears_session(self):
        # First login
        self.client.post("/login", data={"identifier": "admin", "password": "Admin@FoodVault2026!"})
        # Then logout
        logout_res = self.client.get("/logout", follow_redirects=True)
        self.assertIn(b"You have been signed out successfully", logout_res.data)
        # Verify protected page is redirected
        dash_res = self.client.get("/", follow_redirects=False)
        self.assertEqual(dash_res.status_code, 302)

    # 7. Role restriction: Store Manager cannot access /users
    def test_07_store_manager_blocked_from_user_management(self):
        with self.client:
            self.client.post("/login", data={"identifier": "manager", "password": "Manager@FoodVault2026!"})
            response = self.client.get("/users", follow_redirects=True)
            self.assertIn(b"Access Restricted", response.data)

    # 8. Role restriction: Admin can access /users
    def test_08_admin_can_access_user_management(self):
        with self.client:
            self.client.post("/login", data={"identifier": "admin", "password": "Admin@FoodVault2026!"})
            response = self.client.get("/users", follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"User Directory", response.data)

    # 9. Admin can create a new user account
    def test_09_admin_create_new_user(self):
        with self.client:
            self.client.post("/login", data={"identifier": "admin", "password": "Admin@FoodVault2026!"})
            response = self.client.post("/users/create", data={
                "full_name": "Test Floor Lead",
                "username": "testlead",
                "email": "lead@foodvault.local",
                "role": "STORE_MANAGER",
                "password": "TestPassword2026!"
            }, follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            user = get_user_by_username_or_email("testlead")
            self.assertIsNotNone(user)
            self.assertEqual(user["role"], "STORE_MANAGER")

    # 10. Profile viewing and update
    def test_10_profile_view_and_update(self):
        with self.client:
            self.client.post("/login", data={"identifier": "admin", "password": "Admin@FoodVault2026!"})
            # View profile
            resp = self.client.get("/profile")
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b"Lead Administrator", resp.data)

            # Update profile info
            update_resp = self.client.post("/profile", data={
                "action": "update_info",
                "full_name": "Senior Admin Lead",
                "email": "senioradmin@foodvault.local",
                "avatar_color": "#104638"
            }, follow_redirects=True)
            self.assertIn(b"Profile information updated successfully", update_resp.data)

    # 11. Profile password change with verification
    def test_11_profile_change_password(self):
        with self.client:
            self.client.post("/login", data={"identifier": "admin", "password": "Admin@FoodVault2026!"})
            # Test wrong current password
            fail_resp = self.client.post("/profile", data={
                "action": "change_password",
                "current_password": "WrongCurrentPassword!",
                "new_password": "NewAdminPass2026!",
                "confirm_password": "NewAdminPass2026!"
            }, follow_redirects=True)
            self.assertIn(b"Current password verification failed", fail_resp.data)

            # Test valid password change
            succ_resp = self.client.post("/profile", data={
                "action": "change_password",
                "current_password": "Admin@FoodVault2026!",
                "new_password": "NewAdminPass2026!",
                "confirm_password": "NewAdminPass2026!"
            }, follow_redirects=True)
            self.assertIn(b"Your password has been changed successfully", succ_resp.data)

    # 12. Settings viewing and saving
    def test_12_settings_view_and_save(self):
        with self.client:
            self.client.post("/login", data={"identifier": "admin", "password": "Admin@FoodVault2026!"})
            resp = self.client.get("/settings")
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b"Application Preferences", resp.data)

            # Save settings
            save_resp = self.client.post("/settings", data={
                "theme": "light",
                "date_format": "DD/MM/YYYY",
                "alert_days_threshold": "10",
                "email_notifications": "1",
                "in_app_alerts": "1"
            }, follow_redirects=True)
            self.assertIn(b"Application preferences saved successfully", save_resp.data)

    # 13. Public QR batch inspection page is accessible WITHOUT login
    def test_13_public_qr_accessible_without_login(self):
        response = self.client.get("/public/batch/MLK-2611-A")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"FoodVault Smart Packaging", response.data)
        self.assertIn(b"MLK-2611-A", response.data)
        # Confirms NO admin controls exist on public page
        self.assertNotIn(b"delete_batch", response.data)
        self.assertNotIn(b"Delete Batch", response.data)

    # 14. Existing Feature: Product and Batch Registration
    def test_14_register_product_and_batch(self):
        with self.client:
            self.client.post("/login", data={"identifier": "admin", "password": "Admin@FoodVault2026!"})
            today = date.today()
            exp_date = (today + timedelta(days=15)).isoformat()
            pkg_date = today.isoformat()

            response = self.client.post("/add-product", data={
                "registration_mode": "new_product",
                "product_name": "Test Honeycomb Crunch 500g",
                "category": "Packaged Foods",
                "storage_type": "Dry Storage",
                "description": "Organic honey cereal.",
                "batch_number": "TST-HNY-001",
                "quantity": "25",
                "packaging_date": pkg_date,
                "expiry_date": exp_date,
                "storage_condition": "Normal",
                "storage_notes": "Dry pantry shelf"
            }, follow_redirects=True)

            self.assertEqual(response.status_code, 200)
            batch = get_batch_by_number("TST-HNY-001")
            self.assertIsNotNone(batch)
            self.assertEqual(batch["product_name"], "Test Honeycomb Crunch 500g")

    # 15. Existing Feature: Shelf-life calculation & classification
    def test_15_shelf_life_rules(self):
        self.assertEqual(classify_freshness(5), STATUS_FRESH)
        self.assertEqual(classify_freshness(3), STATUS_USE_SOON)
        self.assertEqual(classify_freshness(1), STATUS_CRITICAL)
        self.assertEqual(classify_freshness(0), STATUS_CRITICAL) # Today is CRITICAL, not EXPIRED
        self.assertEqual(classify_freshness(-1), STATUS_EXPIRED)

    # 16. Existing Feature: FEFO recommendations & dispatch
    def test_16_fefo_recommendations(self):
        today = date.today()
        fefo = get_fefo_recommendations(today)
        self.assertGreater(len(fefo), 0)
        for prod in fefo:
            batches = prod["batches"]
            if len(batches) > 1:
                for i in range(len(batches) - 1):
                    self.assertLessEqual(batches[i]["expiry_date"], batches[i+1]["expiry_date"])

    # 17. Existing Feature: Dashboard statistics & Charts API
    def test_17_dashboard_stats_and_charts(self):
        with self.client:
            self.client.post("/login", data={"identifier": "admin", "password": "Admin@FoodVault2026!"})
            chart_res = self.client.get("/api/charts")
            self.assertEqual(chart_res.status_code, 200)
            data = chart_res.get_json()
            self.assertIn("categories", data)
            self.assertIn("freshness", data)
            self.assertIn("monthly_trends", data)


if __name__ == "__main__":
    unittest.main()
