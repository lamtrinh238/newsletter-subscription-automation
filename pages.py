import argparse
import asyncio
import os
from typing import List, Dict
from datetime import datetime
import json

from dotenv import load_dotenv
from browser_use import Agent, Browser, ChatBrowserUse, Tools

load_dotenv()


# List of target websites
TARGET_SITES = [
    "https://secomm.vn/",
    "https://www.etsy.com/",
    "https://newsletter.iotforall.com/",
    "https://www.iotinsights.com",
    "https://carthustle.com/",
    "https://www.chasedimond.com/",
    "https://www.retailbrew.com/",
    "https://www.ecommerce-mag.com/",
    "https://www.digitalcommerce360.com/",
    "https://www.shopifreaks.com/",
    "https://www.emarketer.com/",
    "https://thehustle.co/",
    "https://www.rmwcommerce.com/",
    "https://www.directtoconsumer.co/",
    "https://www.retaildive.com/",
    "https://www.businessinsider.com/",
    "https://gotomillions.co/",
    "https://www.ecommercebytes.com/",
    "https://www.dtcdailynews.com/",
]


async def subscribe_newsletter(url: str, email: str, headless: bool = False):
    """
    Automatically subscribe to newsletter with adaptive approach for different form types.
    
    Args:
        url: Website URL to subscribe
        email: Email address to subscribe
        headless: Whether to run in headless mode
    """
    
    llm = ChatBrowserUse()
    
    tools = Tools()
    
    browser = Browser(
        cross_origin_iframes=True,
        headless=headless,
    )
    
    task = f"""
    - Your goal is to subscribe to the newsletter/email list on this website: {url}
    - Email to use: {email}
    
    *** ADAPTIVE STRATEGY - HANDLE ALL FORM TYPES ***:
    
    This website may have different form types. You need to be adaptive and handle all scenarios:
    
    1) AUTO-POPUP FORMS:
       - Some sites show popup/modal subscription forms automatically after loading or scrolling
       - Wait 5-8 seconds after page load to see if popup appears
       - If popup appears, interact with it immediately
       - Look for overlay, modal, or popup elements
    
    2) FOOTER/SIDEBAR FORMS:
       - Scroll through the page slowly to find forms in footer or sidebar
       - Look for "Subscribe", "Newsletter", "Email updates", "Stay updated"
       - These are usually simple: just email + submit button
    
    3) DEDICATED NEWSLETTER PAGE:
       - Some sites require clicking a link first (like "Newsletter", "Subscribe", "Join")
       - Look in navigation menu, footer links, or header
       - Click the link to go to dedicated subscription page
       - Then fill out the form on that page
    
    4) COMPLEX FORMS (with additional fields):
       - Some forms ask for: Name, Company, Job Title, Country, etc.
       - Fill out ALL required fields (marked with * or red indicators)
       - Use these fake data if needed:
         * First Name: "John"
         * Last Name: "Doe"
         * Full Name: "John Doe"
         * Company: "Tech Solutions Inc"
         * Job Title: "Marketing Manager"
         * Country: "United States" or "USA"
         * Phone: "555-0100"
       - ALWAYS prioritize filling email field with: {email}
    
    *** STEP-BY-STEP PROCESS ***:
    
    PHASE 1 - RECONNAISSANCE (10-15 seconds):
       - Navigate to {url}
       - Wait 5 seconds for page load
       - Check if auto-popup appears
       - If no popup, scroll slowly down the page (3-4 scrolls)
       - Identify all possible subscription forms/links
       - Note form location and type
    
    PHASE 2 - FORM ACCESS:
       - If popup appeared: Use it
       - If footer/sidebar form visible: Scroll to it
       - If need to click link: Click "Newsletter"/"Subscribe" link first
       - Wait 2 seconds after accessing form
    
    PHASE 3 - FORM FILLING (human-like behavior):
       - Identify ALL form fields (required and optional)
       - Fill fields in this order:
         1. Name fields (if present)
         2. Email field (REQUIRED): {email}
         3. Other fields (company, job, country, etc.)
       - For each field:
         * Wait 1-2 seconds before clicking
         * Click on the field
         * Wait 0.5 seconds
         * Type the text slowly
         * Wait 1 second after typing
    
    PHASE 4 - CAPTCHA CHECK:
       - Before submitting, check for CAPTCHA
       - Types: reCAPTCHA (checkbox or invisible), hCaptcha, image captcha
       - If CAPTCHA present: Report it and STOP
       - If NO CAPTCHA: Proceed to submit
    
    PHASE 5 - SUBMISSION:
       - Wait 2 seconds
       - Click submit/subscribe button
       - Button text may be: "Subscribe", "Submit", "Sign up", "Get started", "Join"
       - Wait 5-8 seconds for response
    
    PHASE 6 - VERIFICATION:
       - Look for success indicators:
         * Success message: "Thank you", "Subscribed", "Check your email"
         * Confirmation page
         * Toast notification
         * Redirect to thank you page
       - Look for error indicators:
         * "Error", "Invalid email", "Already subscribed"
         * "Bot detected", "Verification required"
         * Form still visible with error message
    
    *** SPECIAL CASES TO HANDLE ***:
    
    - Cookie banners: Click "Accept" or close them
    - Age verification: Click "Yes" or confirm
    - Country/Region selection: Choose "United States" or "International"
    - Email format validation: Make sure email is typed correctly
    - Terms & Conditions checkbox: Check it if required
    - Multiple subscription options: Choose "Newsletter" or "All updates"
    
    *** ANTI-DETECTION MEASURES ***:
    
    - Add random delays: 1-3 seconds between actions
    - Scroll naturally: Small increments, not instant jumps
    - Move mouse naturally before clicks
    - Don't rush - act like human reading the page
    
    *** CRITICAL REPORTING REQUIREMENTS ***:
    
    Your final_result MUST include these sections:
    
    1) WEBSITE: {url}
    2) FORM FOUND: YES/NO
    3) FORM TYPE: (auto-popup/footer/sidebar/dedicated-page/none)
    4) FORM LOCATION: (describe where you found it)
    5) REQUIRED FIELDS: (list all fields you filled)
    6) CAPTCHA PRESENT: YES/NO (type if yes)
    7) BOT DETECTION: YES/NO (describe if yes)
    8) SUBMISSION ATTEMPTED: YES/NO
    9) SUBMISSION RESULT: SUCCESS/FAILED/BLOCKED/UNKNOWN
    10) SUCCESS MESSAGE: (exact message if successful)
    11) ERROR MESSAGE: (exact message if failed)
    12) EMAIL CONFIRMATION REQUIRED: YES/NO/UNKNOWN
    13) OVERALL STATUS: ✓ SUCCESS / ✗ FAILED / ⚠ PARTIAL / ⊗ BLOCKED
    14) NOTES: (any special observations or issues)
    
    Format your response with clear sections and bullet points.
    """
    
    agent = Agent(
        task=task,
        llm=llm,
        browser=browser,
        tools=tools,
    )
    
    history = await agent.run()
    
    return history.final_result()


