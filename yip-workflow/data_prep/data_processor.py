"""Data processing module for combining MT and GalaXY data"""

import pandas as pd


class DataProcessor:
    """Process and merge manufacturing test data with GalaXY test data."""

    def merge_galaxy_datasets(
        self,
        sme1_df: pd.DataFrame,
        sme2_df: pd.DataFrame,
        sbi1_df: pd.DataFrame | None = None,
        skg1_df: pd.DataFrame | None = None,
    ) -> pd.DataFrame:
        """Merge GalaXY datasets from different test areas into a single dataset.

        Merges SME1 and SME2 (Design to Spec / DS tests) with SBI1 and SKG1
        (Known Good Die / KGD tests) on die location (fablot, wafer, diex, diey).
        Any of the KGD DataFrames may be omitted independently: when both are
        present they are merged into a wafer set first, when only one is
        present it is merged directly into the DS result, and when both are
        None the DS-only result is returned. Use this to run partial KGD (e.g.
        SBI1-only) or DS-only pipelines for products that don't produce every
        test step.

        Args:
            sme1_df: DataFrame from SME1 (Spec test area 1) — required.
            sme2_df: DataFrame from SME2 (Spec test area 2) — required.
            sbi1_df: DataFrame from SBI1 (KGD test area 1). Optional.
            skg1_df: DataFrame from SKG1 (KGD test area 2). Optional.

        Returns:
            Merged DataFrame containing features from all supplied test areas.
            Every feature column is prefixed by its source test step
            (``sme1.<col>``, ``sme2.<col>``, ``sbi1.<col>``, ``skg1.<col>``) so
            merges never collide on shared feature names. Location columns
            (``fablot``, ``wafer``, ``diex``, ``diey``) stay unprefixed.
            GalaXY-side ``passfail`` is dropped — the MT authoritative label is
            attached later by ``merge_with_mt_labels``.
        """
        loc_cols = ["fablot", "wafer", "diex", "diey"]
        loc_set = set(loc_cols)

        def _prefix(df: pd.DataFrame, step: str) -> pd.DataFrame:
            # Drop galaxy-side passfail (MT is authoritative) and prefix every
            # remaining non-key column with "<step>.".
            clean = df.drop(columns=["passfail"], errors="ignore")
            return clean.rename(columns=lambda c: c if c in loc_set else f"{step}.{c}")

        sme1_p = _prefix(sme1_df, "sme1")
        sme2_p = _prefix(sme2_df, "sme2")

        ds_df = sme1_p.merge(
            sme2_p,
            on=loc_cols,
            how="inner",
        )

        if sbi1_df is None and skg1_df is None:
            return ds_df

        sbi1_p = _prefix(sbi1_df, "sbi1") if sbi1_df is not None else None
        skg1_p = _prefix(skg1_df, "skg1") if skg1_df is not None else None

        if sbi1_p is not None and skg1_p is not None:
            wafer_df = sbi1_p.merge(
                skg1_p,
                on=loc_cols,
                how="inner",
            )
            return ds_df.merge(
                wafer_df,
                on=loc_cols,
                how="inner",
                suffixes=("_ds", "_wafer"),
            )

        # Exactly one of SBI1/SKG1 is present — merge it directly into DS.
        kgd_df = sbi1_p if sbi1_p is not None else skg1_p
        return ds_df.merge(
            kgd_df,
            on=loc_cols,
            how="inner",
            suffixes=("_ds", "_kgd"),
        )

    def extract_useful_columns(
        self, galaxy_df: pd.DataFrame, start_column_index: int = 35
    ) -> pd.DataFrame:
        """Extract feature columns from GalaXY data.

        Keeps location columns (fablot, wafer, diex, diey) and drops initial
        metadata columns, retaining only numeric feature columns starting at
        the specified index.

        Args:
            galaxy_df: Full GalaXY DataFrame with all columns
            start_column_index: Column index to start extracting features from. Defaults to 35

        Returns:
            DataFrame with location columns and extracted feature columns
        """
        location_cols = ["fablot", "wafer", "diex", "diey"]
        feature_cols = galaxy_df.columns[start_column_index:].tolist()
        return galaxy_df[location_cols + feature_cols]

    def merge_with_mt_labels(self, data_df: pd.DataFrame, mt_df: pd.DataFrame) -> pd.DataFrame:
        """Merge GalaXY test data with manufacturing test pass/fail labels.

        Args:
            data_df: DataFrame with GalaXY test features and location columns
            mt_df: DataFrame with MT data containing passfail labels

        Returns:
            Merged DataFrame with GalaXY features, passfail label, and
            ``teststart`` when available on the MT side (needed for temporal
            train/val/test splits downstream).
        """
        label_cols = ["fablot", "wafer", "diex", "diey", "passfail"]
        if "teststart" in mt_df.columns:
            label_cols.append("teststart")
        result_df = data_df.merge(
            mt_df[label_cols],
            on=["fablot", "wafer", "diex", "diey"],
            how="inner",
        )
        return result_df

    def save_to_feather(self, df: pd.DataFrame, filepath: str) -> None:
        """Save DataFrame to feather file format.

        Feather format provides fast serialization and is efficient for large DataFrames.

        Args:
            df: DataFrame to save
            filepath: Path where the feather file will be saved
        """
        df.to_feather(filepath)

    def save_to_csv(self, df: pd.DataFrame, filepath: str) -> None:
        """Save DataFrame to CSV file format.

        Args:
            df: DataFrame to save
            filepath: Path where the CSV file will be saved
        """
        df.to_csv(filepath, index=False)

    def get_feature_columns(
        self, df: pd.DataFrame, exclude_cols: list[str] | None = None
    ) -> list[str]:
        """Get feature column names excluding metadata and location columns.

        Args:
            df: DataFrame to extract feature columns from
            exclude_cols: Optional list of columns to exclude. Defaults to
                         ['fablot', 'wafer', 'diex', 'diey', 'passfail']

        Returns:
            List of feature column names
        """
        exclude = exclude_cols or ["fablot", "wafer", "diex", "diey", "passfail"]
        return [col for col in df.columns if col not in exclude]

    def split_by_label(self, df: pd.DataFrame) -> tuple:
        """Split data into passing and failing DataFrames based on passfail label.

        Excludes location and label columns, keeping only features.

        Args:
            df: Combined DataFrame with features and passfail label

        Returns:
            Tuple of (passing_df, failing_df) where:
            - passing_df: Features for dies with passfail == 1
            - failing_df: Features for dies with passfail == 0
        """
        exclude_cols = ["fablot", "wafer", "diex", "diey", "passfail"]
        feature_cols = [col for col in df.columns if col not in exclude_cols]

        passing_df = df[df.passfail == 1][feature_cols]
        failing_df = df[df.passfail == 0][feature_cols]

        return passing_df, failing_df
