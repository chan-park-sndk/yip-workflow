# Failure Die Correlation Analysis - Quick Reference Guide

**Date:** 2026-12-10  
**Version:** 1.0  
**Documents:** See references below

---

## 📋 Executive Summary

현재 YIP-Workflow에 **Failure Die Spatial Correlation Analysis** 기능을 추가하기 위한 완전한 프로포절을 작성했습니다.

### 핵심 기능:
```
Failure Die (실패한 칩)
    ↓ (좌표 기반)
8개 주변 Good Die (정상 칩) 선택
    ↓
SME1/SME2/SME3 측정 데이터 비교
    ↓
상관 관계 분석 (Pearson, Spearman, Distance)
    ↓
Failure와 연관된 Feature 순위 매기기
    ↓
분석 보고서 & 시각화
```

---

## 📂 Generated Documents

### 1. **FEATURE_ANALYSIS_PROPOSAL.md** (16KB)
   - 완전한 기능 제안서
   - 목표, 아키텍처, 통합 방식
   - 구현 로드맵 및 성공 기준
   - 위험 요소 및 완화 방안
   
   **내용:**
   - Current Architecture Analysis
   - Proposed Module Design
   - Integration Strategy (Option A recommended)
   - Data Flow & Pseudocode
   - Implementation Roadmap (4 Phase)
   - Expected Outputs

### 2. **TECHNICAL_SPECIFICATION.md** (25KB)
   - 상세 기술 명세
   - 모든 모듈의 클래스/메서드 정의
   - 함수 시그니처 및 파라미터 설명
   - 성능 특성 및 에러 처리
   
   **포함 모듈:**
   1. `spatial_query.py` - K-D tree 기반 공간 인덱싱
   2. `neighbors.py` - 8개 이웃 선택 로직
   3. `correlation.py` - 통계 분석 (Pearson, Spearman, Distance)
   4. `analyzer.py` - 메인 오케스트레이터

---

## 🎯 Key Design Decisions

| 항목 | 선택 | 이유 |
|------|------|------|
| **Neighbor Selection** | 8-neighbor (Chebyshev distance=1) | 직관적, 계산 효율 |
| **Spatial Index** | K-D tree | 대규모 wafer에서 O(log N) 조회 |
| **Correlation Metric** | Pearson (기본), Spearman, Distance 옵션 | 통계 견고성 + 유연성 |
| **Integration Pattern** | 별도 모듈 (Option A) | 관심사 분리, 확장성 |
| **Configuration** | YAML 기반 | 기존 패턴과 일치 |

---

## 🏗️ Proposed Architecture

```
yip-workflow/
├─ data_prep/
│  ├─ [EXISTING] data_prep.py
│  ├─ [EXISTING] data_processor.py (merge_galaxy_datasets)
│  └─ [NEW] failure_analysis/
│     ├─ __init__.py
│     ├─ spatial_query.py      # K-D tree indexing
│     ├─ neighbors.py          # Neighbor selection
│     ├─ correlation.py        # Statistical analysis
│     └─ analyzer.py           # Main orchestrator
│
├─ [NEW] analysis/
│  ├─ failure_die_analysis.py  # High-level pipeline
│  ├─ report_generator.py      # HTML/PDF/MD reports
│  └─ visualization.py         # Charts & graphs
│
└─ v0_6_sqlwb/                 # UI integration point
   └─ [Future] failure_analysis_view.py
```

---

## 🔄 Data Flow

```
Step 1: Input
  Merged DataFrame (from DataProcessor)
    - fablot, wafer, diex, diey, passfail
    - sme1.*, sme2.*, sme3.* features

Step 2: Neighbor Selection
  WaferSpatialIndex + NeighborSelector
    → 8개 Good Die 선택 (Chebyshev distance=1)

Step 3: Feature Extraction
  NeighborSelector.extract_sme_features()
    → Failure die feature values
    → Each good die feature values

Step 4: Correlation Computation
  CorrelationAnalyzer.compute_batch()
    → Pearson/Spearman/Distance correlation
    → P-values & effect sizes

Step 5: Feature Ranking
  FeatureRanker.rank()
    → Top K features by correlation strength
    → Statistical significance filtering

Step 6: Aggregation & Reporting
  Summary statistics per wafer
    → Top correlated features overall
    → Failure pattern insights
    → HTML/JSON/Parquet export
```

