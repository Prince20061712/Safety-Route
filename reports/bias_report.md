# Algorithmic Fairness & Reporting Bias Audit Report

## Executive Summary
This audit analyzes spatial reporting discrepancies in traffic collision records. Because accident reporting relies on automated sensor infrastructure, commercial telematics, and active law enforcement patrols, collision data can be systematically underrepresented in lower-income or historically underserved neighborhoods.

## Key Statistical Findings
- **Total Spatial Units Analyzed (H3 Hexagons)**: 249
- **Potentially Underreported Cells Identified**: 3 (1.2%)
- **75th Percentile Population Threshold**: 16778 residents/cell
- **10th Percentile Accident Rate Threshold**: 0.00 collisions/road-km

## Summary Paragraph for Project Report
> "Our algorithmic audit evaluates potential reporting bias within municipal traffic safety datasets by analyzing the divergence between residential population density and recorded accident frequency per linear kilometer of road. In our analysis across 249 spatial zones, 1.2% of cells exhibited high population density alongside anomalously low reported accident rates (falling in the bottom decile). This pattern suggests that absence of reported accidents does not necessarily guarantee physical road safety, but rather reflects disparities in commercial sensor coverage, telematics app penetration, and municipal reporting infrastructure. To mitigate this bias in routing recommendations, our model incorporates structural road topology features (such as junction complexity and speed limits) rather than relying solely on raw historical accident counts."

## Mitigation Strategy
1. **Infrastructure Features Over Raw Counts**: Using speed limits, signal counts, and road class prevents the model from assuming unmonitored roads are safe.
2. **Confidence Bounds**: Flagged zones receive adjusted minimum baseline risk scores.
