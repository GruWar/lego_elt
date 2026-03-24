## 📌 Overview

This project implements an end-to-end ELT pipeline focused on collecting and analyzing LEGO product pricing data across multiple marketplaces.

The pipeline is designed to track price differences between official LEGO prices and secondary market platforms, enabling insights into pricing trends, resale value, and market dynamics.

---

## 📊 Data Sources

The data is collected using web scraping techniques from multiple sources:

- **LEGO official website** – provides original retail prices and product metadata  
- **BrickLink** – one of the largest secondary marketplaces for LEGO products  
- **BrickOwl** – alternative marketplace with additional pricing data  

Web scraping was chosen over official APIs due to access limitations and approval requirements, allowing for a more flexible and independent data ingestion process.

---

## ⚙️ Configuration

The list of tracked products and target marketplaces is defined in a **JSON configuration file**.

This allows:
- Easy addition/removal of products
- Flexible extension to new marketplaces
- Separation of configuration from pipeline logic

---

## 🔄 Data Ingestion Strategy

- Data is collected on a **daily basis**
- Orchestrated using **Apache Airflow**
- Each run extracts current product prices and metadata from all sources
- Data is stored in a raw format before further processing

This approach enables tracking historical price changes and building time-series datasets for analysis.

---

## 🏗️ Architecture

The pipeline follows a layered ELT architecture with clear separation between ingestion and transformation stages.

---

### 🧱 Data Storage

All data is stored in a **PostgreSQL** database, which serves as the central data warehouse for the project.

---

### 🔄 Processing Flow

[Web Scraping] → [Raw Layer] → [Staging Layer] → [Data Modeling (Fact/Dim)] → [Analytics Ready Data]

---

### 📚 Data Layers

#### **Raw Layer**
- Stores ingested data in its original format
- No transformations applied
- Serves as a source of truth for reprocessing

#### **Staging Layer**
- Data is cleaned and standardized
- Handles:
  - Data type normalization
  - Basic deduplication
  - Schema alignment across sources

#### **Core Layer (Fact & Dimension Tables)**

- **Fact tables**
  - Store measurable events (e.g. product prices over time)
  - Designed for analytical queries and time-series analysis

- **Dimension tables**
  - Contain descriptive attributes (e.g. product details, marketplace info)
  - Enable filtering and aggregation

This modeling approach follows standard data warehousing practices and enables efficient analytical queries.

---

### ⚙️ Transformation

- Implemented in **Python**
- Responsible for:
  - Cleaning scraped data
  - Merging multiple sources
  - Building structured data models

---

### 🐳 Infrastructure

The entire pipeline is containerized using **Docker**, ensuring:

- Reproducibility across environments
- Easy setup and deployment
- Isolation of dependencies

---

### ⏱️ Orchestration

- Managed by **Apache Airflow**
- Executes daily pipeline runs
- Handles task dependencies and scheduling

---

## 🧰 Tech Stack

- **Python** – data extraction and transformation
- **PostgreSQL** – data warehouse
- **Apache Airflow** – pipeline orchestration
- **Docker** – containerization and environment management

All Python dependencies are managed via a `requirements.txt` file.

---

## ▶️ Getting Started

### 📋 Prerequisites

- Docker
- Docker Compose

---

### ⚙️ Setup & Installation

1. Clone the repository:

```bash
git clone https://github.com/GruWar/lego_elt.git
cd elt-pipeline
```

2. Build the Airflow environment:

Due to additional Python dependencies required for scraping and transformations, a custom Docker image must be built:

```bash
docker-compose build
```

🚀 Run the Pipeline

Start the services:
```bash
docker-compose up
```

This will start:

- Apache Airflow
- PostgreSQL database

🌐 Access Airflow

- Once running, open:
http://localhost:8080

From there, you can:

- Trigger DAGs manually
- Monitor pipeline runs
- Inspect task execution

🔁 Pipeline Execution

The pipeline is scheduled to run daily

It can also be triggered manually via the Airflow UI

---

## 💡 Key Features

- **Unified Pricing View**
  - Aggregates data from multiple LEGO marketplaces into a single table
  - Eliminates the need to manually track multiple platforms

- **Daily Price Tracking**
  - Automatically collects and stores historical price data
  - Enables time-series analysis of price trends

- **Multi-Source Data Integration**
  - Combines data from official and secondary marketplaces
  - Allows comparison between retail and resale prices

- **Layered Data Model**
  - Structured into raw, staging, and fact/dimension layers
  - Optimized for analytical queries

- **Config-Driven Pipeline**
  - Products and sources defined in JSON configuration
  - Easily extendable without modifying code

---

## ⚠️ Challenges & Solutions

### 🕷️ Dynamic Web Scraping

Many target websites load product data dynamically using JavaScript, making traditional scraping approaches ineffective.

- **Problem**
  - Libraries like BeautifulSoup cannot access dynamically rendered content

- **Solution**
  - Implemented scraping using **Selenium**
  - Enabled interaction with fully rendered pages
  - Ensured accurate extraction of prices and product data

---

## 🚧 Future Improvements

- Add more marketplaces and data sources
- Implement price anomaly detection (e.g. unusually low/high prices)
- Introduce alerting system (e.g. notify when price drops)
- Optimize scraping performance and reduce execution time
- Deploy pipeline to cloud environment (AWS/GCP/Azure)
