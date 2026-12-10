# Technical Specification: Failure Die Correlation Analysis

**Document Version:** 1.0  
**Date:** 2026-12-10  
**Status:** Technical Details for Implementation

---

## 1. Module Specifications

### 1.1 Module: `spatial_query.py`

**Purpose:** Fast spatial queries on wafer die coordinates

```python
class WaferSpatialIndex:
    """K-D tree based spatial index for fast neighbor queries."""
    
    def __init__(self, metric='chebyshev', k=2):
        """
        Args:
            metric: 'chebyshev' (8-neighbor) or 'euclidean'
            k: 2 (2D coordinates: x, y)
        """
        self.tree = None
        self.coordinates = None
        self.df_index_map = {}
    
    def build_from_dataframe(self, df):
        """Build spatial index from DataFrame.
        
        Args:
            df: DataFrame with columns ['diex', 'diey', 'fablot', 'wafer', ...]
        """
        # Extract coordinates
        # Build K-D tree
        # Store mapping between tree nodes and DataFrame indices
    
    def get_8_neighbors(self, x, y, include_self=False):
        """Get 8-neighbor cells (Chebyshev distance = 1).
        
        Returns:
            List of (x, y) coordinates within Chebyshev distance 1
        """
        neighbors = []
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                if not include_self and dx == 0 and dy == 0:
                    continue
                neighbors.append((x + dx, y + dy))
        return neighbors
    
    def get_dies_at_coordinates(self, coordinates, wafer_id=None):
        """Get die data at specific coordinates.
        
        Args:
            coordinates: List of (x, y) tuples
            wafer_id: Filter by wafer (optional)
        
        Returns:
            DataFrame with die data at requested coordinates
        """
        pass
    
    def query_radius(self, x, y, radius):
        """Query all dies within radius.
        
        Args:
            radius: Distance threshold (1 for 8-neighbor, 2 for 24-neighbor)
        
        Returns:
            DataFrame of dies within radius
        """
        pass


class NeighborQueryEngine:
    """High-level interface for neighbor queries."""
    
    def __init__(self, spatial_index):
        self.index = spatial_index
    
    def find_good_neighbors(self, failure_die_x, failure_die_y, wafer_df, 
                           min_neighbors=1):
        """
        Find good dies neighboring a failure die.
        
        Args:
            failure_die_x, failure_die_y: Failure die coordinates
            wafer_df: DataFrame with passfail column
            min_neighbors: Minimum required good neighbors
        
        Returns:
            good_dies_df: DataFrame of good dies
            neighbor_coords: List of (x, y) tuples
            coverage: int (number of neighbors found / 8)
        """
        neighbor_coords = self.index.get_8_neighbors(
            failure_die_x, 
            failure_die_y, 
            include_self=False
        )
        
        # Get dies at neighbor coordinates
        neighbor_dies = self.index.get_dies_at_coordinates(neighbor_coords)
        
        # Filter to good dies only
        good_dies = neighbor_dies[neighbor_dies['passfail'] == 0]
        
        if len(good_dies) < min_neighbors:
            return None, neighbor_coords, 0
        
        return good_dies, neighbor_coords, len(good_dies) / 8
```

---

### 1.2 Module: `neighbors.py`

**Purpose:** Neighbor selection logic and feature extraction

