"""Validates the official-source knowledge base (stdlib only)."""

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import date
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KB = ROOT / "data" / "kb"
TOPICS = {
    "disruptions",
    "passenger_rights",
    "assistance",
    "security",
    "baggage",
    "passport_schengen",
    "transfer",
    "transport",
    "facilities",
    "lost_found",
    "checkin",
    "parking",
}
DOMAINS = (
    "schiphol.nl",
    "eur-lex.europa.eu",
    "europa.eu",
    "curia.europa.eu",
    "government.nl",
    "ilent.nl",
    "marechaussee.nl",
    "ns.nl",
)
FIELDS = {
    "id",
    "topic",
    "question_examples",
    "answer",
    "quote",
    "source_url",
    "source_title",
    "publisher",
    "retrieved_at",
    "location",
    "hours",
    "law_ref",
}
AGENT = "AskTheAirportKB/1.0 (official-source verification)"
MAX_QUOTE_WORDS = 50
MAX_PAGE_BYTES = 12_000_000
REQUEST_TIMEOUT = 45
MIN_INTERVAL = 1.1  # Seconds between requests to one site.
GONE = (404, 410)  # robots.txt answers that mean "no rules".


def allowed_url(url):
    """Whether url is HTTPS on one of the allowed official domains."""
    if not isinstance(url, str):
        return False
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    return (
        parsed.scheme == "https"
        and not parsed.username
        and not parsed.password
        and parsed.port in (None, 443)
        and any(host == domain or host.endswith("." + domain) for domain in DOMAINS)
    )


def normalize(text):
    """Returns text unescaped, case-folded, whitespace collapsed."""
    return re.sub(r"\s+", " ", unescape(text)).strip().casefold()


