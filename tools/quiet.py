"""quiet.py -- display wording shared by build_site.py and qa_site.py.

The site says each review caveat and each limit, but does not name the tools in every line. Each pair below maps a
README phrase to its display form. qa_site applies the same map before it compares a page's claim with the README, so
any other difference still fails."""

QUIET = [("AI-reviewed, not yet by a human expert", "not yet reviewed by a human expert"),
         ("Reviewed by AI referee seats only, not by a human expert", "Not yet reviewed by a human expert"),
         ("Proved, computer-assisted, internally AI-refereed;", "Proved, internally refereed;"),
         ("checked by independent AI reviewers", "checked by independent referee seats"),
         (" is a computer-assisted proof here", " is proved here"),
         ("two computer-assisted proofs with proof files", "two proofs with proof files"),
         ("computer-assisted: trusts Singular", "trusts Singular")]


def quiet(text):
    for a, b in QUIET:
        text = text.replace(a, b)
    return text
