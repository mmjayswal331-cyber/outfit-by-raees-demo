import os, json, uuid
from pathlib import Path
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-before-deployment")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", f"sqlite:///{ROOT / 'store.db'}")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = str(ROOT / "static" / "uploads")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

db = SQLAlchemy(app)
csrf = CSRFProtect(app)

class Owner(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    code = db.Column(db.String(60), unique=True)
    category = db.Column(db.String(80), default="Men")
    description = db.Column(db.Text, default="")
    price = db.Column(db.Float, nullable=False, default=0)
    mrp = db.Column(db.Float, nullable=True)
    stock = db.Column(db.Integer, default=0)
    sizes = db.Column(db.String(200), default="")
    image = db.Column(db.String(255), default="")
    active = db.Column(db.Boolean, default=True)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_code = db.Column(db.String(40), unique=True, nullable=False)
    customer = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120), default="")
    address = db.Column(db.Text, nullable=False)
    city = db.Column(db.String(100), nullable=False)
    postal_code = db.Column(db.String(20), default="")
    items_json = db.Column(db.Text, nullable=False)
    total = db.Column(db.Float, nullable=False)
    payment = db.Column(db.String(30), default="Cash on Delivery")
    status = db.Column(db.String(30), default="Pending")
    created = db.Column(db.DateTime, server_default=db.func.now())

def owner_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("owner_id"):
            return redirect(url_for("owner_login", next=request.path))
        return fn(*args, **kwargs)
    return wrapped

@app.context_processor
def shop_details():
    return {"shop_name": "OUTFIT BY RAEES", "shop_phone": os.environ.get("SHOP_PHONE", "+91 96318 82009"),
            "shop_address": os.environ.get("SHOP_ADDRESS", "Meena Bazar, Motihari, Bihar, India"),
            "whatsapp": os.environ.get("SHOP_WHATSAPP", "919631882009")}

@app.route("/")
def home():
    products = Product.query.filter_by(active=True).order_by(Product.id.desc()).all()
    return render_template("home.html", products=products)

@app.route("/shop")
def shop():
    category = request.args.get("category", "").strip()
    q = request.args.get("q", "").strip()
    query = Product.query.filter_by(active=True)
    if category: query = query.filter_by(category=category)
    if q: query = query.filter(Product.name.ilike(f"%{q}%"))
    products = query.order_by(Product.id.desc()).all()
    categories = [x[0] for x in db.session.query(Product.category).filter_by(active=True).distinct().all()]
    return render_template("shop.html", products=products, categories=categories, selected=category, q=q)

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = Product.query.filter_by(id=product_id, active=True).first_or_404()
    return render_template("product.html", product=product)

@app.post("/cart/add/<int:product_id>")
def add_cart(product_id):
    product = Product.query.filter_by(id=product_id, active=True).first_or_404()
    qty = max(1, int(request.form.get("quantity", 1)))
    cart = session.get("cart", {})
    key = str(product.id)
    cart[key] = min(product.stock, int(cart.get(key, 0)) + qty)
    session["cart"] = cart
    flash("Added to your bag.", "success")
    return redirect(request.referrer or url_for("shop"))

@app.route("/cart")
def cart():
    cart_data = []
    total = 0
    cart_items = session.get("cart", {})
    for pid, qty in cart_items.items():
        p = Product.query.filter_by(id=int(pid), active=True).first()
        if p:
            qty = min(int(qty), p.stock)
            line = p.price * qty
            cart_data.append({"product": p, "qty": qty, "line": line})
            total += line
    return render_template("cart.html", items=cart_data, total=total)

