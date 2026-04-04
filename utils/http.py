# utils/http.py
import requests

class APIClient:
    def get(self, url, params=None):
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        return response