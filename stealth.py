import argparse
import asyncio
import os

from dotenv import load_dotenv

from browser_use import Agent, Browser, ChatBrowserUse, Tools
from playwright.async_api import async_playwright


load_dotenv()


async def subscribe_secomm_newsletter(email: str):
    """
    Automatically subscribe to SECOMM newsletter with the provided email.
    
    Args:
        email: Email address to subscribe
    """

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox',
                '--disable-setuid-sandbox',
            ]
        )
        
        context = await browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        
        # Remove automation indicators
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)
    
    llm = ChatBrowserUse()
    
    tools = Tools()
    
    browser = Browser(
        cross_origin_iframes=True,
        headless=False
    )
    
    task = f"""
    - Your goal is to find and fill out the newsletter subscription form on the IoT News website.
    - Navigate to https://newsletter.iotforall.com/
    - Follow these instructions carefully:
        1) Scroll through the page to locate the newsletter subscription form.
           - Look for text like "Subscribe", "Newsletter", "Đăng ký nhận tin", or email input fields
           - The form might be in the footer, sidebar, or as a popup
        
        2) Once you find the newsletter subscription form:
           - Use input_text action to fill in the email field with: {email}
        
        3) Submit the form:
           - Use click action to click the submit/subscribe button
           - Look for buttons with text like "Subscribe", "Submit", "Đăng ký", "Gửi"
        
        4) Verify submission:
           - Wait for confirmation message or success notification
           - Look for text like "Success", "Thank you", "Cảm ơn", "Đăng ký thành công"
        
        5) Use the done action once you have confirmed the subscription is complete
    
    *** IMPORTANT ***:
        - If any popup appears, handle it appropriately (close or interact as needed)
        - If there are multiple email input fields, choose the one clearly related to newsletter subscription
        - Make sure to actually click the submit button, don't just fill the form
        - At the end of the task, structure your final_result as a human-readable summary including:
          1) Whether the subscription was successful
          2) Any confirmation messages received
          3) All actions performed on the page
    """
    
    agent = Agent(
        task=task,
        llm=llm,
        browser=browser,
        tools=tools,
    )
    
    history = await agent.run()
    
    return history.final_result()


async def main(email: str):
    """
    Main function to run the newsletter subscription automation.
    
    Args:
        email: Email address to subscribe
    """
    print(f"Starting newsletter subscription for email: {email}")
    
    results = await subscribe_secomm_newsletter(email)
    
    print("\n=== Subscription Results ===")
    print(results)
    print("=" * 50)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Subscribe to SECOMM newsletter automatically'
    )
    parser.add_argument(
        '--email',
        default='hieudv.tvf@gmail.com',
        help='Email address to subscribe (default: hieudv.tvf@gmail.com)'
    )
    
    args = parser.parse_args()
    
    asyncio.run(main(args.email))