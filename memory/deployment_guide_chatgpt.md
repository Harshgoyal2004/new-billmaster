# BillMaster Cloud ERP — Self-Deployment Guide
# Copy everything below this line and paste it to ChatGPT

---

## CONTEXT FOR CHATGPT

I have a full-stack web application called **BillMaster Cloud ERP** — a logistics Delivery Order (DO) management system. I need to deploy it on:
- **Frontend** → Vercel
- **Backend (API)** → Render (Web Service)
- **Database** → MongoDB Atlas

The app is already built and pushed to GitHub. Here is the complete technical context.

---

## TECH STACK

| Layer | Technology |
|---|---|
| Frontend | React 18 (Create React App + CRACO), Tailwind CSS, React Router |
| Backend | Python 3.11, FastAPI, Uvicorn, Motor (async MongoDB) |
| Database | MongoDB |
| PDF Engine | ReportLab |
| Auth | JWT Bearer tokens (email+password only) |

---

## REPOSITORY STRUCTURE

```
/
├── frontend/           ← React app (deploy on Vercel)
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── .env            ← REACT_APP_BACKEND_URL needed
├── backend/            ← FastAPI app (deploy on Render)
│   ├── server.py       ← entry point
│   ├── requirements.txt
│   └── .env            ← MONGO_URL, DB_NAME, CORS_ORIGINS needed
└── README.md
```

---

## STEP 1 — MongoDB Atlas Setup

1. Go to https://cloud.mongodb.com and create a free account
2. Create a new Project → Create a Cluster (choose **M0 Free tier**)
3. Choose your cloud provider and region closest to you
4. Once cluster is created, click **"Connect"**
5. Choose **"Connect your application"**
6. Driver: Python | Version: 3.6 or later
7. Copy the connection string — it looks like:
   `mongodb+srv://<username>:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority`
8. Replace `<username>` and `<password>` with your database user credentials
   - Create a DB user under **Database Access** → Add New Database User
   - Set username + password (save these!)
9. Under **Network Access** → Add IP Address → Click **"Allow Access from Anywhere"** (0.0.0.0/0)
   - ⚠️ For production later, restrict to Render's IP ranges
10. Your final MONGO_URL will be:
    `mongodb+srv://youruser:yourpassword@cluster0.xxxxx.mongodb.net/billmaster?retryWrites=true&w=majority`
    Note: the database name `billmaster` at the end is what the `DB_NAME` env var will be set to separately.

---

## STEP 2 — Deploy Backend on Render

### 2a. Go to https://render.com → New → Web Service

- Connect your GitHub repo
- **Root Directory**: `backend`
- **Environment**: Python 3
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn server:app --host 0.0.0.0 --port 10000`
  (Render assigns port 10000 by default for web services)

### 2b. Set Environment Variables on Render

Add these in the Render dashboard under **Environment**:

```
MONGO_URL = mongodb+srv://youruser:yourpassword@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
DB_NAME = billmaster
CORS_ORIGINS = https://your-app.vercel.app
JWT_SECRET = (generate a random 32-char string, e.g. run: python3 -c "import secrets; print(secrets.token_hex(32))")
GMAIL_USER = (optional — your Gmail address for email notifications)
GMAIL_APP_PASSWORD = (optional — Gmail App Password, not regular password)
```

⚠️ **CORS_ORIGINS** must be the exact URL of your Vercel frontend (including https://, no trailing slash).
You can add multiple URLs comma-separated: `https://your-app.vercel.app,https://yourdomain.com`

### 2c. Important: server.py port binding

The `server.py` file reads `CORS_ORIGINS` from environment. The CORS middleware is already configured to read from `CORS_ORIGINS` env variable.

### 2d. After deploy, your backend URL will be:
`https://billmaster-api.onrender.com` (or whatever Render assigns)
Save this URL — you need it for Vercel.

---

## STEP 3 — Deploy Frontend on Vercel

### 3a. Go to https://vercel.com → Add New Project → Import your GitHub repo

- **Framework Preset**: Create React App
- **Root Directory**: `frontend`
- **Build Command**: `yarn build` (or `npm run build`)
- **Output Directory**: `build`
- **Install Command**: `yarn install`

### 3b. Set Environment Variables on Vercel

```
REACT_APP_BACKEND_URL = https://billmaster-api.onrender.com
```

⚠️ This must be your Render backend URL (no trailing slash).
⚠️ In React (Create React App), only variables starting with `REACT_APP_` are available in the browser.

### 3c. Deploy → Vercel will give you a URL like `https://billmaster.vercel.app`

---

## STEP 4 — Update CORS on Render

After getting your Vercel URL:
1. Go to Render → your backend service → Environment
2. Update `CORS_ORIGINS` to your actual Vercel URL:
   `https://billmaster.vercel.app`
3. Render will auto-redeploy

---

## STEP 5 — First Login & Admin Setup

The app uses **email + password** authentication only.

**First user registration creates a SUPER_ADMIN automatically.**

To create your first admin:
```bash
curl -X POST https://billmaster-api.onrender.com/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@yourcompany.com", "password": "yourpassword", "name": "Your Name"}'
```

