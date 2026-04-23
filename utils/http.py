import requests


class APIClient:
    def __init__(self, headers=None, session=None):
        self.session = session or requests.Session()

        if headers:
            self.session.headers.update(headers)

    def get(self, url, params=None, headers=None, timeout=15):
        response = self.session.get(
            url,
            params=params,
            headers=headers,
            timeout=timeout,
        )
        response.raise_for_status()
        return response

    def get_json(self, url, params=None, headers=None, timeout=15):
        return self.get(
            url,
            params=params,
            headers=headers,
            timeout=timeout,
        ).json()
