"""Generate every page of the lab website from data/projects.json.

    python tools/build_data.py && python tools/build_site.py

Pages are never edited by hand: change a repository (or the profile README), rebuild the data, rebuild the site.
Output: index.html, doors/, projects/, projects/<repo>/, 404.html, sitemap.xml, robots.txt, .nojekyll.
No external scripts, fonts or trackers; mathematics is rendered as plain HTML text.
"""
import html
import json
import re
import struct
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
BASE = "https://hashirama1337s.github.io"
OWNER = "Hashirama1337s"
GH = f"https://github.com/{OWNER}"
LAB = "Moki & Julio"
LABH = "Moki &amp; Julio"
ORG = {"@type": "Organization", "name": LAB, "url": BASE + "/", "sameAs": [GH]}
SPDX = {"CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/", "MIT": "https://opensource.org/license/mit"}
LICENCE_NAME = {"CC-BY-4.0": "CC BY 4.0", "MIT": "MIT"}
OG_DEFAULT = "social/lab.png"

DATA = json.loads((SITE / "data" / "projects.json").read_text(encoding="utf-8"))
PROJECTS = DATA["projects"]
# Display titles drop the method tag some archived titles end with; citations keep the archived title.
TITLE_TAGS = (": a computer-assisted proof", " - a computer-assisted proof")
QUIET_KEYWORDS = {"computer-assisted proof", "computer-assisted proofs"}
for _p in PROJECTS:
    _p["archived_title"] = _p["title"]
    for _t in TITLE_TAGS:
        if _p["title"].endswith(_t):
            _p["title"] = _p["title"][:-len(_t)]
    _p["title"] = _p["title"].replace("two computer-assisted theorems", "two theorems")
# Display text says each review caveat without naming the tools; every caveat itself is kept (tools/quiet.py).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from quiet import quiet  # noqa: E402
for _p in PROJECTS:
    for _k in ("claim_md", "plain_md", "summary", "abstract", "hook_md", "status_words"):
        if isinstance(_p.get(_k), str):
            _p[_k] = quiet(_p[_k])
BYREPO = {p["repo"]: p for p in PROJECTS}
LABD = DATA["lab"]
DOOR_SLUG = {d["name"]: d["slug"] for d in LABD["doors"]}
ESC = html.escape

# ------------------------------------------------------------------ LaTeX subset -> HTML / plain text

SYM = {
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠", "in": "∈", "pm": "±", "mp": "∓",
    "times": "×", "cdot": "·", "approx": "≈", "infty": "∞", "mapsto": "↦", "to": "→", "equiv": "≡",
    "dots": "…", "ldots": "…", "cdots": "⋯", "prod": "∏", "sum": "∑", "det": "det", "log": "log", "ln": "ln",
    "cos": "cos", "sin": "sin", "exp": "exp", "sup": "sup", "inf": "inf", "max": "max", "min": "min",
    "Lambda": "Λ", "lambda": "λ", "gamma": "γ", "Gamma": "Γ", "beta": "β", "alpha": "α", "mu": "μ", "nu": "ν",
    "kappa": "κ", "zeta": "ζ", "varepsilon": "ε", "epsilon": "ε", "eta": "η", "Psi": "Ψ", "psi": "ψ",
    "Sigma": "Σ", "sigma": "σ", "Delta": "Δ", "delta": "δ", "pi": "π", "rho": "ρ", "theta": "θ", "phi": "φ",
    "Phi": "Φ", "omega": "ω", "Omega": "Ω", "chi": "χ", "tau": "τ", "xi": "ξ", "partial": "∂", "nabla": "∇",
    "#": "#", "{": "{", "}": "}", "|": "‖", "%": "%", "&": "&", "_": "_", ",": " ", ";": " ", "!": "",
    " ": " ", "quad": " ", "qquad": "  ", "lt": "<", "gt": ">", "prime": "′", "circ": "∘", "setminus": "∖",
    "cup": "∪", "cap": "∩", "subset": "⊂", "subseteq": "⊆", "langle": "⟨", "rangle": "⟩", "ell": "ℓ",
}
BB = {"C": "ℂ", "Q": "ℚ", "R": "ℝ", "Z": "ℤ", "N": "ℕ", "H": "ℍ"}
ACCENT = {"tilde": "̃", "dot": "̇", "ddot": "̈", "hat": "̂", "bar": "̄", "vec": "⃗"}
SUP = dict(zip("0123456789+-()=ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁽⁾⁼ⁿⁱ"))
SUB = dict(zip("0123456789+-()=aeoxhklmnpstij", "₀₁₂₃₄₅₆₇₈₉₊₋₍₎₌ₐₑₒₓₕₖₗₘₙₚₛₜᵢⱼ"))
TOK = re.compile(r"\\[A-Za-z]+|\\.|[{}^_]|\s+|.", re.S)
UNKNOWN = set()


