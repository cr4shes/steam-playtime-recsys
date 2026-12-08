# Intermediate-report student revision checklist

**Historical/provisional ReportLab workflow.** As of December 8, 2026,
[report/main.tex](../report/main.tex) is the canonical intermediate-report manuscript.
This earlier checklist is retained as a record of the Markdown/ReportLab stage;
its source-status and rendering instructions below describe that historical stage.
Use the [current LaTeX guide](../report/README.md) and
[student academic-revision note](../report/STUDENT_REVISION.md) for present work.
Neither the historical Markdown nor its PDF is rewritten by this transition.

This is a student-review preview, not a submission-ready or course-certified
manuscript. The course-specific IEEE template has not been verified. The student
authorized the existing layout as a provisional IEEE conference layout. The
report-support workload is labelled December 8; the source records the actual
December 7, 2026 revision date. No experiment or new inference accompanies it.

## Source, evidence and layout

The existing [Markdown source](intermediate_report_skeleton.md) remains the single
editable manuscript, with its derived [PDF preview](intermediate_report_draft.pdf).
The [report-number index](../reports/report_numbers.md) is the numerical authority.
Evidence tokens such as `{{primary/W0/ndcg@20::.6f}}` resolve directly to its saved
JSON fields; do not replace them with an independently maintained numeric table.
`@low`/`@high` select saved pointwise interval bounds; `@users`/`@targets` select
their saved denominators. The resolved Markdown and reconciliation record live
only under ignored `outputs/report_preview/` and can be regenerated.

Figures 1-3 are the already committed primary weighting, target-dependence and
same-user disjoint-target figures. The older alpha/lambda plots are replaced in
the manuscript, not deleted from the research archive. Four compact tables retain
dataset, complementary fixed-alpha metrics, selected-alpha and shrinkage evidence.
Full-width top floats accompany continued two-column prose on pages 4-6; the
preview has six pages. It is designed for full-width figures, not single-column
reduction. Equation blocks (1)-(5) have visible numbers. The local percentile
numerator uses L_i/E_i counts for legibility, algebraically identical to the
original less-than/equal-count expression. Model mathematics is unchanged.

