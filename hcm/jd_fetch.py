"""Fetch ONE job from the documented public JSON APIs of Greenhouse or Lever. No HTML scraping."""

from __future__ import annotations

import html
import json
import re
import urllib.request
from urllib.parse import urlparse

API = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs/{job_id}"
ALLOWED_HOSTS = {"boards.greenhouse.io", "job-boards.greenhouse.io"}
LEVER_API = {
    "jobs.lever.co": "https://api.lever.co/v0/postings/{site}/{job_id}?mode=json",
    "jobs.eu.lever.co": "https://api.eu.lever.co/v0/postings/{site}/{job_id}?mode=json",
}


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


def parse_lever_url(url: str) -> tuple[str, str, str]:
    u = urlparse(url)
    host = u.netloc.lower()
    if host not in LEVER_API:
        raise ValueError("Only public Lever job URLs (jobs.lever.co) are supported.")
    m = re.match(r"^/([\w.-]+)/([0-9a-f-]{36})", u.path)
    if not m:
        raise ValueError("Expected URL like https://jobs.lever.co/<site>/<posting-id>")
    return host, m.group(1), m.group(2)


def fetch_lever(url: str, opener=urllib.request.urlopen) -> dict:
    host, site, job_id = parse_lever_url(url)
    req = urllib.request.Request(
        LEVER_API[host].format(site=site, job_id=job_id),
        headers={"User-Agent": "hiring-contact-mapper/0.1", "Accept": "application/json"},
    )
    with opener(req, timeout=15) as r:
        data = json.load(r)
    cats = data.get("categories") or {}
    text = data.get("descriptionPlain") or html_to_text(data.get("description", ""))
    for item in data.get("lists") or []:
        text += "\n" + item.get("text", "") + "\n" + html_to_text(item.get("content", ""))
    text += "\n" + (data.get("additionalPlain") or "")
    if cats.get("team"):
        text = f"Join the {cats['team']} team.\n" + text
    return {
        "title": data.get("text", ""),
        "location": cats.get("location", ""),
        "text": text.strip(),
        "url": data.get("hostedUrl", url),
    }


def fetch_job(url: str, opener=urllib.request.urlopen) -> dict:
    host = urlparse(url).netloc.lower()
    if host in LEVER_API:
        return fetch_lever(url, opener)
    return fetch_greenhouse(url, opener)
