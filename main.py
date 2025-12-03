import argparse
import asyncio
import os
import imaplib
import email
from email.header import decode_header
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import json
import time
import re
from bs4 import BeautifulSoup

from dotenv import load_dotenv
from browser_use import Agent, Browser, ChatBrowserUse, Tools
from trusted_shops_scraper import TrustedShopsScraper, get_trusted_shops_domains

load_dotenv(override=True)


# Target websites (fallback/default list)
DEFAULT_SITES = [
    "https://www.businessinsider.com/",
]

# This will be dynamically populated from Trusted Shops if --scrape-trustedshops is used
TARGET_SITES = DEFAULT_SITES.copy()


class EmailConfirmationHandler:
    """Handle email confirmation via IMAP"""
    
    def __init__(self, email_address: str, app_password: str, imap_server: str = "imap.gmail.com", imap_port: int = 993):
        self.email_address = email_address
        self.app_password = app_password.replace(" ", "")  # Remove spaces from app password
        self.imap_server = imap_server
        self.imap_port = imap_port
        self.mail = None
    
    def connect(self) -> bool:
        """Connect to IMAP server"""
        try:
            print(f"📧 Connecting to {self.imap_server}...")
            self.mail = imaplib.IMAP4_SSL(self.imap_server, self.imap_port)
            self.mail.login(self.email_address, self.app_password)
            print("✅ Connected to email server")
            return True
        except Exception as e:
            print(f"❌ Failed to connect to email: {str(e)}")
            return False
    
    def disconnect(self):
        """Disconnect from IMAP server"""
        if self.mail:
            try:
                self.mail.close()
                self.mail.logout()
                print("📧 Disconnected from email server")
            except:
                pass
    
    def search_emails(self, from_domain: str, subject_keywords: List[str] = None, max_wait_seconds: int = 120) -> List[Dict]:
        """
        Search for emails from specific domain with optional subject keywords
        
        Args:
            from_domain: Domain to search from (e.g., "etsy.com")
            subject_keywords: Optional keywords to search in subject (e.g., ["confirm", "verify"])
            max_wait_seconds: Maximum seconds to wait for email
        
        Returns:
            List of email data dictionaries
        """
        if not self.mail:
            print("❌ Not connected to email server")
            return []
        
        emails_found = []
        start_time = time.time()
        
        print(f"🔍 Searching for emails from {from_domain}...")
        if subject_keywords:
            print(f"   Keywords: {', '.join(subject_keywords)}")
        
        while time.time() - start_time < max_wait_seconds:
            try:
                # Select inbox
                self.mail.select("INBOX")
                
                # Simple search: UNSEEN emails from domain
                # IMAP search syntax is very picky, keep it simple
                search_criteria = f'UNSEEN FROM "{from_domain}"'
                
                status, messages = self.mail.search(None, search_criteria)
                
                if status != "OK":
                    print(f"⚠️ Search failed: {status}")
                    time.sleep(5)
                    continue
                
                message_ids = messages[0].split()
                
                if message_ids:
                    print(f"✅ Found {len(message_ids)} new email(s) from {from_domain}")
                    
                    # Fetch and filter by subject keywords if provided
                    for msg_id in message_ids:
                        email_data = self._fetch_email(msg_id)
                        if email_data:
                            # Filter by subject keywords if provided
                            if subject_keywords:
                                subject_lower = email_data.get("subject", "").lower()
                                if any(keyword.lower() in subject_lower for keyword in subject_keywords):
                                    emails_found.append(email_data)
                            else:
                                emails_found.append(email_data)
                    
                    if emails_found:
                        return emails_found
                    else:
                        elapsed = int(time.time() - start_time)
                        print(f"⏳ Found emails but none match keywords... ({elapsed}/{max_wait_seconds}s)")
                        time.sleep(5)
                
                else:
                    elapsed = int(time.time() - start_time)
                    print(f"⏳ Waiting for email... ({elapsed}/{max_wait_seconds}s)")
                    time.sleep(5)
            
            except Exception as e:
                print(f"⚠️ Error searching emails: {str(e)}")
                time.sleep(5)
        
        print(f"⏰ Timeout: No emails found from {from_domain} after {max_wait_seconds}s")
        return []
    
    def _fetch_email(self, msg_id: bytes) -> Optional[Dict]:
        """Fetch and parse email content"""
        try:
            status, msg_data = self.mail.fetch(msg_id, "(RFC822)")
            
            if status != "OK":
                return None
            
            email_body = msg_data[0][1]
            email_message = email.message_from_bytes(email_body)
            
            # Decode subject
            subject = ""
            subject_header = email_message.get("Subject", "")
            if subject_header:
                decoded_subject = decode_header(subject_header)
                subject = "".join([
                    part.decode(encoding or "utf-8") if isinstance(part, bytes) else part
                    for part, encoding in decoded_subject
                ])
            
            # Get from address
            from_address = email_message.get("From", "")
            
            # Extract email body
            body_html = ""
            body_text = ""
            
            if email_message.is_multipart():
                for part in email_message.walk():
                    content_type = part.get_content_type()
                    
                    if content_type == "text/html":
                        try:
                            body_html = part.get_payload(decode=True).decode()
                        except:
                            pass
                    elif content_type == "text/plain":
                        try:
                            body_text = part.get_payload(decode=True).decode()
                        except:
                            pass
            else:
                try:
                    body_html = email_message.get_payload(decode=True).decode()
                except:
                    pass
            
            return {
                "message_id": msg_id.decode(),
                "from": from_address,
                "subject": subject,
                "body_html": body_html,
                "body_text": body_text,
            }
        
        except Exception as e:
            print(f"⚠️ Error fetching email: {str(e)}")
            return None
    
    def extract_confirmation_links(self, email_data: Dict) -> List[str]:
        """Extract all URLs from email that might be confirmation links"""
        links = []
        
        # Parse HTML body
        if email_data.get("body_html"):
            soup = BeautifulSoup(email_data["body_html"], "html.parser")
            
            # Find all <a> tags
            for a_tag in soup.find_all("a", href=True):
                href = a_tag["href"]
                text = a_tag.get_text(strip=True).lower()
                
                # Look for confirmation-like links
                confirmation_keywords = [
                    "confirm", "verify", "activate", "validation",
                    "click here", "complete", "subscription"
                ]
                
                if any(keyword in text for keyword in confirmation_keywords):
                    links.append(href)
                elif any(keyword in href.lower() for keyword in ["confirm", "verify", "activate"]):
                    links.append(href)
        
        # Also check plain text for URLs
        if email_data.get("body_text"):
            # Simple regex to find URLs
            url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
            text_links = re.findall(url_pattern, email_data["body_text"])
            links.extend(text_links)
        
        # Remove duplicates while preserving order
        unique_links = []
        seen = set()
        for link in links:
            if link not in seen:
                unique_links.append(link)
                seen.add(link)
        
        return unique_links


