# CivicInfo BC Municipal Contact Extractor — Scraping Strategy

## Phase 1 findings

### Site structure

- Municipality listing pages are available at /municipalities.
- The public municipality directory displays 25 municipalities per page and paginates using /municipalities?pn=2, /municipalities?pn=3, and so on.
- Municipality detail pages appear to use the same /municipalities route with an id query parameter, for example /municipalities?id=0.
- The detail pages expose a Staff section with a staff table and a separate contact summary table near the top of the page.
- Search functionality exists in the page header, but the main municipality inventory is already accessible without authentication.
- There is no evidence of a separate staff-directory or contact-directory workflow required for this scrape; the municipality detail page itself exposes the relevant staff rows.

### Navigation strategy

- Municipalities are discovered by enumerating the public municipality listing pages.
- Each municipality entry is a link to a municipality-specific detail page using the id query parameter.
- JavaScript rendering is not required; the content is already present in the server-rendered HTML and is available in static page markup.
- Authentication is not required.
- Rate limiting was not observed during the analysis. The site responded normally to repeated page loads when using a reasonable delay and retries.

### Extraction strategy

- The primary source of contact information is the Staff table on each municipality profile page.
- Contact names appear in the first column of each Staff table row.
- Titles appear in the second column.
- Email addresses are not consistently embedded in the Staff rows; the municipality profile page typically exposes a generic municipal email in the contact summary table above the Staff section.
- Phone numbers appear in the summary table as a phone row and can be captured as an optional field if needed.

### Selector report

#### Municipality name

Priority 1:
- li a[href*="municipalities?id="]

Priority 2:
- h2

Priority 3:
- .municipality-name

#### Contact name

Priority 1:
- li:has-text("Staff") table tr td:first-child

Priority 2:
- table tr td:first-child

Priority 3:
- td:first-child

#### Contact title

Priority 1:
- li:has-text("Staff") table tr td:nth-child(2)

Priority 2:
- table tr td:nth-child(2)

Priority 3:
- td:nth-child(2)

#### Email

Priority 1:
- a[href^="mailto:"]

Priority 2:
- body text matching a valid email regex

Priority 3:
- the first email discovered in the municipality summary table

#### Staff directory blocks

Priority 1:
- li:has-text("Staff") table

Priority 2:
- table

Priority 3:
- .staff-listing

### Data quality risks

- Some municipalities may not expose a Staff table at all.
- Some municipalities may expose multiple administrative contacts with overlapping titles.
- Generic municipal emails can be more reliable than personal emails, but they are less specific than named contacts.
- The site may use variations in titles or abbreviations that require flexible matching logic.

### Anti-fragility recommendations

- Prefer semantic selectors such as the Staff section heading and the main summary table over brittle absolute CSS paths.
- Use text-driven matching for titles, names, and emails rather than assuming a strict row layout.
- Normalize title variants and use priority-based matching rules rather than hard-coding exact titles only.
- Treat email extraction as a best-effort step and allow empty values when the page does not expose a usable address.
- Log every failed page load and continue processing the remainder of the inventory.

## Recommended scraping architecture

1. Enumerate municipality inventory pages from /municipalities and /municipalities?pn=N.
2. Follow each municipality detail page using the id-based URL.
3. Extract the Staff rows and the summary contact table.
4. Apply CAO-equivalent matching logic using the required title priority rules.
5. Associate the closest available email address by preferring a mailto link and then falling back to a generic municipal email from the page.
6. Write normalized records to CSV and maintain a quality report for missing contacts, missing emails, multiple candidate matches, and low-confidence matches.
