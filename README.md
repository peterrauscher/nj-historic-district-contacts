# NJ Historic Districts Contact Info

Builds a dataset linking New Jersey's historic districts to their municipalities and local government contact information (mayors, county clerks, municipal websites, and email addresses).

## Data Sources

- `data/historic_districts.geojson` — Historic district boundaries from NJ Open Data
- `data/nj_municipal_boundaries.zip` — Municipal boundary shapefiles
- `data/contacts/` — Scraped mayor/contact HTML pages from nj.gov

## Pipeline

Run the scripts in order. Each step produces intermediate CSVs in `out/`.

### 1. `get_contacts.py`

Spatial join of historic districts to municipalities, then parses the scraped contact HTML to extract mayor names, addresses, and phone numbers. Also performs the final merge (step 6 below) — reads the filtered email CSV and produces the combined output.

```
python get_contacts.py
```

**Input:** `data/historic_districts.geojson`, `data/nj_municipal_boundaries.zip`, `data/contacts/*.html`, `out/municipality_info_with_filtered_emails.csv`
**Output:** `out/municipality_info.csv`, `out/final/historic_districts_with_municipalities_and_contact_info.csv`

### 2. `add_municipal_websites.py`

Scrapes the NJ local government directory for municipal website URLs and adds them to the municipality dataset.

```
python add_municipal_websites.py
```

**Input:** `out/municipality_info.csv`
**Output:** `out/municipality_info_with_websites.csv`

### 3. `parse_email_log.py`

Extracts municipality-email pairs from a previous scraping log and adds them to the dataset.

```
python parse_email_log.py
```

**Input:** `out/municipality_info_with_websites.csv`, `out/mayor_email_scraping.log`
**Output:** `out/municipality_info_with_emails.csv`

### 4. `find_mayor_emails.py`

Scrapes municipal websites for mayor email addresses. Runs in parallel with 5 workers, saving progress periodically.

```
python find_mayor_emails.py
```

**Input:** `out/municipality_info_with_emails.csv`
**Output:** `out/municipality_info_with_emails.csv` (updated in place)

### 5. `analyze_emails.py`

Scores each found email using fuzzy name matching to filter out generic/system addresses. Keeps only emails with a confidence score >= 70.

```
python analyze_emails.py
```

**Input:** `out/municipality_info_with_emails.csv`
**Output:** `out/municipality_info_with_filtered_emails.csv`

### 6. Re-run `get_contacts.py`

The second half of `get_contacts.py` reads the filtered emails and merges everything into the final output.

**Output:** `out/final/historic_districts_with_municipalities_and_contact_info.csv`

## Requirements

```
pip install geopandas pandas requests beautifulsoup4 fuzzywuzzy python-Levenshtein
```
