"""OpenF1 API client."""

import time

import requests


class Client:
    def __init__(self):
        self.http = requests.Session()
        self.http.headers.update({"User-Agent": "active-aero-detection/1.0"})

    def get(self, url, **params):
        for attempt in range(4):
            try:
                response = self.http.get(url, params=params, timeout=60)
                response.raise_for_status()
                return response.json()
            except requests.RequestException as exc:
                if (
                    isinstance(exc, requests.HTTPError)
                    and response.status_code != 429
                    and response.status_code < 500
                ):
                    raise
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
        raise RuntimeError("OpenF1 request exhausted retries")

    def fetch(self, endpoint, **params):
        return self.get("https://api.openf1.org/v1/" + endpoint, **params)
