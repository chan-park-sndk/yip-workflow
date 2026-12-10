# Failure Die Correlation Analysis Feature Proposal

**Date:** 2026-12-10  
**Version:** 1.0  
**Status:** Proposal (Pre-Implementation)  
**Target Integration:** yip-workflow v0.5+

---

## Executive Summary

이 문서는 현재 YIP-Workflow 프로젝트에 **Failure Die Spatial Correlation Analysis** 기능을 추가하기 위한 종합 제안서입니다.

### 목표
- Failure Die의 좌표(x, y)를 중심으로 주변 8개의 Good Die 선정
- Good Die와 Failure Die의 SME1/SME2/SME3 측정 데이터 비교
- Failure와 연관된 Feature 식별 (상관관계 분석)
- YIP-Workflow에 통합하여 자동화된 분석 파이프라인 구성

---

## Current Architecture Analysis

### 1. Existing Data Prep Pipeline

**현재 구조:**
```
data_prep/
├─ data_prep.py (Main orchestrator)
├─ data_loader.py (Redshift MT/GalaXY data 로드)
├─ data_processor.py (SME1/SME2/SBI1/SKG1 병합)
├─ data_validator.py (데이터 검증)
├─ galaxy_client.py (GalaXY API 호출)
└─ redshift_connector.py (Redshift 연결)
```

**Current Flow:**
```
Redshift (MT Pass/Fail)
    ↓
DataLoader.load_mt_data() [fablot, wafer, diex, diey, passfail]
    ↓
GalaxyClient.submit_job() [SME1/SME2/SBI1/SKG1]
    ↓
DataProcessor.merge_galaxy_datasets()
    ↓
merged_df (combined features with passfail label)
```

**Key Classes:**
- `DataPrepPipeline`: 전체 파이프라인 오케스트레이션
- `DataLoader`: Redshift에서 MT 실패/통과 데이터 로드
- `DataProcessor`: GalaXY 데이터 병합 (prefix: sme1.*, sme2.*, sbi1.*, skg1.*)
- `GalaxyClient`: GalaXY 테스트 영역 데이터 조회
- `DataValidator`: 데이터 검증

### 2. Data Structure

**Input (from Redshift/GalaXY):**
```
DataFrame columns:
- Location: fablot, wafer, diex, diey (Die coordinates)
- MT Results: passfail (0=pass, 1=fail)
- SME1/SME2 Features: sme1.<feature_1>, sme1.<feature_2>, ..., sme2.<feature_1>, ...
- SBI1/SKG1 Features: sbi1.<feature>, skg1.<feature> (optional)
```

**Reference Architecture (from Die_Risk_Predictor_BiCS8):**
- Multi-stage test flow: MT (manufacturing test) → GalaXY (design/spec tests)
- Location-based merging on (fablot, wafer, diex, diey)
- Prefix-based feature organization to prevent collisions

---

## Proposed Feature: Failure Die Correlation Analysis

### 3. Feature Design

#### 3.1 Core Functionality

**목표 문제 정의:**
```
Given: Failure Die with coordinates (x_f, y_f) on a specific wafer
Find: Which SME1/SME2/SME3 features are correlated with failure?

Analysis Method:
1. Identify 8 neighboring Good Dies around failure die
2. Extract SME1/SME2/SME3 measurement data from failure + 8 good dies
3. Compute statistical correlation metrics
4. Rank features by correlation strength
```

#### 3.2 Module Architecture

**New Module Structure:**
```
data_prep/
├─ [EXISTING] data_prep.py
├─ [EXISTING] data_processor.py
├─ [NEW] failure_analysis.py
│   ├─ FailureAnalyzer (Main class)
│   ├─ NeighborSelector (8-neighbor selection logic)
│   ├─ CorrelationAnalyzer (Statistical analysis)
│   └─ FeatureRanker (Feature importance scoring)
├─ [NEW] spatial_query.py
│   ├─ WaferSpatialIndex (K-D tree for fast lookup)
│   └─ NeighborQueryEngine (Spatial queries)
└─ [NEW] correlation_metrics.py
    ├─ pearson_correlation()
    ├─ spearman_correlation()
    ├─ feature_importance_score()
    └─ statistical_significance_test()
```

#### 3.3 Algorithm Design

