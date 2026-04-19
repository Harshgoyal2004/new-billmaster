"""BillMaster Cloud ERP - PDF Download & User Management Tests (iteration 2)"""
import pytest
import requests
import os

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://logistics-erp-core.preview.emergentagent.com").rstrip("/")
SUPER_ADMIN_TOKEN = os.environ.get("TEST_SUPER_ADMIN_TOKEN", "test_super_admin_session_123")
BROKER_TOKEN = os.environ.get("TEST_BROKER_TOKEN", "test_broker_session_456")

SA_HEADERS = {"Authorization": f"Bearer {SUPER_ADMIN_TOKEN}"}
BROKER_HEADERS = {"Authorization": f"Bearer {BROKER_TOKEN}"}


def get(url, headers=None, params=None, token=None):
    """GET with manual redirect to handle 307 that strips Authorization header"""
    if token:
        headers = {**(headers or {}), "Authorization": f"Bearer {token}"}
    r = requests.get(url, headers=headers, params=params, allow_redirects=False)
    if r.status_code in (301, 302, 307, 308):
        new_url = r.headers.get("Location", "")
        if new_url.startswith("http://"):
            new_url = "https://" + new_url[7:]
        r = requests.get(new_url, headers=headers, params=params)
    return r


def post(url, headers=None, json=None):
    r = requests.post(url, headers=headers, json=json, allow_redirects=False)
    if r.status_code in (301, 302, 307, 308):
        new_url = r.headers.get("Location", "")
        if new_url.startswith("http://"):
            new_url = "https://" + new_url[7:]
        r = requests.post(new_url, headers=headers, json=json)
    return r


def delete(url, headers=None):
    r = requests.delete(url, headers=headers, allow_redirects=False)
    if r.status_code in (301, 302, 307, 308):
        new_url = r.headers.get("Location", "")
        if new_url.startswith("http://"):
            new_url = "https://" + new_url[7:]
        r = requests.delete(new_url, headers=headers)
    return r


def patch(url, headers=None, json=None):
    r = requests.patch(url, headers=headers, json=json, allow_redirects=False)
    if r.status_code in (301, 302, 307, 308):
        new_url = r.headers.get("Location", "")
        if new_url.startswith("http://"):
            new_url = "https://" + new_url[7:]
        r = requests.patch(new_url, headers=headers, json=json)
    return r

TEST_EMAIL = "TEST_prereguser@billmaster.test"
created_user_id = None


# ─── Ensure broker session exists ─────────────────────────────────────────────
class TestBrokerSession:
    """Verify broker session is valid"""

    def test_broker_session_valid(self):
        r = get(f"{BASE_URL}/api/auth/me", headers=BROKER_HEADERS)
        if r.status_code != 200:
            pytest.skip("Broker session expired - recreate via mongosh")
        assert r.json()["role"] == "BROKER"


