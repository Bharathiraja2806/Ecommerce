# Flask E-Commerce

E-commerce starter built with Flask, SQLAlchemy, and Razorpay QR payments.

## Getting Started

1. Create and activate a virtual environment.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy `env.example` to `.env` and fill secrets (Razorpay keys, database URL).
4. Initialize the database:
   ```bash
   flask db init
   flask db migrate -m "Initial"
   flask db upgrade
   ```
5. Seed demo data:
   ```bash
   flask seed demo
   ```
6. Run the dev server: `flask run`.

## Features

- User auth with roles (customer/admin).
- Admin product CRUD with image URLs.
- Customer catalog, cart, checkout.
- Razorpay QR payment and invoice generation.