class TeX:
    def __init__(self, src, mode):
        self.t, self.i, self.mode = TOK.findall(src), 0, mode

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def next(self):
        tok = self.peek()
        self.i += 1
        return tok

    def esc(self, s):
        return ESC(s, quote=False) if self.mode == "html" else s

    def seq(self, stop=None):
        out = []
        while self.peek() is not None and self.peek() != stop:
            tok = self.peek()
            if tok in ("^", "_"):
                self.next()
                out.append(self.script(tok, self.arg()))
            else:
                out.append(self.atom())
        if stop:
            self.next()
        return "".join(out)

    def arg(self):
        while self.peek() is not None and self.peek().isspace():
            self.next()
        return self.atom()

    def raw_arg(self):
        while self.peek() is not None and self.peek().isspace():
            self.next()
        if self.peek() == "{":
            self.next()
            depth, buf = 1, []
            while self.peek() is not None:
                tok = self.next()
                depth += (tok == "{") - (tok == "}")
                if depth == 0:
                    break
                buf.append(tok)
            return "".join(buf)
        return self.next() or ""

    def script(self, kind, body):
        if self.mode == "html":
            tag = "sup" if kind == "^" else "sub"
            return f"<{tag}>{body}</{tag}>"
        table = SUP if kind == "^" else SUB
        if body and all(c in table for c in body):
            return "".join(table[c] for c in body)
        return kind + (body if len(body) == 1 else f"({body})")

    def atom(self):
        tok = self.next()
        if tok == "{":
            return self.seq("}")
        if tok.startswith("\\"):
            name = tok[1:]
            if name in ("mathbb",):
                return "".join(BB.get(c, c) for c in self.raw_arg())
            if name in ("mathrm", "text", "operatorname", "mathit", "mathsf", "textrm"):
                return self.esc(self.raw_arg())
            if name in ("mathbf", "boldsymbol"):
                a = self.arg()
                return f"<b>{a}</b>" if self.mode == "html" else a
            if name == "overline":
                a = self.arg()
                if self.mode == "html":
                    return f'<span class="ol">{a}</span>'
                return "".join(c + "̅" for c in a)
            if name == "sqrt":
                a = self.arg()
                plain = re.sub(r"<[^>]+>", "", a)
                return "√" + (a if len(plain) == 1 else f"({a})")
            if name in ("frac", "tfrac", "dfrac"):
                num, den = self.arg(), self.arg()
                wrap = lambda s: f"({s})" if re.search(r"[+\-−·×\s]", re.sub(r"<[^>]+>", "", s)) else s
                return f"{wrap(num)}/{wrap(den)}"
            if name in ACCENT:
                return self.arg() + ACCENT[name]
            if name == "pmod":
                return f" (mod {self.arg()})"
            if name in ("left", "right", "big", "Big", "bigl", "bigr", "displaystyle"):
                return ""
            if name in SYM:
                return self.esc(SYM[name])
            UNKNOWN.add(name)
            return self.esc(name)
        if tok.isspace():
            return " "
        return self.esc(tok)


def tex(src, mode="html"):
    out = TeX(src, mode).seq()
    out = re.sub(r" {2,}", " ", out)
    return f'<span class="math">{out}</span>' if mode == "html" else out


# ------------------------------------------------------------------ inline markdown

def resolve_href(url, ctx_repo):
    if url.startswith(("http://", "https://", "mailto:")):
        m = re.fullmatch(rf"{re.escape(GH)}/([A-Za-z0-9._-]+)/?", url)
        if m and m.group(1) in BYREPO:
            return f"/projects/{m.group(1)}/"
        if url.rstrip("/") == GH:
            return "/"
        return url
    if url.startswith("#user-content-"):
        slug = url[len("#user-content-"):]
        if slug in DOOR_SLUG.values():
            return f"/doors/#{slug}"
        return "/#" + slug
    if url.startswith("#"):
        return url
    repo = ctx_repo or OWNER
    branch = BYREPO[repo]["branch"] if repo in BYREPO else "main"
    path = url.lstrip("./")
    kind = "tree" if path.endswith("/") else "blob"
    return f"{GH}/{repo}/{kind}/{branch}/{path}"


def svg_size(path):
    s = path.read_text(encoding="utf-8", errors="replace")[:3000]
    vb = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', s)
    if vb:
        return round(float(vb.group(1))), round(float(vb.group(2)))
    w, h = re.search(r'width="([\d.]+)', s), re.search(r'height="([\d.]+)', s)
    return (round(float(w.group(1))), round(float(h.group(1)))) if w and h else (None, None)


