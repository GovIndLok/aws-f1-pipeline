import io
import os
import time
from datetime import datetime, timezone

import boto3
import pandas as pd
import requests

BASE_URL = "https://api.jolpi.ca/ergast/f1"
# Jolpica F1 API limits: 4 requests/sec burst, 500 requests/hour sustained.
# Pace requests to stay well under burst limits and avoid 429s during pagination.
REQUEST_DELAY_SECONDS = 1.5
BACKOFF_BASE_SECONDS = 4
HEADERS = {"User-Agent": "dbt-athena-f1-ingestion/1.0"}

TABLE_KEY_MAP = {
    "seasons": ("SeasonTable", "Seasons"),
    "circuits": ("CircuitTable", "Circuits"),
    "constructors": ("ConstructorTable", "Constructors"),
    "drivers": ("DriverTable", "Drivers"),
    "races": ("RaceTable", "Races"),
    "results": ("RaceTable", "Races"),
    "sprint": ("RaceTable", "Races"),
    "qualifying": ("RaceTable", "Races"),
    "pitstops": ("RaceTable", "Races"),
    "laps": ("RaceTable", "Races"),
    "driverstandings": ("StandingsTable", "StandingsLists"),
    "constructorstandings": ("StandingsTable", "StandingsLists"),
}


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
                response = requests.get(
                    url, params=paginated_params, headers=HEADERS, timeout=30
                )
                if response.status_code == 429:
                    wait_time = BACKOFF_BASE_SECONDS * (2 ** attempt)
                    retry_after = response.headers.get("Retry-After")
                    if retry_after and retry_after.isdigit():
                        wait_time = max(wait_time, int(retry_after))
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
                wait_time = BACKOFF_BASE_SECONDS * (2 ** attempt)
                time.sleep(wait_time)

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

        if isinstance(table_data, dict):
            table_data = [table_data]

        all_data.extend(table_data)

        if offset + limit >= total or not table_data:
            break

        offset += limit
        time.sleep(REQUEST_DELAY_SECONDS)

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


def _fetch_race_results(season, round_number, endpoint, result_key):
    """Shared parser for race and sprint results"""
    print(f"Fetching {endpoint} results...")
    races = fetch_json(f"{season}/{round_number}/{endpoint}")
    rows = []
    for race in races:
        results = race.get(result_key, race.get("Results", []))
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


def fetch_results(season, round_number):
    """Fetch race results for a round"""
    return _fetch_race_results(season, round_number, "results", "Results")


def fetch_sprint_results(season, round_number):
    """Fetch sprint results for a round"""
    return _fetch_race_results(season, round_number, "sprint", "SprintResults")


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


def fetch_seasons():
    """Fetch all seasons"""
    print("Fetching seasons...")
    data = fetch_json("seasons")
    rows = []
    for item in data:
        rows.append({
            "year": item.get("season"),
            "url": item.get("url", ""),
        })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_driver_standings(season, round_number):
    """Fetch driver standings for a round"""
    print("Fetching driver standings...")
    lists = fetch_json(f"{season}/{round_number}/driverstandings")
    rows = []
    for standings_list in lists:
        for item in standings_list.get("DriverStandings", []):
            rows.append({
                "raceid": round_number,
                "driverid": item.get("Driver", {}).get("driverId"),
                "points": item.get("points"),
                "position": item.get("position", ""),
                "positiontext": item.get("positionText", ""),
                "wins": item.get("wins"),
            })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_constructor_standings(season, round_number):
    """Fetch constructor standings for a round"""
    print("Fetching constructor standings...")
    lists = fetch_json(f"{season}/{round_number}/constructorstandings")
    rows = []
    for standings_list in lists:
        for item in standings_list.get("ConstructorStandings", []):
            rows.append({
                "raceid": round_number,
                "constructorid": item.get("Constructor", {}).get("constructorId"),
                "points": item.get("points"),
                "position": item.get("position", ""),
                "positiontext": item.get("positionText", ""),
                "wins": item.get("wins"),
            })
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch_constructor_results(season, round_number, results_df=None):
    """Derive constructor results for a round by aggregating race results"""
    print("Building constructor results...")
    df = results_df if results_df is not None else fetch_results(season, round_number)
    if df is None or df.empty:
        return pd.DataFrame()

    grouped = (
        df.assign(points=pd.to_numeric(df["points"], errors="coerce").fillna(0.0))
        .groupby(["raceid", "constructorid"], as_index=False, sort=False)["points"]
        .sum()
    )
    grouped["status"] = ""
    return grouped