```python
class NeighborSelector:
    """Select and prepare neighbors for correlation analysis."""
    
    def __init__(self, config=None):
        """
        Args:
            config: FailureAnalysisConfig object
        """
        self.config = config or FailureAnalysisConfig()
        self.min_good_neighbors = self.config.min_good_neighbors
    
    def select_neighbors(self, failure_die_row, merged_df, wafer_df=None):
        """
        Select 8 neighboring good dies around a failure die.
        
        Args:
            failure_die_row: Series with failure die data
            merged_df: Full merged DataFrame
            wafer_df: (Optional) Pre-filtered wafer DataFrame for efficiency
        
        Returns:
            {
                'failure_die': Series,
                'neighbors': DataFrame,
                'num_found': int,
                'coverage': float (0-1),
                'skip_reason': str or None
            }
        """
        x_f = failure_die_row['diex']
        y_f = failure_die_row['diey']
        wafer_id = failure_die_row['wafer']
        
        # Use pre-filtered wafer_df if provided, else filter from merged_df
        if wafer_df is None:
            wafer_df = merged_df[merged_df['wafer'] == wafer_id]
        
        # Get 8 neighbor coordinates
        neighbor_coords = [
            (x_f + dx, y_f + dy)
            for dx in [-1, 0, 1]
            for dy in [-1, 0, 1]
            if not (dx == 0 and dy == 0)
        ]
        
        # Find dies at neighbor coordinates (good dies only)
        neighbors = []
        for nx, ny in neighbor_coords:
            neighbor_die = wafer_df[
                (wafer_df['diex'] == nx) &
                (wafer_df['diey'] == ny) &
                (wafer_df['passfail'] == 0)  # Good die
            ]
            if not neighbor_die.empty:
                neighbors.append(neighbor_die.iloc[0])
        
        neighbor_df = pd.DataFrame(neighbors)
        
        # Check if sufficient neighbors
        if len(neighbor_df) < self.min_good_neighbors:
            return {
                'failure_die': failure_die_row,
                'neighbors': None,
                'num_found': len(neighbor_df),
                'coverage': len(neighbor_df) / 8,
                'skip_reason': f'Insufficient neighbors ({len(neighbor_df)}/{self.min_good_neighbors} required)'
            }
        
        return {
            'failure_die': failure_die_row,
            'neighbors': neighbor_df,
            'num_found': len(neighbor_df),
            'coverage': len(neighbor_df) / 8,
            'skip_reason': None
        }
    
    def extract_sme_features(self, failure_row, neighbor_rows):
        """
        Extract SME1/SME2/SME3 feature columns.
        
        Args:
            failure_row: Series with failure die data
            neighbor_rows: DataFrame with neighbor data
        
        Returns:
            {
                'failure_features': dict,
                'neighbor_features': list of dicts,
                'feature_names': list,
                'sme_areas': list ['sme1', 'sme2', 'sme3']
            }
        """
        # Identify SME columns (prefix: sme1.*, sme2.*, sme3.*)
        all_cols = set(failure_row.index)
        sme_cols = {
            col for col in all_cols 
            if any(col.startswith(f'{sme}.') for sme in ['sme1', 'sme2', 'sme3'])
        }
        
        return {
            'failure_features': failure_row[list(sme_cols)].to_dict(),
            'neighbor_features': [
                row[list(sme_cols)].to_dict()
                for _, row in neighbor_rows.iterrows()
            ],
            'feature_names': sorted(list(sme_cols)),
            'sme_areas': list(set(col.split('.')[0] for col in sme_cols))
        }
```

---

### 1.3 Module: `correlation.py`

**Purpose:** Correlation computation and statistical analysis