def img_size(path):
    if path.suffix.lower() == ".svg":
        return svg_size(path)
    b = path.read_bytes()[:32]
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", b[16:24])
    return None, None


def md(text, repo=None, link_repos=True):
    """Inline markdown -> HTML: math, code, images (chips), links, bold, italic. Everything else is escaped."""
    store = []

    def keep(s):
        store.append(s)
        return f"\x00{len(store) - 1}\x00"

    text = re.sub(r"\$`(.+?)`\$", lambda m: keep(tex(m.group(1))), text)
    text = re.sub(r"`([^`]+)`", lambda m: keep(f"<code>{ESC(m.group(1), quote=False)}</code>"), text)

    def image(m):
        alt, src = m.group(1), m.group(2)
        mm = re.match(r"(?:\.\./)*brand/(chips/[a-z-]+\.svg)$", src)
        if mm and (SITE / "assets" / "brand" / mm.group(1)).exists():
            f = SITE / "assets" / "brand" / mm.group(1)
            w, h = svg_size(f)
            return keep(f'<img class="chip" src="/assets/brand/{mm.group(1)}" alt="{ESC(alt)}" width="{w}" height="{h}" />')
        return ""

    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", image, text)

    def link(m):
        inner, url = m.group(1), m.group(2)
        href = resolve_href(url, repo)
        ext = href.startswith("http")
        attrs = ' rel="noopener"' if ext else ""
        return keep(f'<a href="{ESC(href)}"{attrs}>{md(inner, repo, False)}</a>')

    text = re.sub(r"\[((?:[^\[\]]|\[[^\]]*\])+)\]\(([^)\s]+)\)", link, text)
    text = ESC(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<em>\1</em>", text)
    if link_repos:
        def repolink(m):
            name = m.group(1)
            return f'<strong><a href="/projects/{name}/">{name}</a></strong>' if name in BYREPO else m.group(0)
        text = re.sub(r"<strong>([a-z0-9-]+)</strong>", repolink, text)
    while "\x00" in text:
        text = re.sub(r"\x00(\d+)\x00", lambda m: store[int(m.group(1))], text)
    return text


def plain(text):
    """Markdown -> plain text (for meta descriptions and JSON-LD)."""
    text = re.sub(r"\$`(.+?)`\$", lambda m: tex(m.group(1), "text"), text)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"\1", text)
    return " ".join(text.split())


def clip(s, n=158):
    if len(s) <= n:
        return s
    cut = s[:n].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def blocks_html(blocks, repo=None, autolink_lead=False):
    out = []
    for kind, val in blocks:
        if kind == "p":
            out.append(f"<p>{md(val, repo)}</p>")
        elif kind == "h3":
            out.append(f"<h3>{md(val, repo)}</h3>")
        elif kind == "ul":
            items = []
            for it in val:
                h = md(it, repo)
                if autolink_lead:
                    m = re.match(r"([a-z0-9-]+)( |:)", it)
                    if m and m.group(1) in BYREPO:
                        name = m.group(1)
                        h = f'<a href="/projects/{name}/">{name}</a>' + h[len(name):]
                items.append(f"<li>{h}</li>")
            out.append("<ul>" + "".join(items) + "</ul>")
        elif kind == "table":
            out.append(table_html(val[0], val[1:], repo))
    return "\n".join(out)


def table_html(header, rows, repo=None, cls="tbl"):
    th = "".join(f'<th scope="col">{md(c, repo)}</th>' for c in header)
    body = []
    for r in rows:
        cells = "".join(f'<td data-label="{ESC(plain(header[i]))}">{md(c, repo)}</td>' for i, c in enumerate(r))
        body.append(f"<tr>{cells}</tr>")
    return f'<div class="tablewrap"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


# ------------------------------------------------------------------ shared page parts

def jsonld(obj):
    s = json.dumps(obj, ensure_ascii=False, indent=1)
    s = s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f'<script type="application/ld+json">\n{s}\n</script>'


def chips(words):
    if not words:
        return ""
    return '<span class="chips">' + "".join(
        f'<span class="schip s-{re.sub(r"[^a-z]+", "-", w.lower())}">{ESC(w)}</span>' for w in words) + "</span>"


CUR = ' aria-current="page"'
NAV = [("/", "Home"), ("/doors/", "Doors"), ("/projects/", "All projects"), ("/for-human-reviewers/", "For reviewers")]


