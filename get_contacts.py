import os
import re
import time
import geopandas as gpd
import pandas as pd
import requests
from bs4 import BeautifulSoup

# Load the historic districts GeoJSON
historic_districts_geojson = gpd.read_file(
    "data/historic_districts.geojson"
)

# Re-project to a suitable projected CRS (e.g., UTM zone 18N for New Jersey)
projected_gdf = historic_districts_geojson.to_crs(epsg=32618)  # UTM zone 18N

# Calculate the centroids in the projected CRS
projected_gdf["centroid"] = projected_gdf.geometry.centroid

# Create a new GeoDataFrame with centroids
centroids_gdf = projected_gdf[["OBJECTID", "NAME", "centroid"]].copy()

# Set the geometry to the centroid
centroids_gdf = centroids_gdf.set_geometry("centroid")

# Load the municipal boundaries Shapefile
municipal_boundaries = gpd.read_file("data/nj_municipal_boundaries.zip")

# Ensure both GeoDataFrames use the same coordinate reference system
municipal_boundaries = municipal_boundaries.to_crs(centroids_gdf.crs)

# Perform a spatial join to find which municipality each centroid is in
centroids_with_municipalities = gpd.sjoin(
    centroids_gdf,
    municipal_boundaries,
    how="left",
    predicate="intersects",
)

# Print the column names to identify the correct ones
print(centroids_with_municipalities.columns)

centroids_with_municipalities = centroids_with_municipalities.rename(
    columns={
        "NAME_left": "Historic_District_Name",
        "NAME_right": "Municipality_Name",
        "GNIS_NAME": "Municipality_GNIS_Name",
        "MUN_CODE": "Municipality_ID",
    }
)

# Adjust the column names based on the actual data
# Replace 'municipality_column_name' with the actual column name for the municipality
historic_districts_with_municipalities = centroids_with_municipalities[
    [
        "OBJECTID",
        "Historic_District_Name",
        "COUNTY",
        "MUN",
        "MUN_LABEL",
        "MUN_TYPE",
        "Municipality_ID",
        "Municipality_GNIS_Name",
    ]
]

# Save the result to a CSV file
historic_districts_with_municipalities.to_csv(
    "out/historic_districts_with_municipalities.csv",
    index=False,
)

print("CSV file saved successfully.")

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

os.makedirs("data/contacts", exist_ok=True)

url = "https://nj.gov/cgi-bin/dca/mayorssearch.pl"
headers = {
    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "accept-language": "en-US,en;q=0.7",
    "cache-control": "max-age=0",
    "content-type": "application/x-www-form-urlencoded",
    "priority": "u=0, i",
    "sec-ch-ua": '"Not(A:Brand";v="99", "Brave";v="133", "Chromium";v="133"',
    "sec-ch-ua-mobile": "?1",
    "sec-ch-ua-platform": '"Android"',
    "sec-fetch-dest": "document",
    "sec-fetch-mode": "navigate",
    "sec-fetch-site": "same-site",
    "sec-fetch-user": "?1",
    "sec-gpc": "1",
    "upgrade-insecure-requests": "1",
}

# for county in counties:
#     # Prepare the data for the POST request
#     data = {
#         "county": county,
#         "municipality": "",
#         "name": "",
#         "Start Search": "Start Search",
#     }

#     # Make the POST request
#     response = requests.post(url, headers=headers, data=data)

#     # Save the response content to a file
#     file_path = os.path.join("data/contacts", f"{county}_contact.html")
#     with open(file_path, "w", encoding="utf-8") as file:
#         file.write(response.text)

#     print(f"Contact information for {county} saved to {file_path}")

#     # Sleep for 3 seconds before the next request
#     time.sleep(3)


def extract_mayor_details(mayor_info):
    # Initialize fields
    name = address = phone = ""

    lines = [
        line.strip().lstrip('<td valign="top">').rstrip("</td>").rstrip("</p>")
        for line in re.split(r"<br\s*/?>|<p\s*/?>", mayor_info)
        if line.strip()
    ]

    if lines:
        if len(lines) == 6:
            name = lines[0]
            address = " ".join(lines[1:4])
            phone = lines[4]
        else:
            name = lines[0]
            address = " ".join(lines[1:3])
            phone = lines[3]

    phone = phone.lstrip("Phone: ")

    return name, address, phone


def extract_municipality_county(municipality_county_info):
    municipality, county = municipality_county_info.split("<br/>")
    municipality = municipality.lstrip('<td valign="top">').rstrip("</td>").strip()
    county = county.lstrip('<td valign="top">').rstrip("</td>").strip()
    return municipality, county


