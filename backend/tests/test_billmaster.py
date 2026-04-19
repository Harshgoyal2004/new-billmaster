"""BillMaster Cloud ERP - Backend API Tests"""
import pytest
import requests
import os

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://logistics-erp-core.preview.emergentagent.com").rstrip("/")
SUPER_ADMIN_TOKEN = os.environ.get("TEST_SUPER_ADMIN_TOKEN", "test_super_admin_session_123")
BROKER_TOKEN = os.environ.get("TEST_BROKER_TOKEN", "test_broker_session_456")

SA_HEADERS = {"Authorization": f"Bearer {SUPER_ADMIN_TOKEN}"}
BROKER_HEADERS = {"Authorization": f"Bearer {BROKER_TOKEN}"}


class TestHealth:
    """Health check"""

    def test_health(self):
        r = requests.get(f"{BASE_URL}/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


class TestAuth:
    """Auth endpoints"""

    def test_auth_me_superadmin(self):
        r = requests.get(f"{BASE_URL}/api/auth/me", headers=SA_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert data["role"] == "SUPER_ADMIN"
        assert data["email"] == "superadmin@billmaster.test"

    def test_auth_me_broker(self):
        r = requests.get(f"{BASE_URL}/api/auth/me", headers=BROKER_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert data["role"] == "BROKER"

    def test_auth_me_no_token(self):
        r = requests.get(f"{BASE_URL}/api/auth/me")
        assert r.status_code == 401


class TestMasters:
    """Master data endpoints"""

    def test_get_factories(self):
        r = requests.get(f"{BASE_URL}/api/masters/factories", headers=SA_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 1
        factory = data[0]
        assert factory["group_code"] == "BHL"
        assert factory["unit_code"] == "GNG"

    def test_get_parties(self):
        r = requests.get(f"{BASE_URL}/api/masters/parties", headers=SA_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 3

    def test_get_mills(self):
        r = requests.get(f"{BASE_URL}/api/masters/mills", headers=SA_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 3

    def test_get_grades(self):
        r = requests.get(f"{BASE_URL}/api/masters/grades", headers=SA_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 8

    def test_get_self_company(self):
        r = requests.get(f"{BASE_URL}/api/masters/self-company", headers=SA_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert data["short_code"] == "IPS"


class TestLocations:
    """Location endpoints"""

    def test_get_states(self):
        r = requests.get(f"{BASE_URL}/api/locations/states")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 5
        names = [s["name"] for s in data]
        assert "Delhi" in names

    def test_get_districts_by_state(self):
        states_r = requests.get(f"{BASE_URL}/api/locations/states")
        states = states_r.json()
        # Find Delhi
        delhi = next((s for s in states if s["name"] == "Delhi"), None)
        assert delhi is not None, "Delhi state not found"
        
        r = requests.get(f"{BASE_URL}/api/locations/districts?state_id={delhi['state_id']}")
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 5


class TestOrders:
    """Order CRUD and business logic"""

    @pytest.fixture(autouse=True)
    def setup(self):
        # Get factory_id for use in tests
        r = requests.get(f"{BASE_URL}/api/masters/factories", headers=SA_HEADERS)
        factories = r.json()
        self.factory_id = factories[0]["factory_id"] if factories else None

        r2 = requests.get(f"{BASE_URL}/api/masters/parties", headers=SA_HEADERS)
        parties = r2.json()
        self.party_id = parties[0]["party_id"] if parties else None

        r3 = requests.get(f"{BASE_URL}/api/masters/mills", headers=SA_HEADERS)
        mills = r3.json()
        self.mill_id = mills[0]["mill_id"] if mills else None

        self.created_order_ids = []

    def _create_order(self, headers=None):
        if headers is None:
            headers = SA_HEADERS
        payload = {
            "factory_id": self.factory_id,
            "bill_to_name": "TEST_Sharma Constructions",
            "bill_to_address": "B-45 Sector 14 Gurugram",
            "ship_to_name": "TEST_Site Location",
            "ship_to_address": "Gurgaon Site",
            "truck_no": "HR26AK1234",
            "driver_name": "Ramesh Kumar",
            "items": [
                {
                    "mill_id": self.mill_id,
                    "mill_name": "Ambuja Cement",
                    "grade": "M30",
                    "qty_mt": 10.5,
                    "price": 5500.0,
                    "bgn_number": "BGN001"
                }
            ],
            "is_credit": False,
        }
        r = requests.post(f"{BASE_URL}/api/orders/", json=payload, headers=headers)
        return r

    def test_create_draft_order(self):
        r = self._create_order()
        assert r.status_code == 201
        data = r.json()
        assert data["status"] == "DRAFT"
        assert "order_id" in data
        self.created_order_ids.append(data["order_id"])

    def test_finalize_order_generates_do_number(self):
        # Create order first
        r = self._create_order()
        assert r.status_code == 201
        order_id = r.json()["order_id"]
        self.created_order_ids.append(order_id)

        # Finalize
        r2 = requests.post(f"{BASE_URL}/api/orders/{order_id}/finalize", headers=SA_HEADERS)
        assert r2.status_code == 200
        data = r2.json()
        assert data["status"] == "FINAL"
        assert "do_number" in data
        assert data["do_number"] is not None
        # Check format contains IPS
        assert "IPS" in data["do_number"] or "BHL" in data["do_number"]

    def test_get_order_pdf(self):
        # Create + finalize order
        r = self._create_order()
        assert r.status_code == 201
        order_id = r.json()["order_id"]
        self.created_order_ids.append(order_id)

        requests.post(f"{BASE_URL}/api/orders/{order_id}/finalize", headers=SA_HEADERS)

        r3 = requests.get(f"{BASE_URL}/api/orders/{order_id}/pdf", headers=SA_HEADERS)
        assert r3.status_code == 200
        assert r3.headers.get("content-type") == "application/pdf"
        assert len(r3.content) > 100  # Not empty

    def test_cancel_order_soft_delete(self):
        r = self._create_order()
        assert r.status_code == 201
        order_id = r.json()["order_id"]
        self.created_order_ids.append(order_id)

        r2 = requests.post(f"{BASE_URL}/api/orders/{order_id}/cancel", headers=SA_HEADERS)
        assert r2.status_code == 200
        assert r2.json()["status"] == "CANCELLED"

        # Verify order still exists (soft delete)
        r3 = requests.get(f"{BASE_URL}/api/orders/{order_id}", headers=SA_HEADERS)
        assert r3.status_code == 200
        assert r3.json()["status"] == "CANCELLED"

    def test_order_history_after_update(self):
        r = self._create_order()
        assert r.status_code == 201
        order_id = r.json()["order_id"]
        self.created_order_ids.append(order_id)

        # Update order
        update_payload = {"bill_to_name": "Updated Name", "items": []}
        requests.put(f"{BASE_URL}/api/orders/{order_id}", json=update_payload, headers=SA_HEADERS)

        # Get history
        r3 = requests.get(f"{BASE_URL}/api/orders/{order_id}/history", headers=SA_HEADERS)
        assert r3.status_code == 200
        history = r3.json()
        assert len(history) >= 1

    def test_broker_cannot_see_price_bgn(self):
        # Create order as super admin
        r = self._create_order(headers=SA_HEADERS)
        assert r.status_code == 201
        order = r.json()
        order_id = order["order_id"]
        self.created_order_ids.append(order_id)

        # Assign broker to order
        requests.patch(
            f"{BASE_URL}/api/orders/{order_id}/assign",
            json={"broker_id": "test-user-broker"},
            headers=SA_HEADERS,
        )

        # Fetch as broker
        r2 = requests.get(f"{BASE_URL}/api/orders/{order_id}", headers=BROKER_HEADERS)
        assert r2.status_code == 200
        data = r2.json()
        for item in data.get("items", []):
            assert "price" not in item, "Broker should not see price"
            assert "bgn_number" not in item, "Broker should not see bgn_number"

    def test_broker_cannot_finalize_order(self):
        r = self._create_order(headers=SA_HEADERS)
        assert r.status_code == 201
        order_id = r.json()["order_id"]
        self.created_order_ids.append(order_id)

        # Assign to broker
        requests.patch(
            f"{BASE_URL}/api/orders/{order_id}/assign",
            json={"broker_id": "test-user-broker"},
            headers=SA_HEADERS,
        )

        r2 = requests.post(f"{BASE_URL}/api/orders/{order_id}/finalize", headers=BROKER_HEADERS)
        assert r2.status_code == 403


class TestSeedData:
    """Verify seed data correctness"""

    def test_self_company_short_code(self):
        r = requests.get(f"{BASE_URL}/api/masters/self-company", headers=SA_HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert data["short_code"] == "IPS"
        assert "IPS" in data["name"]

    def test_factory_codes(self):
        r = requests.get(f"{BASE_URL}/api/masters/factories", headers=SA_HEADERS)
        assert r.status_code == 200
        factories = r.json()
        factory = next((f for f in factories if f["group_code"] == "BHL"), None)
        assert factory is not None, "Factory with group_code=BHL not found"
        assert factory["unit_code"] == "GNG"
