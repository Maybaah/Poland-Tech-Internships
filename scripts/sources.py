import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import filters

UA = "Mozilla/5.0 (compatible; poland-tech-internships/1.0; +https://github.com)"


def http_json(url, data=None, headers=None, retries=4):
    hdrs = {"User-Agent": UA, "Accept": "application/json"}
    hdrs.update(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        hdrs.setdefault("Content-Type", "application/json")
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=body, headers=hdrs)
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(5 * (attempt + 1) ** 2)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt < retries - 1:
                time.sleep(5)
                continue
            raise


def iso_ts(value):
    if not value:
        return None
    try:
        return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())
    except ValueError:
        return None


def job(source, company, title, url, locations, *, workplace=None, posted=None, ua=None, salary=None, hint="",
        level=None):
    return {
        "source": source,
        "company": company.strip(),
        "title": " ".join(title.split()),
        "url": url,
        "locations": [l for l in (x.strip() for x in locations if x) if l],
        "workplace": workplace,
        "posted": posted,
        "ua": ua,
        "salary": salary,
        "hint": hint,
        "level": level,
    }


def greenhouse(c):
    d = http_json(f"https://boards-api.greenhouse.io/v1/boards/{c['slug']}/jobs")
    for j in d["jobs"]:
        yield job("greenhouse", c["name"], j["title"], j["absolute_url"], [j.get("location", {}).get("name", "")],
                  posted=iso_ts(j.get("first_published") or j.get("updated_at")))


def lever(c, host="api.lever.co"):
    d = http_json(f"https://{host}/v0/postings/{c['slug']}?mode=json")
    for j in d:
        cats = j.get("categories", {})
        locs = cats.get("allLocations") or [cats.get("location", "")]
        wp = {"remote": "remote", "hybrid": "hybrid", "on-site": "office"}.get(j.get("workplaceType"))
        yield job("lever", c["name"], j["text"], j["hostedUrl"], locs, workplace=wp,
                  posted=(j.get("createdAt") or 0) // 1000 or None, hint=cats.get("team", ""),
                  level="intern" if "intern" in (cats.get("commitment") or "").lower() else None)


def lever_eu(c):
    return lever(c, "api.eu.lever.co")


def ashby(c):
    d = http_json(f"https://api.ashbyhq.com/posting-api/job-board/{c['slug']}")
    for j in d["jobs"]:
        if not j.get("isListed", True):
            continue
        locs = [j.get("location", "")] + [s.get("location", "") for s in j.get("secondaryLocations") or []]
        country = (j.get("address") or {}).get("postalAddress", {}).get("addressCountry")
        if country:
            locs.append(country)
        wp = {"Remote": "remote", "Hybrid": "hybrid", "OnSite": "office"}.get(j.get("workplaceType"))
        yield job("ashby", c["name"], j["title"], j["jobUrl"], locs, workplace=wp, posted=iso_ts(j.get("publishedAt")),
                  hint=j.get("department") or "", level="intern" if j.get("employmentType") == "Intern" else None)


def smartrecruiters(c):
    offset = 0
    while True:
        d = http_json(f"https://api.smartrecruiters.com/v1/companies/{c['slug']}/postings?country=pl&limit=100&offset={offset}")
        for j in d["content"]:
            loc = j.get("location") or {}
            wp = "remote" if loc.get("remote") else "hybrid" if loc.get("hybrid") else "office"
            exp = (j.get("experienceLevel") or {}).get("id")
            level = "intern" if (j.get("typeOfEmployment") or {}).get("id") == "intern" or exp == "internship" else \
                "junior" if exp == "entry_level" else None
            yield job("smartrecruiters", c["name"], j["name"], f"https://jobs.smartrecruiters.com/{c['slug']}/{j['id']}",
                      [loc.get("fullLocation") or f"{loc.get('city', '')}, Poland"], workplace=wp,
                      posted=iso_ts(j.get("releasedDate")), hint=(j.get("function") or {}).get("label", ""),
                      level=level)
        offset += 100
        if offset >= d.get("totalFound", 0) or offset >= 2000:
            break


def workable(c):
    d = http_json(f"https://apply.workable.com/api/v1/widget/accounts/{c['slug']}")
    for j in d.get("jobs", []):
        locs = [", ".join(x for x in (l.get("city"), l.get("country")) if x) for l in j.get("locations") or []]
        locs.append(", ".join(x for x in (j.get("city"), j.get("country")) if x))
        yield job("workable", c["name"], j["title"], j.get("url") or j.get("application_url"), locs,
                  workplace="remote" if j.get("telecommuting") else None, posted=iso_ts(j.get("published_on")),
                  hint=j.get("department") or "")


WD_AGE = re.compile(r"(\d+)\+? days? ago", re.I)


