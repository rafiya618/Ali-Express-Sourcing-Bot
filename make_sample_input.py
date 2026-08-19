"""
Generates a sample products.xlsx you can use to test the pipeline, or as a
template for your own list. Run once: `python make_sample_input.py`
"""

import openpyxl

import config

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Products"
ws.cell(row=1, column=1, value=config.TITLE_COLUMN)

sample_titles = [
    "wireless bluetooth earbuds",
    "stainless steel watch band",
    "mini portable projector",
    "car phone mount",
    "led strip lights",
]

for i, t in enumerate(sample_titles, start=2):
    ws.cell(row=i, column=1, value=t)

wb.save(config.INPUT_FILE)
print(f"Wrote sample input file: {config.INPUT_FILE}")
