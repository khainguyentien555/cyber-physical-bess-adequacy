# Publication metadata

Source of every field: the manuscript as submitted on 30 November 2026 (December 2026 revision, title
page and first-page footnote). Fields that do not exist yet are marked **not yet assigned** and are
deliberately absent from `CITATION.cff` and `citation.bib`.

| Field | Value | Verified from |
|---|---|---|
| Title | Cyber-Physical Resilience Planning of EV Fast Charging Feeders with Distributed BESS Adequacy under Control Latency and Readiness Requirements | manuscript title page |
| Authors (in order) | Tien-Khai Nguyen; Trong-Nghia Le (Member, IEEE); Behnaz Papari (Senior Member, IEEE); Thi-Minh-Chau Le; Hoang-Minh-Vu Nguyen; Viet-Anh Truong | manuscript title page |
| Corresponding author | Trong-Nghia Le | manuscript footnote |
| Affiliations | T.-K. Nguyen, T.-N. Le, V.-A. Truong: Dept. of Electrical and Electronics Engineering, Ho Chi Minh City University of Technology and Engineering (HCMUTE), Vietnam · B. Papari: Dept. of Automotive Engineering and Electrical and Computer Engineering, Clemson University, USA · T.-M.-C. Le: School of Electrical and Electronic Engineering, Hanoi University of Science and Technology (HUST), Vietnam · H.-M.-V. Nguyen: Dept. of Urban Infrastructure Engineering, University of Architecture Ho Chi Minh City (UAH), Vietnam | manuscript footnote |
| Funding acknowledgement | HCMUTE, HUST and UAH, Vietnam | manuscript footnote |
| Venue | IEEE Transactions on Smart Grid | manuscript footnote and template |
| Status | submitted 30 November 2026; under peer review | manuscript footnote |
| Peer-review model | single-anonymous (IEEE PES Transactions); author names and affiliations appear on the submitted manuscript | IEEE PES Transactions author guidance; manuscript title page |
| Index terms | battery energy storage adequacy; corrective control latency; cyber physical resilience; EV fast charging; post event readiness; robust distribution planning | manuscript |
| Manuscript ID | not recorded in the project folder | — |
| Year, volume, issue, pages / article number | not yet assigned | — |
| Article DOI | not yet assigned | — |
| ORCID iDs | not available in the project folder — please add | — |
| Package DOI (Zenodo) | not yet assigned | — |
| Package version | 1.0.0 | `VERSION` |
| Repository URL (planned) | https://github.com/khainguyentien555/cyber-physical-bess-adequacy | to be confirmed after the repository is created |

## Package authorship

`CITATION.cff` lists **Tien-Khai Nguyen** as the creator of the software package (computational lead and
maintainer) and the six manuscript authors, in manuscript order, in `preferred-citation`. CFF 1.2.0
allows the two lists to differ. **Author confirmation required:** whether co-authors who contributed code
or data should be added as package authors, and ORCID iDs for all.

## Public release during review

Under single-anonymous review a public, identifiable repository does not compromise the review, and
IEEE's article-sharing policy permits posting the submitted version of an article as a preprint. The
repository can therefore be made public before the editorial decision once **all six co-authors have
approved** the release. The manuscript does not currently contain a code- or data-availability
statement; if the repository is made public, the authors may wish to add one at the revision stage.
Until the article is accepted:

* do not create the `v1.0.0` GitHub Release, tag or Zenodo record (bibliographic metadata are
  incomplete and the revision may change numbers);
* if the revision changes any reported number, update `data/published/manuscript_anchors.csv`, re-run
  the full validation and record the change in `CHANGELOG.md`.

## To update on acceptance (before tagging the public release)

1. `CITATION.cff`: change `preferred-citation.status`, add `year`, `volume`, `issue`,
   `start`/`end` or `article-number`, `doi`.
2. `citation.bib`: replace the `@misc` entry by the final `@article` entry (verify against the IEEE
   Xplore/Crossref record).
3. `README.md` (citation block), this file and `docs/GITHUB_RELEASE_NOTES.md`.
4. If any number changed during revision: update the anchors, re-run the full validation, record the
   change in `CHANGELOG.md`.
