
-- Create schemas
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS dim;
CREATE SCHEMA IF NOT EXISTS fact;

-- Create tables
CREATE TABLE IF NOT EXISTS raw.raw_ingestion (
	raw_id SERIAL PRIMARY KEY,
	source_name VARCHAR(50) NOT NULL,
	product_id INT,
	endpoint VARCHAR(200),
	payload JSONB NOT NULL,
	http_status INT,
	scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staging.lego_data_clean (
	product_id INT,
	product_price DECIMAL(10,2),
	currency VARCHAR(5),
	fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staging.bricklink_data_clean (
	product_id INT,
	product_min_price DECIMAL(10,2),
	product_avg_price DECIMAL(10,2),
	product_max_price DECIMAL(10,2),
	currency VARCHAR(5),
	fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staging.brickowl_data_clean (
	product_id INT,
	product_min_price DECIMAL(10,2),
	product_avg_price DECIMAL(10,2),
	product_max_price DECIMAL(10,2),
	currency VARCHAR(5),
	fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dim.products (
	id SERIAL PRIMARY KEY,
	product_id INT NOT NULL UNIQUE,
	product_name VARCHAR(50) NOT NULL,
	product_type VARCHAR(50),
	theme VARCHAR(30),
	pieces_count INT,
	created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
	updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dim.shops (
	shop_id SERIAL PRIMARY KEY,
	shop_name VARCHAR(50) NOT NULL UNIQUE,
	shop_code VARCHAR(50) NOT NULL UNIQUE,
	shop_base_url TEXT,
	shop_scrap_url TEXT,
	created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
	updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS fact.lego_price_daily_metrics (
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

-- Create indexes
CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_raw_ingestion_per_day
ON raw.raw_ingestion (product_id, source_name, date(scraped_at));

CREATE UNIQUE INDEX IF NOT EXISTS idx_lego_data_clean_per_day
ON staging.lego_data_clean (product_id, date(fetched_at));

CREATE UNIQUE INDEX IF NOT EXISTS idx_bricklink_data_clean_per_day
ON staging.bricklink_data_clean (product_id, date(fetched_at));

CREATE UNIQUE INDEX IF NOT EXISTS idx_brickowl_data_clean_per_day
ON staging.brickowl_data_clean (product_id, date(fetched_at));

CREATE UNIQUE INDEX IF NOT EXISTS idx_lego_price_metrics_per_day
ON fact.lego_price_daily_metrics (product_id, date(fetched_at));