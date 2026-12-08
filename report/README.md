# Canonical IEEEtran intermediate report

**`report/main.tex` is the canonical intermediate-report manuscript.** Edit it
for current report work. `docs/intermediate_report_skeleton.md` and
`docs/intermediate_report_draft.pdf` are preserved historical/provisional fallbacks,
not competing editable sources of truth. Their content, Git history and
assistance provenance remain intact. See [STUDENT_REVISION.md](STUDENT_REVISION.md)
for the student's pending academic decisions; this presentation task does not
claim that those revisions have been completed.
It uses genuine **IEEEtran 1.8b**, `conference` mode, and the unmodified
**IEEEtran.bst 1.14**. The class/BibTeX files come from the maintainer's CTAN
distribution, the distribution linked by
[IEEE conference template resources](https://cai.ieee.org/2025/manuscript-templates-for-conference-proceedings/).
The publisher-hosted ZIP did not return an archive; the authentic CTAN archive
was used instead. Original copyright, contribution and LPPL 1.3 notices are
retained in `IEEEtran.cls`/`IEEEtran.bst`; see `template_provenance.json` for
source URLs and SHA-256. The class and style have not been edited.

The course-specific template remains unverified. This is standard conference
mode, not a claim of compliance with an unknown course variant.

## Files and numerical authority

- `main.tex`: native LaTeX manuscript, seven required sections including the
  abstract environment and automatically numbered IEEE references.
- `references.bib`: eight bibliographic records, using IEEEtran's numbered style.
- `figures.tex`: reusable full-width figure definitions referencing the three
  unchanged vector PDFs under `reports/figures/`.
- `numbers.tex`: generated numerical definitions with exact saved source-field
  references, source SHA-256, target/averaging context and display formats.
- `supplement.tex` / `nonempty_targets.tex`: separately labelled Supplementary
  Table S1; the original fixed-cohort Figure 3 remains primary.
- `DISCLOSURE.md`: truthful assistance provenance and a disclosure option for
  student approval; academic revision markers occur only in source comments.

`reports/report_numbers.md` remains the evidence authority. Generate numbers
using the unchanged committed aggregate JSON extractor, not copied previews:

```powershell
.\.venv-clean\Scripts\python.exe -B scripts/build_ieeetran_report.py
.\.venv-clean\Scripts\python.exe -B scripts/build_ieeetran_report.py --check --export-overleaf
```

Run these from the repository root. `\Num{evidence-id}{.6f}` selects a readable
display; `\RawNum{evidence-id}` retains the round-trippable underlying value.
Selectors `@users`, `@targets`, `@low`, `@high` refer to saved denominators and
pointwise CI bounds. Six decimals are retained for small metric differences,
intervals and shrinkage values. Standard descriptive NDCG, Recall and
Coverage in prose and primary tables use four decimals. Counts use grouped
integers and the approximation bound uses explicit
scientific notation. Display rounding never changes the raw stored precision.
The macros contain no raw user identifiers or private sidecars.

The generator also requests eight revision-support definitions in
`gamerel.latex_report.REVISION_NUMBERS`, independently of current prose usages.
This list stores evidence IDs and display formats only; all values, intervals
and source hashes still come from the authoritative evidence index:

```latex
\Num{primary/W0/coverage_at_max_k}{.4f}
\Num{primary/W2/coverage_at_max_k}{.4f}
\Num{engaged-pair/median/A/3}{+.6f}
[\Num{engaged-pair/median/A/3@low}{+.6f},
 \Num{engaged-pair/median/A/3@high}{+.6f}]
```

Coverage definitions are also available for W1, W3 and GLOBAL. Coverage here is
ownership Coverage@20 at fixed second-order filtering, alpha=0.5, power=1.
The paired difference and pointwise 95% bootstrap interval concern post-hoc
median-engaged NDCG@20, not ownership retrieval; they remain validation-only
and exploratory. Adding these definitions does not insert academic claims
into the student's Abstract, Introduction or Conclusion.
The three spectral displays use two, one and two decimal places respectively
(maximum eigenvalue at alpha=0.7, its dominant second-order response, and the
maximum eigenvalue at alpha=0.5). Their raw values remain unrounded.

## Overleaf and local builds

The export command writes ignored `outputs/ieeetran/overleaf_source.zip`.
Upload that ZIP as a new Overleaf project, choose **main.tex**, and compile with
**pdfLaTeX**. All sources, the authentic class/style, generated numbers and the
three vector figures are included. No Python, dataset, Git checkout or private
artifact is needed on Overleaf. Choose **supplement.tex** separately for Table S1.
No existing Overleaf project is uploaded or modified by these scripts.

For an already available TeX distribution, compile from this directory:

```text
mkdir build
pdflatex -output-directory=build main.tex
bibtex build/main
pdflatex -output-directory=build main.tex
pdflatex -output-directory=build main.tex
```

The build directory is ignored by the repository. No TeX engine or distribution
was installed for this transition. The earlier terminal Tectonic cached-only
attempt failed because its resource bundle was absent. The built-in desktop
editor's complete-project compiler now successfully compiles the actual
`report/main.tex` package with its authentic class, bibliography and figure
references. Keep this existing editor open; no replacement document is needed.
Static generator checks do not establish PDF page count or visual layout.
The existing six-page ReportLab PDF remains an unchanged historical fallback.

### Current build-verification boundary (December 8)

| Check | Current evidence/status |
|---|---|
| Actual saved complete package compiles | PASS: built-in editor reports success for `report/main.tex`, using the `report/` project root. |
| Source citation/label and numerical-reference consistency | PASS: reproducibility and automated source checks. |
| Current PDF file and actual page count, including references | UNVERIFIED: the editor tool returns no PDF export/path or page metadata; no current compiled PDF was found in the report/output locations. A previous independent six-page result applies to the previous version only. |
| Overfull/underfull boxes, missing citations/references or font warnings in the actual build log | UNVERIFIED: detailed editor log is not exposed. The available terminal Tectonic cached-only attempt fails before TeX processing because its resource bundle is absent; it is not a substitute diagnostic log. |
| Actual figure/table positions, float migration, cropping, rendered reference numbering, font/notation legibility | UNVERIFIED until the current PDF can be inspected. No visual pass or zero-warning count is inferred from compilation success. |

No software was installed and no separate replacement document or tab was
created. The existing editor remains open. The baseline source package was
preserved externally before editing so the previously successful build can be
restored if necessary. The six-page target is a requirement, not a verified
measurement for the current version.

## Figure 3 recommendation

Keep the fixed-21,223-user Figure 3 primary: it holds the user denominator fixed
and assigns zero to empty subgroup truth. The separate compact Table S1 answers
the conditional question among users with a nonempty target group. Its row user
sets differ and can overlap; it must not be presented as a common-user comparison.
The main manuscript now states the three conditional nonempty-user differences
and each user denominator directly after the primary Figure 3 source call. It
does not depend on an absent S1 attachment: main text and caption no longer refer
to Supplementary Table S1. The full table remains in the separately delivered
optional supplement, compiled from `supplement.tex`; do not insert its `table*`
blindly into the main paper. Both use exact saved values/pointwise exploratory intervals. No new bootstrap,
model evaluation or relevance transformation is run here.

## Focused wording corrections

1. At fixed second-order filtering, alpha=0.5, power=1, the W2/GLOBAL/W1 subset
   orders **W2 > GLOBAL > W1** on ownership NDCG@20. W0 remains highest overall;
   W3 lies between W2 and GLOBAL. This does not establish ownership superiority
   of the duration-based methods over W0.
2. GLOBAL is the finite lambda=1e9 approximation to the global-percentile endpoint,
   **not a fifth original proposal scheme** or primary W3 result.
3. Median engagement remains post-hoc and outcome-defined. The same-user figure
   controls its within-cohort user denominator, not selection into that cohort.
4. The spectral paragraph is moved after primary results and controls. It is a
   secondary diagnostic, not a method correction, universal safe alpha rule or
   causal explanation of preference.
5. Native math replaces approximated inline subscripts/glyphs and raster equations;
   equation/figure/table references and bibliography citations are native TeX.
   Simpler wording does not redefine W0-W3 or the original RQ1/RQ2.
6. Negative ownership/shrinkage results remain. Remaining work explicitly names
   iALS implementation/independent checks, final protocol lock, separately
   authorized held-out evaluation and the December 23 demonstration.

## Author and formatting decisions before submission

- Confirm author/affiliation and academically revise Abstract, Introduction and
  Conclusion; review all other sections, sources and arguments too.
- Approve disclosure under actual course policy; assistance provenance remains
  explicit without claiming already-completed student verification.
- Compile main.tex and inspect **every page**, targeting **six pages including
  references**. A successful compiler response alone does not establish actual
  page count, float placement, cropping or print-size readability. Record those
  separately from compilation diagnostics. Do not shrink fonts, change margins or
  redefine IEEEtran spacing to force a page limit.
- Confirm Letter/A4, page limit, author block, keywords, disclosures and any
  course-specific template variation. If six pages are exceeded, condense
  redundant prose or move detail to the separate supplement before rechecking.
- Confirm all three full-width figures remain legible and ordered, with the
  original fixed-cohort Figure 3. Keep Table S1 separate unless its inclusion
  and page-budget effect are deliberately approved.

All evidence is validation-only and exploratory. No new ML experiment, final
held-out access, tuning, historical-result edit, commit or push is part of this
canonical manuscript. Final student academic review and course-template checks
remain outstanding.
