"""Data loading module for MT and GalaXY data"""

import gzip
import hashlib
import json
import logging
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from Die_Risk_Predictor_BiCS8.data_engineering.galaxy_client import GalaxyClient
from Die_Risk_Predictor_BiCS8.data_engineering.redshift_connector import RedshiftConnection
from Die_Risk_Predictor_BiCS8.utils.config import GalaxyConfig, RedshiftConfig

logger = logging.getLogger(__name__)


def _sql_escape(value: str) -> str:
    """Escape single quotes for safe SQL string literal interpolation."""
    return str(value).replace("'", "''")


def _build_fablot_clause(fablots: list[str] | None) -> str:
    """Build an ``AND fablot IN (...)`` clause, or empty string when no filter."""
    if not fablots:
        return ""
    escaped = ", ".join(f"'{_sql_escape(f)}'" for f in fablots)
    return f"AND fablot IN ({escaped})"


def _build_testblock_clause(patterns: list[str] | None) -> str:
    """Build ``AND (testblock LIKE '%p1%' OR testblock LIKE '%p2%' ...)`` clause.

    Returns empty string when no patterns are supplied.
    """
    if not patterns:
        return ""
    likes = " OR ".join(f"testblock LIKE '%{_sql_escape(p)}%'" for p in patterns)
    return f"AND ({likes})"


def _build_teststart_before_clause(teststart_before: str | None) -> str:
    """Build ``AND teststart <= '<date>'`` clause, or empty when no cutoff."""
    if not teststart_before:
        return ""
    return f"AND teststart <= '{_sql_escape(teststart_before)}'"


def _build_teststart_after_clause(teststart_after: str | None) -> str:
    """Build ``AND teststart >= '<date>'`` clause, or empty when no cutoff."""
    if not teststart_after:
        return ""
    return f"AND teststart >= '{_sql_escape(teststart_after)}'"


def _build_testprograms_clause(testprograms: list[str] | None) -> str:
    """Build an ``AND testprogramname IN (...)`` clause, or empty string when no filter."""
    if not testprograms:
        return ""
    escaped = ", ".join(f"'{_sql_escape(p)}'" for p in testprograms)
    return f"AND testprogramname IN ({escaped})"


