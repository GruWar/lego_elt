import cloudscraper
from data_utils import connect_to_db, disconnect_from_db, get_shop
import json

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

scrap_data("venusaur-charizard-and-blastoise-72153", "lego")
scrap_data(f"?S=72153-1&name=Venusaur,%20Charizard%20and%20Blastoise&category=%5BPok�mon%5D#T=P", "bricklink")
scrap_data("lego-venusaur-charizard-and-blastoise-set-72153", "brickowl")
