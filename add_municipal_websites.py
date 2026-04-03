import pandas as pd
import requests
from bs4 import BeautifulSoup
import re


def clean_municipality_name(name):
    """Clean municipality name for better matching."""
    # Remove common suffixes and clean the name
    name = name.lower()
    name = re.sub(r"\s+(township|borough|city|town|village)(\s|$)", "", name)
    name = name.strip()
    return name


def extract_municipal_websites():
    """Extract municipality names and their websites from the NJ government page."""
    url = "https://www.nj.gov/nj/gov/county/localgov.html"
    response = requests.get(url)
    soup = BeautifulSoup(response.text, "html.parser")

    municipal_websites = {}

    # Find all links in the page
    for link in soup.find_all("a"):
        href = link.get("href")
        text = link.get_text().strip()

        # Skip empty or navigation links
        if not href or not text or text.lower() in ["home", "back to top"]:
            continue

        # Skip county links (they usually contain "county" in the text)
        if "county" in text.lower():
            continue

        # Clean the municipality name
        clean_name = clean_municipality_name(text)
        if clean_name:
            municipal_websites[clean_name] = href

    return municipal_websites


def add_websites_to_data():
    """Add website information to the existing municipality data."""
    # Read the existing CSV file
    df = pd.read_csv("out/municipality_info.csv")

    # Get municipal websites
    try:
        websites = extract_municipal_websites()
    except Exception as e:
        print(f"Error fetching websites: {e}")
        websites = {}

    # Add a new column for websites
    df["Municipal Website"] = df["Municipality"].apply(
        lambda x: websites.get(clean_municipality_name(x), "")
    )

    # Save to a new CSV file
    output_path = "out/municipality_info_with_websites.csv"
    df.to_csv(output_path, index=False)
    print(f"Updated data saved to {output_path}")


if __name__ == "__main__":
    add_websites_to_data()