class PageText(HTMLParser):
    """Extracts rendered HTML text; script and JSON never count."""

    BLOCKS = {
        "address",
        "article",
        "aside",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "figcaption",
        "figure",
        "footer",
        "form",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "li",
        "main",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "tbody",
        "td",
        "th",
        "thead",
        "tr",
        "ul",
    }
    HIDDEN = {"script", "style", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = []
        self.title_parts = []
        self.in_title = False
        self.links = []

    def handle_starttag(self, tag, attrs):
        """Tracks hidden elements, the title, blocks and links."""
        if tag in self.HIDDEN:
            self.hidden.append(tag)
        if self.hidden:
            return
        if tag == "title":
            self.in_title = True
        if tag in self.BLOCKS:
            self.parts.append("\n")
        if tag == "a":
            self.links.extend(value for key, value in attrs if key == "href" and value)

    def handle_endtag(self, tag):
        """Closes hidden elements, the title and blocks."""
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag == "title":
            self.in_title = False
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        """Keeps visible text."""
        if not self.hidden:
            self.parts.append(data)
            if self.in_title:
                self.title_parts.append(data)

    @property
    def text(self):
        """The visible text of the page."""
        return "".join(self.parts)

    @property
    def title(self):
        """The page title."""
        return "".join(self.title_parts).strip()


class OfficialRedirect(urllib.request.HTTPRedirectHandler):
    """Follows redirects only to allowed domains, at a polite rate."""

    def __init__(self, client):
        self.client = client

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: PLR0913, PLR0917
        """Checks a redirect target before following it (urllib API)."""
        newurl = urllib.parse.urljoin(req.full_url, newurl)
        self.client.check_access(newurl)
        self.client.pause()
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class OfficialClient:
    """Serial, rate-limited requests that honour robots.txt."""

    def __init__(self):
        self.robots = {}
        self.last_request = 0.0
        self.interval = MIN_INTERVAL
        self.opener = urllib.request.build_opener(OfficialRedirect(self))
        self.loading_robots = False

    def pause(self):
        """Waits so requests stay `interval` seconds apart."""
        time.sleep(max(0.0, self.interval - (time.monotonic() - self.last_request)))
        self.last_request = time.monotonic()

    def check_access(self, url):
        """Raises ValueError unless the URL may be fetched."""
        if not allowed_url(url):
            raise ValueError("URL or redirect outside allowed HTTPS domains: " + url)
        if self.loading_robots:
            return
        parsed = urllib.parse.urlsplit(url)
        origin = parsed.scheme + "://" + parsed.netloc
        if origin not in self.robots:
            robots_url = origin + "/robots.txt"
            self.loading_robots = True
            try:
                try:
                    body, _, _, status = self._download(robots_url)
                    if not 200 <= status < 300:  # noqa: PLR2004 - any 2xx answer.
                        raise ValueError(f"robots.txt returned HTTP {status}: {origin}")
                except urllib.error.HTTPError as exc:
                    if exc.code in GONE:
                        body = ""
                    else:
                        raise
                parser = urllib.robotparser.RobotFileParser(robots_url)
                parser.parse(body.splitlines())
                self.robots[origin] = parser
            finally:
                self.loading_robots = False
        parser = self.robots[origin]
        if not parser.can_fetch(AGENT, url):
            raise ValueError("Disallowed by robots.txt: " + url)
        self.interval = max(MIN_INTERVAL, parser.crawl_delay(AGENT) or 0)
        rate = parser.request_rate(AGENT)
        if rate and rate.requests:
            self.interval = max(self.interval, rate.seconds / rate.requests)

    def _download(self, url):
        self.pause()
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": AGENT,
                "Accept": "text/html,application/xhtml+xml,text/plain",
                "Accept-Language": "en",
            },
        )
        with self.opener.open(request, timeout=REQUEST_TIMEOUT) as response:
            body = response.read(MAX_PAGE_BYTES + 1)
            if len(body) > MAX_PAGE_BYTES:
                raise ValueError("Page exceeds 12 MB limit: " + url)
            content_type = response.headers.get_content_type()
            encoding = response.headers.get_content_charset() or "utf-8"
            return body.decode(encoding), response.url, content_type, response.status

    def fetch(self, url):
        """Downloads a page; returns (parsed text, final URL)."""
        self.check_access(url)
        body, final_url, content_type, status = self._download(url)
        if status != 200:  # noqa: PLR2004 - only a plain 200 counts.
            raise ValueError(f"Page returned HTTP {status}: {url}")
        if content_type not in ("text/html", "application/xhtml+xml", "text/plain"):
            raise ValueError("Unsupported page content type: " + content_type)
        if not body.strip():
            raise ValueError("Empty page: " + url)
        parser = PageText()
        if content_type == "text/plain":
            parser.parts.append(body)
        else:
            parser.feed(body)
        return parser, final_url


def is_date(value):
    """Whether value is a valid YYYY-MM-DD date string."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def nonempty(value):
    """Whether value is a string with visible characters."""
    return isinstance(value, str) and bool(value.strip())


def reject_constant(value):
    """Rejects NaN and Infinity, which JSON does not allow."""
    raise ValueError("Invalid JSON constant: " + value)


def unique_object(pairs):
    """Builds a dict, rejecting duplicate keys."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key: " + key)
        result[key] = value
    return result


def read_json(text):
    """Parses strict JSON: no duplicate keys, NaN or Infinity."""
    return json.loads(text, parse_constant=reject_constant, object_pairs_hook=unique_object)


def _check_location(location, label):
    """Returns the problems of an entry's location object."""
    if not isinstance(location, dict) or set(location) != {"terminal", "side", "near"}:
        return [f"{label}: invalid location object"]
    errors = []
    if location["side"] not in (None, "airside", "landside"):
        errors.append(f"{label}: invalid location.side")
    for field in ("terminal", "near"):
        if location[field] is not None and not nonempty(location[field]):
            errors.append(f"{label}: location.{field} must be a string or null")
    return errors


def _check_id(entry, label, seen):
    """Returns the problems of the topic and id; records the id."""
    errors = []
    identifier = entry.get("id")
    topic = entry.get("topic")
    if not isinstance(topic, str) or topic not in TOPICS:
        errors.append(f"{label}: invalid topic")
    if not isinstance(identifier, str) or not re.fullmatch(
        re.escape(str(topic)) + r"-[a-z0-9]+(?:-[a-z0-9]+)*-\d{3}", identifier
    ):
        errors.append(f"{label}: invalid id")
    elif identifier in seen:
        errors.append(f"{label}: duplicate id {identifier}")
    else:
        seen.add(identifier)
    return errors