async def subscribe_newsletter(url: str, email: str, headless: bool = False) -> Dict:
    """Subscribe to newsletter and return subscription result"""
    
    llm = ChatBrowserUse()
    tools = Tools()
    browser = Browser(cross_origin_iframes=True, headless=headless)
    
    task = f"""
    *** CRITICAL: YOUR GOAL IS TO FIND AND SUBSCRIBE TO NEWSLETTER ON: {url} ***
    Email to use: {email}
    
    ==================== ADAPTIVE STRATEGY ====================
    
    PHASE 1: RECONNAISSANCE (15-20 seconds)
    -----------------------------------------
    1. Navigate to {url}
    2. Wait 7 seconds for full page load (popups, lazy content)
    3. CRITICALLY IMPORTANT: Actively look for newsletter signup forms in these locations:
       
       a) AUTO-POPUPS (highest priority):
          - Check for modal/popup overlays immediately
          - Look for "Subscribe", "Newsletter", "Join", "Get updates"
          - Common popup triggers: on load, on scroll, on exit intent
       
       b) HEADER/TOP AREA:
          - Navigation menu items: "Newsletter", "Subscribe", "Sign up"
          - Top banner/announcement bars
          - Sticky headers with email fields
       
       c) FOOTER (very common):
          - Scroll all the way to bottom
          - Look for "Newsletter", "Stay Updated", "Email Signup"
          - Often has email input + submit button
       
       d) SIDEBAR (right or left):
          - Scan both sidebars thoroughly
          - Widget areas, promotional boxes
       
       e) DEDICATED PAGES:
          - If no forms found, look for links like:
            * "Newsletter", "Subscribe", "Email List", "Stay Updated"
            * "Contact", "About" pages sometimes have signup
          - Click and check these pages
       
       f) EMBEDDED IN CONTENT:
          - Scroll through main content area
          - Mid-article signup forms
          - Content upgrade boxes
    
    4. FORM DETECTION CRITERIA:
       ✓ Has email input field (type="email" or placeholder contains "email")
       ✓ Has submit button (text: "Subscribe", "Sign up", "Join", "Submit")
       ✓ May have optional fields: Name, Company, etc.
       ✓ May have checkbox for terms/privacy policy
    
    
    PHASE 2: DECISION POINT (after 15-20 seconds)
    ----------------------------------------------
    YOU MUST MAKE ONE OF THESE DETERMINATIONS:
    
    A) FORM FOUND ✓
       → Proceed to PHASE 3: FORM FILLING
    
    B) NO FORM EXISTS ✗
       → If after thorough search (all locations above):
          * No email input fields found anywhere
          * No newsletter/subscribe links found
          * No popups appeared
       → IMMEDIATELY report:
          SUBSCRIPTION_STATUS: NOT_AVAILABLE
          REASON: No newsletter signup form found on this website
          SEARCHED_LOCATIONS: [list where you looked]
       → STOP HERE - do not proceed to Phase 3
    
    
    PHASE 3: FORM FILLING (only if form found)
    -------------------------------------------
    1. FILL EMAIL FIELD:
       - Enter: {email}
       - Verify it was entered correctly
    
    2. FILL OTHER REQUIRED FIELDS (if any):
       Use realistic fake data:
       - First Name: "John"
       - Last Name: "Doe"  
       - Full Name: "John Doe"
       - Company: "Tech Solutions Inc"
       - Job Title: "Marketing Manager"
       - Phone: "555-0100"
       - Country: "United States"
       - Industry: "Technology"
    
    3. HANDLE CHECKBOXES:
       - Check required consent boxes
       - Privacy policy, terms of service
       - "I agree to receive emails"
    
    4. HANDLE DROPDOWNS/SELECTS:
       - Choose first reasonable option
       - For "How did you hear about us": select first option
    
    
    PHASE 4: SUBMISSION
    -------------------
    1. Click submit button
    2. Wait 5-7 seconds for response
    3. Watch for page changes, redirects, messages
    
    
    PHASE 5: RESULT DETECTION
    -------------------------
    Analyze what happened after submission:
    
    SUCCESS INDICATORS (look for these messages/patterns):
    ✓ "Check your email"
    ✓ "Confirmation sent" / "Verification email sent"
    ✓ "Thank you for subscribing"
    ✓ "You're subscribed" / "Successfully subscribed"
    ✓ "Welcome!" / "You're in!"
    ✓ "Almost done - verify your email"
    ✓ Redirect to success/thank-you page
    ✓ Email address shown with success message
    
    FAILURE INDICATORS:
    ✗ "Invalid email"
    ✗ "Already subscribed"
    ✗ "Error occurred"
    ✗ Form still showing with error message
    ✗ Red error text near fields
    
    BLOCKED INDICATORS:
    ⚠ CAPTCHA appeared (reCAPTCHA, hCaptcha, etc.)
    ⚠ "Verify you're human"
    ⚠ Bot detection message
    ⚠ Rate limit message
    
    
    ==================== REPORTING FORMAT ====================
    
    YOUR FINAL RESULT MUST USE EXACTLY THIS FORMAT:
    
    SUBSCRIPTION_STATUS: [Choose ONE]
      - SUCCESS: Form submitted successfully
      - FAILED: Form exists but submission failed
      - BLOCKED: CAPTCHA or bot detection
      - PARTIAL: Uncertain if succeeded
      - NOT_AVAILABLE: No newsletter signup form exists
    
    FORM_FOUND: YES/NO
    
    FORM_LOCATION: [where you found it]
      - Examples: "Footer section", "Popup modal", "Sidebar widget", 
                 "Dedicated /newsletter page", "Header banner"
    
    NEEDS_EMAIL_CONFIRMATION: YES/NO/UNKNOWN
      - YES: Message explicitly says to check email
      - NO: Immediate confirmation (rare)
      - UNKNOWN: Unclear
    
    SUCCESS_MESSAGE: "[exact message shown]"
      - Quote the actual success message if any
    
    ERROR_MESSAGE: "[exact error if failed]"
      - Quote any error messages
    
    CAPTCHA_DETECTED: YES/NO
    
    FIELDS_FILLED: [list of fields you filled]
      - Example: "Email, First Name, Last Name"
    
    NOTES: [important observations]
      - Any issues encountered
      - Any unusual behavior
      - Why form wasn't found (if NOT_AVAILABLE)
    
    
    ==================== EXAMPLES ====================
    
    Example 1 - Success with confirmation:
    SUBSCRIPTION_STATUS: SUCCESS
    FORM_FOUND: YES
    FORM_LOCATION: Footer section
    NEEDS_EMAIL_CONFIRMATION: YES
    SUCCESS_MESSAGE: "Thanks! Check your email to confirm your subscription."
    ERROR_MESSAGE: None
    CAPTCHA_DETECTED: NO
    FIELDS_FILLED: Email
    NOTES: Simple form with just email field, submitted successfully
    
    Example 2 - No form available:
    SUBSCRIPTION_STATUS: NOT_AVAILABLE
    FORM_FOUND: NO
    FORM_LOCATION: N/A
    NEEDS_EMAIL_CONFIRMATION: N/A
    SUCCESS_MESSAGE: N/A
    ERROR_MESSAGE: N/A
    CAPTCHA_DETECTED: NO
    FIELDS_FILLED: None
    NOTES: Thoroughly searched header, footer, sidebar, and all pages. No newsletter signup form found. No popup appeared. This website does not appear to offer newsletter subscription.
    
    Example 3 - Blocked by CAPTCHA:
    SUBSCRIPTION_STATUS: BLOCKED
    FORM_FOUND: YES
    FORM_LOCATION: Popup modal
    NEEDS_EMAIL_CONFIRMATION: UNKNOWN
    SUCCESS_MESSAGE: None
    ERROR_MESSAGE: None
    CAPTCHA_DETECTED: YES
    FIELDS_FILLED: Email, Name
    NOTES: reCAPTCHA v2 appeared after clicking submit button. Cannot complete subscription automatically.
    
    
    ==================== CRITICAL REMINDERS ====================
    
    1. Be thorough in searching - check ALL locations listed in Phase 1
    2. Don't give up too quickly - some forms are well hidden
    3. If NO form found after 15-20 seconds → report NOT_AVAILABLE
    4. Always use the exact reporting format above
    5. Be honest about what happened - don't guess
    6. Quote actual messages when possible
    """
    
    try:
        agent = Agent(task=task, llm=llm, browser=browser, tools=tools)
        history = await agent.run()
        result_text = history.final_result()
        
        # Parse result with better handling
        needs_confirmation = "UNKNOWN"
        subscription_status = "UNKNOWN"
        form_found = True  # default
        
        if result_text:
            result_lower = result_text.lower()
            
            # Check if form was not found
            if "not_available" in result_lower or "no form" in result_lower or "form_found: no" in result_lower:
                form_found = False
                subscription_status = "NOT_AVAILABLE"
            
            # Check for confirmation needs
            elif any(keyword in result_lower for keyword in ["check your email", "confirmation", "verify", "email sent"]):
                needs_confirmation = "YES"
                subscription_status = "SUCCESS"
            
            # Check for success without confirmation
            elif any(keyword in result_lower for keyword in ["subscribed", "success", "thank you"]) and "check" not in result_lower:
                needs_confirmation = "NO"
                subscription_status = "SUCCESS"
            
            # Check for blocked
            elif "captcha" in result_lower or "blocked" in result_lower:
                subscription_status = "BLOCKED"
            
            # Check for failure
            elif "failed" in result_lower or "error" in result_lower:
                subscription_status = "FAILED"
        
        return {
            "url": url,
            "subscription_success": subscription_status == "SUCCESS",
            "subscription_status": subscription_status,
            "form_found": form_found,
            "result": result_text,
            "needs_email_confirmation": needs_confirmation,
            "error": None if form_found else "No newsletter signup form available"
        }
    
    except Exception as e:
        return {
            "url": url,
            "subscription_success": False,
            "subscription_status": "ERROR",
            "form_found": None,
            "result": None,
            "needs_email_confirmation": "UNKNOWN",
            "error": str(e)
        }