def normalize_dataframe(df):
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return None

    df = df.copy()
    df.columns = [
        str(col).strip().lower().replace(" ", "_")
        for col in df.columns
    ]
    return df


def add_metadata(df, season, round_number=None, is_seasonal=False):
    df['_loaded_at'] = datetime.now(timezone.utc).isoformat()
    df['season'] = season
    if not is_seasonal and round_number is not None:
        df['race_round'] = round_number
    df['source_system'] = 'jolpica'
    return df


def write_dataset(df, s3_bucket, s3_prefix, output_dir, dataset_type, season, round_number=None, is_seasonal=False):
    subpath = f"{dataset_type}/{season}" if (is_seasonal or round_number is None) else f"{dataset_type}/{season}/{round_number}"

    if s3_bucket:
        s3_key = f"{s3_prefix}{subpath}/{dataset_type}.csv"
        csv_buffer = io.StringIO()
        df.to_csv(csv_buffer, index=False)
        boto3.client('s3').put_object(
            Bucket=s3_bucket,
            Key=s3_key,
            Body=csv_buffer.getvalue(),
            ContentType='text/csv'
        )
        print(f"Wrote s3://{s3_bucket}/{s3_key} ({len(df)} rows)")
    else:
        local_dir = os.path.join(output_dir, subpath)
        os.makedirs(local_dir, exist_ok=True)
        file_path = os.path.join(local_dir, f"{dataset_type}.csv")
        df.to_csv(file_path, index=False)
        print(f"Wrote {file_path} ({len(df)} rows)")


def lambda_handler(event=None, context=None):
    event = event or {}

    season = str(event.get('season') or event.get('SEASON') or os.getenv('SEASON', '2024'))
    round_number = int(event.get('round') or event.get('ROUND') or os.getenv('ROUND', '1'))
    s3_bucket = event.get('s3_bucket') or event.get('S3_BUCKET') or os.getenv('S3_BUCKET', '')
    s3_prefix = event.get('s3_prefix') or event.get('S3_PREFIX') or os.getenv('S3_PREFIX', 'raw/api/')
    output_dir = event.get('output_dir') or event.get('OUTPUT_DIR') or os.getenv('OUTPUT_DIR', 'output/jolpica')

    cached_results = {}

    def get_results():
        if "df" not in cached_results:
            cached_results["df"] = fetch_results(season, round_number)
        return cached_results["df"]

    fetchers = {
        "seasons": (lambda: fetch_seasons(), True),
        "circuits": (lambda: fetch_circuits(season, round_number), False),
        "constructors": (lambda: fetch_constructors(season), True),
        "drivers": (lambda: fetch_drivers(season, round_number), False),
        "races": (lambda: fetch_races(season, round_number), False),
        "results": (get_results, False),
        "sprint_results": (lambda: fetch_sprint_results(season, round_number), False),
        "qualifying": (lambda: fetch_qualifying(season, round_number), False),
        "pit_stops": (lambda: fetch_pit_stops(season, round_number), False),
        "lap_times": (lambda: fetch_lap_times(season, round_number), False),
        "driver_standings": (lambda: fetch_driver_standings(season, round_number), False),
        "constructor_standings": (lambda: fetch_constructor_standings(season, round_number), False),
        "constructor_results": (lambda: fetch_constructor_results(season, round_number, results_df=get_results()), False),
    }

    for dataset_type, (fetch_func, is_seasonal) in fetchers.items():
        print(f"\n{'-'*40}\nDataset: {dataset_type}")

        df = fetch_func()
        df = normalize_dataframe(df)

        if df is None:
            print(f"Skipping {dataset_type}")
            continue

        df = add_metadata(df, season, round_number, is_seasonal=is_seasonal)
        print(f"Columns: {list(df.columns)}\nRows: {len(df)}")

        write_dataset(
            df,
            s3_bucket,
            s3_prefix,
            output_dir,
            dataset_type,
            season,
            round_number,
            is_seasonal=is_seasonal
        )
        time.sleep(REQUEST_DELAY_SECONDS)

    print("\nPipeline completed successfully")
    return {
        "statusCode": 200,
        "body": f"Successfully ingested season {season} round {round_number}"
    }


if __name__ == "__main__":
    lambda_handler()