```python
import numpy as np
from scipy import stats


class CorrelationAnalyzer:
    """Compute correlations between failure and good die features."""
    
    METRIC_FUNCTIONS = {
        'pearson': 'pearsonr',
        'spearman': 'spearmanr',
        'distance': '_distance_based'
    }
    
    def compute(self, failure_value, good_die_values, metric='pearson'):
        """
        Compute correlation between one failure measurement and good die measurements.
        
        Args:
            failure_value: float (single value from failure die)
            good_die_values: array of floats (measurements from good dies)
            metric: 'pearson' | 'spearman' | 'distance'
        
        Returns:
            {
                'correlation': float,
                'p_value': float,
                'effect_size': float,
                'statistic': float,
                'sample_size': int,
                'metric': str
            }
        """
        good_die_values = np.array(good_die_values, dtype=float)
        n = len(good_die_values)
        
        if n < 2:
            return {
                'correlation': np.nan,
                'p_value': np.nan,
                'effect_size': np.nan,
                'statistic': np.nan,
                'sample_size': n,
                'metric': metric,
                'note': 'Insufficient samples'
            }
        
        if metric == 'pearson':
            # Create synthetic series with repeated failure value
            failure_series = np.array([failure_value] * n)
            corr, p_val = stats.pearsonr(failure_series, good_die_values)
        
        elif metric == 'spearman':
            failure_series = np.array([failure_value] * n)
            corr, p_val = stats.spearmanr(failure_series, good_die_values)
        
        elif metric == 'distance':
            # Distance-based: how different is failure from good dies?
            mean_good = np.mean(good_die_values)
            std_good = np.std(good_die_values)
            
            if std_good == 0:
                z_score = 0 if failure_value == mean_good else np.inf
            else:
                z_score = (failure_value - mean_good) / std_good
            
            corr = -abs(z_score) / (1 + abs(z_score))  # Normalize to [-1, 0]
            p_val = 1 - stats.norm.cdf(abs(z_score))
        
        else:
            raise ValueError(f"Unknown metric: {metric}")
        
        # Compute effect size (Cohen's d)
        effect_size = self._cohens_d(failure_value, good_die_values)
        
        return {
            'correlation': corr,
            'p_value': p_val,
            'effect_size': effect_size,
            'statistic': corr if metric != 'distance' else z_score,
            'sample_size': n,
            'metric': metric
        }
    
    def compute_batch(self, failure_dict, neighbor_dicts, metric='pearson'):
        """
        Compute correlations for all features at once.
        
        Args:
            failure_dict: {'feature1': value, 'feature2': value, ...}
            neighbor_dicts: [{'feature1': value, ...}, ...]
            metric: Correlation metric
        
        Returns:
            {
                'feature1': {correlation result dict},
                'feature2': {correlation result dict},
                ...
            }
        """
        results = {}
        
        for feature_name, failure_value in failure_dict.items():
            # Extract same feature from all neighbors
            neighbor_values = [
                neighbor.get(feature_name, np.nan)
                for neighbor in neighbor_dicts
            ]
            
            # Remove NaN values
            valid_values = [v for v in neighbor_values if not np.isnan(v)]
            
            if not valid_values:
                results[feature_name] = {
                    'correlation': np.nan,
                    'p_value': np.nan,
                    'sample_size': 0,
                    'note': 'No valid neighbor values'
                }
            else:
                results[feature_name] = self.compute(
                    failure_value,
                    valid_values,
                    metric
                )
        
        return results
    
    @staticmethod
    def _cohens_d(value1, values_array):
        """Compute Cohen's d effect size.
        
        Args:
            value1: Single value (failure die)
            values_array: Array of values (good dies)
        
        Returns:
            Cohen's d statistic
        """
        values_array = np.array(values_array, dtype=float)
        mean_good = np.mean(values_array)
        std_good = np.std(values_array, ddof=1)  # Sample std
        
        if std_good == 0:
            return 0.0
        
        return (value1 - mean_good) / std_good


class FeatureRanker:
    """Rank features by correlation strength and significance."""
    
    def rank(self, correlation_results, top_k=None, min_p_value=0.05):
        """
        Rank features by correlation strength.
        
        Args:
            correlation_results: Dict from CorrelationAnalyzer.compute_batch()
            top_k: Return top K features (None = all)
            min_p_value: Significance threshold
        
        Returns:
            [
                {
                    'rank': 1,
                    'feature': 'sme1.vt_width',
                    'correlation': 0.87,
                    'p_value': 0.0001,
                    'effect_size': 1.2,
                    'significant': True,
                    'interpretation': 'Strong positive correlation'
                },
                ...
            ]
        """
        # Filter to statistically significant correlations
        significant = {
            feat: result
            for feat, result in correlation_results.items()
            if result.get('p_value', 1) < min_p_value
        }
        
        # Sort by absolute correlation value
        sorted_features = sorted(
            significant.items(),
            key=lambda x: abs(x[1]['correlation']),
            reverse=True
        )
        
        # Limit to top_k
        if top_k:
            sorted_features = sorted_features[:top_k]
        
        # Prepare output with interpretation
        ranked = []
        for rank, (feature, result) in enumerate(sorted_features, 1):
            ranked.append({
                'rank': rank,
                'feature': feature,
                'correlation': result['correlation'],
                'p_value': result['p_value'],
                'effect_size': result['effect_size'],
                'sample_size': result['sample_size'],
                'significant': result['p_value'] < min_p_value,
                'interpretation': self._interpret(result)
            })
        
        return ranked
    
    @staticmethod
    def _interpret(result):
        """Generate human-readable interpretation of result."""
        corr = result['correlation']
        p_val = result['p_value']
        effect = abs(result['effect_size'])
        
        if np.isnan(corr):
            return "Insufficient data"
        
        if p_val >= 0.05:
            return f"Not significant (p={p_val:.3f})"
        
        direction = "positive" if corr > 0 else "negative"
        magnitude = "strong" if abs(corr) > 0.7 else "moderate" if abs(corr) > 0.4 else "weak"
        effect_text = "large" if effect > 0.8 else "medium" if effect > 0.5 else "small"
        
        return f"{magnitude.capitalize()} {direction} correlation (r={corr:.3f}, {effect_text} effect)"
```

