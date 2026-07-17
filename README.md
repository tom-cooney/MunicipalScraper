# CivicInfo BC Municipal Contact Extractor

This project scrapes CivicInfo BC to identify the most likely CAO-equivalent administrative contact for British Columbia municipalities and exports the results to CSV.

## Files

- [SCRAPING_STRATEGY.md](SCRAPING_STRATEGY.md) - site-analysis and scraping strategy report
- [scraper.py](scraper.py) - main asynchronous Playwright scraper entry point
- [config.py](config.py) - configuration, paths, and regex patterns
- [providers/base_provider.py](providers/base_provider.py) - provider interface
- [providers/civicinfo_bc.py](providers/civicinfo_bc.py) - CivicInfo BC provider implementation
- [output/municipal_contacts_bc.csv](output/municipal_contacts_bc.csv) - exported municipal contacts
- [quality_report.csv](quality_report.csv) - quality issues and validation output
- [logs/scraper.log](logs/scraper.log) - scraper execution log

## Usage

```powershell
python scraper.py
```

## Requirements

The scraper depends on Playwright and pandas:

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
```

## Outputs

- [output/municipal_contacts_bc.csv](output/municipal_contacts_bc.csv)
- [quality_report.csv](quality_report.csv)
- [municipalities.json](municipalities.json)

