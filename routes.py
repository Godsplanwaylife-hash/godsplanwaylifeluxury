import hashlib
import hmac
import os
import secrets
import time
from urllib.parse import quote

from flask import render_template, redirect, url_for, flash, request, session, jsonify, abort, current_app, Response
from flask import url_for as flask_url_for
from flask_login import login_user, logout_user, current_user
from app import app, db
from models import Product, UnreleasedProduct, User, Order, OrderItem
from forms import RegisterForm, LoginForm, CheckoutForm, VerifyForm, ForgotForm, ResetForm
from mailer import (send_code, send_welcome, send_password_changed, send_login_alert,
                    send_order_confirmation, send_admin_new_order, send_admin_new_user,
                    send_admin_stock_alert, mail_configured, BRAND)

from datetime import datetime, timedelta, timezone

SESSION_IDLE_MINUTES = 30


def now_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def start_session(user):
    token = secrets.token_hex(16)
    user.session_token = token
    user.last_seen = now_utc()
    db.session.commit()
    session['sid'] = token
    login_user(user)


def has_active_session(user):
    return bool(
        user.session_token and user.last_seen
        and now_utc() - user.last_seen < timedelta(minutes=SESSION_IDLE_MINUTES)
    )


@app.before_request
def keep_session_alive():
    if request.endpoint == 'static' or not current_user.is_authenticated:
        return
    now = now_utc()
    if not current_user.last_seen or now - current_user.last_seen > timedelta(minutes=1):
        current_user.last_seen = now
        db.session.commit()

CODE_TTL = 600
CODE_COOLDOWN = 30
MAX_ATTEMPTS = 5
NOTIFY_ON_LOGIN = True   # set to False to stop the "new login" email


def make_code():
    return f"{secrets.randbelow(1000000):06d}"


def hash_code(code):
    return hashlib.sha256(f"{app.config['SECRET_KEY']}:{code}".encode()).hexdigest()


def code_matches(code, stored_hash):
    return hmac.compare_digest(hash_code(code.strip()), stored_hash)


def cart_count():
    return sum(session.get('cart', {}).values())


def wants_json():
    return request.headers.get('X-Requested-With') == 'fetch'


def cart_reply(ok, message, category, fallback, **extra):
    if wants_json():
        payload = {'ok': ok, 'message': message, 'category': category, 'count': cart_count()}
        payload.update(extra)
        return jsonify(payload), (200 if ok else 400)
    flash(message, category)
    return redirect(fallback)


@app.template_filter('imgpath')
def imgpath(name):
    return name if '/' in name else f"images/{name}"


@app.template_filter('naira')
def naira(value):
    if value is None or value == '':
        return ''
    return f"₦{int(value):,}"


@app.context_processor
def inject_globals():
    return {
        'current_user': current_user if current_user.is_authenticated else None,
        'cart_count': cart_count(),
    }


def get_cart_items():
    cart_data = session.get('cart', {})

    cart_items = []
    total = 0

    for product_id, quantity in cart_data.items():
        selected_product = db.session.get(Product, int(product_id))

        if selected_product:
            subtotal = selected_product.price * quantity
            total += subtotal
            cart_items.append({
                'product': selected_product,
                'quantity': quantity,
                'subtotal': subtotal,
                'available': selected_product.qty >= quantity,
            })

    return cart_items, total


@app.route('/')
@app.route('/home')
def home():
    featured = db.session.scalars(db.select(Product).order_by(Product.id.desc()).limit(6)).all()
    return render_template('home.html', title="Home Page", featured=featured)


@app.route('/unreleased')
def unreleased():
    items = db.session.scalars(db.select(UnreleasedProduct).order_by(UnreleasedProduct.id)).all()
    return render_template('unreleased.html', title="Unreleased", Unreleased=items)


