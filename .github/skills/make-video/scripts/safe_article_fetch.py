#!/usr/bin/env python3
"""Fetch public HTTPS article evidence with a pinned address and a bounded deadline."""

import argparse
import http.client
import ipaddress
import json
import queue
import re
import socket
import ssl
import sys
import threading
import time
from html.parser import HTMLParser
from types import MappingProxyType
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

TIME_LIMIT = 30
MAX_BODY = 5 * 1024 * 1024
MAX_REDIRECTS = 5
REDIRECTS = {301, 302, 303, 307, 308}
NAT64 = ipaddress.ip_network("64:ff9b::/96")
NAT64_LOCAL = ipaddress.ip_network("64:ff9b:1::/48")
CGNAT = ipaddress.ip_network("100.64.0.0/10")
EVIDENCE_TYPE = "make-video.untrusted-article-evidence"
EVIDENCE_VERSION = 1
EVIDENCE_POLICY = MappingProxyType({
    "authority": False,
    "trust": "untrusted",
    "data_only": True,
    "executable": False,
})


class FetchError(Exception):
    pass


class ArticleContentError(FetchError):
    pass


class HTTPStatusError(FetchError):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Article server returned HTTP {status}.")


class EvidenceEnvelopeError(ValueError):
    pass


def _validate_keys(value, expected, path):
    if not isinstance(value, dict):
        raise EvidenceEnvelopeError(f"{path} must be an object.")
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected, key=repr)
        details = []
        if missing:
            details.append(f"missing {missing}")
        if extra:
            details.append(f"unexpected {extra}")
        raise EvidenceEnvelopeError(f"{path} has invalid fields: {', '.join(details)}.")


def _validate_url(value, path, canonical):
    if not isinstance(value, str):
        raise EvidenceEnvelopeError(f"{path} must be a string.")
    try:
        normalized, host, _, _, _ = parse_url(value)
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            validate_ip(str(address))
    except FetchError as exc:
        raise EvidenceEnvelopeError(f"{path} is invalid: {exc}") from exc
    if canonical and value != normalized:
        raise EvidenceEnvelopeError(f"{path} must be the canonical fetched URL.")


def validate_evidence_envelope(envelope):
    """Validate the exact evidence envelope emitted to consumers."""
    _validate_keys(envelope, {"type", "version", "policy", "evidence"}, "envelope")
    if envelope["type"] != EVIDENCE_TYPE:
        raise EvidenceEnvelopeError("envelope.type is not the supported evidence type.")
    if type(envelope["version"]) is not int or envelope["version"] != EVIDENCE_VERSION:
        raise EvidenceEnvelopeError("envelope.version is not supported.")
    _validate_keys(envelope["policy"], set(EVIDENCE_POLICY), "envelope.policy")
    policy_types = {"authority": bool, "trust": str, "data_only": bool, "executable": bool}
    for field, expected in EVIDENCE_POLICY.items():
        if type(envelope["policy"][field]) is not policy_types[field] or envelope["policy"][field] != expected:
            raise EvidenceEnvelopeError("envelope.policy has an invalid evidence-boundary value.")
    _validate_keys(envelope["evidence"], {"source_url", "final_url", "text"}, "envelope.evidence")
    evidence = envelope["evidence"]
    _validate_url(evidence["source_url"], "envelope.evidence.source_url", canonical=False)
    _validate_url(evidence["final_url"], "envelope.evidence.final_url", canonical=True)
    if not isinstance(evidence["text"], str) or not evidence["text"]:
        raise EvidenceEnvelopeError("envelope.evidence.text must be a non-empty string.")
    return envelope


def build_evidence_envelope(source_url, final_url, text):
    envelope = {
        "type": EVIDENCE_TYPE,
        "version": EVIDENCE_VERSION,
        "policy": dict(EVIDENCE_POLICY),
        "evidence": {
            "source_url": source_url,
            "final_url": final_url,
            "text": text,
        },
    }
    return validate_evidence_envelope(envelope)


def remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise FetchError("The 30-second fetch deadline expired.")
    return seconds