async def confirm_email_subscription(
    url: str,
    from_domain: str,
    email_handler: EmailConfirmationHandler,
    headless: bool = False,
    wait_seconds: int = 120
) -> Dict:
    """
    Wait for confirmation email and click confirmation link
    
    Args:
        url: Original subscription URL
        from_domain: Domain to search emails from
        email_handler: EmailConfirmationHandler instance
        headless: Browser headless mode
        wait_seconds: Max seconds to wait for email
    
    Returns:
        Dict with confirmation results
    """
    
    print(f"\n{'='*70}")
    print(f"📧 EMAIL CONFIRMATION PHASE")
    print(f"Website: {url}")
    print(f"Searching emails from: {from_domain}")
    print(f"{'='*70}\n")
    
    # Search for confirmation emails
    emails = email_handler.search_emails(
        from_domain=from_domain,
        subject_keywords=["confirm", "verify", "welcome", "subscription"],
        max_wait_seconds=wait_seconds
    )
    
    if not emails:
        return {
            "url": url,
            "email_found": False,
            "confirmation_attempted": False,
            "confirmation_success": False,
            "error": f"No confirmation email received from {from_domain} within {wait_seconds}s"
        }
    
    print(f"\n✅ Found {len(emails)} email(s) from {from_domain}")
    
    # Process first email
    email_data = emails[0]
    print(f"📩 Subject: {email_data['subject']}")
    
    # Extract confirmation links
    confirmation_links = email_handler.extract_confirmation_links(email_data)
    
    if not confirmation_links:
        # Use LLM to extract links from email body
        print("🤖 Using LLM to extract confirmation link...")
        confirmation_links = await extract_links_with_llm(email_data)
    
    if not confirmation_links:
        return {
            "url": url,
            "email_found": True,
            "email_subject": email_data["subject"],
            "confirmation_attempted": False,
            "confirmation_success": False,
            "error": "No confirmation links found in email"
        }
    
    print(f"\n🔗 Found {len(confirmation_links)} confirmation link(s):")
    for i, link in enumerate(confirmation_links, 1):
        print(f"   {i}. {link[:80]}...")
    
    # Try each link until one succeeds
    for link in confirmation_links:
        print(f"\n🌐 Attempting confirmation via: {link[:80]}...")
        
        result = await visit_confirmation_link(link, headless)
        
        if result["success"]:
            return {
                "url": url,
                "email_found": True,
                "email_subject": email_data["subject"],
                "confirmation_attempted": True,
                "confirmation_success": True,
                "confirmation_link": link,
                "confirmation_result": result["result"],
                "error": None
            }
    
    # All links failed
    return {
        "url": url,
        "email_found": True,
        "email_subject": email_data["subject"],
        "confirmation_attempted": True,
        "confirmation_success": False,
        "error": "All confirmation links failed"
    }


