from functools import wraps

from flask import Blueprint, render_template, redirect, url_for, flash, abort, request
from flask_login import current_user, login_required
from sqlalchemy import func

from app import db
from models import Product, UnreleasedProduct, User, Order, utcnow
from forms import ProductForm, UnreleasedForm, DeleteForm, ActionForm
from mailer import send_order_paid, send_order_delivered
from uploads import save_upload, delete_upload

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


PHOTO_SLOTS = (('photo1', 'remove1', 'image'),
               ('photo2', 'remove2', 'image2'),
               ('photo3', 'remove3', 'image3'))


def fill_item(form, item, fields):
    """Copy only the real text/number fields, then save the up-to-3 uploaded photos."""
    for name in fields:
        setattr(item, name, getattr(form, name).data)

    for field_name, remove_name, column in PHOTO_SLOTS:
        old = getattr(item, column)
        if getattr(form, remove_name).data and old:
            delete_upload(old)
            setattr(item, column, None)
        new = save_upload(getattr(form, field_name).data)
        if new:
            delete_upload(getattr(item, column))
            setattr(item, column, new)


def delete_photos(item):
    for column in ('image', 'image2', 'image3'):
        delete_upload(getattr(item, column))


PRODUCT_FIELDS = ('name', 'price', 'old_price', 'qty', 'description', 'button')
UNRELEASED_FIELDS = ('name', 'price', 'qty', 'description', 'button')


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@admin_bp.route('/')
@admin_required
def dashboard():
    revenue = db.session.query(func.coalesce(func.sum(Order.total), 0)).scalar()
    order_count = Order.query.count()
    product_count = Product.query.count()
    user_count = User.query.filter_by(is_admin=False).count()
    out_of_stock = Product.query.filter(Product.qty <= 0).order_by(Product.name).all()
    low_stock = Product.query.filter(Product.qty > 0, Product.qty <= 5).order_by(Product.qty).all()
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
    return render_template(
        'admin/dashboard.html',
        revenue=revenue,
        order_count=order_count,
        product_count=product_count,
        user_count=user_count,
        out_of_stock=out_of_stock,
        low_stock=low_stock,
        recent_orders=recent_orders,
    )


@admin_bp.route('/products')
@admin_required
def products():
    items = Product.query.order_by(Product.name).all()
    return render_template('admin/products.html', products=items, delete_form=DeleteForm())


@admin_bp.route('/products/new', methods=['GET', 'POST'])
@admin_required
def product_new():
    form = ProductForm()
    if form.validate_on_submit():
        product = Product()
        fill_item(form, product, PRODUCT_FIELDS)
        db.session.add(product)
        db.session.commit()
        flash('Product added.', 'success')
        return redirect(url_for('admin.products'))
    return render_template('admin/product_form.html', form=form, title='Add product')


@admin_bp.route('/products/<int:product_id>/edit', methods=['GET', 'POST'])
@admin_required
def product_edit(product_id):
    product = db.get_or_404(Product, product_id)
    form = ProductForm(obj=product)
    if form.validate_on_submit():
        fill_item(form, product, PRODUCT_FIELDS)
        db.session.commit()
        flash('Product updated.', 'success')
        return redirect(url_for('admin.products'))
    return render_template('admin/product_form.html', form=form, title='Edit product', item=product)


@admin_bp.route('/products/<int:product_id>/delete', methods=['POST'])
@admin_required
def product_delete(product_id):
    form = DeleteForm()
    if form.validate_on_submit():
        product = db.get_or_404(Product, product_id)
        delete_photos(product)
        db.session.delete(product)
        db.session.commit()
        flash('Product deleted.', 'success')
    return redirect(url_for('admin.products'))


@admin_bp.route('/unreleased')
@admin_required
def unreleased():
    items = UnreleasedProduct.query.order_by(UnreleasedProduct.name).all()
    return render_template('admin/unreleased.html', items=items, delete_form=DeleteForm())


