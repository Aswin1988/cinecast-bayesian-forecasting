# India box office data feasibility

**Decision as of 2026-12-06** — A no-cost metadata and search-interest route is plausible. A lawful, reliable India gross dataset for forecasting is **unestablished**. Sacnilk shows the required outcome shape on one historical title, but its public terms do not establish systematic acquisition or retained research use. Stop at source approval.

## Source findings

| Source | Coverage and granularity | Access, retention and cost |
|---|---|---|
| Sacnilk | Selected Hollywood releases. Opening-day gross examples span 2015–2024. Daily net and India gross, opening metrics, shows and occupancy vary by title. One day-60 gross example and one pre-release booking snapshot were verified. Historical versions and cohort completeness remain unknown. | Free public viewing. Requires written permission for the intended access, private storage, revisions and derived outputs. Redistribution and cost of approved access unresolved. [Terms](https://www.sacnilk.com/terms) · [Methodology](https://www.sacnilk.com/box-office-methodology) · [Corrections](https://www.sacnilk.com/corrections-policy) |
| Google Trends | India-filtered, normalized relative search interest. Explore data go back to 2004, with granularity driven by the selected window. Title-level samples and usable coverage were untested. The limited-access alpha offers daily data over a rolling 1,800 days. No advance-booking field. | Use the free official Explore CSV export with attribution under applicable Google terms. Confirm local retention and intended reuse before intake. Exclude raw redistribution and unofficial clients. [Export and attribution](https://support.google.com/trends/answer/4365538?hl=en) · [Data FAQ](https://support.google.com/trends/answer/4365533?hl=en) · [History](https://blog.google/products-and-platforms/products/search/best-trends-forever-15-years-google-trends/) · [Terms](https://policies.google.com/terms?hl=en) · [Alpha](https://developers.google.com/search/apis/trends) |
| TMDB | IDs, credits, genre and runtime, with country-specific release events where entered. Verify explicit IN theatrical entries and avoid regional search fallback. Historical completeness unknown. No daily India series or booking archive documented. | Keyed official API is free with attribution for non-commercial use. The full terms were inaccessible during this review, so storage and dataset redistribution remain unresolved. [FAQ](https://developer.themoviedb.org/docs/faq) · [API terms](https://www.themoviedb.org/api-terms-of-use) · [Release Dates](https://developer.themoviedb.org/reference/movie-release-dates) · [Region behavior](https://developer.themoviedb.org/docs/region-support) |
| Wikidata | CC0 structured metadata across historical films, with variable country-qualified release dates and occasional box-office statements. No coherent India daily gross or booking panel was verified. | Free documented API or Query Service. CC0 supports storage and reuse of structured records. Retain references and respect service limits. Project dataset redistribution is excluded. [License](https://www.wikidata.org/wiki/Wikidata:Licensing) · [Access](https://www.wikidata.org/wiki/Wikidata:Data_access) · [Box-office property](https://www.wikidata.org/wiki/Property:P2142) |
| Box Office Mojo | Partial India weekend charts in USD, visible across multiple years. No verified daily India panel or bookings history. | Public chart viewing is free. Site conditions constrain extraction, and licensed storage, redistribution and cost remain unresolved. [India chart](https://www.boxofficemojo.com/weekend/by-week/13/?area=IN&sort=year) · [Conditions](https://www.boxofficemojo.com/conditions/) · [Extraction terms](https://www.boxofficemojo.com/article/ed997786628/) |
| The Numbers | Release metadata and licensed daily, weekend, weekly and cumulative box office products. India depth, daily completeness and advance-booking coverage remain unknown. | Public lookup and separately licensed data services. Retained research use requires applicable terms. Dataset redistribution restricted and suitable licence cost unverified. [Data services](https://www.the-numbers.com/data-services) · [Terms](https://www.the-numbers.com/terms-of-service) |
| YouTube Data API | Trailer IDs, publication metadata and current public counts. No verified retrospective daily India public counts or booking history. | Keyed API with standard quota. Non-authorized statistics generally cannot be retained beyond 30 days. Outside the proposed intake route. [API overview](https://developers.google.com/youtube/data/getting-started) · [Developer policies](https://developers.google.com/youtube/terms/developer-policies) |

Open-data search established Wikidata as a metadata option. It did not identify an openly licensed historical India day-level gross and booking panel. Public annual market summaries can contextualize coverage but lack the required observations. [Ormax annual report](https://www.ormaxmedia.com/stories/the-ormax-box-office-2024-report.html)

## What the matrix verifies

- Opening-day India gross publication is visible for **10 of 14** candidates. A three-day opening-weekend gross is verified for **one**, Deadpool & Wolverine. Its all-language daily table has separate India net and gross columns and shows India gross at day 60. The source also published a pre-release booking snapshot. A complete audit of continuity, scope, accuracy and as-of revisions remains outstanding. [Opening-day article](https://www.sacnilk.com/news/Box_Office_Top_10_Opening_Day_For_Hollywood_Movies_In_India_Deadpool_and_Wolverine_6th) · [Opening weekend](https://www.sacnilk.com/news/Box_Office_Deadpool_and_Wolverine_Creates_History_With_438_Million_Worldwide_Opening_Weekend) · [Daily table](https://www.sacnilk.com/news/Deadpool__Wolverine_2024_Box_Office_Collection_Day_Wise_Worldwide) · [Booking snapshot](https://www.sacnilk.com/news/Marvel_Studios_Deadpool_and_Wolverine_PreSales_Off_To_Excellent_Response_In_India)
- Oppenheimer illustrates why a title-level India gross and a daily net series cannot establish daily gross. No title-level pre-release Trends sample was checked. [Oppenheimer film page](https://www.sacnilk.com/movie/Oppenheimer_2023) · [Trends FAQ](https://support.google.com/trends/answer/4365533?hl=en)

In the [CSV](historical_coverage_matrix.csv), `verified_published` means a source displays the named geographic metric, `verified_day_60_and_daily_rows` means the gross column and day-60 row were seen, and `verified_snapshot_only` means one historical booking report is visible without a fixed-cutoff series. `verified_basic_only` means basic film details are visible without verifying a full metadata schema. `potential_unverified` indicates a documented source capability with no title-level check. `unknown` means the specific coverage could not be established. These statuses describe publication evidence. They convey no reuse permission or guarantee of accuracy.

## Recommended route and acceptance gates

1. Seek a free written agreement for a bounded Sacnilk export, including India all-language INR gross, dates, release IDs, revision and observation timestamps, private retention and permission to publish derived evaluation summaries. Ask whether opening-day and weekend definitions, daily gross estimation and archived cutoff versions can be documented. A rights-cleared distributor or exhibitor export with sufficient national coverage is an alternative. Stop if neither route is approved.
2. Once approved, verify a small outcome pilot for opening day and opening weekend, then audit the 7-, 14-, 30- and 60-day horizons independently. Reconcile gross versus net, INR units, language and territory scope, previews, missing days, re-releases and revisions. Do not infer gross from net or fill missing days with zero. Use shorter verified horizons only with a documented scope decision.
3. Join CC0 Wikidata metadata with explicit India release evidence. Consider TMDB only after retention and attribution terms are confirmed. Use manual, attributed India Trends exports if approved. Freeze each pre-release query window at its forecast cutoff, record the term or topic, geography, timezone, sampling and retrieval date, and use a consistent anchor or within-series features. Retrospective exports do not establish what was available at the historical cutoff. Omit bookings unless consistent cutoff snapshots and rights can be verified.
4. Accept a minimum forecasting dataset only after confirming enough comparable, rights-cleared releases and valid temporal splits. One public daily gross example and ten published opening-day examples are insufficient to establish this. The no-cost route can support a metadata and demand feasibility pilot after approval, while the availability of lawful outcome labels remains the limiting factor.

| Gate | Decision |
|---|---|
| M1.1 feasibility review | GO · completed |
| M1.2 outcome pilot | NO-GO pending a free, approved source and agreed pilot scope |
| Acquisition | NO-GO pending source and access-method approval |
| Modelling | NO-GO pending an accepted dataset and auditable temporal backtests |

The [source registry](../configs/source_registry.yaml) records permission and coverage separately for each source. This review saved evidence links and coverage statuses only.

## Taiwan M1.2 acquisition pilot

**2026-12-06 decision.** GO on licensing for the five-film Taiwan pilot. **NO-GO on dataset acceptance.** The clean checkout started on `main` at M1.1 commit `704c64b`. The locked environment synced and both Ruff checks and all 17 pytest tests passed.

The Ministry of Culture lists dataset 94224 as free under Taiwan’s Open Government Data License 1.0. The license permits retention, adaptation and redistribution with explicit attribution. Credit the Ministry of Culture and Taiwan Film and Audiovisual Institute (TFAI), the dataset name and version or snapshot date, and the license. TFAI also independently authorizes royalty-free reuse of its published box-office data and excludes poster and image rights. [Dataset 94224](https://data.gov.tw/en/datasets/94224) · [License and attribution exhibit](https://data.gov.tw/en/license) · [TFAI terms](https://boxofficetw.tfai.org.tw/home/copyright)

Use the public per-film search and select the all-week CSV or JSON export. TFAI also provides a distinct weekend export and an archive of weekly announcements. The catalogue-linked `since2016` JSON exposes a single response-wide date range and film rows without individual week keys, so it cannot supply the weekly panel as returned. The English catalogue describes date inputs and a 90-day limit, but its current resource link resolves to that aggregate response. [Per-film export](https://boxofficetw.tfai.org.tw/search/0) · [Weekly announcement archive](https://www.tfai.org.tw/boxOffice/weekly) · [Aggregate JSON](https://boxofficetw.tfai.org.tw/OpenData/statistic/since2016)

**Actual intake: 0 weekly rows, 0 of 5 films.** The local Windows connection to the TFAI export host failed on TCP 443. The Chrome attempt could not complete after browser control was interrupted and the window became unavailable. No raw export was saved. Release dates, amounts, admissions, cumulative totals, observation periods, missing weeks and duplicate counts remain unverified. The configured raw destination `data/raw/taiwan_m12/` is covered by Git ignore. Live GitHub visibility could not be verified because the CLI request was blocked by local socket permissions.

For a retry, use five historical Hollywood releases, each keyed by its official per-film ID and matched to its local title and Taiwan release date. Bound the audit to eight Monday–Sunday periods starting with the release calendar week in Asia/Taipei. Preserve original exports with source URL, retrieval time, SHA-256, attribution and version. Store reported Taiwan ticket-sales amounts and admissions as published, verify the currency and document any unknown tax or gross basis. Check duplicate release/week keys, skipped periods, amounts and ticket counts, and reconcile successive cumulative changes to reported weekly values across contiguous periods. Mark gaps as unknown and preserve discrepancies.

TFAI says cinemas submit prior-week sales after the week closes and publication follows consolidation and correction. Its FAQ describes a seven-day eligibility rule, while the Chinese catalogue also describes inclusion of some under-seven-day films in its newer aggregate. Verify actual behavior for each export. A release calendar week can be partial and cannot establish opening day, opening weekend or the first seven days after release. Keep historical availability unknown without dated publication evidence for the exact version. Exclude retrospectively retrieved values from historical forecast features until availability is demonstrated. [TFAI FAQ](https://boxofficetw.tfai.org.tw/home/qanda) · [Chinese catalogue](https://data.gov.tw/dataset/94224)

The 50-film feasibility assessment is pending a passing pilot. Wider acquisition and modelling remain **NO-GO**.

### Five-film retry with 12 reporting periods

The target was 12 consecutive Monday–Sunday periods in Asia/Taipei for each original Taiwan theatrical release, starting with the release calendar week. The start dates below identify the candidate archive weeks used to probe access. They still require confirmation against the release dates in source data.

| Film | Candidate first week starts | Verified rows / target |
|---|---|---:|
| Spider-Man: No Way Home (2021) | 2021-12-13 | 0 / 12 |
| Top Gun: Maverick (2022) | 2022-05-23 | 0 / 12 |
| Avatar: The Way of Water (2022) | 2022-12-12 | 0 / 12 |
| Oppenheimer (2023) | 2023-07-17 | 0 / 12 |
| Deadpool & Wolverine (2024) | 2024-07-22 | 0 / 12 |

The Ministry documentation returned HTTP 500 on retry. TFAI returned HTTP 403 for the archive and per-film pages and for a direct historical download linked from each candidate opening-week archive entry. The since2016 aggregate was excluded. Response bodies, available HTTP headers, URLs, local capture times and SHA-256 hashes are in the Git-ignored directory `data/raw/taiwan_m12/`. [API documentation](https://opendata.culture.tw/openData/openApi/movie20200601) · [TFAI weekly archive](https://www.tfai.org.tw/boxOffice/weekly)

**Acceptance decision: NO-GO.** All 60 target observations are unverified. Archive labels identify the five probe periods, but response boundaries, film identity, cumulative ticket and amount reconciliation, and source-level missing weeks could not be established from the returned bodies. Unavailable weeks remain unknown.

## Final Taiwan archive audit

**Decision.** GO for a five-film Taiwan pilot using published weekly ticket sales and admissions. The pilot published-week sample passed. Keep the opening-week, wider acquisition, dataset acceptance and modelling gates closed.

| Archive | Actual download and range | Usable records |
|---|---|---:|
| Phate334 | Git inventory lists 98 government CSVs (2018-07-30 to 2020-06-07), 142 TFI XLSX and 141 PDF files (2017-10-02 to 2020-06-07), and derived JSON. Retrieved all 98 CSVs and 44 XLSX files without a same-name CSV, with each body matching its Git blob. The accepted date keys cover 140 consecutive Monday–Sunday periods from 2017-10-02 to 2020-06-07. | 13,066 weekly rows, including 9,164 from 97 CSV periods |
| emmaliaocode | Downloaded the cleaned CSV and count file. The CSV has 21,281 rows across 222 Monday start dates from 2018-07-30 to 2022-12-19. It contains cumulative ticket sales and admissions and release dates. Weekly sales and admissions are absent as reported fields, and period ends are absent. The raw start-date sequence has eight missing Mondays. | 21,217 complete parseable rows across 221 start dates |
| NCHC / SCIDM | The public catalogue API returned metadata with an empty resources array. Its notes describe the original provider's CSV start on 2018-07-30 and JSON start on 2020-03-01. | 0 downloadable records |

Sources and inventory evidence. [Phate334 archive](https://github.com/Phate334/box-office-tw) · [emmaliaocode archive](https://github.com/emmaliaocode/box-office-tw) · [NCHC catalogue API](https://scidm.nchc.org.tw/api/3/action/package_show?id=best_wish94224)

Phate334's source indexes map the files to Ministry of Culture and Taiwan Film Institute URLs. The Ministry catalogue names TFAI as producer and explicitly lists Open Government Data License 1.0. The license permits retention, adaptation and redistribution with attribution. TFAI separately authorizes reuse of published box-office data. NCHC repeats the government license in its metadata. Neither repository inventory contains a code license. The pilot uses the government's data permissions and original CSV copies. The derived CSV was used as corroborating evidence. Archive hashes confirm the GitHub bytes. Origin-server byte equality remains unverified. [Dataset 94224](https://data.gov.tw/en/datasets/94224) · [Government license](https://data.gov.tw/en/license) · [TFAI reuse terms](https://boxofficetw.tfai.org.tw/home/copyright) · [CSV source index](https://github.com/Phate334/box-office-tw/blob/master/docs/source/opendata/index.json) · [TFI source index](https://github.com/Phate334/box-office-tw/blob/master/docs/source/tfi/index.json)

Counts use normalized local title and Taiwan release date as a release key. Separate runs can count separately. Unparseable rows and ambiguous duplicate release-period keys were omitted. Counts represent observed coverage and may be conservative. The two archives overlap and should be counted separately.

| Data reviewed | Distinct release keys | ≥8 weeks | ≥9 | ≥10 | ≥11 | ≥12 |
|---|---:|---:|---:|---:|---:|---:|
| Phate334 CSV + older XLSX | 2,121 | 326 | 226 | 162 | 116 | 98 |
| Phate334 CSV only | 1,531 | 225 | 150 | 111 | 84 | 73 |
| emmaliaocode cumulative rows | 3,226 | 533 | 390 | 300 | 232 | 190 |

Among releases consistently marked US, 172 Phate334 releases had ≥8 weeks and 53 had ≥12. The corresponding emmaliaocode counts were 219 and 84. Across the archives, all 9,112 comparable cumulative pairs matched. The broader Phate334 panel reconciled both measures on 8,944 of 9,652 adjacent pairs. Two malformed archive filenames were excluded, and valid files covered their intended weeks. The cumulative-only archive contains six ambiguous release-period keys and nine Mondays without a usable row. These issues preclude automatic promotion to a modelling dataset.

### Accepted five-film sample

Selected the five highest first-published cumulative sales values among 11 US-tagged releases whose first observed period began within two weeks of the Taiwan release calendar week. Each required 12 uninterrupted Ministry CSV periods and full adjacent reconciliation. The sales ranking favors high-grossing films and limits representativeness. Identity uses the original Chinese title and Taiwan release date.

| Film | Taiwan release | Published reporting window (inclusive) | Rows |
|---|---|---|---:|
| Avengers: Endgame | 2019-04-24 | 2019-04-29 to 2019-07-21 | 12 |
| Alita: Battle Angel | 2019-02-05 | 2019-02-11 to 2019-05-05 | 12 |
| Ralph Breaks the Internet | 2018-11-29 | 2018-12-03 to 2019-02-24 | 12 |
| The Nun | 2018-09-06 | 2018-09-10 to 2018-12-02 | 12 |
| Midway | 2019-11-08 | 2019-11-11 to 2020-02-02 | 12 |

The 60 sample period keys are unique, all period boundaries are Monday–Sunday from the indexed report ranges, and 55/55 adjacent changes matched the reported sales and admissions. The 60 cumulative pairs also matched the cleaned mirror. The Ministry CSVs have no row-level period date. The period start was corroborated against the cleaned mirror. The amounts are reported Taiwan ticket sales. Tax treatment was not established. Each sample starts in the week after release, with an existing cumulative balance. No missing opening week was imputed. Historical feature availability and publication-version histories remain unverified.

Raw files, retrieval scripts, provenance and generated results stay under Git-ignored `data/raw/taiwan_m12_archives/`. The weekly manifest records mirror and original URLs, HTTP status and headers, retrieval time, Git blob and SHA-256. The sample CSV links every observation to those source bytes.