def page(path, title, description, body, ld=None, og_image=OG_DEFAULT, og_type="website", extra_head="", active=None):
    url = BASE + path
    nav = "".join(
        f'<li><a href="{h}"{CUR if h == active else ""}>{t}</a></li>' for h, t in NAV)
    nav += f'<li><a href="{GH}" rel="noopener">GitHub</a></li>'
    # the preparation note is stated once, on the home page and the reviewers' page, not in every footer
    prep = f'<p class="muted">{md(LABD["footer_md"])}</p>' if path in ("/", "/for-human-reviewers/") else ""
    head = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{ESC(title)}</title>
<meta name="description" content="{ESC(description)}" />
<link rel="canonical" href="{ESC(url)}" />
<meta name="robots" content="index, follow" />
<meta name="theme-color" content="#1c2026" />
<meta name="color-scheme" content="dark" />
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml" />
<link rel="stylesheet" href="/assets/site.css" />
<meta property="og:site_name" content="{LABH}" />
<meta property="og:type" content="{og_type}" />
<meta property="og:title" content="{ESC(title)}" />
<meta property="og:description" content="{ESC(description)}" />
<meta property="og:url" content="{ESC(url)}" />
<meta property="og:image" content="{BASE}/{og_image}" />
<meta property="og:image:width" content="1280" />
<meta property="og:image:height" content="640" />
<meta property="og:locale" content="en" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="{ESC(title)}" />
<meta name="twitter:description" content="{ESC(description)}" />
<meta name="twitter:image" content="{BASE}/{og_image}" />
{extra_head}{jsonld(ld) if ld else ""}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site">
<div class="wrap bar">
<a class="brand" href="/"><svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true" focusable="false"><rect x="1" y="1" width="20" height="20" rx="5" fill="#262b31" stroke="#39ff14" stroke-opacity="0.6"/><rect x="4" y="4" width="3" height="14" rx="1.5" fill="#39ff14"/></svg><span>{LABH}</span></a>
<nav aria-label="Main"><ul>{nav}</ul></nav>
</div>
</header>
<main id="main" tabindex="-1">
{body}
</main>
<footer class="site">
<div class="wrap">
<p>{md(LABD["licence_line_md"])}</p>
{prep}
<p class="muted">This site is generated from the repositories themselves; every claim links to its repository and archived DOI.</p>
</div>
</footer>
</body>
</html>
"""
    return head


def write(rel, text):
    f = SITE / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8", newline="\n")


def project_card(p, show_door=True, h=3):
    door = f'<span class="door-tag">{ESC(p["door"])}</span>' if show_door else ""
    art = f"/assets/brand/art/{p['repo']}.svg"
    icon = f'<img class="art" src="{art}" alt="" width="75" height="69" loading="lazy" />' if (SITE / art.lstrip("/")).is_file() else ""
    return f"""<li class="card">
{icon}<h{h}><a href="/projects/{p["repo"]}/">{md(p["title"], p["repo"], False)}</a></h{h}>
<p>{md(p["hook_md"] or p["claim_md"])}</p>
<p class="meta">{door}{chips(p["status_words"])}<span class="date">{p["date_published"]}</span></p>
</li>"""


# ------------------------------------------------------------------ pages

def build_index():
    doors = "".join(
        f'<li><a href="/doors/#{d["slug"]}"><img src="/assets/{d["tile"]}" width="200" height="84" alt="{ESC(d["alt"])}" /></a></li>'
        for d in LABD["doors"])
    def art_cards(tier):
        return '<ul class="art-cards">' + "".join(
            f'<li><a href="/projects/{s["repo"]}/"><img src="/assets/{s["card"]}" width="410" height="196" alt="{ESC(s["alt"])}" /></a></li>'
            for s in LABD["selected"] if s["tier"] == tier) + "</ul>"
    all_rows = []
    for p in PROJECTS:
        all_rows.append(f'<tr><td data-label="Project"><a href="/projects/{p["repo"]}/">{p["repo"]}</a></td>'
                        f'<td data-label="Door"><a href="/doors/#{p["door_slug"]}">{ESC(p["door"])}</a></td>'
                        f'<td data-label="Archive"><a href="https://doi.org/{p["doi"]}" rel="noopener">doi:{p["doi"]}</a></td></tr>')
    status_tables = blocks_html(LABD["status_words"])
    body = f"""<section class="hero">
