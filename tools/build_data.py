"""Build data/projects.json, the single data source of the lab website.

It reads the sibling repository clones (every folder next to this site repository, except the profile repository,
this site and any deleted project) and the profile README. Nothing here is typed by hand: titles, claims, plain-words
excerpts, figures, metadata, doors and DOIs all come from the repositories themselves.

    python tools/build_data.py            # writes data/projects.json and copies hero figures into projects/<repo>/

Inputs per repository: README.md (H1, the bold claim, the "In plain words" section, the first figure), CITATION.cff,
.zenodo.json, git tags and dates. Inputs from the profile repository: README.md (statement, doors, Selected results,
How we work, What we do not claim, the map of the lab, status words, All projects) and llms.txt
(each project's one-line status summary).
"""
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

SITE = Path(__file__).resolve().parents[1]
PUSH = SITE.parent
PROFILE = "Hashirama1337s"
EXCLUDE = {PROFILE, SITE.name, "human-catalog"}  # human-catalog is deleted and must never appear
OWNER = "Hashirama1337s"
GH = f"https://github.com/{OWNER}"
HERO_MAX_BYTES = 1_200_000
STATUS_WORDS = ["PROOF DRAFT", "PROVED", "CERTIFIED", "EXACT", "CONDITIONAL", "NUMERICAL", "MEASURED", "SIMULATION"]


def read(p):
    return Path(p).read_text(encoding="utf-8")


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def sections(md, level=2):
    """Split markdown into {heading: body} at the given heading level (fenced code is respected)."""
    out, cur, buf, fence = {}, None, [], False
    mark = "#" * level + " "
    for line in md.splitlines():
        if line.startswith("```"):
            fence = not fence
        if not fence and line.startswith(mark):
            if cur is not None:
                out[cur] = "\n".join(buf).strip("\n")
            cur, buf = line[len(mark):].strip(), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf).strip("\n")
    return out


