"""Subida y borrado de imágenes en Cloudinary, como ImageStorageService.java de Spring."""

import hashlib
import re
import time

import requests

TIMEOUT = 60


class CloudinaryError(Exception):
    pass


def _sign(params, api_secret):
    to_sign = "&".join(f"{key}={params[key]}" for key in sorted(params) if params[key] not in (None, ""))
    return hashlib.sha1(f"{to_sign}{api_secret}".encode()).hexdigest()


def _post(cloud_name, action, params, api_key, api_secret, files=None):
    signed = {**params, "timestamp": int(time.time())}
    signed["signature"] = _sign(signed, api_secret)
    signed["api_key"] = api_key
    url = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/{action}"
    try:
        response = requests.post(url, data=signed, files=files, timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise CloudinaryError(f"No se pudo conectar con Cloudinary: {exc}") from exc
    payload = response.json() if response.content else {}
    if response.status_code >= 400:
        raise CloudinaryError(payload.get("error", {}).get("message", "Error de Cloudinary"))
    return payload


def upload(config, content, filename, product_id):
    """Sube la imagen a kora/products/{id} y devuelve su secure_url."""
    params = {"folder": f"kora/products/{product_id}", "use_filename": "true", "unique_filename": "true"}
    result = _post(config["cloud_name"], "upload", params, config["api_key"], config["api_secret"],
                   files={"file": (filename, content)})
    return result["secure_url"]


def public_id_from_url(url):
    """https://res.cloudinary.com/{cloud}/image/upload/v123/kora/products/5/foto.jpg → kora/products/5/foto"""
    if not url or "/upload/" not in url:
        return None
    path = url.split("/upload/", 1)[1]
    path = re.sub(r"^v\d+/", "", path)
    return path.rsplit(".", 1)[0] if "." in path.rsplit("/", 1)[-1] else path


def destroy(config, url):
    public_id = public_id_from_url(url)
    if not public_id:
        return False
    _post(config["cloud_name"], "destroy", {"public_id": public_id}, config["api_key"], config["api_secret"])
    return True