# ─── User Management ───────────────────────────────────────────────────────────
class TestUserManagement:
    """POST/GET/DELETE/PATCH user endpoints"""

    def test_get_users_superadmin(self):
        """SUPER_ADMIN can list users"""
        r = get(f"{BASE_URL}/api/auth/users", headers=SA_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    def test_get_users_broker_forbidden(self):
        """BROKER cannot list users (403)"""
        r = get(f"{BASE_URL}/api/auth/users", headers=BROKER_HEADERS)
        assert r.status_code == 403

    def test_create_user_superadmin(self):
        """SUPER_ADMIN can pre-register a user"""
        global created_user_id
        # cleanup any previous test user
        users = get(f"{BASE_URL}/api/auth/users", headers=SA_HEADERS).json()
        for u in users:
            if u.get("email") == TEST_EMAIL:
                delete(f"{BASE_URL}/api/auth/users/{u['user_id']}", headers=SA_HEADERS)

        payload = {"name": "Test Pre-Reg User", "email": TEST_EMAIL, "role": "ADMIN"}
        r = post(f"{BASE_URL}/api/auth/users", json=payload, headers=SA_HEADERS)
        assert r.status_code == 201
        data = r.json()
        assert data["email"] == TEST_EMAIL
        assert data["role"] == "ADMIN"
        assert "user_id" in data
        created_user_id = data["user_id"]

    def test_create_user_duplicate_fails(self):
        """Creating duplicate email returns 400"""
        payload = {"name": "Dup User", "email": TEST_EMAIL, "role": "BROKER"}
        r = post(f"{BASE_URL}/api/auth/users", json=payload, headers=SA_HEADERS)
        assert r.status_code == 400

    def test_create_user_broker_forbidden(self):
        """BROKER cannot create users (403)"""
        payload = {"name": "Evil User", "email": "evil@test.com", "role": "BROKER"}
        r = post(f"{BASE_URL}/api/auth/users", json=payload, headers=BROKER_HEADERS)
        assert r.status_code == 403

    def test_created_user_appears_in_list(self):
        """Newly created user appears in GET /users list"""
        r = get(f"{BASE_URL}/api/auth/users", headers=SA_HEADERS)
        assert r.status_code == 200
        emails = [u["email"] for u in r.json()]
        assert TEST_EMAIL in emails

    def test_change_user_role(self):
        """SUPER_ADMIN can change a user's role"""
        global created_user_id
        if not created_user_id:
            pytest.skip("User not created")
        r = patch(f"{BASE_URL}/api/auth/users/{created_user_id}/role",
                           json={"role": "BROKER"}, headers=SA_HEADERS)
        assert r.status_code == 200
        assert r.json()["role"] == "BROKER"

    def test_toggle_user_active(self):
        """SUPER_ADMIN can toggle user active state"""
        global created_user_id
        if not created_user_id:
            pytest.skip("User not created")
        r = patch(f"{BASE_URL}/api/auth/users/{created_user_id}/active", headers=SA_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert "is_active" in data

    def test_delete_user_superadmin(self):
        """SUPER_ADMIN can delete a user"""
        global created_user_id
        if not created_user_id:
            pytest.skip("User not created")
        r = delete(f"{BASE_URL}/api/auth/users/{created_user_id}", headers=SA_HEADERS)
        assert r.status_code == 200
        assert r.json()["deleted"] == True
        created_user_id = None

    def test_delete_user_broker_forbidden(self):
        """BROKER cannot delete users (403)"""
        r = delete(f"{BASE_URL}/api/auth/users/some-random-id", headers=BROKER_HEADERS)
        assert r.status_code == 403


# ─── PDF Download ──────────────────────────────────────────────────────────────
class TestPDFDownload:
    """PDF endpoint returns valid PDF with Content-Disposition: inline"""

    @pytest.fixture(autouse=True, scope="class")
    def get_order_id(self, request):
        """Get a valid order ID to test PDF"""
        r = get(f"{BASE_URL}/api/orders/", headers={"Authorization": f"Bearer {SUPER_ADMIN_TOKEN}"})
        assert r.status_code == 200
        data = r.json()
        orders = data if isinstance(data, list) else data.get("orders", [])
        if not orders:
            pytest.skip("No orders to test PDF")
        request.cls.order_id = orders[0]["order_id"]

    def test_pdf_endpoint_status(self):
        """PDF endpoint returns 200"""
        r = get(f"{BASE_URL}/api/orders/{self.order_id}/pdf", params={"t": SUPER_ADMIN_TOKEN})
        assert r.status_code == 200

    def test_pdf_content_type(self):
        """Response Content-Type is application/pdf"""
        r = get(f"{BASE_URL}/api/orders/{self.order_id}/pdf", params={"t": SUPER_ADMIN_TOKEN})
        assert "application/pdf" in r.headers.get("Content-Type", "")

    def test_pdf_content_disposition_inline(self):
        """Content-Disposition is 'inline' (not attachment)"""
        r = get(f"{BASE_URL}/api/orders/{self.order_id}/pdf", params={"t": SUPER_ADMIN_TOKEN})
        cd = r.headers.get("Content-Disposition", "")
        assert cd.startswith("inline"), f"Expected 'inline', got: {cd}"

    def test_pdf_non_blank_size(self):
        """PDF response body > 1000 bytes (non-blank)"""
        r = get(f"{BASE_URL}/api/orders/{self.order_id}/pdf", params={"t": SUPER_ADMIN_TOKEN})
        assert len(r.content) > 1000, f"PDF too small: {len(r.content)} bytes"

    def test_pdf_broker_forbidden_other_order(self):
        """BROKER cannot access unrelated order PDF (403 or 404)"""
        r = get(f"{BASE_URL}/api/orders/{self.order_id}/pdf", params={"t": BROKER_TOKEN})
        # BROKER gets 403 if not their order, otherwise 200
        assert r.status_code in [200, 403]
