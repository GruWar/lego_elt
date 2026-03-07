import cloudscraper
from data_utils import connect_to_db, disconnect_from_db, get_shop, create_lego_slug, create_brickowl_slug
import json
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

def save_raw_to_db(url, response, shop):
    conn, cur = connect_to_db()
    try:
        html_content = response.text
        payload = {
        "html": html_content
        }
        cur.execute(
            """
            INSERT INTO raw.raw_ingestion (
                source_name,
                endpoint,
                payload,
                http_status
            )
            VALUES (%s, %s, %s::jsonb, %s)
            """,
            (
                shop,
                url,
                json.dumps(payload),
                response.status_code
            )
        )
        conn.commit()
        print(f"Inserted")
    except Exception as e:
        print(f"Insert failed {e}")
    finally:
        disconnect_from_db(conn, cur)

def scrap_data(product, shop):
    # Get shop url
    scrap_url = get_shop(shop)['shop_scrap_url']
    if shop == "lego":
        url = scrap_url + product
    elif shop == "bricklink":
        url = scrap_url + product
    elif shop == "brickowl":
        url = scrap_url + product
    else:
        pass
    # Scraping
    scraper = cloudscraper.create_scraper()
    response = scraper.get(url)

    if response.status_code != 200:
        raise RuntimeError(f"Scraping failed: {response.status_code}")
    save_raw_to_db(url, response, shop)

def lego_data_clean():
    conn, cur = connect_to_db()
    try:
        query = "SELECT product_id, product_name FROM dim.products;"
        cur.execute(query)
        products = cur.fetchall()

        for product in products:
            # Load data
            base_url = "https://www.lego.com/en-us/product/"
            product_url = create_lego_slug(product)
            url = base_url + product_url

            # Scraping
            scraper = cloudscraper.create_scraper()
            response = scraper.get(url)
            soup = BeautifulSoup(response.text, "html.parser")
            price_tag = soup.select_one('[data-test="product-price-display-price"]')
            if price_tag:
                price_text = price_tag.text.strip()
                if price_text[0] == '$':
                    currency = 'USD'
                price = float(price_text[1:].replace(",", ""))

            cur.execute(
                """
                INSERT INTO staging.lego_data_clean (
                    product_id,
                    product_price,
                    currency
                )
                VALUES (%s, %s, %s)
                """,
                (
                    product["product_id"],
                    price,
                    currency
                )
            )
            conn.commit()
    
    except Exception as e:
        print(f"Failed to load products: {e}")
    finally:
        disconnect_from_db(conn, cur)

def bricklink_data_clean():
    conn, cur = connect_to_db()
    try:
        query = "SELECT product_id, product_name FROM dim.products;"
        cur.execute(query)
        products = cur.fetchall()

        for product in products:
            url = f"https://www.bricklink.com/v2/catalog/catalogitem.page?S={product['product_id']}#T=P"

            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
                page = browser.new_page()
                page.goto(url, wait_until="networkidle")
                page.wait_for_timeout(1000)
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

            cur.execute(
                """
                INSERT INTO staging.bricklink_data_clean (
                    product_id,
                    product_min_price,
                    product_avg_price,
                    product_max_price,
                    currency
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    product["product_id"],
                    data['min_price']['value'],
                    data['avg_price']['value'],
                    data['max_price']['value'],
                    data['min_price']['currency']
                )
            )
            conn.commit()
    
    except Exception as e:
        print(f"Failed to load product:{product['product_name']} Error: {e}")
    finally:
        disconnect_from_db(conn, cur)

def brickowl_data_clean():
    conn, cur = connect_to_db()
    try:
        query = "SELECT product_id, product_name FROM dim.products;"
        cur.execute(query)
        products = cur.fetchall()

        for product in products:
            # Load data
            base_url = "https://www.brickowl.com/catalog/lego-"
            product_url = create_brickowl_slug(product)
            url = base_url + product_url

            # Scraping
            scraper = cloudscraper.create_scraper(
                browser={
                    "browser": "chrome",
                    "platform": "windows",
                    "mobile": False
                }
            )

            response = scraper.get(url)
            soup = BeautifulSoup(response.text, "html.parser")
            year = None
            info_table = soup.find("table", class_="item-right-table")

            for row in info_table.find_all("tr"):
                cols = row.find_all("td")
                if len(cols) >= 2 and "Year" in cols[0].get_text():
                    year = cols[1].get_text(strip=True)

            prices = []
            currency = None

            buy_table = soup.find("table", class_="buy-table")

            for row in buy_table.find("tbody").find_all("tr"):
                cols = row.find_all("td")

                if len(cols) >= 5:
                    price_tag = cols[4].find("span", class_="price")

                    if price_tag:
                        price_text = price_tag.get_text(strip=True)

                        curre, value = price_text.split()

                        if currency is None:
                            currency = curre
                            if currency == 'Kč':
                                currency = 'CZK'

                        price = float(value.replace(",", ""))
                        prices.append(price)
            min_price = min(prices)
            max_price = max(prices)
            total = 0
            for val in prices:
                total += val

            avg_price = total / len(prices)
            cur.execute(
                """
                INSERT INTO staging.brickowl_data_clean (
                    product_id,
                    product_min_price,
                    product_avg_price,
                    product_max_price,
                    currency
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    product["product_id"],
                    min_price,
                    avg_price,
                    max_price,
                    currency
                )
            )
            conn.commit()
    
    except Exception as e:
        print(f"Failed to load product:{product['product_name']} Error: {e}")
    finally:
        disconnect_from_db(conn, cur)

lego_data_clean()
bricklink_data_clean()
brickowl_data_clean()
