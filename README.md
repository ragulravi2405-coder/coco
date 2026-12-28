# TerraLeaf EcoStore — Full-Stack Eco-Friendly E-Commerce Platform

A production-oriented, single-vendor eco-friendly online store built with **Python (FastAPI)**, **MongoDB Atlas (Motor)**, **Bootstrap 5**, **Chart.js**, **Cloudinary**, **Razorpay**, and **WhatsApp Direct Ordering**.

Designed exclusively for selling our own sustainable household products (coconut scrubbers, plant-based cleaners, bamboo brushes, and zero-waste kitchen essentials) across Desktop, Laptop, Tablet, Android, and iPhone.

---

## Key Features

### Customer Storefront
- **Home Page (`/`)**: Eco-editorial hero section, categories, featured products, best sellers, special discounts, Why Choose Us, testimonials, newsletter signup, and mobile sticky cart bar.
- **Shop Page (`/shop`)**: Live search, category sidebar & mobile selector, in-stock filter, price/discount/name sorting, and responsive product grid.
- **Product Details (`/product`)**: Image gallery, original vs. selling price, auto discount %, live stock status, quantity selector, Add to Cart, Buy Now, and related products.
- **Shopping Cart (`/cart`)**: Quantity increment/decrement, item removal, free-shipping progress bar, subtotal, discount savings, shipping charges, and final total.
- **Guest Checkout (`/checkout`)**: No account registration or OTP required. Collects Name, Mobile Number, and Delivery Address with two ordering options:
  1. **WhatsApp Order (`+919514701296`)**: Saves the order in MongoDB (`whatsapp_manual`, `pending`) first, then redirects to `https://wa.me/919514701296?text=...` with a complete URL-encoded order summary.
  2. **Online Payment (Razorpay)**: Creates a Razorpay order on the backend, opens Razorpay Checkout, and verifies the HMAC-SHA256 payment signature on the backend before marking payment as `paid`.
- **Secure Customer Profile (`/profile`)**: Displays order history using a private **Order Access Key** issued at checkout (never exposes order history using a mobile number alone).

### Admin Portal (`/admin/login`)
- **Separate JWT-Protected Admin Portal**: Bcrypt-hashed passwords, no public admin registration.
- **Dashboard (`/admin/dashboard`)**: 7 KPI cards (Verified Revenue, Total Orders, Pending Orders, Delivered Orders, Total Products, Total Customers, Low Stock Products), Daily Sales & Order Status charts, Low-Stock Alerts, and Recent Orders.
- **Product Management (`/admin/products`)**: Full CRUD, Cloudinary image uploads (with local dev fallback), auto discount % calculation, SKU & stock management, featured/bestseller/active toggles, and low-stock filtering.
- **Order Management (`/admin/orders`)**: Search, date/status filters, full order detail modal with product price snapshots, status updates (Confirm → Process → Ship → Deliver → Cancel with automatic stock restoration), and manual payment verification for WhatsApp orders.
- **Customers (`/admin/customers`)**: Customer directory with verified spend and per-customer order history.
- **Analytics (`/admin/analytics`)**: Daily, Weekly, and Monthly verified sales charts, revenue breakdown (Verified Paid vs. Delivered vs. Pending Payments vs. Cancelled Orders), Order Status Distribution, and Best-Selling Products.

---

## Project Structure

```text
ecostore/
├── frontend/
│   ├── index.html
│   ├── shop.html
│   ├── product.html
│   ├── cart.html
│   ├── checkout.html
│   ├── profile.html
│   ├── admin/
│   │   ├── login.html
│   │   ├── dashboard.html
│   │   ├── products.html
│   │   ├── orders.html
│   │   ├── customers.html
│   │   └── analytics.html
│   └── assets/
│       ├── css/ (style.css, admin.css)
│       ├── js/  (api.js, cart.js, main.js, shop.js, product.js, checkout.js, profile.js, admin-*.js)
│       └── images/ (logo.svg, favicon.svg, hero-banner.svg, product visuals)
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── middleware/
│   │   └── utils/
│   ├── scripts/
│   │   ├── create_admin.py
│   │   └── seed_data.py
│   ├── tests/
│   │   └── test_api.py
│   ├── requirements.txt
│   └── .env.example
└── README.md
```

---

## Setup Instructions

### 1. Prerequisites
- Python 3.10+
- MongoDB Atlas account (free M0 cluster works great)
- Optional for production: Razorpay account & Cloudinary account

### 2. Install Backend Dependencies
```bash
cd ecostore/backend
python -m venv .venv

# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

Edit `.env` and fill in:
- **`MONGODB_URI`**: Your MongoDB Atlas connection string:
  `mongodb+srv://<username>:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority`
- **`JWT_SECRET_KEY`**: Generate a strong random secret:
  ```bash
  python -c "import secrets; print(secrets.token_hex(32))"
  ```
- **`RAZORPAY_KEY_ID` & `RAZORPAY_KEY_SECRET`**: From Razorpay Dashboard → Settings → API Keys. *(Never expose `RAZORPAY_KEY_SECRET` in frontend code.)*
- **`CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`**: From Cloudinary Dashboard. *(If left blank in development, product image uploads automatically save to `frontend/assets/images/uploads/`.)*

### 4. Create Your Admin Account
Public admin registration is intentionally disabled for security. Create your administrator account via CLI:
```bash
python scripts/create_admin.py --username admin --password YourStrongPassword123!
```

### 5. Seed Initial Sample Eco Products (Optional)
Sample products are automatically seeded on first startup if the database is empty, or you can run:
```bash
python scripts/seed_data.py
```

### 6. Run the Application
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- **Customer Storefront**: `http://localhost:8000`
- **Admin Login**: `http://localhost:8000/admin/login`
- **Interactive API Docs (Swagger)**: `http://localhost:8000/docs`

---

## Running Automated Tests
```bash
cd ecostore/backend
pytest -v
```
Tests run against an isolated in-memory MongoDB mock (`mongomock-motor`) and verify product CRUD, discount calculation, WhatsApp order generation, idempotency, overselling prevention, historical order snapshots, Razorpay HMAC-SHA256 verification, admin auth, and customer profile security.

---

## MongoDB Collections
1. `admins` — Admin accounts with bcrypt hashes
2. `products` — Product catalog, auto-calculated discount %, SKU, stock & thresholds
3. `categories` — Product categories
4. `customers` — Guest customer records with hashed private access tokens
5. `orders` — Complete orders with product name/price snapshots, status history, and idempotency keys
6. `payments` — Razorpay & manual payment verification records
7. `inventory_logs` — Audit trail of every stock deduction, restock, and cancellation restoration

---

## Deployment Guide (Render / Railway / VPS)
1. Provision a **MongoDB Atlas** cluster and whitelist your server IP (or `0.0.0.0/0` with strong DB credentials).
2. Set all environment variables from `.env.example` in your hosting platform, with `APP_ENV=production`, `DEBUG=false`, and `CORS_ORIGINS=https://yourdomain.com`.
3. Start command:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 2
   ```
4. Run `python scripts/create_admin.py` once in your production shell to create your admin credentials.
5. Switch Razorpay from Test Mode to Live Mode keys after completing Razorpay KYC onboarding.