---

## 📊 Algorithm Details

### 8-Neighbor Selection
```
Failure Die at (x, y)
            ↓
8 Candidates:
  (x-1,y+1) | (x,y+1) | (x+1,y+1)
  ───────────────────────────────
  (x-1,y)   |  (x,y)  | (x+1,y)
  ───────────────────────────────
  (x-1,y-1) | (x,y-1) | (x+1,y-1)

Filter: passfail == 0 (Good die only)
Return: 1-8 neighbors (config: min_good_neighbors ≥ 3)
```

### Correlation Metrics

**1. Pearson Correlation**
```
r = cov(X, Y) / (σ_X * σ_Y)
X = repeated failure value
Y = good die values array
Good for: Linear relationships
```

**2. Spearman Rank Correlation**
```
Rank-based Pearson
Good for: Monotonic (non-linear) relationships
```

**3. Distance-Based**
```
Z-score of failure vs good die mean
z = (failure_value - mean_good) / std_good
Good for: Outlier detection
```

---

## 🚀 Implementation Roadmap

### Phase 1: Foundation (Week 1) ✓ Ready
- [ ] Implement `spatial_query.py` (K-D tree wrapper)
- [ ] Implement `neighbors.py` (8-neighbor logic)
- [ ] Unit tests: 80%+ coverage

### Phase 2: Analysis (Week 2)
- [ ] Implement `correlation.py` (3 metrics)
- [ ] Implement statistical tests (p-values, effect sizes)
- [ ] Implement `analyzer.py` (main orchestrator)

### Phase 3: Integration (Week 3)
- [ ] Update `config.yaml`
- [ ] Integrate with `DataPrepPipeline`
- [ ] End-to-end pipeline tests

### Phase 4: UI & Reporting (Week 4)
- [ ] `report_generator.py` (HTML/JSON/MD)
- [ ] `visualization.py` (heatmaps, scatter plots)
- [ ] V0.6 SQLiteWB UI integration
- [ ] User documentation

---

## 📈 Expected Performance

| Scenario | Dies | Failures | Time | Memory |
|----------|------|----------|------|--------|
| Small wafer | 500 | 10 | 50ms | 2MB |
| Medium wafer | 1,000 | 50 | 500ms | 10MB |
| Large wafer | 2,000 | 100 | 1s | 20MB |
| Full production run | 100k | 5k | 2min | 1GB |

**Bottleneck:** Correlation computation (vectorized with NumPy for speed)

---

## ✅ Success Criteria

### Functional
- ✓ Identify 8 neighbors for 95%+ failure dies
- ✓ Compute correlations < 1 sec per failure die
- ✓ P-values + effect sizes in results

### Quality
- ✓ 80%+ test coverage
- ✓ Results reproducible
- ✓ <5% statistical outliers

### Integration
- ✓ No breaking changes
- ✓ Config-driven feature toggle
- ✓ Modular, extensible design

### User Experience
- ✓ Clear interpretable results
- ✓ Visualization dashboard
- ✓ One-command execution

---

## 🔧 Configuration Example

```yaml
# config.yaml
failure_analysis:
  enabled: true
  
  # Neighbor selection
  neighbor_distance: 1          # 8-neighbor (Chebyshev)
  min_good_neighbors: 3         # Require ≥3 good dies
  
  # Statistical analysis
  correlation_metric: 'pearson' # ['pearson', 'spearman', 'distance']
  correlation_threshold: 0.5    # Minimum correlation magnitude
  min_p_value: 0.05            # Statistical significance
  
  # Output
  top_k_features: 10           # Report top 10 features
  output_format: 'parquet'     # ['parquet', 'csv', 'json']
  output_dir: '/data/outputs'
  
  # Reporting
  generate_report: true
  include_visualizations: true
  report_format: 'html'        # ['html', 'pdf', 'markdown']
```

---

## 📌 Integration with Existing Code

### How it Fits In

**Current Pipeline (Unchanged):**
```
Redshift → DataLoader → GalaxyClient → DataProcessor.merge() → Features
```

