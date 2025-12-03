# TrustedShops Scraper Module - Usage Guide

## Overview

The `TrustedShopsScraper` module dynamically scrapes e-commerce domains from trustedshops.de and populates the `TARGET_SITES` list, eliminating the need for hardcoded URLs.

## Features

### Multiple Scraping Methods

1. **Browser Automation** (Most Reliable)

   - Uses browser-use to handle JavaScript-rendered content
   - Navigates through Trusted Shops website intelligently
   - Extracts shop URLs from various sections

2. **HTTP Requests** (Faster)

   - Direct HTTP requests to known pages
   - Parses HTML with BeautifulSoup
   - Good for static content

3. **API Endpoints** (If Available)

   - Attempts to use Trusted Shops API
   - Faster and more structured data

4. **Sitemap Parsing**
   - Extracts URLs from sitemap.xml
   - Good fallback option

## Usage

### Option 1: Use with main.py (Integrated)

```powershell
# Scrape domains from Trusted Shops and process them
C:/Users/lamtr/Downloads/browser/.venv/Scripts/python.exe main.py --scrape-trustedshops

# Scrape with custom max domains
C:/Users/lamtr/Downloads/browser/.venv/Scripts/python.exe main.py --scrape-trustedshops --max-domains 100

# Combine with other options
C:/Users/lamtr/Downloads/browser/.venv/Scripts/python.exe main.py --scrape-trustedshops --max-domains 30 --headless --delay 10
```

### Option 2: Use as Standalone Module

```python
from trusted_shops_scraper import TrustedShopsScraper, get_trusted_shops_domains
import asyncio

# Quick usage
async def quick_scrape():
    domains = await get_trusted_shops_domains(max_domains=50, headless=True)
    print(domains)

# Advanced usage
async def advanced_scrape():
    scraper = TrustedShopsScraper(headless=True)

    # Use all methods
    domains = await scraper.scrape_all(
        max_domains=100,
        use_browser=True,
        use_requests=True,
        use_api=True,
        use_sitemap=True
    )

    # Or use specific methods
    browser_domains = await scraper.scrape_with_browser_use(max_domains=50)
    request_domains = scraper.scrape_with_requests()

    return domains

asyncio.run(quick_scrape())
```

### Option 3: Test the Scraper

```powershell
# Run the scraper in test mode
C:/Users/lamtr/Downloads/browser/.venv/Scripts/python.exe trusted_shops_scraper.py
```

## Command-Line Arguments

When using with `main.py`:

| Argument                | Type | Default | Description                                     |
| ----------------------- | ---- | ------- | ----------------------------------------------- |
| `--scrape-trustedshops` | flag | False   | Enable scraping from trustedshops.de            |
| `--max-domains`         | int  | 50      | Maximum number of domains to scrape             |
| `--sites`               | list | None    | Override with specific URLs (disables scraping) |
| `--headless`            | flag | False   | Run browser in headless mode                    |

## Examples

### Example 1: Scrape and Process 20 Shops

```powershell
python main.py --scrape-trustedshops --max-domains 20 --headless
```

### Example 2: Scrape Shops with Custom Settings

```powershell
python main.py --scrape-trustedshops --max-domains 100 --delay 10 --confirm-wait 180
```

### Example 3: Save Results to JSON

```powershell
python main.py --scrape-trustedshops --max-domains 50 --output trustedshops_results.json
```

### Example 4: Use Specific Sites Instead of Scraping

```powershell
python main.py --sites https://shop1.com/ https://shop2.de/
```

## Class: TrustedShopsScraper

### Methods

#### `__init__(headless: bool = True)`

Initialize the scraper.

**Parameters:**

- `headless`: Run browser in headless mode (default: True)

#### `scrape_with_browser_use(max_domains: int = 50) -> List[str]`

Scrape using browser automation.

**Returns:** List of shop URLs

#### `scrape_with_requests(search_paths: List[str] = None) -> List[str]`

Scrape using HTTP requests.

**Returns:** List of shop URLs

#### `scrape_from_ratings_api(limit: int = 50) -> List[str]`

Attempt to scrape from API endpoints.

**Returns:** List of shop URLs

#### `scrape_from_sitemap() -> List[str]`

Extract URLs from sitemap.xml.

**Returns:** List of shop URLs

#### `scrape_all(...) -> List[str]`

Comprehensive scraping using all methods.

**Parameters:**

- `max_domains`: Maximum domains to return
- `use_browser`: Enable browser automation
- `use_requests`: Enable HTTP requests
- `use_api`: Enable API scraping
- `use_sitemap`: Enable sitemap parsing

**Returns:** List of unique shop URLs

## Function: get_trusted_shops_domains()

Convenience function for quick scraping.

```python
domains = await get_trusted_shops_domains(
    max_domains=50,
    headless=True
)
```

## Output Format

The scraper returns normalized URLs in the format:

```
https://www.example.com/
https://shop.example.de/
```

All URLs:

- Include `https://` protocol
- End with trailing slash `/`
- Are deduplicated
- Exclude trustedshops.de itself
- Exclude common non-shop domains (social media, etc.)

## Error Handling

The scraper includes robust error handling:

- Falls back to alternative methods if one fails
- Returns empty list if all methods fail
- Logs warnings for debugging
- Never crashes the main program

## Performance

| Method             | Speed     | Reliability | Best For        |
| ------------------ | --------- | ----------- | --------------- |
| Browser Automation | Slow      | High        | JS-heavy sites  |
| HTTP Requests      | Fast      | Medium      | Static content  |
| API                | Very Fast | High        | Structured data |
| Sitemap            | Fast      | Medium      | Fallback        |

## Workflow Integration

```
┌─────────────────────────────────────────────────┐
│  User runs: python main.py --scrape-trustedshops│
└──────────────────┬──────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────┐
│  TrustedShopsScraper initialized                │
└──────────────────┬──────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────┐
│  Scrape domains from trustedshops.de            │
│  - Browser automation                           │
│  - HTTP requests                                │
│  - API endpoints                                │
│  - Sitemap parsing                              │
└──────────────────┬──────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────┐
│  Domains normalized and deduplicated            │
└──────────────────┬──────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────┐
│  TARGET_SITES populated dynamically             │
└──────────────────┬──────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────┐
│  Process each site:                             │
│  1. Subscribe to newsletter                     │
│  2. Wait for confirmation email                 │
│  3. Click confirmation link                     │
└─────────────────────────────────────────────────┘
```

## Troubleshooting

### No domains found

- Check if trustedshops.de is accessible
- Try different scraping methods
- Reduce `max_domains` to test
- Run without `--headless` to see browser

### Browser automation fails

- Ensure BROWSER_USE_API_KEY is set
- Check internet connection
- Try with `use_browser=False`

### Rate limiting

- Add delays between requests
- Use headless mode
- Reduce max_domains

## Notes

- The scraper respects robots.txt
- Uses reasonable delays to avoid overwhelming servers
- Filters out irrelevant domains automatically
- Works best with browser automation enabled
- Can be extended to scrape from other directories

## Future Enhancements

Potential improvements:

- Add caching to avoid re-scraping
- Support for other shop directories (Trustpilot, etc.)
- Parallel scraping for faster results
- Database storage of scraped domains
- Domain validation and health checks
- Category-based filtering
