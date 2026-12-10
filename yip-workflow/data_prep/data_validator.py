"""Data validation module for BICS8 Die Risk Predictor"""

import logging
from dataclasses import dataclass, field

import pandas as pd

logger = logging.getLogger(__name__)

LOCATION_COLS = ["fablot", "wafer", "diex", "diey"]
REQUIRED_MT_COLS = LOCATION_COLS + ["passfail", "hbin", "teststep"]


@dataclass
class ValidationResult:
    """Holds the outcome of a validation run."""

    passed: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        lines = []
        if self.errors:
            lines += [f"  ERROR: {e}" for e in self.errors]
        if self.warnings:
            lines += [f"  WARNING: {w}" for w in self.warnings]
        return "\n".join(lines) if lines else "  All checks passed"


class DataValidator:
    """Validate DataFrames at each stage of the data engineering pipeline.

    Raises DataValidationError for hard failures (errors).
    Logs warnings for soft issues that don't block processing.

    Attributes:
        min_row_count: Minimum acceptable number of rows in any dataset
        max_null_pct: Maximum fraction of nulls allowed per feature column
        max_class_imbalance_ratio: Maximum ratio of majority to minority class
        min_merge_retention_pct: Minimum fraction of rows that must survive a merge
    """

    def __init__(
        self,
        min_row_count: int = 100,
        max_null_pct: float = 0.80,
        max_class_imbalance_ratio: float = 20.0,
        min_merge_retention_pct: float = 0.50,
    ) -> None:
        self.min_row_count = min_row_count
        self.max_null_pct = max_null_pct
        self.max_class_imbalance_ratio = max_class_imbalance_ratio
        self.min_merge_retention_pct = min_merge_retention_pct

    # ------------------------------------------------------------------
    # Public validation methods
    # ------------------------------------------------------------------

    def validate_mt_data(self, df: pd.DataFrame, label: str = "MT data") -> ValidationResult:
        """Validate raw MT failure/pass data loaded from Redshift.

        Checks:
        - Row count > minimum
        - Required columns present
        - passfail contains only 0 and 1
        - No duplicate die locations
        - hbin values in valid range (1–255)

        Args:
            df: MT DataFrame to validate
            label: Human-readable label for log messages

        Returns:
            ValidationResult with errors and warnings
        """
        errors, warnings = [], []

        self._check_not_empty(df, label, errors)
        self._check_required_columns(df, REQUIRED_MT_COLS, label, errors)

        if not errors:
            self._check_passfail_values(df, label, errors)
            self._check_hbin_range(df, label, errors)
            self._check_duplicate_locations(df, label, warnings)

        result = ValidationResult(passed=len(errors) == 0, errors=errors, warnings=warnings)
        self._log_result(result, label)
        return result

    def validate_galaxy_data(
        self, df: pd.DataFrame, label: str = "GalaXY data"
    ) -> ValidationResult:
        """Validate GalaXY data downloaded from the API.

        Checks:
        - Row count > minimum
        - Location columns present
        - No entirely-null feature columns
        - All feature columns are numeric

        Args:
            df: GalaXY DataFrame to validate
            label: Human-readable label for log messages

        Returns:
            ValidationResult with errors and warnings
        """
        errors, warnings = [], []

        self._check_not_empty(df, label, errors)
        self._check_required_columns(df, LOCATION_COLS, label, errors)

        if not errors:
            self._check_entirely_null_columns(df, label, warnings)
            self._check_non_numeric_features(df, label, warnings)

        result = ValidationResult(passed=len(errors) == 0, errors=errors, warnings=warnings)
        self._log_result(result, label)
        return result

    def validate_merged_data(
        self, merged_df: pd.DataFrame, pre_merge_count: int, label: str = "merged data"
    ) -> ValidationResult:
        """Validate the result of a merge operation.

        Checks:
        - Row count > minimum
        - Merge didn't drop more than allowed fraction of rows
        - Location columns still present

        Args:
            merged_df: DataFrame after merge
            pre_merge_count: Row count of the smaller input DataFrame before merge
            label: Human-readable label for log messages

        Returns:
            ValidationResult with errors and warnings
        """
        errors, warnings = [], []

        self._check_not_empty(merged_df, label, errors)
        self._check_required_columns(merged_df, LOCATION_COLS, label, errors)

        if not errors and pre_merge_count > 0:
            retention = len(merged_df) / pre_merge_count
            if retention < self.min_merge_retention_pct:
                errors.append(
                    f"{label}: merge retained only {retention:.1%} of rows "
                    f"(min {self.min_merge_retention_pct:.1%}) — check join keys"
                )

        result = ValidationResult(passed=len(errors) == 0, errors=errors, warnings=warnings)
        self._log_result(result, label)
        return result

    def validate_labeled_data(
        self, df: pd.DataFrame, label: str = "labeled data"
    ) -> ValidationResult:
        """Validate the final labeled dataset before feature selection and training.

        Checks:
        - Row count > minimum
        - Both pass (1) and fail (0) classes are present
        - Class imbalance within acceptable ratio
        - No constant (zero-variance) feature columns
        - High-null feature columns flagged

        Args:
            df: Combined labeled DataFrame with passfail column
            label: Human-readable label for log messages

        Returns:
            ValidationResult with errors and warnings
        """
        errors, warnings = [], []

        self._check_not_empty(df, label, errors)
        self._check_required_columns(df, LOCATION_COLS + ["passfail"], label, errors)

        if not errors:
            self._check_both_classes_present(df, label, errors)
            self._check_class_imbalance(df, label, warnings)
            self._check_constant_columns(df, label, warnings)
            self._check_high_null_columns(df, label, warnings)

        result = ValidationResult(passed=len(errors) == 0, errors=errors, warnings=warnings)
        self._log_result(result, label)
        return result

    def raise_if_failed(self, result: ValidationResult) -> None:
        """Raise DataValidationError if result has errors.

        Args:
            result: ValidationResult from any validate_* method
        """
        if not result.passed:
            raise DataValidationError(f"Data validation failed:\n{result}")

    def deduplicate_rows(
        self,
        df: pd.DataFrame,
        subset: list[str],
        label: str = "data",
        latest_by: str = "teststart",
    ) -> pd.DataFrame:
        """Drop structural duplicates and keep the latest row by timestamp column.

        Args:
            df: DataFrame to deduplicate.
            subset: Columns that define duplicate groups.
            label: Human-readable dataset label for log messages.
            latest_by: Timestamp column used to keep the latest row per group.

        Returns:
            Deduplicated DataFrame. If no duplicates exist, returns input unchanged.
        """
        if df.empty:
            return df

        missing_subset = [c for c in subset if c not in df.columns]
        if missing_subset:
            raise DataValidationError(
                f"{label}: missing required columns for deduplication: {missing_subset}"
            )

        before = len(df)
        duplicated_mask = df.duplicated(subset=subset, keep=False)
        if not duplicated_mask.any():
            return df

        if latest_by in df.columns:
            # Stable descending sort so newest timestamp wins per duplicate key.
            deduped = (
                df.assign(_latest_sort_key=pd.to_datetime(df[latest_by], errors="coerce"))
                .sort_values(by=["_latest_sort_key"], ascending=False, kind="mergesort")
                .drop_duplicates(subset=subset, keep="first")
                .drop(columns=["_latest_sort_key"])
            )
            logger.warning(
                f"{label}: dropping {before - len(deduped)} structural duplicates using key "
                f"{subset}; kept latest by '{latest_by}'"
            )
        else:
            deduped = df.drop_duplicates(subset=subset, keep="first")
            logger.warning(
                f"{label}: dropping {before - len(deduped)} structural duplicates using key "
                f"{subset}; column '{latest_by}' not found, kept first occurrence"
            )

        logger.info(f"{label}: rows after structural dedup {before} -> {len(deduped)}")
        return deduped.reset_index(drop=True)

    # ------------------------------------------------------------------
    # Private check helpers
    # ------------------------------------------------------------------

    def _check_not_empty(self, df: pd.DataFrame, label: str, errors: list[str]) -> None:
        if len(df) == 0:
            errors.append(f"{label}: DataFrame is empty")
        elif len(df) < self.min_row_count:
            errors.append(
                f"{label}: only {len(df)} rows — minimum required is {self.min_row_count}"
            )

    def _check_required_columns(
        self, df: pd.DataFrame, required: list[str], label: str, errors: list[str]
    ) -> None:
        missing = [c for c in required if c not in df.columns]
        if missing:
            errors.append(f"{label}: missing required columns: {missing}")

    def _check_passfail_values(self, df: pd.DataFrame, label: str, errors: list[str]) -> None:
        if "passfail" not in df.columns:
            return
        invalid = df["passfail"][~df["passfail"].isin([0, 1])]
        if len(invalid) > 0:
            errors.append(
                f"{label}: passfail contains unexpected values: {invalid.unique().tolist()}"
            )

    def _check_hbin_range(self, df: pd.DataFrame, label: str, errors: list[str]) -> None:
        if "hbin" not in df.columns:
            return
        out_of_range = df[(df["hbin"] < 1) | (df["hbin"] > 255)]
        if len(out_of_range) > 0:
            errors.append(f"{label}: {len(out_of_range)} rows have hbin values outside range 1–255")

    def _check_duplicate_locations(self, df: pd.DataFrame, label: str, warnings: list[str]) -> None:
        loc_cols = [c for c in LOCATION_COLS if c in df.columns]
        if not loc_cols:
            return
        duplicates = df.duplicated(subset=loc_cols).sum()
        if duplicates > 0:
            warnings.append(
                f"{label}: {duplicates} duplicate die locations found (fablot+wafer+diex+diey)"
            )

    def _check_entirely_null_columns(
        self, df: pd.DataFrame, label: str, warnings: list[str]
    ) -> None:
        feature_cols = [c for c in df.columns if c not in LOCATION_COLS]
        null_cols = [c for c in feature_cols if df[c].isna().all()]
        if null_cols:
            warnings.append(
                f"{label}: {len(null_cols)} columns are entirely null: {null_cols[:5]}{'...' if len(null_cols) > 5 else ''}"
            )

    def _check_non_numeric_features(
        self, df: pd.DataFrame, label: str, warnings: list[str]
    ) -> None:
        feature_cols = [c for c in df.columns if c not in LOCATION_COLS + ["passfail"]]
        non_numeric = [c for c in feature_cols if not pd.api.types.is_numeric_dtype(df[c])]
        if non_numeric:
            warnings.append(
                f"{label}: {len(non_numeric)} non-numeric feature columns: {non_numeric[:5]}"
            )

    def _check_both_classes_present(self, df: pd.DataFrame, label: str, errors: list[str]) -> None:
        classes = df["passfail"].unique()
        if 0 not in classes:
            errors.append(f"{label}: no failing dies (passfail=0) found — cannot train")
        if 1 not in classes:
            errors.append(f"{label}: no passing dies (passfail=1) found — cannot train")

    def _check_class_imbalance(self, df: pd.DataFrame, label: str, warnings: list[str]) -> None:
        counts = df["passfail"].value_counts()
        if len(counts) < 2:
            return
        majority = counts.max()
        minority = counts.min()
        ratio = majority / minority if minority > 0 else float("inf")
        if ratio > self.max_class_imbalance_ratio:
            warnings.append(
                f"{label}: class imbalance ratio is {ratio:.1f}:1 "
                f"(passes={counts.get(1, 0)}, fails={counts.get(0, 0)}) — "
                f"model may be biased"
            )

    def _check_constant_columns(self, df: pd.DataFrame, label: str, warnings: list[str]) -> None:
        feature_cols = [c for c in df.columns if c not in LOCATION_COLS + ["passfail"]]
        constant_cols = [c for c in feature_cols if df[c].nunique() <= 1]
        if constant_cols:
            warnings.append(
                f"{label}: {len(constant_cols)} constant (zero-variance) columns found — "
                f"will not contribute to ANOVA"
            )

    def _check_high_null_columns(self, df: pd.DataFrame, label: str, warnings: list[str]) -> None:
        feature_cols = [c for c in df.columns if c not in LOCATION_COLS + ["passfail"]]
        high_null = [c for c in feature_cols if df[c].isna().mean() > self.max_null_pct]
        if high_null:
            warnings.append(
                f"{label}: {len(high_null)} columns have >{self.max_null_pct:.0%} null values"
            )

    def _log_result(self, result: ValidationResult, label: str) -> None:
        if result.passed:
            warning_note = f" ({len(result.warnings)} warnings)" if result.warnings else ""
            logger.info(f"Validation passed for {label}{warning_note}")
        else:
            logger.error(f"Validation FAILED for {label}:\n{result}")
        for w in result.warnings:
            logger.warning(f"  {w}")


class DataValidationError(Exception):
    """Raised when a data validation check fails with errors."""
