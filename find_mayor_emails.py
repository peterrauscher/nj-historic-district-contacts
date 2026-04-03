import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time
from urllib.parse import urljoin, urlparse
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import os

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("out/mayor_email_scraping.log"),
        logging.StreamHandler(),
    ],
)

# Common patterns for mayor-related pages
MAYOR_PAGE_PATTERNS = [
    "/mayor",
    "mayor",
    "administration",
    "government",
    "officials",
    "elected-officials",
    "township-committee",
    "council",
    "contact",
]

# Email pattern matching
EMAIL_PATTERN = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"


def is_valid_email(email):
    """Basic validation of found email addresses."""
    if not email:
        return False

    # Exclude common false positives
    exclusions = ["example.com", "domain.com", "@email", "@mail"]
    return not any(excl in email.lower() for excl in exclusions)


def is_likely_mayor_email(email, mayor_name):
    """Check if email is likely to belong to the mayor."""
    if not mayor_name or not email:
        return False

    email = email.lower()
    mayor_name = mayor_name.lower()

    # Split mayor's name into parts
    name_parts = mayor_name.split()

    # Check if any part of the mayor's name is in the email
    return any(part.lower() in email for part in name_parts)


def clean_url(url):
    """Ensure URL is properly formatted."""
    if not url:
        return None

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    return url


def extract_emails_from_text(text):
    """Extract email addresses from text."""
    if not text:
        return []

    emails = re.findall(EMAIL_PATTERN, text)
    return [email for email in emails if is_valid_email(email)]


def get_page_content(url):
    """Fetch page content with error handling."""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        return response.text
    except Exception as e:
        logging.error(f"Error fetching {url}: {str(e)}")
        return None


def find_mayor_related_links(soup, base_url):
    """Find links that might lead to mayor information."""
    mayor_links = []

    for link in soup.find_all("a", href=True):
        href = link.get("href", "").lower()
        text = link.get_text().lower()

        # Check if link or text contains mayor-related keywords
        if any(pattern in href or pattern in text for pattern in MAYOR_PAGE_PATTERNS):
            full_url = urljoin(base_url, href)
            if urlparse(full_url).netloc == urlparse(base_url).netloc:
                mayor_links.append(full_url)

    return list(set(mayor_links))


def scrape_website_for_mayor_email(row):
    """Scrape a municipal website for mayor's email."""
    website = row["Municipal Website"]
    mayor_name = row["Mayor Name"]
    municipality = row["Municipality"]

    if not website:
        return None

    website = clean_url(website)
    if not website:
        return None

    logging.info(f"Searching for mayor email in {municipality}")

    try:
        # Get main page content
        content = get_page_content(website)
        if not content:
            return None

        soup = BeautifulSoup(content, "html.parser")

        # First, check the main page for emails
        emails = extract_emails_from_text(content)

        # Find and check mayor-related pages
        mayor_links = find_mayor_related_links(soup, website)

        for link in mayor_links[:3]:  # Limit to first 3 mayor-related pages
            page_content = get_page_content(link)
            if page_content:
                emails.extend(extract_emails_from_text(page_content))

        # Remove duplicates
        emails = list(set(emails))

        # Try to find the most likely mayor email
        if mayor_name:
            mayor_emails = [
                email for email in emails if is_likely_mayor_email(email, mayor_name)
            ]
            if mayor_emails:
                return mayor_emails[0]

        # If no mayor-specific email found, return the first valid email
        return emails[0] if emails else None

    except Exception as e:
        logging.error(f"Error processing {municipality}: {str(e)}")
        return None


def main():
    # Create output directory if it doesn't exist
    os.makedirs("out", exist_ok=True)

    # Read the existing CSV file with emails
    df = pd.read_csv("out/municipality_info_with_emails.csv")

    # Count how many emails we already have
    existing_emails = df["Mayor Email"].notna().sum()
    logging.info(f"Found {existing_emails} existing email addresses")

    # Process websites in parallel, but only for municipalities without emails
    with ThreadPoolExecutor(max_workers=5) as executor:
        future_to_row = {
            executor.submit(scrape_website_for_mayor_email, row): idx
            for idx, row in df.iterrows()
            if pd.notna(row["Municipal Website"]) and pd.isna(row["Mayor Email"])
        }

        processed_count = 0
        for future in as_completed(future_to_row):
            idx = future_to_row[future]
            try:
                email = future.result()
                if email:
                    df.at[idx, "Mayor Email"] = email
                    logging.info(
                        f"Found email for {df.at[idx, 'Municipality']}: {email}"
                    )
            except Exception as e:
                logging.error(f"Error processing row {idx}: {str(e)}")

            # Increment counter and save periodically
            processed_count += 1
            if processed_count % 10 == 0:
                df.to_csv("out/municipality_info_with_emails.csv", index=False)
                logging.info(
                    f"Progress saved after processing {processed_count} municipalities"
                )

    # Save final results
    df.to_csv("out/municipality_info_with_emails.csv", index=False)
    final_emails = df["Mayor Email"].notna().sum()
    logging.info(
        f"Started with {existing_emails} emails, finished with {final_emails} emails"
    )


if __name__ == "__main__":
    main()
