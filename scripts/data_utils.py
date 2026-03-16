import psycopg2
from psycopg2.extras import RealDictCursor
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
        conn = psycopg2.connect(
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST"),
        port=os.getenv("POSTGRES_PORT")
        )
        cur = conn.cursor(cursor_factory=RealDictCursor)
    except Exception as e:
        logger.error(f"An error occurred during connection to DB: {e}")
        raise e

    return conn, cur

def disconnect_from_db(conn, cur):
    try:
        cur.close()
        conn.close()
        logger.info(f"Disconected from DB.")
    except Exception as e:
        logger.error(f"An error occurred during disconection from DB: {e}")
        raise e
    
def create_schema(schema):
    conn,cur = None, None
    try:
        conn, cur = connect_to_db()

        sql_query = f"CREATE SCHEMA IF NOT EXISTS {schema};"

        cur.execute(sql_query)
        conn.commit()

        logger.info(f"Schema: {schema} created.")
    except Exception as e:
        logger.error(f"An error occurred during creating schema: {schema} Error: {e}")
        raise e
    finally:
        disconnect_from_db(conn, cur)
    
def create_tables(schema):
    conn,cur = None, None
    try:
        conn, cur = connect_to_db()

        if schema == 'raw':
            table = "raw_ingestion"
            sql_query = f"""
            CREATE TABLE IF NOT EXISTS {schema}.{table} (
                raw_id SERIAL PRIMARY KEY,
                source_name VARCHAR(50) NOT NULL,
                product_id INT,
                endpoint VARCHAR(200),
                payload JSONB NOT NULL,
                http_status INT,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
            cur.execute(sql_query)
            conn.commit()

        elif schema == 'staging':
            table = "lego_data_clean"
            sql_query = f"""
            CREATE TABLE IF NOT EXISTS {schema}.{table} (
                product_id INT,
                product_price DECIMAL(10,2),
                currency VARCHAR(5),
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
            cur.execute(sql_query)
            conn.commit()

            table = "bricklink_data_clean"
            sql_query = f"""
            CREATE TABLE IF NOT EXISTS {schema}.{table} (
                product_id INT,
                product_min_price DECIMAL(10,2),
                product_avg_price DECIMAL(10,2),
                product_max_price DECIMAL(10,2),
                currency VARCHAR(5),
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
            cur.execute(sql_query)
            conn.commit()

            table = "brickowl_data_clean"
            sql_query = f"""
            CREATE TABLE IF NOT EXISTS {schema}.{table} (
                product_id INT,
                product_min_price DECIMAL(10,2),
                product_avg_price DECIMAL(10,2),
                product_max_price DECIMAL(10,2),
                currency VARCHAR(5),
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
            cur.execute(sql_query)
            conn.commit()

        elif schema == 'dim':
            table = "products"
            sql_query = f"""
            CREATE TABLE IF NOT EXISTS {schema}.{table} (
                id SERIAL PRIMARY KEY,
                product_id INT NOT NULL UNIQUE,
                product_name VARCHAR(50) NOT NULL,
                product_type VARCHAR(50),
                theme VARCHAR(30),
                pieces_count INT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP
            );
            """
            cur.execute(sql_query)
            conn.commit()

            table = "shops"
            sql_query = f"""
            CREATE TABLE IF NOT EXISTS {schema}.{table} (
                shop_id SERIAL PRIMARY KEY,
                shop_name VARCHAR(50) NOT NULL UNIQUE,
                shop_code VARCHAR(50) NOT NULL UNIQUE,
                shop_base_url TEXT,
                shop_scrap_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP
            );
            """
            cur.execute(sql_query)
            conn.commit()

        else:
            table = "lego_price_daily_metrics"
            sql_query = f"""
            CREATE TABLE IF NOT EXISTS {schema}.{table} (
                id SERIAL PRIMARY KEY,
                product_id INT,
                product_name VARCHAR(100),
                product_type VARCHAR(20),
                theme VARCHAR(30),
                original_price DECIMAL(10,2),
                min_price DECIMAL(10,2),
                avg_price DECIMAL(10,2),
                max_price DECIMAL(10,2),
                currency VARCHAR(5),
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
            cur.execute(sql_query)
            conn.commit()

    except Exception as e:
        logger.error(f"An error occurred during creating table: {schema}.{table} Error: {e}")
        raise e
    finally:
        disconnect_from_db(conn, cur)

    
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
    return f"{slugify(product['product_name'])}-set-{product['product_id']}"

def insert_products():
    try:
        with open("./data/products.json", "r", encoding="utf-8") as f:
            products = json.load(f)
    except Exception as e:
        raise RuntimeError(f"Failed to load shops.json: {e}")

    conn, cur = connect_to_db()
    try:
        for product in products:
            # Load data
            base_url = "https://www.lego.com/en-us/product/"
            product_url = create_lego_slug(product)
            url = base_url + product_url

            # Scraping
            scraper = cloudscraper.create_scraper()
            response = scraper.get(url)
            soup = BeautifulSoup(response.text, "html.parser")

            pieces_div = soup.select_one('[data-test="pieces"]')
            pieces = pieces_div["aria-label"].split(":")[1]

            theme_div = soup.select_one('[id*="Brand"]')
            theme = theme_div["aria-label"].split(":")[1].replace("®", "").replace("™", "").strip()

            # save data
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
            conn.commit()
            print(f"Product: {product['product_name']} inserted.")
    except Exception as e:
        print(f"Insert for Product {product['product_name']} failed {e}")
    finally:
        disconnect_from_db(conn, cur)

def lego_price_daily_metrics():
    try:
        conn, cur = connect_to_db()
        query = "SELECT product_id, product_name, product_type, theme FROM dim.products;"
        cur.execute(query)
        products = cur.fetchall()

        for product in products:
            cur.execute( f"""
                SELECT
                    le.product_id,
                    le.product_price,
                    le.currency,
                    br.product_min_price AS br_product_min_price,
                    br.product_avg_price AS br_product_avg_price,
                    br.product_max_price AS br_product_max_price,
                    br.currency AS br_curr,
                    bo.product_min_price AS bo_product_min_price,
                    bo.product_avg_price AS bo_product_avg_price,
                    bo.product_max_price AS bo_product_max_price,
                    bo.currency AS bo_curr
                FROM staging.lego_data_clean AS le
                JOIN staging.bricklink_data_clean AS br
                ON le.product_id = br.product_id
                JOIN staging.brickowl_data_clean AS bo
                ON le.product_id = bo.product_id
                WHERE le.product_id = {str(product['product_id'])};
            """
            )
            row = cur.fetchone()

            # Min price
            prices = [
                currency_converter(row['br_product_min_price'], row['br_curr'], row['currency']),
                currency_converter(row['bo_product_min_price'], row['bo_curr'], row['currency'])
            ]
            prices = [p for p in prices if p is not None]
            min_price = min(prices) if prices else None

            # Avg price
            prices = [
                currency_converter(row['br_product_avg_price'], row['br_curr'], row['currency']),
                currency_converter(row['bo_product_avg_price'], row['bo_curr'], row['currency'])
            ]
            prices = [p for p in prices if p is not None]
            avg_price = sum(prices)/len(prices) if prices else None

            # Max price
            prices = [
                currency_converter(row['br_product_max_price'], row['br_curr'], row['currency']),
                currency_converter(row['bo_product_max_price'], row['bo_curr'], row['currency'])
            ]
            prices = [p for p in prices if p is not None]
            max_price = max(prices) if prices else None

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
        print(f"Failed to load product:{product['product_name']} Error: {e}")
    finally:
        disconnect_from_db(conn, cur)

def currency_converter(amount, from_curr, to_curr):
    c_rytes = CurrencyRates()
    rate = Decimal(c_rytes.get_rate(from_curr, to_curr))
    converted_amount = amount * rate
    return converted_amount

lego_price_daily_metrics()