class DataLoader:
    """Load manufacturing test and GalaXY data from Redshift.

    Attributes:
        config: Redshift connection configuration
        galaxy_client: Optional GalaxyClient for fetching GalaXY test measurements
    """

    def __init__(
        self,
        config: RedshiftConfig | None = None,
        galaxy_client: GalaxyClient | None = None,
    ) -> None:
        """Initialize DataLoader with Redshift configuration.

        Args:
            config: RedshiftConfig object with connection details. Defaults to empty config.
            galaxy_client: Optional pre-built GalaxyClient. If None, one is created lazily
                using default GalaxyConfig (env vars) when load_galaxy_data() is called.
        """
        self.config = config or RedshiftConfig()
        self._galaxy_client = galaxy_client

    def load_mt_failures(
        self,
        technology: str,
        test_step_filter: str = "C%L",
        hbin_threshold: int = 90,
        fablots: list[str] | None = None,
        testblock_patterns: list[str] | None = None,
        testprogramname_filter: str | None = None,
        teststart_before: str | None = None,
        teststart_after: str | None = None,
    ) -> pd.DataFrame:
        """Load failing manufacturing test data from Redshift.

        Args:
            technology: Technology node identifier (e.g., 'BICS8_2T_D4_4P')
            test_step_filter: SQL LIKE pattern for test step filtering. Defaults to 'C%L'
            hbin_threshold: Exclusive upper bound on ``hbin`` for failure rows.
                Rows with ``1 < hbin < hbin_threshold`` are returned (i.e., real
                failure bins, excluding ``hbin=1`` which is the passing bin and
                excluding engineering/rework bins at or above the threshold).
                Defaults to 90.
            fablots: Optional allow-list of fab lot IDs. When provided the query
                is restricted to ``fablot IN (...)``. Defaults to None (all).
            testblock_patterns: Optional list of substrings for filtering the
                ``testblock`` column via SQL ``LIKE '%pattern%'`` joined by OR
                (matches notebook behaviour). Defaults to None (no filter).
            testprogramname_filter: Optional substring for filtering the
                ``testprogramname`` column via SQL ``LIKE '%pattern%'``.
                Defaults to None (no filter).
            teststart_before: Optional YYYY-MM-DD cutoff. When provided, only
                rows with ``teststart <= teststart_before`` are returned so the
                pass and fail queries can share a matching time window.
            teststart_after: Optional YYYY-MM-DD lower bound. When provided, only
                rows with ``teststart >= teststart_after`` are returned.

        Returns:
            DataFrame containing MT failure data with columns:
            mtlot, testprogramname, fablot, wafer, diex, diey, teststep, teststart,
            hbin, sbin, passfail, testblock
        """
        fablot_clause = _build_fablot_clause(fablots)
        testblock_clause = _build_testblock_clause(testblock_patterns)
        teststart_clause = _build_teststart_before_clause(teststart_before)
        teststart_after_clause = _build_teststart_after_clause(teststart_after)
        testprogramname_clause = (
            f"AND testprogramname LIKE '{_sql_escape(testprogramname_filter)}%'"
            if testprogramname_filter
            else ""
        )

        query = f"""
         SELECT mtlot, testprogramname, fablot, wafer, diex, diey, teststep, teststart,
               hbin, sbin, passfail, testblock
        FROM MT_DIE_CLEAN_{technology}
        WHERE hbin > 1 AND hbin < {hbin_threshold}
        AND teststep LIKE '%{test_step_filter}%'
        {testprogramname_clause}
        {fablot_clause}
        {testblock_clause}
        {teststart_clause}
        {teststart_after_clause}
        """

        logger.info("MT failures SQL:\n%s", query.strip())

        with RedshiftConnection(self.config) as conn:
            df = conn.execute_query(query)

        df = df[~df.fablot.str.startswith("WID")]
        return df

    def load_mt_passes(
        self,
        technology: str,
        test_step_filter: str = "C%L",
        fablots: list | None = None,
        limit: int = 200000,
        testblock_patterns: list[str] | None = None,
        testprogramname_filter: str | None = None,
        teststart_before: str | None = None,
        teststart_after: str | None = None,
        pass_sampling: str = "recent",
        per_program_pass_quota: int = 30000,
        sampling_seed: int = 42,
        testprograms: list[str] | None = None,
    ) -> pd.DataFrame:
        """Load passing manufacturing test data from Redshift.

        Args:
            technology: Technology node identifier (e.g., 'BICS8_2T_D4_4P')
            test_step_filter: SQL LIKE pattern for test step filtering. Defaults to 'C%L'
            fablots: Optional list of fab lot IDs to include. If None, includes all
            limit: Maximum number of rows to retrieve. Values <= 0 omit the
                ``LIMIT`` clause entirely (matches notebook when the sampling
                widget was 0). Defaults to 200000.
            testblock_patterns: Optional list of substrings for filtering the
                ``testblock`` column via SQL ``LIKE '%pattern%'`` joined by OR.
                Defaults to None (no filter).
            testprogramname_filter: Optional substring for filtering the
                ``testprogramname`` column via SQL ``LIKE '%pattern%'``.
                Defaults to None (no filter).
            teststart_before: Optional YYYY-MM-DD cutoff. When provided, only
                rows with ``teststart <= teststart_before`` are returned so the
                pass and fail queries share a matching time window.
            teststart_after: Optional YYYY-MM-DD lower bound. When provided, only
                rows with ``teststart >= teststart_after`` are returned.
            pass_sampling: ``"recent"`` (default) keeps the most recent ``limit``
                passes via ``ORDER BY teststart DESC``. ``"stratified"`` instead
                samples up to ``per_program_pass_quota`` passes per
                ``testprogramname`` (deterministic pseudo-random by ``sampling_seed``)
                for even coverage across programs; ``limit`` is ignored.
                ``"random"`` draws a uniform ``limit``-sized sample across all
                passes via a deterministic pseudo-random key (seeded by
                ``sampling_seed``), with no recency or per-program bias.
            per_program_pass_quota: Max passes per testprogramname in
                ``"stratified"`` mode. Programs with fewer rows contribute all.
            sampling_seed: Seed for the deterministic shuffle in ``"stratified"``
                and ``"random"`` modes so runs are reproducible.
            testprograms: Optional exact allow-list of ``testprogramname``
                values (``IN (...)``). Defaults to None (no filter).

        Returns:
            DataFrame containing MT passing data with columns:
            mtlot, testprogramname, fablot, wafer, diex, diey, teststep, teststart,
            hbin, sbin, passfail, testblock
        """
        fablot_clause = _build_fablot_clause(fablots)
        testblock_clause = _build_testblock_clause(testblock_patterns)
        teststart_clause = _build_teststart_before_clause(teststart_before)
        teststart_after_clause = _build_teststart_after_clause(teststart_after)
        testprogramname_clause = (
            f"AND testprogramname LIKE '{_sql_escape(testprogramname_filter)}%'"
            if testprogramname_filter
            else ""
        )
        testprograms_clause = _build_testprograms_clause(testprograms)
        where_clause = f"""WHERE hbin = 1
        AND teststep LIKE '%{test_step_filter}%'
        {testprogramname_clause}
        {testprograms_clause}
        {fablot_clause}
        {testblock_clause}
        {teststart_clause}
        {teststart_after_clause}"""

        if pass_sampling == "stratified":
            # Even per-testprogram coverage: rank each program's passes by a
            # deterministic pseudo-random key (MD5 of the die id, salted by
            # sampling_seed) and keep up to per_program_pass_quota per program.
            # Programs with fewer rows contribute all of them; limit is ignored.
            die_key = (
                "fablot || '_' || CAST(wafer AS VARCHAR) || '_' "
                "|| CAST(diex AS VARCHAR) || '_' || CAST(diey AS VARCHAR)"
            )
            order_expr = f"MD5('{int(sampling_seed)}_' || {die_key})"
            query = f"""
         SELECT mtlot, testprogramname, fablot, wafer, diex, diey, teststep, teststart,
               hbin, sbin, passfail, testblock
        FROM (
            SELECT mtlot, testprogramname, fablot, wafer, diex, diey, teststep, teststart,
                   hbin, sbin, passfail, testblock,
                   ROW_NUMBER() OVER (
                       PARTITION BY testprogramname ORDER BY {order_expr}
                   ) AS _rn
            FROM MT_DIE_CLEAN_{technology}
            {where_clause}
        ) _strat
        WHERE _rn <= {int(per_program_pass_quota)}
        """
        elif pass_sampling == "random":
            # Uniform sample across all passes: order by the same seeded MD5
            # die-key and cap with LIMIT. No recency or per-program bias.
            die_key = (
                "fablot || '_' || CAST(wafer AS VARCHAR) || '_' "
                "|| CAST(diex AS VARCHAR) || '_' || CAST(diey AS VARCHAR)"
            )
            order_expr = f"MD5('{int(sampling_seed)}_' || {die_key})"
            limit_clause = f"LIMIT {limit}" if limit and limit > 0 else ""
            query = f"""
         SELECT mtlot, testprogramname, fablot, wafer, diex, diey, teststep, teststart,
               hbin, sbin, passfail, testblock
        FROM MT_DIE_CLEAN_{technology}
        {where_clause}
        ORDER BY {order_expr}
        {limit_clause}
        """
        else:
            limit_clause = f"LIMIT {limit}" if limit and limit > 0 else ""
            # ORDER BY teststart DESC keeps the most recent passes when a LIMIT is
            # set, so the pass and fail date windows stay aligned.
            query = f"""
         SELECT mtlot, testprogramname, fablot, wafer, diex, diey, teststep, teststart,
               hbin, sbin, passfail, testblock
        FROM MT_DIE_CLEAN_{technology}
        {where_clause}
        ORDER BY teststart DESC
        {limit_clause}
        """

        logger.info("MT passes SQL:\n%s", query.strip())

        with RedshiftConnection(self.config) as conn:
            df = conn.execute_query(query)

        return df

    def load_from_feather(self, filepath: str) -> pd.DataFrame:
        """Load data from feather file.

        Args:
            filepath: Path to the feather file

        Returns:
            DataFrame loaded from the feather file
        """
        return pd.read_feather(filepath)

    def load_from_csv(self, filepath: str) -> pd.DataFrame:
        """Load data from CSV file.

        Args:
            filepath: Path to the CSV file

        Returns:
            DataFrame loaded from the CSV file
        """
        return pd.read_csv(filepath)

    def load_galaxy_data(
        self,
        fablots_wafers: list[tuple[str, str]],
        technology: str,
        test_area_steps: dict[str, list[str]] | None = None,
        extraction_type: str = "PARSED",
        output_format: str = "CSV",
        data_type: str = "as_uls_wcd_avro_filepath",
        output_dir: str | Path = "./galaxy_downloads",
        max_wait_seconds: int = 3600,
        poll_interval: int = 30,
        batch_size: int = 500,
        mt_locations: pd.DataFrame | None = None,
        slim_cache: bool = False,
        galaxy_config: GalaxyConfig | None = None,
        download_workers: int = 1,
    ) -> dict[str, pd.DataFrame]:
        """Fetch GalaXY test measurement data for a set of (fablot, wafer) pairs.

        For each (test_area, test_step) combination the (fablot, wafer) pairs are
        split into batches of ``batch_size`` and one GalaXY job is submitted per
        batch. Per-batch results are downloaded, decompressed and concatenated
        into a single DataFrame per test_step. Batching keeps the underlying
        Redshift query small enough to avoid WLM long-query aborts
        (e.g. ``ExeTime2hrAbort``). Applies the SBI1 dtype fixes from the
        reference notebook.

        Args:
            fablots_wafers: List of (fablot, wafer) tuples to include as ID filters.
            technology: Technology node identifier (e.g., 'BICS8_2T_D4-4P').
            test_area_steps: Mapping of test_area -> list of test_steps. Defaults to
                {"DS": ["SME1", "SME2"], "KGD": ["SBI1", "SKG1"]}.
            extraction_type: GalaXY extractionType (default 'PARSED').
            output_format: GalaXY outputFileFormat (default 'CSV').
            data_type: GalaXY dataType (default 'as_uls_wcd_avro_filepath').
            output_dir: Directory where raw .gz and .csv files are written.
            max_wait_seconds: Max time to wait per job. Defaults to 3600.
            poll_interval: Seconds between status polls. Defaults to 30.
            batch_size: Max (fablot, wafer) pairs per GalaXY job. Defaults to 500.
            mt_locations: Optional DataFrame with die-key columns
                (fablot, wafer, diex, diey). When provided, each batch is
                inner-joined to these keys immediately after reading so only
                labeled MT dice are retained in memory. This discards the
                (usually vast) majority of unlabeled rows per batch before they
                accumulate, preventing OOM on wide steps (SME1/SBI1). When None,
                full batches are kept (legacy behavior).
            slim_cache: When True, each batch is shrunk to labeled MT dice and
                cached as a compact per-batch feather; the raw .gz and .csv are
                deleted immediately after. Caps peak disk at roughly one raw
                batch instead of retaining every batch's raw files for the whole
                run. Resume still works (reads the slim feather). Requires
                mt_locations. When False (default) the raw .csv files are kept as
                the resume cache (legacy behavior).
            galaxy_config: Optional GalaxyConfig. Falls back to the client stored on
                the instance, or a new one built from env vars.
            download_workers: Number of batches to wait-for/download/process
                concurrently. Batches are fetched as their GalaXY jobs become
                ready (completion order), so a slow job no longer blocks ready
                ones. Higher values cut wall-clock time but raise peak RAM/disk
                (each in-flight batch can be multi-GB before it is shrunk).
                Defaults to 1 (legacy strict-serial behavior).

        Returns:
            Dict keyed by test_step (e.g., "SME1", "SBI1") -> loaded DataFrame.

        Raises:
            RuntimeError: If any job submission or download fails.
            TimeoutError: If any job does not complete within max_wait_seconds.
        """
        if not fablots_wafers:
            raise ValueError("fablots_wafers must not be empty")
        if batch_size <= 0:
            raise ValueError(f"batch_size must be positive, got {batch_size}")

        if test_area_steps is None:
            test_area_steps = {"DS": ["SME1", "SME2"], "KGD": ["SBI1", "SKG1"]}

        client = self._galaxy_client or GalaxyClient(galaxy_config)

        # Sorted so batch N holds the same wafers on every run (callers often pass
        # set-derived lists whose order changes per process); resume depends on it.
        id_filters_all = [
            [
                {"key": "fablot", "value": [fablot]},
                {"key": "wafer", "value": [wafer]},
            ]
            for fablot, wafer in sorted(fablots_wafers, key=lambda p: (str(p[0]), str(p[1])))
        ]

        # Split into batches of at most ``batch_size`` id_filters
        batches: list[list[list]] = [
            id_filters_all[i : i + batch_size] for i in range(0, len(id_filters_all), batch_size)
        ]
        logger.info(
            f"Split {len(id_filters_all)} (fablot, wafer) pairs into "
            f"{len(batches)} batch(es) of up to {batch_size}"
        )

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # slim_cache needs the MT keyset to shrink each batch before caching.
        if slim_cache and (mt_locations is None or mt_locations.empty):
            raise ValueError("slim_cache=True requires a non-empty mt_locations")

        # Per-batch cache artifact: a compact shrunk feather in slim mode, else
        # the full raw CSV (legacy). All cache-existence checks key off this.
        cache_ext = "feather" if slim_cache else "csv"

        def _cache_path(step: str, idx: int) -> Path:
            return output_dir / f"{step}_batch{idx + 1}.{cache_ext}"

        # Job manifest: per (step, batch) the GalaXY job ID plus a hash of the exact
        # request. Lets a restarted run reuse jobs submitted before a crash, and
        # guards cached batches against a changed wafer list.
        manifest_path = output_dir / "galaxy_jobs.json"
        manifest: dict[str, dict[str, str]] = {}
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text())
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning(f"Ignoring unreadable GalaXY job manifest {manifest_path}: {exc}")
        manifest_lock = threading.Lock()
        step_to_area = {step: area for area, steps in test_area_steps.items() for step in steps}

        def _key(step: str, idx: int) -> str:
            return f"{step}_batch{idx + 1}"

        def _batch_hash(step: str, idx: int) -> str:
            request = {
                "test_area": step_to_area[step],
                "test_step": step,
                "technology": technology,
                "extraction_type": extraction_type,
                "output_format": output_format,
                "data_type": data_type,
                "id_filters": batches[idx],
            }
            return hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()

        def _manifest_matches(step: str, idx: int) -> bool:
            entry = manifest.get(_key(step, idx))
            return bool(entry) and entry.get("batch_hash") == _batch_hash(step, idx)

        def _cache_valid(step: str, idx: int) -> bool:
            return (
                _cache_path(step, idx).exists()
                and _manifest_matches(step, idx)
                and bool(manifest[_key(step, idx)].get("cached"))
            )

        def _update_manifest(step: str, idx: int, **fields: object) -> None:
            with manifest_lock:
                entry = manifest.setdefault(_key(step, idx), {})
                entry.update(fields)
                tmp_path = manifest_path.with_name(manifest_path.name + ".tmp")
                tmp_path.write_text(json.dumps(manifest, indent=2))
                tmp_path.replace(manifest_path)

        def _submit(step: str, idx: int) -> str:
            id_filters = batches[idx]
            logger.info(
                f"Submitting GalaXY job: area={step_to_area[step]}, step={step}, "
                f"tech={technology}, batch={idx + 1}/{len(batches)}, "
                f"n_ids={len(id_filters)}"
            )
            job_id = client.submit_job(
                test_area=step_to_area[step],
                test_step=step,
                extraction_type=extraction_type,
                technology=technology,
                output_format=output_format,
                data_type=data_type,
                id_filters=id_filters,
            )
            with manifest_lock:
                manifest.pop(_key(step, idx), None)
            _update_manifest(step, idx, job_id=job_id, batch_hash=_batch_hash(step, idx))
            logger.info(f"  Job submitted: {step} batch {idx + 1} -> {job_id}")
            return job_id

        # 1. Determine which (test_step, batch) already have a valid cache on disk.
        # A cache file whose batch no longer matches the manifest hash is stale.
        all_test_steps = [step for steps in test_area_steps.values() for step in steps]
        for test_step in all_test_steps:
            stale = [
                i + 1
                for i in range(len(batches))
                if _cache_path(test_step, i).exists() and not _cache_valid(test_step, i)
            ]
            if stale:
                logger.warning(
                    f"Ignoring {len(stale)} cached {test_step} batch(es) with no matching "
                    f"job manifest entry (wafer batching changed); they will be re-fetched: "
                    f"{stale[:10]}{' ...' if len(stale) > 10 else ''}"
                )

        # 2. Submit jobs only for batches without a valid cache, reusing saved job IDs
        # whose request hash still matches (e.g. after a crash or GalaXY outage).
        job_ids: dict[str, dict[int, str]] = {}
        resumed: set[tuple[str, int]] = set()
        for test_step in all_test_steps:
            step_job_ids: dict[int, str] = {}
            for batch_idx in range(len(batches)):
                if _cache_valid(test_step, batch_idx):
                    logger.info(
                        f"Cached result exists for {test_step} batch {batch_idx + 1}; "
                        f"skipping GalaXY submission"
                    )
                    continue
                if _manifest_matches(test_step, batch_idx):
                    job_id = manifest[_key(test_step, batch_idx)]["job_id"]
                    logger.info(
                        f"Reusing saved GalaXY job for {test_step} batch {batch_idx + 1}: {job_id}"
                    )
                    step_job_ids[batch_idx] = job_id
                    resumed.add((test_step, batch_idx))
                    continue
                step_job_ids[batch_idx] = _submit(test_step, batch_idx)
            job_ids[test_step] = step_job_ids

        # 3. Wait, download, decompress, and load each batch; concat per test_step.
        # Cached steps skip the submit/wait/download path and read directly.
        # Uncached batches are fetched concurrently (download_workers threads) and
        # collected as their jobs finish, so a slow job no longer blocks ready ones.
        dataframes: dict[str, pd.DataFrame] = {}

        loc_cols = ["fablot", "wafer", "diex", "diey"]
        mt_keys: pd.DataFrame | None = None
        if mt_locations is not None and not mt_locations.empty:
            missing_keys = [c for c in loc_cols if c not in mt_locations.columns]
            if missing_keys:
                raise ValueError(f"mt_locations is missing die-key columns: {missing_keys}")
            mt_keys = mt_locations[loc_cols].drop_duplicates()

        def _read_restricted(csv_path: Path, test_step: str, batch_idx: int) -> pd.DataFrame:
            # Materialize only labeled MT dice: a full wide batch (~200k rows x
            # ~23k cols) costs ~100 GB in pandas and OOMs with parallel workers.
            if mt_keys is None:
                df = pd.read_csv(csv_path, low_memory=False)
                logger.info(f"  {test_step} batch {batch_idx + 1}: loaded {df.shape}")
                return df

            # Keep blank lines as rows so row index i maps to skiprows line i + 1.
            # low_memory=True tokenizes in small blocks; False holds every field
            # of the whole file in memory even with usecols (~90 GB per batch).
            keys = pd.read_csv(
                csv_path, usecols=loc_cols, skip_blank_lines=False, low_memory=True
            )
            keep_rows = keys.reset_index().merge(mt_keys, on=loc_cols, how="inner")["index"]
            keep_rows = keep_rows.sort_values(ignore_index=True)
            keep_lines = set((keep_rows + 1).tolist())
            df = pd.read_csv(
                csv_path,
                skiprows=lambda line: line != 0 and line not in keep_lines,
                low_memory=False,
            )
            try:
                pd.testing.assert_frame_equal(
                    df[loc_cols].reset_index(drop=True),
                    keys.loc[keep_rows, loc_cols].reset_index(drop=True),
                    check_dtype=False,
                )
            except AssertionError as exc:
                raise ValueError(
                    f"{test_step} batch {batch_idx + 1}: row-selective read of {csv_path} "
                    f"did not return the expected MT dice"
                ) from exc
            logger.info(
                f"  {test_step} batch {batch_idx + 1}: loaded {df.shape}, "
                f"restricted to MT dice {keys.dropna(how='all').shape[0]} -> {len(df)}"
            )
            return df

        def _read_cached(test_step: str, batch_idx: int, cache_path: Path) -> pd.DataFrame:
            logger.info(f"Reading cached {cache_path}")
            if slim_cache:
                # Slim cache is already restricted to MT dice.
                df = pd.read_feather(cache_path)
                logger.info(f"  {test_step} batch {batch_idx + 1}: loaded slim cache {df.shape}")
                return df
            return _read_restricted(cache_path, test_step, batch_idx)

        def _fetch_batch(test_step: str, batch_idx: int, job_id: str) -> pd.DataFrame:
            try:
                return _fetch_job(test_step, batch_idx, job_id)
            except RuntimeError as exc:
                # A saved job may have failed, expired, or lost its download URL.
                if (test_step, batch_idx) not in resumed:
                    raise
                logger.warning(
                    f"Saved GalaXY job {job_id} for {test_step} batch {batch_idx + 1} "
                    f"is unusable ({exc}); resubmitting"
                )
                return _fetch_job(test_step, batch_idx, _submit(test_step, batch_idx))

        def _fetch_job(test_step: str, batch_idx: int, job_id: str) -> pd.DataFrame:
            logger.info(
                f"Waiting for GalaXY job {test_step} batch "
                f"{batch_idx + 1}/{len(batches)} ({job_id})"
            )
            status = client.wait_for_job(
                job_id,
                max_wait_seconds=max_wait_seconds,
                poll_interval=poll_interval,
            )
            job_url = status.get("jobUrl")

            # Some GalaXY responses come back marked completed (jobStatesID==25)
            # before jobUrl is populated. Under load the URL-registration lag can
            # exceed a few minutes, so retry generously before giving up.
            retry = 0
            max_retries = 20
            while not job_url and retry < max_retries:
                retry += 1
                logger.warning(
                    f"GalaXY job {test_step} batch {batch_idx + 1} ({job_id}) "
                    f"reported completed but has no jobUrl; re-checking status "
                    f"in {poll_interval}s (attempt {retry}/{max_retries}). "
                    f"Response keys: {sorted(status.keys())}"
                )
                time.sleep(poll_interval)
                status = client.check_job_status(job_id)
                job_url = status.get("jobUrl")

            if not job_url:
                logger.error(
                    f"GalaXY job {test_step} batch {batch_idx + 1} ({job_id}) "
                    f"still has no jobUrl after retries. Full response: {status}"
                )
                raise RuntimeError(
                    f"GalaXY job {test_step} batch {batch_idx + 1} "
                    f"({job_id}) has no jobUrl. Response keys: "
                    f"{sorted(status.keys())}"
                )

            gz_path = output_dir / f"{test_step}_batch{batch_idx + 1}.gz"
            raw_csv = output_dir / f"{test_step}_batch{batch_idx + 1}.csv"
            logger.info(f"Downloading {test_step} batch {batch_idx + 1} to {gz_path}")
            client.download_result(job_url, str(gz_path))

            logger.info(f"Decompressing {gz_path} -> {raw_csv}")
            with gzip.open(gz_path, "rb") as f_in, open(raw_csv, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
            if not slim_cache:
                _update_manifest(test_step, batch_idx, cached=True)

            logger.info(f"Reading {raw_csv}")
            shrunk = _read_restricted(raw_csv, test_step, batch_idx)

            if slim_cache:
                # Persist only the shrunk frame, then drop the raw .gz/.csv so
                # peak disk stays near one batch instead of all batches.
                shrunk = shrunk.reset_index(drop=True)
                shrunk.to_feather(_cache_path(test_step, batch_idx))
                _update_manifest(test_step, batch_idx, cached=True)
                gz_path.unlink(missing_ok=True)
                raw_csv.unlink(missing_ok=True)

            return shrunk

        # Read cached batches inline; queue the rest for concurrent fetching.
        # Shrunk frames land in results keyed by (step, batch_idx) so the final
        # concat stays in batch order regardless of completion order.
        results: dict[tuple[str, int], pd.DataFrame] = {}
        pending: list[tuple[str, int, str]] = []
        for test_step in all_test_steps:
            for batch_idx in range(len(batches)):
                cache_path = _cache_path(test_step, batch_idx)
                if _cache_valid(test_step, batch_idx):
                    results[(test_step, batch_idx)] = _read_cached(test_step, batch_idx, cache_path)
                else:
                    pending.append((test_step, batch_idx, job_ids[test_step][batch_idx]))

        if pending:
            workers = max(1, min(download_workers, len(pending)))
            logger.info(
                f"Fetching {len(pending)} GalaXY batch(es) with {workers} download worker(s)"
            )
            with ThreadPoolExecutor(max_workers=workers) as executor:
                future_map = {
                    executor.submit(_fetch_batch, step, idx, job_id): (step, idx)
                    for step, idx, job_id in pending
                }
                for future in as_completed(future_map):
                    step, idx = future_map[future]
                    results[(step, idx)] = future.result()

        for test_step in all_test_steps:
            batch_dfs = [results[(test_step, i)] for i in range(len(batches))]
            combined = (
                pd.concat(batch_dfs, ignore_index=True) if len(batch_dfs) > 1 else batch_dfs[0]
            )

            # SBI1 requires explicit str casting for these columns (from notebook)
            if test_step.upper() == "SBI1":
                for col in ("progversion", "mapid"):
                    if col in combined.columns:
                        combined[col] = combined[col].astype(str)

            # SKG1 needs the same str cast (notebook cell 22 intended this but
            # had a typo referencing sbi1 twice).
            if test_step.upper() == "SKG1":
                for col in ("progversion", "mapid"):
                    if col in combined.columns:
                        combined[col] = combined[col].astype(str)

            logger.info(f"  {test_step}: total loaded {combined.shape}")
            dataframes[test_step] = combined

        return dataframes
