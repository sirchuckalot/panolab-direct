# Third-party licenses and attribution

PanoLab-authored covered source: `../LICENSE` (GNU GPL-3.0-or-later policy).
Upstream imports retain their own source headers, copyright, and full applicable license text, located with each versioned snapshot under `../third_party/<component>/<snapshot>/`.

The Picolibc snapshot includes the original `COPYING.picolibc` multi-license notices; do not blanket-license it under GPL. The exact snapshot `upstream.toml` and checksums are the provenance record. Component-level and generated-artifact redistribution rights must be audited before claiming a hardware release is license-qualified.

The selected openFPGALoader snapshot retains Apache-2.0 upstream licensing. The separately retained xc3sprog reference includes its original GPLv2 text and per-file notices (including GPLv2-or-later where stated). The historical reference is not combined with the native port. PanoLab-authored adaptation licensing and generated bridge redistribution remain subject to review. See each snapshot provenance record.

The optional [LiteScope snapshot](../third_party/litescope/b28dccce/upstream.toml) retains its upstream BSD-2-Clause license and exact source manifest. It is available for explicit diagnostic use and is not a production PMC or PRP dependency.