---

### 1.4 Module: `analyzer.py`

**Purpose:** Main orchestrator for failure analysis

```python
class FailureAnalyzer:
    """Main class orchestrating failure die correlation analysis."""
    
    def __init__(self, config=None):
        """
        Args:
            config: FailureAnalysisConfig object
        """
        self.config = config or FailureAnalysisConfig()
        self.neighbor_selector = NeighborSelector(config)
        self.correlation_analyzer = CorrelationAnalyzer()
        self.feature_ranker = FeatureRanker()
    
    def analyze_failure_die(self, failure_die_row, merged_df):
        """
        Analyze a single failure die.
        
        Returns:
            {
                'failure_die_id': str,
                'coordinates': (x, y),
                'wafer_id': str,
                'neighbor_selection': {
                    'found': int,
                    'required': int,
                    'coverage': float,
                    'skip_reason': str or None
                },
                'correlation_results': [...],  # Ranked features
                'top_correlated_features': [...]  # Top K
            }
        """
        # Select neighbors
        selection_result = self.neighbor_selector.select_neighbors(
            failure_die_row, 
            merged_df
        )
        
        if selection_result['skip_reason']:
            return {
                'failure_die_id': f"{failure_die_row['wafer']}_({failure_die_row['diex']},{failure_die_row['diey']})",
                'coordinates': (failure_die_row['diex'], failure_die_row['diey']),
                'wafer_id': failure_die_row['wafer'],
                'skipped': True,
                'skip_reason': selection_result['skip_reason']
            }
        
        # Extract features
        feature_data = self.neighbor_selector.extract_sme_features(
            selection_result['failure_die'],
            selection_result['neighbors']
        )
        
        # Compute correlations
        correlations = self.correlation_analyzer.compute_batch(
            feature_data['failure_features'],
            feature_data['neighbor_features'],
            metric=self.config.correlation_metric
        )
        
        # Rank features
        ranked = self.feature_ranker.rank(
            correlations,
            top_k=self.config.top_k_features,
            min_p_value=self.config.correlation_threshold
        )
        
        return {
            'failure_die_id': f"{failure_die_row['wafer']}_({failure_die_row['diex']},{failure_die_row['diey']})",
            'coordinates': (failure_die_row['diex'], failure_die_row['diey']),
            'wafer_id': failure_die_row['wafer'],
            'skipped': False,
            'neighbor_coverage': selection_result['coverage'],
            'num_good_neighbors': selection_result['num_found'],
            'num_features_analyzed': len(feature_data['feature_names']),
            'correlation_results': ranked,
            'top_correlated_features': ranked[:3] if ranked else []
        }
    
    def analyze_batch(self, failure_dies, merged_df):
        """
        Analyze all failure dies.
        
        Returns:
            {
                'results': [analysis results for each failure die],
                'summary': {
                    'total_failures': int,
                    'successfully_analyzed': int,
                    'skipped': int,
                    'skip_reasons': dict,
                    'avg_num_neighbors': float,
                    'top_correlated_across_wafer': [...]
                }
            }
        """
        results = []
        
        for idx, (_, failure_row) in enumerate(failure_dies.iterrows()):
            result = self.analyze_failure_die(failure_row, merged_df)
            results.append(result)
            
            if (idx + 1) % 100 == 0:
                logger.info(f"Analyzed {idx + 1}/{len(failure_dies)} failure dies")
        
        # Compute summary statistics
        summary = self._compute_summary(results)
        
        return {
            'results': results,
            'summary': summary
        }
    
    def _compute_summary(self, results):
        """Aggregate summary statistics across all analyses."""
        total = len(results)
        skipped = sum(1 for r in results if r.get('skipped', False))
        analyzed = total - skipped
        
        # Collect all feature correlations
        all_correlations = {}
        neighbor_counts = []
        
        for result in results:
            if not result.get('skipped'):
                neighbor_counts.append(result['num_good_neighbors'])
                for feat_result in result.get('correlation_results', []):
                    feat_name = feat_result['feature']
                    if feat_name not in all_correlations:
                        all_correlations[feat_name] = []
                    all_correlations[feat_name].append(feat_result['correlation'])
        
        # Compute average correlations
        avg_correlations = {
            feat: np.mean(corrs)
            for feat, corrs in all_correlations.items()
        }
        
        top_features = sorted(
            avg_correlations.items(),
            key=lambda x: abs(x[1]),
            reverse=True
        )[:10]
        
        return {
            'total_failures': total,
            'successfully_analyzed': analyzed,
            'skipped': skipped,
            'skip_rate': skipped / total if total > 0 else 0,
            'avg_good_neighbors': np.mean(neighbor_counts) if neighbor_counts else 0,
            'top_correlated_features_overall': [
                {'feature': feat, 'avg_correlation': corr}
                for feat, corr in top_features
            ]
        }
```

