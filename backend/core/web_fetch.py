"""
Tier 2 Core: SSRF-Hardened Web Fetcher for Action Chat (@web).
Blocks loopback, link-local, private RFC1918, and non-HTTP(S) URLs.
All fetched content is marked tainted by the Security Kernel.
"""
from __future__ import annotations

import ipaddress
import logging
import re
import socket
import time
from html import unescape
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

import httpx

logger = logging.getLogger(__name__)

_NOISE_TAG_RE = re.compile(
    r"<(script|style|noscript|svg|nav|header|footer|aside|figure|figcaption|form|button)[^>]*>.*?</\1>",
    re.DOTALL | re.IGNORECASE,
)
_WIKI_TABLE_RE = re.compile(
    r"<(table|div|ol|ul|span)[^>]*class=[\"'][^\"']*(?:infobox|sidebar|navbox|reflist|references|mw-editsection|catlinks|toc|hatnote|shortdescription|ambox|mbox-small|metadata|mw-jump-link)[^\"']*[\"'][^>]*>.*?</\1>",
    re.DOTALL | re.IGNORECASE,
)
_TABLE_RE = re.compile(r"<table\b[^>]*>.*?</table>", re.DOTALL | re.IGNORECASE)
_SUP_REF_RE = re.compile(r"<sup\b[^>]*>.*?</sup>", re.DOTALL | re.IGNORECASE)
_PARA_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
_MW_TPL_RE = re.compile(r"\{\{[^{}]*\}\}")
_MAIN_RE = re.compile(r"<(article|main)\b[^>]*>(.*?)</\1>", re.DOTALL | re.IGNORECASE)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.DOTALL | re.IGNORECASE)
_TAG_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", re.DOTALL | re.IGNORECASE)
_LINK_RE = re.compile(r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
_CHALLENGE_RE = re.compile(
    r"(cf-browser-verification|captcha|verify you are human|attention required|just a moment\.\.\.|enable javascript and cookies)",
    re.IGNORECASE,
)
_JS_WALL_RE = re.compile(
    r"(javascript is not available|javascript is disabled in this browser|enable javascript|you need to enable javascript|please enable cookies)",
    re.IGNORECASE,
)


class SSRFBlockedError(PermissionError):
    """Raised when a URL resolves to a restricted/private network range."""


def validate_public_url(url: str, *, allowed_hosts: Optional[Set[str]] = None) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise SSRFBlockedError(f"Only http and https schemes are permitted (got '{parsed.scheme}').")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise SSRFBlockedError("Blocked empty host.")
    # Per-agent explicit allowlist for private/local hosts (e.g. "127.0.0.1:18999" or "localhost:11434")
    if allowed_hosts:
        norm_allow = {h.strip().lower() for h in allowed_hosts if h and h.strip()}
        hostport = f"{host}:{parsed.port}" if parsed.port else host
        if hostport in norm_allow or host in norm_allow:
            return url.strip()
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1", "169.254.169.254"):
        raise SSRFBlockedError(f"Blocked restricted host '{host}'.")

    # Fast check if host is already an IP literal
    try:
        lit = ipaddress.ip_address(host)
    except ValueError:
        lit = None
    if lit is not None:
        if (
            lit.is_private
            or lit.is_loopback
            or lit.is_link_local
            or lit.is_reserved
            or lit.is_multicast
            or lit.is_unspecified
        ):
            raise SSRFBlockedError(f"Blocked restricted network range for '{host}'.")
        return url.strip()

    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        raise ValueError(f"Could not resolve host '{host}': {e}")

    for info in infos:
        ip_str = info[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
        ):
            raise SSRFBlockedError(f"Blocked restricted network range for '{host}' ({ip_str}).")
    return url.strip()


def _extract_title(raw: str) -> str:
    m = _TITLE_RE.search(raw or "")
    if not m:
        return ""
    return unescape(_WS_RE.sub(" ", _TAG_RE.sub(" ", m.group(1)))).strip()[:300]


def _extract_article_paragraphs(source: str) -> str:
    # Remove noisy Wikipedia/article containers & tables before grabbing paragraphs
    cleaned = _NOISE_TAG_RE.sub(" ", source)
    cleaned = _TABLE_RE.sub(" ", cleaned)
    cleaned = _WIKI_TABLE_RE.sub(" ", cleaned)
    cleaned = _SUP_REF_RE.sub("", cleaned)

    paras: List[str] = []
    for raw_p in _PARA_RE.findall(cleaned):
        p = _TAG_RE.sub(" ", raw_p)
        p = _MW_TPL_RE.sub(" ", p)
        p = unescape(_WS_RE.sub(" ", p)).strip()
        # Skip empty, stub, or purely symbolic/navigation fragments
        if len(p) < 40:
            continue
        if p.lower().startswith(("jump to content", "from wikipedia", "this page was last edited")):
            continue
        paras.append(p)
    return "\n\n".join(paras)


def _clean_html_text(raw: str, max_chars: int, *, prefer_main: bool = False) -> str:
    source = raw or ""
    if prefer_main:
        m = _MAIN_RE.search(source)
        if m and len(m.group(2)) > 200:
            source = m.group(2)
        para_text = _extract_article_paragraphs(source)
        if len(para_text) >= 120:
            return para_text[:max_chars]
    source = _NOISE_TAG_RE.sub(" ", source)
    source = _SUP_REF_RE.sub("", source)
    # Try stripping data/infobox tables first; fall back to keeping them for table-layout pages (e.g. paulgraham.com)
    no_tbl = _TABLE_RE.sub(" ", source)
    text_no_tbl = unescape(_WS_RE.sub(" ", _MW_TPL_RE.sub(" ", _TAG_RE.sub(" ", no_tbl)))).strip()
    if len(text_no_tbl) >= 120:
        return text_no_tbl[:max_chars]
    text = unescape(_WS_RE.sub(" ", _MW_TPL_RE.sub(" ", _TAG_RE.sub(" ", source)))).strip()
    return text[:max_chars]


def _extract_links(raw: str, base_url: str) -> List[Tuple[str, str]]:
    links: List[Tuple[str, str]] = []
    seen = set()
    for href, inner in _LINK_RE.findall(raw):
        href = unescape(href).strip()
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue
        abs_url = urljoin(base_url, href)
        parsed = urlparse(abs_url)
        if parsed.scheme not in ("http", "https") or abs_url in seen:
            continue
        label = _clean_html_text(inner, 160)
        if not label:
            continue
        seen.add(abs_url)
        links.append((label, abs_url))
    return links


def _format_http_error(status_code: int, url: str) -> str:
    if status_code == 403:
        return f"Blocked by site (403) when fetching {url}"
    if status_code == 429:
        return f"Rate limited by site (429) when fetching {url}"
    if status_code == 404:
        return f"Page not found (404): {url}"
    if status_code == 401:
        return f"Authentication required (401) for {url}"
    return f"HTTP error ({status_code}) when fetching {url}"


def fetch_public_article(
    url: str,
    *,
    max_chars: int = 40_000,
    timeout_s: float = 10.0,
    min_chars: int = 120,
    max_redirects: int = 5,
    allowed_hosts: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    curr_url = validate_public_url(url, allowed_hosts=allowed_hosts)
    t0 = time.monotonic()
    with httpx.Client(timeout=timeout_s, follow_redirects=False, trust_env=False if allowed_hosts else True) as client:
        resp = None
        for _ in range(max_redirects + 1):
            try:
                resp = client.get(curr_url, headers={"User-Agent": "Brenda/1.0 (+https://localhost)"})
            except httpx.TimeoutException:
                elapsed_ms = round((time.monotonic() - t0) * 1000)
                logger.warning("[web_fetch] GET %s -> TIMEOUT (%dms)", curr_url, elapsed_ms)
                raise ValueError(f"Timed out fetching {curr_url} after {timeout_s:.0f}s")
            except httpx.RequestError as e:
                elapsed_ms = round((time.monotonic() - t0) * 1000)
                logger.warning("[web_fetch] GET %s -> ERROR %s (%dms)", curr_url, e, elapsed_ms)
                raise ValueError(f"Network error fetching {curr_url}: {e}")

            if resp.status_code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("location")
                if not loc:
                    break
                next_url = urljoin(curr_url, loc)
                logger.info("[web_fetch] REDIRECT %s -> %s (%d)", curr_url, next_url, resp.status_code)
                curr_url = validate_public_url(next_url, allowed_hosts=allowed_hosts)
                continue
            break
        else:
            raise ValueError(f"Too many redirects fetching {url}")

    elapsed_ms = round((time.monotonic() - t0) * 1000)
    logger.info("[web_fetch] GET %s -> %d (%d bytes, %dms)", curr_url, resp.status_code, len(resp.text or ""), elapsed_ms)
    if resp.status_code >= 400:
        raise ValueError(_format_http_error(resp.status_code, curr_url))

    raw = resp.text or ""
    if len(raw) < 12000 and _CHALLENGE_RE.search(raw):
        title_low = _extract_title(raw).lower()
        if any(k in title_low for k in ("just a moment", "attention required", "captcha", "access denied", "verify")):
            raise ValueError(f"Blocked by site (anti-bot/captcha) when fetching {curr_url}")

    title = _extract_title(raw)
    full_text = _clean_html_text(raw, 200_000, prefer_main=True)
    if _JS_WALL_RE.search(full_text[:1200]) and len(full_text) < 1200:
        raise ValueError(f"Page requires JavaScript (JS wall detected): {curr_url}")
    truncated = len(full_text) > max_chars
    text = full_text[:max_chars]
    if not text:
        raise ValueError(f"Fetched page returned empty text: {curr_url}")
    if len(text) < min_chars:
        raise ValueError(
            f"Content too thin ({len(text)} chars) — page may require JavaScript to render: {curr_url}"
        )
    return {
        "url": str(resp.url),
        "title": title or str(resp.url),
        "text": text,
        "links": _extract_links(raw, str(resp.url)),
        "status_code": resp.status_code,
        "raw_chars": len(full_text),
        "truncated": truncated,
        "duration_ms": elapsed_ms,
    }


def fetch_public_page(
    url: str, *, max_chars: int = 4000, timeout_s: float = 10.0
) -> Tuple[str, List[Tuple[str, str]]]:
    article = fetch_public_article(url, max_chars=max_chars, timeout_s=timeout_s, min_chars=1)
    return article["text"], article["links"]


def fetch_public_text(url: str, *, max_chars: int = 4000, timeout_s: float = 10.0) -> str:
    text, _ = fetch_public_page(url, max_chars=max_chars, timeout_s=timeout_s)
    return text
