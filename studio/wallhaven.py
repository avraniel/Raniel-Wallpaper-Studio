"""Blocking Wallhaven I/O. Call from a worker, never from the GUI thread."""
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImageReader

API = "https://wallhaven.cc/api/v1/search"
IDENTIFIER = re.compile(r"[a-z0-9]{6}")
USER_AGENT = "RanielWallpaperStudio/1.0"


class Cancelled(Exception):
    pass


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def asset_url(value, host):
    if not isinstance(value, str):
        return ""
    try:
        parts = urlsplit(value)
        valid = parts.scheme == "https" and parts.netloc == host and not parts.query and not parts.fragment
    except ValueError:
        return ""
    return value if valid else ""


def row_from_result(item):
    if not isinstance(item, dict):
        return None
    identifier = item.get("id", "")
    if not isinstance(identifier, str) or not IDENTIFIER.fullmatch(identifier):
        return None
    url = asset_url(item.get("path"), "w.wallhaven.cc")
    format_name = {"image/png": "png", "image/jpeg": "jpg"}.get(item.get("file_type", ""))
    if not url or not format_name or url.rsplit("/", 1)[-1] != f"wallhaven-{identifier}.{format_name}":
        return None
    thumbs = item.get("thumbs")
    return dict(id=identifier, url=url, extension=format_name,
                thumbnail=asset_url(thumbs.get("small"), "th.wallhaven.cc") if isinstance(thumbs, dict) else "",
                resolution=str(item.get("resolution", "")), category=str(item.get("category", "")),
                purity=str(item.get("purity", "")))


class Wallhaven:
    def __init__(self):
        self.open = build_opener(RejectRedirect()).open

    def search(self, filters, key=""):
        query = urlencode({name: value for name, value in filters.items() if value})
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if key:
            headers["X-API-Key"] = key
        try:
            with self.open(Request(f"{API}?{query}", headers=headers), timeout=12) as response:
                body = response.read(2_000_001)
            if len(body) > 2_000_000:
                raise ValueError("Response too large")
            payload = json.loads(body)
            enabled = filters.get("purity", "100")
            purities = {label for index, label in enumerate(("sfw", "sketchy", "nsfw"))
                        if enabled[index:index + 1] == "1"}
            rows = [row for item in payload["data"] if (row := row_from_result(item))
                    and row["purity"] in purities]
            return rows, min(500, max(1, int(payload["meta"]["last_page"]))), str(payload["meta"].get("seed") or "")
        except HTTPError as error:
            messages = {401: "Wallhaven rejected the API key.", 403: "Wallhaven denied the request.",
                        429: "Wallhaven’s API limit was reached. Try again in a minute."}
            raise OSError(messages.get(error.code, f"Wallhaven returned HTTP {error.code}.")) from None
        except (URLError, TimeoutError):
            raise OSError("Could not reach Wallhaven. Check your internet connection.") from None
        except (KeyError, TypeError, ValueError):
            raise OSError("Wallhaven returned an unexpected response.") from None

    def fetch(self, item, folder, maximum, cancel, progress):
        url = asset_url(item["url"], "w.wallhaven.cc")
        if not url:
            raise OSError("Invalid Wallhaven image URL.")
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            if cancel.is_set():
                raise Cancelled()
            request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "image/jpeg,image/png"})
            with self.open(request, timeout=12) as response:
                size = int(response.headers.get("Content-Length", "0"))
                if size > maximum:
                    raise OSError("The image exceeds the configured file size limit.")
                if response.headers.get_content_type() not in ("image/jpeg", "image/png", "application/octet-stream"):
                    raise OSError("Wallhaven did not return an image.")
                digest, received = hashlib.sha256(), 0
                with NamedTemporaryFile(dir=folder, prefix=".wallhaven-", suffix=".part", delete=False) as file:
                    temporary = Path(file.name)
                    while True:
                        if cancel.is_set():
                            raise Cancelled()
                        block = response.read(65536)
                        if not block:
                            break
                        received += len(block)
                        if received > maximum:
                            raise OSError("The image exceeds the configured file size limit.")
                        digest.update(block)
                        file.write(block)
                        progress(received, size)
            if size and size != received:
                raise OSError("The download ended before the image was complete.")
            validate_image(temporary, item["extension"])
            return temporary, digest.hexdigest()
        except BaseException:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise


def validate_image(path, extension):
    reader = QImageReader(str(path))
    try:
        reader.setDecideFormatFromContent(True)
        formats = (b"jpeg", b"jpg") if extension == "jpg" else (b"png",)
        if bytes(reader.format()) not in formats:
            raise OSError("The downloaded file is not the expected wallpaper format.")
        dimensions = reader.size()
        if not dimensions.isValid() or dimensions.width() * dimensions.height() > 150_000_000:
            raise OSError("The image dimensions are invalid or too large.")
        reader.setScaledSize(dimensions.scaled(QSize(96, 96), Qt.KeepAspectRatio))
        if reader.read().isNull():
            raise OSError("The downloaded wallpaper could not be decoded.")
    finally:
        del reader

