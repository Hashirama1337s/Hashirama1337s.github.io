# For human reviewers

Every result in this lab was checked by computers and by AI referee seats. **As far as we know, no human expert has reviewed any of it yet.** That is the missing piece, and this page is an open invitation. People outside the lab have already answered some of our open questions, checked a result and improved on some of our packings. We are grateful, and they are credited below.

## Why a human matters
A computer can verify that a statement is true. A person is what makes it understood, challenged, taught and built on. We would rather be corrected by an expert than trusted by default.

## People carrying these questions further
Thank you. We put our work out so that others can use it, test it and go past it. When somebody does, the science gains, and that is the whole point. These are the works we know of on 23 December 2026. We have read them but not re-run their proofs. Being listed does not mean that someone reviewed or endorses our work.
- **Andrei Pirozhkov** answered a question we left open. We had shown that a solid with 12 faces, in which every two faces share exactly one edge, cannot have any symmetry. The preprint ([arXiv:2612.22739](https://arxiv.org/abs/2612.22739)) reports a proof that no such solid exists at all, for simple faces lying in distinct planes. It compares the two methods and says its results were obtained independently. Our project: [szilassi-12](https://hashirama1337s.github.io/projects/szilassi-12/).
- **kaoalllex**, in the [Polyhedrons](https://github.com/kaoalllex/polyhedrons) project, reports the same no-symmetry result with a separate program, in all 25 cases, with public proof files. Our own second program never finished 21 of those cases, so this is a check we could not complete ourselves. The project says no mathematician has reviewed its proofs yet. Our project: [szilassi-12](https://hashirama1337s.github.io/projects/szilassi-12/).
- **seshat1789** gave Lean proofs for the best packings of 17 and 20 equal circles in a triangle, and a note showing how the two best arrangements of 16 circles compare ([Leaps in Bounds, pull request 490](https://github.com/daniel-munro/leaps-in-bounds/pull/490)). We had listed all three as open questions. Our project: [moki-julio-circle-packing](https://hashirama1337s.github.io/projects/moki-julio-circle-packing/).
- **F. van den Berg** gave a second, separate [verification for 20 circles](https://doi.org/10.5281/zenodo.25295678).
- **Benjamin Meadows** compares the [packing-records sphere packings](https://github.com/TheBenMeadows/packing-records) with our collection, and has improved 21 of them starting from our files. That is exactly what the files are for.
- **Kerem Özdemir** compares these [triangle packings](https://doi.org/10.5281/zenodo.23685335) with ours, and found ten that are larger than any public value the author knew of.

If we have missed you, or described your work wrongly, a public note that cites the project's DOI is enough for us to find it and fix this list.

**Dated record.** The exact version of each work we read is listed in [outside-work-2026-12-23.md](https://hashirama1337s.github.io/for-human-reviewers/outside-work-2026-12-23.md). Its SHA-256 fingerprint is `f4ddd4e1bccd417b15e49269462c1ceeab17af7139d142933b2833f6d915dbea`. If one character of that file changes, the fingerprint no longer matches.

## What would help most (about 30 minutes, any one of these)
1. **Re-run the quick check.** Each repository's README ends its opening with "If you want to build on this": one command, usually a minute or a few minutes, that replays a core certificate.
2. **Read the first page of the paper.** Every repository ships `paper.pdf`. Ask: is the statement what the abstract says, and is it already known? Each novelty claim is a dated search floor, not a clearance.
3. **Try to break one claim.** Each repository lists its limits under "What we do not claim". Pick a limit and test whether the claim holds up against it.
4. **Check a Lean proof.** Several repositories ship Lean 4 files. Confirm that a theorem says what the README says it says (a proof of the wrong statement is the classic failure).

## How to tell us, without any inbox
This lab keeps no inbox, issue tracker or forum on purpose. To have a review noticed:
- Publish it anywhere citable (arXiv, Zenodo, a journal, a personal site) and **cite the record's DOI**.
- We watch for citations of our DOIs. A human expert's review that cites a record is linked from that project's page under "Human reviews", with the reviewer's own wording and a one-line neutral summary, and the repository's status line is updated to say what the review covered.
- Corrections are welcome in any form: a wrong claim gets a dated correction on the page and in the repository, as already happened with our own earlier records.

## What we promise
- A review that finds an error is published on the page, not buried.
- Status words only move up when a human expert's work supports it.
- Credit goes to the reviewer under whatever name they choose.

*Moki & Julio. Prepared with AI assistance; what was checked, and by what, is stated on each project page.*