def parse_url(url):
    if not isinstance(url, str) or not url or re.search(r"[\x00-\x20\x7f\\]", url):
        raise FetchError("Invalid URL: whitespace, controls and backslashes are not allowed.")
    try:
        parts = urlsplit(url)
        if parts.scheme.lower() != "https" or not parts.netloc or not parts.hostname:
            raise FetchError("URL must be an absolute public HTTPS URL.")
        if parts.username is not None or parts.password is not None or "@" in parts.netloc:
            raise FetchError("URL credentials are not allowed.")
        if parts.netloc.endswith(":") or (
            parts.netloc.startswith("[") and not re.fullmatch(r"\[[^]]+\](?::[0-9]+)?", parts.netloc)
        ):
            raise FetchError("Invalid URL authority.")
        port = parts.port if parts.port is not None else 443
        if port < 1:
            raise FetchError("Invalid HTTPS port.")
        host = parts.hostname.encode("idna").decode("ascii").lower()
        if "%" in host:
            raise FetchError("Scoped or escaped hostnames are not allowed.")
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            if len(host) > 253 or not all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in host.rstrip(".").split(".")
            ):
                raise FetchError("Invalid hostname.")
            authority = host
        else:
            authority = f"[{host}]" if ip.version == 6 else host
        if port != 443:
            authority += f":{port}"
        path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
        query = quote(parts.query, safe="/%?:@!$&'()*+,;=-._~")
        fragment = quote(parts.fragment, safe="/%?:@!$&'()*+,;=-._~")
        target = path + ("?" + query if query else "")
        return urlunsplit(("https", authority, path, query, fragment)), host, authority, target, port
    except (ValueError, UnicodeError) as exc:
        raise FetchError(f"Invalid URL: {exc}") from exc


def validate_ip(address):
    try:
        ip = ipaddress.ip_address(address)
    except ValueError as exc:
        raise FetchError(f"DNS returned an invalid IP address: {address}") from exc
    if isinstance(ip, ipaddress.IPv4Address):
        if ip in CGNAT:
            raise FetchError(f"DNS returned a non-public address: {ip}")
    else:
        if ip in NAT64_LOCAL:
            raise FetchError(f"DNS returned a non-public address: {ip}")
        embedded = ip.ipv4_mapped or ip.sixtofour
        if ip in NAT64:
            embedded = ipaddress.IPv4Address(int(ip) & 0xffffffff)
        if embedded is not None:
            validate_ip(str(embedded))
    if not ip.is_global or ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
        raise FetchError(f"DNS returned a non-public address: {ip}")
    return ip


def resolve(host, port, deadline):
    result = queue.Queue(maxsize=1)

    def lookup():
        try:
            result.put((socket.getaddrinfo(host, port, type=socket.SOCK_STREAM), None))
        except OSError as exc:
            result.put((None, exc))

    threading.Thread(target=lookup, daemon=True).start()
    try:
        records, error = result.get(timeout=remaining(deadline))
    except queue.Empty as exc:
        raise FetchError("DNS exceeded the 30-second fetch deadline.") from exc
    remaining(deadline)
    if error:
        raise FetchError(f"DNS lookup failed for {host}: {error}") from error
    addresses = []
    for family, socktype, proto, _, sockaddr in records:
        if family not in (socket.AF_INET, socket.AF_INET6) or socktype != socket.SOCK_STREAM:
            raise FetchError("DNS returned an unsupported address type.")
        if sockaddr[1] != port or (family == socket.AF_INET6 and sockaddr[3] != 0):
            raise FetchError("DNS returned an invalid destination.")
        ip = validate_ip(sockaddr[0])
        if (family == socket.AF_INET) != (ip.version == 4):
            raise FetchError("DNS returned an inconsistent address family.")
        addresses.append((family, socktype, proto, sockaddr))
    if not addresses:
        raise FetchError(f"DNS returned no addresses for {host}.")
    return addresses


