"""Quality checks for the generated site. Exit 0 only if every check passes.

    python tools/qa_site.py

1. Validity: every page parses as strict XML (well-formed, all tags closed, attributes quoted, entities legal) and
   passes HTML conformance rules (doctype, lang, one title, one main, one h1, no skipped heading level, unique ids,
   alt on every img, no nested links, no external scripts or stylesheets, no inline event handlers).
2. Links: every href and src (and CSS url()) that points inside the site resolves to a file, and every #fragment exists.
3. JSON-LD: every application/ld+json block parses as JSON and has @context.
4. SEO: canonical, description, Open Graph and Twitter tags on every page; Highwire tags on every project page.
5. Claims: for a sample of project pages, the claim shown equals the bold claim in the repository README, read here
   independently of data/projects.json.
"""
import json
import subprocess
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

import pymupdf
sys.path.insert(0, str(Path(__file__).resolve().parent))
from quiet import quiet  # noqa: E402
from lxml import etree

SITE = Path(__file__).resolve().parents[1]
PUSH = SITE.parent
BASE = "https://hashirama1337s.github.io"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SPOT = ["certified-page-instanton", "ueda-chaos", "kinect-v1-depth-levels", "conic-records", "debruijn-newman-elliptic-curve",
        "certified-trapdoor-channel", "moment-map-local-maxima"]


class Collect(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self.ids, self.links, self.errors = [], [], [], []
        self.stack, self.headings, self.ld, self.meta = [], [], [], {}
        self.in_ld, self.buf, self.a_depth = False, [], 0
        self.claim_depth, self.claim = 0, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        if "id" in a:
            self.ids.append(a["id"])
        if any(k.startswith("on") for k in a):
            self.errors.append(f"inline event handler on <{tag}>")
        if tag == "a":
            if self.a_depth:
                self.errors.append("nested <a>")
            self.a_depth += 1
            if "href" not in a:
                self.errors.append("<a> without href")
        for k in ("href", "src"):
            if k in a:
                self.links.append((tag, a[k]))
        if tag == "img" and "alt" not in a:
            self.errors.append(f"img without alt: {a.get('src')}")
        if tag == "script":
            if a.get("src"):
                self.errors.append(f"external script {a['src']}")
            if a.get("type") == "application/ld+json":
                self.in_ld, self.buf = True, []
            elif not a.get("src"):
                self.errors.append("inline script other than JSON-LD")
        if tag == "link" and a.get("rel") == "stylesheet" and a.get("href", "").startswith("http"):
            self.errors.append(f"external stylesheet {a['href']}")
        if tag == "meta":
            key = a.get("name") or a.get("property")
            if key:
                self.meta.setdefault(key, []).append(a.get("content", ""))
        if tag == "link" and a.get("rel") == "canonical":
            self.meta.setdefault("canonical", []).append(a.get("href"))
        if re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))
        if self.claim_depth:
            self.claim_depth += tag not in VOID
        elif tag == "p" and "claim" in (a.get("class") or "").split():
            self.claim_depth = 1
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            if "svg" in self.stack[:-1]:
                self.stack.pop()  # self-closing is valid for SVG (foreign) elements
            else:
                self.errors.append(f"self-closed non-void <{tag}/>")

    def handle_endtag(self, tag):
        if tag == "a":
            self.a_depth -= 1
        if tag == "script" and self.in_ld:
            self.ld.append("".join(self.buf))
            self.in_ld = False
        if self.claim_depth:
            self.claim_depth -= 1
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"mismatched </{tag}> (open: {self.stack[-3:]})")
            if tag in self.stack:
                while self.stack and self.stack.pop() != tag:
                    pass
        else:
            self.stack.pop()

    def handle_data(self, data):
        if self.in_ld:
            self.buf.append(data)
        if self.claim_depth:
            self.claim.append(data)


def target_file(path):
    p = SITE / unquote(path).lstrip("/")
    if path.endswith("/") or p.is_dir():
        p = p / "index.html"
    return p


def readme_claim(repo):
    md = (PUSH / repo / "README.md").read_text(encoding="utf-8")
    m = re.search(r"^# .+?\n\s*\n\*\*(.+?)\*\*\s*\n", md, re.S)
    return " ".join(m.group(1).split())


