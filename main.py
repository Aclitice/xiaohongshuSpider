import argparse
import os
import json
from scraper import RednoteScraper
from downloader import ImageDownloader

def main():
    parser = argparse.ArgumentParser(description="Rednote (Xiaohongshu) Image Scraper")
    parser.add_argument("profile_url", nargs="?", help="URL of the user profile to scrape")
    parser.add_argument("--cookies", default="cookies.json", help="Path to cookies file")
    
    args = parser.parse_args()

    if not args.profile_url:
        print("请输入小红书主页链接 (Please enter the profile URL):")
        args.profile_url = input().strip()
        # Remove quotes if user pasted them
        args.profile_url = args.profile_url.strip("'").strip('"')

    # Ensure cookies file exists
    if not os.path.exists(args.cookies):
        print(f"Error: Cookies file '{args.cookies}' not found.")
        print("Please create a JSON file with your 'web_session' cookie.")
        print("Example: [{'name': 'web_session', 'value': 'YOUR_SESSION_ID', 'domain': '.xiaohongshu.com', 'path': '/'}]")
        return

    # Initialize Downloader
    downloader = ImageDownloader(base_dir="downloads")

    # Initialize Scraper
    scraper = RednoteScraper(cookies_path=args.cookies, downloader=downloader)

    try:
        print(f"Starting scrape for: {args.profile_url}")
        scraper.run(args.profile_url)
    except KeyboardInterrupt:
        print("\nScraping interrupted by user.")
    except Exception as e:
        print(f"An error occurred: {e}")
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    main()
