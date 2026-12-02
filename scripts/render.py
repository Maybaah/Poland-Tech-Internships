import re
from datetime import datetime, timezone

import filters

REPO = "Poland-Tech-Internships"

SECTIONS = [
    ("swe", "💻", "Software Engineering"),
    ("ai", "🤖", "AI, ML & Data"),
    ("ops", "🛡️", "DevOps, Cloud & Security"),
    ("qa", "🧪", "QA & Testing"),
    ("hw", "🔧", "Embedded & Hardware"),
]
CITY_ALIASES = {
    "warszawa": "Warsaw", "kraków": "Kraków", "krakow": "Kraków", "cracow": "Kraków", "wroclaw": "Wrocław",
    "gdansk": "Gdańsk", "poznan": "Poznań", "lodz": "Łódź", "łódź": "Łódź", "rzeszow": "Rzeszów", "bialystok": "Białystok",
    "torun": "Toruń",
}
MODE = {"remote": "🏠 Remote", "hybrid": "🔀 Hybrid", "office": "🏢 Office"}


def esc(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def anchor(title):
    return re.sub(r"[^a-z0-9 -]", "", title.lower()).strip().replace(" ", "-")


def age(ts, now):
    if not ts:
        return "—"
    days = max(0, (now - ts) // 86400)
    if days < 60:
        return f"{days}d"
    return f"{days // 30}mo"


def place(item):
    if item["scope"] == "eu":
        return "Remote (EU / EMEA)"
    pl = []
    for loc in item["locations"]:
        if filters.PL.search(loc):
            known = [m.group(0) for m in filters.PL.finditer(loc) if m.group(0).lower() not in ("poland", "polska", "pl")]
            if known:
                city = known[0]
                city = CITY_ALIASES.get(city.lower(), city[0].upper() + city[1:])
            else:
                city = re.split(r",| - |\(", loc)[0].strip()
                if not city or re.match(r"(poland|polska|pl|remote)\b", city, re.I):
                    city = "Poland"
            if city and city not in pl:
                pl.append(city)
    if len(pl) > 1 and "Poland" in pl:
        pl.remove("Poland")
    if not pl:
        return "Poland"
    shown = ", ".join(pl[:3])
    return shown + (f" +{len(pl) - 3}" if len(pl) > 3 else "")


def pay(text):
    if not text:
        return "—"
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"zł brutto / (?:mies\.|mc)", "PLN/mo", text).replace("zł brutto / godz.", "PLN/h")
    text = re.sub(r"^([\d ,]+)–\1 ", r"\1 ", text)
    return text if "/" in text else f"{text}/mo"


def row(item, now):
    flags = ""
    if item.get("ua"):
        flags += " 🇺🇦"
    if item["scope"] == "eu":
        flags += " 🌍"
    return (
        f"| **{esc(item['company'])}** | {esc(item['title'])}{flags} | {esc(place(item))} | {MODE[item['mode']]} "
        f"| {esc(pay(item.get('salary')))} | {age(item.get('posted'), now)} | [Apply]({item['url']}) |"
    )


def write_readme(root, listings, now):
    active = [x for x in listings if x.get("active")]
    groups = {key: [x for x in active if x["category"] == key] for key, _, _ in SECTIONS}
    in_pl = sum(1 for x in active if x["scope"] == "pl")
    remote = sum(1 for x in active if x["mode"] == "remote")
    ua = sum(1 for x in active if x.get("ua"))
    updated = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    out = [TEMPLATE_HEAD.format(total=len(active), in_pl=in_pl, remote=remote, ua=ua, updated=updated)]
    out.append("### Browse by category\n")
    for key, icon, title in SECTIONS:
        out.append(f"{icon} **[{title}](#{anchor(icon + ' ' + title)})** ({len(groups[key])})  ")
    out.append("")
    out.append(LEGEND)
    for key, icon, title in SECTIONS:
        items = groups[key]
        out.append(f"\n## {icon} {title}\n")
        if not items:
            out.append("_Nothing open right now. The list refreshes every day._\n")
            continue
        out.append("| Company | Role | Location | Mode | Pay | Age | Link |")
        out.append("| --- | --- | --- | --- | --- | --- | --- |")
        out.extend(row(x, now) for x in items)
    out.append(TEMPLATE_FOOT)
    (root / "README.md").write_text("\n".join(out) + "\n", encoding="utf8", newline="\n")


TEMPLATE_HEAD = """# 🇵🇱 Poland Tech Internships

Tech internships, traineeships and student jobs (software, AI/ML, data, DevOps, security, QA, embedded) that you can do
**from Poland**: on-site or hybrid in Polish cities, or remote from Poland / anywhere in the EU.

Built for students living in Poland, including Ukrainians, who need roles they can take legally without relocating.
The list is collected automatically every day from company career pages and Polish job boards.

**{total} open roles** · {in_pl} in Poland · {remote} remote · {ua} marked open to Ukrainians · updated {updated}

🙏 Know a role that is missing? [Open an issue](../../issues/new/choose) or see [CONTRIBUTING.md](./CONTRIBUTING.md).

---
"""

LEGEND = """## Legend

- 🏢 Office · 🔀 Hybrid · 🏠 Remote
- 🇺🇦 The employer marked the offer as open to candidates from Ukraine (JustJoin.it / NoFluffJobs flag)
- 🌍 Remote across the EU/EMEA, not tied to a Polish office: check that the company can hire someone who lives in Poland
- **Pay** is shown only when the posting lists it (gross)
- **Age** = days since the role was posted or first seen

<details>
<summary><b>🇺🇦 Work rights for Ukrainians in Poland (read before applying)</b></summary>

- A Ukrainian citizen staying legally in Poland can work for a Polish employer **without a work permit**. The employer
  only sends a notification to the labour office through [praca.gov.pl](https://www.praca.gov.pl) within 7 days of the
  start of work. Holders of the **CUKR** card have full labour-market access and need no notification at all.
- These rules changed in March 2026 when the 2022 special act was phased out. Check the current status on
  [gov.pl](https://www.gov.pl/web/udsc) before signing, because dates and conditions can change again.
- **Office and hybrid roles in Poland** are the simplest case: a Polish entity hires you under a Polish contract.
- **Remote roles from a foreign company** (🌍) need a contract that works for someone living in Poland, for example a
  Polish entity of the company, an employer-of-record, or B2B. Temporary protection in Poland does not give the right
  to work while living in another EU country.
- Many internships require student status (an active Polish or foreign university enrolment).

Sources: [ABSL](https://absl.pl/en/news/p/employment-ukrainian-citizens-after-4-march-2026-end-extraordinary-measures),
[Association for Legal Intervention](https://ukraina.interwencjaprawna.pl/en/act-on-assistance-to-ukrainian-citizens-changes-after-the-phasing-out-act).
This is not legal advice.

</details>
"""

TEMPLATE_FOOT = """
---

## Where the data comes from

- Company job boards through their public APIs: Greenhouse, Lever, Ashby, SmartRecruiters, Workable and Workday
  (the full list is in [companies.toml](./companies.toml); add a company there to start tracking it)
- [JustJoin.it](https://justjoin.it) and [NoFluffJobs](https://nofluffjobs.com) intern/trainee offers
- Roles in Poland or remote-EU from [SimplifyJobs](https://github.com/SimplifyJobs/Summer2027-Internships) and
  [vanshb03](https://github.com/vanshb03/Summer2027-Internships) lists
- Community submissions in [data/manual.json](./data/manual.json)

A role disappears from this page when it is no longer listed at the source. Raw data: [data/listings.json](./data/listings.json).
"""
