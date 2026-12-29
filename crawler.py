"""Watch news pages and push a phone alert when an update contains a keyword.

  python crawler.py            check once (first run only records the pages)
  python crawler.py --dry-run  show what would be sent; sends and saves nothing
  python crawler.py --test     send one test notification
"""
import json
import os
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "config.json"
STATE = HERE / "state.json"
MAX_LINKS = 5  # per notification
FAILURES_BEFORE_WARNING = 6  # failed checks in a row


def normalize(text):
    """Ignore case and accents, so ΕΙΣΙΤΗΡΙΑ matches εισιτήρια."""
    text = unicodedata.normalize("NFD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def fetch_items(url):
    """Return {article link: {"title", "summary"}} for a news page."""
    r = requests.get(url, timeout=30, headers={"User-Agent": "ticket-watcher/1.0"})
    r.raise_for_status()
    items = {}
    for tile in BeautifulSoup(r.content, "html.parser").select("article.postTiles"):
        link = tile.select_one(".postTitle a[href]")
        if not link:
            continue
        summary = tile.select_one(".postSummary")
        items[urljoin(url, link["href"])] = {
            "title": " ".join(link.get_text().split()),
            "summary": " ".join(summary.get_text().split()) if summary else "",
        }
    if not items:
        raise RuntimeError("no articles found; the site layout may have changed")
    return items


def find_matches(old, new, keywords):
    """New articles, or edited ones, whose new text contains a keyword."""
    wanted = [normalize(k) for k in keywords if k.strip()]
    matches = []
    for link, item in new.items():
        before = old.get(link, {})
        changed = " ".join(v for k, v in item.items() if v != before.get(k))
        if changed and any(k in normalize(changed) for k in wanted):
            matches.append((link, item["title"]))
    return matches


def compose(matches):
    lines = [f"{title}\n{link}" for link, title in matches[:MAX_LINKS]]
    if len(matches) > MAX_LINKS:
        lines.append(f"+{len(matches) - MAX_LINKS} more")
    return "\n\n".join(lines)


def notify(title, message, link=None):
    payload = {
        "topic": os.environ["NTFY_TOPIC"],
        "title": title,
        "message": message,
        "priority": 5,
    }
    if link:
        payload["click"] = link
    r = requests.post("https://ntfy.sh", json=payload, timeout=30)
    if not r.ok:
        raise RuntimeError(f"ntfy refused the notification ({r.status_code})")


def save(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE)


def main(args):
    dry = "--dry-run" in args
    if not os.environ.get("NTFY_TOPIC") and not dry:
        sys.exit("Missing setting: NTFY_TOPIC")
    if "--test" in args:
        notify("Ticket watcher", "Test notification: it works")
        print("Test notification sent")
        return 0

    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    now = datetime.now(ZoneInfo(config["timezone"]))
    print(now.strftime("--- %Y-%m-%d %H:%M"))
    failures = state.setdefault("_failures", {})
    warn = False
    for site in config["sites"]:
        name, url = site["name"], site["url"]
        old = state.get(url)
        # Before the start date the remembered page is left as it is, so the
        # first real check also catches anything published in the meantime.
        if old is not None and now.date() < date.fromisoformat(site["start"]):
            print(f"{name}: waiting until {site['start']}")
            continue
        try:
            new = fetch_items(url)
            if old is None:
                print(f"{name}: first run, recorded {len(new)} articles")
                old = {}
            else:
                matches = find_matches(old, new, site["keywords"])
                changed = sum(old.get(k) != v for k, v in new.items())
                print(f"{name}: {changed} new or edited, {len(matches)} with a keyword")
                if matches:
                    body = compose(matches)
                    print(body)
                    if not dry:
                        notify(f"{name}: new match", body, matches[0][0])
            # Saved only after the alert went out, so a failed send is retried.
            state[url] = {**old, **new}
            failures[url] = 0
        except Exception as e:
            failures[url] = failures.get(url, 0) + 1
            print(f"{name}: ERROR {e}")
            if failures[url] == FAILURES_BEFORE_WARNING and not dry:
                warn = True  # fail the run once, so GitHub reports it too
                try:
                    notify("Ticket watcher", f"{name} checks keep failing")
                except Exception as warn_error:
                    print(f"{name}: could not send the warning: {warn_error}")
        if not dry:
            save(state)
    return 1 if warn else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
