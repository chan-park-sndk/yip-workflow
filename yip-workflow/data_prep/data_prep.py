#!/usr/bin/env python
"""Data preparation script for BICS8 Die Risk Predictor.

This script runs the data engineering pipeline independently of training:
1. Load MT failures and passes from Redshift
2. Validate raw MT data
3. Submit + download GalaXY jobs for SME1/SME2/SBI1/SKG1
4. Merge GalaXY test areas together and attach MT pass/fail labels
5. Validate merged dataset
6. Save intermediate artifacts (feather format)

Usage:
    python scripts/data_prep.py [--run_date YYYY-MM-DD]
    python scripts/data_prep.py  # Uses today's date
"""

import argparse
import logging
import os
import shutil
import sys
from datetime import datetime

import pandas as pd

from Die_Risk_Predictor_BiCS8.data_engineering.data_loader import DataLoader
from Die_Risk_Predictor_BiCS8.data_engineering.data_processor import DataProcessor
from Die_Risk_Predictor_BiCS8.data_engineering.data_validator import DataValidator
from Die_Risk_Predictor_BiCS8.data_engineering.galaxy_client import GalaxyClient
from Die_Risk_Predictor_BiCS8.utils.config import AppConfig
from Die_Risk_Predictor_BiCS8.utils.timing import StageTimer

logger = logging.getLogger(__name__)