def main():
    pages = sorted(f for f in SITE.rglob("*.html") if ".git" not in f.parts)
    fails, counts = [], {"internal": 0, "fragment": 0, "external": 0, "jsonld": 0}
    pdf_locs = {e.text for e in etree.parse(str(SITE / "sitemap.xml")).iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
                if e.text.endswith(".pdf")}
    stray = sorted(f.name for f in (SITE / "papers").glob("*.pdf")
                   if not (PUSH / f.stem / "paper.pdf").is_file()) if (SITE / "papers").exists() else []
    fails += [f"papers/{n}: no repository paper.pdf behind it" for n in stray]
    parsed, ids_by_page = {}, {}
    for f in pages:
        rel = "/" + str(f.relative_to(SITE)).replace("\\", "/")
        text = f.read_text(encoding="utf-8")
        if not text.startswith("<!DOCTYPE html>\n"):
            fails.append(f"{rel}: missing <!DOCTYPE html>")
        try:
            etree.fromstring(text.split("\n", 1)[1].encode("utf-8"), etree.XMLParser(recover=False, resolve_entities=False))
        except etree.XMLSyntaxError as e:
            fails.append(f"{rel}: not well-formed: {e}")
        c = Collect()
        c.feed(text)
        c.close()
        if c.stack:
            fails.append(f"{rel}: unclosed tags {c.stack}")
        fails += [f"{rel}: {e}" for e in c.errors]
        if not re.search(r'<html lang="en">', text):
            fails.append(f"{rel}: no lang")
        for tag, n in (("title", 1), ("main", 1), ("h1", 1), ("header", 1), ("footer", 1)):
            if c.tags.count(tag) != n:
                fails.append(f"{rel}: {c.tags.count(tag)} <{tag}> (want {n})")
        if "nav" not in c.tags:
            fails.append(f"{rel}: no <nav>")
        for a, b in zip(c.headings, c.headings[1:]):
            if b > a + 1:
                fails.append(f"{rel}: heading level skips h{a} -> h{b}")
                break
        dup = {i for i in c.ids if c.ids.count(i) > 1}
        if dup:
            fails.append(f"{rel}: duplicate ids {sorted(dup)}")
        for k in ("description", "canonical", "og:title", "og:description", "og:url", "og:image", "og:type",
                  "twitter:card", "twitter:title", "twitter:image"):
            if not c.meta.get(k) or not c.meta[k][0]:
                fails.append(f"{rel}: missing {k}")
        if rel.startswith("/projects/") and rel != "/projects/index.html":
            for k in ("citation_title", "citation_author", "citation_publication_date", "citation_doi"):
                if not c.meta.get(k):
                    fails.append(f"{rel}: missing {k}")
            repo = rel.split("/")[2]
            for u in c.meta.get("citation_pdf_url", []):
                if u != f"{BASE}/papers/{repo}.pdf":
                    fails.append(f"{rel}: citation_pdf_url {u} is not {BASE}/papers/{repo}.pdf")
                    continue
                site_pdf = SITE / "papers" / f"{repo}.pdf"
                committed = subprocess.run(["git", "-C", str(PUSH / repo), "show", "HEAD:paper.pdf"],
                                           capture_output=True).stdout
                if not committed.startswith(b"%PDF-") or not site_pdf.is_file() or site_pdf.read_bytes() != committed:
                    fails.append(f"{rel}: papers/{repo}.pdf missing or not byte-identical to {repo}'s committed paper.pdf")
                    continue
                ptitle = pymupdf.open(stream=committed, filetype="pdf").metadata["title"]
                if c.meta.get("citation_title", [""])[0] != ptitle:
                    fails.append(f"{rel}: citation_title differs from the PDF title {ptitle!r}")
                    continue
                if f"{BASE}/papers/{repo}.pdf" not in pdf_locs:
                    fails.append(f"{rel}: papers/{repo}.pdf not in the sitemap")
                    continue
                counts["pdf"] = counts.get("pdf", 0) + 1
            if (PUSH / repo / "paper.pdf").is_file() and not c.meta.get("citation_pdf_url"):
                fails.append(f"{rel}: {repo}/paper.pdf exists but the page has no citation_pdf_url")
        if not c.ld and rel != "/404.html":
            fails.append(f"{rel}: no JSON-LD")
        for block in c.ld:
            try:
                obj = json.loads(block)
                assert "@context" in obj
                counts["jsonld"] += 1
            except Exception as e:  # noqa: BLE001
                fails.append(f"{rel}: JSON-LD does not parse: {e}")
        parsed[rel] = c
        ids_by_page[rel] = set(c.ids)

    css_links = []
    for css in SITE.rglob("*.css"):
        for u in re.findall(r"url\(([^)]+)\)", css.read_text(encoding="utf-8")):
            css_links.append(("/" + str(css.relative_to(SITE)).replace("\\", "/"), u.strip("'\"")))

    def check(rel, url):
        u = urlparse(url)
        if u.scheme in ("http", "https"):
            if u.netloc == "hashirama1337s.github.io" and u.path.strip("/").split("/")[0] in {p.name for p in PUSH.iterdir()}:
                counts["external"] += 1  # a project site served by another repository (for example /y56-atlas/viewer/)
                return
            if u.netloc == "hashirama1337s.github.io":
                url = u.path + ("#" + u.fragment if u.fragment else "")
                u = urlparse(url)
            else:
                counts["external"] += 1
                return
        if u.scheme:
            fails.append(f"{rel}: unexpected scheme {url}")
            return
        path = u.path or rel
        if not path.startswith("/"):
            path = str(Path(rel).parent / path).replace("\\", "/")
        t = target_file(path)
        if not t.is_file():
            fails.append(f"{rel}: broken link {url}")
            return
        counts["internal"] += 1
        if u.fragment:
            trel = "/" + str(t.relative_to(SITE)).replace("\\", "/")
            if u.fragment not in ids_by_page.get(trel, set()):
                fails.append(f"{rel}: missing fragment {url}")
            else:
                counts["fragment"] += 1

    for rel, c in parsed.items():
        for _, url in c.links:
            check(rel, url)
    for rel, url in css_links:
        check(rel, url)

    # sitemap and robots
    sm = etree.parse(str(SITE / "sitemap.xml"))
    locs = [e.text for e in sm.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    for loc in locs:
        if not target_file(urlparse(loc).path).is_file():
            fails.append(f"sitemap: {loc} has no page")
    indexed = {p for p, c in parsed.items() if "noindex" not in " ".join(c.meta.get("robots", []))}
    for p in indexed:
        canon = parsed[p].meta["canonical"][0]
        if canon not in locs:
            fails.append(f"sitemap: canonical {canon} of {p} not listed")
    robots = (SITE / "robots.txt").read_text(encoding="utf-8")
    if "Allow: /" not in robots or f"Sitemap: {BASE}/sitemap.xml" not in robots or "Disallow" in robots:
        fails.append("robots.txt does not allow everything or does not name the sitemap")
    if not (SITE / ".nojekyll").is_file() or (SITE / ".nojekyll").stat().st_size:
        fails.append(".nojekyll missing or not empty")

    # every project page: the claim is one sentence-sized paragraph (12-05: an author line was read as the claim), and
    # display text names no tools (12-05 "quiet labels": say how it was checked once, on the home/reviewers' pages)
    LOUD = re.compile(r"computer[- ]assisted|\bAI\b|AI-[a-z]+", re.I)
    for rel, c in parsed.items():
        if not re.fullmatch(r"/projects/[a-z0-9-]+/index\.html", rel):
            continue
        claim = " ".join("".join(c.claim).split())
        if not claim or len(claim) > 900 or claim.startswith("Moki & Julio") or "## " in claim:
            fails.append(f"claim looks wrong on {rel} ({len(claim)} chars): {claim[:120]}")
        if LOUD.search(claim):
            fails.append(f"tool label in claim on {rel}: add a pair to tools/quiet.py or reword the README claim")
        h1 = re.search(r"<h1>(.*?)</h1>", (SITE / rel.lstrip("/")).read_text(encoding="utf-8"), re.S)
        if h1 and LOUD.search(h1.group(1)):
            fails.append(f"tool label in title on {rel}: extend TITLE_TAGS in build_site.py")

    # claims verbatim
    spot = []
    for repo in SPOT:
        c = parsed.get(f"/projects/{repo}/index.html")
        shown = " ".join("".join(c.claim).split()) if c else None
        want = quiet(readme_claim(repo))
        want_plain = " ".join(re.sub(r"\*\*|`", "", want).split())
        ok = shown == want_plain
        spot.append((repo, ok))
        if not ok:
            fails.append(f"claim mismatch {repo}:\n  page:   {shown}\n  README: {want_plain}")

    if any("human-catalog" in f.read_text(encoding="utf-8") for f in pages):
        fails.append("human-catalog appears on a page")

    og = sorted({c.meta["og:image"][0].replace(BASE + "/", "") for c in parsed.values()})
    print(f"qa_site: {len(pages)} pages; {counts['internal']} internal links ({counts['fragment']} with fragments) "
          f"resolve; {counts['external']} external links not fetched; {counts['jsonld']} JSON-LD blocks parse; "
          f"{len(locs)} sitemap URLs; {counts.get('pdf', 0)} citation_pdf_url point to a site copy of a committed paper.pdf (title matched, in sitemap)")
    print("qa_site: claim spot-check " + ", ".join(f"{r} {'MATCH' if ok else 'MISMATCH'}" for r, ok in spot))
    print(f"qa_site: og:image files expected from the social seat ({len(og)}): " + " ".join(og))
    missing = [o for o in og if not (SITE / o).is_file()]
    if missing:
        print(f"qa_site: note, {len(missing)} og:image files not yet present (placeholders)")
    for f in fails:
        print("FAIL", f)
    print("qa_site: " + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    sys.exit(main())
