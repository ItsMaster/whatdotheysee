import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

PROVIDER_ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError)


def host(url):
    """Hostname without a leading `www.`."""
    return urlsplit(url).hostname.removeprefix("www.")


def web_url(url):
    try:
        parts = urlsplit(url)
        return parts.scheme in ("http", "https") and bool(parts.hostname)
    except ValueError:
        return False


def google_search(db, term, region, api_key):
    key = json.dumps([term, region])
    now = int(time.time())
    cached = db.execute("SELECT data FROM lite_cache WHERE key=%s AND expires>%s", (key, now)).fetchone()
    if cached:
        return json.loads(cached[0])

    citations = []
    options = dict(engine="google", q=term, hl="en", device="desktop", api_key=api_key)
    if region:
        options["location"] = region
    params = urlencode(options)
    with urlopen("https://serpapi.com/search.json?" + params, timeout=10) as response:
        data = json.load(response)
    if "error" in data or data.get("search_metadata", {}).get("status") != "Success":
        raise ValueError("Search failed")
    items = data.get("organic_results", [])
    overview = data.get("ai_overview") or {}
    for ref in overview.get("references") or []:
        link = ref.get("link")
        if link and web_url(link) and link not in citations:
            citations.append(link)

    results = []
    seen = set()
    for item in items[:10]:
        url = item["link"]
        rank = item["position"]
        if url in seen or not web_url(url) or not 1 <= rank <= 10:
            continue
        seen.add(url)
        results.append([url, rank, item["title"], item.get("snippet", "")])

    with db.transaction():
        db.execute("DELETE FROM lite_cache WHERE expires <= %s", (now,))
        db.execute("""
            INSERT INTO lite_cache VALUES (%s, %s, %s)
            ON CONFLICT(key) DO UPDATE SET data=excluded.data, expires=excluded.expires
        """, (key, json.dumps([results, citations]), now + 3600))
    return results, citations


def brave_search(query, key):
    params = urlencode(dict(q=query, count=10, search_lang="en", text_decorations="false",
                            result_filter="web"))
    request = Request("https://api.search.brave.com/res/v1/web/search?" + params,
                      headers={"X-Subscription-Token": key, "Accept": "application/json"})
    with urlopen(request, timeout=10) as response:
        data = json.load(response)
    if "error" in data or ("web" not in data and data.get("type") != "search"):
        raise ValueError("Brave search failed")
    results = []
    seen = set()
    for rank, item in enumerate(data.get("web", {}).get("results", [])[:10], 1):
        url = item["url"]
        if web_url(url) and url not in seen:
            results.append((url, rank, item["title"], item.get("description", "")))
            seen.add(url)
    return results


def ai_providers():
    keys = {"OpenAI": "OPENAI_API_KEY", "Perplexity": "PERPLEXITY_API_KEY"}
    return {name: os.environ[key] for name, key in keys.items() if os.getenv(key)}


def ask(provider, key, term, region):
    prompt = (f"Search the web for {term!r}. Location: {region or 'anywhere'}. "
              "Give a short answer citing relevant sites.")
    if provider == "OpenAI":
        url = "https://api.openai.com/v1/responses"
        body = dict(model="gpt-4.1-mini", input=prompt, store=False,
                    tools=[{"type": "web_search"}], tool_choice="required")
    else:
        url = "https://api.perplexity.ai/chat/completions"
        body = dict(model="sonar", messages=[{"role": "user", "content": prompt}])
    request = Request(url, data=json.dumps(body).encode(),
                      headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=20) as response:
            data = json.load(response)
        if provider == "OpenAI":
            if data["status"] != "completed":
                return None
            links = [a["url"] for item in data["output"] if item["type"] == "message"
                     for part in item["content"] for a in part.get("annotations", [])
                     if a["type"] == "url_citation"]
        else:
            if not data["choices"][0]["message"]["content"]:
                return None
            links = data.get("citations", [])
        return list(dict.fromkeys(link for link in links if isinstance(link, str) and web_url(link)))
    except PROVIDER_ERRORS:
        return None


def ai_answers(term, region, providers):
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {name: pool.submit(ask, name, key, term, region) for name, key in providers.items()}
        return {name: job.result() for name, job in jobs.items()}


def compare(groups, website, sources):
    sites = {}

    def site_for(domain):
        return sites.setdefault(domain, dict(host=domain, hits=0, top=0, best=None, cited=0, matches=[]))

    for group in groups:
        positions = {}
        for url, rank, *_ in group["results"]:
            positions.setdefault(host(url), []).append((rank, url))
        group["rank"] = None
        for domain, pages in positions.items():
            pages.sort()
            best = pages[0][0]
            if domain == website:
                group["rank"] = best
            site = site_for(domain)
            site["hits"] += 1
            site["top"] += best <= 3
            site["best"] = min(best, site["best"] or best)
            site["matches"].append(dict(term=group["engine"], positions=pages))

    failures = 0
    for provider, links in sources.items():
        if links is None:
            failures += 1
            continue
        domains = {}
        for url in links:
            domains.setdefault(host(url), []).append(url)
        for domain, urls in domains.items():
            site = site_for(domain)
            site["cited"] += 1
            site["matches"].append(dict(term=provider, urls=urls))

    ordered = sorted(sites.values(), key=lambda s: (-s["hits"], s["best"] or 11, s["host"]))
    return dict(website=website, target=sites.get(website), sites=ordered, total=len(groups),
                answers=len(sources) - failures, failures=failures)
