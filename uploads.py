import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from flask import current_app
from werkzeug.utils import secure_filename

API = "https://api.cloudinary.com/v1_1"


def cloudinary_ready():
    return all(os.environ.get(k) for k in ('CLOUDINARY_CLOUD_NAME', 'CLOUDINARY_API_KEY', 'CLOUDINARY_API_SECRET'))


def _sign(params):
    """Cloudinary signature: sha1 of the sorted params + the API secret."""
    text = "&".join(f"{k}={params[k]}" for k in sorted(params))
    return hashlib.sha1((text + os.environ['CLOUDINARY_API_SECRET']).encode()).hexdigest()


def _multipart(fields, file_field, filename, data, content_type):
    boundary = uuid.uuid4().hex
    body = b""
    for key, value in fields.items():
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
    body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'
             f'Content-Type: {content_type}\r\n\r\n').encode() + data + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    return body, f"multipart/form-data; boundary={boundary}"


def _save_cloudinary(storage, folder):
    data = storage.read()
    params = {"folder": folder, "timestamp": str(int(time.time()))}
    fields = dict(params, api_key=os.environ['CLOUDINARY_API_KEY'], signature=_sign(params))
    body, content_type = _multipart(fields, "file", secure_filename(storage.filename) or "photo",
                                    data, storage.mimetype or "application/octet-stream")
    url = f"{API}/{os.environ['CLOUDINARY_CLOUD_NAME']}/image/upload"
    request = urllib.request.Request(url, data=body, headers={"Content-Type": content_type}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode())["secure_url"]
    except urllib.error.HTTPError as error:
        print(f"[upload] Cloudinary refused: {error.code} {error.read().decode('utf-8', 'ignore')}")
    except Exception as error:
        print(f"[upload] could not upload: {error}")
    return None


def _delete_cloudinary(url):
    match = re.search(r"/upload/(?:v\d+/)?(.+?)\.[A-Za-z0-9]+$", url)
    if not match:
        return
    params = {"public_id": match.group(1), "timestamp": str(int(time.time()))}
    data = urllib.parse.urlencode(dict(params, api_key=os.environ['CLOUDINARY_API_KEY'],
                                       signature=_sign(params))).encode()
    request = urllib.request.Request(f"{API}/{os.environ['CLOUDINARY_CLOUD_NAME']}/image/destroy",
                                     data=data, method="POST")
    try:
        urllib.request.urlopen(request, timeout=30).close()
    except Exception as error:
        print(f"[upload] could not delete old photo: {error}")


def save_upload(storage, folder='products'):
    if not storage or not getattr(storage, 'filename', ''):
        return None

    if cloudinary_ready():
        return _save_cloudinary(storage, folder)

    # No Cloudinary keys (for example on your own computer): save on disk like before.
    extension = os.path.splitext(secure_filename(storage.filename))[1].lower()
    name = f"{uuid.uuid4().hex}{extension}"
    directory = os.path.join(current_app.static_folder, 'uploads', folder)
    os.makedirs(directory, exist_ok=True)
    storage.save(os.path.join(directory, name))
    return f"uploads/{folder}/{name}"


def delete_upload(path):
    if not path:
        return
    if path.startswith('http'):
        if cloudinary_ready():
            _delete_cloudinary(path)
        return
    if path.startswith('uploads/'):
        full = os.path.join(current_app.static_folder, path)
        if os.path.exists(full):
            os.remove(full)