<div class="wrap">
<h1>{ESC(LABD["name"])}</h1>
<p class="lead">{md(LABD["statement_md"])}</p>
<p>{md(LABD["statement_more_md"])}</p>
</div>
</section>
<section class="wrap" aria-labelledby="sel-h">
<h2 id="sel-h">Selected results</h2>
<p>{md(LABD["selected_intro_md"])}</p>
{art_cards("newest")}
<h3>Earlier highlights</h3>
{art_cards("earlier")}
</section>
<section class="wrap" aria-labelledby="doors-h">
<h2 id="doors-h">Explore by topic</h2>
<ul class="doors">{doors}</ul>
<p class="muted center">{ESC(LABD["doors_caption_md"].replace("Click a door to jump to its projects.", "Pick a door to see its projects."))}</p>
</section>
<section class="wrap" aria-labelledby="plain-h">
<h2 id="plain-h">In plain words</h2>
{blocks_html(LABD["plain_words"])}
</section>
<section class="wrap" aria-labelledby="how-h">
<h2 id="how-h">How we work</h2>
{blocks_html(LABD["how_we_work"])}
</section>
<section class="wrap" aria-labelledby="not-h">
<h2 id="not-h">What we do not claim</h2>
{blocks_html(LABD["do_not_claim"], autolink_lead=True)}
</section>
<section class="wrap" aria-labelledby="status-h">
<h2 id="status-h">Status words</h2>
{status_tables}
</section>
<section class="wrap" aria-labelledby="all-h">
<h2 id="all-h">All projects</h2>
<p>{md(LABD["all_projects_intro_md"])}</p>
<div class="tablewrap"><table class="tbl"><thead><tr><th scope="col">Project</th><th scope="col">Door</th><th scope="col">Archive</th></tr></thead><tbody>{"".join(all_rows)}</tbody></table></div>
</section>
<section class="wrap" aria-labelledby="words-h">
<h2 id="words-h">Words you will meet</h2>
{blocks_html(LABD["glossary"])}
</section>"""
    ld = {"@context": "https://schema.org", "@graph": [
        dict(ORG, **{"@id": BASE + "/#org", "description": plain(LABD["statement_md"])}),
        {"@type": "WebSite", "@id": BASE + "/#site", "url": BASE + "/", "name": LAB, "publisher": {"@id": BASE + "/#org"},
         "inLanguage": "en"},
        {"@type": "ItemList", "name": f"{LAB}: all projects, newest first", "numberOfItems": len(PROJECTS),
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{BASE}/projects/{p['repo']}/",
                              "name": plain(p["title"])} for i, p in enumerate(PROJECTS)]},
    ]}
    desc = clip(plain(LABD["statement_md"]), 200)
    write("index.html", page("/", f"{LAB}: certified computation in mathematics and physics", desc, body, ld, active="/"))


def build_doors():
    parts = []
    for d in LABD["doors"]:
        ps = [p for p in PROJECTS if p["door_slug"] == d["slug"]]
        parts.append(f"""<section class="door" id="{d["slug"]}" aria-labelledby="h-{d["slug"]}">
<h2 id="h-{d["slug"]}">{ESC(d["name"])} <span class="count">{ESC(d["count_label"])}</span></h2>
<ul class="cards">{"".join(project_card(p, False) for p in ps)}</ul>
</section>""")
    body = f"""<div class="wrap">
<h1>The seven doors</h1>
<p class="lead">{md(LABD["map_intro_md"])}</p>
<nav aria-label="Doors" class="doorjump"><ul>{"".join(f'<li><a href="#{d["slug"]}">{ESC(d["name"])}</a></li>' for d in LABD["doors"])}</ul></nav>
{"".join(parts)}
</div>"""
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "url": BASE + "/doors/", "name": f"The seven doors of {LAB}", "isPartOf": {"@id": BASE + "/#site"}},
        {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": f"{BASE}/projects/{p['repo']}/", "name": plain(p["title"])}
            for i, p in enumerate(sorted(PROJECTS, key=lambda p: [d["slug"] for d in LABD["doors"]].index(p["door_slug"])))]},
    ]}
    write("doors/index.html", page("/doors/", f"The seven doors | {LAB}",
                                   clip(f"{len(PROJECTS)} projects in seven groups: " + ", ".join(d["name"] for d in LABD["doors"]) + ". " + plain(LABD["map_intro_md"]), 200),
                                   body, ld, active="/doors/"))


def build_projects_index():
    body = f"""<div class="wrap">
