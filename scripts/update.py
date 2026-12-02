import concurrent.futures as cf
import hashlib
import json
import sys
import time
import tomllib
import traceback
from collections import defaultdict
from pathlib import Path

import filters
import render
import sources

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "listings.json"
MANUAL = ROOT / "data" / "manual.json"
KEEP_CLOSED_DAYS = 60
WORKDAY_BUDGET = 15 * 60
ROLLING_FEEDS = {"github:jordan-belfort-ai", "himalayas"}
TITLE_ONLY = {"himalayas", "jobicy", "remotive", "remoteok", "workingnomads"}


def listing_id(j):
    key = j["url"].split("?")[0].rstrip("/").lower()
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def accept(j):
    level = filters.level_of(j["title"], j["level"])
    if not level:
        return None
    if not filters.is_tech(j["title"], "" if j["source"] in TITLE_ONLY else j["hint"]):
        return None
    loc = filters.classify_location(j["locations"], j["workplace"])
    if not loc:
        return None
    scope, mode = loc
    return {
        "id": listing_id(j),
        "company": filters.clean_company(j["company"]),
        "title": j["title"],
        "url": j["url"],
        "locations": j["locations"],
        "scope": scope,
        "mode": mode,
        "category": filters.categorize(j["title"], j["hint"]),
        "level": level,
        "ua": j["ua"],
        "salary": j["salary"],
        "posted": j["posted"],
        "source": j["source"],
    }


def run_source(name, fn):
    t = time.time()
    jobs = []
    try:
        for j in fn():
            jobs.append(j)
        print(f"  {name}: {len(jobs)} jobs ({time.time() - t:.0f}s)", flush=True)
        return name, jobs, None
    except Exception as e:
        print(f"  {name}: FAILED after {len(jobs)} jobs {e!r}", flush=True)
        return name, jobs, traceback.format_exc(limit=1)


def collect():
    companies = tomllib.loads((ROOT / "companies.toml").read_text(encoding="utf8"))["company"]
    tasks = [(f"{c['ats']}:{c['slug']}", lambda c=c: sources.ATS[c["ats"]](c)) for c in companies if c["ats"] != "workday"]
    tasks += [(f"justjoin.it:{lvl}", lambda lvl=lvl: sources.justjoin(lvl)) for lvl in ("intern", "junior", "mid", "senior")]
    tasks += [(f"nofluffjobs:{lvl}", lambda lvl=lvl: sources.nofluffjobs(lvl)) for lvl in sources.NFJ_LEVELS]
    tasks += [("pracuj.pl", sources.pracuj), ("himalayas", sources.himalayas), ("jobicy", sources.jobicy),
              ("remote-boards", sources.remote_boards), ("github", sources.github_lists)]
    workday = [(f"workday:{c['slug']}", lambda c=c: sources.workday(c)) for c in companies if c["ats"] == "workday"]

    def workday_serial():
        out = []
        deadline = time.time() + WORKDAY_BUDGET
        start = int(time.time() // 43200) % max(1, len(workday))
        for t in workday[start:] + workday[:start]:
            if time.time() > deadline:
                print(f"  {t[0]}: skipped, Workday time budget used up", flush=True)
                out.append((t[0], [], "skipped"))
                continue
            out.append(run_source(*t))
            time.sleep(5)
        return out

    results = {}
    with cf.ThreadPoolExecutor(12) as ex:
        wd = ex.submit(workday_serial)
        for name, jobs, err in ex.map(lambda t: run_source(*t), tasks):
            results[name] = (jobs, err)
        for name, jobs, err in wd.result():
            results[name] = (jobs, err)
    return results


def main():
    now = int(time.time())
    old = {x["id"]: x for x in json.loads(DATA.read_text(encoding="utf8"))} if DATA.exists() else {}
    results = collect()

    fresh = {}
    seen_roles = defaultdict(list)
    ok_sources = set()
    ordered = sorted(results.items(), key=lambda kv: kv[0].startswith("github"))
    failed = {name for name, (_, err) in results.items() if err}
    for name, (jobs, err) in ordered:
        if err is None:
            ok_sources.add(name)
        for j in jobs:
            item = accept(j)
            if not item:
                continue
            key = filters.title_key(item["title"])
            tokens = filters.company_tokens(item["company"])
            if item["id"] in fresh or any(tokens & t for t in seen_roles[key]):
                continue
            seen_roles[key].append(tokens)
            item["origin"] = name
            fresh[item["id"]] = item

    for m in json.loads(MANUAL.read_text(encoding="utf8")) if MANUAL.exists() else []:
        m = {"scope": "pl", "mode": "office", "category": "swe", "level": "intern", "ua": None, "salary": None, "posted": None,
             "source": "community", **m}
        m["id"] = m.get("id") or listing_id(m)
        m["origin"] = "manual"
        if m.get("active", True):
            fresh[m["id"]] = m

    merged = {}
    for id_, item in fresh.items():
        prev = old.get(id_, {})
        item["first_seen"] = prev.get("first_seen", now)
        item["posted"] = item.get("posted") or item["first_seen"]
        item["last_seen"] = now
        item["active"] = True
        item.pop("date_closed", None)
        merged[id_] = item
    for id_, prev in old.items():
        if id_ in merged:
            continue
        if prev.get("origin") in failed:
            merged[id_] = prev
            continue
        if prev.get("source") in ROLLING_FEEDS and prev.get("active") and now - prev["last_seen"] < 21 * 86400:
            merged[id_] = prev
            continue
        if prev.get("active"):
            prev["active"] = False
            prev["date_closed"] = now
        keep = KEEP_CLOSED_DAYS if prev.get("level", "intern") in ("intern", "junior") else 3
        if now - prev.get("date_closed", now) < keep * 86400:
            merged[id_] = prev

    listings = sorted(merged.values(), key=lambda x: (-(x.get("posted") or 0), x["company"].lower()))
    DATA.parent.mkdir(exist_ok=True)
    lines = ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in listings)
    DATA.write_text(f"[\n{lines}\n]\n", encoding="utf8", newline="\n")

    by_source = defaultdict(int)
    for x in listings:
        if x["active"]:
            by_source[x["origin"].split(":")[0]] += 1
    failed = sorted(failed)
    print(f"active listings: {sum(by_source.values())} {dict(by_source)}")
    if failed:
        print("failed sources:", ", ".join(failed))
    render.write_readme(ROOT, listings, now)
    return 0


if __name__ == "__main__":
    sys.exit(main())