async def extract_links_with_llm(email_data: Dict) -> List[str]:
    """Use LLM to intelligently extract confirmation links from email"""
    
    llm = ChatBrowserUse()
    
    email_content = email_data.get("body_html") or email_data.get("body_text", "")
    
    # Truncate if too long
    if len(email_content) > 10000:
        email_content = email_content[:10000]
    
    prompt = f"""Extract all confirmation/verification URLs from this email.

Email Subject: {email_data.get('subject', '')}
Email Content:
{email_content}

Instructions:
- Find ALL URLs that appear to be confirmation/verification links
- Look for links with text like "Confirm", "Verify", "Activate", "Click here"
- Return ONLY the URLs, one per line
- If no confirmation links found, return "NONE"

URLs:"""
    
    try:
        response = await llm.ainvoke(prompt)
        content = response.content if hasattr(response, 'content') else str(response)
        
        if "NONE" in content.upper():
            return []
        
        # Extract URLs from response
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        links = re.findall(url_pattern, content)
        
        return links[:5]  # Return max 5 links
    
    except Exception as e:
        print(f"⚠️ LLM extraction failed: {str(e)}")
        return []


async def visit_confirmation_link(link: str, headless: bool = False) -> Dict:
    """Visit confirmation link and verify success"""
    
    llm = ChatBrowserUse()
    browser = Browser(cross_origin_iframes=True, headless=headless)
    
    task = f"""
    - Navigate to this confirmation URL: {link}
    - Wait 5 seconds for page to load
    - Analyze the page to determine if confirmation was successful
    
    Look for success indicators:
    - "Confirmed", "Verified", "Thank you", "Success"
    - "Your subscription is confirmed"
    - "You're all set"
    - Redirect to welcome/success page
    
    Look for failure indicators:
    - "Error", "Invalid", "Expired", "Not found"
    - "Link already used"
    - Error pages (404, 500)
    
    Your final_result must include:
    1) CONFIRMATION_STATUS: SUCCESS/FAILED/UNKNOWN
    2) PAGE_MESSAGE: (main message shown on page)
    3) PAGE_TITLE: (page title)
    4) NOTES: (any observations)
    """
    
    try:
        agent = Agent(task=task, llm=llm, browser=browser, tools=Tools())
        history = await agent.run()
        result_text = history.final_result()
        
        # Determine success based on result
        success = False
        if result_text:
            result_lower = result_text.lower()
            if any(keyword in result_lower for keyword in ["success", "confirmed", "verified", "thank you"]):
                success = True
        
        return {
            "success": success,
            "result": result_text
        }
    
    except Exception as e:
        return {
            "success": False,
            "result": f"Error: {str(e)}"
        }


