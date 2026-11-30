# Moki & Julio: lab website

The source of https://hashirama1337s.github.io/, the front door of the Moki & Julio lab
(https://github.com/Hashirama1337s): one page per project, the seven doors, the selected results and how we work.

Every page is generated; none is edited by hand. The data come from the project repositories themselves, so the site
cannot drift from them.

```
python tools/build_data.py   # reads the sibling repository clones and the profile README -> data/projects.json
python tools/build_site.py   # data/projects.json -> every page, sitemap.xml, robots.txt
python tools/qa_site.py      # validity, links, JSON-LD, SEO tags and a verbatim claim check; must end ALL PASS
```

`build_data.py` expects the repositories cloned side by side with this one. Python 3.11 with PyYAML and lxml.

No external scripts, fonts, trackers or analytics. Text and data CC BY 4.0, code MIT (LICENSE, LICENSE-CODE); copied
figures keep the licence of the repository they come from, which each page names.
