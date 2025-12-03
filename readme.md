# Newsletter Subscription Automation

## Features

✨ **NEW: Dynamic Domain Scraping from TrustedShops**

- Automatically scrape e-commerce domains from trustedshops.de
- No more hardcoded site lists
- Multiple scraping methods (browser automation, HTTP requests, API, sitemap)
- Customizable domain limits

## Installation

uv venv --python 3.12
source .venv/bin/activate
uv pip install browser-use
uvx browser-use install

## Quick Start

### Option 1: Scrape from TrustedShops (Recommended)

```bash
python main.py --scrape-trustedshops --max-domains 50
```

### Option 2: Use Specific Sites

```bash
python main.py --sites https://site1.com/ https://site2.com/
```

### Option 3: Use Default Sites

```bash
python main.py
```

## Flow

Step 1: Subscription

- Create browser instance with anti-detection settings
- Navigate to target URL
- Execute subscription task:
  - Wait for page load (5s)
  - Check for auto-popup forms
  - Scroll to find footer/sidebar forms
  - Look for newsletter links
  - Fill email field + other required fields (name, company, phone)
  - Click submit button
  - Wait for response (5s)
  - Detect success/error messages
  - Check if email confirmation is needed
- Return subscription result

Step 2: Email Confirmation (if needed)

- Extract domain from URL
- Wait initial delay (5s for email to be sent)
- Email Search Loop (max 5 minutes):
  - Connect to Gmail via IMAP
  - Select INBOX folder
  - Search: UNSEEN FROM "domain.com"
  - Poll every 5 seconds
  - If found → break loop
  - If timeout → return "no email found"
- Email Processing:
  - Fetch email content (HTML + plain text)
  - Parse subject and body
  - Extract confirmation links:
    - Method 1: BeautifulSoup parse HTML for <a> tags
    - Method 2: Regex find URLs in plain text
    - Method 3: Use LLM to extract links from email content
    - Filter links with keywords: "confirm", "verify", "activate"
- Link Verification Loop:
  - For each confirmation link:
    - Open browser
    - Navigate to link
    - Wait 5s for page load
    - Analyze page for success/error indicators
    - Look for: "confirmed", "verified", "thank you", "success"
    - If success → break loop and return success
    - If failed → try next link
  - Return confirmation result

Step 3: Result Aggregation

- Combine subscription + confirmation results
- Calculate duration
- Add timestamp
- Store in results list
