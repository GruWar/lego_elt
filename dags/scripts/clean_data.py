from scripts.data_utils import connect_to_db, disconnect_from_db
from bs4 import BeautifulSoup
from airflow.decorators import task

@task
def lego_data_clean():
    try:
        conn, cur = connect_to_db()
        query = "SELECT * FROM raw.raw_ingestion where DATE(scraped_at) = CURRENT_DATE AND source_name = 'lego';"
        cur.execute(query)
        records = cur.fetchall()

        for record in records:

            # Get data
            payload = record["payload"]["html"]
            soup = BeautifulSoup(payload, "html.parser")
            price_tag = soup.select_one('[data-test="product-price-display-price"]')
            if price_tag:
                price_text = price_tag.text.strip()
                if price_text[0] == '$':
                    currency = 'USD'
                price = float(price_text[1:].replace(",", ""))


            # Save data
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
                    record["product_id"],
                    price,
                    currency
                )
            )
            conn.commit()
    
    except Exception as e:
        print(f"Failed to load product:{record['product_id']} Error: {e}")
    finally:
        disconnect_from_db(conn, cur)

@task
def bricklink_data_clean():
    try:
        conn, cur = connect_to_db()
        query = "SELECT * FROM raw.raw_ingestion where DATE(scraped_at) = CURRENT_DATE AND source_name = 'bricklink';"
        cur.execute(query)
        records = cur.fetchall()

        for record in records:

            # Get data
            payload = record["payload"]["html"]
            soup = BeautifulSoup(payload, "html.parser")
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
                    record["product_id"],
                    data['min_price']['value'],
                    data['avg_price']['value'],
                    data['max_price']['value'],
                    data['min_price']['currency']
                )
            )
            conn.commit()
    
    except Exception as e:
        print(f"Failed to load product:{record['product_id']} Error: {e}")
    finally:
        disconnect_from_db(conn, cur)

@task
def brickowl_data_clean():
    try:
        conn, cur = connect_to_db()
        query = "SELECT * FROM raw.raw_ingestion where DATE(scraped_at) = CURRENT_DATE AND source_name = 'brickowl';"
        cur.execute(query)
        records = cur.fetchall()

        for record in records:

            # Get data
            payload = record["payload"]["html"]
            soup = BeautifulSoup(payload, "html.parser")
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

            # Save data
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
                    record["product_id"],
                    min_price,
                    avg_price,
                    max_price,
                    currency
                )
            )
            conn.commit()
    
    except Exception as e:
        print(f"Failed to load product:{record['product_id']} Error: {e}")
    finally:
        disconnect_from_db(conn, cur)