@admin_bp.route('/unreleased/new', methods=['GET', 'POST'])
@admin_required
def unreleased_new():
    form = UnreleasedForm()
    if form.validate_on_submit():
        item = UnreleasedProduct()
        fill_item(form, item, UNRELEASED_FIELDS)
        db.session.add(item)
        db.session.commit()
        flash('Unreleased item added.', 'success')
        return redirect(url_for('admin.unreleased'))
    return render_template('admin/unreleased_form.html', form=form, title='Add unreleased item')


@admin_bp.route('/unreleased/<int:item_id>/edit', methods=['GET', 'POST'])
@admin_required
def unreleased_edit(item_id):
    item = db.get_or_404(UnreleasedProduct, item_id)
    form = UnreleasedForm(obj=item)
    if form.validate_on_submit():
        fill_item(form, item, UNRELEASED_FIELDS)
        db.session.commit()
        flash('Unreleased item updated.', 'success')
        return redirect(url_for('admin.unreleased'))
    return render_template('admin/unreleased_form.html', form=form, title='Edit unreleased item', item=item)


@admin_bp.route('/unreleased/<int:item_id>/delete', methods=['POST'])
@admin_required
def unreleased_delete(item_id):
    form = DeleteForm()
    if form.validate_on_submit():
        item = db.get_or_404(UnreleasedProduct, item_id)
        delete_photos(item)
        db.session.delete(item)
        db.session.commit()
        flash('Unreleased item deleted.', 'success')
    return redirect(url_for('admin.unreleased'))


@admin_bp.route('/users')
@admin_required
def users():
    rows = (
        db.session.query(User, func.count(Order.id), func.coalesce(func.sum(Order.total), 0))
        .outerjoin(Order, Order.user_id == User.id)
        .group_by(User.id)
        .order_by(User.created_at.desc())
        .all()
    )
    return render_template('admin/users.html', rows=rows)


@admin_bp.route('/users/<int:user_id>')
@admin_required
def user_detail(user_id):
    user = db.get_or_404(User, user_id)
    user_orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
    total_spent = sum(order.total for order in user_orders)
    return render_template('admin/user_detail.html', user=user, orders=user_orders, total_spent=total_spent)


ORDER_STATUSES = ('pending', 'paid', 'delivered')


@admin_bp.route('/orders')
@admin_required
def orders():
    status = request.args.get('status', '')
    query = Order.query
    if status in ORDER_STATUSES:
        query = query.filter_by(status=status)
    all_orders = query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=all_orders, status=status)


@admin_bp.route('/orders/<int:order_id>')
@admin_required
def order_detail(order_id):
    order = db.get_or_404(Order, order_id)
    return render_template('admin/order_detail.html', order=order, action_form=ActionForm())


def move_order(order_id, current, new, success_text):
    """Moves an order one step forward. Returns the order only when it really changed."""
    order = db.get_or_404(Order, order_id)
    if not ActionForm().validate_on_submit():
        flash('Could not update the order. Please try again.', 'danger')
    elif order.status != current:
        flash(f'Order #{order.id} is {order.status_label.lower()}, so that step is not available.', 'warning')
    else:
        order.status = new
        if new == 'paid':
            order.paid_at = utcnow()
        else:
            order.delivered_at = utcnow()
        db.session.commit()
        flash(success_text.format(id=order.id), 'success')
        return order
    return None


@admin_bp.route('/orders/<int:order_id>/paid', methods=['POST'])
@admin_required
def order_paid(order_id):
    order = move_order(order_id, 'pending', 'paid', 'Order #{id} marked as paid. The customer has been emailed.')
    if order:
        send_order_paid(order.email, order.full_name, order.id, order.total)
    return redirect(url_for('admin.order_detail', order_id=order_id))


@admin_bp.route('/orders/<int:order_id>/delivered', methods=['POST'])
@admin_required
def order_delivered(order_id):
    order = move_order(order_id, 'paid', 'delivered', 'Order #{id} marked as delivered. The customer has been emailed.')
    if order:
        send_order_delivered(order.email, order.full_name, order.id)
    return redirect(url_for('admin.order_detail', order_id=order_id))