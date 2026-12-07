# IEEEtran conference-format alternative

This is a separate alternative to the unchanged working manuscript in
`docs/intermediate_report_skeleton.md` and `docs/intermediate_report_draft.pdf`.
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
pointwise CI bounds. Six decimals are retained for small metric differences and
intervals; counts use grouped integers and the approximation bound uses explicit
scientific notation. Display rounding never changes the raw stored precision.
The macros contain no raw user identifiers or private sidecars.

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

The build directory is ignored by the repository. No TeX engine,
distribution or package bundle was installed for this task. The existing local
Tectonic executable failed an offline/cached-only probe because its default
resource bundle is not cached; it produced no PDF. Therefore **the new LaTeX PDF
has not been compiled or visually verified locally**. Static checks are not a
substitute for compilation. The existing six-page ReportLab PDF remains the
working fallback.

## Figure 3 recommendation

Keep the fixed-21,223-user Figure 3 primary: it holds the user denominator fixed
and assigns zero to empty subgroup truth. The separate compact Table S1 answers
the conditional question among users with a nonempty target group. Its row user
sets differ and can overlap; it must not be presented as a common-user comparison.
Both use exact saved values/pointwise exploratory intervals. No new bootstrap,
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
  references**. Actual page count, float placement, table/caption cropping,
  bibliography pagination, native math glyphs and print-size readability remain
  **unverified until compilation**. Do not shrink fonts, change margins or
  redefine IEEEtran spacing to force a page limit.
- Confirm Letter/A4, page limit, author block, keywords, disclosures and any
  course-specific template variation. If six pages are exceeded, condense
  redundant prose or move detail to the separate supplement before rechecking.
- Confirm all three full-width figures remain legible and ordered, with the
  original fixed-cohort Figure 3. Keep Table S1 separate unless its inclusion
  and page-budget effect are deliberately approved.

All evidence is validation-only and exploratory. No new ML experiment, final
held-out access, tuning, historical-result edit, commit or push is part of this
alternative. Compilation and final student review remain outstanding.