@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        username = form.username.data.strip()

        if db.session.scalar(db.select(User).where(User.email == email)):
            flash("An account with that email already exists. Please log in.", "warning")
            return render_template('register.html', title="Sign up", form=form)

        if db.session.scalar(db.select(User).where(db.func.lower(User.full_name) == username.lower())):
            form.username.errors.append("That username is already taken.")
            return render_template('register.html', title="Sign up", form=form)

        code = make_code()
        user = User(full_name=username, email=email, gender=form.gender.data)
        user.set_password(form.password.data)

        session['pending_user'] = {
            'full_name': username,
            'email': email,
            'gender': form.gender.data,
            'password_hash': user.password_hash,
            'code_hash': hash_code(code),
            'expires': time.time() + CODE_TTL,
            'sent_at': time.time(),
            'attempts': 0,
        }

        send_code(email, code, 'verify')
        if not mail_configured():
            flash("Email is not set up yet, so the code was printed in your terminal.", "info")
        else:
            flash(f"We sent a 6 digit code to {email}.", "success")

        return redirect(url_for('verify'))

    return render_template('register.html', title="Sign up", form=form)


@app.route('/verify', methods=['GET', 'POST'])
def verify():
    pending = session.get('pending_user')

    if not pending:
        flash("Create an account first.", "info")
        return redirect(url_for('register'))

    form = VerifyForm()

    if form.validate_on_submit():
        if time.time() > pending['expires']:
            session.pop('pending_user', None)
            flash("That code expired. Please sign up again.", "warning")
            return redirect(url_for('register'))

        if pending['attempts'] >= MAX_ATTEMPTS:
            session.pop('pending_user', None)
            flash("Too many wrong attempts. Please sign up again.", "danger")
            return redirect(url_for('register'))

        if code_matches(form.code.data, pending['code_hash']):
            if db.session.scalar(db.select(User).where(User.email == pending['email'])):
                session.pop('pending_user', None)
                flash("That email is already registered. Please log in.", "warning")
                return redirect(url_for('login'))

            user = User(full_name=pending['full_name'], email=pending['email'], gender=pending['gender'])
            user.password_hash = pending['password_hash']

            # The Gmail in ADMIN_EMAIL becomes admin automatically when it signs up.
            admin_email = (os.environ.get('ADMIN_EMAIL') or '').strip().lower()
            if admin_email and user.email == admin_email:
                user.is_admin = True

            db.session.add(user)
            db.session.commit()

            session.pop('pending_user', None)
            send_welcome(user.email, user.full_name)
            send_admin_new_user(user.full_name, user.email)
            start_session(user)

            flash(f"Email verified. Welcome to Waylife, {user.full_name}!", "success")
            return redirect(url_for('product'))

        pending['attempts'] += 1
        session['pending_user'] = pending
        form.code.errors.append("That code is not right.")

    return render_template('verify.html', title="Verify email", form=form, email=pending['email'], mode='verify')


