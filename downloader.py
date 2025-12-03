import os
import time
import requests
from urllib.parse import urlparse

class ImageDownloader:
    def __init__(self, base_dir="downloads", rate_limit_count=10, rate_limit_sleep=5):
        self.base_dir = base_dir
        self.rate_limit_count = rate_limit_count
        self.rate_limit_sleep = rate_limit_sleep
        self.download_count = 0
        
        if not os.path.exists(base_dir):
            os.makedirs(base_dir)

    def download_image(self, url, author_name, filename_prefix):
        """
        Downloads an image from the given URL.
        """
        try:
            # Create author directory if it doesn't exist
            author_dir = os.path.join(self.base_dir, author_name)
            if not os.path.exists(author_dir):
                os.makedirs(author_dir)

            # Determine filename
            # We use a simple counter or timestamp in the prefix to avoid collisions
            # But we should also try to keep the original extension
            parsed_url = urlparse(url)
            path = parsed_url.path
            ext = os.path.splitext(path)[1]
            
            # We will determine the final extension after getting the headers if it's missing
            
            filename_base = f"{filename_prefix}"
            # Temporary filepath, will rename after download if needed
            filepath = os.path.join(author_dir, filename_base + (ext if ext else ".tmp"))

            if os.path.exists(os.path.join(author_dir, filename_base + ext)) and ext:
                 print(f"Skipping existing file: {os.path.join(author_dir, filename_base + ext)}")
                 return

            print(f"Downloading: {url} -> {filepath}")
            
            # Download
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Referer": "https://www.xiaohongshu.com/"
            }
            response = requests.get(url, headers=headers, timeout=30, stream=True) # Stream for large files
            response.raise_for_status()
            
            # Guess extension from content-type if missing
            if not ext:
                import mimetypes
                content_type = response.headers.get('content-type')
                ext = mimetypes.guess_extension(content_type)
                if not ext:
                    ext = ".jpg" # Fallback
                
                # Update filepath with correct extension
                filepath = os.path.join(author_dir, filename_base + ext)
            
            if os.path.exists(filepath):
                print(f"Skipping existing file: {filepath}")
                return

            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            self.download_count += 1
            self._check_rate_limit()

        except Exception as e:
            print(f"Failed to download {url}: {e}")

    def _check_rate_limit(self):
        if self.download_count > 0 and self.download_count % self.rate_limit_count == 0:
            print(f"Rate limit reached ({self.download_count} images). Sleeping for {self.rate_limit_sleep} seconds...")
            time.sleep(self.rate_limit_sleep)
