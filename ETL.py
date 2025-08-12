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

def get_connection(db_config: DBConfig):
    """ function to return DB connection object """
    conn = psycopg2.connect(
        dbname=db_config.name,
        user=db_config.user,
        password=db_config.password,
        host=db_config.host,
        port=db_config.port,
    )
    return conn

def ensure_db_exists(conn_default):
    """ function to ensure the weather DB exists """
    conn_default.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    with conn_default.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname='weather';")
        exists = cur.fetchone()
        if not exists:
            cur.execute("CREATE DATABASE weather;")
            print("Weather database created")
        else:
            print("Weather database already exists")

def ensure_table_exists(conn_weather):
    """ function to ensure the weather table exists in the weather DB """
    # create the weather table if needed
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS weather_data (
    location TEXT,
    observation_time TIMESTAMP WITH TIME ZONE,
    temperature NUMERIC,
    humidity NUMERIC,
    PRIMARY KEY (location, observation_time)
    );
    """
    with conn_weather.cursor() as cur:
        cur.execute(create_table_sql)
        conn_weather.commit()


def fetch_weather(city: str, api_key: str) -> tuple[float, int, datetime] | None:
    """ function to fetch weather data from API """
    url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=imperial"

    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        obs_time = datetime.fromtimestamp(data['dt'], tz=timezone.utc)
        temp = data['main']['temp']
        humidity = data['main']['humidity']
        print(f"{city} temperature: {data['main']['temp']}°F, {data['weather'][0]['description']}")
        return (temp, humidity, obs_time)
    else:
        print(f"Error {response.status_code}: {response.text}")
        return None

def insert_weather(api_data: tuple | None, city: str, conn_weather):
    """ function to insert weather API data into weather DB """
    if api_data is None:
        # check that the API call was successful
        print("API data is empty")
        return

    temp, humidity, obs_time = api_data
    with conn_weather.cursor() as cur:
        cur.execute("""
            INSERT INTO weather_data (location, observation_time, temperature, humidity)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (location, observation_time) DO NOTHING;
        """, (city, obs_time, temp, humidity))
        print(f"data inserted into table for {city}")


def refresh_db(api_key: str, db_user: str, db_password: str):
    # define db configurations
    default_db = DBConfig(user=db_user, password=db_password)
    weather_db = DBConfig(user=db_user, password=db_password, name="weather")

    # open default db connection
    with get_connection(default_db) as conn_default:
        ensure_db_exists(conn_default)

    # open weather db connection
    with get_connection(weather_db) as conn_weather:
        ensure_table_exists(conn_weather)

        cities = ["New York", "Boston", "Chicago"]
        for city in cities:
            api_data = fetch_weather(city, api_key)
            insert_weather(api_data, city, conn_weather)

        # write the changes and close the connection
        conn_weather.commit()

def run_query(query_str: str, conn_weather) -> str:
    print("query: opening DB")
    with conn_weather.cursor() as cur:
        cur.execute(query_str)
        results = cur.fetchall()
        colnames = [desc[0] for desc in cur.description]    # get column names
    print("query: closed DB")
    return colnames, results


if __name__ == "__main__":
    load_dotenv()       # load env vars
    API_KEY = os.getenv("OPENWEATHER_API_KEY")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")

    refresh_db(API_KEY, DB_USER, DB_PASSWORD)        # pull fresh data from API and write to DB

    weather_db = DBConfig(user=DB_USER, password=DB_PASSWORD, name="weather")
    ex_query_str = """
    SELECT temperature, observation_time, location from weather_data
    ORDER BY location;
    """
    with get_connection(weather_db) as conn_weather:
        columns, rows = run_query(ex_query_str, conn_weather)
    print(tabulate(rows, headers=columns, tablefmt="pretty"))