def extract_domain_from_url(url: str) -> str:
    """Extract domain from URL for email searching"""
    from urllib.parse import urlparse
    parsed = urlparse(url)
    domain = parsed.netloc
    # Remove www.
    if domain.startswith("www."):
        domain = domain[4:]
    return domain


async def process_site_with_confirmation(
    url: str,
    email: str,
    email_handler: EmailConfirmationHandler,
    headless: bool = False,
    confirm_wait_seconds: int = 120
) -> Dict:
    """
    Complete flow: Subscribe → Wait for email → Confirm
    
    Args:
        url: Website URL
        email: Email address
        email_handler: EmailConfirmationHandler instance
        headless: Browser headless mode
        confirm_wait_seconds: Seconds to wait for confirmation email
    
    Returns:
        Complete result dictionary
    """
    
    print(f"\n{'='*70}")
    print(f"🚀 PROCESSING: {url}")
    print(f"{'='*70}\n")
    
    start_time = datetime.now()
    
    # Phase 1: Subscribe
    print("📝 PHASE 1: SUBSCRIPTION")
    sub_result = await subscribe_newsletter(url, email, headless)
    
    if not sub_result["subscription_success"]:
        print(f"❌ Subscription failed: {sub_result.get('error')}")
        return {
            **sub_result,
            "confirmation_result": None,
            "duration_seconds": (datetime.now() - start_time).total_seconds()
        }
    
    print(f"✅ Subscription completed")
    print(f"   Needs confirmation: {sub_result['needs_email_confirmation']}")
    
    # Phase 2: Email Confirmation (if needed)
    confirmation_result = None
    
    if sub_result["needs_email_confirmation"] in ["YES", "MAYBE", "UNKNOWN"]:
        print(f"\n⏳ Waiting {confirm_wait_seconds}s for confirmation email...")
        await asyncio.sleep(5)  # Initial delay before checking email
        
        from_domain = extract_domain_from_url(url)
        
        print("📧 PHASE 2: EMAIL CONFIRMATION")
        confirmation_result = await confirm_email_subscription(
            url=url,
            from_domain=from_domain,
            email_handler=email_handler,
            headless=headless,
            wait_seconds=confirm_wait_seconds
        )
        
        if confirmation_result["confirmation_success"]:
            print(f"✅ Email confirmation successful!")
        else:
            print(f"⚠️ Email confirmation failed: {confirmation_result.get('error')}")
    else:
        print("ℹ️ Email confirmation not required")
    
    duration = (datetime.now() - start_time).total_seconds()
    
    return {
        **sub_result,
        "confirmation_result": confirmation_result,
        "duration_seconds": duration,
        "timestamp": start_time.isoformat()
    }


