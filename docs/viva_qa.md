# Viva Voce Examination: 25 Key Questions & Concise Answers

### Q1: What is the core objective of the Smart Route Risk Advisor project?
**A:** To augment standard travel-time-based navigation (like Google Maps) with historical accident risk estimation, allowing drivers to evaluate the explicit tradeoff between speed (ETA) and physical driving safety.

---

### Q2: Why did you choose Uber H3 hexagonal spatial indexing instead of standard square grids or latitude/longitude bins?
**A:** Hexagons have identical distances to all six immediate neighbors and lack the corner diagonal distortions of square grids. This spatial isotropy is critical for seamless geospatial aggregation and uniform spatial joins.

---

### Q3: What H3 resolution is used, and what geographic area does each hexagon cover?
**A:** We use H3 Resolution 8, which has an average hexagon edge length of ~461 meters and an area of approximately 0.737 km² (~182 acres), providing optimal micro-scale granularity without excessive data sparsity.

---

### Q4: Why did you use a Poisson regression objective instead of Mean Squared Error (MSE) for the XGBoost model?
**A:** Accident counts represent non-negative, zero-inflated, integer discrete events. MSE assumes symmetric Gaussian errors and can predict invalid negative counts. The Poisson loss ($L = \hat{y} - y \log \hat{y}$) properly models count event rates.

---

### Q5: What is Spatial Data Leakage, and how did you prevent it during model cross-validation?
**A:** Standard random K-Fold CV randomly splits adjacent, spatially autocorrelated cells into train and test sets, inflating validation accuracy. We solved this using **Spatial Block Cross-Validation (GroupKFold)** grouped on parent H3 resolution-5 hexagons (~50 km² blocks), ensuring completely independent geographic test folds.

---

### Q6: Why is a simple arithmetic average of risk along a route polyline inadequate?
**A:** A 20 km route with 18 km of safe freeway and 2 km of a lethal multi-lane intersection would average out to a deceptively low arithmetic score. Drivers are vulnerable to localized bottlenecks; hence, we combine mean risk, 95th percentile peak hazard, and high-risk segment fractions.

---

### Q7: What is the exact mathematical formula used for route risk aggregation?
**A:**
$$\text{Composite Risk} = w_1 \cdot \text{Mean Risk} + w_2 \cdot \text{Peak Risk}_{95th} + w_3 \cdot \text{Fraction High Risk}$$
Where default weights are $w_1 = 0.5$, $w_2 = 0.3$, and $w_3 = 0.2$ (with high-risk threshold $\tau = 0.70$).

---

### Q8: How are route points sampled before mapping them to H3 cells?
**A:** Raw Google Maps polylines contain irregularly spaced vertices. We apply Great-Circle Haversine linear interpolation to resample the polyline into equidistant points every 100 meters, ensuring uniform spatial weight across the entire trajectory.

---

### Q9: How are alternative routes ranked in terms of the ETA-vs-Risk tradeoff?
**A:** Using a blended score:
$$\text{Blended Score} = \text{Risk Score} \times (1 + \text{Excess Travel Time (min)} \times \alpha)$$
Where $\alpha = 0.02$ represents a 2% penalty per additional minute over the fastest route.

---

### Q10: What is the role of OpenStreetMap (OSM) data via OSMnx in this project?
**A:** OSM provides physical infrastructure attributes per cell—total road length, number of junctions, traffic signal counts, posted speed limits, and functional highway ratios (motorway, arterial, residential)—preventing the model from relying solely on historical accident history.....

---

### Q11: How do you explain individual cell predictions to non-technical users?
**A:** We use **Tree SHAP (SHapley Additive exPlanations)** to compute exact local feature attributions, identifying the top infrastructure factors (e.g. junction density or speed limits) elevating risk in that specific zone.

---

### Q12: What baseline model was implemented to benchmark the machine learning model?
**A:** A 2D Gaussian **Kernel Density Estimation (KDE)** spatial baseline fitted on historical collision coordinates using Euclidean/Haversine distance metrics.

