import json
import os
import datetime
from config import DATA_FILE

DATA_FOLDER = "libs/data"

def save_data(data: dict):
    copy = {"pairs": {}}

    for pair_id, pair in data["pairs"].items():
        pair_copy = pair.copy()

        if pair_copy["active_since"] is not None:
            pair_copy["active_since"] = pair_copy["active_since"].isoformat()

        copy["pairs"][pair_id] = pair_copy

    with open(DATA_FILE, "w") as f:
        json.dump(copy, f, indent=4)


def load_data():
    if not os.path.exists(DATA_FILE):
        return {"pairs": {}}

    with open(DATA_FILE, "r") as f:
        data = json.load(f)

    for pair in data["pairs"].values():
        if pair["active_since"] is not None:
            pair["active_since"] = datetime.datetime.fromisoformat(pair["active_since"])

    return data

'''
def get_month_file():
    os.makedirs(DATA_FOLDER, exist_ok=True)
    month_str = datetime.date.today().strftime("%Y-%m")
    return os.path.join(DATA_FOLDER, f"{month_str}.json")
'''

def get_month_file(pair_id: str):
    folder = os.path.join(DATA_FOLDER, pair_id)
    os.makedirs(folder, exist_ok=True)

    month_str = datetime.date.today().strftime("%Y-%m")
    return os.path.join(folder, f"{month_str}.json")

def load_all_months(pair_id: str):
    folder = os.path.join(DATA_FOLDER, pair_id)

    if not os.path.exists(folder):
        return {}

    all_data = {}

    for file in os.listdir(folder):
        if not file.endswith(".json"):
            continue

        path = os.path.join(folder, file)
        with open(path, "r") as f:
            month_data = json.load(f)

        all_data[file.replace(".json", "")] = month_data

    return all_data

def load_month_data(pair_id: str):
    path = get_month_file(pair_id)
    if not os.path.exists(path):
        return {}
    with open(path, "r") as f:
        return json.load(f)

def save_month_data(pair_id: str, data):
    path = get_month_file(pair_id)
    with open(path, "w") as f:
        json.dump(data, f, indent=4)

#def add_seconds_to_today(seconds: int):
def add_seconds_to_today(pair_id: str, seconds: int):
    data = load_month_data(pair_id)
    today_str = datetime.date.today().isoformat()
    if today_str not in data:
        data[today_str] = 0
    data[today_str] += seconds
    save_month_data(pair_id, data)
