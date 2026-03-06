import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
import os
import logging
import json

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

        disconnect_from_db(conn, cur)
        logger.info(f"Schema: {schema} created.")
    except Exception as e:
        logger.error(f"An error occurred during creating schema: {schema} Error: {e}")
        raise e
    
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
                product_name TEXT,
                category TEXT,
                brick_count INT,
                product_price DECIMAL(10,2),
                currency TEXT,
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
            cur.execute(sql_query)
            conn.commit()

        elif schema == 'dim':
            table = "products"
            sql_query = f"""
            CREATE TABLE IF NOT EXISTS {schema}.{table} (
                id BIGINT PRIMARY KEY,
                product_id INT NOT NULL UNIQUE,
                product_name VARCHAR(50) NOT NULL,
                product_type VARCHAR(50),
                category VARCHAR(20),
                brick_count INT,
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
                product_name TEXT,
                category TEXT,
                brick_count INT,
                product_price DECIMAL(10,2),
                currency TEXT,
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
            cur.execute(sql_query)
            conn.commit()

        disconnect_from_db(conn, cur)
    except Exception as e:
        logger.error(f"An error occurred during creating table: {schema}.{table} Error: {e}")
        raise e
    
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
            print(f"Shop: {shop['shop_name']} inserted.")
    except Exception as e:
        print(f"Insert for shop {shop['shop_name']} failed {e}")
    finally:
        conn.commit()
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