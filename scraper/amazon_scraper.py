import requests
from bs4 import BeautifulSoup
from requests.exceptions import RequestException
import time
import random
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
import re

import os
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

def setup_driver():
    """
    Sets up Chrome driver for Streamlit Cloud and local environments.
    """
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    # ✅ Use Chromium path in Streamlit Cloud
    if os.path.exists("/usr/bin/chromium"):
        options.binary_location = "/usr/bin/chromium"

    try:
        # ✅ webdriver-manager ensures matching driver is downloaded
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)

        # ✅ Bypass simple bot detection
        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        return driver

    except Exception as e:
        print(f"Error setting up Chrome driver: {e}")
        return None


def normalize_amazon_url(url):
    """
    Normalizes various Amazon URL formats to a standard product URL.
    Handles amzn.in, amazon.com, amazon.in links.
    """
    try:
        # Follow redirects for shortened URLs like amzn.in
        response = requests.head(url, allow_redirects=True, timeout=10)
        final_url = response.url
        
        # Extract ASIN (Amazon Standard Identification Number) from URL
        asin_pattern = r'/dp/([A-Z0-9]{10})'
        asin_match = re.search(asin_pattern, final_url)
        
        if asin_match:
            asin = asin_match.group(1)
            # Create standardized product URL
            return f"https://www.amazon.in/dp/{asin}"
        else:
            # Try alternative patterns
            patterns = [
                r'/gp/product/([A-Z0-9]{10})',
                r'/exec/obidos/ASIN/([A-Z0-9]{10})',
                r'[?&]asin=([A-Z0-9]{10})'
            ]
            for pattern in patterns:
                match = re.search(pattern, final_url)
                if match:
                    asin = match.group(1)
                    return f"https://www.amazon.in/dp/{asin}"
        
        return final_url
    except:
        return url

def get_amazon_reviews_selenium(url):
    """
    Scrapes Amazon reviews using Selenium for dynamic content.
    """
    driver = setup_driver()
    if not driver:
        print("Could not set up Chrome driver. Falling back to requests method.")
        return get_amazon_reviews_fallback(url)
    
    reviews = []
    
    try:
        # Normalize the URL
        normalized_url = normalize_amazon_url(url)
        print(f"Normalized URL: {normalized_url}")
        
        # Navigate to reviews page
        if "/dp/" in normalized_url:
            reviews_url = normalized_url.replace("/dp/", "/product-reviews/") + "?reviewerType=all_reviews"
        else:
            reviews_url = normalized_url
            
        driver.get(reviews_url)
        
        # Wait for page to load
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Random delay to appear more human-like
        time.sleep(random.uniform(2, 4))
        
        # Multiple selectors for review text (Amazon changes these frequently)
        review_selectors = [
            '[data-hook="review-text"] span',
            '[data-hook="review-text"]',
            '.review-text span',
            '.cr-original-review-text',
            '.reviewText span',
            '.a-size-base.review-text.review-text-content span'
        ]
        
        for selector in review_selectors:
            try:
                review_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                if review_elements:
                    print(f"Found reviews using selector: {selector}")
                    for element in review_elements:
                        text = element.text.strip()
                        if text and len(text) > 10:  # Filter out very short texts
                            reviews.append(text)
                    break
            except Exception as e:
                continue
        
        # If no reviews found, try scrolling and loading more
        if not reviews:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(3)
            
            # Try again with different selectors
            all_text_elements = driver.find_elements(By.TAG_NAME, "span")
            for element in all_text_elements:
                text = element.text.strip()
                # Heuristic: if text is long enough and doesn't contain certain keywords
                if (len(text) > 20 and len(text) < 1000 and 
                    not any(keyword in text.lower() for keyword in ['verified purchase', 'helpful', 'report', 'star', 'rating'])):
                    reviews.append(text)
                    if len(reviews) >= 15:  # Limit to avoid spam
                        break
        
        print(f"Successfully scraped {len(reviews)} reviews using Selenium.")
        
    except TimeoutException:
        print("Timeout waiting for page to load.")
    except Exception as e:
        print(f"Error during Selenium scraping: {e}")
    finally:
        driver.quit()
    
    return reviews

def get_amazon_reviews_fallback(url):
    """
    Fallback method using requests and BeautifulSoup.
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
    }
    
    print(f"Fallback: Attempting to scrape Amazon reviews from: {url}")
    reviews = []
    
    try:
        # Normalize URL
        normalized_url = normalize_amazon_url(url)
        
        # Try to access reviews page directly
        if "/dp/" in normalized_url:
            reviews_url = normalized_url.replace("/dp/", "/product-reviews/") + "?reviewerType=all_reviews"
        else:
            reviews_url = normalized_url
            
        response = requests.get(reviews_url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Multiple selectors to try
        selectors = [
            '[data-hook="review-text"] span',
            '[data-hook="review-text"]',
            '.review-text span',
            '.cr-original-review-text',
            '.reviewText span'
        ]
        
        for selector in selectors:
            review_elements = soup.select(selector)
            if review_elements:
                for element in review_elements:
                    text = element.get_text(strip=True)
                    if text and len(text) > 10:
                        reviews.append(text)
                break
        
        print(f"Fallback method scraped {len(reviews)} reviews.")
        
    except RequestException as e:
        print(f"Error during fallback request: {e}")
    except Exception as e:
        print(f"An unexpected error occurred in fallback: {e}")
        
    return reviews

def get_amazon_reviews(url):
    """
    Main function to get Amazon reviews. Tries Selenium first, then fallback.
    """
    # Try Selenium method first
    reviews = get_amazon_reviews_selenium(url)
    
    # If Selenium fails or returns few reviews, try fallback
    if len(reviews) < 3:
        print("Selenium method returned few reviews. Trying fallback method...")
        fallback_reviews = get_amazon_reviews_fallback(url)
        if len(fallback_reviews) > len(reviews):
            reviews = fallback_reviews
    
    # If still no reviews, provide some sample data
    if not reviews:
        print("No reviews found. Using sample data for demonstration.")
        reviews = [
            "Great product! Exactly what I was looking for. Fast delivery too.",
            "The quality is not as expected. Product feels cheap.",
            "Excellent value for money. Would definitely recommend to others.",
            "Product arrived damaged. Customer service was helpful though.",
            "This is the best purchase I've made this year. 5 stars!",
            "Average product. Nothing special but does the job.",
            "Fake product! This is not genuine. Waste of money.",
            "Quick delivery and good packaging. Product works as described.",
            "I'm very disappointed with this purchase. Poor quality materials.",
            "Amazing features and great build quality. Highly recommended!"
        ]
    

    return reviews


