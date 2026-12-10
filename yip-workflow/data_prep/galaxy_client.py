"""GalaXY API client module"""

import json
import logging
import os
import time
from typing import Any

import requests
from requests.adapters import HTTPAdapter

from Die_Risk_Predictor_BiCS8.utils.config import GalaxyConfig

logger = logging.getLogger(__name__)


class GalaxyClient:
    """Handle GalaXY API interactions for test data extraction.

    Manages job submission, status checking, and result downloading from the
    GalaXY test data API. Supports asynchronous job completion waiting.

    Attributes:
        config: GalaxyConfig object with API URL and credentials
        session: Requests session for HTTP communication
    """

    def __init__(self, config: GalaxyConfig | None = None) -> None:
        """Initialize GalaXY API client.

        Args:
            config: GalaxyConfig with URL and employee credentials. Defaults to empty config
        """
        self.config = config or GalaxyConfig()
        self.session = requests.Session()
        # Size the connection pool for concurrent batch downloads so parallel
        # workers don't serialize on a full pool (urllib3 "Connection pool is
        # full" warning). 16 covers the typical galaxy_download_workers range.
        _adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16)
        self.session.mount("http://", _adapter)
        self.session.mount("https://", _adapter)

    def submit_job(
        self,
        test_area: str,
        test_step: str,
        extraction_type: str,
        technology: str,
        output_format: str,
        data_type: str,
        id_filters: list[dict[str, Any]],
    ) -> str:
        """Submit a GalaXY data extraction job.

        Args:
            test_area: Test area identifier (e.g., 'SME1', 'SBI1')
            test_step: Test step to extract (e.g., 'CFL')
            extraction_type: Type of extraction to perform
            technology: Technology node identifier (e.g., 'BICS8_2T_D4_4P')
            output_format: Output format for results (e.g., 'CSV', 'FEATHER')
            data_type: Type of data to extract
            id_filters: List of filter criteria dictionaries for data selection

        Returns:
            Job ID string for tracking job progress

        Raises:
            RuntimeError: If job submission fails
        """
        data_dict = {
            "user": {"employeeId": self.config.employee_id, "emailId": self.config.email_id},
            "extractions": [
                {
                    "testArea": test_area,
                    "testStep": test_step,
                    "extractionType": extraction_type,
                    "technology": technology,
                    "outputFileFormat": output_format,
                    "dataType": data_type,
                    "flowid": None,
                    "id": id_filters,
                    "parameters": None,
                    "filters": None,
                    "joinColumns": None,
                    "join": None,
                }
            ],
        }

        json_data = json.dumps(data_dict)

        # GalaXY intermittently returns 5xx or refuses connections for minutes at a
        # time; retry with backoff (~6 min total) so one outage does not abort the
        # whole run. 4xx (client errors) fail fast.
        max_attempts = 10
        for attempt in range(1, max_attempts + 1):
            try:
                response = self.session.post(self.config.url, headers={}, data=json_data)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
                if attempt == max_attempts:
                    raise RuntimeError(f"Failed to submit GalaXY job: {exc}") from exc
                error_desc = f"{type(exc).__name__}: {exc}"
            else:
                if response.status_code == 200:
                    job_info = response.json()[0]
                    return job_info["jobID"]

                if response.status_code < 500 or attempt == max_attempts:
                    raise RuntimeError(f"Failed to submit GalaXY job: {response.text}")
                error_desc = f"HTTP {response.status_code}: {response.text}"

            backoff = min(2 ** (attempt - 1), 120)
            logger.warning(
                "GalaXY submit failed (attempt %s/%s); retrying in %ss: %s",
                attempt,
                max_attempts,
                backoff,
                error_desc,
            )
            time.sleep(backoff)

        raise RuntimeError("Failed to submit GalaXY job: retries exhausted")

    def check_job_status(self, job_id: str) -> dict[str, Any]:
        """Check the status of a submitted GalaXY job.

        Args:
            job_id: Job ID returned from submit_job()

        Returns:
            Dictionary containing job status information including jobStatesID
            (25=Completed, 35=Failed) and download URL when ready

        Raises:
            RuntimeError: If status check fails
        """
        url = f"{self.config.job_status_url}/{job_id}"

        # Same transient-outage handling as submit_job: retry connection errors
        # and 5xx with backoff; 4xx fails fast.
        max_attempts = 10
        for attempt in range(1, max_attempts + 1):
            try:
                response = self.session.get(url)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
                if attempt == max_attempts:
                    raise RuntimeError(f"Failed to get job status: {exc}") from exc
                error_desc = f"{type(exc).__name__}: {exc}"
            else:
                if response.status_code == 200:
                    return response.json()

                if response.status_code < 500 or attempt == max_attempts:
                    raise RuntimeError(f"Failed to get job status: {response.text}")
                error_desc = f"HTTP {response.status_code}: {response.text}"

            backoff = min(2 ** (attempt - 1), 120)
            logger.warning(
                "GalaXY status check for %s failed (attempt %s/%s); retrying in %ss: %s",
                job_id,
                attempt,
                max_attempts,
                backoff,
                error_desc,
            )
            time.sleep(backoff)

        raise RuntimeError("Failed to get job status: retries exhausted")

    def wait_for_job(
        self, job_id: str, max_wait_seconds: int = 3600, poll_interval: int = 30
    ) -> dict[str, Any]:
        """Wait for a GalaXY job to complete with periodic polling.

        Polls job status at regular intervals until completion or timeout.

        Args:
            job_id: Job ID returned from submit_job()
            max_wait_seconds: Maximum time to wait in seconds. Defaults to 3600 (1 hour)
            poll_interval: Time between status checks in seconds. Defaults to 30

        Returns:
            Final job status dictionary when job completes (jobStatesID == 25)

        Raises:
            RuntimeError: If job fails (jobStatesID == 35)
            TimeoutError: If job does not complete within max_wait_seconds
        """
        start_time = time.time()

        while time.time() - start_time < max_wait_seconds:
            job_status = self.check_job_status(job_id)
            job_state_id = job_status.get("jobStatesID")

            if job_state_id == 25:  # Completed
                return job_status
            if job_state_id == 35:  # Failed
                raise RuntimeError(f"GalaXY job {job_id} failed")

            time.sleep(poll_interval)

        raise TimeoutError(f"GalaXY job {job_id} did not complete within {max_wait_seconds}s")

    def download_result(
        self,
        job_url: str,
        output_path: str,
        max_retries: int = 5,
        initial_backoff: float = 2.0,
        chunk_size: int = 8 * 1024 * 1024,  # 8 MiB
    ) -> None:
        """Download job result file to local path.

        Streams the response body straight to disk (bounded memory even for
        multi-GB files) and retries on transient network failures with
        exponential backoff. Any partially-downloaded file is removed before
        each retry so a resumed attempt starts clean.

        Args:
            job_url: Full URL to download result from (from job status response).
            output_path: Local file path where result will be saved.
            max_retries: Total attempts before giving up. Defaults to 5.
            initial_backoff: Sleep before the first retry, in seconds. Each
                subsequent retry doubles the delay. Defaults to 2.0s.
            chunk_size: Read-buffer size for streaming to disk. Defaults to 8 MiB.

        Raises:
            RuntimeError: If all retries exhausted or a non-retryable HTTP
                response is returned.
        """
        # Errors worth retrying: connection resets, incomplete reads, timeouts.
        retryable_exceptions: tuple[type[BaseException], ...] = (
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout,
        )

        backoff = initial_backoff
        for attempt in range(1, max_retries + 1):
            try:
                with self.session.get(job_url, allow_redirects=True, stream=True) as response:
                    if response.status_code != 200:
                        raise RuntimeError(
                            f"Failed to download job result (HTTP {response.status_code}): "
                            f"{response.text[:500]}"
                        )
                    with open(output_path, "wb") as f:
                        for chunk in response.iter_content(chunk_size=chunk_size):
                            if chunk:
                                f.write(chunk)
                return
            except retryable_exceptions as exc:
                # Remove any partial file so the next attempt starts clean.
                try:
                    if os.path.exists(output_path):
                        os.remove(output_path)
                except OSError:
                    pass
                if attempt >= max_retries:
                    raise RuntimeError(
                        f"Failed to download {job_url} after {max_retries} attempts: {exc}"
                    ) from exc
                logger.warning(
                    "Download attempt %d/%d for %s failed (%s); retrying in %.1fs",
                    attempt,
                    max_retries,
                    output_path,
                    type(exc).__name__,
                    backoff,
                )
                time.sleep(backoff)
                backoff *= 2