**Step 1: Neighbor Selection**
```python
def select_8_neighbors(wafer_df, failure_die_x, failure_die_y):
    """
    Failure Die 주변 8개 Good Die 선정
    
    좌표 패턴 (8-neighbor connectivity):
    (x-1,y+1) | (x,y+1) | (x+1,y+1)
    ───────────────────────────────
    (x-1,y)   | (x,y)   | (x+1,y)
    ───────────────────────────────
    (x-1,y-1) | (x,y-1) | (x+1,y-1)
    
    Center = Failure Die (x, y)
    8 neighbors = all surrounding positions with passfail=0 (Good)
    
    Args:
        wafer_df: DataFrame with columns [diex, diey, passfail, sme1.*, sme2.*, ...]
        failure_die_x: X coordinate of failure die
        failure_die_y: Y coordinate of failure die
    
    Returns:
        good_dies_df: DataFrame of 8 neighboring good dies (or fewer if unavailable)
        neighbor_coords: List of (x, y) coordinates
    """
    neighbors = []
    for dx in [-1, 0, 1]:
        for dy in [-1, 0, 1]:
            if dx == 0 and dy == 0:
                continue  # Skip center (failure die itself)
            nx, ny = failure_die_x + dx, failure_die_y + dy
            neighbor = wafer_df[
                (wafer_df['diex'] == nx) & 
                (wafer_df['diey'] == ny) &
                (wafer_df['passfail'] == 0)  # Good die only
            ]
            if not neighbor.empty:
                neighbors.append(neighbor)
    
    return pd.concat(neighbors) if neighbors else pd.DataFrame()
```

**Step 2: Data Extraction**
```python
def extract_sme_features(failure_die_row, good_dies_df):
    """
    Failure Die와 Good Dies의 SME1/SME2/SME3 데이터 추출
    
    Args:
        failure_die_row: Series with failure die data
        good_dies_df: DataFrame of good dies
    
    Returns:
        feature_comparison: {
            'failure': {
                'sme1.feature_1': value,
                'sme1.feature_2': value,
                ...
            },
            'good_dies': [
                {'sme1.feature_1': value, ...},
                ...
            ]
        }
    """
```

**Step 3: Correlation Analysis**
```python
def compute_feature_correlation(failure_values, good_die_values, metric='pearson'):
    """
    Failure Die의 특정 feature 값과 
    Good Dies의 같은 feature 값 간 상관관계 계산
    
    Args:
        failure_values: float (single failure die measurement)
        good_die_values: array of floats (8 good dies measurements)
        metric: 'pearson' | 'spearman' | 'distance'
    
    Returns:
        correlation_score: float [-1, 1]
        p_value: float (statistical significance)
        effect_size: float (practical significance)
    """
    
    # Pearson Correlation
    # Spearman Rank Correlation
    # Euclidean Distance-based deviation
    # Z-score standardized difference
```

**Step 4: Feature Ranking**
```python
def rank_features_by_correlation(all_feature_correlations):
    """
    모든 feature의 상관 점수를 계산하고 순위 매기기
    
    Returns:
        ranked_features = [
            {
                'feature': 'sme1.vt_width',
                'correlation': 0.85,
                'p_value': 0.001,
                'rank': 1,
                'significance': 'High'
            },
            ...
        ]
    """
```

---

## 4. Integration Strategy

### 4.1 Integration Points

**Option A: New Analysis Module (Recommended)**
```
yip-workflow/
├─ data_prep/
│  ├─ [EXISTING] data_prep.py
│  └─ [NEW] failure_analysis/ (New subpackage)
│     ├─ __init__.py
│     ├─ analyzer.py
│     ├─ neighbors.py
│     ├─ correlation.py
│     └─ metrics.py
├─ [NEW] analysis/
│  ├─ failure_die_analysis.py (High-level orchestrator)
│  ├─ report_generator.py
│  └─ visualization.py
└─ v0_6_sqlwb/
   └─ [UI Integration point]
```

**Option B: Extend DataProcessor**
```
Pros:
- Smaller footprint
- Reuses existing merge logic
Cons:
- DataProcessor becomes large
- Mixes concerns
```

**Decision: Option A** (Recommended)
- Clear separation of concerns
- Reusable components
- Easier testing
- Better for future extensions

### 4.2 New Architecture Diagram