Provisional geometry: US Letter; side margins 0.625 in; top 0.75 in; bottom
1 in; two 3.5-in columns with a 0.25-in gutter. Body text is embedded STIX
Times-like serif at 10 pt. Tables use at least 8.2 pt; figure captions 8.5 pt.
Review page numbers are retained as navigation aids. These choices follow common
[IEEE conference guidance](https://ieee-cicc.org/wp-content/uploads/2017/09/SampleManuscript.pdf),
not a verified course template. IEEE provides
[conference template resources](https://cai.ieee.org/2025/manuscript-templates-for-conference-proceedings/).

## Section-by-section decisions

| Section | Integrated changes | Student revision/check |
|---|---|---|
| Abstract | Fixed ownership finding, bounded alpha/lambda outcomes, post-hoc engagement and diagnostic limitations; numerical fields resolve from the evidence index. | Confirm the emphasis reflects the intended contribution. Do not describe the secondary reversal as success of primary RQ1. |
| Introduction | Original problem motivation and arguments retained; ownership RQ1 made explicitly primary, sparse-item RQ2 retained, post-hoc RQ1b distinguished. | Rewrite in your own academic voice where needed; assess whether "richer" should be softened to "additional" signal. Do not infer satisfaction from duration. |
| Related Work | Original Hu/SCGRec/CPGRec/Turbo-CF distinctions and methodological discussion retained. | Read the cited papers; confirm each paraphrase and the distinction between a percentile-inspired control and a complete published method. W1 is not the Hu ALS objective; this study does not benchmark full SCGRec or CPGRec. |
| Proposed Work | Original formulas and training-only policies retained; clarified missing/zero values, W1_EPS, target estimands, GLOBAL, both shuffles and spectral-rescaling status. | Check notation/units, the W3 neutral missing value, stable masking/ties and cold/empty policies against the implementation. Approve the numerical-reference source format before further editing. |
| Experimental Results | Three verified figures replace redundant sensitivity plots; fixed versus selected alpha remains separate. Added exploratory engaged/disjoint outcomes and updated the previously obsolete spectral explanation. | Preserve exact cohorts and target definitions. Fixed-cohort empty truth is zero, not a dropped user. Intervals are pointwise and exploratory. Never call alpha 0.3 globally optimal or positive shrinkage beneficial for sparse items here. |
| Conclusion | Retains negative ownership/shrinkage findings; adds bounded secondary and mechanism interpretation. | Assess what the evidence supports and qualify proposed explanations. iALS and protocol approval remain unfinished. Do not imply final held-out performance. |
| References | Eight numbered references retained; missing CPGRec, Turbo-CF and sampled-metric page ranges supplied from bibliographic records. Redundant secondary links removed from the printed list. | Check final course citation style, venue abbreviations, DOI links and any additional citation needed for an argument you add. |

## Scientific interpretation checks

- Ownership retains every validation interaction regardless of duration and cold
  targets as misses. Median engagement is a different, post-hoc target with an
  outcome-defined cohort; conditioning does not identify independent user types.
- Same-user target groups hold the user denominator fixed, not the selection of
  that cohort. Their subgroup NDCGs use different ideal denominators and do not
  add to ownership NDCG. Missing duration is unknown, not observed zero.
- No positive lambda in the bounded fixed-alpha study exceeds the W2 sparse-hit
  anchor. Relevant-target interactions, unique target games and catalog group
  sizes are separately stated. Group recall is not user-macro NDCG.
- GLOBAL approximates a global percentile reference at finite lambda; it is not
  original W3. W2_SHUF/GLOBAL_SHUF remain assignment negative controls with few
  seeds, not new recommenders or formal permutation tests.
- The alpha anomaly explanation is supported by the measured graph spectrum,
  polynomial response and diagnostic controls. It is not a proven coding defect,
  universal safe alpha range or causal theory of preference. Spectral rescaling
  remains outside the original method.
- Bootstrap intervals are pointwise paired user intervals conditional on fixed
  training/items/models/seeds. Validation-based filter/target/alpha choices are
  not made confirmatory by Wilcoxon/Holm. No new statistical inference was run.
- Observability-stratum target totals are absent from saved aggregates and are
  not invented or used in these figures. Missing-at-random is not established.

## Template, authorship and submission decisions still open

1. Obtain the actual course template and confirm Letter versus A4, margin/font
   requirements, page-limit treatment of references, author block, headers/page
   numbering, caption style, keywords and any acknowledgments or disclosure rules.
2. Supply the correct student author name, affiliation and any required contact
   details. The preview explicitly marks these pending; none is fabricated.
3. Review the entire text and arguments. AI assistance is explicitly disclosed in
   the preview; student verification is not claimed as already completed. Confirm
   course policy and final disclosure wording without erasing drafting provenance.
4. Check every equation, table, figure, link and reference at final print size.
   The preview is six pages; a course template can change pagination. Any edits
   require regeneration and another layout check. Before submission, replace
   repository-relative reproducibility links with reviewed stable repository
   revision links if the PDF will be distributed without the repository.
5. State the remaining iALS/protocol work truthfully. Do not imply this integration
   completes the proposal or authorizes access to held-out evaluation data.

## Reproduce and check

From the repository root, using the existing development environment:

```powershell
.\.venv-clean\Scripts\python.exe -B scripts/build_report_evidence.py --check
.\.venv-clean\Scripts\python.exe -B scripts/prepare_intermediate_report.py
.\.venv-clean\Scripts\python.exe -B scripts/report_math.py --source outputs/report_preview/intermediate_report_resolved.md --output-dir outputs/report_preview/math
```

Use the optional document Python runtime that provides ReportLab/Pillow; set
`RECSYS_DOCUMENT_PYTHON` locally to that executable (never a machine-specific
path in committed metadata). This introduces no recommendation-package dependency:

```powershell
& $env:RECSYS_DOCUMENT_PYTHON -B scripts/render_intermediate_report.py --source outputs/report_preview/intermediate_report_resolved.md --asset-root docs --output docs/intermediate_report_draft.pdf --math-dir outputs/report_preview/math --font-dir .venv-clean/Lib/site-packages/matplotlib/mpl-data/fonts/ttf
.\.venv-clean\Scripts\python.exe -B scripts/prepare_intermediate_report.py --check
.\.venv-clean\Scripts\python.exe -B -m pytest tests/test_manuscript.py tests/test_report_evidence.py -p no:cacheprovider
.\.venv-clean\Scripts\python.exe -B -m gamerel.privacy
```

`--check` on the preparation script writes no files. Both preparation modes
validate committed aggregate inputs, reference IDs, required sections, figure/
table/reference sequences and scientific caveats. They do not load raw data,
private sidecars, fit models or compute new inference. Original result files,
figure assets, evidence index and Proposal v5 are preserved.
