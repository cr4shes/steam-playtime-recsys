# Student correction sheet — December5 evidence

This is a targeted editing handoff. The existing report source and five-page PDF
have not been rewritten. The student remains the final academic author/editor.
All added numerical statements below are locally reproduced validation evidence:
[scientific summary](../reports/dec05_scientific_controls.md) and
[hashed records](../results/dec05_evidence.json). No test-set result is available.

1. **Spectral mechanism — Experimental Results, PDF page3.** Replace the sentence
   “The cause of the accuracy collapse is not isolated by this bounded study” with:

   > Subsequent diagnostics identify excessive graph scale as the mechanism for
   > the observed W0 collapse. At alpha=0.7 the maximum training-graph eigenvalue is
   > 22.329153 and nine eigenvalues exceed2. The second-order response
   > f(t)=2t-t² is negative above2, giving f(22.329153)=-453.932760. W2 likewise has
   > ten eigenvalues above2. W0 alpha=0.7 validation NDCG@20 changes from0.015412
   > to0.471665 with the explicitly diagnostic input P/lambda_max(P), while the
   > original linear filter gives0.444396. These controls support the spectral-scale
   > explanation; spectral rescaling is not part of the accepted Turbo-CF method.

   Keep original model equations unchanged. Do not infer a universally invalid
   alpha range from this dataset. At alpha0.5 both W0/W2 graphs have radius1 under
   the project's weighted degree convention; this is distinct from explicitly
   normalizing an arbitrary-alpha graph by its measured spectral radius.

2. **Near99% tail share — same paragraph and any breadth discussion.** Replace
   “Tail share approaches99%” plus its interpretation with:

   > Near99% tail share at alpha=0.7 accompanies a pathological second-order filter
   > outcome and severe accuracy loss. The fixed256-user W0 diagnosis shows a
   > reversal of the popularity–mean eligible-score association from+0.961754 to
   > -0.963650; the typical popular relevant target moves from rank12 to2375.
   > This concentration does not demonstrate better recommendations for tail games.

   Keep the full-validation and256-user denominators distinct. Do not characterize
   this pathological outcome as a desirable breadth/accuracy trade-off. The
   ordinary alpha0.3/0.5 accuracy-versus-coverage comparisons remain separate.

3. **Grid-limited alpha selection — Abstract, Results TableIII, Conclusion.** The
   Results already limits selection to {0.3,0.5,0.7}; retain that restriction.
   Prefer “Alpha0.3 achieved the highest validation NDCG@20 among the three tested
   values for each scheme.” Never use “globally optimal alpha0.3.” These are
   selected-validation sensitivity results, not test results or a global optimum.

4. **Small W3/W2 difference — Results/Conclusion, PDF pages3–4.** Replace any
   interpretation of “W3 overtakes W2 slightly” with:

   > At the matched-grid selected alpha0.3, W3 minus W2 NDCG@20 is0.000419.
   > This small descriptive difference is conditional on validation selection;
   > no independent significance or practical-superiority claim is established.

   Preserve the fixed-alpha0.5 ordering W0>W2>W3>W1 and selected ordering
   W0>W3>W2>W1. Do not attach the old fixed-alpha confidence intervals to this
   newly selected difference.

5. **Global percentile control — add a short Results paragraph/table after
   bounded shrinkage sensitivity.** Suggested text:

   > A separate global-percentile endpoint control uses W3 lambda=1e9 at fixed
   > alpha0.5, second-order filtering and power1. Its maximum weight deviation from
   > the training-only global-midrank reference is1.36e-5; missing durations remain
   > neutral. Validation NDCG@20 is0.492056 and coverage0.623130, versus W2's0.508472
   > and0.692681. Sparse/middle/dense target hits are50/332/58886, compared with
   > W2's59/417/62074 on the same516/2395/113393 targets. W0 remains highest overall
   > at NDCG0.514147. This finite-lambda diagnostic separates game-relative from
   > approximately global percentiles; it does not replace primary W3 lambda15.

   Report the finite approximation explicitly. Keep group recall, item coverage,
   tail recommendation share and overall macro user NDCG distinct. No joint
   alpha/lambda tuning or new significance test was performed.

6. **W2_SHUF — retain negative-control status, Results PDF page4.** Add or retain:

   > Local percentiles outperform the global endpoint in this fixed comparison,
   > but this does not establish that exact duration-to-user assignment is useful.
   > The three prior within-game W2_SHUF seeds preserve game weight multisets and
   > yield higher validation NDCG than unshuffled W2. Distribution/degree effects
   > and assignment effects therefore remain separate, unresolved mechanisms.

   Do not call W2_SHUF a proposed recommender, a formal permutation test, or proof
   that playtime is useless/harmful. Do not add the unrecovered approximately+0.012
   “actually played” result: its definition, settings, denominators and source
   evidence are unavailable. Post-hoc filtering on validation duration changes
   relevance and potentially the evaluation-user cohort.

7. **Primary versus sensitivity — captions and Results order.** Keep TableII
   labelled “Fixed alpha0.5, second-order validation comparison.” Keep TableIII
   labelled “Validation-selected alpha within {0.3,0.5,0.7}.” Identify rescaled
   second-order, original linear at alpha0.7 and W3_GLOBAL_1E9 as diagnostic
   controls outside the primary W0–W3 comparison. The lambda0/3.75/15/60 findings
   remain explicitly conditional on alpha0.5, power1 and the selected protocol.
   Existing paired inference remains exploratory after filter selection.

8. **Grammar — Abstract, PDF page1.** Replace the joined text “These matched alpha
   grid selects0.3 for every scheme” with “The matched three-value alpha grid
   selects0.3 for every scheme on validation.” In the actual source the phrase
   spans two lines. This edit must be applied by the student; it is not silently
   corrected in the preserved draft.

9. **IEEE template/layout — all five pages.** Required sections are present and
   the current draft is readable, but it is an IEEE-style review layout rather
   than verified official-template output. Apply the course-required template;
   confirm letter/A4 choice, margins and actual5–6-page counting rule. Add the
   verified student author/affiliation block. Remove draft headers/page numbering
   if the template requires it. Typeset inline max/log subscripts/inequalities
   properly instead of residual TeX/plain-text substitutes; prefer native/vector
   equations. Keep table headers legible and consider placing figures beside the
   related results rather than using a separate final figure page. Check reference
   formatting, clickable DOI links, equation/figure references and final PDF
   overflow after the new evidence is inserted. Do not invent missing author data
   or additional course formatting rules.

10. **AI-assistance disclosure — student review before submission.** README
    already discloses AI assistance in scaffold/code/documentation. The current
    report body has no dedicated disclosure paragraph. No course AI-use policy
    has been verified from the reviewed materials; do not claim instructor
    permission or prohibition. If appropriate to the actual instructions, a
    factual draft is: “AI tools were used for software development, analysis
    support and drafting. The author is responsible for verifying and revising
    the submitted work.” Adapt this to actual usage and course guidance. Do not
    imply unassisted/manual authorship or claim student review has already
    occurred before it does.

The student should revise, re-render and visually inspect the manuscript before
December11 submission. These suggestions do not certify final submission readiness.
