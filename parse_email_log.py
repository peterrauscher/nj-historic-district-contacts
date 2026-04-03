import re
import pandas as pd


def parse_log_file(log_file_path):
    """Parse the log file and extract municipality-email pairs."""
    email_data = {}

    with open(log_file_path, "r") as f:
        for line in f:
            if "Found email for" in line:
                # Extract municipality and email using regex
                match = re.search(r"Found email for (.*?): (.*?)$", line.strip())
                if match:
                    municipality = match.group(1)
                    email = match.group(2)
                    email_data[municipality] = email

    return email_data


def main():
    # Read the existing CSV file
    df = pd.read_csv("out/municipality_info_with_websites.csv")

    # Parse the log file
    email_data = parse_log_file("out/mayor_email_scraping.log")

    # Add new column for mayor email if it doesn't exist
    if "Mayor Email" not in df.columns:
        df["Mayor Email"] = None

    # Update emails based on the log data
    for municipality, email in email_data.items():
        mask = df["Municipality"] == municipality
        if mask.any():
            df.loc[mask, "Mayor Email"] = email

    # Save to a new CSV file
    df.to_csv("out/municipality_info_with_emails.csv", index=False)
    print(f"Found {len(email_data)} email addresses from the log file")


if __name__ == "__main__":
    main()