async def process_all_sites_with_confirmation(
    sites: List[str],
    email: str,
    gmail_password: str,
    headless: bool = False,
    delay_between: int = 5,
    confirm_wait: int = 120,
    output_file: str = None
):
    """Process all sites with email confirmation"""
    
    print(f"\n{'#'*70}")
    print(f"# NEWSLETTER SUBSCRIPTION WITH AUTO-CONFIRMATION")
    print(f"# Total sites: {len(sites)}")
    print(f"# Email: {email}")
    print(f"# Confirmation wait: {confirm_wait}s")
    print(f"{'#'*70}\n")
    
    # Setup email handler
    email_handler = EmailConfirmationHandler(
        email_address=email,
        app_password=gmail_password
    )
    
    if not email_handler.connect():
        print("❌ Failed to connect to email. Aborting.")
        return
    
    results = []
    
    try:
        for i, url in enumerate(sites, 1):
            print(f"\n{'='*70}")
            print(f"[{i}/{len(sites)}] Processing: {url}")
            print(f"{'='*70}")
            
            result = await process_site_with_confirmation(
                url=url,
                email=email,
                email_handler=email_handler,
                headless=headless,
                confirm_wait_seconds=confirm_wait
            )
            
            results.append(result)
            
            # Status summary
            status = "✓ SUCCESS" if result["subscription_success"] else "✗ FAILED"
            if result.get("confirmation_result"):
                if result["confirmation_result"].get("confirmation_success"):
                    status = "✓✓ FULLY CONFIRMED"
                else:
                    status = "✓⚠ SUBSCRIBED (confirmation failed)"
            
            print(f"\n{status} - Completed in {result['duration_seconds']:.2f}s")
            
            # Wait between sites
            if i < len(sites):
                print(f"\n⏳ Waiting {delay_between}s before next site...")
                await asyncio.sleep(delay_between)
    
    finally:
        email_handler.disconnect()
    
    # Print summary
    print_confirmation_summary(results)
    
    # Save results
    if output_file:
        save_results(results, output_file)
        print(f"\n💾 Results saved to: {output_file}")


