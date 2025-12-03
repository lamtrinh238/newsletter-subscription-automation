"""
Test script for TrustedShopsScraper integration
"""
import asyncio
from trusted_shops_scraper import TrustedShopsScraper, get_trusted_shops_domains


async def test_quick_scrape():
    """Test the quick scraping function"""
    print("="*70)
    print("TEST 1: Quick Scrape (get_trusted_shops_domains)")
    print("="*70)
    
    domains = await get_trusted_shops_domains(max_domains=10, headless=True)
    
    print(f"\n✅ Result: Found {len(domains)} domains\n")
    for i, domain in enumerate(domains, 1):
        print(f"   {i}. {domain}")
    
    return domains


async def test_detailed_scrape():
    """Test detailed scraping with all methods"""
    print("\n" + "="*70)
    print("TEST 2: Detailed Scrape (All Methods)")
    print("="*70)
    
    scraper = TrustedShopsScraper(headless=True)
    
    # Test browser automation
    print("\n🔍 Testing Browser Automation...")
    browser_domains = await scraper.scrape_with_browser_use(max_domains=5)
    print(f"   Found: {len(browser_domains)} domains")
    
    # Test HTTP requests
    print("\n🔍 Testing HTTP Requests...")
    request_domains = scraper.scrape_with_requests()
    print(f"   Found: {len(request_domains)} domains")
    
    # Test sitemap
    print("\n🔍 Testing Sitemap...")
    sitemap_domains = scraper.scrape_from_sitemap()
    print(f"   Found: {len(sitemap_domains)} domains")
    
    # Combine all
    print("\n🔍 Combining all methods...")
    all_domains = await scraper.scrape_all(
        max_domains=15,
        use_browser=True,
        use_requests=True,
        use_sitemap=True
    )
    
    print(f"\n✅ Total unique domains: {len(all_domains)}\n")
    for i, domain in enumerate(all_domains, 1):
        print(f"   {i}. {domain}")
    
    return all_domains


async def test_url_normalization():
    """Test URL normalization"""
    print("\n" + "="*70)
    print("TEST 3: URL Normalization")
    print("="*70)
    
    scraper = TrustedShopsScraper()
    
    test_urls = [
        "example.com",
        "www.example.com",
        "https://example.com",
        "http://www.example.com/",
        "https://shop.example.de",
        "shop.example.de/",
    ]
    
    print("\n📝 Input URLs:")
    for url in test_urls:
        print(f"   - {url}")
    
    normalized = scraper._normalize_urls(test_urls)
    
    print("\n✅ Normalized URLs:")
    for url in normalized:
        print(f"   - {url}")
    
    return normalized


async def main():
    """Run all tests"""
    print("\n" + "#"*70)
    print("# TRUSTEDSHOPS SCRAPER - INTEGRATION TESTS")
    print("#"*70 + "\n")
    
    try:
        # Test 1: Quick scrape
        quick_domains = await test_quick_scrape()
        
        # Test 2: Detailed scrape
        # detailed_domains = await test_detailed_scrape()
        
        # Test 3: URL normalization
        normalized = await test_url_normalization()
        
        print("\n" + "="*70)
        print("✅ ALL TESTS COMPLETED")
        print("="*70)
        
        if quick_domains:
            print(f"\n✓ Successfully scraped {len(quick_domains)} domains")
            print("✓ Ready to integrate with main.py")
            print("\n📖 Usage:")
            print("   python main.py --scrape-trustedshops --max-domains 50")
        else:
            print("\n⚠️ No domains scraped - check your configuration")
            print("   - Verify BROWSER_USE_API_KEY is set")
            print("   - Check internet connection")
            print("   - Try running without --headless")
    
    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    asyncio.run(main())
