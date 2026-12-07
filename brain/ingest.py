"""Bounded, owner-initiated imports of local files and public HTTPS text."""

from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import ssl
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit


MAX_SOURCE_BYTES = 1_048_576
FETCH_SECONDS = 20
REDIRECTS = {301, 302, 303, 307, 308}
TEXT_TYPES = {"text/plain", "text/markdown", "text/html", "text/x-markdown", "application/xhtml+xml"}
ALLOWED_LOCAL_SUFFIXES = {".txt", ".md", ".markdown", ".html", ".htm"}
GITHUB_REPOSITORY = re.compile(r"/([A-Za-z0-9-]{1,39})/([A-Za-z0-9_.-]{1,100})/?")
HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


class PageText(HTMLParser):
    BLOCK = {"article", "aside", "blockquote", "br", "div", "h1", "h2", "h3", "h4", "h5",
             "hr", "li", "p", "pre", "section", "td", "th", "tr"}
    HIDDEN = {"script", "style", "template", "svg", "noscript", "nav", "footer", "form", "head"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.HIDDEN:
            self.hidden.append(tag)
        elif tag in self.BLOCK and not self.hidden:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        elif tag in self.BLOCK and not self.hidden:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

    def get_text(self):
        lines = (re.sub(r"[^\S\r\n]+", " ", line).strip() for line in "".join(self.parts).splitlines())
        return "\n".join(line for line in lines if line)


def _text(data: bytes, kind: str, charset: str = "utf-8") -> str:
    if len(data) > MAX_SOURCE_BYTES:
        raise ValueError(f"Source exceeds {MAX_SOURCE_BYTES} bytes.")
    if charset.lower() not in {"utf-8", "utf8", "utf-8-sig", "us-ascii", "ascii", "iso-8859-1", "windows-1252"}:
        raise ValueError("The source character encoding is not supported.")
    try:
        normalized = data.decode("utf-8-sig" if charset.lower() in {"utf-8", "utf8"} else charset)
    except UnicodeDecodeError as error:
        raise ValueError("Save or export this source as UTF-8 before importing.") from error
    if "\x00" in normalized:
        raise ValueError("Import a text source.")
    if kind in {"text/html", "application/xhtml+xml"}:
        parser = PageText()
        parser.feed(normalized)
        parser.close()
        normalized = parser.get_text()
    if not normalized.strip() or len(normalized.encode()) > MAX_SOURCE_BYTES:
        raise ValueError("The source has no usable text or exceeds the import limit.")
    return normalized


def read_source(path: str | Path) -> str:
    path = Path(path).resolve(strict=True)
    if path.suffix.lower() not in ALLOWED_LOCAL_SUFFIXES or not path.is_file():
        raise ValueError("Choose a Markdown, HTML, or text file.")
    with path.open("rb") as source:
        content = source.read(MAX_SOURCE_BYTES + 1)
    return _text(content, "text/html" if path.suffix.lower() in {".html", ".htm"} else "text/plain")


def read_stdin(source) -> str:
    return _text(source.read(MAX_SOURCE_BYTES + 1), "text/plain")


def public_source_url(raw: str) -> str:
    if not raw or len(raw) > 2_048 or any(ord(char) < 33 or ord(char) > 126 for char in raw) or "\\" in raw:
        raise ValueError("Enter a valid public HTTPS URL.")
    try:
        url = urlsplit(raw)
        host = url.hostname or ""
        if (url.scheme != "https" or not HOST.fullmatch(host) or url.username is not None
                or url.password is not None or url.port not in (None, 443)
                or url.query):
            raise ValueError
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError
    except ValueError as error:
        raise ValueError("Use a public HTTPS hostname, without credentials or a query string.") from error
    return urlunsplit(("https", host, url.path or "/", "", ""))


def _public_addresses(host: str) -> list[str]:
    candidates = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    addresses = list(dict.fromkeys(info[4][0] for info in candidates))
    if not addresses:
        raise ValueError("The HTTPS hostname did not resolve.")
    for value in addresses:
        address = ipaddress.ip_address(value)
        if not address.is_global or address.is_multicast or address.is_reserved or "%" in value:
            raise ValueError("The HTTPS hostname must resolve exclusively to public addresses.")
    return addresses


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ValueError("Source fetch timed out.")
    return remaining


class PublicHTTPS(http.client.HTTPSConnection):
    def __init__(self, host: str, address: str, timeout: float):
        super().__init__(host, timeout=timeout, context=ssl.create_default_context())
        # Verify the TLS certificate for the original hostname, but connect to the
        # public address already checked above. Never perform a second DNS lookup.
        self._create_connection = lambda _host_port, timeout, source: socket.create_connection(
            (address, 443), timeout, source
        )


def fetch_public_text(raw_url: str) -> tuple[str, str]:
    """Return (citation URL, document text) for an owner-picked public URL."""
    original = public_source_url(raw_url)
    url = urlsplit(original)
    match = GITHUB_REPOSITORY.fullmatch(url.path) if url.hostname == "github.com" else None
    current = f"https://api.github.com/repos/{match[1]}/{match[2]}/readme" if match else original
    accept = "application/vnd.github.raw+json" if match else "text/html, text/markdown, text/plain"
    deadline = time.monotonic() + FETCH_SECONDS
    try:
        for _ in range(4):
            current = public_source_url(current)
            parts = urlsplit(current)
            addresses = _public_addresses(parts.hostname)
            connection = PublicHTTPS(parts.hostname, addresses[0], _remaining(deadline))
            try:
                connection.request("GET", parts.path, headers={
                    "Accept": accept, "Accept-Encoding": "identity", "User-Agent": "codex-plugin-brain",
                })
                with connection.getresponse() as response:
                    if response.status in REDIRECTS:
                        location = response.getheader("Location")
                        if not location:
                            raise ValueError("The source returned an invalid redirect.")
                        current = urljoin(current, location)
                        continue
                    if response.status != 200:
                        raise ValueError(f"Source returned HTTP {response.status}.")
                    content_type = response.headers.get_content_type()
                    if match and parts.hostname == "api.github.com" and content_type == "application/vnd.github.raw+json":
                        content_type = "text/plain"
                    if content_type not in TEXT_TYPES or response.getheader("Content-Encoding", "identity") != "identity":
                        raise ValueError("The source must serve uncompressed HTML, Markdown, or text.")
                    size = response.getheader("Content-Length")
                    if size and (not size.isdecimal() or int(size) > MAX_SOURCE_BYTES):
                        raise ValueError(f"Source exceeds {MAX_SOURCE_BYTES} bytes.")
                    content = bytearray()
                    while len(content) <= MAX_SOURCE_BYTES:
                        _remaining(deadline)
                        part = response.read1(min(65_536, MAX_SOURCE_BYTES + 1 - len(content)))
                        if not part:
                            break
                        content.extend(part)
                    charset = response.headers.get_content_charset("utf-8")
                    return original if match else current, _text(bytes(content), content_type, charset)
            finally:
                connection.close()
    except (OSError, http.client.HTTPException) as error:
        raise ValueError("Could not retrieve the public HTTPS source.") from error
    raise ValueError("The source redirects too many times.")
