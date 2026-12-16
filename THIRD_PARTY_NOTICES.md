# Third-party references

Turbo-CF equations and polynomial filters follow Park, Shin and Shin, SIGIR 2024,
DOI 10.1145/3626772.3657916, and the authors' reference implementation:
https://github.com/jindeok/Turbo-CF/tree/233f7f4d62c31f16879d5ef74e41edbc2f736503

Source hashes are recorded in `docs/turbocf_reference.json`. The CPU implementation
here is independently written using NumPy/SciPy and tested against a scalar
calculation. Retained upstream license notice follows.

## Turbo-CF - MIT License

Copyright (c) 2025 Jin-Duk

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## IEEEtran conference template — LPPL 1.3

`report/IEEEtran.cls` (1.8b) and `report/IEEEtran.bst` (1.14) are unmodified
upstream template files. Their copyright and LaTeX Project Public License 1.3
notices remain in the files. Source archive, retrieval provenance and byte hashes
are recorded in `report/template_provenance.json`; the package is distributed by
[CTAN](https://ctan.org/pkg/ieeetran). This is a general IEEE conference template,
not verification of a course-specific template or IEEE endorsement of the paper.

## Scientific references and separately installed dependencies

CPGRec supplies the external Steam data source; SCGRec motivates within-game
percentiles; Hu, Koren and Volinsky define the implicit-feedback ALS objective.
The manuscript's `report/references.bib` retains the bibliographic references.
Citation is not a grant to redistribute another project's code or data.

NumPy, SciPy, pandas and Matplotlib, plus the development dependencies pinned in
`requirements-lock.txt`, are installed separately. They retain their own license
and bundled-component notices; this source repository does not vendor their
distributions. Consult those notices when redistributing an installed environment.

## Scope of these notices

No license for this project's original code or for the external Steam dataset
is granted by this document. The author must separately decide the project license;
dataset redistribution rights remain to be verified. AI-assistance provenance is
retained in the README, manuscript acknowledgment and historical records.
