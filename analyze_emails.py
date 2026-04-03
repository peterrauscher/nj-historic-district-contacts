import pandas as pd
from fuzzywuzzy import fuzz
import re


def clean_municipality_name(name):
    """Remove county name and clean municipality name."""
    if pd.isna(name):
        return ""
    # Remove common county indicators
    name = re.sub(r"\s+(County|Co\.|Co)$", "", name)
    # Remove specific county names
    counties = [
        "Atlantic",
        "Bergen",
        "Burlington",
        "Camden",
        "Cape May",
        "Cumberland",
        "Essex",
        "Gloucester",
        "Hudson",
        "Hunterdon",
        "Mercer",
        "Middlesex",
        "Monmouth",
        "Morris",
        "Ocean",
        "Passaic",
        "Salem",
        "Somerset",
        "Sussex",
        "Union",
        "Warren",
    ]
    for county in counties:
        name = re.sub(rf"\s+{county}$", "", name)
    return name.strip()


def clean_name(name):
    """Clean a name for comparison."""
    if pd.isna(name):
        return ""
    return re.sub(r"[^a-zA-Z]", "", name.lower())


def extract_name_from_email(email):
    """Extract potential name parts from email address."""
    if pd.isna(email):
        return ""
    # Get the part before @ and remove common words
    local_part = email.split("@")[0].lower()
    # Remove common prefixes
    local_part = re.sub(
        r"^(mayor|clerk|admin|info|contact|webmaster|noreply|web|township|boro|borough)",
        "",
        local_part,
    )
    # Clean up separators
    local_part = re.sub(r"[._-]", " ", local_part)
    return local_part.strip()


def is_likely_valid_email(email):
    """Check if email looks valid based on patterns."""
    if pd.isna(email):
        return False

    # Get only the local part
    local_part = email.split("@")[0].lower()

    # Skip emails that look like system accounts
    if any(
        pattern in local_part
        for pattern in [
            "noreply",
            "webmaster",
            "info",
            "contact",
            "admin",
            "clerk",
            "web",
            "donotreply",
            "no-reply",
            "website",
            "township",
            "boro",
            "borough",
            "subscribe",
            "settings",
            "default",
            "concierge",
            "team",
        ]
    ):
        return False

    return True


def score_email_match(row):
    """Score how likely an email belongs to the mayor."""
    if pd.isna(row["Mayor Email"]) or pd.isna(row["Mayor Name"]):
        return 0

    email = row["Mayor Email"].lower()
    mayor_name = row["Mayor Name"].lower()

    # Get only the local part of the email
    local_part = email.split("@")[0].lower()

    # Skip obviously invalid emails
    if not is_likely_valid_email(email):
        return 0

    # Calculate various match scores
    scores = []

    # Clean names for comparison
    mayor_parts = clean_name(mayor_name).split()
    email_name = extract_name_from_email(email)

    # Check if any part of mayor's name appears in email local part
    for part in mayor_parts:
        if len(part) > 2 and part in local_part:  # Only check parts longer than 2 chars
            scores.append(100)

    # Fuzzy match between email name and full mayor name
    fuzzy_score = fuzz.partial_ratio(email_name, clean_name(mayor_name))
    scores.append(fuzzy_score)

    # If no scores were added, return 0
    if not scores:
        return 0

    # Return the maximum score
    return max(scores)


def main():
    # Read the CSV file
    df = pd.read_csv("out/municipality_info_with_emails.csv")
    confidence_threshold = 70  # 0-100

    # Score each email
    df["Email Score"] = df.apply(score_email_match, axis=1)

    # Create filtered version with only likely valid emails
    df_filtered = df.copy()
    df_filtered.loc[
        df_filtered["Email Score"] < confidence_threshold, "Mayor Email"
    ] = None

    # Print analysis
    total_emails = df["Mayor Email"].notna().sum()
    valid_emails = df_filtered["Mayor Email"].notna().sum()
    print(f"\nEmail Analysis:")
    print(f"Total emails found: {total_emails}")
    print(f"Likely valid emails: {valid_emails}")
    print(f"Removed emails: {total_emails - valid_emails}")

    # Print some examples of removed vs kept emails
    print("\nExamples of Removed Emails:")
    removed = df[df["Email Score"] < confidence_threshold]
    for _, row in removed.head(10).iterrows():
        if pd.notna(row["Mayor Email"]):
            print(
                f"{row['Municipality']}: {row['Mayor Name']} -> {row['Mayor Email']} (Score: {row['Email Score']})"
            )

    print("\nExamples of Kept Emails:")
    kept = df[df["Email Score"] >= confidence_threshold]
    for _, row in kept.head(10).iterrows():
        if pd.notna(row["Mayor Email"]):
            print(
                f"{row['Municipality']}: {row['Mayor Name']} -> {row['Mayor Email']} (Score: {row['Email Score']})"
            )

    # Save filtered results
    df_filtered.to_csv("out/municipality_info_with_filtered_emails.csv", index=False)
    print("\nFiltered results saved to out/municipality_info_with_filtered_emails.csv")


if __name__ == "__main__":
    main()
