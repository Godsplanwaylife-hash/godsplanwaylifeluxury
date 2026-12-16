import uuid as uuidlib
from datetime import datetime, timezone

from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin

from app import db


def utcnow():
    return datetime.now(timezone.utc)


def new_uuid():
    return str(uuidlib.uuid4())


class ImagesMixin:
    @property
    def images(self):
        return [name for name in (self.image, self.image2, self.image3) if name]

    @property
    def short_id(self):
        return self.uuid[:8] if self.uuid else ''



class Product(ImagesMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), unique=True, index=True, default=new_uuid)
    name = db.Column(db.String(120), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    old_price = db.Column(db.Integer, nullable=True)
    qty = db.Column(db.Integer, nullable=False, default=0)
    image = db.Column(db.String(200), nullable=True)
    image2 = db.Column(db.String(200), nullable=True)
    image3 = db.Column(db.String(200), nullable=True)
    description = db.Column(db.Text, nullable=False, default="")
    button = db.Column(db.String(40), nullable=False, default="Add to cart")

    @property
    def discount(self):
        if self.old_price and self.old_price > self.price:
            return round((self.old_price - self.price) / self.old_price * 100)
        return 0

    @property
    def in_stock(self):
        return self.qty > 0

    @property
    def stock_status(self):
        if self.qty <= 0:
            return "Out of stock"
        if self.qty <= 5:
            return f"Only {self.qty} left"
        return "In stock"

    def __repr__(self):
        return f"Product('{self.name}', {self.price})"


class UnreleasedProduct(ImagesMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), unique=True, index=True, default=new_uuid)
    name = db.Column(db.String(120), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    qty = db.Column(db.Integer, nullable=False, default=0)
    image = db.Column(db.String(200), nullable=True)
    image2 = db.Column(db.String(200), nullable=True)
    image3 = db.Column(db.String(200), nullable=True)
    description = db.Column(db.Text, nullable=False, default="")
    button = db.Column(db.String(40), nullable=False, default="Pre Order")

    @property
    def discription(self):
        return self.description

    def __repr__(self):
        return f"UnreleasedProduct('{self.name}', {self.price})"


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    gender = db.Column(db.String(10), nullable=True)
    date_of_birth = db.Column(db.Date, nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    is_admin = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    session_token = db.Column(db.String(64), nullable=True)
    last_seen = db.Column(db.DateTime, nullable=True)

    orders = db.relationship('Order', back_populates='user')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"User('{self.email}')"


class Order(db.Model):
    __tablename__ = 'orders'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    address = db.Column(db.Text, nullable=False)
    total = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    # pending = waiting for payment on WhatsApp, paid = payment confirmed by admin, delivered = done
    status = db.Column(db.String(20), nullable=False, default='pending', server_default='pending')
    paid_at = db.Column(db.DateTime, nullable=True)
    delivered_at = db.Column(db.DateTime, nullable=True)

    STATUS_LABELS = {'pending': 'Awaiting payment', 'paid': 'Paid', 'delivered': 'Delivered'}
    STATUS_CLASSES = {'pending': 'badge-low', 'paid': 'badge-blue', 'delivered': 'badge-ok'}

    user = db.relationship('User', back_populates='orders')
    items = db.relationship('OrderItem', back_populates='order', cascade='all, delete-orphan')

    @property
    def status_label(self):
        return self.STATUS_LABELS.get(self.status, self.status)

    @property
    def status_class(self):
        return self.STATUS_CLASSES.get(self.status, '')

    def __repr__(self):
        return f"Order({self.id}, total={self.total})"


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    product_name = db.Column(db.String(120), nullable=False)
    unit_price = db.Column(db.Integer, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)

    order = db.relationship('Order', back_populates='items')

    @property
    def subtotal(self):
        return self.unit_price * self.quantity


def backfill_uuids():
    changed = False
    for model in (Product, UnreleasedProduct):
        for row in db.session.scalars(db.select(model).where(model.uuid.is_(None))).all():
            row.uuid = new_uuid()
            changed = True
    if changed:
        db.session.commit()


def seed_database():
    if db.session.scalar(db.select(db.func.count(Product.id))) == 0:
        db.session.add_all([
            Product(
                name="Louis Vuitton Cap",
                price=2000,
                old_price=1500,
                qty=2,
                image="cap.png",
                description="A premium designer cap crafted with signature monogram detailing, offering a sleek, adjustable fit and timeless streetwear-meets-luxury appeal.",
            ),
            Product(
                name="Goyard Bag",
                price=1500,
                old_price=1500,
                qty=2,
                image="goyard bag.png",
                description="An elegant, handcrafted bag featuring the brand's distinctive chevron canvas pattern, blending durability with understated luxury.",
            ),
            Product(
                name="Louis",
                price=2000,
                old_price=1200,
                qty=2,
                image="analog casio.png",
                description="A premium designer cap crafted with signature monogram detailing, offering a sleek, adjustable fit and timeless streetwear-meets-luxury appeal.",
            ),
        ])

    if db.session.scalar(db.select(db.func.count(UnreleasedProduct.id))) == 0:
        db.session.add_all([
            UnreleasedProduct(
                name="God's Plan Exclusive Headwears Collection",
                price=400,
                qty=3,
                image="Unreleased 8.png",
                description="A limited pre-release headwear piece, crafted with premium detailing ahead of public launch.",
            )
            for _ in range(3)
        ])

    db.session.commit()