def print_confirmation_summary(results: List[Dict]):
    """Print enhanced summary with better categorization"""
    
    print(f"\n{'='*70}")
    print("FINAL SUMMARY WITH EMAIL CONFIRMATION")
    print(f"{'='*70}\n")
    
    total = len(results)
    
    # Helper function to safely get confirmation result
    def get_conf_result(r):
        conf = r.get("confirmation_result")
        return conf if conf is not None else {}
    
    # Better categorization
    fully_confirmed = sum(1 for r in results if get_conf_result(r).get("confirmation_success"))
    subscribed = sum(1 for r in results if r.get("subscription_success") and r.get("form_found", True))
    not_available = sum(1 for r in results if not r.get("form_found", True))
    blocked = sum(1 for r in results if r.get("subscription_status") == "BLOCKED")
    failed = sum(1 for r in results if not r.get("subscription_success") and r.get("form_found", True))
    email_found = sum(1 for r in results if get_conf_result(r).get("email_found"))
    
    total_time = sum(r.get('duration_seconds', 0) for r in results)
    
    print(f"📊 STATISTICS:")
    print(f"Total sites processed: {total}")
    print(f"✓✓ Fully confirmed: {fully_confirmed} ({fully_confirmed/total*100:.1f}%)")
    print(f"✓ Subscribed (pending): {subscribed-fully_confirmed} ({(subscribed-fully_confirmed)/total*100:.1f}%)")
    print(f"📧 Confirmation emails received: {email_found}")
    print(f"⚠️ CAPTCHA blocked: {blocked} ({blocked/total*100:.1f}%)")
    print(f"🚫 No form available: {not_available} ({not_available/total*100:.1f}%)")
    print(f"✗ Failed: {failed} ({failed/total*100:.1f}%)")
    print(f"⏱ Total time: {total_time/60:.2f} minutes")
    print(f"⏱ Average time: {total_time/total:.2f}s per site\n")
    
    # Table
    print(f"{'URL':<40} {'Status':<18} {'Form':<8} {'Email':<8} {'Confirmed':<10} {'Time':<8}")
    print(f"{'-'*100}")
    
    for r in results:
        url_short = r['url'][:37] + '...' if len(r['url']) > 40 else r['url']
        
        # Status
        if not r.get("form_found", True):
            status = "🚫 NO FORM"
        elif r.get("subscription_status") == "BLOCKED":
            status = "⚠️ CAPTCHA"
        elif r.get("subscription_success"):
            status = "✓ SUCCESS"
        else:
            status = "✗ FAILED"
        
        # Form found
        form_status = "✓" if r.get("form_found", True) else "✗"
        
        # Email status
        conf_result = get_conf_result(r)
        if conf_result.get("email_found"):
            email_status = "✓"
        elif r.get("needs_email_confirmation") == "YES":
            email_status = "⏳"
        else:
            email_status = "-"
        
        # Confirmation status
        if conf_result.get("confirmation_success"):
            conf_status = "✓✓"
        elif conf_result.get("email_found"):
            conf_status = "✗"
        elif r.get("needs_email_confirmation") == "YES":
            conf_status = "⏳"
        else:
            conf_status = "-"
        
        time_str = f"{r.get('duration_seconds', 0):.1f}s"
        
        print(f"{url_short:<40} {status:<18} {form_status:<8} {email_status:<8} {conf_status:<10} {time_str:<8}")
    
    # Summary by category
    print(f"\n{'='*70}")
    print("📋 SUMMARY BY CATEGORY")
    print(f"{'='*70}\n")
    
    # Fully successful
    fully_successful = [r for r in results if r.get("subscription_success") and 
                       get_conf_result(r).get("confirmation_success")]
    if fully_successful:
        print(f"✓✓ FULLY CONFIRMED ({len(fully_successful)} sites):")
        for r in fully_successful:
            print(f"   ✓ {r['url']}")
        print()
    
    # Subscribed, awaiting confirmation
    subscribed_pending = [r for r in results if r.get("subscription_success") and 
                         not get_conf_result(r).get("confirmation_success") and
                         r.get("needs_email_confirmation") in ["YES", "MAYBE", "UNKNOWN"]]
    if subscribed_pending:
        print(f"⏳ SUBSCRIBED - AWAITING CONFIRMATION ({len(subscribed_pending)} sites):")
        for r in subscribed_pending:
            conf = get_conf_result(r)
            if conf.get("email_found"):
                reason = "Email received, confirmation link failed"
            else:
                reason = "Waiting for confirmation email"
            print(f"   ⏳ {r['url']}")
            print(f"      → {reason}")
        print()
    
    # No confirmation needed
    no_conf_needed = [r for r in results if r.get("subscription_success") and 
                     r.get("needs_email_confirmation") == "NO"]
    if no_conf_needed:
        print(f"✓ SUBSCRIBED - NO CONFIRMATION NEEDED ({len(no_conf_needed)} sites):")
        for r in no_conf_needed:
            print(f"   ✓ {r['url']}")
        print()
    
    # No form available
    no_form_sites = [r for r in results if not r.get("form_found", True)]
    if no_form_sites:
        print(f"🚫 NO NEWSLETTER FORM AVAILABLE ({len(no_form_sites)} sites):")
        for r in no_form_sites:
            print(f"   🚫 {r['url']}")
            if r.get("result"):
                # Extract notes
                notes_match = re.search(r'NOTES:(.*?)(?=\n[A-Z_]+:|$)', r['result'], re.DOTALL | re.IGNORECASE)
                if notes_match:
                    notes = notes_match.group(1).strip()[:100]
                    print(f"      → {notes}")
        print()
    
    # Blocked by CAPTCHA
    blocked_sites = [r for r in results if r.get("subscription_status") == "BLOCKED"]
    if blocked_sites:
        print(f"⚠️ BLOCKED BY CAPTCHA ({len(blocked_sites)} sites):")
        for r in blocked_sites:
            print(f"   ⚠️ {r['url']}")
            print(f"      → Form found but requires manual CAPTCHA solving")
        print()
    
    # Failed subscriptions
    failed_subs = [r for r in results if not r.get("subscription_success") and 
                  r.get("form_found", True) and r.get("subscription_status") != "BLOCKED"]
    if failed_subs:
        print(f"✗ FAILED SUBSCRIPTIONS ({len(failed_subs)} sites):")
        for r in failed_subs:
            error = r.get("error", "Unknown error")
            if error and len(error) > 80:
                error = error[:80] + "..."
            print(f"   ✗ {r['url']}")
            print(f"      → {error}")
        print()
    
    # Action items
    print(f"\n{'='*70}")
    print("🎯 ACTION ITEMS")
    print(f"{'='*70}\n")
    
    if subscribed_pending:
        need_manual_check = [r for r in subscribed_pending if not get_conf_result(r).get("email_found")]
        if need_manual_check:
            print(f"📧 CHECK EMAIL MANUALLY ({len(need_manual_check)} sites):")
            print("   → These sites sent confirmation email but we didn't receive it")
            print("   → Check spam folder or wait longer")
            for r in need_manual_check:
                print(f"      • {r['url']}")
            print()
    
    if blocked_sites:
        print(f"🔓 SOLVE CAPTCHA MANUALLY ({len(blocked_sites)} sites):")
        print("   → These sites require CAPTCHA verification")
        print("   → Visit manually to complete subscription")
        for r in blocked_sites:
            print(f"      • {r['url']}")
        print()
    
    if failed_subs:
        print(f"🔧 INVESTIGATE & RETRY ({len(failed_subs)} sites):")
        print("   → Form exists but submission failed")
        print("   → Check error details and retry")
        for r in failed_subs:
            print(f"      • {r['url']}")
        print()
    
    if no_form_sites:
        print(f"ℹ️  NO ACTION NEEDED ({len(no_form_sites)} sites):")
        print("   → These sites don't offer newsletter subscription")
        for r in no_form_sites:
            print(f"      • {r['url']}")
        print()


