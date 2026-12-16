import os

import click
from dotenv import load_dotenv
from flask import Flask, session
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from werkzeug.middleware.proxy_fix import ProxyFix

load_dotenv()

app = Flask(__name__)

# Render sits behind a proxy: this makes links and the sitemap use https
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

db_url = os.environ.get("DATABASE_URL", "sqlite:///store.db")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql+psycopg2://", 1)
elif db_url.startswith("postgresql://"):
    db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)

app.config['SECRET_KEY'] = os.environ.get("SECRET_KEY")
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {"pool_pre_ping": True, "pool_recycle": 280}
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['MAIL_SERVER'] = os.environ.get("MAIL_SERVER", "smtp-relay.brevo.com")
app.config['MAIL_PORT'] = int(os.environ.get("MAIL_PORT", 2525))
app.config['MAIL_USERNAME'] = os.environ.get("MAIL_USERNAME")
app.config['MAIL_PASSWORD'] = os.environ.get("MAIL_PASSWORD")
app.config['BREVO_API_KEY'] = os.environ.get("BREVO_API_KEY")
app.config['MAIL_SENDER'] = os.environ.get("MAIL_SENDER")
app.config['MAIL_ADMIN'] = os.environ.get("MAIL_ADMIN")
app.config['WHATSAPP_NUMBER'] = os.environ.get('WHATSAPP_NUMBER', '2349131709489')

db = SQLAlchemy(app)
migrate = Migrate(app, db, render_as_batch=True)

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

from models import User, seed_database, backfill_uuids
from admin import admin_bp


@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    if user and user.session_token and session.get('sid') != user.session_token:
        return None
    return user


app.register_blueprint(admin_bp)

from routes import *

with app.app_context():
    try:
        backfill_uuids()
    except Exception:
        db.session.rollback()


@app.cli.command("seed")
def seed():
    seed_database()
    print("Starting data added.")


@app.cli.command("make-admin")
@click.argument("email")
def make_admin(email):
    user = User.query.filter(db.func.lower(User.email) == email.lower()).first()
    if user is None:
        print(f"No user found with email {email}. Register on the site first.")
        return
    user.is_admin = True
    db.session.commit()
    print(f"{user.email} is now an admin.")