async def process_single_site(url: str, email: str, headless: bool = False):
    """
    Process a single website and return results.
    
    Args:
        url: Website URL
        email: Email to use
        headless: Headless mode
    
    Returns:
        Dict with results
    """
    print(f"\n{'='*70}")
    print(f"Processing: {url}")
    print(f"{'='*70}\n")
    
    start_time = datetime.now()
    
    try:
        result = await subscribe_newsletter(url, email, headless)
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        return {
            "url": url,
            "success": True,
            "duration_seconds": duration,
            "result": result,
            "error": None,
            "timestamp": start_time.isoformat()
        }
        
    except Exception as e:
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        return {
            "url": url,
            "success": False,
            "duration_seconds": duration,
            "result": None,
            "error": str(e),
            "timestamp": start_time.isoformat()
        }


async def process_all_sites(
    sites: List[str],
    email: str,
    headless: bool = False,
    delay_between: int = 5,
    output_file: str = None
):
    """
    Process all websites in the list.
    
    Args:
        sites: List of URLs
        email: Email to use
        headless: Headless mode
        delay_between: Seconds to wait between sites
        output_file: JSON file to save results
    """
    
    print(f"\n{'#'*70}")
    print(f"# NEWSLETTER SUBSCRIPTION AUTOMATION")
    print(f"# Total sites: {len(sites)}")
    print(f"# Email: {email}")
    print(f"# Headless: {headless}")
    print(f"# Delay between sites: {delay_between}s")
    print(f"{'#'*70}\n")
    
    results = []
    
    for i, url in enumerate(sites, 1):
        print(f"\n[{i}/{len(sites)}] Starting: {url}")
        
        result = await process_single_site(url, email, headless)
        results.append(result)
        
        status = "✓ SUCCESS" if result['success'] else "✗ FAILED"
        print(f"\n{status} - Completed in {result['duration_seconds']:.2f}s")
        
        # Wait between sites
        if i < len(sites):
            print(f"\n⏳ Waiting {delay_between} seconds before next site...")
            await asyncio.sleep(delay_between)
    
    # Print summary
    print_summary(results)
    
    # Save to file if requested
    if output_file:
        save_results(results, output_file)
        print(f"\n💾 Results saved to: {output_file}")


