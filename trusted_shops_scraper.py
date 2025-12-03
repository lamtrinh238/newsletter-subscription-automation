"""
TrustedShopsScraper - Dynamically scrape domains from trustedshops.de
"""
import asyncio
import re
from typing import List, Set, Optional
from urllib.parse import urlparse, urljoin
from browser_use import Agent, Browser, ChatBrowserUse, Tools
from bs4 import BeautifulSoup
import requests


class TrustedShopsScraper:
    """Scrape e-commerce domains from trustedshops.de"""
    
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.base_url = "https://www.trustedshops.de"
        self.scraped_domains = set()
    
    async def scrape_with_browser_use(self, max_domains: int = 50) -> List[str]:
        """
        Scrape domains using browser-use for JavaScript-heavy pages
        
        Args:
            max_domains: Maximum number of domains to scrape
            
        Returns:
            List of normalized URLs
        """
        print(f"🔍 Scraping domains from {self.base_url} using browser automation...")
        
        llm = ChatBrowserUse()
        tools = Tools()
        browser = Browser(cross_origin_iframes=True, headless=self.headless)
        
        task = f"""
        Navigate to https://www.trustedshops.de and scrape e-commerce shop domains.
        
        OBJECTIVE: Find and extract URLs of online shops/e-commerce websites listed on Trusted Shops.
        
        STRATEGY:
        1. Go to https://www.trustedshops.de
        2. Look for sections like:
           - "Shop Directory"
           - "Certified Shops"
           - "Trusted Shops Members"
           - Search/Browse shops functionality
        3. Navigate through shop listings
        4. Extract the actual shop URLs (not trustedshops.de URLs)
        5. Try to find at least {max_domains} unique shop domains
        
        EXTRACTION RULES:
        - Extract the main domain of each shop (e.g., "example.com")
        - Include https:// in the URL
        - Skip trustedshops.de internal URLs
        - Skip duplicate domains
        - Focus on e-commerce/online shop URLs
        
        OUTPUT FORMAT:
        Your final_result must be a list of URLs, one per line, like:
        https://www.shop1.com/
        https://www.shop2.de/
        https://www.shop3.com/
        
        Return ONLY the URLs, nothing else.
        If you can't find any shops, return "NO_SHOPS_FOUND"
        """
        
        try:
            agent = Agent(task=task, llm=llm, browser=browser, tools=tools)
            history = await agent.run()
            result_text = history.final_result()
            
            if not result_text or "NO_SHOPS_FOUND" in result_text:
                print("⚠️ No shops found via browser automation")
                return []
            
            # Extract URLs from result
            domains = self._extract_urls_from_text(result_text)
            domains = self._normalize_urls(domains)
            
            print(f"✓ Found {len(domains)} domains via browser automation")
            return domains[:max_domains]
        
        except Exception as e:
            print(f"❌ Browser automation scraping failed: {str(e)}")
            return []
    
    def scrape_with_requests(self, search_paths: List[str] = None) -> List[str]:
        """
        Scrape domains using requests (faster but may miss JS-rendered content)
        
        Args:
            search_paths: Specific paths to check on trustedshops.de
            
        Returns:
            List of normalized URLs
        """
        if search_paths is None:
            search_paths = [
                "/",
                "/de/shops",
                "/de/shop-verzeichnis",
                "/shops",
                "/certified-shops",
            ]
        
        print(f"🔍 Scraping domains from {self.base_url} using HTTP requests...")
        
        all_domains = set()
        
        for path in search_paths:
            url = urljoin(self.base_url, path)
            try:
                print(f"   Checking: {url}")
                response = requests.get(url, timeout=10, headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                })
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # Find all links
                    links = soup.find_all('a', href=True)
                    
                    for link in links:
                        href = link['href']
                        
                        # Skip internal trustedshops links
                        if 'trustedshops' in href:
                            continue
                        
                        # Extract external shop URLs
                        if href.startswith('http'):
                            domain = self._extract_domain(href)
                            if domain:
                                all_domains.add(domain)
                
            except Exception as e:
                print(f"   ⚠️ Failed to scrape {url}: {str(e)}")
                continue
        
        normalized = self._normalize_urls(list(all_domains))
        print(f"✓ Found {len(normalized)} domains via HTTP requests")
        return normalized
    
    def scrape_from_ratings_api(self, limit: int = 50) -> List[str]:
        """
        Try to scrape from Trusted Shops API/ratings pages
        
        Args:
            limit: Maximum number of domains to fetch
            
        Returns:
            List of normalized URLs
        """
        print("🔍 Attempting to scrape from Trusted Shops API...")
        
        # Trusted Shops may have public APIs or rating feeds
        # This is a placeholder for potential API endpoints
        api_endpoints = [
            f"{self.base_url}/api/v1/shops",
            f"{self.base_url}/api/shops/certified",
        ]
        
        domains = set()
        
        for endpoint in api_endpoints:
            try:
                response = requests.get(endpoint, timeout=10, headers={
                    'User-Agent': 'Mozilla/5.0',
                    'Accept': 'application/json'
                })
                
                if response.status_code == 200:
                    try:
                        data = response.json()
                        # Extract URLs from JSON structure
                        # This depends on actual API structure
                        if isinstance(data, list):
                            for item in data:
                                if isinstance(item, dict) and 'url' in item:
                                    domains.add(item['url'])
                    except:
                        pass
            except:
                continue
        
        if domains:
            normalized = self._normalize_urls(list(domains))
            print(f"✓ Found {len(normalized)} domains from API")
            return normalized[:limit]
        else:
            print("⚠️ No domains found from API endpoints")
            return []
    
    def scrape_from_sitemap(self) -> List[str]:
        """
        Try to extract shop URLs from sitemap.xml
        
        Returns:
            List of normalized URLs
        """
        print("🔍 Checking sitemap.xml...")
        
        sitemap_urls = [
            f"{self.base_url}/sitemap.xml",
            f"{self.base_url}/sitemap_index.xml",
        ]
        
        domains = set()
        
        for sitemap_url in sitemap_urls:
            try:
                response = requests.get(sitemap_url, timeout=10)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'xml')
                    
                    # Find all <loc> tags in sitemap
                    locs = soup.find_all('loc')
                    
                    for loc in locs:
                        url = loc.text.strip()
                        # Look for shop profile pages or external links
                        if 'shop' in url.lower() and 'trustedshops' not in url:
                            domain = self._extract_domain(url)
                            if domain:
                                domains.add(domain)
                    
                    if domains:
                        print(f"✓ Found {len(domains)} domains from sitemap")
                        break
            except Exception as e:
                continue
        
        return self._normalize_urls(list(domains))
    
    async def scrape_all(self, 
                        max_domains: int = 50, 
                        use_browser: bool = True,
                        use_requests: bool = True,
                        use_api: bool = True,
                        use_sitemap: bool = True) -> List[str]:
        """
        Comprehensive scraping using all available methods
        
        Args:
            max_domains: Maximum number of domains to return
            use_browser: Use browser automation
            use_requests: Use HTTP requests
            use_api: Try API endpoints
            use_sitemap: Check sitemap
            
        Returns:
            List of unique normalized URLs
        """
        all_domains = set()
        
        print(f"\n{'='*70}")
        print("🕷️  TRUSTED SHOPS DOMAIN SCRAPER")
        print(f"{'='*70}\n")
        
        # Method 1: Browser automation (most reliable for JS-heavy sites)
        if use_browser:
            try:
                browser_domains = await self.scrape_with_browser_use(max_domains)
                all_domains.update(browser_domains)
            except Exception as e:
                print(f"⚠️ Browser scraping error: {str(e)}")
        
        # Method 2: HTTP requests (faster)
        if use_requests and len(all_domains) < max_domains:
            try:
                request_domains = self.scrape_with_requests()
                all_domains.update(request_domains)
            except Exception as e:
                print(f"⚠️ Requests scraping error: {str(e)}")
        
        # Method 3: API endpoints
        if use_api and len(all_domains) < max_domains:
            try:
                api_domains = self.scrape_from_ratings_api(max_domains - len(all_domains))
                all_domains.update(api_domains)
            except Exception as e:
                print(f"⚠️ API scraping error: {str(e)}")
        
        # Method 4: Sitemap
        if use_sitemap and len(all_domains) < max_domains:
            try:
                sitemap_domains = self.scrape_from_sitemap()
                all_domains.update(sitemap_domains)
            except Exception as e:
                print(f"⚠️ Sitemap scraping error: {str(e)}")
        
        # Convert to list and limit
        final_domains = list(all_domains)[:max_domains]
        
        print(f"\n{'='*70}")
        print(f"✅ SCRAPING COMPLETE")
        print(f"   Total unique domains found: {len(final_domains)}")
        print(f"{'='*70}\n")
        
        return final_domains
    
    def _extract_domain(self, url: str) -> Optional[str]:
        """Extract clean domain from URL"""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc or parsed.path
            
            # Remove www.
            if domain.startswith('www.'):
                domain = domain[4:]
            
            # Filter out invalid domains
            if not domain or '.' not in domain:
                return None
            
            # Filter out common non-shop domains
            excluded = ['google', 'facebook', 'twitter', 'linkedin', 'instagram', 
                       'youtube', 'trustedshops', 'trustpilot']
            
            if any(ex in domain.lower() for ex in excluded):
                return None
            
            return domain
        except:
            return None
    
    def _normalize_urls(self, domains: List[str]) -> List[str]:
        """Normalize domains to full URLs with https://"""
        normalized = []
        
        for domain in domains:
            if not domain:
                continue
            
            # Already a full URL
            if domain.startswith('http'):
                normalized.append(domain if domain.endswith('/') else domain + '/')
            else:
                # Add https:// and trailing slash
                normalized.append(f"https://{domain}/" if not domain.endswith('/') else f"https://{domain}")
        
        return list(set(normalized))  # Remove duplicates
    
    def _extract_urls_from_text(self, text: str) -> List[str]:
        """Extract URLs from text using regex"""
        # Pattern to match URLs
        url_pattern = r'https?://[^\s<>"\']+|www\.[^\s<>"\']+'
        
        urls = re.findall(url_pattern, text)
        
        # Also try to extract domains without protocol
        domain_pattern = r'(?:[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}'
        domains = re.findall(domain_pattern, text)
        
        all_urls = urls + [f"https://{d}" for d in domains if not d.startswith('http')]
        
        return list(set(all_urls))


async def get_trusted_shops_domains(max_domains: int = 50, headless: bool = True) -> List[str]:
    """
    Convenience function to scrape domains from Trusted Shops
    
    Args:
        max_domains: Maximum number of domains to return
        headless: Run browser in headless mode
        
    Returns:
        List of shop URLs
    """
    scraper = TrustedShopsScraper(headless=headless)
    return await scraper.scrape_all(max_domains=max_domains)


if __name__ == '__main__':
    # Test the scraper
    async def test_scraper():
        print("Testing TrustedShopsScraper...\n")
        
        scraper = TrustedShopsScraper(headless=True)
        domains = await scraper.scrape_all(max_domains=20, use_browser=True)
        
        print("\n📋 Scraped Domains:")
        for i, domain in enumerate(domains, 1):
            print(f"   {i}. {domain}")
        
        print(f"\n✅ Total: {len(domains)} domains")
    
    asyncio.run(test_scraper())