def save_results(results: List[Dict], filename: str):
    """Save results to JSON file"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)


async def main():
    parser = argparse.ArgumentParser(
        description='Newsletter subscription with automatic email confirmation',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument('--email', help='Gmail address (or set GMAIL_EMAIL in .env)')
    parser.add_argument('--password', help='Gmail App Password (or set GMAIL_APP_PASSWORD in .env)')
    parser.add_argument('--sites', nargs='+', help='Specific URLs (default: all)')
    parser.add_argument('--scrape-trustedshops', action='store_true', help='Scrape domains from trustedshops.de')
    parser.add_argument('--max-domains', type=int, default=50, help='Max domains to scrape from TrustedShops (default: 50)')
    parser.add_argument('--headless', action='store_true', help='Headless browser')
    parser.add_argument('--delay', type=int, default=5, help='Delay between sites (default: 5s)')
    parser.add_argument('--confirm-wait', type=int, default=120, help='Wait for confirmation email (default: 120s)')
    parser.add_argument('--output', help='Output JSON file')
    
    args = parser.parse_args()
    
    # Get credentials from args or environment variables
    email = args.email or os.getenv('GMAIL_EMAIL')
    password = args.password or os.getenv('GMAIL_APP_PASSWORD')
    
    if not email:
        print("❌ Error: Gmail email is required!")
        print("   Provide via --email argument or GMAIL_EMAIL in .env file")
        return
    
    if not password:
        print("❌ Error: Gmail App Password is required!")
        print("   Provide via --password argument or GMAIL_APP_PASSWORD in .env file")
        print("\n📖 How to get Gmail App Password:")
        print("   1. Go to https://myaccount.google.com/security")
        print("   2. Enable 2-Step Verification")
        print("   3. Go to App Passwords")
        print("   4. Generate password for 'Mail' app")
        print("   5. Copy the 16-character password")
        return
    
    # Determine sites to process
    if args.sites:
        # User provided specific sites via command line
        sites_to_process = args.sites
    elif args.scrape_trustedshops:
        # Scrape domains from TrustedShops
        print(f"\n{'='*70}")
        print("🕷️  SCRAPING DOMAINS FROM TRUSTED SHOPS")
        print(f"{'='*70}\n")
        
        scraped_domains = await get_trusted_shops_domains(
            max_domains=args.max_domains,
            headless=args.headless
        )
        
        if scraped_domains:
            sites_to_process = scraped_domains
            print(f"\n✅ Will process {len(sites_to_process)} domains from Trusted Shops\n")
        else:
            print("\n⚠️  No domains scraped, falling back to default sites\n")
            sites_to_process = TARGET_SITES
    else:
        # Use default TARGET_SITES
        sites_to_process = TARGET_SITES
    
    await process_all_sites_with_confirmation(
        sites=sites_to_process,
        email=email,
        gmail_password=password,
        headless=args.headless,
        delay_between=args.delay,
        confirm_wait=args.confirm_wait,
        output_file=args.output
    )


if __name__ == '__main__':
    asyncio.run(main())