The first account registered is automatically given **SUPER_ADMIN** role.
Subsequent registrations get BROKER role by default (role can be changed by SUPER_ADMIN).

---

## STEP 6 — Verify Everything Works

### Test backend health:
```bash
curl https://billmaster-api.onrender.com/api/health
# Expected: {"status": "ok"}
```

### Test login:
```bash
curl -X POST https://billmaster-api.onrender.com/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@yourcompany.com", "password": "yourpassword"}'
# Expected: {"session_token": "...", "user": {...}}
```

---

## ENVIRONMENT VARIABLES REFERENCE

### Backend (.env / Render Environment):

| Variable | Required | Description | Example |
|---|---|---|---|
| `MONGO_URL` | ✅ Yes | MongoDB Atlas connection string | `mongodb+srv://user:pass@cluster.mongodb.net/` |
| `DB_NAME` | ✅ Yes | Database name | `billmaster` |
| `CORS_ORIGINS` | ✅ Yes | Comma-separated list of allowed frontend URLs | `https://billmaster.vercel.app` |
| `JWT_SECRET` | ✅ Yes | Secret key for JWT signing | Any 32+ char random string |
| `GMAIL_USER` | ❌ Optional | Gmail for email notifications | `you@gmail.com` |
| `GMAIL_APP_PASSWORD` | ❌ Optional | Gmail App Password (not regular password) | 16-char app password |

### Frontend (.env / Vercel Environment):

| Variable | Required | Description | Example |
|---|---|---|---|
| `REACT_APP_BACKEND_URL` | ✅ Yes | Full URL of your Render backend | `https://billmaster-api.onrender.com` |

---

## COMMON ISSUES & FIXES

### Issue: "CORS error" on frontend
**Fix**: Make sure `CORS_ORIGINS` on Render exactly matches your Vercel URL (no trailing slash, exact https).

### Issue: "Cannot connect to MongoDB"
**Fix**: Check that MongoDB Atlas Network Access has 0.0.0.0/0 allowed. Check your MONGO_URL has correct username/password.

### Issue: Frontend shows blank page
**Fix**: Check browser console. Usually means `REACT_APP_BACKEND_URL` is wrong or the Render backend is sleeping (free tier sleeps after 15 min of inactivity).

### Issue: Render backend slow first load
**Explanation**: Render free tier spins down after 15 min. First request wakes it up — takes ~30 seconds. Upgrade to paid tier ($7/mo) to avoid this.

### Issue: PDF generation fails on Render
**Fix**: ReportLab needs no special setup. If fonts are missing, check that `reportlab` is in requirements.txt (it is).

### Issue: JWT_SECRET not set — auth fails
**Fix**: Add JWT_SECRET to Render environment. Generate with:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

## KEY FILES TO KNOW

- `backend/server.py` — FastAPI app entry point, CORS config
- `backend/auth.py` — Login, register, JWT logic
- `backend/database.py` — MongoDB connection (reads MONGO_URL, DB_NAME)
- `backend/routers/orders.py` — Order CRUD + finalize + cancel
- `backend/services/pdf_engine.py` — PDF generation (ReportLab)
- `frontend/src/contexts/AuthContext.js` — Auth state, API client (reads REACT_APP_BACKEND_URL)
- `frontend/src/pages/Login.js` — Login page (email+password only)

---

## GMAIL APP PASSWORD SETUP (for email notifications)

If you want email notifications when orders are finalized/cancelled:

1. Enable 2-Factor Authentication on your Google account
2. Go to https://myaccount.google.com/apppasswords
3. Create a new App Password → App: "Mail", Device: "Other" → name it "BillMaster"
4. Google gives you a 16-character password (e.g., `abcd efgh ijkl mnop`)
5. Remove spaces: `abcdefghijklmnop`
6. Set on Render:
   - `GMAIL_USER = youremail@gmail.com`
   - `GMAIL_APP_PASSWORD = abcdefghijklmnop`

---

## CUSTOM DOMAIN (Optional)

### Vercel custom domain:
- Vercel Dashboard → your project → Settings → Domains → Add `yourdomain.com`
- Add CNAME record in your DNS: `www` → `cname.vercel-dns.com`

### After adding custom domain:
- Update `CORS_ORIGINS` on Render to include your custom domain:
  `https://billmaster.vercel.app,https://yourdomain.com`

---

## NOTES

- The app uses **JWT Bearer tokens** stored in `localStorage`. No cookies.
- MongoDB collections are created automatically on first use (no migration needed).
- The first user to register becomes **SUPER_ADMIN**. Register your admin first before sharing the URL.
- DO (Delivery Order) numbers are generated as: `{COMPANY_CODE}-{MILL_CODE}-{YEAR}-{FACTORY_CODE}-{SEQUENCE}`
- The PDF is generated on the backend and streamed to the browser. It works on all browsers.

---

Please guide me step by step through this deployment. Start with MongoDB Atlas setup, then Render backend, then Vercel frontend. Ask me for any values you need (connection strings, URLs, etc.) as we go through each step.
