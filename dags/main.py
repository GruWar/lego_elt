from airflow import DAG
from airflow.operators.trigger_dagrun import TriggerDagRunOperator
import pendulum
from datetime import datetime, timedelta
from scripts.scrap_data import scrap_data
from scripts.clean_data import lego_data_clean, bricklink_data_clean, brickowl_data_clean
from scripts.data_utils import lego_price_daily_metrics, insert_products, insert_shops

# Define the local timezone
local_tz = pendulum.timezone("Europe/Prague")

# Default Args
default_args = {
    "owner": "barday",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "email": "barday@email.cz",
    # "retries": 1,
    # "retry_delay": timedelta(minutes=5),
    "max_active_runs": 1,
    "dagrun_timeout": timedelta(hours=1),
    "start_date": datetime(2025, 1, 1, tzinfo=local_tz),
    # "end_date": datetime(2025, 12, 31, tzinfo=local_tz),
}

with DAG(
    dag_id='insert_shops_dag',
    default_args=default_args,
    description='Insert new shops',
    schedule='0 10 * * *',
    catchup=False
) as dag_insert_shops:

    # Define tasks
    insert_new_shops = insert_shops()

    # Define dependencies
    insert_new_shops

with DAG(
    dag_id='scrap_dag',
    default_args=default_args,
    description='Insert new products and scrap data from all shops',
    schedule='0 14 * * *',
    catchup=False
) as dag_scrap:
    
    # Define tasks
    insert_new_products = insert_products()
    scrap_data_task = scrap_data()

    trigger_clean_data = TriggerDagRunOperator(
        task_id="trigger_clean_data",
        trigger_dag_id="clean_dag"
    )

    # Define dependencies
    insert_new_products >> scrap_data_task >> trigger_clean_data

with DAG(
    dag_id='clean_dag',
    default_args=default_args,
    description='Clean all today data from shops and create daily report',
    schedule='0 15 * * *',
    catchup=False
) as dag_clean:
    
    # Define tasks
    lego_clean_data = lego_data_clean()
    bricklink_clean_data = bricklink_data_clean()
    brickowl_clean_data = brickowl_data_clean()
    daily_metrics = lego_price_daily_metrics()

    # Define dependencies
    lego_clean_data >> bricklink_clean_data >> brickowl_clean_data >> daily_metrics
