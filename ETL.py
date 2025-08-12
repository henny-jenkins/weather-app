import pandas as pd
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dataclasses import dataclass
from tabulate import tabulate
import os
from dotenv import load_dotenv
import requests
from datetime import datetime, timezone


@dataclass
class DBConfig:
    user: str
    password: str
    name: str = "postgres"
    host: str = "localhost"
    port: int = 5432


def main():
    API_KEY = os.getenv("OPENWEATHER_API_KEY")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    city = "Boston"

    url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&units=imperial"

    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        obs_time = datetime.fromtimestamp(data['dt'], tz=timezone.utc)
        temp = data['main']['temp']
        humidity = data['main']['humidity']
        print(f"{city} temperature: {data['main']['temp']}°F, {data['weather'][0]['description']}")
    else:
        print(f"Error {response.status_code}: {response.text}")

    # connect to the default database
    default_db = DBConfig(user=DB_USER, password=DB_PASSWORD)
    conn = psycopg2.connect(
            dbname=default_db.name,
            user=default_db.user,
            password=default_db.password,
            host=default_db.host,
            port=default_db.port,
            )

    # create the weather database if necessary
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname='weather';")
    exists = cur.fetchone()
    if not exists:
        cur.execute("CREATE DATABASE weather;")
        print("Weather database created")
    else:
        print("Weather database already exists")
    cur.close()
    conn.close()


    # connect to the weather database
    weather_db = DBConfig(user=DB_USER, password=DB_PASSWORD, name="weather")
    conn = psycopg2.connect(
            dbname=weather_db.name,
            user=weather_db.user,
            password=weather_db.password,
            host=weather_db.host,
            port=weather_db.port,
            )

    # create the boston table if needed
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS boston_data (
    location TEXT,
    observation_time TIMESTAMP WITH TIME ZONE,
    temperature NUMERIC,
    humidity NUMERIC,
    PRIMARY KEY (location, observation_time)
    );
    """
    cur = conn.cursor()     # create a cursor
    cur.execute(create_table_sql)
    conn.commit()

    # insert the weather data into the DB from the API
    cur.execute("""
        INSERT INTO boston_data (location, observation_time, temperature, humidity)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (location, observation_time) DO NOTHING;
    """, (city, obs_time, temp, humidity))

    conn.commit()   # save the changes to the db
    print("data inserted into table")

def run_query(query_str: str, db: DBConfig) -> str:
    conn = psycopg2.connect(
            dbname=db.name,
            user=db.user,
            password=db.password,
            host=db.host,
            port=db.port,
            )
    print(f"query: opening {db.name} DB")
    cur = conn.cursor()
    cur.execute(query_str)
    results = cur.fetchall()
    colnames = [desc[0] for desc in cur.description]    # get column names
    cur.close()
    conn.close()
    print(f"query: closed {db.name} DB")
    return colnames, results


if __name__ == "__main__":
    load_dotenv()       # load env vars
    main()

    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    weather_db = DBConfig(user=DB_USER, password=DB_PASSWORD, name="weather")
    ex_query_str = """
    SELECT COUNT(*) FROM boston_data;
    """
    columns, rows = run_query(ex_query_str, db = weather_db)
    print(tabulate(rows, headers=columns, tablefmt="pretty"))