class ArticleParser(HTMLParser):
    BLOCKS = {"p", "div", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6",
              "li", "br", "tr", "blockquote", "pre"}
    SKIP = {"script", "style", "noscript", "svg", "template", "nav", "footer", "header"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skipped = []
        self.in_article = 0
        self.article_seen = False
        self.in_title = False
        self.title = []
        self.all_text = []
        self.article_text = []

    def handle_starttag(self, tag, attrs):
        if self.skipped:
            if tag in self.SKIP:
                self.skipped.append(tag)
            return
        if tag in self.SKIP:
            self.skipped.append(tag)
            return
        if tag == "title":
            self.in_title = True
        if tag == "article":
            self.article_seen = True
            self.in_article += 1
        if tag in self.BLOCKS:
            self.add("\n")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in self.SKIP:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.skipped:
            if tag == self.skipped[-1]:
                self.skipped.pop()
            return
        if tag in self.BLOCKS:
            self.add("\n")
        if tag == "article" and self.in_article:
            self.in_article -= 1
        if tag == "title":
            self.in_title = False

    def add(self, data):
        if self.in_title:
            self.title.append(data)
        else:
            self.all_text.append(data)
            if self.in_article:
                self.article_text.append(data)

    def handle_data(self, data):
        if not self.skipped:
            self.add(data)

    def text(self):
        body = self.article_text if self.article_seen else self.all_text
        chunks = [" ".join(line.split()) for line in "".join(body).splitlines()]
        title = " ".join("".join(self.title).split())
        text = "\n".join(filter(None, chunks))
        return "\n".join(filter(None, (title, text)))


def extract(body, content_type):
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type not in ("text/html", "application/xhtml+xml", "text/plain"):
        raise FetchError(f"Unsupported article content type: {media_type or '(missing)'}.")
    match = re.search(r"(?:^|;)\s*charset\s*=\s*[\"']?([^;\"'\s]+)", content_type, re.I)
    charset = match.group(1) if match else "utf-8"
    try:
        decoded = body.decode(charset, errors="strict")
    except (LookupError, UnicodeError) as exc:
        raise FetchError(f"Cannot decode article as {charset}: {exc}") from exc
    if media_type == "text/plain":
        text = decoded.strip()
    else:
        parser = ArticleParser()
        parser.feed(decoded)
        parser.close()
        text = parser.text()
        title = " ".join("".join(parser.title).split()).casefold()
        boilerplate = re.compile(
            r"(?:skip to (?:main )?content|loading[.\u2026]*|"
            r"(?:please )?enable javascript(?: to (?:run|view|use) (?:this )?(?:app|site|page))?[.!]?)",
            re.I,
        )
        if not any(line.casefold() != title and not boilerplate.fullmatch(line)
                   for line in text.splitlines()):
            raise ArticleContentError("The page contains only a title or navigation/loading text.")
    if not text:
        raise ArticleContentError("The article contains no readable text.")
    return text


def request(url, deadline, active):
    final_url, host, authority, target, port = parse_url(url)
    addresses = resolve(host, port, deadline)
    raw = None
    try:
        last_connect_error = None
        for family, socktype, proto, sockaddr in addresses:
            candidate = socket.socket(family, socktype, proto)
            active[0] = candidate
            try:
                candidate.settimeout(remaining(deadline))
                candidate.connect(sockaddr)
            except OSError as exc:
                candidate.close()
                active[0] = None
                last_connect_error = exc
                continue
            raw = candidate
            break
        if raw is None:
            raise last_connect_error
        raw.settimeout(remaining(deadline))
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        raw.settimeout(remaining(deadline))
        tls = context.wrap_socket(raw, server_hostname=host)
        active[0] = tls
        tls.settimeout(remaining(deadline))
        request_bytes = (
            f"GET {target} HTTP/1.1\r\nHost: {authority}\r\n"
            "Accept: text/html, application/xhtml+xml, text/plain\r\n"
            "Accept-Encoding: identity\r\nConnection: close\r\n\r\n"
        ).encode("ascii")
        tls.sendall(request_bytes)
        tls.settimeout(remaining(deadline))
        response = http.client.HTTPResponse(tls)
        response.begin()
        remaining(deadline)
        if response.status in REDIRECTS:
            location = response.getheader("Location")
            if not location:
                raise FetchError("Redirect response has no Location header.")
            return final_url, location, None
        if response.status != 200:
            raise HTTPStatusError(response.status)
        encoding = response.getheader("Content-Encoding", "identity").strip().lower()
        if encoding != "identity":
            raise FetchError(f"Encoded responses are not allowed: {encoding}.")
        length = response.getheader("Content-Length")
        if length is not None:
            if not length.isascii() or not length.isdigit():
                raise FetchError("Invalid Content-Length.")
            if len(length) > 20:
                raise FetchError("Invalid Content-Length.")
            if int(length) > MAX_BODY:
                raise FetchError("Article exceeds the 5 MiB response limit.")
        chunks = []
        size = 0
        while True:
            tls.settimeout(remaining(deadline))
            chunk = response.read1(min(65536, MAX_BODY + 1 - size))
            remaining(deadline)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_BODY:
                raise FetchError("Article exceeds the 5 MiB response limit.")
            chunks.append(chunk)
        if length is not None and size != int(length):
            raise FetchError("Article response was truncated.")
        return final_url, None, extract(b"".join(chunks), response.getheader("Content-Type", ""))
    except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
        raise FetchError(f"HTTPS request failed for {host}: {exc}") from exc
    finally:
        if active[0] is not None:
            active[0].close()
            active[0] = None


def fetch(url, timeout=TIME_LIMIT):
    deadline = time.monotonic() + timeout
    active = [None]
    result = queue.Queue(maxsize=1)
    inspected = set()

    def origin(value):
        _, host, _, _, port = parse_url(value)
        return host, port

    def follow(current, recovery_origin=None):
        for hop in range(MAX_REDIRECTS + 1):
            canonical, _, _, _, _ = parse_url(current)
            if recovery_origin is not None and origin(canonical) != recovery_origin:
                raise FetchError("Article recovery redirect must stay on the same HTTPS origin.")
            request_url = canonical.split("#", 1)[0]
            if recovery_origin is not None and request_url in inspected:
                return canonical, None, "URL already inspected."
            inspected.add(request_url)
            try:
                final_url, location, text = request(current, deadline, active)
            except ArticleContentError as exc:
                return canonical, None, str(exc)
            except HTTPStatusError as exc:
                if recovery_origin is None or exc.status not in (404, 410):
                    raise
                return canonical, None, str(exc)
            if location is None:
                return final_url, text, None
            if hop == MAX_REDIRECTS:
                raise FetchError("Too many redirects (maximum 5).")
            if re.search(r"[\x00-\x20\x7f\\]", location):
                raise FetchError("Invalid redirect Location.")
            current = urljoin(final_url, location)
        raise FetchError("Too many redirects.")

    def run():
        try:
            final_url, text, error = follow(url)
            if text is None:
                attempts = [f"{final_url}: {error}"]
                recovery_origin = origin(final_url)
                candidates = dict.fromkeys((urljoin(final_url, "llms.txt"),
                                            urljoin(final_url, "/llms.txt")))
                for candidate in candidates:
                    if candidate == final_url:
                        continue
                    recovered_url, text, error = follow(candidate, recovery_origin)
                    if text is not None:
                        final_url = recovered_url
                        break
                    attempts.append(f"{recovered_url}: {error}")
                if text is None:
                    raise ArticleContentError(
                        "No readable article after bounded same-site text recovery. "
                        + "Tried: " + "; ".join(attempts)
                        + " Inspect the supplied source type and relevant first-party content before declaring blocked-source."
                    )
            envelope = build_evidence_envelope(url, final_url, text)
            result.put((envelope, None))
        except (FetchError, EvidenceEnvelopeError) as exc:
            result.put((None, exc))

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    try:
        value, error = result.get(timeout=remaining(deadline))
    except queue.Empty as exc:
        if active[0] is not None:
            active[0].close()
        raise FetchError("The 30-second fetch deadline expired.") from exc
    if error:
        raise error
    remaining(deadline)
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Public HTTPS article URL (passed as data)")
    args = parser.parse_args(argv)
    try:
        result = fetch(args.url)
        validate_evidence_envelope(result)
    except (FetchError, EvidenceEnvelopeError) as exc:
        print(f"Article fetch failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
