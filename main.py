"""
Entry point.

Reads an Excel file of product titles, searches AliExpress for each one,
finds the best product that meets the quality bar defined in config.py
(>=4.7 product rating, >=4.8 supplier/store rating, minimum review count),
and writes the result (best link + rating info) back into the sheet.

Usage:
    python main.py
    python main.py --input my_products.xlsx --output my_results.xlsx
    python main.py --limit 5        # only process the first 5 rows (testing)
"""

import argparse
import sys

import openpyxl
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

import config
from scraper import AliExpressScraper

RESULT_HEADERS = [
    "Best Product Link",
    "Rating (out of 5)",
    "Number of Ratings",
    "Number Sold",
    "Price",
    "Status",
]


def get_or_create_column(ws: Worksheet, header: str) -> int:
    """Return the 1-based column index for `header`, creating it (in the
    first empty column) if it doesn't already exist."""
    header_row = 1
    max_col = ws.max_column
    for col in range(1, max_col + 1):
        if (ws.cell(row=header_row, column=col).value or "").strip() == header:
            return col
    new_col = max_col + 1
    cell = ws.cell(row=header_row, column=new_col, value=header)
    cell.font = Font(bold=True)
    return new_col


def find_title_column(ws: Worksheet, title_column_name: str) -> int:
    for col in range(1, ws.max_column + 1):
        value = ws.cell(row=1, column=col).value
        if value and str(value).strip().lower() == title_column_name.strip().lower():
            return col
    raise ValueError(
        f"Could not find a column named '{title_column_name}' in the input "
        f"sheet's header row. Found headers: "
        f"{[ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="AliExpress product sourcing bot")
    parser.add_argument("--input", default=config.INPUT_FILE, help="Input .xlsx path")
    parser.add_argument("--output", default=config.OUTPUT_FILE, help="Output .xlsx path")
    parser.add_argument(
        "--limit", type=int, default=None, help="Only process the first N rows (for testing)"
    )
    args = parser.parse_args()

    try:
        wb = openpyxl.load_workbook(args.input)
    except FileNotFoundError:
        print(f"ERROR: input file not found: {args.input}")
        print("Create an .xlsx file with a header row containing a "
              f"'{config.TITLE_COLUMN}' column, one product title per row.")
        sys.exit(1)

    ws = wb.active
    title_col = find_title_column(ws, config.TITLE_COLUMN)

    result_cols = {header: get_or_create_column(ws, header) for header in RESULT_HEADERS}

    rows_to_process = []
    for row in range(2, ws.max_row + 1):
        title = ws.cell(row=row, column=title_col).value
        if title and str(title).strip():
            rows_to_process.append((row, str(title).strip()))
        if args.limit and len(rows_to_process) >= args.limit:
            break

    if not rows_to_process:
        print("No product titles found in the input sheet. Nothing to do.")
        return

    print(f"Loaded {len(rows_to_process)} product title(s) from '{args.input}'.")
    print(
        f"Filters: rating >= {config.MIN_PRODUCT_RATING}, "
        f"min reviews = {config.MIN_REVIEW_COUNT}"
    )
    print(
        "NOTE: a Brave window will open. If AliExpress shows a CAPTCHA or "
        "asks you to log in, solve it / log in manually in that window - "
        "the script will keep using that same window for every search.\n"
    )

    with AliExpressScraper() as scraper:
        for i, (row, title) in enumerate(rows_to_process, start=1):
            print(f"[{i}/{len(rows_to_process)}] Searching: {title}")
            result = scraper.find_best_product(title)

            if result.status == "found" and result.best:
                best = result.best
                ws.cell(row=row, column=result_cols["Best Product Link"], value=best.url)
                ws.cell(row=row, column=result_cols["Rating (out of 5)"], value=best.rating)
                ws.cell(
                    row=row, column=result_cols["Number of Ratings"], value=best.review_count
                )
                ws.cell(row=row, column=result_cols["Number Sold"], value=best.orders)
                ws.cell(row=row, column=result_cols["Price"], value=best.price)
                ws.cell(row=row, column=result_cols["Status"], value="Found")
                print(
                    f"    -> Found: rating={best.rating}, ratings_count={best.review_count}, "
                    f"sold={best.orders}, price={best.price}\n    -> {best.url}"
                )
            elif result.status == "not_found":
                ws.cell(
                    row=row,
                    column=result_cols["Status"],
                    value="No product met the quality thresholds",
                )
                print("    -> No candidate met the rating/review thresholds.")
            else:
                ws.cell(row=row, column=result_cols["Status"], value="Error / page timeout")
                print("    -> Error loading search results for this title.")

            # Save after every row so partial progress isn't lost if the
            # script is interrupted or AliExpress blocks a later request.
            wb.save(args.output)

            if i < len(rows_to_process):
                scraper.polite_delay()

    print(f"\nDone. Results written to '{args.output}'.")


if __name__ == "__main__":
    main()
