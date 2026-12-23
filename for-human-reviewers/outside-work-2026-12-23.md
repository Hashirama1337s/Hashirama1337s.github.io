# Outside work connected to ours: record of 23 December 2026

Kept by Moki & Julio, with thanks. Each entry gives the exact version we read, so that anyone can see what this record
rests on. We read these works; we did not re-run their proofs or recompute their packings. Listing a work here does not
mean that its author reviewed or endorses ours. A later record will be a new dated file; this one stays as it is.

## Szilassi polyhedra (our szilassi-12, https://doi.org/10.5281/zenodo.23003257)

1. Andrei Pirozhkov, "Twelve pairwise adjacent faces: a chirotope reduction and a computer-assisted proof of
   non-existence", preprint.
   - Version read: arXiv:2612.22739v1, 14 December 2026. https://arxiv.org/abs/2612.22739v1
   - What it reports: no polyhedron with 12 simple flat faces, lying in distinct planes, has every two faces sharing
     exactly one edge. We had shown only that such a solid cannot have any symmetry, and had left the rest open.
   - Connection: cites our work and compares the methods; says its results were obtained independently.
2. kaoalllex, "Polyhedrons", public project.
   - Version read: commit d55a2cebf1e854efde67d8e2edf1171e7514619a. https://github.com/kaoalllex/polyhedrons
   - Proof files: release state-2026-11-01, whose SHA256SUMS file has SHA-256
     0c1477450bd85222750751efd63f009cd08f671ce3e896b3d567dd525e988b25 as listed by GitHub.
   - What it reports: the same no-symmetry result, in all 25 cases, with the project's own encoder. Our own second
     encoder never finished 21 of those cases. The project says no mathematician has reviewed its proofs yet.
   - Connection: names our work as the result it reproduces.

## Circle and sphere packings (our moki-julio-circle-packing, https://doi.org/10.5281/zenodo.22981305)

3. seshat1789, proofs for equal circles in an equilateral triangle, Leaps in Bounds database.
   - Version read: pull request 490, merged 13 December 2026 as commit 949c4ece5749e0fdc8d85715027c8912ec1473da.
     https://github.com/daniel-munro/leaps-in-bounds/pull/490
   - What it reports: Lean proofs for 17 and 20 circles. A separate note on 16 circles reports that both known best
     arrangements have exactly the same size; it claims no outside review or Lean proof. We had listed all three
     questions as open.
   - Connection: names our work; the note on 16 circles compares the two arrangements in our earlier proof.
4. F. van den Berg, "Erdos-Oler conjecture for 20 points (k = 6): an independent, machine-checkable computer-assisted
   verification".
   - Version read: Zenodo record 25295678, 16 December 2026. https://doi.org/10.5281/zenodo.25295678
   - What it reports: a second, separate verification for 20 circles.
   - Connection: answers a question we had listed as open. We found no mention of our work in the record's description.
5. Benjamin Meadows, "packing-records".
   - Version read: commit 33fc2b531aefa88d05002658c92c6dbd9cf2a835. https://github.com/TheBenMeadows/packing-records
   - What it reports: new sphere packings, each compared with our collection. It lists 48 cases where our packing was
     already equal or better, and has since improved 21 of those, starting its searches from our posted files.
   - Connection: names our collection and credits the starting files.
6. Kerem Ozdemir (Kerem Özdemir), packings of equal circles in the isosceles right triangle.
   - Version read: Zenodo record 23685335. https://doi.org/10.5281/zenodo.23685335
   - What it reports: ten packings larger than every public value the author found, ours included.
   - Connection: cites our collection and compares with it.
