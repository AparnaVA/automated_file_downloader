
import requests
import os
import csv
import re

from urllib.parse import urlparse, unquote
from datetime import datetime


# Configuration
SOURCE_FILE = "urls.txt"
DESTINATION_FOLDER = "downloads"
REPORT_FILE = "download_report.csv"

MAX_RETRIES = 3


# Create destination folder
os.makedirs(DESTINATION_FOLDER, exist_ok=True)


# Read URLs from TXT or CSV
def read_urls(filename):

    urls = []

    try:

        if filename.endswith(".txt"):

            with open(filename, "r") as file:

                for line in file:

                    url = line.strip()

                    if url:
                        urls.append(url)

        elif filename.endswith(".csv"):

            with open(filename, "r", newline="") as file:

                reader = csv.DictReader(file)

                for row in reader:

                    url = row.get("url", "").strip()

                    if url:
                        urls.append(url)

        else:

            print("Unsupported input file format")

    except FileNotFoundError:

        print("Input file not found")

    return urls


# Generate a meaningful filename
def generate_filename(response, url):

    # First, try to get filename from response headers
    content_disposition = response.headers.get(
        "Content-Disposition", ""
    )

    match = re.search(
        r"filename\*?=(?:UTF-8''|\"?)([^\";]+)",
        content_disposition,
        re.IGNORECASE
    )

    if match:

        filename = unquote(match.group(1).strip())

        if filename:
            filename = os.path.basename(filename)

            if filename:
                return filename

    # Get filename from URL
    parsed_url = urlparse(url)

    filename = os.path.basename(
        unquote(parsed_url.path)
    )

    if filename and "." in filename:
        return filename

    # Determine extension from response headers
    content_type = response.headers.get(
        "Content-Type", ""
    ).split(";")[0].strip()

    extension = {
        "application/pdf": ".pdf",
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "text/plain": ".txt",
        "text/csv": ".csv",
        "application/zip": ".zip",
        "application/json": ".json"
    }.get(content_type, ".bin")

    # Generate filename using URL hostname
    hostname = parsed_url.hostname or "download"

    hostname = hostname.replace(".", "_")

    return hostname + extension


# Save download report
def save_report(report):

    file_exists = os.path.exists(REPORT_FILE)

    with open(
        REPORT_FILE,
        "a",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "URL",
                "Filename",
                "Download Status",
                "File Size",
                "Download Timestamp"
            ]
        )

        if not file_exists:
            writer.writeheader()

        writer.writerow(report)


# Download a single file
def download_file(url):

    filename = ""

    timestamp = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            print(
                f"\nDownloading: {url}"
            )

            response = requests.get(
                url,
                stream=True,
                timeout=15
            )

            response.raise_for_status()

            # Check whether the response is actually a file
            if "text/html" in response.headers.get(
                "Content-Type", ""
            ).lower():

                raise ValueError(
                    "URL returned an HTML page instead of a file"
                )

            filename = generate_filename(
                response, url
            )

            filepath = os.path.join(
                DESTINATION_FOLDER,
                filename
            )

            # Avoid overwriting existing files
            if os.path.exists(filepath):

                print("File already exists. Skipping.")

                save_report({
                    "URL": url,
                    "Filename": filename,
                    "Download Status": "Skipped",
                    "File Size": os.path.getsize(filepath),
                    "Download Timestamp": timestamp
                })

                response.close()
                return

            # Download file in chunks
            with open(filepath, "wb") as file:

                for chunk in response.iter_content(
                    chunk_size=8192
                ):

                    if chunk:
                        file.write(chunk)

            response.close()

            file_size = os.path.getsize(filepath)

            print("Download successful:", filename)

            save_report({
                "URL": url,
                "Filename": filename,
                "Download Status": "Success",
                "File Size": file_size,
                "Download Timestamp": timestamp
            })

            return

        except Exception as error:

            print(
                f"Attempt {attempt} failed: {error}"
            )

            if attempt == MAX_RETRIES:

                print("Maximum retries reached.")

                save_report({
                    "URL": url,
                    "Filename": filename,
                    "Download Status": "Failed",
                    "File Size": 0,
                    "Download Timestamp": timestamp
                })


# Main function
def main():

    urls = read_urls(SOURCE_FILE)

    if not urls:

        print("No URLs found.")
        return

    print("Total URLs:", len(urls))

    for url in urls:

        download_file(url)

    print("\nAll downloads processed.")

    print("Download report:", REPORT_FILE)


if __name__ == "__main__":

    main()