**New Pipeline (Parallel):**
```
Merged Features (from DataProcessor)
         ↓
  FailureAnalyzer.analyze_batch()
         ↓
   Correlation Analysis
         ↓
  Ranked Features Report
```

**Key Point:** FailureAnalyzer consumes output of DataProcessor, adds analysis layer

### Backward Compatibility
- ✓ No changes to DataLoader, DataProcessor, GalaxyClient
- ✓ Config toggle: `failure_analysis.enabled: false` → skips feature
- ✓ Optional feature, doesn't affect existing training pipelines

---

## 💡 Use Cases

### Use Case 1: Wafer Failure Pattern Analysis
```
Input: 100 failure dies on WAFER_12345
Output: 
  - Top 3 correlated features across all 100 failures
  - Pattern: "High VT width + Low leakage → Failure"
  - Recommendation: Investigate SME1 VT calibration
```

### Use Case 2: Root Cause Investigation
```
Input: Single failure die at (100, 200)
Output:
  - Ranked features with correlation scores
  - Statistical significance (p < 0.001)
  - Effect size (Cohen's d = 1.2 = "large")
  - Interpretation: "Failure strongly tied to VT width outlier"
```

### Use Case 3: Engineering Insights
```
Input: Multiple wafers over time period
Output:
  - Trend analysis of top correlated features
  - Feature importance evolution
  - Actionable insights for yield improvement
```

---

## 🔗 Reference Documents

| Document | Purpose | Pages |
|----------|---------|-------|
| **FEATURE_ANALYSIS_PROPOSAL.md** | High-level design | 16KB |
| **TECHNICAL_SPECIFICATION.md** | Implementation details | 25KB |
| **DESIGN.md** (Existing) | Overall project architecture | Reference |
| **SKILL.md** (Existing) | Development workflow | Reference |

---

## ⚠️ Key Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| **Spatial index performance** | Use K-D tree; profile before full run |
| **Insufficient good neighbors** | Configurable `min_good_neighbors` threshold |
| **Feature interpretation** | Statistical tests + documentation |
| **Pipeline conflicts** | Modular design; separate code paths |
| **Large wafer timeout** | Batch processing; progress tracking |

---

## 🎓 Learning Resources

For implementation team:
1. **Spatial Indexing:** scikit-learn.neighbors.KDTree
2. **Statistics:** scipy.stats (pearsonr, spearmanr)
3. **Pandas:** Efficient merges, groupby operations
4. **Testing:** pytest with fixtures for synthetic data

---

## 📞 Next Steps

1. **Review & Feedback**
   - Share proposal with stakeholders
   - Collect technical feedback
   - Finalize requirements

2. **Technical Design Review**
   - Detailed algorithm review
   - Performance profiling plan
   - Integration test strategy

3. **Implementation Kickoff**
   - Assign Phase 1 (Foundation) tasks
   - Set up testing infrastructure
   - Start neighbor selection module

4. **Weekly Progress Reviews**
   - Integration tests
   - Performance validation
   - Adjust timeline as needed

---

## 📋 Checklist for Implementation Team

- [ ] Review FEATURE_ANALYSIS_PROPOSAL.md completely
- [ ] Review TECHNICAL_SPECIFICATION.md for each module
- [ ] Understand 8-neighbor selection algorithm
- [ ] Understand Pearson/Spearman/Distance metrics
- [ ] Review performance targets (1sec per 50 failures)
- [ ] Set up pytest fixtures for synthetic data
- [ ] Plan K-D tree integration with Pandas
- [ ] Coordinate with UI team for visualization

---

**Version:** 1.0 (Proposal)  
**Status:** Ready for Review  
**Author:** AI Assistant (Copilot SDK)  
**Date:** 2026-12-10

---

## 📚 Additional Resources

**Documentation Included:**
1. FEATURE_ANALYSIS_PROPOSAL.md - Full proposal
2. TECHNICAL_SPECIFICATION.md - Detailed specs
3. This file - Quick reference

**All documents stored in:**
`.project_governance/releases/20261210_001/`

**GitHub:** https://github.com/chan-park-sndk/yip-workflow

