"""
Iteration 4 tests: PDF viewer modal, PDF endpoint, auth login, user management
"""
import pytest
import requests
import os

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
SUPER_ADMIN_TOKEN = os.environ.get("TEST_SUPER_ADMIN_TOKEN", "test_super_admin_session_123")
HEADERS = {"Authorization": f"Bearer {SUPER_ADMIN_TOKEN}", "Content-Type": "application/json"}


def get_finalized_order_id():
    """Get first FINAL order with do_number."""
    r = requests.get(f"{BASE_URL}/api/orders/?status=FINAL&limit=5", headers=HEADERS)
    if r.status_code == 200:
        orders = r.json().get("orders", [])
        for o in orders:
            if o.get("do_number"):
                return o["order_id"], o["do_number"]
    return None, None


# ─── PDF Endpoint Tests ────────────────────────────────────────────────────────

class TestPDFEndpoint:
    """Tests for GET /orders/{id}/pdf"""

    def test_pdf_returns_200_for_finalized_order(self):
        order_id, do_number = get_finalized_order_id()
        if not order_id:
            pytest.skip("No finalized order found")
        r = requests.get(f"{BASE_URL}/api/orders/{order_id}/pdf",
                         params={"t": SUPER_ADMIN_TOKEN})
        assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text[:200]}"

    def test_pdf_content_type_is_application_pdf(self):
        order_id, _ = get_finalized_order_id()
        if not order_id:
            pytest.skip("No finalized order found")
        r = requests.get(f"{BASE_URL}/api/orders/{order_id}/pdf",
                         params={"t": SUPER_ADMIN_TOKEN})
        assert "application/pdf" in r.headers.get("content-type", "")

    def test_pdf_size_greater_than_1000_bytes(self):
        order_id, _ = get_finalized_order_id()
        if not order_id:
            pytest.skip("No finalized order found")
        r = requests.get(f"{BASE_URL}/api/orders/{order_id}/pdf",
                         params={"t": SUPER_ADMIN_TOKEN})
        assert len(r.content) > 1000, f"PDF too small: {len(r.content)} bytes"

    def test_pdf_content_disposition_inline(self):
        order_id, _ = get_finalized_order_id()
        if not order_id:
            pytest.skip("No finalized order found")
        r = requests.get(f"{BASE_URL}/api/orders/{order_id}/pdf",
                         params={"t": SUPER_ADMIN_TOKEN})
        cd = r.headers.get("content-disposition", "")
        assert "inline" in cd, f"Content-Disposition not inline: {cd}"

    def test_pdf_starts_with_pdf_magic_bytes(self):
        order_id, _ = get_finalized_order_id()
        if not order_id:
            pytest.skip("No finalized order found")
        r = requests.get(f"{BASE_URL}/api/orders/{order_id}/pdf",
                         params={"t": SUPER_ADMIN_TOKEN})
        assert r.content[:4] == b"%PDF", "Response doesn't start with PDF magic bytes"

    def test_pdf_401_without_token(self):
        order_id, _ = get_finalized_order_id()
        if not order_id:
            pytest.skip("No finalized order found")
        r = requests.get(f"{BASE_URL}/api/orders/{order_id}/pdf")
        assert r.status_code in [401, 403]

    def test_pdf_404_for_nonexistent_order(self):
        r = requests.get(f"{BASE_URL}/api/orders/nonexistent_order_xyz/pdf",
                         params={"t": SUPER_ADMIN_TOKEN})
        assert r.status_code == 404


# ─── Auth Tests ────────────────────────────────────────────────────────────────

class TestAuthLogin:
    """Tests for POST /auth/login"""

    TEST_EMAIL = "pdftest_iter4@x.com"
    TEST_PASSWORD = "Test1234"
    created_user_id = None

    @classmethod
    def setup_class(cls):
        """Create test user."""
        r = requests.post(f"{BASE_URL}/api/auth/users",
                          headers=HEADERS,
                          json={"email": cls.TEST_EMAIL, "name": "PDF Test Iter4",
                                "role": "BROKER", "password": cls.TEST_PASSWORD})
        if r.status_code in [200, 201]:
            cls.created_user_id = r.json().get("user_id")

    @classmethod
    def teardown_class(cls):
        """Remove test user."""
        if cls.created_user_id:
            requests.delete(f"{BASE_URL}/api/auth/users/{cls.created_user_id}", headers=HEADERS)

    def test_login_returns_session_token(self):
        r = requests.post(f"{BASE_URL}/api/auth/login",
                          json={"email": self.TEST_EMAIL, "password": self.TEST_PASSWORD})
        assert r.status_code == 200, f"Login failed: {r.text}"
        data = r.json()
        assert "session_token" in data
        assert isinstance(data["session_token"], str)
        assert len(data["session_token"]) > 0

    def test_login_returns_user_info(self):
        r = requests.post(f"{BASE_URL}/api/auth/login",
                          json={"email": self.TEST_EMAIL, "password": self.TEST_PASSWORD})
        assert r.status_code == 200
        data = r.json()
        assert data.get("user", {}).get("email") == self.TEST_EMAIL

    def test_login_invalid_password_returns_401(self):
        r = requests.post(f"{BASE_URL}/api/auth/login",
                          json={"email": self.TEST_EMAIL, "password": "WrongPass!"})
        assert r.status_code in [401, 400]

    def test_login_nonexistent_user_returns_error(self):
        r = requests.post(f"{BASE_URL}/api/auth/login",
                          json={"email": "nobody@nowhere.com", "password": "Test1234"})
        assert r.status_code in [401, 404, 400]


# ─── User Management Tests ─────────────────────────────────────────────────────

class TestUserManagement:
    """Tests for POST/DELETE /auth/users"""

    def test_create_user_and_delete(self):
        email = "TEST_usermgmt_iter4@x.com"
        r = requests.post(f"{BASE_URL}/api/auth/users",
                          headers=HEADERS,
                          json={"email": email, "name": "Test User Mgmt",
                                "role": "BROKER", "password": "Test1234"})
        assert r.status_code in [200, 201], f"Create failed: {r.text}"
        user = r.json()
        assert user.get("email") == email.lower()
        assert "user_id" in user
        # Verify no password_hash in response
        assert "password_hash" not in user

        uid = user["user_id"]
        # Delete
        rd = requests.delete(f"{BASE_URL}/api/auth/users/{uid}", headers=HEADERS)
        assert rd.status_code in [200, 204], f"Delete failed: {rd.text}"

    def test_create_duplicate_user_fails(self):
        email = "TEST_dupuser_iter4@x.com"
        r1 = requests.post(f"{BASE_URL}/api/auth/users",
                           headers=HEADERS,
                           json={"email": email, "name": "Dup1", "role": "BROKER", "password": "Test1234"})
        assert r1.status_code in [200, 201]
        uid = r1.json().get("user_id")

        r2 = requests.post(f"{BASE_URL}/api/auth/users",
                           headers=HEADERS,
                           json={"email": email, "name": "Dup2", "role": "BROKER", "password": "Test1234"})
        assert r2.status_code in [400, 409, 422]

        # Cleanup
        if uid:
            requests.delete(f"{BASE_URL}/api/auth/users/{uid}", headers=HEADERS)
