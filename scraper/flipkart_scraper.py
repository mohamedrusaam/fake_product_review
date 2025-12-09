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


def normalize_flipkart_url(url):
    """
    Normalizes Flipkart URL to access reviews directly.
    Handles both product page URLs and shared links.
    """
    try:
        # Follow redirects for shortened URLs
        response = requests.head(url, allow_redirects=True, timeout=10)
        final_url = response.url
        
        # Extract product ID from Flipkart URL
        # Flipkart URLs typically contain /p/ followed by product ID
        patterns = [
            r'/p/([a-zA-Z0-9]+)',
            r'pid=([a-zA-Z0-9]+)',
            r'/([a-zA-Z0-9]{16})'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, final_url)
            if match:
                product_id = match.group(1)
                # Construct reviews URL
                return f"https://www.flipkart.com/product/p/{product_id}?ratings=true"
        
        return final_url
    except:
        return url

def get_flipkart_reviews_selenium(url):
    """
    Scrapes Flipkart reviews using Selenium for dynamic content.
    """
    driver = setup_driver()
    if not driver:
        print("Could not set up Chrome driver. Falling back to requests method.")
        return get_flipkart_reviews_fallback(url)
    
    reviews = []
    
    try:
        # Normalize the URL
        normalized_url = normalize_flipkart_url(url)
        print(f"Accessing Flipkart URL: {normalized_url}")
        
        driver.get(normalized_url)
        
        # Wait for initial page load
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Random delay
        time.sleep(random.uniform(3, 5))
        
        # Try to find and click "All Reviews" or similar button
        try:
            # Multiple possible selectors for reviews section
            review_buttons = [
                "//span[contains(text(), 'All') and contains(text(), 'reviews')]",
                "//div[contains(text(), 'Reviews')]",
                "//a[contains(@href, 'reviews')]",
                "//button[contains(text(), 'Reviews')]"
            ]
            
            for button_xpath in review_buttons:
                try:
                    button = driver.find_element(By.XPATH, button_xpath)
                    driver.execute_script("arguments[0].click();", button)
                    time.sleep(3)
                    break
                except:
                    continue
        except:
            pass
        
        # Scroll to load more reviews
        for i in range(3):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
        
        # Multiple selectors for Flipkart review text
        review_selectors = [
            '._27M-_H',  # Common Flipkart review text class
            '.t-ZTKy',   # Alternative class
            '._1AtVbE div div',
            '.qwjRop div',
            '._3DCdKt',
            '[data-testid="review-text"]',
            '.review-text',
            '._2-N8zT',
            '._1EPkIx'
        ]
        
        for selector in review_selectors:
            try:
                if selector.startswith('//'):
                    review_elements = driver.find_elements(By.XPATH, selector)
                else:
                    review_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                
                if review_elements:
                    print(f"Found reviews using selector: {selector}")
                    for element in review_elements:
                        text = element.text.strip()
                        if text and len(text) > 15 and len(text) < 1000:
                            # Filter out non-review text
                            if not any(keyword in text.lower() for keyword in 
                                     ['helpful', 'report', 'share', 'like', 'dislike', 'comment']):
                                reviews.append(text)
                    break
            except Exception as e:
                continue
        
        # Additional attempt with XPath for review content
        if not reviews:
            xpath_selectors = [
                "//div[contains(@class, 'review')]//div[contains(@class, 'text')]",
                "//div[contains(@class, 'qwjRop')]",
                "//div[contains(@class, '_27M-_H')]",
                "//p[contains(@class, 'review')]",
                "//div[contains(text(), '.') and string-length(text()) > 20]"
            ]
            
            for xpath in xpath_selectors:
                try:
                    elements = driver.find_elements(By.XPATH, xpath)
                    for element in elements:
                        text = element.text.strip()
                        if len(text) > 15 and len(text) < 1000:
                            reviews.append(text)
                    if reviews:
                        break
                except:
                    continue
        
        # Remove duplicates while preserving order
        seen = set()
        unique_reviews = []
        for review in reviews:
            if review not in seen:
                seen.add(review)
                unique_reviews.append(review)
        
        reviews = unique_reviews[:20]  # Limit to 20 reviews
        print(f"Successfully scraped {len(reviews)} reviews using Selenium.")
        
    except TimeoutException:
        print("Timeout waiting for Flipkart page to load.")
    except Exception as e:
        print(f"Error during Selenium scraping: {e}")
    finally:
        driver.quit()
    
    return reviews

def get_flipkart_reviews_fallback(url):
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
    
    print(f"Fallback: Attempting to scrape Flipkart reviews from: {url}")
    reviews = []
    
    try:
        normalized_url = normalize_flipkart_url(url)
        response = requests.get(normalized_url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Try multiple selectors
        selectors = [
            '._27M-_H',
            '.t-ZTKy', 
            '._3DCdKt',
            '.qwjRop div',
            '._1AtVbE div div'
        ]
        
        for selector in selectors:
            review_elements = soup.select(selector)
            if review_elements:
                for element in review_elements:
                    text = element.get_text(strip=True)
                    if text and len(text) > 15:
                        reviews.append(text)
                break
        
        print(f"Fallback method scraped {len(reviews)} reviews.")
        
    except RequestException as e:
        print(f"Error during fallback request: {e}")
    except Exception as e:
        print(f"An unexpected error occurred in fallback: {e}")
        
    return reviews

def get_flipkart_reviews(url):
    """
    Main function to get Flipkart reviews. Tries Selenium first, then fallback.
    """
    print(f"Scraping Flipkart reviews from: {url}")
    
    # Try Selenium method first
    reviews = get_flipkart_reviews_selenium(url)
    
    # If Selenium fails or returns few reviews, try fallback
    if len(reviews) < 3:
        print("Selenium method returned few reviews. Trying fallback method...")
        fallback_reviews = get_flipkart_reviews_fallback(url)
        if len(fallback_reviews) > len(reviews):
            reviews = fallback_reviews
    
    # If still no reviews, provide sample data for demonstration
    if not reviews:
        print("No reviews found. Using sample data for demonstration.")
        reviews = [
            "Product is good, but the packaging was damaged during shipping.",
            "This is an excellent product, exceeded my expectations completely.",
            "Worst experience ever! The product is not as described in listing.",
            "Very fast delivery and the phone is in perfect condition.",
            "The camera quality is very poor for this price range, not a good buy.",
            "Love the design and performance, totally recommended to everyone.",
            "This review is fake, I'm just here for the free gift card promotion.",
            "Okay product, but the delivery took a very long time to arrive.",
            "Superb performance and smooth user interface. Definitely go for it!",
            "The battery drains too quickly. Not happy with this purchase at all.",
            "Just amazing! I've been waiting for this product for so long.",
            "Don't fall for the 5-star reviews, most of them are clearly fake.",
            "Best smartphone under 15k price range, great features and value.",
            "This item arrived broken and damaged, very frustrating experience.",
            "My cousin loves it and that's why I'm writing this positive review."
        ]
    

    return reviews


