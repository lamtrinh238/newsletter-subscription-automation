# 🚀 Quick Reference - TrustedShops Scraper

## One-Line Commands

### Scrape and Process TrustedShops Domains

```bash
python main.py --scrape-trustedshops
```

### Scrape with Custom Limit

```bash
python main.py --scrape-trustedshops --max-domains 100
```

### Scrape in Headless Mode (No Browser Window)

```bash
python main.py --scrape-trustedshops --headless
```

### Full Example with All Options

```bash
python main.py --scrape-trustedshops --max-domains 50 --headless --delay 10 --confirm-wait 180 --output results.json
```

## Test Commands

### Test the Scraper Only

```bash
python test_trustedshops_scraper.py
```

### Test with Standalone Module

```bash
python trusted_shops_scraper.py
```

## Common Use Cases

### Use Case 1: Quick Test (5 domains)

```bash
python main.py --scrape-trustedshops --max-domains 5
```

### Use Case 2: Production Run (50 domains, headless)

```bash
python main.py --scrape-trustedshops --max-domains 50 --headless --output trustedshops_$(date +%Y%m%d).json
```

### Use Case 3: Large Scale (100 domains, slower pace)

```bash
python main.py --scrape-trustedshops --max-domains 100 --delay 15 --confirm-wait 300
```

### Use Case 4: Manual Sites (No Scraping)

```bash
python main.py --sites https://shop1.com/ https://shop2.de/
```

## Command-Line Arguments

| Argument                | Type   | Default | Description                           |
| ----------------------- | ------ | ------- | ------------------------------------- |
| `--scrape-trustedshops` | flag   | -       | Enable TrustedShops scraping          |
| `--max-domains`         | int    | 50      | Max domains to scrape                 |
| `--sites`               | list   | -       | Manual site list (overrides scraping) |
| `--email`               | string | .env    | Gmail address                         |
| `--password`            | string | .env    | Gmail app password                    |
| `--headless`            | flag   | False   | Run browser without GUI               |
| `--delay`               | int    | 5       | Seconds between sites                 |
| `--confirm-wait`        | int    | 120     | Seconds to wait for email             |
| `--output`              | string | -       | JSON output file                      |

## Python API

### Quick Import

```python
from trusted_shops_scraper import get_trusted_shops_domains
import asyncio

domains = asyncio.run(get_trusted_shops_domains(max_domains=50))
print(domains)
```

### Advanced Usage

```python
from trusted_shops_scraper import TrustedShopsScraper
import asyncio

async def scrape():
    scraper = TrustedShopsScraper(headless=True)
    domains = await scraper.scrape_all(
        max_domains=100,
        use_browser=True,
        use_requests=True
    )
    return domains

domains = asyncio.run(scrape())
```

## Troubleshooting

### Error: "BROWSER_USE_API_KEY not set"

**Solution:** Add API key to `.env` file

```bash
BROWSER_USE_API_KEY=your-api-key-here
```

### Error: "No domains found"

**Solution 1:** Check internet connection
**Solution 2:** Try without `--headless` to see what's happening
**Solution 3:** Reduce `--max-domains` to 5 for testing

### Error: "Authentication failed"

**Solution:** Check Gmail credentials in `.env`:

```bash
GMAIL_EMAIL=your@gmail.com
GMAIL_APP_PASSWORD=your16charpassword
```

## Output Format

### Console Output

```
🕷️  TRUSTED SHOPS DOMAIN SCRAPER
======================================================================

🔍 Scraping domains from https://www.trustedshops.de...
✓ Found 45 domains via browser automation

======================================================================
✅ SCRAPING COMPLETE
   Total unique domains found: 45
======================================================================

✅ Will process 45 domains from Trusted Shops
```

### JSON Output (with --output flag)

```json
[
  {
    "url": "https://shop1.com/",
    "subscription_success": true,
    "subscription_status": "SUCCESS",
    "needs_email_confirmation": "YES",
    "confirmation_result": {
      "confirmation_success": true
    },
    "duration_seconds": 45.2,
    "timestamp": "2025-12-03T10:30:00"
  }
]
```

## Performance Tips

1. **Use `--headless`** - Faster, uses less resources
2. **Limit domains** - Start with 10-20 for testing
3. **Increase `--delay`** - Avoid rate limiting (try 10-15s)
4. **Use `--output`** - Save results for later analysis

## Workflow

```
1. Scrape domains → 2. Subscribe → 3. Confirm email → 4. Save results
   (30-90s)           (30-60s each)   (2-5 min each)     (instant)
```

**Total Time Estimate:**

- 10 domains: ~30-60 minutes
- 50 domains: ~2-5 hours
- 100 domains: ~4-10 hours

## Need Help?

- 📖 Full Guide: See `TRUSTEDSHOPS_SCRAPER_GUIDE.md`
- 📋 Implementation: See `IMPLEMENTATION_SUMMARY.md`
- 🐛 Issues: Check console output for detailed errors
- 💡 Examples: See `test_trustedshops_scraper.py`