def _check_entry(entry, label, seen):
    """Returns the problems of one entry; records its id in `seen`."""
    errors = []
    missing = FIELDS - entry.keys()
    if missing:
        errors.append(f"{label}: missing fields {sorted(missing)}")
    errors += _check_id(entry, label, seen)
    for field in ("answer", "quote", "source_title", "publisher"):
        if not nonempty(entry.get(field)):
            errors.append(f"{label}: {field} must be a nonempty string")
    questions = entry.get("question_examples")
    if not isinstance(questions, list) or not questions or not all(map(nonempty, questions)):
        errors.append(f"{label}: question_examples must contain nonempty strings")
    quote = entry.get("quote")
    if isinstance(quote, str) and not 1 <= len(quote.split()) <= MAX_QUOTE_WORDS:
        errors.append(
            f"{label}: quote must contain 1-{MAX_QUOTE_WORDS} whitespace-separated words"
        )
    try:
        if not allowed_url(entry.get("source_url")):
            errors.append(f"{label}: source URL outside allowed HTTPS domains")
    except ValueError:
        errors.append(f"{label}: malformed source URL")
    if not is_date(entry.get("retrieved_at")):
        errors.append(f"{label}: invalid retrieved_at date")
    errors += _check_location(entry.get("location"), label)
    for field in ("hours", "law_ref"):
        if entry.get(field) is not None and not nonempty(entry[field]):
            errors.append(f"{label}: {field} must be a string or null")
    return errors


def _read_entries(kb):
    """Reads and checks entries.jsonl.

    Returns:
        A tuple (entries, errors); entries is None if the file is
        unreadable.
    """
    try:
        lines = (kb / "entries.jsonl").read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        return None, ["Cannot read entries.jsonl: " + str(exc)]
    errors = []
    entries = []
    seen = set()
    for line_number, line in enumerate(lines, 1):
        label = f"line {line_number}"
        try:
            entry = read_json(line)
        except ValueError as exc:
            errors.append(f"{label}: invalid JSON: {exc}")
            continue
        if not isinstance(entry, dict):
            errors.append(f"{label}: expected an object")
            continue
        entries.append(entry)
        errors += _check_entry(entry, label, seen)
    if not entries:
        errors.append("No entries found")
    return entries, errors


def _check_source(source):
    """Raises ValueError if a sources.json record is invalid."""
    required = {"url", "title", "publisher", "retrieved_at"}
    if (
        not isinstance(source, dict)
        or not required <= source.keys()
        or source.keys() - required - {"method", "snapshot_sha256"}
    ):
        raise ValueError("invalid source object")
    method = source.get("method", "http")
    if method not in ("http", "browser"):
        raise ValueError("invalid source method")
    if method == "browser":
        if not isinstance(source.get("snapshot_sha256"), str) or not re.fullmatch(
            r"[0-9a-f]{64}", source["snapshot_sha256"]
        ):
            raise ValueError("invalid browser snapshot hash")
    elif "snapshot_sha256" in source:
        raise ValueError("HTTP source cannot have a browser snapshot hash")
    if not allowed_url(source["url"]) or not all(
        nonempty(source[key]) for key in ("title", "publisher")
    ):
        raise ValueError("invalid source metadata")
    if not is_date(source["retrieved_at"]):
        raise ValueError("invalid source date")


