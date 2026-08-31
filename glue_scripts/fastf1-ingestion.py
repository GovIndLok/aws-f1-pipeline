import sys
import os
import io
import time
from datetime import datetime

import boto3
import requests
import pandas as pd
from awsglue.utils import getResolvedOptions


BASE_URL = "https://api.jolpi.ca/ergast/f1"

TABLE_KEY_MAP = {
    "circuits": ("CircuitTable", "Circuits"),
    "constructors": ("ConstructorTable", "Constructors"),
    "drivers": ("DriverTable", "Drivers"),
    "races": ("RaceTable", "Races"),
    "results": ("RaceTable", "Races"),
    "sprint": ("RaceTable", "Races"),
    "qualifying": ("RaceTable", "Races"),
    "pitstops": ("RaceTable", "Races"),
    "laps": ("RaceTable", "Races"),
}


def get_job_parameters():
    return getResolvedOptions(sys.argv, [
        'JOB_NAME',
        'TempDir',
        'S3_BUCKET',
        'S3_PREFIX',
        'SEASON',
        'ROUND'
    ])


def fetch_json(endpoint, params=None, max_retries=5):
    """Fetch JSON data from Jolpica API with pagination and retry support"""
    url = f"{BASE_URL}/{endpoint}"
    all_data = []

    offset = 0
    limit = 100

    while True:
        paginated_params = {"limit": limit, "offset": offset}
        if params:
            paginated_params.update(params)

        data = None
        for attempt in range(max_retries):
            try:
                response = requests.get(url, params=paginated_params, timeout=30)
                if response.status_code == 429:
                    wait_time = 4 * (attempt + 1)
                    print(f"  Rate limited. Waiting {wait_time}s... (attempt {attempt+1}/{max_retries})")
                    time.sleep(wait_time)
                    continue

                response.raise_for_status()
                data = response.json()
                break
            except requests.exceptions.RequestException as e:
                print(f"  Request error: {e}")
                if attempt == max_retries - 1:
                    print(f"  All retries exhausted for {url}")
                    return all_data
                time.sleep(4 * (attempt + 1))

        if data is None:
            print(f"  Failed to fetch data after {max_retries} retries")
            return all_data

        mrdata = data.get("MRData", {})
        total = int(mrdata.get("total", "0"))

        table_key_name, data_key_name = TABLE_KEY_MAP.get(endpoint.split("/")[-1], (None, None))

        if table_key_name is None:
            for key in mrdata:
                if isinstance(mrdata[key], dict) and key.endswith("Table"):
                    table_key_name = key
                    data_key_name = key.replace("Table", "")
                    if not data_key_name.endswith("s"):
                        data_key_name = data_key_name + "s"
                    break

        table_data = []
        if table_key_name and table_key_name in mrdata:
            table_data = mrdata[table_key_name].get(data_key_name, [])
        elif "CircuitTable" in mrdata:
            table_data = mrdata["CircuitTable"].get("Circuits", [])
        elif "ConstructorTable" in mrdata:
            table_data = mrdata["ConstructorTable"].get("Constructors", [])
        elif "DriverTable" in mrdata:
            table_data = mrdata["DriverTable"].get("Drivers", [])
        elif "RaceTable" in mrdata:
            table_data = mrdata["RaceTable"].get("Races", [])

        if isinstance(table_data, dict):
            table_data = [table_data]

        all_data.extend(table_data)

        if offset + limit >= total or not table_data:
            break

        offset += limit
        time.sleep(1)

    return all_data


