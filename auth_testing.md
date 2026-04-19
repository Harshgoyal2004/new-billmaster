# BillMaster Cloud ERP - Auth Testing Playbook

## Overview
This app uses Emergent Auth (Google OAuth). No password-based credentials exist.
Testing requires creating a manual session token in MongoDB.

## Step 1: Create Test User & Session

```bash
mongosh --eval "
use('test_database');
var userId = 'test-superadmin-' + Date.now();
var sessionToken = 'test_session_' + Date.now();
db.users.insertOne({
  user_id: userId,
  email: 'superadmin@test.com',
  name: 'Super Admin Test',
  picture: '',
  role: 'SUPER_ADMIN',
  is_active: true,
  created_at: new Date().toISOString()
});
db.user_sessions.insertOne({
  user_id: userId,
  session_token: sessionToken,
  expires_at: new Date(Date.now() + 7*24*60*60*1000).toISOString(),
  created_at: new Date().toISOString()
});
print('Session token: ' + sessionToken);
print('User ID: ' + userId);
"
```

## Step 2: Test Backend API

```bash
API_URL=https://logistics-erp-core.preview.emergentagent.com

# Test auth endpoint
curl -X GET "$API_URL/api/auth/me" \
  -H "Authorization: Bearer YOUR_SESSION_TOKEN"

# Test orders endpoint
curl -X GET "$API_URL/api/orders/" \
  -H "Authorization: Bearer YOUR_SESSION_TOKEN"
```

## Step 3: Browser Cookie Testing

```javascript
await page.context.addCookies([{
    "name": "session_token",
    "value": "YOUR_SESSION_TOKEN",
    "domain": "6f50a9fb-e2f3-4378-a453-19d90e6313d8.preview.emergentagent.com",
    "path": "/",
    "httpOnly": true,
    "secure": true,
    "sameSite": "None"
}]);
await page.goto("https://logistics-erp-core.preview.emergentagent.com/dashboard");
```

## Role Checklist
- **SUPER_ADMIN**: Full access, credit checkbox visible, can manage users
- **ADMIN**: Full access, NO credit checkbox, can assign brokers  
- **BROKER**: Only own/assigned orders, NO price/bgn fields

## Success Indicators
- `/api/auth/me` returns user data
- Dashboard loads without redirect to login
- CRUD operations on orders work
- PDF generation returns binary PDF
