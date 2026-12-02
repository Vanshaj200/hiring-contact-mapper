"""Fetch ONE job from Greenhouse's documented public Job Board JSON API. No HTML scraping."""

from __future__ import annotations

import html
import json
import re
import urllib.request
from urllib.parse import urlparse

API = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs/{job_id}"
ALLOWED_HOSTS = {"boards.greenhouse.io", "job-boards.greenhouse.io"}


def parse_greenhouse_url(url: str) -> tuple[str, str]:
    u = urlparse(url)
    if u.netloc.lower() not in ALLOWED_HOSTS:
        raise ValueError(
            "Only public Greenhouse board URLs are supported; paste the JD text instead."
        )
    m = re.match(r"^/([\w-]+)/jobs/(\d+)", u.path)
    if not m:
        raise ValueError("Expected URL like https://boards.greenhouse.io/<board>/jobs/<id>")
    return m.group(1), m.group(2)


def html_to_text(s: str) -> str:
    s = html.unescape(s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\n\s*\n+", "\n", html.unescape(s)).strip()


def fetch_greenhouse(url: str, opener=urllib.request.urlopen) -> dict:
    token, job_id = parse_greenhouse_url(url)
    req = urllib.request.Request(
        API.format(token=token, job_id=job_id), headers={"User-Agent": "hiring-contact-mapper/0.1"}
    )
    with opener(req, timeout=15) as r:
        data = json.load(r)
    return {
        "title": data.get("title", ""),
        "location": (data.get("location") or {}).get("name", ""),
        "text": html_to_text(data.get("content", "")),
        "url": data.get("absolute_url", url),
    }