def fetch_circuits(season, round_number):
    """Fetch circuits data for a round"""
    print("Fetching circuits...")
    data = fetch_json(f"{season}/{round_number}/circuits")
    rows = []
    for item in data:
        rows.append({
            "circuitid": item.get("circuitId"),
            "circuitref": item.get("circuitId"),
            "name": item.get("circuitName"),
            "location": item.get("Location", {}).get("locality", ""),
            "country": item.get("Location", {}).get("country", ""),
            "lat": float(item.get("Location", {}).get("lat", 0) or 0),
            "lng": float(item.get("Location", {}).get("long", 0) or 0),
            "alt": int(item.get("Location", {}).get("alt", 0) or 0),
            "url": item.get("url", ""),
        })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_constructors(season):
    """Fetch constructors data for a season"""
    print("Fetching constructors...")
    data = fetch_json(f"{season}/constructors")
    rows = []
    for item in data:
        rows.append({
            "constructorid": item.get("constructorId"),
            "constructorref": item.get("constructorId"),
            "name": item.get("name"),
            "nationality": item.get("nationality", ""),
            "url": item.get("url", ""),
        })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_drivers(season, round_number):
    """Fetch drivers data for a round"""
    print("Fetching drivers...")
    data = fetch_json(f"{season}/{round_number}/drivers")
    rows = []
    for item in data:
        rows.append({
            "driverid": item.get("driverId"),
            "driverref": item.get("driverId"),
            "permanentnumber": item.get("permanentNumber", ""),
            "code": item.get("code", ""),
            "forename": item.get("givenName", ""),
            "surname": item.get("familyName", ""),
            "dob": item.get("dateOfBirth", ""),
            "nationality": item.get("nationality", ""),
            "url": item.get("url", ""),
        })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_races(season, round_number):
    """Fetch race schedule/details for a round"""
    print("Fetching races...")
    data = fetch_json(f"{season}/{round_number}/races")
    rows = []
    for item in data:
        rows.append({
            "raceid": item.get("round"),
            "year": item.get("season"),
            "round": item.get("round"),
            "circuitid": item.get("Circuit", {}).get("circuitId"),
            "name": item.get("raceName"),
            "date": item.get("date", ""),
            "time": item.get("time", "").replace("Z", "") if item.get("time") else "",
            "url": item.get("url", ""),
            "fp1_date": item.get("FirstPractice", {}).get("date", ""),
            "fp1_time": item.get("FirstPractice", {}).get("time", "").replace("Z", "") if item.get("FirstPractice", {}).get("time") else "",
            "fp2_date": item.get("SecondPractice", {}).get("date", ""),
            "fp2_time": item.get("SecondPractice", {}).get("time", "").replace("Z", "") if item.get("SecondPractice", {}).get("time") else "",
            "fp3_date": item.get("ThirdPractice", {}).get("date", ""),
            "fp3_time": item.get("ThirdPractice", {}).get("time", "").replace("Z", "") if item.get("ThirdPractice", {}).get("time") else "",
            "quali_date": item.get("Qualifying", {}).get("date", ""),
            "quali_time": item.get("Qualifying", {}).get("time", "").replace("Z", "") if item.get("Qualifying", {}).get("time") else "",
            "sprint_date": item.get("Sprint", {}).get("date", ""),
            "sprint_time": item.get("Sprint", {}).get("time", "").replace("Z", "") if item.get("Sprint", {}).get("time") else "",
        })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_results(season, round_number):
    """Fetch race results for a round"""
    print("Fetching results...")
    races = fetch_json(f"{season}/{round_number}/results")
    rows = []
    for race in races:
        results = race.get("Results", [])
        for item in results:
            time_or_result = item.get("Time", {})
            fastest_lap = item.get("FastestLap", {})
            rows.append({
                "raceid": round_number,
                "driverid": item.get("Driver", {}).get("driverId"),
                "constructorid": item.get("Constructor", {}).get("constructorId"),
                "number": item.get("number", ""),
                "grid": item.get("grid"),
                "position": item.get("position", ""),
                "positiontext": item.get("positionText", ""),
                "positionorder": item.get("position"),
                "points": item.get("points"),
                "laps": item.get("laps"),
                "time": item.get("time", time_or_result.get("time", "")),
                "milliseconds": time_or_result.get("millis", ""),
                "fastestlap": fastest_lap.get("lap", ""),
                "fastestlaprank": fastest_lap.get("rank", ""),
                "fastestlaptime": fastest_lap.get("Time", {}).get("time", ""),
                "fastestlapspeed": fastest_lap.get("AverageSpeed", {}).get("speed", ""),
                "status": item.get("status", ""),
            })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_sprint_results(season, round_number):
    """Fetch sprint results for a round"""
    print("Fetching sprint results...")
    races = fetch_json(f"{season}/{round_number}/sprint")
    rows = []
    for race in races:
        results = race.get("SprintResults", race.get("Results", []))
        for item in results:
            time_or_result = item.get("Time", {})
            fastest_lap = item.get("FastestLap", {})
            rows.append({
                "raceid": round_number,
                "driverid": item.get("Driver", {}).get("driverId"),
                "constructorid": item.get("Constructor", {}).get("constructorId"),
                "number": item.get("number", ""),
                "grid": item.get("grid"),
                "position": item.get("position", ""),
                "positiontext": item.get("positionText", ""),
                "positionorder": item.get("position"),
                "points": item.get("points"),
                "laps": item.get("laps"),
                "time": item.get("time", time_or_result.get("time", "")),
                "milliseconds": time_or_result.get("millis", ""),
                "fastestlap": fastest_lap.get("lap", ""),
                "fastestlaprank": fastest_lap.get("rank", ""),
                "fastestlaptime": fastest_lap.get("Time", {}).get("time", ""),
                "fastestlapspeed": fastest_lap.get("AverageSpeed", {}).get("speed", ""),
                "status": item.get("status", ""),
            })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_qualifying(season, round_number):
    """Fetch qualifying data for a round"""
    print("Fetching qualifying...")
    races = fetch_json(f"{season}/{round_number}/qualifying")
    rows = []
    for race in races:
        qualifiers = race.get("QualifyingResults", [])
        for item in qualifiers:
            rows.append({
                "raceid": round_number,
                "driverid": item.get("Driver", {}).get("driverId"),
                "constructorid": item.get("Constructor", {}).get("constructorId"),
                "number": item.get("number"),
                "position": item.get("position"),
                "q1": item.get("Q1", ""),
                "q2": item.get("Q2", ""),
                "q3": item.get("Q3", ""),
            })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_pit_stops(season, round_number):
    """Fetch pit stops data for a round"""
    print("Fetching pit stops...")
    races = fetch_json(f"{season}/{round_number}/pitstops")
    rows = []
    for race in races:
        pitstops = race.get("PitStops", [])
        for item in pitstops:
            rows.append({
                "raceid": round_number,
                "driverid": item.get("driverId"),
                "stop": item.get("stop"),
                "lap": item.get("lap"),
                "time": item.get("time", ""),
                "duration": item.get("duration", ""),
            })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_lap_times(season, round_number):
    """Fetch lap times data for a round"""
    print("Fetching lap times...")
    races = fetch_json(f"{season}/{round_number}/laps")
    rows = []
    for race in races:
        laps = race.get("Laps", [])
        for lap in laps:
            lap_number = lap.get("number")
            timings = lap.get("Timings", [])
            for timing in timings:
                rows.append({
                    "raceid": round_number,
                    "driverid": timing.get("driverId"),
                    "lap": lap_number,
                    "position": timing.get("position"),
                    "time": timing.get("time", ""),
                })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def normalize_dataframe(df):
    if df is None:
        return None

    if not isinstance(df, pd.DataFrame):
        print(f"Unsupported type: {type(df)}")
        return None

    if df.empty:
        print("Empty dataframe")
        return None

    df = df.copy()

    df.columns = [
        str(col).strip().lower().replace(" ", "_")
        for col in df.columns
    ]

    return df