<h1>All projects</h1>
<p class="lead">{md(LABD["all_projects_intro_md"])}</p>
<ul class="cards">{"".join(project_card(p, h=2) for p in PROJECTS)}</ul>
</div>"""
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{LAB}: all projects",
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{BASE}/projects/{p['repo']}/",
                               "name": plain(p["title"])} for i, p in enumerate(PROJECTS)]}
    write("projects/index.html", page("/projects/", f"All projects | {LAB}",
                                      clip(f"All {len(PROJECTS)} projects of {LAB}, newest first: proofs, certified bounds, exact objects and measurements, each with code, data and a DOI.", 200),
                                      body, ld, active="/projects/"))


def related(p, n=4):
    same = [q for q in PROJECTS if q["door"] == p["door"] and q["repo"] != p["repo"]][:3]
    kw = {k.lower() for k in p["keywords"]}
    rest = sorted((q for q in PROJECTS if q["repo"] != p["repo"] and q not in same),
                  key=lambda q: (-len(kw & {k.lower() for k in q["keywords"]}), q["newest_rank"]))
    return (same + rest)[:n]


def cite_text(p):
    year = p["date_published"][:4]
    ver = f" (Version {p['version']})" if p["version"] else ""
    title = p["cff_title"] or plain(p["title"])
    return f"{LAB} ({year}). {title}{ver}. Zenodo. https://doi.org/{p['doi']}"


def bibtex(p):
    title = (p["cff_title"] or plain(p["title"])).replace("&", "\\&")
    lines = [f"@software{{moki_julio_{p['date_published'][:4]}_{p['repo'].replace('-', '_')},",
             "  author    = {{Moki \\& Julio}},",
             f"  title     = {{{title}}},",
             f"  year      = {{{p['date_published'][:4]}}},"]
    if p["version"]:
        lines.append(f"  version   = {{{p['version']}}},")
    lines += ["  publisher = {Zenodo},", f"  doi       = {{{p['doi']}}},", f"  url       = {{https://doi.org/{p['doi']}}}", "}"]
    return "\n".join(lines)


def build_project(p):
    repo, url = p["repo"], f"{BASE}/projects/{p['repo']}/"
    title_txt = plain(p["title"])
    desc = clip(plain(p["claim_md"]), 200)
    licences = [SPDX.get(l, l) for l in p["license"]]
    kind = "ScholarlyArticle" if p["paper"] else "SoftwareSourceCode"
    ident = {"@type": "PropertyValue", "propertyID": "DOI", "value": p["doi"], "url": f"https://doi.org/{p['doi']}"}
    work = {"@type": kind, "@id": url + "#work", "name": title_txt, "headline": clip(title_txt, 110),
            "description": p["abstract"] or plain(p["claim_md"]), "abstract": p["abstract"] or plain(p["claim_md"]),
            "url": url, "identifier": ident, "sameAs": [f"https://doi.org/{p['doi']}", p["github"], p["zenodo"]],
            "author": ORG, "publisher": ORG, "license": licences if len(licences) > 1 else licences[0],
            "keywords": ", ".join(p["keywords"]), "datePublished": p["date_published"], "inLanguage": "en",
            "isAccessibleForFree": True, "image": f"{BASE}/social/{repo}.png"}
    if p["version"]:
        work["version"] = p["version"]
    if kind == "SoftwareSourceCode":
        work["codeRepository"] = p["github"]
        work.pop("headline")
    else:
        work["mainEntityOfPage"] = url
        work["isBasedOn"] = p["github"]
    dataset = {"@type": "Dataset", "@id": url + "#dataset", "name": title_txt,
               "description": p["abstract"] or plain(p["claim_md"]), "url": url, "identifier": ident,
               "sameAs": p["zenodo"], "creator": ORG, "license": work["license"], "keywords": p["keywords"],
               "datePublished": p["date_published"], "isAccessibleForFree": True, "inLanguage": "en",
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/zip",
                                 "contentUrl": f"{p['github']}/archive/refs/heads/{p['branch']}.zip"}]}
    if p["version"]:
        dataset["version"] = p["version"]
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": LAB, "item": BASE + "/"},
        {"@type": "ListItem", "position": 2, "name": p["door"], "item": f"{BASE}/doors/#{p['door_slug']}"},
        {"@type": "ListItem", "position": 3, "name": title_txt, "item": url}]}
    ld = {"@context": "https://schema.org", "@graph": [work, dataset, crumbs]}

    # citation_title is the title printed in the PDF (Scholar matches the two); the page H1 stays the README title
    hw = [("citation_title", p.get("pdf_title") or plain(p["archived_title"])), ("citation_author", LAB),
          ("citation_publication_date", p["date_published"].replace("-", "/")),
          ("citation_online_date", p["date_published"].replace("-", "/")),
          ("citation_doi", p["doi"]), ("citation_publisher", "Zenodo"), ("citation_language", "en"),
          ("citation_keywords", "; ".join(p["keywords"])), ("citation_abstract_html_url", url)]
    if p["version"]:
        hw.append(("citation_technical_report_number", f"Version {p['version']}"))
    if p["pdfs"]:  # the committed paper.pdf, served from this site as papers/<repo>.pdf
        hw.append(("citation_pdf_url", f"{BASE}/papers/{repo}.pdf"))
    extra = "".join(f'<meta name="{k}" content="{ESC(v)}" />\n' for k, v in hw)
    extra += f'<meta property="article:published_time" content="{p["date_published"]}" />\n'

    banner = (f'<img class="banner" src="/projects/{repo}/header.svg" alt="{ESC(p["header_alt"])}" width="840" height="230" />'
              if p.get("header_alt") else "")
    hero = ""
    if p["hero"]:
        h = p["hero"]
        w, hh = img_size(SITE / "projects" / repo / h["file"])
        cap = md(h["caption_md"], repo) if h["caption_md"] else ESC(h["alt"])
        src_link = f'{p["github"]}/blob/{p["branch"]}/{h["src"]}'
        lic = " and ".join(LICENCE_NAME.get(l, l) for l in p["license"])
        hero = f"""<figure class="hero-fig">
