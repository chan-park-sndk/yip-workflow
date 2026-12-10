"""Redshift database connection module"""

import logging
import time

import pandas as pd

try:
    import redshift_connector
except ModuleNotFoundError:  # pragma: no cover - exercised in CI environments without driver
    redshift_connector = None

from Die_Risk_Predictor_BiCS8.utils.config import RedshiftConfig

logger = logging.getLogger(__name__)


class RedshiftConnection:
    """Handle Redshift database connections and queries.

    Manages connection lifecycle and provides SQL query execution with automatic
    DataFrame conversion. Supports context manager protocol for clean resource handling.

    Attributes:
        config: RedshiftConfig object containing connection credentials
        conn: Active Redshift connection object (None if disconnected)
    """

    def __init__(self, config: RedshiftConfig | None = None) -> None:
        """Initialize Redshift connection handler.

        Args:
            config: RedshiftConfig with user, host, password, port, database. Defaults to empty config
        """
        self.config = config or RedshiftConfig()
        self.conn: object | None = None

    def connect(self) -> None:
        """Establish connection to Redshift cluster.

        Uses credentials from the config object. Applies a socket timeout so a
        bad network path / un-whitelisted IP fails fast with a clear logged
        error instead of hanging. Raises on failure.
        """
        if redshift_connector is None:
            raise ModuleNotFoundError(
                "redshift-connector is not installed. Install it to use RedshiftConnection.connect()."
            )

        connect_timeout = getattr(self.config, "connection_timeout", 30)
        query_timeout = getattr(self.config, "query_timeout", 1800)
        t0 = time.time()
        try:
            self.conn = redshift_connector.connect(
                user=self.config.user,
                host=self.config.host,
                password=self.config.password,
                port=self.config.port,
                database=self.config.database,
                timeout=connect_timeout,
            )
            # connect() applies connect_timeout to the whole SSL socket; relax the
            # socket read timeout to query_timeout so long MT queries aren't killed
            # mid-read (the short timeout only needs to guard the initial connect).
            raw_sock = getattr(self.conn, "_usock", None)
            if raw_sock is not None and hasattr(raw_sock, "settimeout"):
                try:
                    raw_sock.settimeout(query_timeout)
                except OSError as sock_exc:  # pragma: no cover - defensive
                    logger.warning(
                        "Could not extend Redshift socket read timeout to %ss: %s",
                        query_timeout,
                        sock_exc,
                    )
            logger.info(
                "Connected to Redshift %s:%s db=%s in %.1fs "
                "(connect_timeout=%ss, query_timeout=%ss)",
                self.config.host,
                self.config.port,
                self.config.database,
                time.time() - t0,
                connect_timeout,
                query_timeout,
            )
        except Exception as exc:
            logger.error(
                "Redshift connection FAILED after %.1fs (connect_timeout=%ss) to %s:%s db=%s user=%s: %s. "
                "Check that the VPN/network is up, this host's IP is whitelisted on the cluster "
                "security group, and the cluster is available.",
                time.time() - t0,
                connect_timeout,
                self.config.host,
                self.config.port,
                self.config.database,
                self.config.user,
                exc,
            )
            raise

    def disconnect(self) -> None:
        """Close active Redshift connection.

        Safe to call when already disconnected (no-op if conn is None).
        """
        if self.conn:
            self.conn.close()

    def execute_query(self, sql: str) -> pd.DataFrame:
        """Execute SQL query and return results as DataFrame.

        Automatically connects if not already connected. Runs query and converts
        results to a pandas DataFrame.

        Args:
            sql: SQL query string to execute

        Returns:
            DataFrame containing query results with column names from query result set
        """
        if not self.conn:
            self.connect()

        df = pd.read_sql_query(sql, self.conn)
        return df

    def __enter__(self) -> "RedshiftConnection":
        """Context manager entry point.

        Establishes connection and returns self for use in with statement.

        Returns:
            This RedshiftConnection instance
        """
        self.connect()
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        """Context manager exit point.

        Closes connection on exiting with block, even if exception occurs.

        Args:
            exc_type: Exception type if exception occurred, None otherwise
            exc_val: Exception value if exception occurred, None otherwise
            exc_tb: Exception traceback if exception occurred, None otherwise
        """
        self.disconnect()