```
Redshift
   ├─→ DataLoader (Existing)
   │       ↓
   │   MT Pass/Fail Data
   │       ↓
   └─────────┐
              ↓
         GalaxyClient (Existing)
              ↓
         SME1/SME2/SME3 Data
              ↓
     DataProcessor.merge() (Existing)
              ↓
         Merged Dataset
              ↓
    ┌────────┴────────┐
    ↓                 ↓
[Existing]      [NEW] FailureAnalyzer
Training ML     (failure_analysis/)
Model               ↓
                Neighbor Selection
                    ↓
              Correlation Analysis
                    ↓
              Feature Ranking
                    ↓
            Failure Analysis Report
                    ↓
              Visualization (UI)
```

### 4.3 Configuration Integration

**Add to config.yaml:**
```yaml
failure_analysis:
  enabled: true
  neighbor_distance: 1  # 8-neighbor (Chebyshev distance = 1)
  correlation_metric: 'pearson'  # ['pearson', 'spearman', 'distance']
  min_good_neighbors: 3  # Minimum neighbors required for analysis
  correlation_threshold: 0.5  # Significant correlation cutoff
  output_format: 'parquet'  # ['parquet', 'csv', 'json']
  report_generation:
    enabled: true
    include_visualizations: true
    top_k_features: 10  # Report top 10 correlated features
```

---

## 5. Data Flow & Pseudocode

### 5.1 Main Orchestrator

```python
class FailureAnalysisPipeline:
    def __init__(self, config):
        self.config = config
        self.spatial_index = WaferSpatialIndex()
        self.correlation_analyzer = CorrelationAnalyzer()
        
    def analyze(self, merged_df):
        """
        End-to-end failure die correlation analysis
        """
        # Step 1: Separate failure and good dies
        failure_dies = merged_df[merged_df['passfail'] == 1]
        
        # Step 2: Build spatial index for fast lookup
        self.spatial_index.build_from_dataframe(merged_df)
        
        # Step 3: Analyze each failure die
        results = []
        for idx, failure_row in failure_dies.iterrows():
            analysis_result = self._analyze_single_failure(
                failure_row, 
                merged_df
            )
            results.append(analysis_result)
        
        # Step 4: Aggregate results
        aggregated = self._aggregate_results(results)
        
        # Step 5: Generate report
        report = FailureAnalysisReport(aggregated)
        
        return report
    
    def _analyze_single_failure(self, failure_row, wafer_df):
        """
        Single failure die analysis
        """
        # Get failure coordinates
        x, y = failure_row['diex'], failure_row['diey']
        
        # Select 8 neighbors
        neighbors = self.spatial_index.get_8_neighbors(x, y)
        good_neighbors = neighbors[neighbors['passfail'] == 0]
        
        if len(good_neighbors) < self.config.min_good_neighbors:
            return None  # Skip if too few good neighbors
        
        # Extract features
        features_to_analyze = self._get_sme_features(failure_row)
        
        # Compute correlations
        correlations = {}
        for feature in features_to_analyze:
            corr = self.correlation_analyzer.compute(
                failure_value=failure_row[feature],
                good_die_values=good_neighbors[feature].values,
                metric=self.config.correlation_metric
            )
            correlations[feature] = corr
        
        # Rank features
        ranked = sorted(
            correlations.items(),
            key=lambda x: abs(x[1]['correlation']),
            reverse=True
        )
        
        return {
            'failure_die': (x, y),
            'num_good_neighbors': len(good_neighbors),
            'ranked_features': ranked,
            'top_correlated': ranked[0] if ranked else None
        }
```

---

## 6. Implementation Roadmap

### Phase 1: Foundation (Week 1)
- [ ] `spatial_query.py`: WaferSpatialIndex implementation
- [ ] `neighbors.py`: NeighborSelector with 8-neighbor logic
- [ ] Unit tests for neighbor selection
- **Output:** Neighbor selection module validated

### Phase 2: Analysis (Week 2)
- [ ] `correlation.py`: Correlation metric implementations
- [ ] `metrics.py`: Statistical significance tests
- [ ] `analyzer.py`: Main FailureAnalyzer class
- **Output:** Correlation analysis engine ready

### Phase 3: Integration (Week 3)
- [ ] Update `config.yaml` with failure_analysis settings
- [ ] Create orchestrator in `analysis/failure_die_analysis.py`
- [ ] Integrate with DataPrepPipeline
- **Output:** End-to-end pipeline working