def workday_posted(text):
    text = (text or "").lower()
    now = int(time.time())
    if "today" in text:
        return now
    if "yesterday" in text:
        return now - 86400
    m = WD_AGE.search(text)
    return now - int(m.group(1)) * 86400 if m else None


def workday_poland_facets(facets):
    found = {}

    def walk(items, param=None):
        for f in items:
            p = f.get("facetParameter") or param
            for v in f.get("values") or []:
                if "values" in v:
                    walk([v], p)
                elif filters.PL.search(v.get("descriptor") or "") and v.get("id"):
                    found.setdefault(p, []).append(v["id"])

    walk(facets)
    if "locationCountry" in found:
        return {"locationCountry": found["locationCountry"]}
    return found


def workday(c):
    base = f"https://{c['host']}/wday/cxs/{c['slug']}/{c['site']}"
    seen = set()
    for term in ("intern", "trainee"):
        first = http_json(f"{base}/jobs", {"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": term}, retries=3)
        facets = workday_poland_facets(first.get("facets") or [])
        time.sleep(3)
        if not facets:
            continue
        offset = 0
        while offset < 200:
            d = http_json(f"{base}/jobs", {"appliedFacets": facets, "limit": 20, "offset": offset, "searchText": term},
                          retries=3)
            posts = d.get("jobPostings") or []
            for p in posts:
                path = p.get("externalPath")
                if not path or path in seen:
                    continue
                seen.add(path)
                locs = [p.get("locationsText", "")]
                if not filters.PL.search(locs[0]):
                    locs.append("Poland")
                yield job("workday", c["name"], p["title"], f"https://{c['host']}/{c['site']}{path}", locs,
                          workplace="remote" if re.search(r"remote|offsite", locs[0], re.I) else None,
                          posted=workday_posted(p.get("postedOn")))
            offset += 20
            time.sleep(3)
            if len(posts) < 20 or offset >= (d.get("total") or 0):
                break


def justjoin(level):
    cursor = 0
    while cursor is not None and cursor < 10000:
        q = urllib.parse.urlencode({"experienceLevels": level, "perPage": 100, "from": cursor})
        d = http_json(f"https://justjoin.it/api/candidate-api/offers?{q}")
        for j in d["data"]:
            cities = [l["city"] for l in j.get("locations") or []] or [j.get("city", "")]
            wp = {"remote": "remote", "hybrid": "hybrid", "office": "office"}.get(j.get("workplaceType"))
            yield job("justjoin.it", j["companyName"], j["title"], f"https://justjoin.it/job-offer/{j['slug']}",
                      [f"{c}, Poland" for c in cities], workplace=wp, posted=iso_ts(j.get("publishedAt")),
                      ua=bool(j.get("isOpenToHireUkrainians")), salary=jj_salary(j),
                      hint=(j.get("category") or {}).get("key", ""), level=level)
        meta = d.get("meta") or {}
        cursor = (meta.get("next") or {}).get("cursor")
        if not d["data"] or cursor is None or cursor >= meta.get("totalItems", 0):
            break
        time.sleep(0.2)


def jj_salary(j):
    for e in j.get("employmentTypes") or []:
        if e.get("currency") == "PLN" and e.get("from"):
            to = f"–{int(e['to']):,}" if e.get("to") else ""
            return f"{int(e['from']):,}{to} PLN".replace(",", " ")
    return None


NFJ_LEVELS = {"trainee": "intern", "junior": "junior", "mid": "mid", "senior": "senior", "expert": "senior"}


def nofluffjobs(seniority):
    url = "https://nofluffjobs.com/api/search/posting?salaryCurrency=PLN&salaryPeriod=month&region=pl&language=en-GB"
    level = NFJ_LEVELS[seniority]
    seen = set()
    page = 1
    while page <= 60:
        d = http_json(f"{url}&pageFrom={page}&pageTo={page}&pageSize=300", {"rawSearch": f"seniority={seniority}"},
                      headers={"Content-Type": "application/infiniteSearch+json"})
        new = [j for j in d.get("postings", []) if j["id"] not in seen]
        if not new:
            break
        for j in new:
            seen.add(j["id"])
            loc = j.get("location") or {}
            cities = [p.get("city", "") for p in loc.get("places") or [] if p.get("city")]
            wp = "remote" if j.get("fullyRemote") or loc.get("fullyRemote") else \
                {"hybrid": "hybrid", "onsite": "office", "remote": "remote"}.get(loc.get("type"))
            s = j.get("salary") or {}
            salary = None
            if s.get("from") and s.get("currency") == "PLN":
                salary = f"{int(s['from']):,}–{int(s.get('to') or s['from']):,} PLN".replace(",", " ")
            yield job("nofluffjobs", j["name"], j["title"], f"https://nofluffjobs.com/pl/job/{j['url']}",
                      [f"{c}, Poland" for c in cities] or ["Poland"], workplace=wp,
                      posted=(j.get("renewed") or j.get("posted") or 0) // 1000 or None,
                      ua=bool(j.get("help4Ua")), salary=salary, hint=j.get("category", ""), level=level)
        if page >= (d.get("totalPages") or 1):
            break
        page += 1
        time.sleep(0.5)


BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
PRACUJ_MODES = {"Praca zdalna": "remote", "Praca hybrydowa": "hybrid", "Praca stacjonarna": "office", "Praca mobilna": "office"}
PRACUJ_LEVELS = [("praktykant", "intern"), ("asystent", "junior"), ("junior", "junior"), ("mid", "mid"),
                 ("senior", "senior"), ("ekspert", "senior"), ("kierownik", "senior"), ("menedżer", "senior"),
                 ("dyrektor", "senior"), ("prezes", "senior")]
LEVEL_ORDER = ["intern", "junior", "mid", "senior"]


def pracuj_level(levels):
    found = [lvl for text in levels for key, lvl in PRACUJ_LEVELS if key in text.lower()]
    return min(found, key=LEVEL_ORDER.index) if found else None


def pracuj():
    for page in range(1, 151):
        req = urllib.request.Request(f"https://it.pracuj.pl/praca?pn={page}", headers={"User-Agent": BROWSER_UA})
        with urllib.request.urlopen(req, timeout=40) as r:
            html = r.read().decode("utf8")
        data = json.loads(NEXT_DATA.search(html).group(1))
        offers = None
        for q in data["props"]["pageProps"]["dehydratedState"]["queries"]:
            d = q["state"]["data"]
            if isinstance(d, dict) and "groupedOffers" in d:
                offers = d["groupedOffers"]
        if not offers:
            break
        for g in offers:
            modes = [PRACUJ_MODES.get(m) for m in g.get("workModes") or []]
            wp = "hybrid" if "hybrid" in modes else "remote" if modes == ["remote"] else \
                "remote" if "remote" in modes and "office" not in modes else modes[0] if modes else None
            subs = g.get("offers") or []
            if not subs:
                continue
            locs = ["Poland" if o.get("isWholePoland") else f"{o.get('displayWorkplace', '')}, Poland" for o in subs]
            yield job("pracuj.pl", g["companyName"], g["jobTitle"], subs[0]["offerAbsoluteUri"], locs, workplace=wp,
                      posted=iso_ts(g.get("initialPublicated")), salary=g.get("salaryDisplayText") or None,
                      hint=" ".join(g.get("technologies") or []), level=pracuj_level(g.get("positionLevels") or []))
        if len(offers) < 50:
            break
        time.sleep(1)


HIMALAYAS_TECH = {"Developer", "Data Science", "IT", "DevOps", "Hardware Engineer", "QA", "Security", "Product",
                  "Engineering", "Software Engineer", "Design"}
HIMALAYAS_LEVELS = {"Internship": "intern", "Entry-level": "junior", "Mid-level": "mid", "Senior": "senior",
                    "Manager": "senior", "Director": "senior", "Executive": "senior"}


HIMALAYAS_QUERIES = ("developer", "engineer", "data", "devops", "security", "qa", "tester", "analyst", "architect",
                     "product", "designer", "machine learning", "cloud", "sap", "support")


def himalayas(budget=8 * 60):
    seen = set()
    deadline = time.time() + budget
    for q in HIMALAYAS_QUERIES:
        for j in himalayas_search(q, deadline):
            if j["guid"] not in seen:
                seen.add(j["guid"])
                yield from himalayas_job(j)


def himalayas_search(q, deadline):
    for page in range(1, 101):
        if time.time() > deadline:
            return
        d = http_json(f"https://himalayas.app/jobs/api/search?{urllib.parse.urlencode({'country': 'Poland', 'q': q, 'page': page})}",
                      retries=5)
        jobs = d.get("jobs") or []
        yield from jobs
        if len(jobs) < 20 or page * 20 >= int(d.get("totalCount") or 0):
            break
        time.sleep(1.2)
    time.sleep(1.2)


def himalayas_job(j):
    parents = set(j.get("parentCategories") or [])
    restr = j.get("locationRestrictions") or []
    locs = ["Poland"] if "Poland" in restr else ["Worldwide"] if not restr else []
    if not parents & HIMALAYAS_TECH or not locs:
        return
    levels = [HIMALAYAS_LEVELS.get(x) for x in j.get("seniority") or []]
    levels = [x for x in levels if x]
    salary = None
    if j.get("minSalary") and j.get("currency"):
        salary = f"{int(j['minSalary']):,}–{int(j.get('maxSalary') or j['minSalary']):,} {j['currency']}/yr".replace(",", " ")
    yield job("himalayas", j["companyName"], j["title"], j["applicationLink"], locs, workplace="remote",
              posted=int(j["pubDate"]) if j.get("pubDate") else None, salary=salary,
              hint=" ".join(sorted(parents)), level=min(levels, key=LEVEL_ORDER.index) if levels else None)


