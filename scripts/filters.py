import re

INTERN = re.compile(
    r"\bintern\b|\binterns\b|internship|\btrainee|\bstaż|\bstaz\b|stażyst|praktyk|praktykant"
    r"|working student|werkstudent|graduate (?:program|programme|scheme)|apprentice"
    r"|summer (?:student|program|analyst)|placement year|industrial placement|\bco-?op\b"
    r"|student (?:job|position|developer|engineer|worker)|\bacademy\b|bootcamp",
    re.I,
)
JUNIOR = re.compile(
    r"\bjunior\b|\bjr\.?(?=\s)|\bentry[- ]level\b|\bnew grad|\bgraduate\b|\bm[lł]odsz[ya]\b|\babsolwent", re.I)
SENIOR = re.compile(
    r"\bsenior\b|\bsr\.?(?=\s)|\blead\b|\bprincipal\b|\bstaff\b|\bhead of\b|\bdirector\b|\barchitect\b|\bexpert\b"
    r"|\bmanager\b|\bstarszy\b|\bkierownik|\bvp\b|\bchief\b|\bcto\b|\bekspert", re.I)
NOT_INTERN = re.compile(r"\binternal\b|international|\bsenior\b|\blead\b|\bprincipal\b|\bmanager\b|\bstaff\b|\bhead of\b|\bdirector\b", re.I)

TECH = re.compile(
    r"software|developer|develop|engineer|engineering|programist|programmer|\bdev\b|devops|\bsre\b|cloud|platform"
    r"|infrastructure|security|cyber|\bsoc\b|pentest|\bqa\b|\btest|tester|automation|backend|back-end|frontend|front-end"
    r"|full[- ]?stack|mobile|android|\bios\b|web|python|java\b|javascript|typescript|react|angular|\.net|c\+\+|\bc#|golang|rust\b"
    r"|kotlin|swift|sql|embedded|firmware|hardware|electronic|fpga|robotic|\bit\b|\bict\b|data|analytics|\bbi\b|machine learning"
    r"|\bml\b|\bai\b|\bgenai\b|artificial intelligence|\bllm|\bnlp\b|computer vision|deep learning|research (?:scientist|engineer)"
    r"|scientist|quant|algorithm|game|gameplay|unity|unreal|network|linux|sap\b|salesforce|servicenow|\berp\b|\bcrm\b|\bux\b|\bui\b|database"
    r"|product (?:manager|owner|designer|analyst)|scrum master|business analyst|analityk biznes|system analyst"
    r"|informatyk|inżynier|tech|helpdesk|help desk|service desk|application consultant|applications consultant|administrator|computing|systems|kubernetes|aws|azure|gcp|blockchain|computer",
    re.I,
)
NON_TECH = re.compile(
    r"marketing|\bsales\b|recruit|talent acquisition|\bhr\b|human resources|people partner|finance|financial|account(?:ing|ant)"
    r"|\blegal\b|lawyer|payroll|\btax\b|procurement|purchasing|office admin|administrative|customer success|customer service|customer support|compliance|export control|trade compliance"
    r"|account executive|account manager|business development|partnership|alliances|appointment setter|\bsdr\b|\bbdr\b"
    r"|content writer|copywrit|communications|\bpr\b|event|graphic design|social media|brand|logistics|warehouse|audit",
    re.I,
)
STRONG_TECH = re.compile(
    r"software|developer|programist|devops|machine learning|\bml\b|\bai\b|data (?:scien|engineer|analy)|security engineer"
    r"|backend|frontend|full[- ]?stack|\bqa\b|tester|cyber|linux|helpdesk|\bit support",
    re.I,
)

PL = re.compile(
    r"poland|polska|\bpl\b|warsaw|warszawa|krak[oó]w|cracow|wroc[lł]aw|gda[nń]sk|gdynia|sopot|tri-?city|tr[oó]jmiasto"
    r"|pozna[nń]|[lł][oó]d[zź]|katowice|lublin|szczecin|bydgoszcz|rzesz[oó]w|bia[lł]ystok|gliwice|toru[nń]|olsztyn"
    r"|opole|kielce|zielona g[oó]ra|bielsko|czestochowa|częstochowa|radom|zabrze|tychy",
    re.I,
)
REMOTE = re.compile(r"remote|zdaln|anywhere|distributed|work from home|home[- ]?based|offsite", re.I)
HYBRID = re.compile(r"hybrid|hybryd", re.I)
EU_WIDE = re.compile(r"europe|\bemea\b|\beu\b|\bcet\b|worldwide|anywhere|global|international|multiple countries", re.I)