### Phase 4: Reporting & UI (Week 4)
- [ ] `report_generator.py`: Report generation
- [ ] `visualization.py`: Charts & graphs
- [ ] V0.6 SQLiteWB UI integration
- [ ] User documentation
- **Output:** Complete user-facing feature

---

## 7. Expected Outputs

### 7.1 Analysis Results

**Per Failure Die:**
```json
{
  "failure_die_coordinates": {"x": 100, "y": 200},
  "wafer_id": "WAFER_12345",
  "good_neighbors_found": 8,
  "analysis_timestamp": "2026-12-10T10:30:00Z",
  "ranked_features": [
    {
      "feature_name": "sme1.vt_width",
      "correlation_score": 0.87,
      "p_value": 0.0001,
      "effect_size": "Large",
      "interpretation": "Failure likely correlated with high VT width"
    },
    {
      "feature_name": "sme2.leakage_current",
      "correlation_score": -0.72,
      "p_value": 0.001,
      "effect_size": "Large"
    }
  ]
}
```

**Wafer-Level Aggregation:**
```json
{
  "wafer_id": "WAFER_12345",
  "total_dies": 1000,
  "failure_dies": 45,
  "analyzed_failures": 42,
  "skipped_failures": 3,
  "top_correlated_features": [
    {"feature": "sme1.vt_width", "avg_correlation": 0.78},
    {"feature": "sme2.leakage_current", "avg_correlation": -0.65}
  ],
  "insights": "Pattern: High VT width in SME1 strongly correlated with failure region"
}
```

### 7.2 Deliverables

1. **Code Modules:**
   - `failure_analysis/` subpackage (3-4 modules)
   - `analysis/failure_die_analysis.py` orchestrator
   - Configuration updates

2. **Data Artifacts:**
   - Parquet files with analysis results
   - Feature correlation matrices
   - Visualization images

3. **Documentation:**
   - API documentation
   - User guide for failure analysis feature
   - Interpretation guide for results

4. **Tests:**
   - Unit tests (target: 80%+ coverage)
   - Integration tests
   - Sample data test cases

---

## 8. Risk & Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|-----------|
| Spatial index performance on large wafers | Medium | Medium | Use K-D tree; profile before full run |
| Insufficient good neighbors | Medium | Low | Configurable min_good_neighbors threshold |
| Feature interpretation ambiguity | High | Medium | Add statistical significance tests + documentation |
| Integration conflicts with existing pipeline | Low | High | Modular design; separate new code paths |

---

## 9. Success Criteria

✓ **Functional:**
- Successfully identifies 8 neighbors for 95%+ of failure dies
- Computes feature correlations in <1 sec per failure die
- Generates ranked feature list with p-values

✓ **Quality:**
- 80%+ test coverage
- <5% statistical outliers requiring investigation
- Results reproducible across runs

✓ **Integration:**
- Seamlessly fits into existing DataPrepPipeline
- No breaking changes to current modules
- Configuration-driven feature toggle

✓ **User Experience:**
- Clear, interpretable results
- Visualization dashboard (V0.6+ SQLiteWB)
- One-command execution via config

---

## 10. References & Architecture Links

**Reference Implementation:**
- Architecture: `Die_Risk_Predictor_BiCS8` (location-based merging pattern)
- Data Processor: Existing `data_processor.py` (prefix-based feature naming)
- Spatial Concepts: Standard 8-neighbor (Chebyshev distance = 1)

**Statistical References:**
- Pearson Correlation: scipy.stats.pearsonr
- Spearman Correlation: scipy.stats.spearmanr
- Effect Size: Cohen's d, eta (effect size estimates)

**Documentation:**
- Current DESIGN.md: Dual-layer architecture
- Current SKILL.md: Implementation protocol
- YIP-Workflow GitHub: https://github.com/chan-park-sndk/yip-workflow

---

## 11. Next Steps

1. **Immediate:** Share this proposal with stakeholders for feedback
2. **Week 1:** Finalize technical specifications (neighbor selection algorithm, correlation metrics)
3. **Week 1:** Start Phase 1 implementation (spatial index + neighbor selection)
4. **Week 2:** Parallel Phase 2 (correlation analysis)
5. **Weekly Reviews:** Integration tests and pipeline validation

---

**Author:** AI Assistant (Copilot SDK)  
**Date:** 2026-12-10  
**Version:** 1.0 (Proposal)  
**Status:** Ready for Review & Feedback

