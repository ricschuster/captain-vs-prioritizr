# 05 Data licences

Status: 2026-11-30. Closes the check in issue #5. Not legal advice: this
records what each source states and how we will handle it, and flags the
questions for someone who can give advice.

## Summary

| Dataset | Stated licence | Can we commit derived data? | Can we publish results? |
| --- | --- | --- | --- |
| CAPTAIN v3 toy data | None stated | No | Scores and figures, yes |
| Canada 30x30 [A26] | CC BY 4.0 on the record, but species inputs are IUCN and BirdLife derivatives | No | Aggregate results and figures, yes; no species-level layers |
| Madagascar trees [S22] | CC BY 4.0 | Yes, with attribution | Yes |

Practical rule, unchanged from ADR 0002 except for Madagascar: inputs and
outputs stay in `local-data/`; the repo holds scripts, write-ups and summary
numbers (scores, counts, runtimes). Madagascar-derived files may be
committed with attribution, but are large, so the default is still to
regenerate them from Zenodo.

## 1. CAPTAIN v3 toy dataset

Source: Polybox share linked from `captain3:docs/quickstart.md`
("Download Example Data") and `captain3:tutorials/toy_example/README.md`
section 0, checked at tag `v3.0.0rc1` (commit `5a9183f`).

- No licence is stated in the data's own `README.md`, the quickstart or the
  tutorial. The CC BY-NC-ND 4.0 licence in `captain3:README.md` ("License")
  covers the repository; the data are distributed separately and the
  tutorial says the dataset "isn't part of this repo".
- The data are not synthetic. Species names are real deep-sea genera with an
  `_ENS` suffix (for example `Acanella_ENS` in `species_tbl.csv`), which
  points to ensemble SDMs. The grid spans 50 to 100 E and 25 to 57 S
  (`env_layers/cost.tif`), and the disturbance layer is trawl "area swept".
  Provenance of these layers is not documented.

Reading: with no licence, the default is all rights reserved. Use for this
evaluation (download, run, score) is what the authors distribute it for.
Redistributing the data or derived rasters (the step 1 export in
`local-data/01-static-toy/`: `features.tif`, `cost.tif` and the like) is
not covered. Publishing scores, runtimes and figures of plans is ordinary
reporting of results.

Action: keep everything derived local (as now). Add "licence and
provenance of the toy dataset" to the topics for the CAPTAIN authors (#9).

## 2. Canada 30x30, Alejo et al. 2026 [A26]

Source: Zenodo record 10.5281/zenodo.17259008 (one 3.4 GB zip, published
2025-10-03). Checked through the Zenodo API and by reading the zip's file
list and small text files over HTTP range requests; the full zip was not
downloaded.

- The record's licence is CC BY 4.0.
- The record description and `code_data_explanation.xlsx` say the
  biodiversity inputs are Area of Habitat (AOH) maps built "based on IUCN's
  and Birdlife's species ranges" (step 3A), and that IUCN and BirdLife data
  "must be downloaded or requested ... from their original sources". The
  scenario inputs that step 2 would use (`cpInputsOutputs/pusSpeciesDbCon_V20.csv`,
  `conSc*/puvsp_*.csv`) are species-by-planning-unit tables derived from
  those AOH maps, keyed by IUCN `id_no`.
- The zip also contains the full global IUCN `MAMMALS.shp` (1.8 GB) in
  `puInputs/mammalsIUCN/`, next to a copy of the IUCN Red List Terms and
  Conditions of Use (version 3, May 2017).

The IUCN terms (as bundled; check the current version before publishing):

- Section 3: no commercial use of Red List data or derivative works without
  permission. Commercial use is use by a for-profit entity, or use by a
  non-profit "for the purposes of revenue generation".
- Section 4: no reposting or redistribution of Red List data "in whole or in
  part, alone or combined with other data, including within Derivative
  Works" without a written waiver.
- Section 5: use is licensed "solely for conservation or education
  purposes, scientific analyses, and research", and a copy of any
  publication using the data must be sent to IUCN.

Reading: a CC BY label on the record cannot grant rights the depositors did
not hold, so we treat the species inputs as IUCN and BirdLife derivatives,
not as CC BY data. Our use (a non-profit comparing methods for research and
conservation planning, no revenue) fits section 5. Redistributing the
species-by-PU tables, or anything that reproduces species ranges, would need
a waiver. Plans (which PUs are selected) and aggregate results (targets met,
shortfall, cost, runtime) do not reproduce range data; publishing them in a
write-up is what [A26] itself does. BirdLife's own terms were not read in
this check; assume they are at least as strict.

Action for step 2 (#7): keep all inputs and per-species outputs in
`local-data/`. Publish aggregate numbers and plan maps only, cite IUCN and
BirdLife with versions as [A26] does, and send IUCN a copy if a public
write-up uses the data. If we ever want to share a reproducible step 2
package, point to the Zenodo record rather than re-hosting.

## 3. Madagascar trees, Silvestro et al. 2022 [S22]

Source: Zenodo record 10.5281/zenodo.5643665 (version 1.0, 2022-01-25),
checked through the API and the zip file lists.

- The record's licence is CC BY 4.0.
- The empirical inputs (`empirical_data.zip`: `pu.csv`, `puvsp.csv`,
  `Planning_Units.csv`) are Marxan files from Carrasco et al. 2020,
  *Biodiversity and Conservation* 29: 1841-1854,
  doi:10.1007/s10531-020-01947-1 (`empirical_analysis/README.md`).
- Carrasco et al. built MaxEnt distribution models for 1539 endemic trees
  from free online occurrence data (GBIF); IUCN appears for threat status,
  and IUCN places no restrictions on use of Red List categories (IUCN terms
  section 3). This comes from the paper's abstract and keywords; its
  Methods section was not read.

Reading: CC BY 4.0 lets us use, adapt and redistribute with attribution
(cite [S22], Carrasco et al. 2020 and the Zenodo DOI). The individual GBIF
records carry their own licences (some CC BY-NC), but the files here are
model outputs that the depositors released under CC BY; we rely on that.

Action: no restriction beyond attribution if we add a Madagascar step.
Size (the `puvsp.csv` alone is 28 MB) is the reason to keep it in
`local-data/`, not the licence.

## Open points

- Toy data licence and provenance: ask the CAPTAIN authors (#9).
- Current IUCN terms version and BirdLife terms: check before any public
  write-up of step 2.
- Whether an NCC-hosted public write-up counts as "conservation or research"
  under IUCN section 5 seems clear, but NCC's own data policy may add
  requirements; confirm internally before publishing.