county_clerk_websites = {
    "Atlantic": "http://www.atlanticcountyclerk.org",
    "Bergen": "http://www.bergencountyclerk.org/",
    "Burlington": "http://www.co.burlington.nj.us",
    "Camden": "http://www.camdencounty.com/service/county-clerk/",
    "Cape May": "http://www.capemaycountygov.net",
    "Cumberland": "https://ccclerknj.com/",
    "Essex": "http://www.essexclerk.com",
    "Gloucester": "http://www.co.gloucester.nj.us",
    "Hudson": "http://www.hudsoncountyclerk.com",
    "Hunterdon": "http://www.co.hunterdon.nj.us/countyclerk.htm",
    "Mercer": "http://www.mercercounty.org/government/county-clerk",
    "Middlesex": "http://www.co.middlesex.nj.us",
    "Monmouth": "https://www.monmouthcountyclerk.com/",
    "Morris": "https://morriscountyclerk.org/",
    "Ocean": "http://www.oceancountyclerk.com",
    "Passaic": "http://www.passaiccountynj.org",
    "Salem": "https://salemcountyclerk.org/",
    "Somerset": "http://www.co.somerset.nj.us",
    "Sussex": "http://www.sussexcountyclerk.com",
    "Union": "http://ucnj.org/county-clerk/",
    "Warren": "http://www.co.warren.nj.us/countyclerk/",
}

# Directory containing the HTML files
input_dir = "data/contacts"

# List to store extracted data
data = []

# Iterate over each HTML file in the directory
for filename in os.listdir(input_dir):
    if filename.endswith("_contact.html"):
        file_path = os.path.join(input_dir, filename)

        # Open and parse the HTML file
        with open(file_path, "r", encoding="utf-8") as file:
            soup = BeautifulSoup(file, "html.parser")

            # Find the table containing the municipality information
            table = soup.find("table", class_="formatted")
            if table:
                # Iterate over each row in the table
                for row in table.find_all("tr")[1:]:  # Skip the header row
                    cols = row.find_all("td")
                    if len(cols) >= 4:
                        muni_code = cols[0].get_text(strip=True)
                        municipality_county_info = str(cols[1])
                        mayor_info = str(cols[2])

                        name, address, phone = extract_mayor_details(mayor_info)
                        municipality, county = extract_municipality_county(
                            municipality_county_info
                        )

                        # Append the extracted data to the list
                        data.append(
                            {
                                "Muni Code": muni_code,
                                "Municipality": municipality,
                                "County": county,
                                "County Clerk Website": county_clerk_websites[
                                    county.replace("County", "").strip()
                                ],
                                "Mayor Name": name,
                                "Mayor Address": address.replace("  ", " "),
                                "Mayor Phone": phone,
                            }
                        )

contact_info_df = pd.DataFrame(data)
output_csv = "out/municipality_info.csv"
contact_info_df.to_csv(output_csv, index=False)

print(f"Data saved to {output_csv}")

contact_info_df = pd.read_csv("out/municipality_info_with_filtered_emails.csv")

historic_districts_with_municipalities["Municipality_ID"] = (
    historic_districts_with_municipalities["Municipality_ID"]
    .astype(str)
    .str.lstrip("0")
)
contact_info_df["Muni Code"] = contact_info_df["Muni Code"].astype(str).str.lstrip("0")

# First merge historic_districts_with_municipalities with contact_info_df
combined_df = pd.merge(
    historic_districts_with_municipalities,
    contact_info_df,
    left_on="Municipality_ID",
    right_on="Muni Code",
    how="left",
)

# Rename columns for clarity
combined_df = combined_df.rename(
    columns={
        "Historic_District_Name": "Historic District Name",
        "COUNTY": "County",
        "MUN": "Municipality Code",
        "MUN_LABEL": "Municipality Label",
        "MUN_TYPE": "Municipality Type",
        "Municipality_ID": "Municipality ID",
        "Municipality_GNIS_Name": "Municipality GNIS Name",
    }
)

# Drop unnecessary columns
columns_to_drop = ["OBJECTID", "Email Score"]
for col in columns_to_drop:
    if col in combined_df.columns:
        combined_df.drop(columns=[col], inplace=True)

grouped_df = combined_df.sort_values(by="Municipality ID")

os.makedirs("out/final", exist_ok=True)

grouped_df.to_csv(
    "out/final/historic_districts_with_municipalities_and_contact_info.csv", index=False
)

print(
    "Final CSV file created with historic districts, municipal websites, and filtered mayor emails."
)
