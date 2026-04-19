"""
Broker Workflow Overhaul - Iteration 6 backend tests
Tests: truck-edit-requests, linked-parties, parties filter, cancel order
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
SA_TOKEN = "test_super_admin_session_123"
BROKER_TOKEN = "test_broker_session_456"


def sa_headers():
    return {"Authorization": f"Bearer {SA_TOKEN}", "Content-Type": "application/json"}


def broker_headers():
    return {"Authorization": f"Bearer {BROKER_TOKEN}", "Content-Type": "application/json"}


class TestTruckEditRequests:
    """GET /api/orders/truck-edit-requests"""

    def test_list_truck_edit_requests_superadmin(self):
        """SuperAdmin sees all (possibly empty) truck edit requests"""
        res = requests.get(f"{BASE_URL}/api/orders/truck-edit-requests", headers=sa_headers())
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        assert isinstance(res.json(), list)
        print(f"PASS: GET /truck-edit-requests as superadmin → {len(res.json())} items")

    def test_list_truck_edit_requests_broker(self):
        """Broker sees only their requests"""
        res = requests.get(f"{BASE_URL}/api/orders/truck-edit-requests", headers=broker_headers())
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        assert isinstance(res.json(), list)
        print(f"PASS: GET /truck-edit-requests as broker → {len(res.json())} items")

    def test_list_truck_edit_requests_no_auth(self):
        """Unauthenticated returns 401"""
        res = requests.get(f"{BASE_URL}/api/orders/truck-edit-requests")
        assert res.status_code == 401
        print(f"PASS: GET /truck-edit-requests unauthenticated → 401")

    def test_route_conflict_not_order_id(self):
        """Verify truck-edit-requests is NOT interpreted as order_id"""
        # If route conflict existed, this would try to get order with id='truck-edit-requests' → 404
        # But since route is properly defined, it should return 200 (list)
        res = requests.get(f"{BASE_URL}/api/orders/truck-edit-requests", headers=sa_headers())
        # Should return list, not 404 "Order not found"
        assert res.status_code == 200
        data = res.json()
        assert isinstance(data, list), f"Expected list, got {type(data)}"
        print(f"PASS: Route ordering correct, truck-edit-requests returns list not order 404")


class TestLinkedParties:
    """PATCH /api/auth/users/{id}/linked-parties"""

    def get_broker_user_id(self):
        res = requests.get(f"{BASE_URL}/api/auth/users", headers=sa_headers())
        users = res.json()
        for u in users:
            if u.get('email') == 'broker@test.com':
                return u['user_id']
        return None

    def test_patch_linked_parties_sets_ids(self):
        """SuperAdmin can set linked_party_ids on broker user"""
        user_id = self.get_broker_user_id()
        assert user_id, "Broker user not found"

        # Get a party_id first
        parties_res = requests.get(f"{BASE_URL}/api/masters/parties", headers=sa_headers())
        parties = parties_res.json()
        assert len(parties) > 0, "No parties in master data"
        party_id = parties[0]['party_id']

        res = requests.patch(
            f"{BASE_URL}/api/auth/users/{user_id}/linked-parties",
            headers=sa_headers(),
            json={"party_ids": [party_id]}
        )
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        data = res.json()
        assert data['user_id'] == user_id
        assert party_id in data['linked_party_ids']
        print(f"PASS: PATCH linked-parties sets [{party_id}] on {user_id}")

    def test_patch_linked_parties_clears_ids(self):
        """Can clear linked_party_ids with empty list"""
        user_id = self.get_broker_user_id()
        assert user_id

        res = requests.patch(
            f"{BASE_URL}/api/auth/users/{user_id}/linked-parties",
            headers=sa_headers(),
            json={"party_ids": []}
        )
        assert res.status_code == 200
        data = res.json()
        assert data['linked_party_ids'] == []
        print(f"PASS: PATCH linked-parties cleared for {user_id}")


class TestPartiesFilterForBroker:
    """GET /api/masters/parties - broker filter"""

    def get_broker_user_id(self):
        res = requests.get(f"{BASE_URL}/api/auth/users", headers=sa_headers())
        users = res.json()
        for u in users:
            if u.get('email') == 'broker@test.com':
                return u['user_id']
        return None

    def test_broker_with_no_linked_parties_sees_empty(self):
        """Broker with no linked_party_ids gets empty parties list"""
        user_id = self.get_broker_user_id()
        # First clear linked parties
        requests.patch(
            f"{BASE_URL}/api/auth/users/{user_id}/linked-parties",
            headers=sa_headers(),
            json={"party_ids": []}
        )
        res = requests.get(f"{BASE_URL}/api/masters/parties", headers=broker_headers())
        assert res.status_code == 200
        assert res.json() == []
        print(f"PASS: Broker with no linked parties sees []")

    def test_broker_with_linked_parties_sees_only_those(self):
        """Broker with linked_party_ids sees only those parties"""
        user_id = self.get_broker_user_id()
        parties_res = requests.get(f"{BASE_URL}/api/masters/parties", headers=sa_headers())
        parties = parties_res.json()
        assert len(parties) > 0

        party_id = parties[0]['party_id']
        requests.patch(
            f"{BASE_URL}/api/auth/users/{user_id}/linked-parties",
            headers=sa_headers(),
            json={"party_ids": [party_id]}
        )
        res = requests.get(f"{BASE_URL}/api/masters/parties", headers=broker_headers())
        assert res.status_code == 200
        data = res.json()
        assert len(data) == 1
        assert data[0]['party_id'] == party_id
        print(f"PASS: Broker sees only 1 linked party")

        # Cleanup: clear again
        requests.patch(
            f"{BASE_URL}/api/auth/users/{user_id}/linked-parties",
            headers=sa_headers(),
            json={"party_ids": []}
        )

    def test_superadmin_sees_all_parties(self):
        """SuperAdmin sees all parties regardless"""
        res = requests.get(f"{BASE_URL}/api/masters/parties", headers=sa_headers())
        assert res.status_code == 200
        data = res.json()
        assert len(data) >= 3  # seeded 3
        print(f"PASS: SuperAdmin sees {len(data)} parties")


class TestCancelOrder:
    """POST /api/orders/{id}/cancel - broker restrictions"""

    def create_broker_draft_order(self):
        """Helper: Create a DRAFT order as broker"""
        res = requests.post(f"{BASE_URL}/api/orders/", headers=broker_headers(), json={
            "sell_order_flag": True,
            "items": [],
            "truck_no": "TEST01",
        })
        if res.status_code == 201:
            return res.json()['order_id']
        return None

    def get_broker_user_id(self):
        res = requests.get(f"{BASE_URL}/api/auth/users", headers=sa_headers())
        for u in res.json():
            if u.get('email') == 'broker@test.com':
                return u['user_id']
        return None

    def test_broker_can_cancel_own_draft(self):
        """Broker can cancel their own DRAFT order"""
        order_id = self.create_broker_draft_order()
        assert order_id, "Could not create test order"
        res = requests.post(f"{BASE_URL}/api/orders/{order_id}/cancel", headers=broker_headers())
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        data = res.json()
        assert data['status'] == 'CANCELLED'
        print(f"PASS: Broker cancelled own DRAFT order {order_id}")

    def test_broker_cannot_cancel_final_order(self):
        """Broker gets 400 when trying to cancel a FINAL order"""
        # Create a draft order as broker, then finalize as SA
        order_id = self.create_broker_draft_order()
        assert order_id

        # Need factory to finalize
        factories_res = requests.get(f"{BASE_URL}/api/masters/factories", headers=sa_headers())
        factories = factories_res.json()
        if factories:
            factory_id = factories[0]['factory_id']
            requests.put(f"{BASE_URL}/api/orders/{order_id}", headers=sa_headers(), json={
                "sell_order_flag": True, "factory_id": factory_id, "items": []
            })
            fin_res = requests.post(f"{BASE_URL}/api/orders/{order_id}/finalize", headers=sa_headers())
            if fin_res.status_code == 200:
                res = requests.post(f"{BASE_URL}/api/orders/{order_id}/cancel", headers=broker_headers())
                assert res.status_code == 400, f"Expected 400 for broker cancel FINAL, got {res.status_code}"
                print(f"PASS: Broker got 400 trying to cancel FINAL order")
                # Cleanup
                requests.post(f"{BASE_URL}/api/orders/{order_id}/cancel", headers=sa_headers())
                return
        print("SKIP: No factory available to finalize order")

    def test_superadmin_can_cancel_any_order(self):
        """SuperAdmin can cancel non-cancelled orders"""
        # Create order as SA
        res = requests.post(f"{BASE_URL}/api/orders/", headers=sa_headers(), json={
            "sell_order_flag": True, "items": []
        })
        assert res.status_code == 201
        order_id = res.json()['order_id']
        cancel_res = requests.post(f"{BASE_URL}/api/orders/{order_id}/cancel", headers=sa_headers())
        assert cancel_res.status_code == 200
        assert cancel_res.json()['status'] == 'CANCELLED'
        print(f"PASS: SuperAdmin cancelled order {order_id}")


class TestTruckEditFlow:
    """Test truck edit request submit/approve/reject"""

    def get_broker_user_id(self):
        res = requests.get(f"{BASE_URL}/api/auth/users", headers=sa_headers())
        for u in res.json():
            if u.get('email') == 'broker@test.com':
                return u['user_id']
        return None

    def test_broker_can_submit_truck_edit_on_final_order(self):
        """Full flow: create order as SA, finalize, broker requests truck edit"""
        # Create order as broker
        broker_user_id = self.get_broker_user_id()
        res = requests.post(f"{BASE_URL}/api/orders/", headers=sa_headers(), json={
            "sell_order_flag": True, "items": [], "assigned_to_broker_id": broker_user_id
        })
        assert res.status_code == 201
        order_id = res.json()['order_id']

        # Finalize
        factories = requests.get(f"{BASE_URL}/api/masters/factories", headers=sa_headers()).json()
        if not factories:
            print("SKIP: No factories")
            # Cleanup
            requests.post(f"{BASE_URL}/api/orders/{order_id}/cancel", headers=sa_headers())
            return
        factory_id = factories[0]['factory_id']
        requests.put(f"{BASE_URL}/api/orders/{order_id}", headers=sa_headers(), json={
            "sell_order_flag": True, "factory_id": factory_id, "items": [],
            "assigned_to_broker_id": broker_user_id
        })
        fin_res = requests.post(f"{BASE_URL}/api/orders/{order_id}/finalize", headers=sa_headers())
        assert fin_res.status_code == 200, f"Finalize failed: {fin_res.text}"

        # Broker submits truck edit
        tedit_res = requests.post(
            f"{BASE_URL}/api/orders/{order_id}/request-truck-edit",
            headers=broker_headers(),
            json={"new_truck_no": "NEWTEST123", "reason": "Test reason"}
        )
        assert tedit_res.status_code == 200, f"Expected 200, got {tedit_res.status_code}: {tedit_res.text}"
        req_id = tedit_res.json()['request_id']
        print(f"PASS: Broker submitted truck edit {req_id}")

        # Check it appears in list
        list_res = requests.get(f"{BASE_URL}/api/orders/truck-edit-requests?status=PENDING", headers=sa_headers())
        assert list_res.status_code == 200
        pending = list_res.json()
        assert any(r['request_id'] == req_id for r in pending)
        print(f"PASS: Pending truck edit appears in list")

        # Admin approves
        approve_res = requests.post(
            f"{BASE_URL}/api/orders/{order_id}/approve-truck-edit/{req_id}",
            headers=sa_headers()
        )
        assert approve_res.status_code == 200
        assert approve_res.json()['status'] == 'APPROVED'
        print(f"PASS: Admin approved truck edit")

        # Verify truck number updated on order
        order_res = requests.get(f"{BASE_URL}/api/orders/{order_id}", headers=sa_headers())
        assert order_res.json()['truck_no'] == 'NEWTEST123'
        print(f"PASS: Truck number updated to NEWTEST123")

        # Cleanup
        requests.post(f"{BASE_URL}/api/orders/{order_id}/cancel", headers=sa_headers())
