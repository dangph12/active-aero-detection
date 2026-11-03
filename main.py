import json

import requests

DRIVER_NUMBER = "1"
NAME_ACRONYM = "NOR"

SESSION_KEY = 11326  # Silverstone main race
SESSION_NAME = "Race"


def fetch_car_data(driver_number, session_key, name_acronym):
    url = f"https://api.openf1.org/v1/car_data?driver_number={driver_number}&session_key={session_key}"

    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()

        with open(
            f"data/British Grand Prix/{name_acronym}/car_data.json",
            "w",
            encoding="utf-8",
        ) as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

    else:
        print(f"Status code: {response.status_code}")


def fetch_location(driver_number, session_key, name_acronym):
    url = f"https://api.openf1.org/v1/location?driver_number={driver_number}&session_key={session_key}"

    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()

        with open(
            f"data/British Grand Prix/{name_acronym}/location.json",
            "w",
            encoding="utf-8",
        ) as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

    else:
        print(f"Status code: {response.status_code}")


def main():
    fetch_car_data(DRIVER_NUMBER, SESSION_KEY, NAME_ACRONYM)
    fetch_location(DRIVER_NUMBER, SESSION_KEY, NAME_ACRONYM)


if __name__ == "__main__":
    main()
