import json
import time
import os
import datetime
from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth
import random

class RednoteScraper:
    def __init__(self, cookies_path, downloader):
        self.cookies_path = cookies_path
        self.downloader = downloader
        self.browser = None
        self.context = None
        self.page = None
        self.playwright = None
        if not os.path.exists("debug_screenshots"):
            os.makedirs("debug_screenshots")

    def _take_screenshot(self, name):
        if self.page:
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"debug_screenshots/{name}_{timestamp}.png"
            self.page.screenshot(path=filename)
            print(f"Saved debug screenshot to {filename}")

    def _load_cookies(self):
        if os.path.exists(self.cookies_path):
            with open(self.cookies_path, 'r') as f:
                return json.load(f)
        return []

    def run(self, profile_url):
        with sync_playwright() as p:
            self.playwright = p
            # Launch browser (headless=False can be useful for debugging, but let's stick to headless for now unless requested)
            # Actually, for Rednote, headless=False might be safer to avoid detection, but let's try headless=True first.
            # User didn't specify, but usually headless is better for background tasks.
            # However, Rednote has strong anti-bot. Let's use headless=False to be safe and see what happens.
            self.browser = p.chromium.launch(headless=False) 
            self.context = self.browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            
            # Load cookies
            cookies = self._load_cookies()
            if cookies:
                self.context.add_cookies(cookies)
            else:
                print("Warning: No cookies found. You might be redirected to login.")

            # Initialize self.page once and apply stealth
            self.page = self.context.new_page()
            Stealth().apply_stealth_sync(self.page)
            
            # Go to profile
            print(f"Navigating to {profile_url}...")
            try:
                self.page.goto(profile_url, timeout=60000) # Increase timeout to 60s
                self.page.wait_for_load_state('domcontentloaded', timeout=60000) # Use domcontentloaded instead of networkidle
            except Exception as e:
                print(f"Warning: Page load timed out or had issues, but continuing... Error: {e}")
            
            time.sleep(5) # Extra wait for dynamic content to settle

            # Check for login redirect or modal
            if "login" in self.page.url or self.page.locator(".login-container, .login-modal").count() > 0:
                print("Warning: It looks like you are not logged in or being asked to login.")
                self._take_screenshot("login_detected")

            # Check if it's a single post or a profile
            is_single_post = "/explore/" in profile_url or "/discovery/item/" in profile_url
            
            if is_single_post:
                print("Single post URL detected.")
                # Try to get author name if possible, otherwise default
                try:
                    author_name = self.page.locator(".username").first.inner_text()
                    author_name = "".join([c for c in author_name if c.isalpha() or c.isdigit() or c in (' ', '-', '_')]).strip()
                except:
                    author_name = "unknown_user"
                
                print(f"Found user: {author_name}")
                post_links = {profile_url}
                
            else:
                # Get Author Name (Profile page)
                try:
                    author_name = self.page.locator(".user-name").first.inner_text()
                    # Sanitize filename
                    author_name = "".join([c for c in author_name if c.isalpha() or c.isdigit() or c in (' ', '-', '_')]).strip()
                except:
                    author_name = "unknown_user"
                
                print(f"Found user: {author_name}")

                # Scroll and collect post links
                # For simplicity in this first version, let's just scroll a few times or until end.
                # User said "all images", so we should try to scroll a lot.
                # But infinite scroll can be tricky. Let's implement a robust scroller.
                
                post_links = set()
                previous_height = 0
                no_change_count = 0
                
                print("Scrolling to load posts...")
                while True:
                    # Extract current visible posts
                    # Try multiple selectors for post links
                    # 1. Standard explore feed links
                    # 2. Profile page links (often different)
                    links = self.page.locator("a[href*='/explore/'], a[href*='/discovery/item/']").all()
                    
                    current_batch_count = 0
                    for link in links:
                        href = link.get_attribute("href")
                        if href:
                            # Handle relative URLs
                            if href.startswith("/"):
                                full_url = "https://www.xiaohongshu.com" + href
                            else:
                                full_url = href
                                
                            if full_url not in post_links:
                                post_links.add(full_url)
                                current_batch_count += 1
                    
                    if current_batch_count > 0:
                        print(f"Found {current_batch_count} new posts. Total: {len(post_links)}")
                    
                    print(f"Collected {len(post_links)} posts so far...")

                    # Scroll down
                    self.page.mouse.wheel(0, 5000)
                    time.sleep(2) # Wait for load
                    
                    new_height = self.page.evaluate("document.body.scrollHeight")
                    if new_height == previous_height:
                        no_change_count += 1
                        if no_change_count >= 3: # Stop if no new content after 3 tries
                            break
                    else:
                        no_change_count = 0
                        previous_height = new_height
            
            print(f"Total posts found: {len(post_links)}")

            # Visit each post
            if not post_links:
                print("No posts found! Taking debug screenshot and saving HTML.")
                self._take_screenshot("no_posts_found")
                with open("debug_screenshots/debug.html", "w", encoding="utf-8") as f:
                    f.write(self.page.content())

            for i, link in enumerate(post_links):
                print(f"Processing post {i+1}/{len(post_links)}: {link}")
                self._process_post(link, author_name, referer=profile_url)
                
                # Random delay between posts to avoid rate limiting
                delay = random.uniform(2, 5)
                print(f"Waiting {delay:.2f}s...")
                time.sleep(delay)

    def _process_post(self, url, author_name, referer=None):
        try:
            # Reuse the existing page to maintain session/fingerprint consistency
            page = self.page
            
            if referer:
                page.goto(url, referer=referer)
            else:
                page.goto(url)
                
            page.wait_for_load_state('domcontentloaded') # networkidle might hang on some tracking requests
            
            # Extract Note ID from URL
            note_id = url.split("/")[-1]

            # Find images
            # Rednote images are usually in a slider or just img tags.
            # We want the high-res versions.
            # Often they are in 'div.swiper-slide' or similar.
            # Let's look for the main image container.
            
            # Strategy: Look for the specific image class or just all large images.
            # The class `note-content` usually contains the images.
            # But often they are background images in divs for the slider.
            
            # Let's try to find `meta[name="og:image"]` first, but that's only the cover.
            # We need ALL images.
            
            # Common selector for slider images: `.swiper-slide .note-slider-img` or similar.
            # Let's try a broader approach: find all images in the main content area.
            
            # Wait for slider to appear
            try:
                # Increased timeout to 10s and added screenshot on failure
                page.wait_for_selector(".note-content, .media-container, .swiper-slide, video", timeout=10000)
            except:
                print(f"Could not find content container for {url}")
                # Take screenshot of the failed page
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"debug_screenshots/post_load_fail_{timestamp}.png"
                page.screenshot(path=filename)
                print(f"Saved debug screenshot to {filename}")
                
                # Save HTML for inspection
                with open(f"debug_screenshots/post_load_fail_{timestamp}.html", "w", encoding="utf-8") as f:
                    f.write(page.content())
                    
                # Do not close the page as we are reusing it
                # page.close()
                return

            # Extract image URLs
            # Sometimes images are in `style="background-image: url(...)"`
            image_urls = set()
            
            # Check for img tags
            imgs = page.locator(".note-content img, .media-container img").all()
            for img in imgs:
                src = img.get_attribute("src")
                if src:
                    image_urls.add(src)
            
            # Check for background images (common in sliders)
            divs = page.locator(".swiper-slide, .note-slider-img").all()
            for div in divs:
                style = div.get_attribute("style")
                if style and "url(" in style:
                    # Extract url from string like "background-image: url('...')"
                    start = style.find("url(") + 4
                    end = style.find(")", start)
                    url_str = style[start:end].strip('"\'')
                    image_urls.add(url_str)

            # Check for videos
            videos = page.locator("video").all()
            for video in videos:
                src = video.get_attribute("src")
                if src:
                    image_urls.add(src)
                    print(f"Found video: {src}")

            print(f"Found {len(image_urls)} images.")
            
            for idx, img_url in enumerate(image_urls):
                # Filter out small icons or avatars if necessary
                # Usually main images are large.
                
                # Fix protocol if missing
                if img_url.startswith("//"):
                    img_url = "https:" + img_url
                
                filename_prefix = f"{note_id}_{idx}"
                self.downloader.download_image(img_url, author_name, filename_prefix)

            # Do not close the page as we are reusing it
            # page.close()

        except Exception as e:
            print(f"Error processing post {url}: {e}")
            self._take_screenshot("error_processing_post")
            pass

    def close(self):
        if self.browser and self.browser.is_connected():
            try:
                self.browser.close()
            except:
                pass
        self.browser = None
