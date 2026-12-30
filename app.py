"""WhatDoTheySee Lite. OpenAI Codex adapted the Flask routes, input checks and quotas."""

import argparse
import hmac
import json
import os
import re
import secrets
import time
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import psycopg
from flask import Flask, abort, render_template, request, session
from flask_wtf.csrf import CSRFProtect

import search

root = Path(__file__).parent
env_file = root / ".env"
if env_file.is_file():
    for line in env_file.read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and name.strip().isidentifier():
            os.environ.setdefault(name.strip(), value.strip().strip("'\""))

database = os.getenv("DATABASE_URL")
api_key = os.getenv("SERPAPI_KEY")
brave_key = os.getenv("BRAVE_SEARCH_API_KEY")
if (api_key or brave_key) and not database:
    raise RuntimeError("Set DATABASE_URL for live search quotas and caching.")
if (api_key or brave_key or os.getenv("VERCEL")) and not os.getenv("SECRET_KEY"):
    raise RuntimeError("Set a persistent SECRET_KEY for live searches and deployments.")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_NAME="wdts_lite", SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.getenv("VERCEL")), SESSION_REFRESH_EACH_REQUEST=False,
    PERMANENT_SESSION_LIFETIME=timedelta(days=30), MAX_CONTENT_LENGTH=16384,
)
CSRFProtect(app)
locations = json.loads((root / "static/locations.json").read_text(encoding="utf-8"))


def connect():
    return psycopg.connect(database, autocommit=True, prepare_threshold=None, connect_timeout=10)


def initialize():
    if not database:
        print("Manual search mode. No database required.")
        return
    with connect() as db, db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(11)")
        db.execute((root / "schema.sql").read_text(encoding="utf-8"))


def identifier(value):
    return hmac.digest(app.secret_key.encode(), value.encode(), "sha256").hex()


def reserve_search(db):
    visitor = identifier(request.remote_addr)
    browser = identifier(session["browser"])
    now = int(time.time())
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(12)")
        db.execute("DELETE FROM lite_usage WHERE created_at <= %s", (now - 86400,))
        counts = db.execute("""
            SELECT count(*) FILTER (WHERE visitor=%s), count(*) FILTER (WHERE browser=%s)
            FROM lite_usage WHERE visitor=%s OR browser=%s
        """, (visitor, browser, visitor, browser)).fetchone()
        if max(counts) >= 5:
            return False
        db.execute("INSERT INTO lite_usage(visitor, browser, created_at) VALUES (%s,%s,%s)",
                   (visitor, browser, now))
    return True


@app.after_request
def protect_results(response):
    if request.method == "POST":
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


@app.get("/privacy")
def privacy():
    return render_template("privacy.html", contact=os.getenv("PRIVACY_EMAIL"))


@app.get("/sample")
def sample():
    studio = "https://studio.example/"
    directory = "https://directory.example/noida"
    guide = "https://guide.example/studios"
    rankings = {
        "Google": [directory, studio, guide, studio + "work"],
        "Brave": [guide, directory, "https://awards.example/", studio + "work"],
    }
    groups = [dict(engine=name, results=[(url, pos) for pos, url in enumerate(urls, 1)])
              for name, urls in rankings.items()]
    sources = {"OpenAI": [studio, guide], "Perplexity": [directory]}
    insights = search.compare(groups, "studio.example", sources)
    return render_template("sample.html", groups=groups, insights=insights)


def selected_region():
    code = request.form.get("country", "")
    state = request.form.get("state", "")
    if not code and not state:
        return ""
    place = locations.get(code)
    if not place or (state and state not in place["states"]):
        abort(400, "Choose a valid country and state combination.")
    if state:
        return f"{place['states'][state]}, {place['name']}"
    return place["name"]


def business_website():
    value = request.form.get("website", "").strip()
    if not value:
        return ""
    try:
        url = urlsplit(value if "://" in value else "https://" + value)
        if url.scheme not in ("http", "https") or url.username is not None or url.port is not None:
            return None
        host = (url.hostname or "").rstrip(".").removeprefix("www.").encode("idna").decode()
    except ValueError:
        return None
    if len(host) <= 253 and re.fullmatch(
        r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}", host
    ):
        return host
    return None


