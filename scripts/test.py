from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

def scrape_current_new_summary_with_currency(set_id):
    url = f"https://www.bricklink.com/v2/catalog/catalogitem.page?S={set_id}#T=P"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
        page = browser.new_page()
        page.goto(url, wait_until="networkidle")
        page.wait_for_timeout(5000)  # počkej 5s, aby se tabulka vykreslila
        html = page.content()
        browser.close()

    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", class_="pcipgSummaryTable")

    key_map = {
        "Total Lots": "total_lots",
        "Total Qty": "total_qty",
        "Min Price": "min_price",
        "Avg Price": "avg_price",
        "Qty Avg Price": "qty_avg_price",
        "Max Price": "max_price"
    }

    data = {}
    for row in table.find_all("tr"):
        tds = row.find_all("td")
        if len(tds) != 2:
            continue
        orig_key = tds[0].get_text(strip=True).replace(":", "")
        value_text = tds[1].get_text(strip=True)

        key = key_map.get(orig_key)
        if not key:
            continue

        # rozdělit měnu a hodnotu
        if " " in value_text:
            currency, value = value_text.split(" ", 1)
            value = float(value.replace(",", ""))
            data[key] = {"value": value, "currency": currency}
        else:
            data[key] = {"value": int(value_text.replace(",", "")), "currency": None}

    return data

# test
summary = scrape_current_new_summary_with_currency("10365-1")
print(summary['min_price']['value'])