def _read_sources(kb, entries):
    """Reads sources.json and checks each entry's source against it.

    Returns:
        A tuple (sources by URL, errors).
    """
    sources = {}
    errors = []
    try:
        registry = read_json((kb / "sources.json").read_text(encoding="utf-8"))
        if not isinstance(registry, list):
            raise ValueError("expected an array")
        for source in registry:
            _check_source(source)
            if source["url"] in sources:
                raise ValueError("duplicate source URL")
            sources[source["url"]] = source
        for entry in entries:
            source = sources.get(entry.get("source_url"))
            if source is None:
                errors.append(f"{entry.get('id')}: source absent from sources.json")
            elif any(
                entry.get(field) != source[key]
                for field, key in (
                    ("source_title", "title"),
                    ("publisher", "publisher"),
                    ("retrieved_at", "retrieved_at"),
                )
            ):
                errors.append(f"{entry.get('id')}: source metadata disagrees with sources.json")
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        errors.append("Invalid sources.json: " + str(exc))
    return sources, errors


def _page_text(client, source, kb, strict, errors):  # noqa: PLR0913, PLR0917
    """Returns the normalised text of a source page, or None to skip it.

    Browser sources come from their saved snapshot; HTTP sources are
    downloaded. A missing snapshot is an error in strict mode, else a
    warning.
    """
    url = source["url"]
    if source.get("method", "http") != "browser":
        page, _ = client.fetch(url)
        return normalize(page.text)
    digest = source["snapshot_sha256"]
    snapshot = kb / "_cache" / "snapshots" / (digest + ".txt")
    if not snapshot.is_file():
        message = f"Missing browser snapshot for {url}: {snapshot}"
        if strict:
            errors.append(message)
        else:
            print("WARNING: " + message, flush=True)
        return None
    saved = snapshot.read_bytes()
    if hashlib.sha256(saved).hexdigest() != digest:
        raise ValueError("Browser snapshot SHA-256 mismatch")
    print(f"browser-snapshot {source['retrieved_at']} {url}", flush=True)
    return normalize(saved.decode("utf-8"))


def _check_page(entries, url, page_text):
    """Returns the entries whose quoted text is not on the page."""
    errors = []
    for entry in entries:
        if entry["source_url"] != url:
            continue
        if normalize(entry["quote"]) not in page_text:
            errors.append(f"{entry['id']}: quote not found on {url}")
        # Location and hours must also be literal source text if given.
        for field, value in (
            ("location.near", entry["location"]["near"]),
            ("location.terminal", entry["location"]["terminal"]),
            ("hours", entry["hours"]),
        ):
            if value is not None and normalize(value) not in page_text:
                errors.append(f"{entry['id']}: {field} not found on page")
    return errors


def _verify_online(entries, sources, kb, strict):
    """Checks every quote against its page; returns the problems."""
    errors = []
    client = OfficialClient()
    for url in sorted({entry["source_url"] for entry in entries}):
        try:
            page_text = _page_text(client, sources[url], kb, strict, errors)
            if page_text is None:
                continue
            errors += _check_page(entries, url, page_text)
            print("Checked " + url, flush=True)
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f"Cannot verify {url}: {exc}")
    return errors


def validate(online=False, kb=KB, strict=False):
    """Validates the knowledge base.

    Args:
        online: Also check every quote against its source page.
        kb: Folder with entries.jsonl and sources.json.
        strict: Treat missing browser snapshots as errors.

    Returns:
        A tuple (errors, number of entries, number of sources).
    """
    entries, errors = _read_entries(kb)
    if entries is None:
        return errors, 0, 0
    sources, source_errors = _read_sources(kb, entries)
    errors += source_errors
    if online and not errors:
        errors += _verify_online(entries, sources, kb, strict)
    return errors, len(entries), len(sources)


def main():
    """Runs the validator from the command line; returns exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--online", action="store_true", help="verify HTTP pages or saved browser snapshots"
    )
    parser.add_argument(
        "--strict", action="store_true", help="treat missing browser snapshots as errors"
    )
    args = parser.parse_args()
    errors, count, source_count = validate(args.online, strict=args.strict)
    if errors:
        for error in errors:
            print("ERROR: " + error)
        print(f"FAIL: {len(errors)} error(s); {count} entries; {source_count} sources")
        return 1
    mode = "online" if args.online else "offline"
    print(f"PASS ({mode}): {count} entries; {source_count} sources; 0 errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
