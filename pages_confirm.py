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

load_dotenv()


# Target websites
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
    - Your goal is to subscribe to the newsletter/email list on this website: {url}
    - Email to use: {email}
    
    *** SUBSCRIPTION TASK ***:
    
    Follow the adaptive strategy to find and fill subscription forms:
    
    1) RECONNAISSANCE (10 seconds):
       - Navigate to {url}
       - Wait 5 seconds for page load
       - Check for auto-popup forms
       - Scroll to find footer/sidebar forms
       - Look for newsletter links in navigation
    
    2) FORM FILLING:
       - Fill email field: {email}
       - Fill other required fields with fake data:
         * Name: "John Doe"
         * Company: "Tech Solutions Inc"
         * Phone: "555-0100"
       - Check terms/conditions if required
    
    3) SUBMISSION:
       - Click submit button
       - Wait 5 seconds for response
    
    4) RESULT DETECTION:
       - Look for success messages:
         * "Check your email"
         * "Confirmation sent"
         * "Thank you"
         * "Subscribed"
       - Look for error messages
       - Detect if CAPTCHA appears
    
    *** IMPORTANT REPORTING ***:
    
    Your final_result MUST include:
    1) SUBSCRIPTION_STATUS: SUCCESS/FAILED/BLOCKED/PARTIAL
    2) NEEDS_EMAIL_CONFIRMATION: YES/NO/UNKNOWN
    3) SUCCESS_MESSAGE: (exact message shown)
    4) ERROR_MESSAGE: (if failed)
    5) CAPTCHA_DETECTED: YES/NO
    6) NOTES: (any observations)
    
    Format clearly with these exact field names.
    """
    
    try:
        agent = Agent(task=task, llm=llm, browser=browser, tools=tools)
        history = await agent.run()
        result_text = history.final_result()
        
        # Parse result to determine if email confirmation is needed
        needs_confirmation = "UNKNOWN"
        if result_text:
            result_lower = result_text.lower()
            if any(keyword in result_lower for keyword in ["check your email", "confirmation", "verify", "email sent"]):
                needs_confirmation = "YES"
            elif any(keyword in result_lower for keyword in ["subscribed", "success", "thank you"]):
                needs_confirmation = "MAYBE"
        
        return {
            "url": url,
            "subscription_success": True,
            "result": result_text,
            "needs_email_confirmation": needs_confirmation,
            "error": None
        }
    
    except Exception as e:
        return {
            "url": url,
            "subscription_success": False,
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
    """Print enhanced summary with confirmation status"""
    
    print(f"\n{'='*70}")
    print("FINAL SUMMARY WITH EMAIL CONFIRMATION")
    print(f"{'='*70}\n")
    
    total = len(results)
    subscribed = sum(1 for r in results if r.get("subscription_success"))
    fully_confirmed = sum(1 for r in results if r.get("confirmation_result", {}).get("confirmation_success"))
    email_found = sum(1 for r in results if r.get("confirmation_result", {}).get("email_found"))
    failed = sum(1 for r in results if not r.get("subscription_success"))
    total_time = sum(r.get('duration_seconds', 0) for r in results)
    
    print(f"Total sites processed: {total}")
    print(f"✓ Subscribed: {subscribed} ({subscribed/total*100:.1f}%)")
    print(f"✓✓ Fully confirmed: {fully_confirmed} ({fully_confirmed/total*100:.1f}%)")
    print(f"📧 Email received: {email_found} ({email_found/total*100:.1f}%)")
    print(f"✗ Failed: {failed} ({failed/total*100:.1f}%)")
    print(f"⏱ Total time: {total_time/60:.2f} minutes")
    print(f"⏱ Average time: {total_time/total:.2f}s per site\n")
    
    print(f"{'URL':<45} {'Subscription':<15} {'Email':<10} {'Confirmed':<12} {'Time':<8}")
    print(f"{'-'*90}")
    
    for r in results:
        url_short = r['url'][:42] + '...' if len(r['url']) > 45 else r['url']
        
        # Subscription status
        if r.get("subscription_success"):
            sub_status = "✓ SUCCESS"
        else:
            sub_status = "✗ FAILED"
        
        # Email status
        conf_result = r.get("confirmation_result", {})
        if conf_result.get("email_found"):
            email_status = "✓ YES"
        elif r.get("needs_email_confirmation") == "YES":
            email_status = "✗ NO"
        else:
            email_status = "- N/A"
        
        # Confirmation status
        if conf_result.get("confirmation_success"):
            conf_status = "✓✓ YES"
        elif conf_result.get("email_found"):
            conf_status = "✗ NO"
        elif r.get("needs_email_confirmation") == "YES":
            conf_status = "⏳ PENDING"
        else:
            conf_status = "- N/A"
        
        time_str = f"{r.get('duration_seconds', 0):.1f}s"
        
        print(f"{url_short:<45} {sub_status:<15} {email_status:<10} {conf_status:<12} {time_str:<8}")
    
    # Detailed results section
    print(f"\n{'='*70}")
    print("DETAILED RESULTS")
    print(f"{'='*70}\n")
    
    for i, r in enumerate(results, 1):
        print(f"\n{'='*70}")
        print(f"[{i}] {r['url']}")
        print(f"{'='*70}")
        print(f"Duration: {r.get('duration_seconds', 0):.2f}s")
        print(f"Timestamp: {r.get('timestamp', 'N/A')}")
        
        # Subscription phase
        print(f"\n--- PHASE 1: SUBSCRIPTION ---")
        if r.get("subscription_success"):
            print(f"Status: ✓ SUCCESS")
            print(f"Needs Email Confirmation: {r.get('needs_email_confirmation', 'UNKNOWN')}")
        else:
            print(f"Status: ✗ FAILED")
            print(f"Error: {r.get('error', 'Unknown error')}")
        
        if r.get("result"):
            print(f"\nSubscription Result:")
            # Truncate long results
            result_text = r["result"]
            if len(result_text) > 500:
                result_text = result_text[:500] + "... (truncated)"
            print(f"{result_text}")
        
        # Email confirmation phase
        conf_result = r.get("confirmation_result")
        if conf_result:
            print(f"\n--- PHASE 2: EMAIL CONFIRMATION ---")
            
            if conf_result.get("email_found"):
                print(f"Email Found: ✓ YES")
                print(f"Email Subject: {conf_result.get('email_subject', 'N/A')}")
                
                if conf_result.get("confirmation_attempted"):
                    print(f"Confirmation Attempted: ✓ YES")
                    
                    if conf_result.get("confirmation_success"):
                        print(f"Confirmation Status: ✓✓ SUCCESS")
                        print(f"Confirmation Link: {conf_result.get('confirmation_link', 'N/A')}")
                        if conf_result.get("confirmation_result"):
                            print(f"\nConfirmation Result:")
                            conf_text = conf_result["confirmation_result"]
                            if len(conf_text) > 300:
                                conf_text = conf_text[:300] + "... (truncated)"
                            print(f"{conf_text}")
                    else:
                        print(f"Confirmation Status: ✗ FAILED")
                        print(f"Error: {conf_result.get('error', 'Unknown error')}")
                else:
                    print(f"Confirmation Attempted: ✗ NO")
                    print(f"Reason: {conf_result.get('error', 'No confirmation links found')}")
            else:
                print(f"Email Found: ✗ NO")
                print(f"Error: {conf_result.get('error', 'Email not received within timeout')}")
        elif r.get("needs_email_confirmation") in ["YES", "MAYBE"]:
            print(f"\n--- PHASE 2: EMAIL CONFIRMATION ---")
            print(f"Status: ⏳ SKIPPED (confirmation phase not executed)")
        
        print(f"\n{'-'*70}")
    
    # Summary by category
    print(f"\n{'='*70}")
    print("SUMMARY BY CATEGORY")
    print(f"{'='*70}\n")
    
    # Fully successful (subscribed + confirmed)
    fully_successful = [r for r in results if r.get("subscription_success") and 
                       r.get("confirmation_result", {}).get("confirmation_success")]
    if fully_successful:
        print(f"✓✓ FULLY CONFIRMED ({len(fully_successful)} sites):")
        for r in fully_successful:
            print(f"   - {r['url']}")
        print()
    
    # Subscribed but not confirmed
    subscribed_only = [r for r in results if r.get("subscription_success") and 
                      not r.get("confirmation_result", {}).get("confirmation_success") and
                      r.get("needs_email_confirmation") in ["YES", "MAYBE", "UNKNOWN"]]
    if subscribed_only:
        print(f"✓ SUBSCRIBED (awaiting confirmation) ({len(subscribed_only)} sites):")
        for r in subscribed_only:
            conf = r.get("confirmation_result", {})
            reason = "Email not found" if not conf.get("email_found") else "Confirmation link failed"
            print(f"   - {r['url']} ({reason})")
        print()
    
    # Subscribed, no confirmation needed
    no_conf_needed = [r for r in results if r.get("subscription_success") and 
                     r.get("needs_email_confirmation") == "NO"]
    if no_conf_needed:
        print(f"✓ COMPLETE (no confirmation needed) ({len(no_conf_needed)} sites):")
        for r in no_conf_needed:
            print(f"   - {r['url']}")
        print()
    
    # Failed subscriptions
    failed_subs = [r for r in results if not r.get("subscription_success")]
    if failed_subs:
        print(f"✗ FAILED SUBSCRIPTIONS ({len(failed_subs)} sites):")
        for r in failed_subs:
            error = r.get("error", "Unknown error")
            if len(error) > 100:
                error = error[:100] + "..."
            print(f"   - {r['url']}: {error}")
        print()
    
    # Action items
    print(f"\n{'='*70}")
    print("📋 ACTION ITEMS")
    print(f"{'='*70}\n")
    
    need_manual_check = [r for r in subscribed_only if not r.get("confirmation_result", {}).get("email_found")]
    if need_manual_check:
        print(f"⚠️  CHECK EMAIL MANUALLY ({len(need_manual_check)} sites):")
        print("    These sites claim to have sent confirmation email but we didn't receive it.")
        for r in need_manual_check:
            print(f"    - {r['url']}")
        print()
    
    need_retry = [r for r in subscribed_only if r.get("confirmation_result", {}).get("email_found") and 
                 not r.get("confirmation_result", {}).get("confirmation_success")]
    if need_retry:
        print(f"🔄 RETRY CONFIRMATION ({len(need_retry)} sites):")
        print("    Email received but confirmation link failed. Try again later.")
        for r in need_retry:
            print(f"    - {r['url']}")
        print()
    
    if failed_subs:
        print(f"🔧 FIX AND RETRY ({len(failed_subs)} sites):")
        print("    Subscription failed. Need to investigate and fix issues.")
        for r in failed_subs:
            print(f"    - {r['url']}")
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
    
    parser.add_argument('--email', required=True, help='Gmail address')
    parser.add_argument('--password', required=True, help='Gmail App Password (16 chars)')
    parser.add_argument('--sites', nargs='+', help='Specific URLs (default: all)')
    parser.add_argument('--headless', action='store_true', help='Headless browser')
    parser.add_argument('--delay', type=int, default=5, help='Delay between sites (default: 5s)')
    parser.add_argument('--confirm-wait', type=int, default=120, help='Wait for confirmation email (default: 120s)')
    parser.add_argument('--output', help='Output JSON file')
    
    args = parser.parse_args()
    
    sites_to_process = args.sites if args.sites else TARGET_SITES
    
    await process_all_sites_with_confirmation(
        sites=sites_to_process,
        email=args.email,
        gmail_password=args.password,
        headless=args.headless,
        delay_between=args.delay,
        confirm_wait=args.confirm_wait,
        output_file=args.output
    )


if __name__ == '__main__':
    asyncio.run(main())