import psycopg2
from psycopg2.extras import RealDictCursor
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.decorators import task
from dotenv import load_dotenv
import os
import logging
import json
from slugify import slugify
import cloudscraper
from bs4 import BeautifulSoup
from forex_python.converter import CurrencyRates
from decimal import Decimal


logger = logging.getLogger(__name__)
load_dotenv()

def connect_to_db():
    try:
        hook = PostgresHook(postgres_conn_id="postgres_db_lego_elt", database="lego_db")
        conn = hook.get_conn()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        return conn, cur
    except Exception as e:
        logger.error(f"An error occurred during connection to DB: {e}")
        raise e

def disconnect_from_db(conn, cur):
    try:
        cur.close()
        conn.close()
        logger.info(f"Disconected from DB.")
    except Exception as e:
        logger.error(f"An error occurred during disconection from DB: {e}")
        raise e

@task  
def insert_shops():
    try:
        with open("./data/shops.json", "r", encoding="utf-8") as f:
            shops = json.load(f)
    except Exception as e:
        raise RuntimeError(f"Failed to load shops.json: {e}")
    
    conn, cur = connect_to_db()
    try:
        for shop in shops:
            cur.execute(
                """
                INSERT INTO dim.shops (
                    shop_name,
                    shop_code,
                    shop_base_url,
                    shop_scrap_url
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (shop_name) DO NOTHING
                """,
                (
                    shop["shop_name"],
                    shop["shop_code"],
                    shop["shop_base_url"],
                    shop["shop_scrap_url"]
                )
            )
            conn.commit()
            print(f"Shop: {shop['shop_name']} inserted.")
    except Exception as e:
        print(f"Insert for shop {shop['shop_name']} failed {e}")
    finally:
        disconnect_from_db(conn, cur)

def get_shop(shop):
    conn, cur = connect_to_db()
    try:
        query = "SELECT * FROM dim.shops WHERE shop_code = %s;"
        cur.execute(query, (shop,))
        row = cur.fetchone()
        return row
    except Exception as e:
        print(f"Failed to get a shop: {shop} {e}")
    finally:
        disconnect_from_db(conn, cur)

def create_lego_slug(product):
    return f"{slugify(product['product_name'])}-{product['product_id']}"

def create_brickowl_slug(product):
    product['product_name'] = product['product_name'].replace("û", "-")
    slug = f"{slugify(product['product_name'])}-set-{product['product_id']}"
    return slug

@task
def insert_products():
    try:
        with open("./data/products.json", "r", encoding="utf-8") as f:
            products = json.load(f)
    except Exception as e:
        raise RuntimeError(f"Failed to load products.json: {e}")

    conn, cur = connect_to_db()

    try:
        base_url = "https://www.lego.com/en-us/product/"
        scraper = cloudscraper.create_scraper()

        for product in products:
            try:
                cur.execute("SAVEPOINT before_product")

                # URL
                product_url = create_lego_slug(product)
                url = base_url + product_url

                # Request
                response = scraper.get(url)
                soup = BeautifulSoup(response.text, "html.parser")

                # Pieces
                pieces_div = soup.select_one('[data-test="pieces"]')
                if not pieces_div or "aria-label" not in pieces_div.attrs:
                    raise ValueError("Pieces not found")

                pieces = pieces_div["aria-label"].split(":")[1].strip()

                # Theme
                theme = None
                theme_links = soup.select('a[data-skroll="TextLink"]')

                for el in theme_links:
                    href = el.get("href", "")
                    if "/themes/" in href:
                        theme = el.text.strip()
                        break

                if theme:
                    theme = (
                        theme
                        .replace("®", "")
                        .replace("™", "")
                        .strip()
                    )

                # Insert
                cur.execute(
                    """
                    INSERT INTO dim.products (
                        product_id,
                        product_name,
                        product_type,
                        theme,
                        pieces_count
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (product_id) DO NOTHING
                    """,
                    (
                        product["product_id"],
                        product["product_name"],
                        "Set",
                        theme,
                        pieces
                    )
                )

                print(f"Product: {product['product_name']} inserted")

            except Exception as e:
                cur.execute("ROLLBACK TO SAVEPOINT before_product")
                print(f"Product {product.get('product_name', 'UNKNOWN')} failed: {e}")

        conn.commit()

    except Exception as e:
        conn.rollback()
        print(f"Fatal error: {e}")

    finally:
        disconnect_from_db(conn, cur)


c_rates = CurrencyRates()
rate_cache = {}

def get_rate(from_curr, to_curr):
    if from_curr == to_curr:
        return Decimal(1)

    key = (from_curr, to_curr)

    if key not in rate_cache:
        rate_cache[key] = Decimal(c_rates.get_rate(from_curr, to_curr))

    return rate_cache[key]


def convert(amount, rate):
    if amount is None:
        return None
    return amount * rate


def compute_metrics(values):
    values = [v for v in values if v is not None]
    if not values:
        return None, None, None
    return min(values), sum(values) / len(values), max(values)

@task
def lego_price_daily_metrics():
    conn, cur = None, None

    try:
        conn, cur = connect_to_db()

        cur.execute("""
            SELECT product_id, product_name, product_type, theme
            FROM dim.products;
        """)
        products = cur.fetchall()

        for product in products:
            cur.execute(f"""
                SELECT
                    le.product_id,
                    le.product_price,
                    le.currency,

                    br.product_min_price AS br_min,
                    br.product_avg_price AS br_avg,
                    br.product_max_price AS br_max,
                    br.currency AS br_curr,

                    bo.product_min_price AS bo_min,
                    bo.product_avg_price AS bo_avg,
                    bo.product_max_price AS bo_max,
                    bo.currency AS bo_curr

                FROM staging.lego_data_clean AS le
                JOIN staging.bricklink_data_clean AS br
                    ON le.product_id = br.product_id
                JOIN staging.brickowl_data_clean AS bo
                    ON le.product_id = bo.product_id

                WHERE le.product_id = %s
                AND DATE(le.fetched_at) = CURRENT_DATE
                AND DATE(br.fetched_at) = CURRENT_DATE
                AND DATE(bo.fetched_at) = CURRENT_DATE;
            """, (product['product_id'],))

            row = cur.fetchone()

            if not row:
                continue

            rate_br = get_rate(row['br_curr'], row['currency'])
            rate_bo = get_rate(row['bo_curr'], row['currency'])

            br_prices = [
                convert(row['br_min'], rate_br),
                convert(row['br_avg'], rate_br),
                convert(row['br_max'], rate_br),
            ]

            bo_prices = [
                convert(row['bo_min'], rate_bo),
                convert(row['bo_avg'], rate_bo),
                convert(row['bo_max'], rate_bo),
            ]

            min_price, _, _ = compute_metrics([br_prices[0], bo_prices[0]])
            _, avg_price, _ = compute_metrics([br_prices[1], bo_prices[1]])
            _, _, max_price = compute_metrics([br_prices[2], bo_prices[2]])

            cur.execute(
                """
                INSERT INTO fact.lego_price_daily_metrics (
                    product_id,
                    product_name,
                    product_type,
                    theme,
                    original_price,
                    min_price,
                    avg_price,
                    max_price,
                    currency
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    product['product_id'],
                    product['product_name'],
                    product['product_type'],
                    product['theme'],
                    row['product_price'],
                    min_price,
                    avg_price,
                    max_price,
                    row['currency']
                )
            )

        conn.commit()

    except Exception as e:
        print(f"Failed to load product: {product.get('product_name', 'UNKNOWN')} Error: {e}")

    finally:
        if conn and cur:
            disconnect_from_db(conn, cur)