@app.post("/cart/update")
def update_cart():
    cart = session.get("cart", {})
    for pid in list(cart):
        try:
            qty = max(0, int(request.form.get(f"qty_{pid}", 0)))
            p = Product.query.get(int(pid))
            if not p or qty == 0: cart.pop(pid, None)
            else: cart[pid] = min(qty, p.stock)
        except (ValueError, TypeError):
            cart.pop(pid, None)
    session["cart"] = cart
    return redirect(url_for("cart"))

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    cart_data = []
    total = 0
    for pid, qty in session.get("cart", {}).items():
        p = Product.query.filter_by(id=int(pid), active=True).first()
        if p:
            qty = min(int(qty), p.stock)
            cart_data.append({"product": p, "qty": qty, "line": p.price * qty})
            total += p.price * qty
    if not cart_data:
        flash("Your bag is empty.", "error")
        return redirect(url_for("shop"))
    if request.method == "POST":
        customer = request.form.get("customer", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        city = request.form.get("city", "").strip()
        if not all([customer, phone, address, city]):
            flash("Please complete all required delivery details.", "error")
            return render_template("checkout.html", items=cart_data, total=total)
        for row in cart_data:
            if row["qty"] > row["product"].stock:
                flash(f"Stock changed for {row['product'].name}. Please update your bag.", "error")
                return redirect(url_for("cart"))
        details = [{"name": r["product"].name, "price": r["product"].price, "qty": r["qty"]} for r in cart_data]
        order = Order(order_code="OR-" + uuid.uuid4().hex[:8].upper(), customer=customer,
                      phone=phone, email=request.form.get("email", "").strip(), address=address,
                      city=city, postal_code=request.form.get("postal_code", "").strip(),
                      items_json=json.dumps(details), total=total)
        for row in cart_data: row["product"].stock -= row["qty"]
        db.session.add(order)
        db.session.commit()
        session["cart"] = {}
        return render_template("success.html", order=order)
    return render_template("checkout.html", items=cart_data, total=total)

@app.route("/about")
def about(): return render_template("about.html")

@app.route("/contact")
def contact(): return render_template("contact.html")

@app.route("/owner/login", methods=["GET", "POST"])
def owner_login():
    if request.method == "POST":
        owner = Owner.query.filter_by(username=request.form.get("username", "").strip()).first()
        if owner and check_password_hash(owner.password_hash, request.form.get("password", "")):
            session["owner_id"] = owner.id
            return redirect(url_for("owner_dashboard"))
        flash("Login details did not match.", "error")
    return render_template("owner_login.html")

@app.post("/owner/logout")
@owner_required
def owner_logout():
    session.pop("owner_id", None)
    return redirect(url_for("home"))

@app.route("/owner")
@owner_required
def owner_dashboard():
    products = Product.query.order_by(Product.id.desc()).all()
    orders = Order.query.order_by(Order.id.desc()).limit(100).all()
    return render_template("owner_dashboard.html", products=products, orders=orders)

@app.route("/owner/product/new", methods=["GET", "POST"])
@app.route("/owner/product/<int:product_id>/edit", methods=["GET", "POST"])
@owner_required
def owner_product(product_id=None):
    p = Product.query.get(product_id) if product_id else Product()
    if product_id and not p: abort(404)
    if request.method == "POST":
        p.name = request.form.get("name", "").strip()
        p.code = request.form.get("code", "").strip() or None
        p.category = request.form.get("category", "Men").strip()
        p.description = request.form.get("description", "").strip()
        p.price = float(request.form.get("price", 0))
        p.mrp = float(request.form.get("mrp") or 0) or None
        p.stock = max(0, int(request.form.get("stock", 0)))
        p.sizes = request.form.get("sizes", "").strip()
        file = request.files.get("image")
        if file and file.filename:
            ext = file.filename.rsplit(".", 1)[-1].lower()
            if ext not in {"jpg", "jpeg", "png", "webp"}:
                flash("Use JPG, PNG or WEBP images.", "error")
                return render_template("owner_product.html", product=p)
            filename = secure_filename(uuid.uuid4().hex + "." + ext)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            p.image = filename
        if not p.name or p.price <= 0:
            flash("Enter a product name and a price greater than zero.", "error")
            return render_template("owner_product.html", product=p)
        if not p.id: db.session.add(p)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            flash("Could not save. Check that the product code is unique.", "error")
            return render_template("owner_product.html", product=p)
        flash("Product saved.", "success")
        return redirect(url_for("owner_dashboard"))
    return render_template("owner_product.html", product=p)

@app.post("/owner/product/<int:product_id>/toggle")
@owner_required
def toggle_product(product_id):
    p = Product.query.get_or_404(product_id)
    p.active = not p.active
    db.session.commit()
    return redirect(url_for("owner_dashboard"))

@app.post("/owner/order/<int:order_id>/status")
@owner_required
def order_status(order_id):
    order = Order.query.get_or_404(order_id)
    status = request.form.get("status", "Pending")
    if status in {"Pending", "Confirmed", "Packed", "Shipped", "Delivered", "Cancelled"}:
        order.status = status
        db.session.commit()
    return redirect(url_for("owner_dashboard"))

@app.cli.command("init-db")
def init_db():
    db.create_all()
    print("Database tables created.")

@app.cli.command("create-owner")
def create_owner():
    db.create_all()
    if Owner.query.first():
        print("An owner already exists. Use the existing login.")
        return
    import getpass
    username = input("Owner username: ").strip()
    password = getpass.getpass("Owner password (minimum 10 characters): ")
    if not username or len(password) < 10:
        print("Username is required and password must be at least 10 characters.")
        return
    db.session.add(Owner(username=username, password_hash=generate_password_hash(password)))
    db.session.commit()
    print("Owner account created.")

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