---

### Q13: What evaluation metrics did you use to compare model performance?
**A:** Mean Absolute Error (MAE), Root Mean Squared Error (RMSE), Mean Poisson Deviance, Precision-Recall AUC (PR-AUC for top 10% hotspots), and Top 10% Hotspot Recall.

---

### Q14: What is reporting bias in traffic accident datasets, and how is it audited?
**A:** Reporting bias occurs because collisions in low-income or rural areas are underreported due to fewer sensors and law enforcement filing disparities. We audit this by identifying cells with high population density (top quartile) but bottom-decile reported accidents per road kilometer....

---

### Q15: How do you prevent the model from treating unmonitored roads as safe?
**A:** By incorporating structural road topology features (speed limits, junction counts, road class) into the feature matrix, ensuring roads with hazardous physical characteristics receive appropriately calibrated baseline risk scores even if past incident records are sparse.

---

### Q16: How are cyclical temporal variables encoded?
**A:** Using trigonometric sine and cosine transformations:
$$\text{hour\_sin} = \sin\left(\frac{2\pi \cdot \text{hour}}{24}\right), \quad \text{hour\_cos} = \cos\left(\frac{2\pi \cdot \text{hour}}{24}\right)$$
This preserves the continuity between 23:59 and 00:00.

---

### Q17: Why is a precomputed risk lookup table used instead of running ML inference during live route requests?
**A:** Live routing requires sub-second API latency. Precomputing risk scores for all spatial cells into an in-memory Parquet lookup table allows $O(1)$ point-to-risk lookups, reducing route evaluation time from seconds to <50 milliseconds.

---

### Q18: What is the lifespan startup mechanism in FastAPI, and why is it used?
**A:** The `asynccontextmanager lifespan` loads the `risk_lookup_table.parquet`, trained XGBoost model, and configuration once into memory (`app.state`) when the server boots, avoiding redundant disk I/O on every HTTP request.

---

### Q19: How does the system handle an unconfigured Google Maps API key?
**A:** The frontend detects missing keys, displays a dismissible configuration warning banner, and seamlessly activates a realistic offline simulation fallback mode to demonstrate full UI/UX functionality.

---

### Q20: How are risk scores normalized for intuitive user presentation?
**A:** Raw Poisson model output (expected collision counts) is transformed into a continuous percentile rank $[0.0, 1.0]$ across all cells in the study area, where 0.0 is the safest zone and 1.0 is the highest hazard percentile.

---

### Q21: What is Demographic Parity Difference in your fairness analysis?
**A:** The absolute difference in positive high-risk prediction rates between two demographic groups:
$$|P(\hat{Y} = 1 \mid \text{Group} = A) - P(\hat{Y} = 1 \mid \text{Group} = B)|$$

---

### Q22: What is Equal Opportunity Difference in your fairness analysis?
**A:** The absolute difference in True Positive Rates (Recall) across demographic groups:
$$|\text{TPR}_A - \text{TPR}_B|$$

---

### Q23: How does the frontend visualize the safety-vs-ETA tradeoff?
**A:** Through an interactive SVG scatter plot where the X-axis represents ETA in minutes, the Y-axis represents composite safety risk, point colors indicate risk tiers (green/amber/red), and the top recommended tradeoff is highlighted with a glowing badge.

---

### Q24: What happens if a route traverses a spatial cell with zero recorded accidents in history?
**A:** The model uses the cell's physical road attributes (speed limit, junction count, road class) to infer expected risk. If completely unmapped, a conservative baseline risk score (0.15) is assigned.

---

### Q25: How would this system be scaled to handle nationwide routing in production?
**A:** By scaling H3 cell storage in Redis distributed memory caches, partitioning lookup tables by geographic bounding regions, and running asynchronous model inference pipelines on distributed GPU clusters.