class DataPrepPipeline:
    """Orchestrates the data preparation pipeline."""

    def __init__(
        self,
        run_date: str | None = None,
        testblock_patterns: list[str] | None = None,
        no_kgd: bool = False,
    ) -> None:
        """Initialize data prep pipeline.

        Args:
            run_date: Date string in YYYY-MM-DD format. Defaults to today.
            testblock_patterns: Optional CLI override for the MT `testblock` LIKE
                patterns. When provided, replaces ``config.yaml`` value.
            no_kgd: When True, drop only SKG1 from ``processing.test_area_steps``
                while keeping SBI1. Use for products that produce SBI1 but not
                SKG1. If the KGD area ends up empty it is removed entirely.
        """
        self.run_date = run_date or datetime.now().strftime("%Y-%m-%d")
        env = os.getenv("ENV", "dev").lower()
        self.config = AppConfig()
        self.output_dir = self.config.output_base_dir / env / f"run_date_{self.run_date}"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        if testblock_patterns is not None:
            self.config.processing.testblock_patterns = list(testblock_patterns)
        if no_kgd:
            # Drop only SKG1 from KGD; keep SBI1 features in the pipeline. If
            # the resulting KGD list is empty, drop the KGD area entirely so
            # downstream code doesn't submit empty GalaXY jobs.
            trimmed: dict[str, list[str]] = {}
            for area, steps in self.config.processing.test_area_steps.items():
                if area.upper() == "KGD":
                    kept = [s for s in steps if s.upper() != "SKG1"]
                    if kept:
                        trimmed[area] = kept
                else:
                    trimmed[area] = steps
            self.config.processing.test_area_steps = trimmed
            logger.info(
                "SKG1 disabled by --no_kgd; test_area_steps now: %s",
                self.config.processing.test_area_steps,
            )
        AppConfig.setup_logging(log_dir=str(self.output_dir / "logs"))
        logger.info("Command: %s", " ".join(sys.argv))
        self.validator = DataValidator()
        self.processor = DataProcessor()
        self.timer = StageTimer(name="data_prep")
        logger.info(f"Data prep pipeline initialized for run_date: {self.run_date}")

    @staticmethod
    def _log_dataset_preview(name: str, df: pd.DataFrame, head_rows: int = 5) -> None:
        """Log dataset shape and a small head preview for quick inspection."""
        logger.info(f"{name} shape: {df.shape}")
        if df.empty:
            logger.info(f"{name} head: <empty DataFrame>")
            return
        preview = df.head(head_rows).to_string(index=False)
        logger.info(f"{name} head({head_rows}):\n{preview}")

    @staticmethod
    def _log_testprogram_counts(name: str, df: pd.DataFrame) -> None:
        """Log unique testprogramname counts (descending) for coverage review."""
        if "testprogramname" not in df.columns or df.empty:
            logger.info(f"{name} testprogram counts: <none>")
            return
        counts = df["testprogramname"].value_counts()
        rows = "\n".join(f"  {prog:<28} {n:>10,}" for prog, n in counts.items())
        logger.info(
            f"{name} unique testprograms: {counts.size}\n"
            f"  {'testprogramname':<28} {'rows':>10}\n{rows}"
        )

    @staticmethod
    def _log_testblock_counts(name: str, df: pd.DataFrame) -> None:
        """Log unique testblocks and their testprogram breakdown for coverage review.

        Shows which testblocks actually matched the filter (with row counts) and,
        when available, the testprograms seen under each testblock.
        """
        if "testblock" not in df.columns or df.empty:
            logger.info(f"{name} testblock counts: <none>")
            return
        counts = df["testblock"].value_counts()
        rows = "\n".join(f"  {tb:<60} {n:>10,}" for tb, n in counts.items())
        logger.info(
            f"{name} unique testblocks: {counts.size}\n  {'testblock':<60} {'rows':>10}\n{rows}"
        )
        if "testprogramname" in df.columns:
            cross = (
                df.groupby("testblock")["testprogramname"].value_counts().reset_index(name="rows")
            )
            lines = "\n".join(
                f"  {r.testblock:<60} {r.testprogramname:<28} {r.rows:>10,}"
                for r in cross.itertuples(index=False)
            )
            logger.info(
                f"{name} testblock x testprogram breakdown:\n"
                f"  {'testblock':<60} {'testprogramname':<28} {'rows':>10}\n{lines}"
            )

    def run(self) -> None:
        """Execute the complete data preparation pipeline."""
        try:
            logger.info("Starting BICS8 Die Risk Predictor data prep pipeline")

            logger.info("Step 1: Loading manufacturing test data...")
            with self.timer.stage("load_mt_data"):
                mt_failures, mt_passes = self._load_mt_data()
            logger.info(f"[shape] MT failures: {mt_failures.shape}  MT passes: {mt_passes.shape}")

            logger.info("Step 1a: Validating MT data...")
            with self.timer.stage("validate_mt_data"):
                self.validator.raise_if_failed(
                    self.validator.validate_mt_data(mt_failures, label="MT failures")
                )
                self.validator.raise_if_failed(
                    self.validator.validate_mt_data(mt_passes, label="MT passes")
                )

            logger.info("Step 2: Fetching GalaXY test measurements...")
            with self.timer.stage("load_galaxy_data"):
                galaxy_dfs = self._load_galaxy_data(mt_failures, mt_passes)
            for _step, _gdf in galaxy_dfs.items():
                logger.info(f"[shape] GalaXY {_step}: {_gdf.shape}")

            logger.info("Step 2a: Validating GalaXY data...")
            with self.timer.stage("validate_galaxy_data"):
                for step_name, gdf in galaxy_dfs.items():
                    self.validator.raise_if_failed(
                        self.validator.validate_galaxy_data(gdf, label=f"GalaXY {step_name}")
                    )

            logger.info("Step 3: Merging GalaXY test areas + MT labels...")
            with self.timer.stage("merge_datasets"):
                combined_df = self._merge_datasets(mt_failures, mt_passes, galaxy_dfs)
            logger.info(f"[shape] combined dataset: {combined_df.shape}")
            if "passfail" in combined_df.columns:
                logger.info(
                    f"[shape] combined passfail balance: "
                    f"{combined_df['passfail'].value_counts().to_dict()}"
                )

            logger.info("Step 3a: Validating merged dataset...")
            with self.timer.stage("validate_merged"):
                self.validator.raise_if_failed(
                    self.validator.validate_labeled_data(combined_df, label="combined dataset")
                )

            # Validation passed — safe to drop the raw GalaXY CSVs now. If we
            # cleaned up earlier and validation failed, a re-run would have to
            # re-fetch every batch from GalaXY (4+ hours).
            galaxy_dl_dir = self.output_dir / "galaxy_downloads"
            if galaxy_dl_dir.exists():
                shutil.rmtree(galaxy_dl_dir)
                logger.info(f"Removed raw GalaXY downloads from {galaxy_dl_dir}")

            logger.info(
                f"Data prep completed. Combined dataset saved to "
                f"{self.output_dir}/02_combined_data.feather"
            )

        except Exception as e:
            logger.error(f"Data prep pipeline failed: {e}", exc_info=True)
            raise
        except BaseException as e:
            # Catches KeyboardInterrupt / SystemExit so we still log the reason.
            logger.error(f"Data prep pipeline interrupted: {type(e).__name__}: {e}")
            raise
        finally:
            self.timer.log_summary()
            self.timer.dump_json(self.output_dir / "pipeline_timings.json")

    def _load_mt_data(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Load MT failure and pass data from Redshift and persist artifacts."""
        loader = DataLoader(self.config.redshift)
        proc_cfg = self.config.processing

        if proc_cfg.fablot_allowlist:
            logger.info(f"Applying fablot allow-list: {len(proc_cfg.fablot_allowlist)} fablots")
        if proc_cfg.testblock_patterns:
            logger.info(
                f"Applying testblock filter: {len(proc_cfg.testblock_patterns)} patterns "
                f"{proc_cfg.testblock_patterns}"
            )
        if proc_cfg.testprogramname_filter:
            logger.info(f"Applying testprogramname filter: '{proc_cfg.testprogramname_filter}'")

        logger.info(f"Loading MT failures for technology: {proc_cfg.technology}")
        mt_failures = loader.load_mt_failures(
            technology=proc_cfg.technology,
            test_step_filter=proc_cfg.test_step_filter,
            hbin_threshold=proc_cfg.hbin_threshold,
            fablots=proc_cfg.fablot_allowlist or None,
            testblock_patterns=proc_cfg.testblock_patterns or None,
            testprogramname_filter=proc_cfg.testprogramname_filter or None,
            teststart_before=proc_cfg.teststart_before,
            teststart_after=proc_cfg.teststart_after,
        )
        logger.info(f"Loaded {len(mt_failures)} MT failure records")
        mt_failures = self.validator.deduplicate_rows(
            mt_failures,
            subset=["fablot", "wafer", "diex", "diey", "passfail"],
            label="MT failures",
            latest_by="teststart",
        )
        self._log_dataset_preview("MT failures", mt_failures)
        self._log_testblock_counts("MT failures", mt_failures)
        self._log_testprogram_counts("MT failures", mt_failures)

        # Pass fablot scope depends on sampling mode. In "stratified" mode we want
        # broad per-testprogram coverage, so passes are NOT narrowed to the
        # failure-derived fablots (that would collapse program coverage) -- only
        # the optional config allow-list applies. In "recent" mode we keep the
        # historical behaviour: restrict passes to fablots seen in failures.
        if proc_cfg.pass_sampling == "stratified":
            pass_fablots = proc_cfg.fablot_allowlist or None
        else:
            failure_fablots = mt_failures["fablot"].unique().tolist()
            if proc_cfg.fablot_allowlist:
                pass_fablots = [f for f in failure_fablots if f in set(proc_cfg.fablot_allowlist)]
            else:
                pass_fablots = failure_fablots

        pass_testprograms = None
        if proc_cfg.passes_from_failure_programs:
            pass_testprograms = sorted(mt_failures["testprogramname"].dropna().unique().tolist())
            logger.info(
                f"Restricting passes to {len(pass_testprograms)} failure testprograms: "
                f"{pass_testprograms}"
            )

        logger.info("Loading MT passes...")
        # NOTE: passes are NOT filtered by testblock, only by hbin=1 + fablot scope.
        mt_passes = loader.load_mt_passes(
            technology=proc_cfg.technology,
            test_step_filter=proc_cfg.test_step_filter,
            fablots=pass_fablots,
            limit=proc_cfg.passing_die_sampling,
            testprogramname_filter=proc_cfg.testprogramname_filter or None,
            teststart_before=proc_cfg.teststart_before,
            teststart_after=proc_cfg.teststart_after,
            pass_sampling=proc_cfg.pass_sampling,
            per_program_pass_quota=proc_cfg.per_program_pass_quota,
            sampling_seed=proc_cfg.sampling_seed,
            testprograms=pass_testprograms,
        )
        logger.info(f"Loaded {len(mt_passes)} MT pass records")
        mt_passes = self.validator.deduplicate_rows(
            mt_passes,
            subset=["fablot", "wafer", "diex", "diey", "passfail"],
            label="MT passes",
            latest_by="teststart",
        )
        self._log_dataset_preview("MT passes", mt_passes)
        self._log_testblock_counts("MT passes", mt_passes)
        self._log_testprogram_counts("MT passes", mt_passes)

        failures_path = self.output_dir / "01_mt_failures.feather"
        mt_failures.to_feather(failures_path)
        logger.info(f"Saved MT failures to {failures_path}")

        passes_path = self.output_dir / "01_mt_passes.feather"
        mt_passes.to_feather(passes_path)
        logger.info(f"Saved MT passes to {passes_path}")

        return mt_failures, mt_passes

    def _load_galaxy_data(self, mt_failures: pd.DataFrame, mt_passes: pd.DataFrame) -> dict:
        """Fetch GalaXY test measurements for each (fablot, wafer) in MT data."""
        loader = DataLoader(
            self.config.redshift,
            galaxy_client=GalaxyClient(self.config.galaxy),
        )
        proc_cfg = self.config.processing

        # Union of (fablot, wafer) pairs across failures + passes
        fw_fail = mt_failures[["fablot", "wafer"]].astype(str)
        fw_pass = mt_passes[["fablot", "wafer"]].astype(str)
        fablots_wafers = list(
            {
                (row.fablot, row.wafer)
                for row in pd.concat([fw_fail, fw_pass], ignore_index=True).itertuples(index=False)
            }
        )
        logger.info(
            f"Submitting GalaXY jobs for {len(fablots_wafers)} unique (fablot, wafer) pairs"
        )

        # Die keys with MT labels; each GalaXY batch is inner-joined to these
        # right after reading so unlabeled rows never accumulate in memory.
        loc_cols = ["fablot", "wafer", "diex", "diey"]
        mt_locations = pd.concat(
            [mt_failures[loc_cols], mt_passes[loc_cols]], ignore_index=True
        ).drop_duplicates()

        galaxy_dfs = loader.load_galaxy_data(
            fablots_wafers=fablots_wafers,
            technology=proc_cfg.galaxy_technology,
            test_area_steps=proc_cfg.test_area_steps,
            extraction_type=proc_cfg.galaxy_extraction_type,
            output_format=proc_cfg.galaxy_output_format,
            data_type=proc_cfg.galaxy_data_type,
            output_dir=self.output_dir / "galaxy_downloads",
            max_wait_seconds=proc_cfg.galaxy_max_wait_seconds,
            poll_interval=proc_cfg.galaxy_poll_interval,
            batch_size=proc_cfg.galaxy_batch_size,
            mt_locations=mt_locations,
            slim_cache=proc_cfg.galaxy_slim_cache,
            download_workers=proc_cfg.galaxy_download_workers,
        )

        for step_name in sorted(galaxy_dfs):
            self._log_dataset_preview(f"GalaXY {step_name}", galaxy_dfs[step_name])

        return galaxy_dfs

    def _merge_datasets(
        self,
        mt_failures: pd.DataFrame,
        mt_passes: pd.DataFrame,
        galaxy_dfs: dict,
    ) -> pd.DataFrame:
        """Merge GalaXY test areas together and attach MT pass/fail labels."""
        # Required steps come from config so KGD (or any area) can be toggled off
        # via config.yaml / --no_kgd without touching this code path.
        test_area_steps = self.config.processing.test_area_steps
        required = {step for steps in test_area_steps.values() for step in steps}
        missing = required - set(galaxy_dfs)
        if missing:
            raise RuntimeError(
                f"GalaXY fetch missing test steps: {sorted(missing)}. Got: {sorted(galaxy_dfs)}"
            )

        # Notebook cell 14: restrict each GalaXY DF to MT dice BEFORE the merge.
        # Same final row set but dramatically smaller intermediate joins.
        loc_cols = ["fablot", "wafer", "diex", "diey"]
        mt_locations = pd.concat(
            [mt_failures[loc_cols], mt_passes[loc_cols]], ignore_index=True
        ).drop_duplicates()
        pre_merge_min = len(mt_locations)
        for step_name in sorted(required):
            before = len(galaxy_dfs[step_name])
            galaxy_dfs[step_name] = galaxy_dfs[step_name].merge(
                mt_locations, on=loc_cols, how="inner"
            )
            logger.info(
                f"  {step_name}: filtered to MT dice {before} -> {len(galaxy_dfs[step_name])}"
            )

        # KGD is optional — pass None if the area is disabled in the config.
        merged_galaxy = self.processor.merge_galaxy_datasets(
            sme1_df=galaxy_dfs["SME1"],
            sme2_df=galaxy_dfs["SME2"],
            sbi1_df=galaxy_dfs.get("SBI1"),
            skg1_df=galaxy_dfs.get("SKG1"),
        )
        n_areas = len(test_area_steps)
        logger.info(f"Merged GalaXY shape ({n_areas} area(s)): {merged_galaxy.shape}")
        self._log_dataset_preview("Merged GalaXY", merged_galaxy)

        self.validator.raise_if_failed(
            self.validator.validate_merged_data(
                merged_galaxy,
                pre_merge_count=pre_merge_min,
                label=f"GalaXY merge ({n_areas} area(s))",
            )
        )

        useful_galaxy = self.processor.extract_useful_columns(
            merged_galaxy,
            start_column_index=self.config.processing.galaxy_start_column_index,
        )
        logger.info(f"GalaXY after column extraction: {useful_galaxy.shape}")
        self._log_dataset_preview("GalaXY useful columns", useful_galaxy)

        mt_labels = pd.concat([mt_passes, mt_failures], ignore_index=True)
        self._log_dataset_preview("MT labels (pass+fail)", mt_labels)
        combined = self.processor.merge_with_mt_labels(useful_galaxy, mt_labels)
        logger.info(f"Combined dataset shape: {combined.shape}")
        self._log_dataset_preview("Combined dataset", combined)

        output_path = self.output_dir / "02_combined_data.feather"
        self.processor.save_to_feather(combined, str(output_path))
        logger.info(f"Saved combined data to {output_path}")

        # NOTE: raw GalaXY downloads are cleaned up in run() only after the
        # combined dataset passes validation, so failed runs leave the CSVs on
        # disk for salvage/re-merge without another 4+ hour re-fetch.

        return combined


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Prepare BICS8 Die Risk Predictor training data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--run_date",
        type=str,
        default=None,
        help="Run date in YYYY-MM-DD format (defaults to today)",
    )
    parser.add_argument(
        "--testblocks",
        type=str,
        nargs="+",
        default=None,
        metavar="PATTERN",
        help=(
            "Override config.yaml testblock_patterns with one or more substrings. "
            "Each pattern becomes a `testblock LIKE '%%PATTERN%%'` clause OR'd "
            "together in the MT failures query. "
            "Example: --testblocks tb__3358__Processing tb__7295__USERMODE"
        ),
    )
    parser.add_argument(
        "--no_kgd",
        action="store_true",
        help=(
            "Skip only the SKG1 step within the KGD test area; SBI1 is still "
            "fetched and merged. Use for products that produce SBI1 but not "
            "SKG1 data."
        ),
    )

    args = parser.parse_args()

    if args.run_date:
        try:
            parsed_date = datetime.strptime(args.run_date, "%Y-%m-%d").date()
        except ValueError:
            parser.error("run_date must be in YYYY-MM-DD format")

        if parsed_date > datetime.now().date():
            parser.error("run_date cannot be in the future")

    pipeline = DataPrepPipeline(
        run_date=args.run_date,
        testblock_patterns=args.testblocks,
        no_kgd=args.no_kgd,
    )
    pipeline.run()


if __name__ == "__main__":
    main()