<img src="/projects/{repo}/{h["file"]}" alt="{ESC(h["alt"])}" width="{w}" height="{hh}" loading="lazy" decoding="async" />
<figcaption>{cap} <span class="credit">Figure: <a href="{ESC(src_link)}" rel="noopener">{ESC(h["src"])}</a> in the {repo} repository ({ESC(lic)}).</span></figcaption>
</figure>"""
    plainw = "".join(f"<p>{md(x, repo)}</p>" for x in p["plain_md"])
    sealed = f'<p><strong>Sealed tests.</strong> {ESC(p["sealed_line"])}</p>' if p["sealed_line"] else ""
    rel = "".join(project_card(q) for q in related(p))
    kw = "".join(f"<li>{ESC(k)}</li>" for k in p["keywords"] if k.lower() not in QUIET_KEYWORDS)
    lic = ", ".join(f'<a href="{SPDX.get(l, "#")}" rel="noopener license">{LICENCE_NAME.get(l, l)}</a>' for l in p["license"])
    ver = f" · version {ESC(p['version'])}" if p["version"] else ""
    paper = (f'<li><a class="btn" href="{p["github"]}/blob/{p["branch"]}/{p["paper"]}" rel="noopener">Read the {"paper" if p["paper"].lower() == "paper.md" else "note"} ({p["paper"]})</a></li>'
             if p["paper"] else "")
    if p["pdfs"]:
        paper += (f'<li><a class="btn" href="/papers/{repo}.pdf" type="application/pdf">PDF</a></li>'
                  f'<li><a class="btn" href="{p["github"]}/blob/{p["branch"]}/paper.pdf" rel="noopener">PDF on GitHub</a></li>')
    body = f"""<article class="wrap project">