---

## 2. Configuration Schema

```python
from dataclasses import dataclass
from typing import Optional


@dataclass
class FailureAnalysisConfig:
    """Configuration for failure die correlation analysis."""
    
    # Feature selection
    enabled: bool = True
    
    # Neighbor selection
    neighbor_distance: int = 1  # Chebyshev distance for 8-neighbor
    min_good_neighbors: int = 3  # Minimum required good neighbors
    
    # Statistical analysis
    correlation_metric: str = 'pearson'  # ['pearson', 'spearman', 'distance']
    correlation_threshold: float = 0.5  # Minimum significant correlation (0-1)
    min_p_value: float = 0.05  # Statistical significance threshold
    
    # Output
    top_k_features: int = 10  # Report top K correlated features
    output_format: str = 'parquet'  # ['parquet', 'csv', 'json']
    output_dir: Optional[str] = None
    
    # Reporting
    generate_report: bool = True
    include_visualizations: bool = True
    report_format: str = 'html'  # ['html', 'pdf', 'markdown']
```

---

## 3. Data Input/Output Specifications

### 3.1 Input DataFrame Schema

**From DataProcessor.merge_galaxy_datasets():**
```
Columns:
- fablot: str (fab location)
- wafer: str (wafer ID)
- diex: int (die x coordinate)
- diey: int (die y coordinate)
- passfail: int (0=pass/good, 1=fail)
- sme1.<feature_1>: float
- sme1.<feature_2>: float
- ...
- sme2.<feature_1>: float
- sme2.<feature_2>: float
- ...
- sme3.<feature_1>: float (optional)
- sme3.<feature_2>: float (optional)
- ...

Shape: (N_dies, ~100-200 columns depending on test area coverage)
```

### 3.2 Output Schema

**Per-Failure Analysis Result:**
```json
{
  "failure_die_id": "WAFER_12345_(100,200)",
  "coordinates": [100, 200],
  "wafer_id": "WAFER_12345",
  "skipped": false,
  "neighbor_coverage": 1.0,
  "num_good_neighbors": 8,
  "num_features_analyzed": 156,
  "correlation_results": [
    {
      "rank": 1,
      "feature": "sme1.vt_width",
      "correlation": 0.87,
      "p_value": 0.00001,
      "effect_size": 1.45,
      "sample_size": 8,
      "significant": true,
      "interpretation": "Strong positive correlation"
    }
  ]
}
```

**Aggregated Wafer Summary:**
```json
{
  "wafer_id": "WAFER_12345",
  "total_dies": 1000,
  "failure_dies": 45,
  "successfully_analyzed": 42,
  "skipped": 3,
  "skip_rate": 0.067,
  "avg_good_neighbors": 7.4,
  "top_correlated_features_overall": [
    {"feature": "sme1.vt_width", "avg_correlation": 0.78}
  ],
  "analysis_timestamp": "2026-12-10T10:30:00Z"
}
```

---

## 4. Performance Characteristics

| Component | Input Size | Processing Time | Memory | Notes |
|-----------|-----------|-----------------|--------|-------|
| Spatial Index Build | 1000 dies | 50ms | 100KB | K-D tree construction |
| Neighbor Selection (per failure) | 1000 dies | 1-5ms | - | O(log N) lookup |
| Correlation Compute (per failure) | 8 neighbors, 150 features | 2-5ms | 50KB | Vectorized NumPy |
| Full Wafer (100 failures) | 1000 dies, 100 failures | 500-1000ms | 10MB | Total end-to-end |

---

## 5. Error Handling

```python
class FailureAnalysisException(Exception):
    pass


class InsufficientNeighborsError(FailureAnalysisException):
    """Raised when too few good neighbors found for a failure die."""
    pass


class InvalidFeatureError(FailureAnalysisException):
    """Raised when required SME features not found."""
    pass


class CorrelationComputationError(FailureAnalysisException):
    """Raised when correlation computation fails."""
    pass
```

---

**End of Technical Specification**

