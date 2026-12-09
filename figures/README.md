# Figures

`manuscript_submitted/` contains the five figures exactly as submitted (SVG, November 2026). They were
composed manually in PowerPoint from panels produced by the canonical figure scripts; the composition
file is not redistributed. Files were renamed to their manuscript figure numbers; their bytes are
unchanged.

| Manuscript figure | Submitted file | Code-generated source panels | Script |
|---|---|---|---|
| Fig. 1 — adequacy chain and timeline of the boundary study | `fig1_adequacy_chain_and_timeline.svg` | `workflow/submission_v2/figures/fig1_framework.{pdf,png,svg}` | `workflow/submission_v2/figures/src/fig1_framework.py` |
| Fig. 2 — installed power and energy vs latency; designs replayed under the true latency | `fig2_latency_adequacy.svg` | `fig3_latency.*` | `fig3_latency.py` |
| Fig. 3 — IEEE 33 boundary portfolio and branch loading (event, recovery) | `fig3_boundary_spatial_loading.svg` | `fig2_spatial.*` | `fig2_spatial.py` |
| Fig. 4 — certificate margin vs recovery window; rating law; energy over T<sub>rec</sub> × readiness | `fig4_certificate_rating_readiness.svg` | `fig4_recovery.*` | `fig4_recovery.py` |
| Fig. 5 — global ablation; attainable ranges on the optimal face | `fig5_recovery_mechanism.svg` | `fig5_mechanism.*` | `fig5_mechanism.py` |

The scripts read only the frozen artifacts (`results/current/`, through `figstyle.py`); no value is
typed. Re-run them with `python python/regenerate_figures.py` (outputs in
`results/reproduced/figures/`). The numbering of the scripts predates the final figure order (D4 in
`docs/DISCREPANCY_REGISTER.md`).

License: all rights reserved until the article is published (see `LICENSE_NOTICE.md`).
