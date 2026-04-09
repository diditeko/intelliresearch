"""
API Client Tool - Generic HTTP client for external API calls

Provides a configurable HTTP client with retry logic, rate limiting,
auth support, and response parsing for any REST API.

Usage:
    client = APIClientTool(base_url="https://api.example.com", api_key="...")
    result = client.invoke({"method": "GET", "endpoint": "/data"})
    result = client.invoke({"method": "POST", "endpoint": "/query", "json": {"q": "test"}})

    # Or use factory helpers:
    client = build_api_client(base_url="...", api_key="...", auth_style="bearer")
"""

import time
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 30
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF = 0.5


class APIClientTool:
    """
    Generic REST API client with retry, auth, and rate-limit support.

    Auth styles supported:
    - bearer   : Authorization: Bearer <api_key>
    - api_key  : X-API-Key: <api_key>  (or custom header)
    - basic    : HTTP Basic Auth (api_key = "user:password")
    - param    : ?api_key=<api_key>  (or custom param name)
    - none     : No authentication
    """

    name = "api_client"

    def __init__(
        self,
        base_url: str = "",
        api_key: Optional[str] = None,
        auth_style: str = "bearer",
        auth_header: str = "Authorization",
        auth_param: str = "api_key",
        default_headers: Optional[Dict[str, str]] = None,
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_factor: float = DEFAULT_BACKOFF,
        rate_limit_delay: float = 0.0,
    ):
        """
        Initialize API client.

        Args:
            base_url: Base URL for all requests (e.g. "https://api.example.com/v1")
            api_key: API key or token
            auth_style: "bearer", "api_key", "basic", "param", "none"
            auth_header: Custom header name for "api_key" style
            auth_param: Query param name for "param" style
            default_headers: Additional headers for all requests
            timeout: Request timeout in seconds
            max_retries: Max retry attempts on transient failures
            backoff_factor: Retry backoff multiplier
            rate_limit_delay: Seconds to wait between requests
        """
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.auth_style = auth_style
        self.auth_header = auth_header
        self.auth_param = auth_param
        self.timeout = timeout
        self.rate_limit_delay = rate_limit_delay
        self._last_request_time: float = 0.0

        # Build session with retry strategy
        self.session = requests.Session()
        retry = Retry(
            total=max_retries,
            backoff_factor=backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

        # Apply auth and default headers
        self._configure_auth(default_headers or {})

        logger.info(
            f"APIClientTool initialized (base_url={self.base_url or 'dynamic'}, "
            f"auth={auth_style}, timeout={timeout}s)"
        )

    @property
    def available(self) -> bool:
        return True

    # ------------------------------------------------------------------ #
    # PUBLIC INTERFACE
    # ------------------------------------------------------------------ #

    def request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        json: Optional[Dict] = None,
        data: Optional[Any] = None,
        headers: Optional[Dict] = None,
        base_url_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Execute an HTTP request.

        Args:
            method: HTTP method (GET, POST, PUT, PATCH, DELETE)
            endpoint: Endpoint path (e.g. "/users") or full URL
            params: Query parameters
            json: JSON request body
            data: Form data or raw body
            headers: Additional per-request headers
            base_url_override: Override the instance base_url for this call

        Returns:
            Dict with status_code, data, headers, success, elapsed_ms
        """
        self._rate_limit()

        base = (base_url_override or self.base_url).rstrip("/")
        # If endpoint is already a full URL, use it directly
        if endpoint.startswith("http://") or endpoint.startswith("https://"):
            url = endpoint
        else:
            url = f"{base}/{endpoint.lstrip('/')}" if base else endpoint

        # Inject auth param if needed
        if self.auth_style == "param" and self.api_key:
            params = params or {}
            params[self.auth_param] = self.api_key

        try:
            logger.debug(f"→ {method.upper()} {url}")
            start = time.time()

            response = self.session.request(
                method=method.upper(),
                url=url,
                params=params,
                json=json,
                data=data,
                headers=headers,
                timeout=self.timeout,
            )

            elapsed_ms = round((time.time() - start) * 1000, 1)
            self._last_request_time = time.time()

            return self._parse_response(response, elapsed_ms)

        except requests.Timeout:
            return self._error(url, f"Request timed out after {self.timeout}s")
        except requests.ConnectionError as e:
            return self._error(url, f"Connection failed: {e}")
        except Exception as e:
            logger.error(f"API request failed: {e}")
            return self._error(url, str(e))

    def get(self, endpoint: str, params: Optional[Dict] = None, **kwargs) -> Dict:
        return self.request("GET", endpoint, params=params, **kwargs)

    def post(self, endpoint: str, json: Optional[Dict] = None, **kwargs) -> Dict:
        return self.request("POST", endpoint, json=json, **kwargs)

    def put(self, endpoint: str, json: Optional[Dict] = None, **kwargs) -> Dict:
        return self.request("PUT", endpoint, json=json, **kwargs)

    def patch(self, endpoint: str, json: Optional[Dict] = None, **kwargs) -> Dict:
        return self.request("PATCH", endpoint, json=json, **kwargs)

    def delete(self, endpoint: str, **kwargs) -> Dict:
        return self.request("DELETE", endpoint, **kwargs)

    def invoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        LangChain-compatible invoke interface.

        Args:
            input_data: Dict with method, endpoint, and optional params/json/headers

        Returns:
            API response dict
        """
        method = input_data.get("method", "GET")
        endpoint = input_data.get("endpoint", input_data.get("url", ""))

        if not endpoint:
            return self._error("", "No 'endpoint' or 'url' provided")

        return self.request(
            method=method,
            endpoint=endpoint,
            params=input_data.get("params"),
            json=input_data.get("json"),
            data=input_data.get("data"),
            headers=input_data.get("headers"),
            base_url_override=input_data.get("base_url"),
        )

    # ------------------------------------------------------------------ #
    # INTERNAL HELPERS
    # ------------------------------------------------------------------ #

    def _configure_auth(self, extra_headers: Dict[str, str]):
        """Apply authentication and default headers to the session"""
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        headers.update(extra_headers)

        if self.api_key:
            if self.auth_style == "bearer":
                headers[self.auth_header] = f"Bearer {self.api_key}"
            elif self.auth_style == "api_key":
                headers[self.auth_header] = self.api_key
            elif self.auth_style == "basic":
                if ":" in self.api_key:
                    user, password = self.api_key.split(":", 1)
                    self.session.auth = (user, password)
                else:
                    logger.warning("Basic auth expects 'user:password' format in api_key")
            # "param" and "none" handled at request time or ignored

        self.session.headers.update(headers)

    def _parse_response(self, response: requests.Response, elapsed_ms: float) -> Dict[str, Any]:
        """Parse HTTP response into a standardized dict"""
        success = response.ok
        content_type = response.headers.get("Content-Type", "")

        # Try to parse as JSON
        data: Any = None
        if "application/json" in content_type or "text/json" in content_type:
            try:
                data = response.json()
            except ValueError:
                data = response.text
        else:
            data = response.text

        if not success:
            logger.warning(f"API returned {response.status_code}: {str(data)[:200]}")

        return {
            "status_code": response.status_code,
            "data": data,
            "headers": dict(response.headers),
            "url": response.url,
            "elapsed_ms": elapsed_ms,
            "timestamp": datetime.now().isoformat(),
            "success": success,
        }

    def _rate_limit(self):
        """Enforce rate limit delay between requests"""
        if self.rate_limit_delay > 0 and self._last_request_time:
            elapsed = time.time() - self._last_request_time
            wait = self.rate_limit_delay - elapsed
            if wait > 0:
                time.sleep(wait)

    def _error(self, url: str, error: str) -> Dict[str, Any]:
        return {
            "status_code": None,
            "data": None,
            "headers": {},
            "url": url,
            "elapsed_ms": 0,
            "timestamp": datetime.now().isoformat(),
            "success": False,
            "error": error,
        }


# ------------------------------------------------------------------ #
# FACTORY FUNCTIONS
# ------------------------------------------------------------------ #

def build_api_client(
    base_url: str = "",
    api_key: Optional[str] = None,
    auth_style: str = "bearer",
    timeout: int = DEFAULT_TIMEOUT,
    rate_limit_delay: float = 0.0,
) -> APIClientTool:
    """
    Factory function to create a generic API client.

    Args:
        base_url: Base URL for all requests
        api_key: API key or token
        auth_style: "bearer", "api_key", "basic", "param", or "none"
        timeout: Request timeout in seconds
        rate_limit_delay: Seconds to wait between requests

    Returns:
        Configured APIClientTool instance
    """
    return APIClientTool(
        base_url=base_url,
        api_key=api_key,
        auth_style=auth_style,
        timeout=timeout,
        rate_limit_delay=rate_limit_delay,
    )


def build_public_api_client(base_url: str = "", timeout: int = DEFAULT_TIMEOUT) -> APIClientTool:
    """Convenience factory for public APIs that need no auth."""
    return APIClientTool(base_url=base_url, auth_style="none", timeout=timeout)
