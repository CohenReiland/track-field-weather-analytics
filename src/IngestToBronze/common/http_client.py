"""One polite HTTP client for every request in the ingestion."""

import logging
import time

import requests

logger = logging.getLogger(__name__)

RETRY_STATUSES = {429, 500, 502, 503, 504}


class HttpClient:
    def __init__(
        self,
        user_agent: str,
        min_interval: float = 1.0,
        max_retries: int = 3,
        timeout: float = 30,
    ):
        # Create a Session and set its User-Agent header
        self.session = requests.Session()
        self.session.headers["User-Agent"] = user_agent
        # Store min_interval, max_retries, timeout
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.timeout = timeout
        self.last_request = 0.0

    def _wait_for_rate_limit(self) -> None:
        # Sleep if less than min_interval has passed since the last request
        elapsed = time.monotonic() - self.last_request
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request = time.monotonic()

    def get(self, url: str, params: dict | None = None) -> requests.Response:
        """GET a URL. Retries errors with backoff.

        Raises requests.HTTPError for other errors (e.g. 404), or after the last retry.
        """
        last_error = None

        for attempt in range(self.max_retries + 1):  # first try + retries
            self._wait_for_rate_limit()
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
            except (requests.ConnectionError, requests.Timeout) as e:
                last_error = e
                reason = "network error"
            else:
                if resp.status_code in RETRY_STATUSES:
                    last_error = requests.HTTPError(
                        f"HTTP {resp.status_code} from {url}", response=resp
                    )
                    reason = f"status {resp.status_code}"
                else:
                    resp.raise_for_status()
                    return resp

            if attempt == self.max_retries:
                raise last_error

            wait = 2**attempt
            logger.warning(
                "Retry %d/%d in %ds (%s): %s",
                attempt + 1,
                self.max_retries,
                wait,
                reason,
                url,
            )
            time.sleep(wait)
