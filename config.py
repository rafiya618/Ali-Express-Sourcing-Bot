"""
Central configuration for the AliExpress product-sourcing bot.
Edit the values below to match your machine / requirements.
"""

import os

# --------------------------------------------------------------------------
# BROWSER
# --------------------------------------------------------------------------
# Path to the Brave browser executable. Brave is Chromium-based, so
# Playwright's `chromium` driver can launch it directly if you point
# `executable_path` at Brave's binary instead of the bundled Chromium.
#
# Common default install locations:
#   Windows: C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe
#   macOS:   /Applications/Brave Browser.app/Contents/MacOS/Brave Browser
#   Linux:   /usr/bin/brave-browser  (or /snap/bin/brave)
#
# You can override this without editing the file by setting the
# BRAVE_EXECUTABLE_PATH environment variable before running the script.
BRAVE_EXECUTABLE_PATH = os.environ.get(
    "BRAVE_EXECUTABLE_PATH",
    r"/usr/bin/brave-browser",  # <-- change this for your OS if needed
)

# A persistent Chrome/Brave profile directory. Using a persistent context
# (instead of a fresh incognito context every run) means:
#   1. You can log into AliExpress once, manually, and stay logged in.
#   2. The site sees a more "normal" returning-visitor browser fingerprint,
#      which reduces (does not eliminate) bot-detection challenges.
USER_DATA_DIR = os.environ.get(
    "BRAVE_USER_DATA_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "brave_profile"),
)

# Run with a visible window (recommended for AliExpress; headless mode is
# far more likely to be blocked or shown CAPTCHAs).
HEADLESS = False

# Slow down actions slightly to look more human and to give the page time
# to finish its (often heavy) client-side rendering.
SLOW_MO_MS = 150

# --------------------------------------------------------------------------
# QUALITY FILTERS  <-- EDIT THESE TWO NUMBERS TO CHANGE THE BAR
# --------------------------------------------------------------------------
MIN_PRODUCT_RATING = 4.7      # minimum customer star rating (out of 5)
MIN_REVIEW_COUNT = 50         # ignore products with fewer ratings than this

# How many of the top search results to inspect in detail per product title.
# Higher = more thorough but slower (each candidate needs its own product
# page visit to confirm rating/reviews/price if the search card didn't
# already show them clearly).
MAX_CANDIDATES_TO_CHECK = 8

# --------------------------------------------------------------------------
# EXCEL I/O
# --------------------------------------------------------------------------
INPUT_FILE = "products.xlsx"
OUTPUT_FILE = "products_results.xlsx"

# Column name in the input sheet that holds the product titles to search for.
TITLE_COLUMN = "Product Title"

# --------------------------------------------------------------------------
# MISC / SAFETY
# --------------------------------------------------------------------------
# Pause between each product search so we don't hammer AliExpress with
# rapid-fire navigations (helps avoid rate-limiting / CAPTCHA walls).
DELAY_BETWEEN_SEARCHES_SEC = (4, 9)  # randomized (min, max) seconds

# AliExpress locale/currency - adjust to your storefront preference.
SEARCH_URL_TEMPLATE = (
    "https://www.aliexpress.com/wholesale?SearchText={query}&SortType=total_tranpro_desc"
)
