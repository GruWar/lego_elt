from .data_utils import connect_to_db, disconnect_from_db, create_lego_slug, create_brickowl_slug
from playwright.sync_api import sync_playwright
import cloudscraper
import json
from airflow.decorators import task

def save_raw_to_db(url, response, status_code, shop, product_id):
    try:
        conn, cur = connect_to_db()
        html_content = response
        payload = {
        "html": html_content
        }
        cur.execute(
            """
            INSERT INTO raw.raw_ingestion (
                source_name,
                product_id,
                endpoint,
                payload,
                http_status
            )
            VALUES (%s, %s, %s, %s::jsonb, %s)
            """,
            (
                shop,
                product_id,
                url,
                json.dumps(payload),
                status_code
            )
        )
        conn.commit()
        print(f"{url}: Inserted")
    except Exception as e:
        print(f"Insert failed {e}")
    finally:
        disconnect_from_db(conn, cur)

@task
def scrap_data():
    try:
        conn, cur = connect_to_db()
        # Get shops
        query = "SELECT shop_code, shop_scrap_url FROM dim.shops;"
        cur.execute(query)
        shops = cur.fetchall()

        # Get products
        query = "SELECT product_id, product_name FROM dim.products;"
        cur.execute(query)
        products = cur.fetchall()

        # Scraping
        scraper = cloudscraper.create_scraper(
            browser={
                "browser": "chrome",
                "platform": "windows",
                "mobile": False
            }
        )
        for shop in shops:
            for product in products:
                try:
                    if shop["shop_code"] == "lego":
                        url = shop["shop_scrap_url"] + create_lego_slug(product)
                        response = scraper.get(url)
                        status_code = response.status_code
                        response = response.text
                    elif shop["shop_code"] == "bricklink":
                        url = shop["shop_scrap_url"] + str(product["product_id"]) + "#T=P"
                        with sync_playwright() as p:
                            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
                            page = browser.new_page()
                            resp = page.goto(url, wait_until="networkidle")
                            status_code = resp.status if resp else None
                            page.wait_for_timeout(1000)
                            response = page.content()
                            browser.close()
                    elif shop["shop_code"] == "brickowl":
                        url = shop["shop_scrap_url"] + create_brickowl_slug(product)
                        response = scraper.get(url)
                        status_code = response.status_code
                        response = response.text
                
                    if status_code != 200:
                        raise RuntimeError(f"Scraping failed: {status_code}")
                    save_raw_to_db(url, response, status_code, shop["shop_code"], product["product_id"])
                    
                except Exception as e:
                    print(f"Failed for {shop['shop_code']} - {product['product_id']}: {e}")
                    continue
    except Exception as e:
        print(f"Failed to scrap products: {e}")
    finally:
        disconnect_from_db(conn, cur)