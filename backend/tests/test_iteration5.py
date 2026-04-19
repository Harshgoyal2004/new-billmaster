"""Iteration 5 backend tests: PDF endpoint, auth, orders, billing form party save"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
TOKEN = 'test_super_admin_session_123'
HEADERS = {'Authorization': f'Bearer {TOKEN}', 'Content-Type': 'application/json'}


def test_health():
    r = requests.get(f'{BASE_URL}/api/health', timeout=10)
    assert r.status_code == 200, f"Health check failed: {r.text}"
    print("Health check OK")


def test_login_email_password():
    """Test email+password login"""
    # First create a temp user
    r = requests.post(f'{BASE_URL}/api/auth/users', headers=HEADERS,
                      json={'email': 'TEST_iter5_login@x.com', 'name': 'Iter5 Login', 'role': 'BROKER', 'password': 'Test1234'})
    assert r.status_code in [200, 201], f"Create user failed: {r.text}"
    r2 = requests.post(f'{BASE_URL}/api/auth/login', json={'email': 'TEST_iter5_login@x.com', 'password': 'Test1234'})
    assert r2.status_code == 200, f"Login failed: {r2.text}"
    data = r2.json()
    assert 'session_token' in data or 'token' in data
    print("Email/password login OK")


def test_dashboard_orders():
    """Orders list for dashboard"""
    r = requests.get(f'{BASE_URL}/api/orders/', headers=HEADERS, timeout=10)
    assert r.status_code == 200, f"Orders list failed: {r.text}"
    data = r.json()
    # API returns {orders: [...], total: N}
    orders = data.get('orders', data) if isinstance(data, dict) else data
    assert isinstance(orders, list)
    print(f"Orders list OK: {len(orders)} orders")
    return orders


def test_pdf_endpoint_on_final_order():
    """Find a FINAL order and test PDF endpoint"""
    r = requests.get(f'{BASE_URL}/api/orders/', headers=HEADERS, timeout=10)
    assert r.status_code == 200
    data = r.json()
    orders = data.get('orders', data) if isinstance(data, dict) else data
    final_orders = [o for o in orders if o.get('status') == 'FINAL']
    if not final_orders:
        pytest.skip("No FINAL orders available for PDF test")
    order_id = final_orders[0]['order_id']
    pdf_r = requests.get(f'{BASE_URL}/api/orders/{order_id}/pdf', headers=HEADERS, timeout=15)
    assert pdf_r.status_code == 200, f"PDF failed: {pdf_r.text[:200]}"
    assert pdf_r.headers.get('content-type', '').startswith('application/pdf')
    assert len(pdf_r.content) > 1000, "PDF too small"
    print(f"PDF endpoint OK for order {order_id}, size={len(pdf_r.content)}")


def test_create_order_end_to_end():
    """Create a new draft order and verify persistence"""
    # Get a factory
    factories = requests.get(f'{BASE_URL}/api/masters/factories', headers=HEADERS).json()
    mills = requests.get(f'{BASE_URL}/api/masters/mills', headers=HEADERS).json()
    assert factories, "No factories available"
    assert mills, "No mills available"
    factory_id = factories[0]['factory_id']
    mill_id = mills[0]['mill_id']
    payload = {
        'sell_order_flag': True,
        'is_credit': False,
        'factory_id': factory_id,
        'bill_to_name': 'TEST_Iter5 Party',
        'bill_to_address': '123 Test Street',
        'bill_to_gst': '',
        'ship_to_name': 'TEST_Iter5 Party',
        'ship_to_address': '123 Test Street',
        'ship_to_gst': '',
        'items': [{'mill_id': mill_id, 'mill_name': mills[0]['name'], 'quantity': 5, 'bgn_number': 'BGN001'}]
    }
    r = requests.post(f'{BASE_URL}/api/orders/', headers=HEADERS, json=payload, timeout=10)
    assert r.status_code in [200, 201], f"Create order failed: {r.text}"
    data = r.json()
    assert 'order_id' in data
    order_id = data['order_id']
    # Verify persistence
    r2 = requests.get(f'{BASE_URL}/api/orders/{order_id}', headers=HEADERS)
    assert r2.status_code == 200
    assert r2.json()['bill_to_name'] == 'TEST_Iter5 Party'
    print(f"Order created and persisted OK: {order_id}")
    # Cleanup
    requests.delete(f'{BASE_URL}/api/orders/{order_id}', headers=HEADERS)


def test_party_save_api():
    """Test party creation API (used by Save to parties btn)"""
    r = requests.post(f'{BASE_URL}/api/masters/parties', headers=HEADERS,
                      json={'name': 'TEST_Iter5_Party_Save', 'address': '456 Test Ave', 'gst': ''})
    assert r.status_code in [200, 201], f"Party create failed: {r.text}"
    data = r.json()
    assert 'party_id' in data
    assert data['name'] == 'TEST_Iter5_Party_Save'
    print(f"Party save OK: {data['party_id']}")
    # Cleanup
    requests.delete(f'{BASE_URL}/api/masters/parties/{data["party_id"]}', headers=HEADERS)