def print_summary(results: List[Dict]):
    """Print summary of all results."""
    
    print(f"\n{'='*70}")
    print("FINAL SUMMARY")
    print(f"{'='*70}\n")
    
    total = len(results)
    successful = sum(1 for r in results if r['success'] and r.get('result'))
    failed = sum(1 for r in results if not r['success'] or r.get('error'))
    total_time = sum(r['duration_seconds'] for r in results)
    
    print(f"Total sites processed: {total}")
    print(f"✓ Successful: {successful} ({successful/total*100:.1f}%)")
    print(f"✗ Failed: {failed} ({failed/total*100:.1f}%)")
    print(f"⏱ Total time: {total_time/60:.2f} minutes")
    print(f"⏱ Average time: {total_time/total:.2f}s per site\n")
    
    print(f"{'URL':<50} {'Status':<15} {'Time':<10}")
    print(f"{'-'*75}")
    
    for r in results:
        url_short = r['url'][:47] + '...' if len(r['url']) > 50 else r['url']
        status = "✓ SUCCESS" if r['success'] else "✗ FAILED"
        time_str = f"{r['duration_seconds']:.1f}s"
        print(f"{url_short:<50} {status:<15} {time_str:<10}")
    
    print(f"\n{'='*70}")
    print("DETAILED RESULTS")
    print(f"{'='*70}\n")
    
    for i, r in enumerate(results, 1):
        print(f"\n{'='*70}")
        print(f"[{i}] {r['url']}")
        print(f"{'='*70}")
        print(f"Status: {'✓ SUCCESS' if r['success'] else '✗ FAILED'}")
        print(f"Duration: {r['duration_seconds']:.2f}s")
        print(f"Timestamp: {r['timestamp']}")
        
        if r['error']:
            print(f"\n❌ ERROR:\n{r['error']}")
        
        if r['result']:
            print(f"\n📋 RESULT:\n{r['result']}")
        
        print(f"\n{'-'*70}")


def save_results(results: List[Dict], filename: str):
    """Save results to JSON file."""
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)


async def main():
    parser = argparse.ArgumentParser(
        description='Automated newsletter subscription for multiple websites',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process all sites with default settings
  python subscribe_newsletters.py --email your@email.com
  
  # Process specific sites
  python subscribe_newsletters.py --email your@email.com --sites "https://secomm.vn/" "https://www.etsy.com/"
  
  # Run in headless mode
  python subscribe_newsletters.py --email your@email.com --headless
  
  # Save results to file
  python subscribe_newsletters.py --email your@email.com --output results.json
  
  # Adjust delay between sites
  python subscribe_newsletters.py --email your@email.com --delay 10
        """
    )
    
    parser.add_argument(
        '--email',
        required=True,
        help='Email address to use for subscriptions'
    )
    
    parser.add_argument(
        '--sites',
        nargs='+',
        help='Specific URLs to process (space-separated). If not provided, processes all sites.'
    )
    
    parser.add_argument(
        '--headless',
        action='store_true',
        help='Run browser in headless mode (default: visible browser)'
    )
    
    parser.add_argument(
        '--delay',
        type=int,
        default=5,
        help='Seconds to wait between processing sites (default: 5)'
    )
    
    parser.add_argument(
        '--output',
        help='JSON file to save results (optional)'
    )
    
    parser.add_argument(
        '--list',
        action='store_true',
        help='List all target sites and exit'
    )
    
    args = parser.parse_args()
    
    # List sites if requested
    if args.list:
        print("\nTarget websites:")
        print(f"{'-'*70}")
        for i, url in enumerate(TARGET_SITES, 1):
            print(f"{i:2d}. {url}")
        print(f"{'-'*70}")
        print(f"Total: {len(TARGET_SITES)} sites\n")
        return
    
    # Determine which sites to process
    sites_to_process = args.sites if args.sites else TARGET_SITES
    
    # Run the automation
    await process_all_sites(
        sites=sites_to_process,
        email=args.email,
        headless=args.headless,
        delay_between=args.delay,
        output_file=args.output
    )


if __name__ == '__main__':
    asyncio.run(main())