<nav aria-label="Breadcrumb" class="crumbs"><ol><li><a href="/">{LABH}</a></li><li><a href="/doors/#{p["door_slug"]}">{ESC(p["door"])}</a></li><li aria-current="page">{ESC(repo)}</li></ol></nav>
<h1>{md(p["title"], repo, False)}</h1>
<p class="lead claim">{md(p["claim_md"], repo)}</p>
{banner}
<p class="meta">{chips(p["status_words"])}<span class="date">Published <time datetime="{p["date_published"]}">{p["date_published"]}</time>{ver}</span> · <span>{LABH}</span></p>
<ul class="actions">
<li><a class="btn primary" href="{p["github"]}" rel="noopener">Repository on GitHub</a></li>
<li><a class="btn" href="https://doi.org/{p["doi"]}" rel="noopener">DOI {p["doi"]}</a></li>
<li><a class="btn" href="{p["zenodo"]}" rel="noopener">Archive on Zenodo</a></li>
{paper}
</ul>
{hero}
<section aria-labelledby="pw-h">
<h2 id="pw-h">In plain words</h2>
{plainw}
<p class="muted">Excerpt from the repository's README; the full explanation, the exact claims and the caveats are there.</p>
</section>
<section aria-labelledby="st-h">
<h2 id="st-h">Status and scope</h2>
<p>{ESC(p["summary"])}</p>
{sealed}
<p class="muted">From the lab's project index. The status words are defined on the <a href="/#status-h">front page</a>; the repository states, claim by claim, what was proved, certified or computed.</p>
</section>
<section aria-labelledby="cite-h">
<h2 id="cite-h">How to cite</h2>
<p class="cite">{ESC(cite_text(p))}</p>
<pre class="bib" tabindex="0" aria-label="BibTeX entry"><code>{ESC(bibtex(p), quote=False)}</code></pre>
<p class="muted">Licence: {lic}. The repository's CITATION.cff has the same record.</p>
</section>
<section aria-labelledby="kw-h">
<h2 id="kw-h">Keywords</h2>
<ul class="kw">{kw}</ul>
</section>
<section aria-labelledby="rel-h">
<h2 id="rel-h">Related projects</h2>
<ul class="cards">{rel}</ul>
</section>
</article>"""
    write(f"projects/{repo}/index.html", page(f"/projects/{repo}/", f"{title_txt} | {LAB}", desc, body, ld,
                                               og_image=f"social/{repo}.png", og_type="article", extra_head=extra))


def build_reviewers():
    """/for-human-reviewers/: rendered from data/for-human-reviewers.md (one page, headings, paragraphs, lists)."""
    src = (SITE / "data" / "for-human-reviewers.md").read_text(encoding="utf-8").splitlines()
    out, lst, para, title = [], None, [], ""
    def flush_para():
        nonlocal para
        if para:
            out.append("<p>" + md(" ".join(para)) + "</p>")
            para = []
    def flush_list():
        nonlocal lst
        if lst:
            tag, items = lst
            out.append(f"<{tag}>" + "".join(f"<li>{md(i)}</li>" for i in items) + f"</{tag}>")
            lst = None
    for line in src:
        t = line.strip()
        if t.startswith("# "):
            flush_para(); flush_list(); title = t[2:]; out.append(f"<h1>{ESC(title)}</h1>")
        elif t.startswith("## "):
            flush_para(); flush_list(); out.append(f"<h2>{ESC(t[3:])}</h2>")
        elif re.match(r"\d+\. ", t):
            flush_para()
            if not lst or lst[0] != "ol": flush_list(); lst = ("ol", [])
            lst[1].append(re.sub(r"^\d+\. ", "", t))
        elif t.startswith("- "):
            flush_para()
            if not lst or lst[0] != "ul": flush_list(); lst = ("ul", [])
            lst[1].append(t[2:])
        elif not t:
            flush_para(); flush_list()
        else:
            flush_list(); para.append(t)
    flush_para(); flush_list()
    body = '<div class="wrap narrow">' + chr(10) + chr(10).join(out) + chr(10) + "</div>"
    desc = "An open invitation to human experts: four 30-minute ways to check this lab's results, and how a review is noticed and credited without any inbox."
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "url": BASE + "/for-human-reviewers/", "name": f"For human reviewers | {LAB}", "description": desc, "isPartOf": {"@id": BASE + "/#site"}}]}
    write("for-human-reviewers/index.html", page("/for-human-reviewers/", f"For human reviewers | {LAB}", desc, body, ld, active="/for-human-reviewers/"))


def build_404():
    body = f"""<div class="wrap narrow">
<h1>Page not found</h1>
<p class="lead">This address does not exist on the {LABH} site.</p>
<ul>
<li><a href="/">Front page</a>: what the lab does and its selected results</li>
<li><a href="/doors/">The seven doors</a>: every project by topic</li>
<li><a href="/projects/">All projects</a>, newest first</li>
</ul>
</div>"""
    html_ = page("/404.html", f"Page not found | {LAB}", f"This page does not exist. Browse the {LAB} projects instead.", body)
    html_ = html_.replace('<meta name="robots" content="index, follow" />', '<meta name="robots" content="noindex" />')
    write("404.html", html_)


def build_sitemap():
    newest = max(p["last_commit"] for p in PROJECTS)
    urls = [("/", newest, "1.0"), ("/doors/", newest, "0.8"), ("/projects/", newest, "0.8"), ("/for-human-reviewers/", newest, "0.8")]
    urls += [(f"/projects/{p['repo']}/", p["last_commit"], "0.9") for p in PROJECTS]
    urls += [(f"/papers/{p['repo']}.pdf", p["last_commit"], "0.7") for p in PROJECTS if p["pdfs"]]
    body = "".join(f"<url><loc>{BASE}{u}</loc><lastmod>{d}</lastmod><priority>{pr}</priority></url>\n" for u, d, pr in urls)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}</urlset>\n')
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n")
    # 12-10: the profile's llms.txt (plain-text map of the lab for crawlers) is also served from the site root
    llms_src = SITE.parent / "Hashirama1337s" / "llms.txt"
    if llms_src.exists():
        write("llms.txt", llms_src.read_text(encoding="utf-8"))
    write(".nojekyll", "")


def main():
    assert "human-catalog" not in BYREPO
    build_index()
    build_doors()
    build_projects_index()
    for p in PROJECTS:
        build_project(p)
    build_reviewers()
    build_404()
    build_sitemap()
    pages = sorted(str(f.relative_to(SITE)).replace("\\", "/") for f in SITE.rglob("*.html") if ".git" not in f.parts)
    print(f"build_site: {len(pages)} pages")
    if UNKNOWN:
        print("  WARNING: unknown TeX commands rendered as words:", sorted(UNKNOWN))
    return 0


if __name__ == "__main__":
    sys.exit(main())
