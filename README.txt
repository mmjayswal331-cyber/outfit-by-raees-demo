OUTFIT BY RAEES — COMPLETE LOCAL STORE STARTER

WHAT IS INCLUDED
- Responsive storefront, product catalogue, search and category filter
- Product detail pages and session-based shopping bag
- Checkout with Cash on Delivery
- Order confirmation and stock reduction
- Owner login, add/edit/hide products, stock and price management
- Owner order list and order-status updates
- WhatsApp and contact pages
- SQLite database created automatically

RUN ON WINDOWS
1. Extract this ZIP to a folder, for example C:\outfit_by_raees
2. Open Command Prompt in that folder.
3. Run:
   py -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   flask --app app create-owner
   flask --app app run --debug
4. Open http://127.0.0.1:5000

IMPORTANT
- This ZIP is a fresh starter project. It does NOT contain your existing local database,
  existing owner password, uploaded images, or your old migrations. Keep your current
  project folder and database as a backup; do not delete them.
- Create a new owner login with the create-owner command.
- Add products from /owner after logging in.
- The included checkout is Cash on Delivery only. No online payment gateway is connected.
- This is a local demo starter, not a deployed production store. Before public launch,
  configure HTTPS, a strong SECRET_KEY, production database, backups, email/SMS,
  shipping workflow, payment gateway credentials, privacy/terms/returns policies,
  and test security and order handling.
- Do not upload customer data or accept real orders until production setup and testing
  have been completed.