JOBICY_LEVELS = {"senior": "senior", "director": "senior", "midweight": "mid", "junior": "junior",
                 "entry-level": "junior", "internship": "intern"}


def jobicy():
    for geo in ("poland",):
        cursor = None
        for _ in range(30):
            q = {"geo": geo, "count": 100}
            if cursor:
                q["cursor"] = cursor
            d = http_json(f"https://jobicy.com/api/jobs?{urllib.parse.urlencode(q)}")
            for j in d.get("jobs") or []:
                levels = [JOBICY_LEVELS[x] for x in j.get("jobLevelSlugs") or [] if x in JOBICY_LEVELS]
                salary = None
                if j.get("salaryMin") and j.get("salaryCurrency"):
                    per = {"yearly": "/yr", "monthly": "/mo", "hourly": "/h"}.get(j.get("salaryPeriod"), "")
                    salary = f"{int(j['salaryMin']):,}–{int(j.get('salaryMax') or j['salaryMin']):,} {j['salaryCurrency']}{per}".replace(",", " ")
                yield job("jobicy", j["companyName"], j["jobTitle"], j["url"], [j.get("jobGeo") or ""], workplace="remote",
                          posted=iso_ts(j.get("pubDate")), salary=salary, hint=" ".join(j.get("jobIndustry") or []),
                          level=min(levels, key=LEVEL_ORDER.index) if levels else None)
            cursor = d.get("nextCursor")
            if not d.get("hasMore") or not cursor:
                break
            time.sleep(1)


def remote_boards():
    d = http_json("https://remotive.com/api/remote-jobs")
    for j in d.get("jobs") or []:
        yield job("remotive", j["company_name"], j["title"], j["url"], [j.get("candidate_required_location") or ""],
                  workplace="remote", posted=iso_ts(j.get("publication_date")), salary=j.get("salary") or None,
                  hint=j.get("category") or "")
    for j in http_json("https://remoteok.com/api", headers={"User-Agent": BROWSER_UA})[1:]:
        yield job("remoteok", j.get("company") or "", j.get("position") or "", j.get("url") or "",
                  [j.get("location") or "Worldwide"], workplace="remote", posted=int(j["epoch"]) if j.get("epoch") else None,
                  hint=" ".join(j.get("tags") or []))
    for j in http_json("https://www.workingnomads.com/api/exposed_jobs/"):
        yield job("workingnomads", j.get("company_name") or "", j.get("title") or "", j["url"], [j.get("location") or ""],
                  workplace="remote", posted=iso_ts(j.get("pub_date")), hint=j.get("category_name") or "")


GITHUB_LISTS = [
    ("SimplifyJobs", "https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/dev/.github/scripts/listings.json"),
    ("vanshb03", "https://raw.githubusercontent.com/vanshb03/Summer2027-Internships/dev/.github/scripts/listings.json"),
]


def github_lists():
    for name, url in GITHUB_LISTS:
        for j in http_json(url):
            if not j.get("active") or not j.get("is_visible", True):
                continue
            yield job(f"github:{name}", j["company_name"], j["title"], j["url"], j.get("locations") or [],
                      posted=j.get("date_posted"), hint=j.get("category") or "", level="intern")
    yield from emjumaev()
    yield from jordan_belfort()


def emjumaev():
    d = http_json("https://raw.githubusercontent.com/Emjumaev/FAANG-2027-Internships-Tracker-Europe/main/data/jobs.json")
    for j in d["jobs"].values():
        if j.get("active"):
            yield job("github:Emjumaev", j["company"], j["title"], j["url"], j.get("locations") or [],
                      posted=iso_ts(j.get("posted")), hint=j.get("category") or "", level="intern")


def jordan_belfort():
    d = http_json("https://raw.githubusercontent.com/jordan-belfort-ai/European-Tech-Internships-2027/main/jobs.json")
    for key, level in (("intern", "intern"), ("newgrad", "junior")):
        for region in d.get(key, {}).values():
            for j in region:
                locs = j.get("_locs") or [j.get("location") or ""]
                yield job("github:jordan-belfort-ai", j["company"], j["title"], j["url"], locs,
                          workplace="remote" if j.get("remote") else None, posted=iso_ts(j.get("publishedAt")),
                          level=level)


ATS = {
    "greenhouse": greenhouse,
    "lever": lever,
    "lever_eu": lever_eu,
    "ashby": ashby,
    "smartrecruiters": smartrecruiters,
    "workable": workable,
    "workday": workday,
}
