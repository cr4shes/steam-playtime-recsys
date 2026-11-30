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