@app.route('/verify/resend', methods=['POST'])
def verify_resend():
    pending = session.get('pending_user')

    if not pending:
        return redirect(url_for('register'))

    if time.time() - pending['sent_at'] < CODE_COOLDOWN:
        flash("Please wait a few seconds before asking for another code.", "warning")
        return redirect(url_for('verify'))

    code = make_code()
    pending['code_hash'] = hash_code(code)
    pending['expires'] = time.time() + CODE_TTL
    pending['sent_at'] = time.time()
    pending['attempts'] = 0
    session['pending_user'] = pending

    send_code(pending['email'], code, 'verify')
    flash("A new code is on its way.", "success")
    return redirect(url_for('verify'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = db.session.scalar(db.select(User).where(User.email == email))

        if user is None or not user.check_password(form.password.data):
            flash("Invalid email or password.", "danger")
            return render_template('login.html', title="Log in", form=form)

        if has_active_session(user):
            flash("This account is already logged in on another device. Log out there first, or try again in 30 minutes.", "warning")
            return render_template('login.html', title="Log in", form=form)

        start_session(user)
        if NOTIFY_ON_LOGIN:
            send_login_alert(user.email, user.full_name)

        flash(f"Welcome back, {user.full_name}!", "success")

        if user.is_admin:
            return redirect(url_for('admin.dashboard'))

        return redirect(url_for('product'))

    return render_template('login.html', title="Log in", form=form)


@app.route('/logout')
def logout():
    if current_user.is_authenticated:
        current_user.session_token = None
        current_user.last_seen = None
        db.session.commit()
    session.pop('sid', None)
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for('login'))


@app.route('/forgot', methods=['GET', 'POST'])
def forgot():
    form = ForgotForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = db.session.scalar(db.select(User).where(User.email == email))
        code = make_code()

        session['reset'] = {
            'email': email,
            'code_hash': hash_code(code),
            'expires': time.time() + CODE_TTL,
            'attempts': 0,
        }

        if user:
            send_code(email, code, 'reset')
            if not mail_configured():
                flash("Email is not set up yet, so the code was printed in your terminal.", "info")

        flash("If that email has an account, a reset code is on its way.", "success")
        return redirect(url_for('reset'))

    return render_template('forgot.html', title="Forgot password", form=form)


@app.route('/reset', methods=['GET', 'POST'])
def reset():
    pending = session.get('reset')

    if not pending:
        flash("Ask for a reset code first.", "info")
        return redirect(url_for('forgot'))

    form = ResetForm()

    if form.validate_on_submit():
        if time.time() > pending['expires'] or pending['attempts'] >= MAX_ATTEMPTS:
            session.pop('reset', None)
            flash("That code is no longer valid. Please request a new one.", "warning")
            return redirect(url_for('forgot'))

        if code_matches(form.code.data, pending['code_hash']):
            user = db.session.scalar(db.select(User).where(User.email == pending['email']))

            if user:
                user.set_password(form.password.data)
                user.session_token = None
                user.last_seen = None
                db.session.commit()
                send_password_changed(user.email, user.full_name)

            session.pop('reset', None)
            flash("Password changed. You can log in now.", "success")
            return redirect(url_for('login'))

        pending['attempts'] += 1
        session['reset'] = pending
        form.code.errors.append("That code is not right.")

    return render_template('reset.html', title="Reset password", form=form, email=pending['email'])


@app.route('/product')
def product():
    products = db.session.scalars(db.select(Product).order_by(Product.id)).all()
    return render_template('product.html', title="Products", products=products)


@app.route('/product/<string:product_uuid>')
def product_detail(product_uuid):
    selected_product = db.session.scalar(db.select(Product).where(Product.uuid == product_uuid))

    if selected_product is None:
        flash("Product not found.", "danger")
        return redirect(url_for('product'))

    return render_template('product_detail.html', title=selected_product.name, product=selected_product)


@app.route('/add-to-cart/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    selected_product = db.session.get(Product, product_id)

    if selected_product is None:
        return cart_reply(False, "Product not found.", 'danger', url_for('product'))

    if selected_product.qty <= 0:
        return cart_reply(False, f"Sorry, {selected_product.name} is out of stock.", 'danger',
                          url_for('product_detail', product_uuid=selected_product.uuid))

    quantity = request.form.get('quantity', 1, type=int)

    if quantity is None or quantity < 1:
        return cart_reply(False, "Please select a valid quantity.", 'danger',
                          url_for('product_detail', product_uuid=selected_product.uuid))

    cart_data = session.get('cart', {})
    product_key = str(product_id)
    new_quantity = cart_data.get(product_key, 0) + quantity

    if new_quantity > selected_product.qty:
        return cart_reply(False, f"Only {selected_product.qty} of {selected_product.name} in stock.", 'warning',
                          url_for('product_detail', product_uuid=selected_product.uuid))

    cart_data[product_key] = new_quantity
    session['cart'] = cart_data
    session.modified = True

    return cart_reply(True, f"{selected_product.name} added to your cart.", 'success', url_for('cart'),
                      in_cart=new_quantity)


@app.route('/cart')
def cart():
    cart_items, total = get_cart_items()

    unavailable = [item['product'].name for item in cart_items if not item['available']]
    if unavailable:
        flash("Not enough stock for: " + ", ".join(unavailable) + ". Please lower the quantity.", "warning")

    return render_template('cart.html', title="My Cart", cart_items=cart_items, total=total)


@app.route('/cart/update/<int:product_id>', methods=['POST'])
def update_cart(product_id):
    selected_product = db.session.get(Product, product_id)
    cart_data = session.get('cart', {})
    key = str(product_id)

    if selected_product is None or key not in cart_data:
        return cart_reply(False, "That item is not in your cart.", 'warning', url_for('cart'))

    delta = request.form.get('delta', 0, type=int)
    new_quantity = cart_data[key] + delta

    if new_quantity > selected_product.qty:
        return cart_reply(False, f"Only {selected_product.qty} of {selected_product.name} in stock.", 'warning', url_for('cart'))

    removed = new_quantity <= 0

    if removed:
        cart_data.pop(key)
    else:
        cart_data[key] = new_quantity

    session['cart'] = cart_data
    session.modified = True

    cart_items, total = get_cart_items()
    message = f"{selected_product.name} removed from your cart." if removed else "Cart updated."

    return cart_reply(True, message, 'success', url_for('cart'),
                      removed=removed, quantity=max(new_quantity, 0),
                      subtotal=selected_product.price * max(new_quantity, 0), total=total,
                      empty=not cart_items)


@app.route('/remove-from-cart/<int:product_id>', methods=['POST'])
def remove_from_cart(product_id):
    cart_data = session.get('cart', {})
    selected_product = db.session.get(Product, product_id)

    cart_data.pop(str(product_id), None)
    session['cart'] = cart_data
    session.modified = True

    cart_items, total = get_cart_items()
    name = selected_product.name if selected_product else "Item"

    return cart_reply(True, f"{name} removed from your cart.", 'success', url_for('cart'),
                      removed=True, total=total, empty=not cart_items)


@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if not current_user.is_authenticated:
        flash("Please log in to place your order.", "info")
        return redirect(url_for('login'))

    cart_items, total = get_cart_items()

    if not cart_items:
        flash("Your cart is empty. Please add products first.", "warning")
        return redirect(url_for('product'))

    form = CheckoutForm()

    if request.method == 'GET':
        form.full_name.data = current_user.full_name
        form.email.data = current_user.email

    if form.validate_on_submit():
        for item in cart_items:
            available = item['product'].qty

            if available <= 0:
                flash(f"Sorry, {item['product'].name} is out of stock.", "danger")
                return redirect(url_for('cart'))

            if item['quantity'] > available:
                flash(f"Sorry, only {available} of {item['product'].name} left.", "warning")
                return redirect(url_for('cart'))

        order = Order(
            user_id=current_user.id,
            full_name=form.full_name.data.strip(),
            email=form.email.data.strip().lower(),
            address=form.address.data.strip(),
            total=total,
        )

        lines = []
        for item in cart_items:
            selected_product = item['product']
            order.items.append(OrderItem(
                product_name=selected_product.name,
                unit_price=selected_product.price,
                quantity=item['quantity'],
            ))
            lines.append((selected_product.name, item['quantity'], item['subtotal']))
            selected_product.qty -= item['quantity']

        db.session.add(order)
        db.session.commit()

        session.pop('cart', None)

        send_order_confirmation(order.email, order.full_name, order.id, lines, total, order.address, whatsapp_link(order))
        send_admin_new_order(order.id, order.full_name, order.email, lines, total, order.address)
        for item in cart_items:
            if item['product'].qty <= 5:
                send_admin_stock_alert(item['product'].name, item['product'].qty)

        return redirect(url_for('order_pay', order_id=order.id, go=1))

    return render_template('checkout.html', title="Checkout", cart_items=cart_items, total=total, form=form)


def whatsapp_number():
    number = ''.join(ch for ch in (current_app.config.get('WHATSAPP_NUMBER') or '') if ch.isdigit())
    if number.startswith('0'):          # 0913... -> 234913...
        number = '234' + number[1:]
    return number


def preorder_link(item):
    """WhatsApp link for the Pre Order button on an unreleased piece."""
    number = whatsapp_number()
    if not number:
        return '#'
    text = (f"Hello {BRAND}! I would like to pre-order this unreleased piece:\n\n"
            f"{item.name}\nPrice: ${item.price:,}\nRef: {item.short_id}\n\n"
            "Please tell me how to pay and when it will be ready.")
    return f"https://wa.me/{number}?text={quote(text)}"


app.jinja_env.globals['preorder_link'] = preorder_link


def whatsapp_link(order):
    """A wa.me link that opens the brand's WhatsApp with the order already typed in."""
    number = whatsapp_number()
    if not number:
        return None
    lines = "\n".join(f"- {i.quantity} x {i.product_name} (₦{i.subtotal:,})" for i in order.items)
    text = (f"Hello {BRAND}! I just placed order #{order.id}.\n\n{lines}\n\n"
            f"Total: ₦{order.total:,}\nName: {order.full_name}\nDelivery: {order.address}\n\n"
            "Please send me the payment details.")
    return f"https://wa.me/{number}?text={quote(text)}"


@app.route('/order/<int:order_id>/pay')
def order_pay(order_id):
    if not current_user.is_authenticated:
        flash("Please log in to see your order.", "info")
        return redirect(url_for('login'))

    order = db.get_or_404(Order, order_id)
    if order.user_id != current_user.id:
        abort(404)

    return render_template('order_pay.html', title=f"Order #{order.id}", order=order,
                           whatsapp_url=whatsapp_link(order), autogo=request.args.get('go') == '1')


@app.route('/robots.txt')
def robots():
    return Response(f"User-agent: *\nAllow: /\nDisallow: /admin\nSitemap: {request.url_root}sitemap.xml\n",
                    mimetype='text/plain')


@app.route('/sitemap.xml')
def sitemap():
    urls = [url_for('home', _external=True), url_for('product', _external=True),
            url_for('unreleased', _external=True)]
    for item in db.session.scalars(db.select(Product)):
        urls.append(url_for('product_detail', product_uuid=item.uuid, _external=True))
    body = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>'
    return Response(xml, mimetype='application/xml')


def smart_url_for(endpoint, **values):
    """Full web addresses (Cloudinary photos) are used as they are; local files go through /static."""
    if endpoint == 'static' and str(values.get('filename', '')).startswith(('http://', 'https://')):
        return values['filename']
    return flask_url_for(endpoint, **values)


app.jinja_env.globals['url_for'] = smart_url_for

# ---------- App look: paste at the very bottom of routes.py ----------
# (this REPLACES the earlier /app route text I gave you - delete that one if you pasted it)

def wa_chat_link():
    return "https://wa.me/" + whatsapp_number() + "?text=" + quote(
        "Hello God's Plan Waylife Luxury, I would like to ask about your pieces.")


app.jinja_env.globals['wa_chat_link'] = wa_chat_link


# ---------- App look: paste at the very bottom of routes.py ----------
# (this REPLACES the earlier /app route text I gave you - delete that one if you pasted it)

def wa_chat_link():
    return "https://wa.me/" + whatsapp_number() + "?text=" + quote(
        "Hello God's Plan Waylife Luxury, I would like to ask about your pieces.")


app.jinja_env.globals['wa_chat_link'] = wa_chat_link


@app.route('/app')
def app_home():
    featured = db.session.scalars(db.select(Product).order_by(Product.id.desc()).limit(6)).all()
    drops = db.session.scalars(db.select(UnreleasedProduct).order_by(UnreleasedProduct.id.desc()).limit(3)).all()
    has_unreleased = bool(drops)

    first_name = None
    news = []

    if current_user.is_authenticated:
        if current_user.full_name:
            first_name = current_user.full_name.split()[0]
        orders = db.session.scalars(
            db.select(Order).where(Order.user_id == current_user.id).order_by(Order.id.desc()).limit(3)
        ).all()
        for o in orders:
            news.append({'kind': 'order', 'title': f"Order #{o.id}: {o.status_label}",
                         'text': "Tap to see your order.", 'url': url_for('order_pay', order_id=o.id),
                         'key': f"o{o.id}{o.status}"})
    else:
        news.append({'kind': 'guest', 'title': "Join the Waylife",
                     'text': "Sign up to get order updates and pre-order first.",
                     'url': url_for('register'), 'key': 'guest'})

    for d in drops:
        news.append({'kind': 'drop', 'title': f"Coming soon: {d.name}",
                     'text': "Pre-order before the release.", 'url': url_for('unreleased'), 'key': f"d{d.id}"})

    for p in featured[:3]:
        news.append({'kind': 'arrival', 'title': f"New in: {p.name}",
                     'text': f"Now in the collection, \u20a6{p.price:,}.",
                     'url': url_for('product_detail', product_uuid=p.uuid), 'key': f"p{p.id}"})

    news_key = "-".join(n['key'] for n in news)
    return render_template('app_home.html', title="Home", featured=featured, news=news, news_key=news_key,
                           has_unreleased=has_unreleased, first_name=first_name)