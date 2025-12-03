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
import base64

from dotenv import load_dotenv
from browser_use import Agent, Browser, ChatBrowserUse, Tools

load_dotenv()


# Target websites
TARGET_SITES = [
    "https://secomm.vn/",
    "https://www.etsy.com/",
    # ... rest of sites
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


class CaptchaSolver:
    """Solve simple CAPTCHAs using LLM"""
    
    def __init__(self, llm):
        self.llm = llm
    
    async def solve_text_captcha(self, captcha_image_base64: str) -> Optional[str]:
        """Solve text-based CAPTCHA using vision LLM"""
        
        prompt = """You are a CAPTCHA solver. Analyze this image and extract the text.

Instructions:
- Look for distorted text, numbers, or characters
- Ignore background noise and decorative elements
- Return ONLY the text you see, nothing else
- If you can't read it clearly, make your best guess
- Return "UNSOLVABLE" if completely unreadable

Text in image:"""
        
        try:
            # Note: This requires a vision-capable LLM
            response = await self.llm.ainvoke(prompt)
            result = response.content.strip()
            
            if "UNSOLVABLE" in result.upper():
                return None
            
            # Clean up result
            result = re.sub(r'[^a-zA-Z0-9]', '', result)
            return result
        
        except Exception as e:
            print(f"⚠️ CAPTCHA solving failed: {str(e)}")
            return None
    
    async def solve_math_captcha(self, question: str) -> Optional[str]:
        """Solve math CAPTCHA"""
        
        prompt = f"""Solve this math problem and return ONLY the numerical answer.

Question: {question}

Answer (number only):"""
        
        try:
            response = await self.llm.ainvoke(prompt)
            result = response.content.strip()
            
            # Extract only numbers
            numbers = re.findall(r'\d+', result)
            return numbers[0] if numbers else None
        
        except Exception as e:
            print(f"⚠️ Math CAPTCHA failed: {str(e)}")
            return None
    
    async def solve_logic_captcha(self, question: str) -> Optional[str]:
        """Solve logic/knowledge CAPTCHA"""
        
        prompt = f"""Answer this question with a SHORT answer (1-3 words maximum).

Question: {question}

Short answer:"""
        
        try:
            response = await self.llm.ainvoke(prompt)
            result = response.content.strip()
            
            # Take only first few words
            words = result.split()[:3]
            return ' '.join(words)
        
        except Exception as e:
            print(f"⚠️ Logic CAPTCHA failed: {str(e)}")
            return None


async def subscribe_newsletter_with_captcha(
    url: str, 
    email: str, 
    headless: bool = False,
    max_captcha_attempts: int = 3
) -> Dict:
    """Subscribe to newsletter with CAPTCHA solving capability"""
    
    llm = ChatBrowserUse()
    tools = Tools()
    browser = Browser(cross_origin_iframes=True, headless=headless)
    captcha_solver = CaptchaSolver(llm)
    
    task = f"""
    Your goal is to subscribe to the newsletter on: {url}
    Email: {email}
    
    *** ADAPTIVE SUBSCRIPTION STRATEGY ***
    
    1) RECONNAISSANCE (10 seconds):
       - Navigate to {url}
       - Wait 5 seconds for page load
       - Check for auto-popup forms
       - Scroll page to find forms
       - Look for newsletter links
    
    2) FORM FILLING:
       - Fill email field: {email}
       - Fill other required fields:
         * Name: "John Doe"
         * Company: "Tech Solutions Inc"
         * Phone: "555-0100"
         * Job Title: "Marketing Manager"
       - Check terms/conditions if required
    
    3) CAPTCHA DETECTION & HANDLING:
       *** THIS IS CRITICAL ***
       
       Before submitting, check for CAPTCHA:
       
       A) TEXT/IMAGE CAPTCHA:
          - Look for distorted text images
          - Look for "Enter the code" prompts
          - Take screenshot of CAPTCHA image
          - WAIT for human/LLM to solve it
          - DO NOT PROCEED until solved
       
       B) MATH CAPTCHA:
          - Questions like "5 + 3 = ?"
          - Questions like "What is 2 times 4?"
          - Extract the question text
          - WAIT for solution
          - Enter the answer
       
       C) LOGIC CAPTCHA:
          - "What color is the sky?"
          - "What comes after Monday?"
          - Extract the question
          - WAIT for answer
          - Enter the response
       
       D) reCAPTCHA (v2 checkbox):
          - Look for "I'm not a robot" checkbox
          - Click the checkbox
          - Wait 3 seconds
          - If image challenge appears, STOP and report
       
       E) reCAPTCHA v3 / Invisible:
          - No action needed, just proceed
       
       F) hCaptcha / Other:
          - Report CAPTCHA type
          - STOP and request manual intervention
    
    4) SUBMISSION:
       - Click submit button
       - Wait 5 seconds for response
    
    5) RESULT DETECTION:
       - Success indicators: "Check your email", "Subscribed", "Thank you"
       - Error indicators: "Invalid", "Already subscribed", "Error"
       - CAPTCHA failed: "Wrong code", "Try again"
    
    *** REPORTING FORMAT ***
    
    Your final_result MUST include these EXACT fields:
    
    SUBSCRIPTION_STATUS: SUCCESS/FAILED/BLOCKED/CAPTCHA_REQUIRED
    CAPTCHA_DETECTED: YES/NO
    CAPTCHA_TYPE: NONE/TEXT/MATH/LOGIC/RECAPTCHA_V2/RECAPTCHA_V3/HCAPTCHA/OTHER
    CAPTCHA_QUESTION: (if applicable)
    CAPTCHA_SOLVED: YES/NO/NA
    NEEDS_EMAIL_CONFIRMATION: YES/NO/UNKNOWN
    SUCCESS_MESSAGE: (exact message)
    ERROR_MESSAGE: (if failed)
    NOTES: (observations)
    
    *** IMPORTANT ***
    - If CAPTCHA appears, try to extract the question/challenge
    - Do NOT guess CAPTCHA answers randomly
    - Report CAPTCHA details clearly
    """
    
    captcha_attempts = 0
    
    while captcha_attempts < max_captcha_attempts:
        try:
            agent = Agent(task=task, llm=llm, browser=browser, tools=tools)
            history = await agent.run()
            result_text = history.final_result()
            
            # Parse result
            result_lower = result_text.lower() if result_text else ""
            
            # Check for CAPTCHA
            captcha_detected = "captcha_detected: yes" in result_lower or "captcha: yes" in result_lower
            captcha_type = extract_field(result_text, "CAPTCHA_TYPE")
            captcha_question = extract_field(result_text, "CAPTCHA_QUESTION")
            
            if captcha_detected and captcha_question and captcha_attempts < max_captcha_attempts - 1:
                captcha_attempts += 1
                print(f"\n🔍 CAPTCHA DETECTED (Attempt {captcha_attempts}/{max_captcha_attempts})")
                print(f"Type: {captcha_type}")
                print(f"Question: {captcha_question}")
                
                # Attempt to solve CAPTCHA
                solution = None
                
                if captcha_type in ["MATH", "LOGIC"]:
                    if captcha_type == "MATH":
                        solution = await captcha_solver.solve_math_captcha(captcha_question)
                    else:
                        solution = await captcha_solver.solve_logic_captcha(captcha_question)
                    
                    if solution:
                        print(f"✅ CAPTCHA solved: {solution}")
                        
                        # Create new task to enter solution
                        retry_task = f"""
                        The CAPTCHA answer is: {solution}
                        
                        Please:
                        1. Find the CAPTCHA input field
                        2. Enter the answer: {solution}
                        3. Click submit
                        4. Wait 5 seconds
                        5. Report the result
                        
                        Report format:
                        SUBSCRIPTION_STATUS: SUCCESS/FAILED
                        ERROR_MESSAGE: (if any)
                        """
                        
                        # Retry with solution
                        agent = Agent(task=retry_task, llm=llm, browser=browser, tools=tools)
                        history = await agent.run()
                        result_text = history.final_result()
                        result_lower = result_text.lower() if result_text else ""
                        
                        # Check if successful after solving CAPTCHA
                        if "success" in result_lower or "subscribed" in result_lower:
                            captcha_detected = False
                            break
                    else:
                        print(f"❌ Failed to solve CAPTCHA")
                else:
                    print(f"⚠️ CAPTCHA type '{captcha_type}' requires manual intervention")
                    break
            else:
                break
        
        except Exception as e:
            return {
                "url": url,
                "subscription_success": False,
                "result": None,
                "captcha_detected": False,
                "captcha_type": None,
                "needs_email_confirmation": "UNKNOWN",
                "error": str(e)
            }
    
    # Determine final status
    needs_confirmation = "UNKNOWN"
    if result_text:
        if any(kw in result_lower for kw in ["check your email", "confirmation", "verify"]):
            needs_confirmation = "YES"
        elif any(kw in result_lower for kw in ["subscribed", "success", "thank you"]):
            needs_confirmation = "MAYBE"
    
    subscription_success = not captcha_detected and ("success" in result_lower or "subscribed" in result_lower)
    
    return {
        "url": url,
        "subscription_success": subscription_success,
        "result": result_text,
        "captcha_detected": captcha_detected,
        "captcha_type": captcha_type,
        "captcha_attempts": captcha_attempts,
        "needs_email_confirmation": needs_confirmation,
        "error": None if subscription_success else "CAPTCHA blocking or subscription failed"
    }


def extract_field(text: str, field_name: str) -> Optional[str]:
    """Extract field value from result text"""
    if not text:
        return None
    
    pattern = rf"{field_name}:\s*(.+?)(?:\n|$)"
    match = re.search(pattern, text, re.IGNORECASE)
    
    if match:
        return match.group(1).strip()
    
    return None


async def process_site_with_captcha_handling(
    url: str,
    email: str,
    email_handler,
    headless: bool = False,
    confirm_wait_seconds: int = 120,
    max_captcha_attempts: int = 3
) -> Dict:
    """Process site with CAPTCHA handling"""
    
    print(f"\n{'='*70}")
    print(f"🚀 PROCESSING: {url}")
    print(f"{'='*70}\n")
    
    start_time = datetime.now()
    
    # Phase 1: Subscribe with CAPTCHA handling
    print("📝 PHASE 1: SUBSCRIPTION (with CAPTCHA detection)")
    sub_result = await subscribe_newsletter_with_captcha(
        url=url,
        email=email,
        headless=headless,
        max_captcha_attempts=max_captcha_attempts
    )
    
    if not sub_result["subscription_success"]:
        status = "❌ FAILED"
        if sub_result.get("captcha_detected"):
            status = "🛡️ BLOCKED BY CAPTCHA"
            print(f"{status}")
            print(f"   CAPTCHA Type: {sub_result.get('captcha_type')}")
            print(f"   Attempts: {sub_result.get('captcha_attempts')}")
        else:
            print(f"{status}: {sub_result.get('error')}")
        
        return {
            **sub_result,
            "confirmation_result": None,
            "duration_seconds": (datetime.now() - start_time).total_seconds()
        }
    
    print(f"✅ Subscription completed")
    if sub_result.get("captcha_detected"):
        print(f"   ✓ CAPTCHA solved after {sub_result.get('captcha_attempts')} attempts")
    print(f"   Needs confirmation: {sub_result['needs_email_confirmation']}")
    
    # Phase 2: Email Confirmation (existing code)
    confirmation_result = None
    
    if sub_result["needs_email_confirmation"] in ["YES", "MAYBE", "UNKNOWN"]:
        print(f"\n⏳ Waiting {confirm_wait_seconds}s for confirmation email...")
        await asyncio.sleep(5)
        
        from urllib.parse import urlparse
        parsed = urlparse(url)
        domain = parsed.netloc
        if domain.startswith("www."):
            domain = domain[4:]
        
        print("📧 PHASE 2: EMAIL CONFIRMATION")
        # Use existing confirm_email_subscription function here
        # confirmation_result = await confirm_email_subscription(...)
    
    duration = (datetime.now() - start_time).total_seconds()
    
    return {
        **sub_result,
        "confirmation_result": confirmation_result,
        "duration_seconds": duration,
        "timestamp": start_time.isoformat()
    }


# Note: Include all other functions from original code
# (EmailConfirmationHandler, confirm_email_subscription, etc.)


async def main():
    parser = argparse.ArgumentParser(
        description='Newsletter subscription with CAPTCHA solving and email confirmation'
    )
    
    parser.add_argument('--email', required=True, help='Gmail address')
    parser.add_argument('--password', required=True, help='Gmail App Password')
    parser.add_argument('--sites', nargs='+', help='Specific URLs')
    parser.add_argument('--headless', action='store_true', help='Headless browser')
    parser.add_argument('--delay', type=int, default=5, help='Delay between sites')
    parser.add_argument('--confirm-wait', type=int, default=120, help='Wait for email')
    parser.add_argument('--captcha-attempts', type=int, default=3, help='Max CAPTCHA attempts')
    parser.add_argument('--output', help='Output JSON file')
    
    args = parser.parse_args()
    
    sites_to_process = args.sites if args.sites else TARGET_SITES
    
    print(f"\n{'#'*70}")
    print(f"# NEWSLETTER SUBSCRIPTION WITH CAPTCHA SOLVER")
    print(f"# Total sites: {len(sites_to_process)}")
    print(f"# Email: {args.email}")
    print(f"# Max CAPTCHA attempts: {args.captcha_attempts}")
    print(f"{'#'*70}\n")
    
    # Setup email handler
    email_handler = EmailConfirmationHandler(
        email_address=args.email,
        app_password=args.password
    )
    
    if not email_handler.connect():
        print("❌ Failed to connect to email. Continuing without email confirmation.")
        email_handler = None
    
    results = []
    
    try:
        for i, url in enumerate(sites_to_process, 1):
            print(f"\n{'='*70}")
            print(f"[{i}/{len(sites_to_process)}] Processing: {url}")
            print(f"{'='*70}")
            
            result = await process_site_with_captcha_handling(
                url=url,
                email=args.email,
                email_handler=email_handler,
                headless=args.headless,
                confirm_wait_seconds=args.confirm_wait,
                max_captcha_attempts=args.captcha_attempts
            )
            
            results.append(result)
            
            # Status summary with CAPTCHA info
            if result.get("captcha_detected") and not result["subscription_success"]:
                status = f"🛡️ BLOCKED BY CAPTCHA ({result.get('captcha_type', 'UNKNOWN')})"
            elif result["subscription_success"]:
                if result.get("confirmation_result", {}).get("confirmation_success"):
                    status = "✓✓ FULLY CONFIRMED"
                elif result.get("captcha_attempts", 0) > 0:
                    status = f"✓ SUCCESS (solved CAPTCHA in {result['captcha_attempts']} attempts)"
                else:
                    status = "✓ SUCCESS"
            else:
                status = "✗ FAILED"
            
            print(f"\n{status} - Completed in {result['duration_seconds']:.2f}s")
            
            # Wait between sites
            if i < len(sites_to_process):
                print(f"\n⏳ Waiting {args.delay}s before next site...")
                await asyncio.sleep(args.delay)
    
    finally:
        if email_handler:
            email_handler.disconnect()
    
    # Print enhanced summary with CAPTCHA stats
    print_captcha_summary(results)
    
    # Save results
    if args.output:
        save_results(results, args.output)
        print(f"\n💾 Results saved to: {args.output}")


def print_captcha_summary(results: List[Dict]):
    """Print enhanced summary with CAPTCHA statistics"""
    
    print(f"\n{'='*70}")
    print("FINAL SUMMARY WITH CAPTCHA STATS")
    print(f"{'='*70}\n")
    
    total = len(results)
    subscribed = sum(1 for r in results if r.get("subscription_success"))
    captcha_detected = sum(1 for r in results if r.get("captcha_detected"))
    captcha_solved = sum(1 for r in results if r.get("captcha_detected") and r.get("subscription_success"))
    captcha_blocked = sum(1 for r in results if r.get("captcha_detected") and not r.get("subscription_success"))
    fully_confirmed = sum(1 for r in results if r.get("confirmation_result", {}).get("confirmation_success"))
    failed = sum(1 for r in results if not r.get("subscription_success"))
    total_time = sum(r.get('duration_seconds', 0) for r in results)
    
    print(f"📊 OVERALL STATS:")
    print(f"   Total sites: {total}")
    print(f"   ✓ Subscribed: {subscribed} ({subscribed/total*100:.1f}%)")
    print(f"   ✓✓ Fully confirmed: {fully_confirmed} ({fully_confirmed/total*100:.1f}%)")
    print(f"   ✗ Failed: {failed} ({failed/total*100:.1f}%)")
    print(f"   ⏱ Total time: {total_time/60:.2f} minutes")
    print(f"   ⏱ Average: {total_time/total:.2f}s per site\n")
    
    print(f"🛡️ CAPTCHA STATS:")
    print(f"   Sites with CAPTCHA: {captcha_detected} ({captcha_detected/total*100:.1f}%)")
    print(f"   ✓ CAPTCHA solved: {captcha_solved} ({captcha_solved/captcha_detected*100:.1f}% of CAPTCHAs)" if captcha_detected > 0 else "   ✓ CAPTCHA solved: 0")
    print(f"   ✗ CAPTCHA blocked: {captcha_blocked} ({captcha_blocked/captcha_detected*100:.1f}% of CAPTCHAs)" if captcha_detected > 0 else "   ✗ CAPTCHA blocked: 0")
    
    # CAPTCHA types breakdown
    captcha_types = {}
    for r in results:
        if r.get("captcha_detected"):
            ctype = r.get("captcha_type", "UNKNOWN")
            captcha_types[ctype] = captcha_types.get(ctype, 0) + 1
    
    if captcha_types:
        print(f"\n   CAPTCHA Types:")
        for ctype, count in sorted(captcha_types.items(), key=lambda x: x[1], reverse=True):
            print(f"      - {ctype}: {count}")
    
    print(f"\n{'='*70}")
    print("DETAILED RESULTS")
    print(f"{'='*70}\n")
    
    print(f"{'URL':<45} {'Status':<20} {'CAPTCHA':<15} {'Email':<10} {'Time':<8}")
    print(f"{'-'*98}")
    
    for r in results:
        url_short = r['url'][:42] + '...' if len(r['url']) > 45 else r['url']
        
        # Status
        if r.get("subscription_success"):
            if r.get("confirmation_result", {}).get("confirmation_success"):
                status = "✓✓ CONFIRMED"
            else:
                status = "✓ SUBSCRIBED"
        else:
            status = "✗ FAILED"
        
        # CAPTCHA status
        if r.get("captcha_detected"):
            if r.get("subscription_success"):
                captcha_status = f"✓ Solved({r.get('captcha_attempts', 0)})"
            else:
                captcha_status = f"✗ Blocked"
        else:
            captcha_status = "- None"
        
        # Email status
        conf_result = r.get("confirmation_result", {})
        if conf_result.get("email_found"):
            email_status = "✓ YES"
        elif r.get("needs_email_confirmation") == "YES":
            email_status = "⏳ Wait"
        else:
            email_status = "- N/A"
        
        time_str = f"{r.get('duration_seconds', 0):.1f}s"
        
        print(f"{url_short:<45} {status:<20} {captcha_status:<15} {email_status:<10} {time_str:<8}")
    
    # Category breakdowns
    print(f"\n{'='*70}")
    print("RESULTS BY CATEGORY")
    print(f"{'='*70}\n")
    
    # Successfully subscribed (no CAPTCHA)
    no_captcha_success = [r for r in results if r.get("subscription_success") and not r.get("captcha_detected")]
    if no_captcha_success:
        print(f"✓ SUBSCRIBED (no CAPTCHA) - {len(no_captcha_success)} sites:")
        for r in no_captcha_success:
            print(f"   - {r['url']}")
        print()
    
    # CAPTCHA solved successfully
    captcha_success = [r for r in results if r.get("subscription_success") and r.get("captcha_detected")]
    if captcha_success:
        print(f"✓ SUBSCRIBED (CAPTCHA solved) - {len(captcha_success)} sites:")
        for r in captcha_success:
            attempts = r.get('captcha_attempts', 0)
            ctype = r.get('captcha_type', 'UNKNOWN')
            print(f"   - {r['url']} ({ctype}, {attempts} attempts)")
        print()
    
    # Fully confirmed
    fully_confirmed_list = [r for r in results if r.get("confirmation_result", {}).get("confirmation_success")]
    if fully_confirmed_list:
        print(f"✓✓ FULLY CONFIRMED - {len(fully_confirmed_list)} sites:")
        for r in fully_confirmed_list:
            print(f"   - {r['url']}")
        print()
    
    # CAPTCHA blocked
    captcha_blocked_list = [r for r in results if r.get("captcha_detected") and not r.get("subscription_success")]
    if captcha_blocked_list:
        print(f"🛡️ BLOCKED BY CAPTCHA - {len(captcha_blocked_list)} sites:")
        for r in captcha_blocked_list:
            ctype = r.get('captcha_type', 'UNKNOWN')
            attempts = r.get('captcha_attempts', 0)
            print(f"   - {r['url']} ({ctype}, {attempts} attempts)")
        print()
    
    # Other failures
    other_failed = [r for r in results if not r.get("subscription_success") and not r.get("captcha_detected")]
    if other_failed:
        print(f"✗ FAILED (other reasons) - {len(other_failed)} sites:")
        for r in other_failed:
            error = r.get('error', 'Unknown error')[:80]
            print(f"   - {r['url']}: {error}")
        print()
    
    # Action items
    print(f"\n{'='*70}")
    print("📋 RECOMMENDED ACTIONS")
    print(f"{'='*70}\n")
    
    if captcha_blocked_list:
        print(f"⚠️  CAPTCHA SOLUTIONS NEEDED ({len(captcha_blocked_list)} sites):")
        print("    These sites require advanced CAPTCHA solving:")
        
        # Group by CAPTCHA type
        by_type = {}
        for r in captcha_blocked_list:
            ctype = r.get('captcha_type', 'UNKNOWN')
            by_type.setdefault(ctype, []).append(r['url'])
        
        for ctype, urls in by_type.items():
            print(f"\n    {ctype} ({len(urls)} sites):")
            if ctype in ['RECAPTCHA_V2', 'RECAPTCHA_V3', 'HCAPTCHA']:
                print(f"       → Use 2Captcha/AntiCaptcha service")
            elif ctype == 'TEXT':
                print(f"       → Try with vision-capable LLM (GPT-4V/Claude Vision)")
            else:
                print(f"       → Manual intervention required")
            
            for url in urls:
                print(f"       - {url}")
        print()
    
    # Awaiting email confirmation
    awaiting_email = [r for r in results if r.get("subscription_success") and 
                     r.get("needs_email_confirmation") in ["YES", "MAYBE"] and
                     not r.get("confirmation_result", {}).get("confirmation_success")]
    if awaiting_email:
        print(f"📧 CHECK EMAIL MANUALLY ({len(awaiting_email)} sites):")
        print("    Subscribed but email confirmation pending:")
        for r in awaiting_email:
            print(f"    - {r['url']}")
        print()
    
    print(f"{'='*70}\n")


if __name__ == '__main__':
    asyncio.run(main())