def is_internship(title):
    return bool(INTERN.search(title)) and not NOT_INTERN.search(title)


def is_junior(title):
    return bool(JUNIOR.search(title)) and not NOT_INTERN.search(title)


def level_of(title, hint=None):
    if SENIOR.search(title):
        return "senior"
    if INTERN.search(title):
        return "intern"
    if JUNIOR.search(title):
        return "junior"
    return hint or "mid"


def is_tech(title, hint=""):
    text = f"{title} {hint}"
    if NON_TECH.search(title) and not STRONG_TECH.search(title):
        return False
    return bool(TECH.search(text))


def classify_location(locations, workplace=None):
    """Return (scope, mode) or None.

    scope: "pl" (job is in Poland) or "eu" (remote across Europe/EMEA/worldwide).
    mode: "remote" | "hybrid" | "office".
    """
    joined = " | ".join(locations)
    in_pl = bool(PL.search(joined))
    remote = workplace == "remote" or bool(REMOTE.search(joined))
    hybrid = workplace == "hybrid" or bool(HYBRID.search(joined))
    if in_pl:
        if remote and not hybrid:
            return "pl", "remote"
        if hybrid:
            return "pl", "hybrid"
        return "pl", "office"
    if remote and EU_WIDE.search(joined):
        return "eu", "remote"
    return None


CATEGORIES = [
    ("ai", re.compile(
        r"machine learning|\bml\b|\bai\b|genai|artificial intelligence|\bllm|\bnlp\b|computer vision|deep learning|data|analytics|analityk|analiz"
        r"|\bbi\b|scientist|research|quant|algorithm|python developer.*data", re.I)),
    ("ops", re.compile(
        r"devops|\bsre\b|cloud|platform|infrastructure|security|cyber|\bsoc\b|pentest|network|linux|kubernetes|aws|azure|gcp"
        r"|system administrator|sysadmin|\bit support|helpdesk|service desk", re.I)),
    ("qa", re.compile(r"\bqa\b|quality assurance|\btest|tester", re.I)),
    ("hw", re.compile(r"embedded|firmware|hardware|electronic|fpga|robotic|mechatronic|automotive|pcb|rf\b", re.I)),
    ("it", re.compile(
        r"\bsap\b|\berp\b|\bcrm\b|salesforce|servicenow|dynamics 365|business analyst|analityk biznes|system analyst"
        r"|analityk system|product (?:manager|owner|designer|analyst)|scrum master|\bux\b|ui designer|ui/ux|designer"
        r"|project manager|\bpm\b|delivery manager|agile coach|consultant|konsultant", re.I)),
]

CATEGORY_HINTS = {
    "data": "ai", "analytics": "ai", "ai": "ai", "ml": "ai", "artificialIntelligence": "ai", "businessIntelligence": "ai",
    "bigData": "ai", "devops": "ops", "security": "ops", "admin": "ops", "sysAdministrator": "ops", "support": "ops",
    "itAdministrator": "ops", "testing": "qa", "embedded": "hw", "hardware": "hw",
    "pm": "it", "ux": "it", "erp": "it", "businessAnalysis": "it", "productManagement": "it", "projectManager": "it",
    "businessAnalyst": "it", "uxUi": "it", "sap": "it", "agile": "it", "backend": "swe", "frontend": "swe",
    "fullstack": "swe", "mobile": "swe", "telecommunication": "ops", "electricalEng": "hw", "mechanics": "hw",
}


def categorize(title, hint=""):
    if hint in CATEGORY_HINTS:
        return CATEGORY_HINTS[hint]
    for key, rx in CATEGORIES:
        if rx.search(title):
            return key
    return "swe"


LEGAL_SUFFIX = re.compile(
    r"[,\s]\s*(?:sp\.? ?z ?o\.? ?o\.?|spółka z ograniczoną odpowiedzialnością|sp\. k\.|s\.a\.|sa|gmbh|ltd\.?|inc\.?|llc)\s*$", re.I)


def clean_company(name):
    name = " ".join(name.split())
    for _ in range(2):
        name = LEGAL_SUFFIX.sub("", name).strip(" ,")
    if name.isupper() and len(name) > 5:
        name = name.title()
    return name


def company_tokens(name):
    stop = {"polska", "poland", "group", "services", "service", "delivery", "systems", "solutions", "the", "and",
            "it", "technologies", "sp", "z", "o", "spółek", "grupa"}
    return {t for t in re.findall(r"[a-ząćęłńóśźż0-9]+", name.lower()) if len(t) > 2 and t not in stop}


def title_key(title):
    return re.sub(r"[^a-ząćęłńóśźż0-9]+", " ", title.lower()).strip()