def blocks(body):
    """Split a section body into blocks: ('p', text), ('ul', [items]), ('table', [[cells]]), ('h3', text)."""
    out, lines, i = [], body.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append(("code", "\n".join(lines[i + 1:j])))
            i = j + 1
            continue
        if line.startswith("### "):
            out.append(("h3", line[4:].strip()))
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.fullmatch(r"\|(\s*:?-{3,}:?\s*\|)+", lines[i].strip()):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split(" | ")])
                i += 1
            out.append(("table", rows))
            continue
        if re.match(r"^\s*(-|\d+\.) ", line):
            items = []
            while i < len(lines) and lines[i].strip():
                if re.match(r"^(-|\d+\.) ", lines[i]):
                    items.append(re.sub(r"^(-|\d+\.) ", "", lines[i]).strip())
                else:
                    items[-1] += " " + lines[i].strip()
                i += 1
            out.append(("ul", items))
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(("|", "### ", "```")) \
                and not re.match(r"^(-|\d+\.) ", lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append(("p", " ".join(para)))
    return out


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip()


def table_link(cell):
    m = re.search(r"\[([^\]]+)\]\(([^)]+)\)", cell)
    return (m.group(1), m.group(2)) if m else (cell, None)


# ---------------------------------------------------------------- profile README

def unfold(body, keep_title=False):
    """Drop the <details> wrapper GitHub uses to fold a section; its summary becomes a bold lead line or goes."""
    body = re.sub(r"</?details>\n?", "", body)
    return re.sub(r"<summary><b>(.+?)</b></summary>", r"**\1.**" if keep_title else "", body)


def parse_profile():
    md = read(PUSH / PROFILE / "README.md")
    sec = sections(md)
    head = md.split("\n## ", 1)[0]
    lab = {"name": re.search(r"^# (.+)$", md, re.M).group(1).strip()}
    m = re.search(r"^\*\*(.+?)\*\*\s*\n(.+?)\n\n", head, re.M | re.S)
    lab["statement_md"] = " ".join(m.group(1).split())
    lab["statement_more_md"] = " ".join(m.group(2).split())
    # its own line, or the tail of the "Website" line since the profile linked the site
    lab["licence_line_md"] = re.search(r"(?:^|· )(Moki & Julio · .+)$", head, re.M).group(1)
    topics = sec["Explore by topic"]
    lab["doors_caption_md"] = re.sub(r"<[^>]+>", "", re.search(r"<sub>(.+?)</sub>", topics).group(1))
    lab["doors"] = []
    for slug, svg, alt in re.findall(r'href="#user-content-([a-z0-9-]+)"><img src="(brand/door-[a-z]+\.svg)"[^>]*alt="([^"]+)"', topics):
        name, count = alt.split(": ")
        lab["doors"].append({"slug": slug, "name": name, "count_label": count, "tile": svg, "alt": alt})

    sel = blocks(sec["Selected results"])
    lab["selected_intro_md"] = next(t for k, t in sel if k == "p")
    # the illustrated cards: newest results first, then the "Earlier highlights" group
    lab["selected"] = []
    for tier, part in zip(("newest", "earlier"), sec["Selected results"].split("### Earlier highlights")):
        for repo, svg, alt in re.findall(rf'<a href="{re.escape(GH)}/([a-z0-9-]+)"><img src="(brand/card-[a-z0-9-]+\.svg)"[^>]*alt="([^"]+)"', part):
            lab["selected"].append({"repo": repo, "tier": tier, "card": svg, "alt": html.unescape(alt)})
    if not {s["tier"] for s in lab["selected"]} == {"newest", "earlier"}:
        raise SystemExit("build_data: the profile's Selected results cards were not found")

    lab["plain_words"] = blocks(sec["In plain words"])
    lab["how_we_work"] = blocks(unfold(sec["How we work"]).split("- **Certificates.**")[0])
    lab["do_not_claim"] = blocks(unfold(sec["What we do not claim"], keep_title=True))
    lab["status_words"] = [b for b in blocks(sec["How to read any of our repositories"]) if b[0] in ("table", "p")]
    lab["glossary"] = blocks(unfold(sec["Words you will meet"]))
    lab["footer_md"] = md.rstrip().splitlines()[-1].strip().strip("*")

    # the map of the lab: door -> [(repo, hook)]
    hooks, door_of_map = {}, {}
    for door_name, body in sections(sec["The map of the lab"], 3).items():
        for item in next(t for k, t in blocks(body) if k == "ul"):
            mm = re.match(r"\[\*\*([a-z0-9-]+)\*\*\]\(([^)]+)\) - (.+)$", item)
            hooks[mm.group(1)] = mm.group(3).strip()
            door_of_map[mm.group(1)] = door_name
    lab["map_intro_md"] = blocks(sec["The map of the lab"].split("\n### ", 1)[0])[0][1]

    allp = next(t for k, t in blocks(unfold(sec["All projects"])) if k == "table")
    order = []
    for r in allp[1:]:
        repo, _ = table_link(r[0])
        doi = re.search(r"doi:(10\.\d+/[^\]]+)\]", r[2]).group(1)
        order.append({"repo": repo, "door": r[1], "doi": doi})
    lab["all_projects_intro_md"] = next(t for k, t in blocks(unfold(sec["All projects"])) if k == "p")
    return lab, hooks, door_of_map, order


def parse_llms():
    out = {}
    for line in read(PUSH / PROFILE / "llms.txt").splitlines():
        m = re.match(r"^- \[([a-z0-9-]+)\]\([^)]+\): (.+)$", line)
        if m:
            out[m.group(1)] = re.sub(r"\s*DOI: https://doi\.org/\S+\s*$", "", m.group(2)).strip()
    return out


# ---------------------------------------------------------------- repositories

def status_words(text):
    found = []
    for w in STATUS_WORDS:
        for m in re.finditer(rf"(?<![A-Za-z]){w}(?![A-Za-z])", text):
            if w == "PROVED" and text[max(0, m.start() - 6):m.start()].endswith("PROOF "):
                continue
            found.append((m.start(), w))
    seen, out = set(), []
    for _, w in sorted(found):
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def plain_excerpt(readme):
    sec = sections(readme).get("In plain words", "")
    paras = []
    for kind, text in blocks(sec):
        if kind != "p" or text.startswith(("![", "*Figure", "|")) or (text.startswith("*") and not text.startswith("**")):
            continue
        text = re.sub(r"!\[\]\(brand/icon-picture\.svg\)\s*", "", text)
        if re.search(r"!\[", text):
            continue
        paras.append(text)
    picture = [p for p in paras if re.search(r"(?i)idea in one picture|^\*\*A picture\.|^\*\*The picture\.", p)]
    keep = paras[:2]
    if picture and picture[0] not in keep:
        keep.append(picture[0])
    return keep


def hero(repo_dir, readme):
    lines = readme.splitlines()
    for i, line in enumerate(lines):
        for alt, src in re.findall(r"!\[([^\]]*)\]\(([^)\s]+)\)", line):
            if re.search(r"brand/(doi|licen|lab|icon|chips|header)|scorecard|SCORECARD", src) or src.startswith("http"):
                continue
            f = repo_dir / src
            if not f.is_file() or f.stat().st_size > HERO_MAX_BYTES or not alt.strip():
                continue
            caption = None
            for nxt in lines[i + 1:i + 4]:
                s = nxt.strip()
                if s.startswith("*") and not s.startswith("**") and s.endswith("*"):
                    caption = s.strip("*").strip()
                    break
                if s and not s.startswith("*"):
                    break
            return {"src": src, "alt": alt.strip(), "caption_md": caption, "bytes": f.stat().st_size}
    return None


def norm_license(lic):
    if lic is None:
        return []
    return lic if isinstance(lic, list) else [lic]


def collapse(s):
    return " ".join(str(s or "").split())


def repo_record(name, llms, hooks, door_of_map, order_row, order_index):
    d = PUSH / name
    readme = read(d / "README.md")
    cff = yaml.safe_load(read(d / "CITATION.cff"))
    zen = json.loads(read(d / ".zenodo.json")) if (d / ".zenodo.json").exists() else {}
    h1 = re.search(r"^# (.+)$", readme, re.M).group(1).strip()
    # the bold paragraph directly under the title, never crossing a blank line; an author line is not a claim (12-05)
    m = re.search(r"^# [^\n]+\n\s*\n\*\*((?:(?!\n\s*\n).)+?)\*\*\s*\n", readme, re.M | re.S)
    if not m or m.group(1).lstrip().startswith("Moki & Julio"):
        raise SystemExit(f"build_data: {d.name}/README.md has no one-line bold claim under its title (house layout)")
    claim = " ".join(m.group(1).split())
    version = str(cff.get("version") or zen.get("version") or "")
    cff_doi = str(cff.get("doi") or "")
    date, date_source = None, None
    if cff.get("date-released"):
        date, date_source = str(cff["date-released"]), "CITATION.cff date-released"
    elif version and git(d, "tag", "-l", f"v{version}"):
        date, date_source = git(d, "log", "-1", "--format=%cs", f"v{version}"), f"git tag v{version}"
    else:
        date, date_source = git(d, "log", "--reverse", "--format=%cs").splitlines()[0], "first commit"
    kws = []
    for k in list(cff.get("keywords") or []) + list(zen.get("keywords") or []):
        if k.lower() not in {x.lower() for x in kws}:
            kws.append(k)
    names = set(git(d, "ls-files").splitlines())  # exact, case-sensitive names as GitHub serves them
    papers = [p for p in ("paper.md", "PAPER.md", "NOTE.md") if p in names]
    # the typeset paper (tools/make_pdf.py in each repository); only a committed paper.pdf counts
    pdfs = ["paper.pdf"] if "paper.pdf" in names else []
    llm = llms.get(name, "")
    words = status_words(llm) or status_words(re.sub(r"`", "", claim))
    sealed = re.search(r"((?:\d+|[A-Z][a-z]+(?:-[a-z]+)?) sealed tests?[^.]*\.)", llm)
    h = hero(d, readme)
    return {
        "repo": name,
        "title": h1,
        "claim_md": claim,
        "cff_title": collapse(cff.get("title")),
        "zenodo_title": collapse(zen.get("title")),
        "abstract": collapse(cff.get("abstract")),
        "version": version,
        "doi": order_row["doi"],
        "cff_doi": cff_doi,
        "door": order_row["door"],
        "door_slug": slugify(order_row["door"]),
        "map_door": door_of_map.get(name),
        "hook_md": hooks.get(name, ""),
        "summary": llm,
        "status_words": words,
        "sealed_line": sealed.group(1) if sealed else None,
        "date_published": date,
        "date_source": date_source,
        "last_commit": git(d, "log", "-1", "--format=%cs"),
        "branch": git(d, "branch", "--show-current") or "main",
        "license": norm_license(cff.get("license")),
        "keywords": kws,
        "paper": papers[0] if papers else None,
        "pdfs": pdfs,
        "plain_md": plain_excerpt(readme),
        "hero": h,
        "github": f"{GH}/{name}",
        "zenodo": "https://zenodo.org/records/" + order_row["doi"].rsplit(".", 1)[-1],
        "newest_rank": order_index,
    }


def main():
    lab, hooks, door_of_map, order = parse_profile()
    llms = parse_llms()
    repos = sorted(p.name for p in PUSH.iterdir() if p.is_dir() and (p / "README.md").exists() and p.name not in EXCLUDE)
    by_order = {r["repo"]: (i, r) for i, r in enumerate(order)}
    problems = []
    for r in repos:
        if r not in by_order:
            problems.append(f"{r}: repository not in the profile's All projects table")
    for r in by_order:
        if r not in repos:
            problems.append(f"{r}: in the All projects table but no local clone")
    projects = []
    for name in sorted(repos, key=lambda n: by_order.get(n, (999,))[0]):
        if name not in by_order:
            continue
        i, row = by_order[name]
        rec = repo_record(name, llms, hooks, door_of_map, row, i)
        if rec["cff_doi"] and rec["cff_doi"] != rec["doi"]:
            problems.append(f"{name}: CITATION.cff DOI {rec['cff_doi']} differs from the profile table DOI {rec['doi']}")
        if rec["map_door"] and rec["map_door"] != rec["door"]:
            problems.append(f"{name}: door differs between the map ({rec['map_door']}) and the table ({rec['door']})")
        if not rec["hook_md"]:
            problems.append(f"{name}: no hook in the map of the lab")
        projects.append(rec)
    assert not any(p["repo"] == "human-catalog" for p in projects)

    # copy hero figures next to each project page (the page credits the repository); drop stale files first
    live = {p["repo"] for p in projects}
    for d in (SITE / "projects").glob("*/") if (SITE / "projects").exists() else []:
        if d.is_dir():
            if d.name not in live:
                shutil.rmtree(d)
                continue
            for f in d.iterdir():
                if f.is_file() and f.name != "index.html":
                    f.unlink()
    for p in projects:
        if p["hero"]:
            src = PUSH / p["repo"] / p["hero"]["src"]
            dst = SITE / "projects" / p["repo"] / Path(p["hero"]["src"]).name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            p["hero"]["file"] = Path(p["hero"]["src"]).name

    # the illustrated header each repository opens with
    for p in projects:
        src = PUSH / p["repo"] / "brand" / "header.svg"
        p["header_alt"] = None
        m = re.search(r"!\[([^\]]+)\]\(brand/header\.svg\)", read(PUSH / p["repo"] / "README.md"))
        if src.is_file() and m:
            dst = SITE / "projects" / p["repo"] / "header.svg"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            p["header_alt"] = m.group(1)
        else:
            problems.append(f"{p['repo']}: no illustrated header (brand/header.svg shown in the README)")

    # the typeset papers, served from this site (same host as the abstract pages, as Google Scholar prefers):
    # papers/<repo>.pdf is byte for byte the paper.pdf committed in the repository; its Title is the citation_title
    import pymupdf
    pdir = SITE / "papers"
    pdir.mkdir(exist_ok=True)
    for f in pdir.glob("*.pdf"):
        f.unlink()
    for p in projects:
        p["pdf_title"] = None
        if p["pdfs"]:
            data = subprocess.run(["git", "-C", str(PUSH / p["repo"]), "show", "HEAD:paper.pdf"],
                                  capture_output=True, check=True).stdout
            (pdir / f"{p['repo']}.pdf").write_bytes(data)
            p["pdf_title"] = pymupdf.open(stream=data, filetype="pdf").metadata["title"]

    # brand assets from the profile repository
    for f in (PUSH / PROFILE / "brand").rglob("*.svg"):
        dst = SITE / "assets" / "brand" / f.relative_to(PUSH / PROFILE / "brand")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dst)

    out = {
        "generated_from": "sibling repository clones and the profile README; see tools/build_data.py",
        "profile_commit": git(PUSH / PROFILE, "log", "-1", "--format=%h %cs"),
        "lab": lab,
        "projects": projects,
        "problems": problems,
    }
    (SITE / "data").mkdir(exist_ok=True)
    (SITE / "data" / "projects.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"build_data: {len(projects)} projects, {len(lab['selected'])} selected results, {len(lab['doors'])} doors")
    for p in problems:
        print("  WARNING:", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
