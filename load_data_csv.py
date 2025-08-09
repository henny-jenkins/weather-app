import pandas as pd
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dataclasses import dataclass
from tabulate import tabulate
import os


@dataclass
class DBConfig:
    name: str = "postgres"
    user: str = "postgres"
    password: str = "mypassword"
    host: str = "localhost"
    port: int = 5432

def main():
    csv_file = "yellow_tripdata_2025-06.csv"
    if not os.path.exists(csv_file):
        df = pd.read_parquet("yellow_tripdata_2025-06.parquet")
        df.to_csv(csv_file, index=False)
        print(f"saved CSV to {csv_file}")
    else:
        print(f"{csv_file} already exists")

# connect to the default database
    default_db = DBConfig()
    conn = psycopg2.connect(
            dbname=default_db.name,
            user=default_db.user,
            password=default_db.password,
            host=default_db.host,
            port=default_db.port,
            )

# create a cursor in the database
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM pg_database WHERE datname='ny_taxi';")
    exists = cur.fetchone()
    if not exists:
        cur.execute("CREATE DATABASE ny_taxi;")
        print("Database ny_taxi created")
    else:
        print("Database ny_taxi already exists")

    cur.close()
    conn.close()


# connect to the ny_taxi database
    ny_taxi_db = DBConfig(name="ny_taxi")
    conn = psycopg2.connect(
            dbname=ny_taxi_db.name,
            user=ny_taxi_db.user,
            password=ny_taxi_db.password,
            host=ny_taxi_db.host,
            port=ny_taxi_db.port,
            )

# check if the yellow_taxi_data table exists -> create if not
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS yellow_taxi_data (
    VendorID INTEGER,
    tpep_pickup_datetime TIMESTAMP,
    tpep_dropoff_datetime TIMESTAMP,
    passenger_count NUMERIC,
    trip_distance NUMERIC,
    RatecodeID NUMERIC,
    store_and_fwd_flag TEXT,
    PULocationID INTEGER,
    DOLocationID INTEGER,
    payment_type INTEGER,
    fare_amount NUMERIC,
    extra NUMERIC,
    mta_tax NUMERIC,
    tip_amount NUMERIC,
    tolls_amount NUMERIC,
    improvement_surcharge NUMERIC,
    total_amount NUMERIC,
    congestion_surcharge NUMERIC,
    Airport_fee NUMERIC,
    cbd_congestion_fee NUMERIC
    );
    """

    cur = conn.cursor()     # create a cursor
    cur.execute(create_table_sql)
    conn.commit()

# Clear old data before loading new
    cur.execute("TRUNCATE TABLE yellow_taxi_data;")
    conn.commit()

    with open(csv_file, 'r') as f:
        next(f) # skip header
        cur.copy_expert("COPY yellow_taxi_data FROM STDIN WITH CSV", f) # copy the data from the csv to the database

    conn.commit()   # save all the changes to the database
    cur.close()
    conn.close()
    print("closed ny_taxi db connection")


def run_query(query_str: str, db: DBConfig) -> str:
    conn = psycopg2.connect(
            dbname=db.name,
            user=db.user,
            password=db.password,
            host=db.host,
            port=db.port,
            )
    print(f"opening DB connection for {db.name}")
    cur = conn.cursor()
    cur.execute(query_str)
    results = cur.fetchall()
    colnames = [desc[0] for desc in cur.description]    # get column names
    cur.close()
    conn.close()
    print(f"closed DB connection for {db.name}")
    return colnames, results


if __name__ == "__main__":
    main()
    ny_taxi_db = DBConfig(name="ny_taxi")   # create the dbconfig

    ex_query_str = """
    SELECT passenger_count, AVG(total_amount) AS avg_fare
    FROM yellow_taxi_data
    GROUP BY passenger_count
    ORDER BY passenger_count;
    """
    columns, rows = run_query(ex_query_str, db = ny_taxi_db)
    print(tabulate(rows, headers=columns, tablefmt="pretty"))
