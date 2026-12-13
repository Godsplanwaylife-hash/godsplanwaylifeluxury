import os
import uuid

from flask import current_app
from werkzeug.utils import secure_filename


def save_upload(storage, folder='products'):
    if not storage or not getattr(storage, 'filename', ''):
        return None

    extension = os.path.splitext(secure_filename(storage.filename))[1].lower()
    name = f"{uuid.uuid4().hex}{extension}"
    directory = os.path.join(current_app.static_folder, 'uploads', folder)
    os.makedirs(directory, exist_ok=True)
    storage.save(os.path.join(directory, name))
    return f"uploads/{folder}/{name}"


def delete_upload(path):
    if path and path.startswith('uploads/'):
        full = os.path.join(current_app.static_folder, path)
        if os.path.exists(full):
            os.remove(full)