def add_metadata(df, season, round_number=None, is_seasonal=False):
    df['_loaded_at'] = datetime.utcnow().isoformat()
    df['season'] = season
    if not is_seasonal and round_number is not None:
        df['race_round'] = round_number
    df['source_system'] = 'jolpica'
    return df


def write_to_s3(df, bucket, prefix, dataset_type, season, round_number=None, is_seasonal=False):
    if is_seasonal or round_number is None:
        s3_key = (
            f"{prefix}"
            f"{dataset_type}/"
            f"{season}/"
            f"{dataset_type}.csv"
        )
    else:
        s3_key = (
            f"{prefix}"
            f"{dataset_type}/"
            f"{season}/"
            f"{round_number}/"
            f"{dataset_type}.csv"
        )

    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)

    boto3.client('s3').put_object(
        Bucket=bucket,
        Key=s3_key,
        Body=csv_buffer.getvalue(),
        ContentType='text/csv'
    )

    print(f"Wrote {dataset_type}")
    print(f"Rows: {len(df)}")
    print(f"S3: s3://{bucket}/{s3_key}")


def main():
    args = get_job_parameters()

    season = str(args['SEASON'])
    round_number = int(args['ROUND'])

    fetchers = {
        "bronze_circuits": (lambda: fetch_circuits(season, round_number), False),
        "bronze_constructors": (lambda: fetch_constructors(season), True),
        "bronze_driver": (lambda: fetch_drivers(season, round_number), False),
        "bronze_races": (lambda: fetch_races(season, round_number), False),
        "bronze_results": (lambda: fetch_results(season, round_number), False),
        "bronze_sprint_results": (lambda: fetch_sprint_results(season, round_number), False),
        "bronze_qualifyings": (lambda: fetch_qualifying(season, round_number), False),
        "bronze_pit_stops": (lambda: fetch_pit_stops(season, round_number), False),
        "bronze_lap_times": (lambda: fetch_lap_times(season, round_number), False),
    }

    for dataset_type, (fetch_func, is_seasonal) in fetchers.items():
        print(f"\n{'-'*40}")
        print(f"Dataset: {dataset_type}")

        df = fetch_func()
        df = normalize_dataframe(df)

        if df is None:
            print(f"Skipping {dataset_type}")
            continue

        df = add_metadata(
            df,
            season,
            round_number,
            is_seasonal=is_seasonal
        )

        print(f"Columns: {list(df.columns)}")
        print(f"Rows: {len(df)}")

        write_to_s3(
            df,
            args['S3_BUCKET'],
            args['S3_PREFIX'],
            dataset_type,
            season,
            round_number,
            is_seasonal=is_seasonal
        )

        time.sleep(1)

    print("\nPipeline completed successfully")


if __name__ == "__main__":
    main()