def contact_matches(results, phone, email):
    matches = {}
    for url, _, title, snippet in results:
        text = f"{title}\n{snippet}"
        if phone and any(re.sub(r"\D", "", number) == phone
                         for number in re.findall(r"\d[\d ().-]*\d", text)):
            matches.setdefault(url, []).append("Phone matches")
        if email and re.search(r"(?<![\w.+-])" + re.escape(email) + r"(?![\w-]|\.\w)", text, re.I):
            matches.setdefault(url, []).append("Email matches")
    return matches


def google_link(query):
    return "https://www.google.com/search?" + urlencode({"q": query})


def discovery_form_error(term, website, phone, email):
    """Return the first validation message for the Discovery form, or None if valid."""
    digits = re.sub(r"\D", "", phone)
    if (not re.fullmatch(r"[\w &.,'’+-]{1,80}", term) or not any(c.isalpha() for c in term)
            or sum(c.isdigit() for c in term) >= 7):
        return "Enter a business name. Leave out email addresses and phone numbers."
    if not website:
        return "Enter a website like example.com."
    if phone and (not re.fullmatch(r"\+?[0-9 ().-]{1,31}", phone) or not 7 <= len(digits) <= 15):
        return "Enter a phone number with 7 to 15 digits."
    if email and (len(email) > 254 or not re.fullmatch(r"[^@\s<>,;]+@[^@\s<>,;.]+(?:\.[^@\s<>,;.]+)+", email)):
        return "Enter a valid email address."
    return None


def search_engines(db, engines, query, region, phone, email):
    """Query each configured engine and return `(groups, failures, overview_citations)`."""
    digits = re.sub(r"\D", "", phone)
    groups = []
    failures = []
    overview = []
    for engine in engines:
        try:
            if engine == "Google":
                results, overview = search.google_search(db, query, region, api_key)
            else:
                results = search.brave_search(query, brave_key)
        except search.PROVIDER_ERRORS:
            failures.append(engine)
            continue
        groups.append(dict(engine=engine, results=results,
                           matches=contact_matches(results, digits, email)))
    return groups, failures, {"Google AI Overview": overview} if overview else {}


@app.route("/discovery", methods=["GET", "POST"])
@app.route("/", methods=["GET", "POST"])
def discovery():
    engines = [name for name, key in (("Google", api_key), ("Brave", brave_key)) if key]
    if engines and request.method != "POST" and "browser" not in session:
        session.permanent = True
        session["browser"] = secrets.token_hex(24)

    term = request.form.get("term", "").strip()
    region = selected_region()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    fields = dict(term=term, region=region, locations=locations, engines=engines,
                  providers=search.ai_providers() if engines else {})

    def page(status=200, **results):
        return render_template("discovery.html", **fields, **results), status

    if request.method != "POST":
        return page()
    if set(request.form) - {"csrf_token", "term", "website", "country", "state", "phone", "email", "ai"}:
        abort(400)
    website = business_website()
    error = discovery_form_error(term, website, phone, email)
    if error:
        return page(400, error=error)

    query = f"{term} {region}".strip()
    fields["site_url"] = google_link(f"{query} site:{website}")
    if not engines:
        return page(google_url=google_link(query))
    if "browser" not in session:
        return page(400, error="Enable cookies and reload the form before searching.")
    try:
        with connect() as db:
            if not reserve_search(db):
                return page(429, error="This browser or network has used its five searches in the last 24 hours.")
            groups, failures, sources = search_engines(db, engines, query, region, phone, email)
    except psycopg.Error:
        return page(503, error="Live search is temporarily unavailable. Try again later.")

    if not groups:
        return page(502, error="Search unavailable. Please try again later.", google_url=google_link(query))
    if "ai" in request.form and fields["providers"]:
        sources.update(search.ai_answers(term, region, fields["providers"]))
    if not any(group["results"] for group in groups):
        fields["google_url"] = google_link(query)
    return page(groups=groups, failures=failures, insights=search.compare(groups, website, sources))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--init-db", action="store_true")
    if parser.parse_args().init_db:
        initialize()
    else:
        app.run(port=int(os.getenv("PORT", "5001")))
