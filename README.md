# AliExpress Product Sourcing Bot (Playwright + Python, runs in Brave)

Reads a list of product titles from an Excel file, searches AliExpress for
each one, and finds the top product that meets quality thresholds:

- Product rating **>= 4.7**
- Supplier / store rating **>= 4.8**
- Minimum review count (default 50, configurable)

The best matching product's link (plus its rating, review count, supplier
rating, and store link) is written back into the Excel file next to the
product title.

Runs the automation in an actual **Brave browser window** (not the bundled
Chromium), using Playwright's Chromium driver pointed at Brave's binary.

---

## 1. Project structure

```
aliexpress_sourcing/
├── config.py              # all settings: Brave path, thresholds, file names
├── utils.py                # regex helpers for parsing ratings/review counts
├── scraper.py               # Playwright automation logic (AliExpressScraper)
├── main.py                  # entry point: reads Excel -> runs scraper -> writes Excel
├── make_sample_input.py     # optional: generates a sample products.xlsx
├── requirements.txt
└── README.md                 # this file
```

---

## 2. Setup

### 2.1 Prerequisites
- Python 3.9+
- Brave Browser already installed on this machine
  (https://brave.com/download/)

### 2.2 Install Python dependencies

```bash
cd aliexpress_sourcing
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### 2.3 Install Playwright's browser binaries

Even though we'll launch **Brave** (not Playwright's bundled Chromium) at
runtime, Playwright still needs its driver/browser support files installed
once:

```bash
playwright install chromium
```

### 2.4 Point the script at your Brave install

Open `config.py` and check `BRAVE_EXECUTABLE_PATH`. Update it if your Brave
binary isn't in the default location:

| OS      | Typical path |
|---------|---------------|
| Windows | `C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe` |
| macOS   | `/Applications/Brave Browser.app/Contents/MacOS/Brave Browser` |
| Linux   | `/usr/bin/brave-browser` (or `/snap/bin/brave`) |

You can also skip editing the file and instead set an environment variable
before running:

```bash
# macOS / Linux
export BRAVE_EXECUTABLE_PATH="/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"

# Windows (PowerShell)
$env:BRAVE_EXECUTABLE_PATH="C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
```

To find your exact path:
- **Windows**: right-click the Brave shortcut → Properties → "Target"
- **macOS**: `mdfind "kMDItemCFBundleIdentifier == 'com.brave.Browser'"`
- **Linux**: `which brave-browser`

---

## 3. Prepare your input Excel file

Your input `.xlsx` needs a header row with a column called
**`Product Title`** (this exact name is configurable in `config.py` via
`TITLE_COLUMN`), with one product name per row below it, e.g.:

| Product Title |
|---|
| wireless bluetooth earbuds |
| stainless steel watch band |
| mini portable projector |

Don't have one yet? Generate a sample to test with:

```bash
python make_sample_input.py
```

This writes `products.xlsx` in the project folder.

---

## 4. Run it

```bash
python main.py
```

Optional flags:

```bash
python main.py --input my_products.xlsx --output my_results.xlsx
python main.py --limit 3        # only process the first 3 rows, for testing
```

What happens:
1. A Brave window opens (using a persistent profile stored in
   `brave_profile/` inside the project folder — cookies/login persist
   between runs).
2. For each product title, it searches AliExpress, sorted by orders,
   inspects the top candidates, opens each candidate's product page and
   store page to check the supplier rating, and picks the best one that
   clears all three thresholds.
3. After every row, results are saved to the output file (default
   `products_results.xlsx`) so you don't lose progress if something
   interrupts the run.
4. New columns are added automatically: `Best Product Link`,
   `Product Rating`, `Review Count`, `Supplier Rating`, `Store Link`,
   `Status`.

### If AliExpress asks you to log in or solve a CAPTCHA
Because it's a real, visible Brave window, just interact with it manually
(log in, solve the CAPTCHA, dismiss a popup) — the script will carry on
using that same window and profile for the rest of the run, and the login
session will be remembered for next time (thanks to the persistent
profile in `brave_profile/`).

---

## 5. Tuning

Everything is in `config.py`:

```python
MIN_PRODUCT_RATING = 4.7
MIN_SUPPLIER_RATING = 4.8
MIN_REVIEW_COUNT = 50
MAX_CANDIDATES_TO_CHECK = 8       # how many search results to inspect per title
DELAY_BETWEEN_SEARCHES_SEC = (4, 9)  # randomized delay between product searches
HEADLESS = False                    # keep False for AliExpress - headless gets blocked more
```

---

## 6. Important notes / limitations

- **AliExpress's page structure changes often.** This scraper avoids
  brittle auto-generated CSS class names where possible (it finds product
  cards via their `/item/...` link pattern and parses rating/review
  numbers out of the visible text with regex), but if AliExpress ships a
  redesign, some scraping steps in `scraper.py` may need updated
  selectors. Search that file for the `SELECTOR:` comments — those mark
  the spots most likely to need a fix. Running with
  `PWDEBUG=1 python main.py` opens the Playwright Inspector, which is the
  fastest way to re-discover working selectors.
- **Bot detection**: e-commerce sites like AliExpress actively try to
  detect and challenge automated browsers (CAPTCHAs, rate limiting,
  login walls on certain pages). This script takes reasonable steps to
  look more like a normal browsing session (persistent profile, small
  randomized delays, hiding the `navigator.webdriver` flag, headful
  mode) but cannot guarantee it will never be challenged. Keep the volume
  and speed of your runs reasonable.
- **Terms of Service**: automated scraping may be against AliExpress's
  Terms of Service. This project is provided for personal / educational
  automation. If you plan to run this at scale or commercially, review
  AliExpress's ToS and consider their official Affiliate / Dropshipping
  APIs instead, which are built for exactly this kind of programmatic
  product lookup and won't get blocked.
- **Supplier rating accuracy**: AliExpress shows store performance in a
  few different ways depending on the page (feedback score, positive
  feedback %, star rating). The scraper looks for a 0–5 star-style number
  near the store's info block; double check a few results manually at
  first to confirm it's reading the right figure for your storefront's
  layout, and adjust the `_enrich_with_supplier_rating` method in
  `scraper.py` if needed.
