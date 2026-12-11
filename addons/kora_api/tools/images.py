"""Descarga de imágenes externas para guardarlas dentro de Odoo."""

import requests

MAX_IMAGE_SIZE = 10 * 1024 * 1024
TIMEOUT = 20


class ImageError(Exception):
    pass


def check_image(content, mimetype):
    if not (mimetype or "").startswith("image/"):
        raise ImageError("Solo se permiten imágenes")
    if len(content) > MAX_IMAGE_SIZE:
        raise ImageError("La imagen supera el tamaño máximo de 10 MB")
    if not content:
        raise ImageError("La imagen está vacía")


def download(url):
    """Descarga una imagen y devuelve (bytes, nombre de archivo)."""
    try:
        response = requests.get(url, timeout=TIMEOUT, stream=True)
        response.raise_for_status()
        content = response.raw.read(MAX_IMAGE_SIZE + 1, decode_content=True)
    except requests.RequestException as exc:
        raise ImageError(f"No se pudo descargar la imagen {url}: {exc}") from exc
    check_image(content, response.headers.get("Content-Type", "").split(";")[0])
    name = url.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1] or "imagen.jpg"
    return content, name
