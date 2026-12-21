# Ethics note (handout section 2.3)

## Source and access method
- **Source:** GitHub, through the official **GitHub REST API, `GET /search/repositories`**, authenticated with a personal access token.
  Data were collected on 2026-12-07 between 14:58 and 15:32 UTC. Details are in `docs/collection_summary.md`.
- **No scraping.** No HTML pages were downloaded, so a robots.txt check was not needed (robots.txt applies to crawlers of web pages, not to a documented API).
  We chose the API on purpose:
  - It is GitHub's sanctioned access route, with documented rate limits.
  - It returns structured fields, so no HTML parsing is needed.
  - It lets us request exactly the fields and date windows we need.
  - It honours the access controls: the search returns public repositories only (`is:public`), and no login wall, CAPTCHA or other protection was bypassed.

## Terms of service and API rules
- The project follows the **GitHub Terms of Service**, the **GitHub Acceptable Use Policies** and the **REST API documentation**, including the rate limits.
- **GitHub Acceptable Use Policies, Section 7 "Information Usage Restrictions":**
  - The section applies to information "scraped, collected through our API, or obtained otherwise". It defines scraping as automated extraction by bots or webcrawlers and states that
    "Scraping does not refer to the collection of information through our API". Our API-based collection is therefore **not scraping**. API use is governed by the
    Terms of Service (Section H, API Terms).
  - Researchers may use **public, non-personal information** for research purposes, provided that any resulting publications are **open access**.
    Our data are public repository metadata. The code, reports and results of this project are openly available in a public GitHub repository.
  - Information may **not** be used for spamming, including unsolicited e-mails to users, or for selling personal information (for example to recruiters or job boards). This project contacts nobody and sells nothing.
  - Use of the information must comply with the GitHub Privacy Statement.
- **GitHub Acceptable Use Policies, Section 8 "Privacy":**
  - "Misuse of personal information is prohibited." Anyone collecting data from the Service must comply with the **GitHub Privacy Statement**, especially for personal information.
  - Personal information may be used only for the purpose the user authorised. It must be reasonably secured, and complaints and removal requests must be answered promptly.
  - In this project, personal data are minimised: only `full_name`, which contains the owner login, is kept, in local git-ignored files, for traceability, and it is never analysed or published (see below).
    If a repository owner asked for removal, we would delete their rows and raw files.
- Source: GitHub Acceptable Use Policies, https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies (accessed 2026-12-21; the page shows no version date).
  The Privacy Statement is at https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement.
- This is a non-commercial course project. It uses repository-level metadata only and does not use any of the data to contact anyone.
- **Pacing:** requests were strictly sequential, with a 2.5 s pause after every page. The observed interval was a median of 8 s (about 7–8 requests per minute, against a limit of 30).
  The remaining quota never fell below 21/30.
  - The script respects `Retry-After` and `X-RateLimit-Reset`.
  - It **stops** on a 403 without a rate-limit signal or on any other client error.
  - It caches every response, so nothing is downloaded twice.
  - It uses bounded, one-day date windows with pagination.
  - It sends a descriptive `User-Agent` that names the course project.
  - The whole collection needed 271 requests, with no errors and no retries.
- **Licenses:** we collected metadata (counts, dates, language, license id, description, topics), not source code. The licenses of individual repositories cover their content.
  We do not copy or redistribute that content.

## Personal data: what was avoided or removed
- **Not used:** e-mail addresses, owner names, locations, followers and any other user-profile data. These were never requested, because the Search API item has no e-mail
  or location field. None of the owner profile URLs were followed.
- **Dropped when flattening the raw responses:**
  - the `owner` object (`login`, `id`, `avatar_url`, profile URLs)
  - `name`, `homepage`, `node_id`
  - all `*_url` fields
  Only `owner.type` (User or Organization) is kept.
- **`full_name` (`owner/repo`) contains the owner login.** It is kept only in the local, git-ignored tables (`data/interim/`, `data/processed/`) for traceability.
  It is never used as a feature or shown in outputs:
  - Notebook outputs and report tables identify repos by numeric `repo_id` only, and owner logins in notebook outputs are masked.
  - In the text-mining examples, URLs and `@mentions` inside descriptions are masked.
  - The committed sample `data/sample/repos_clean_sample.csv` (200 rows) has no `full_name` column.
- **Raw responses** in `data/raw/` still contain the full API items, including owner logins. They stay on the local machine, are git-ignored, are never modified,
  and are not shared.

## Secrets
- The token is read from the environment variable `GITHUB_TOKEN`. It can be set from a local `.env` file, as described in the README.
- `.env` and `*.env` are listed in `.gitignore`. The token never appears in code, notebooks, reports, logs or the Git history: the collection log stores request URLs and the remaining rate-limit quota,
  not the `Authorization` header.

## Remaining ethical considerations and limitations
- **Owners are people.** The repositories are public, but most of them (18,618 of 24,938, 75 %) belong to individual `User` accounts. Free-text descriptions can contain
  names or personal details. We analyse repositories in aggregate, publish no per-repo rankings with names, and make **no attempt at re-identification** (we do not link the data with other sources).
  A `repo_id` can still be looked up on GitHub. This is unavoidable for public data, and is the reason why no names are shown next to results.
- **Redistribution:** the full dataset is not published in this repository. We share only the scripts needed to re-collect it and a 200-row sample without names.
  Anyone who re-collects the data is bound by the same GitHub terms. Shared derivatives should stay at the aggregate level.
- **Sampling scope and bias:**
  - **Day clustering:** the sample is 40 random creation days, not a simple random sample of repositories. Rows from the same day are correlated, which is why splits and CV are grouped by day.
    Results cover public, non-fork repos with ≥ 10 stars created in 2019–2024, and nothing beyond that.
  - **Repo selection:** the search index decides which repos match. Repos that were deleted or made private before 2026-12-07 are missing, which is survivorship bias.
    Star counts are a single snapshot, so younger repos have had less time to collect stars.
  - **Ranking:** whole days were fetched precisely to avoid relevance-ranking bias *within* a day. The 1,000-result cap was never reached.
- **Interpretation:** all findings are correlational. They must not be used to judge or rank individual developers.
