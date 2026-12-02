# Contributing

The list updates itself twice a day, so most roles appear without anyone doing anything. Help is welcome in three ways.

## Report a missing internship

Open a [New internship](../../issues/new?template=new_internship.yml) issue. A maintainer adds it to
`data/manual.json`. You can also open a pull request that adds an entry there directly:

```json
{
  "company": "Example",
  "title": "Software Engineering Intern",
  "url": "https://example.com/careers/123",
  "locations": ["Warsaw, Poland"],
  "mode": "hybrid",
  "category": "swe",
  "scope": "pl",
  "ua": false,
  "salary": "6 000 PLN/mo"
}
```

- `mode`: `office`, `hybrid` or `remote`
- `category`: `swe`, `ai`, `ops`, `qa` or `hw`
- `scope`: `pl` for a job in Poland, `eu` for remote across Europe
- set `"active": false` once the posting closes

## Track a new company

If the company uses Greenhouse, Lever, Ashby, SmartRecruiters, Workable or Workday, add it to
[companies.toml](./companies.toml). The slug is in the careers URL:

| ATS | Careers URL | Entry |
| --- | --- | --- |
| Greenhouse | `boards.greenhouse.io/<slug>` | `ats = "greenhouse"` |
| Lever | `jobs.lever.co/<slug>` (`jobs.eu.lever.co` → `lever_eu`) | `ats = "lever"` |
| Ashby | `jobs.ashbyhq.com/<slug>` | `ats = "ashby"` |
| SmartRecruiters | `jobs.smartrecruiters.com/<slug>` | `ats = "smartrecruiters"` |
| Workable | `apply.workable.com/<slug>` | `ats = "workable"` |
| Workday | `<host>/<site>` | `ats = "workday"`, plus `host` and `site` |

Otherwise open a [Track a company](../../issues/new?template=new_company.yml) issue.

## Run it locally

Python 3.11+ with no extra packages:

```sh
python scripts/update.py
```

It rewrites `data/listings.json` and `README.md`.
