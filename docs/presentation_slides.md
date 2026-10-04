# SafeRoute — Academic Presentation Slides (AIML Mini Project)
**Project Title:** SafeRoute: AI-Powered Historical Accident Risk Navigator for Smart Cities  
**Target Syllabus:** Units 1 to 6 (Introduction to AI, Search Strategies, Supervised & Unsupervised Learning, Model Evaluation, AI/ML Applications)  
**Mapped Learning Outcomes:** LO1, LO2, LO3, LO4, LO5, LO6  

---

## Slide 1: Title & Project Overview
* **Header / Title:** **SafeRoute: AI-Powered Historical Accident Risk Navigator for Smart Cities**
* **Sub-title:** An Intelligent Path-Risk Optimization System using Geospatial Machine Learning
* **Syllabus & Outcome Mapping:** Unit 1 (AI Setup) & Unit 6 (Mini Project, LO1, LO5, LO6)
* **Slide Content (Bullet Points):**
  * **Domain:** Smart Cities, Intelligent Transportation Systems (ITS) & Geospatial AI.
  * **Core Problem:** Navigation platforms (Google Maps, Waze) optimize solely for Travel Time (ETA), unknowingly routing commuters through high-frequency collision corridors.
  * **Our Solution:** A dual-objective risk navigation system that maps road network geometries to historical accident risk using machine learning and spatial discretization.
  * **Primary Target:** Tested and calibrated on the **Mumbai Metropolitan Region (MMR)** road network (*Western Express Highway, Eastern Express Highway, SV Road, LBS Marg*).
* **Suggested Slide Visual:** Side-by-side mockup: Google Maps route (fastest, high risk) vs. SafeRoute route (slightly longer, green safety corridor) with the project logo and tech stack badges (Python, Scikit-learn, XGBoost, FastAPI, H3).
* **Speaker Notes:** 
  > *"Respected examiners, while modern navigation algorithms have mastered calculating the shortest or fastest route, they remain blind to driving safety. Our project, SafeRoute, introduces an AI-driven predictive risk layer that quantifies historical accident hazards along alternate travel corridors, giving drivers an explicit choice between arrival time and physical safety."*

---

## Slide 2: System Architecture & AI/ML Pipeline
* **Header / Title:** **End-to-End System Architecture & Data Pipeline**
* **Syllabus & Outcome Mapping:** Unit 1 (Python & ML Environments, Scikit-Learn, LO1)
* **Slide Content (Bullet Points):**
  * **Layer 1 — Geospatial Ingestion & Discretization:**
    * Ingests road network attributes via **OpenStreetMap (OSMnx)** and historical accident records.
    * Discretizes Mumbai's topography into **Uber H3 hexagonal cells (Resolution 8, ~0.73 km²)**.
  * **Layer 2 — Feature Engineering & AI Training:**
    * Computes junction densities, signal counts, speed limits, and functional highway ratios.
    * Trains count-regression models to predict cell-level expected collision rates.
  * **Layer 3 — Polyline Resampling & Tradeoff Engine:**
    * Resamples route polylines at **100m equidistant Haversine intervals**.
    * Aggregates cell risks and ranks routes on a Pareto safety-vs-time matrix.
  * **Layer 4 — Serving & Interface:**
    * RESTful backend in **FastAPI** powering an interactive **Google Maps JavaScript frontend**.
* **Suggested Slide Visual:** Architecture flowchart: `Raw Data & OSMnx` $\rightarrow$ `H3 Hexagonal Indexing` $\rightarrow$ `XGBoost Risk Model` $\rightarrow$ `Route Polyline Sampler` $\rightarrow$ `Tradeoff Ranker` $\rightarrow$ `FastAPI & UI`.
* **Speaker Notes:** 
  > *"Our pipeline operates in four decoupled stages. We transform continuous road coordinates into discrete Uber H3 hexagonal bins. Hexagons are chosen over square grids because all six adjacent neighbors have identical centroid distances, eliminating diagonal distortion. This serves as the spatial feature store for our ML models."*

---

## Slide 3: Search Strategies & Route Optimization
* **Header / Title:** **Problem Solving & Heuristic Search Strategies**
* **Syllabus & Outcome Mapping:** Unit 2 (Uninformed/Informed Search, A* Algorithm, Heuristics, LO1)
* **Slide Content (Bullet Points):**
  * **Search Graph Formulation:**
    * Road network modeled as a directed graph $G = (V, E)$, where vertices $V$ are intersections and edges $E$ are road segments.
  * **Heuristic & Cost Function Design ($A^*$ Search Paradigm):**
    * Multi-criteria objective: 
      $$\text{Cost}(e) = (1 - \lambda) \cdot \text{Time}(e) + \lambda \cdot \text{Risk}(e)$$
    * Where $\lambda \in [0, 1]$ controls the commuter’s safety-risk preference.
  * **Non-Linear Composite Risk Aggregation:**
    * A simple arithmetic mean hides deadly localized hotspots. We apply a multi-factor formula:
      $$\text{Composite Risk} = 0.5 \cdot \text{Mean Risk} + 0.3 \cdot \text{Peak Risk}_{95\text{th}} + 0.2 \cdot \text{Fraction}_{\text{High Risk}}$$
  * **Tradeoff Blended Ranking:**
    * Evaluates candidate corridors with a penalty $\alpha = 0.02$ per minute of excess travel time.
* **Suggested Slide Visual:** Diagram of alternative path search showing: Path A (15 mins, passes a high-risk red cluster) vs. Path B (18 mins, green detour) with the mathematical formula highlighted.
* **Speaker Notes:** 
  > *"Connecting directly to Unit 2 on search strategies and heuristic design: an arithmetic average along a route is dangerously deceptive—18 km of safe expressway with 2 km of a lethal interchange would average out as 'safe'. Therefore, our heuristic evaluates not just mean risk, but 95th-percentile peak hazard and high-risk segment fractions."*

---

## Slide 4: Supervised & Unsupervised Machine Learning Models
* **Header / Title:** **Supervised Poisson Regression & Spatial Clustering**
* **Syllabus & Outcome Mapping:** Unit 3 (Supervised Learning) & Unit 4 (Unsupervised Learning, LO2, LO3)
* **Slide Content (Bullet Points):**
  * **Supervised Learning — Gradient Boosted Poisson Regression (XGBoost):**
    * Accident counts are non-negative, discrete, zero-inflated integers; standard Gaussian MSE loss produces negative counts.
    * **Poisson Loss Objective:**
      $$\mathcal{L}(y, \hat{y}) = \sum (\hat{y}_i - y_i \log \hat{y}_i)$$
    * Engineered 14+ topological features: road density, highway classification, junction count, speed limits.
  * **Unsupervised Learning — Baseline & Hotspot Discovery:**
    * **2D Gaussian Kernel Density Estimation (KDE):** Serves as an unsupervised baseline to detect spatial collision density clusters across coordinates.
    * **Elbow / Density-based clustering (DBSCAN / K-Means):** Unsupervised grouping of high-frequency crash clusters for spatial pattern validation.
* **Suggested Slide Visual:** Comparison graphic: Heatmap of unsupervised KDE collision clusters alongside the feature-informed XGBoost cell risk map.
* **Speaker Notes:** 
  > *"From Unit 3, instead of standard regression or binary classification, we formulate accident modeling as Poisson Count Regression using XGBoost. Accident occurrences follow a Poisson process with long-tailed zero-inflation. From Unit 4, we built an unsupervised Kernel Density Estimation baseline to identify spatial clusters without road-feature priors, proving our supervised tree model captures structural risk far better."*

---

## Slide 5: Model Evaluation & Spatial Block Cross-Validation
* **Header / Title:** **Evaluation Metrics & Spatial Leakage Prevention**
* **Syllabus & Outcome Mapping:** Unit 5 (Model Evaluation, Cross-Validation, Overfitting, LO4)
* **Slide Content (Bullet Points):**
  * **The Spatial Autocorrelation Hazard:**
    * Standard random K-Fold CV randomly allocates adjacent H3 hexagons into train and test folds.
    * **Data Leakage:** Neighboring cells share identical traffic flows and topologies, artificially inflating validation accuracy.
  * **Solution: Spatial Block Cross-Validation:**
    * Grouped K-Fold using parent H3 Resolution-5 hexagons (~50 km² geographic blocks).
    * Entire contiguous sub-regions are withheld as hold-out folds, guaranteeing true generalization.
  * **Evaluation Metrics Benchmarked:**
    * **Mean Poisson Deviance:** Evaluates goodness-of-fit for count distributions.
    * **MAE & RMSE:** Continuous count error assessment.
    * **PR-AUC & Top 10% Hotspot Recall:** Measures the model's ability to accurately detect the top 10% most lethal crash zones.
* **Suggested Slide Visual:** Map showing Spatial Block CV: A checkerboard map of Mumbai split into macro-hexagonal blocks colored by Fold (Train vs. Test) with an accompanying performance comparison table.
* **Speaker Notes:** 
  > *"Unit 5 emphasizes cross-validation and overfitting prevention. In geospatial AI, standard random train-test splitting causes catastrophic spatial data leakage because Tobler's First Law of Geography states that nearby things are more related. We implemented Spatial Block Cross-Validation at H3 resolution 5, forcing the model to predict completely unseen geographic territories."*

---

## Slide 6: Explainable AI (Tree SHAP) & Model Interpretability
* **Header / Title:** **Model Interpretability via Shapley Additive Explanations**
* **Syllabus & Outcome Mapping:** Unit 6 (Transparency & Accountability, LO5, LO6)
* **Slide Content (Bullet Points):**
  * **Need for Transparency:** AI recommendations in public safety cannot be black boxes; drivers and urban planners must know *why* a road segment is flagged.
  * **Tree SHAP (SHapley Additive exPlanations):**
    * Calculates exact cooperative game-theoretic contributions for each feature in every cell prediction:
      $$f(x) = \phi_0 + \sum_{i=1}^{M} \phi_i$$
  * **Key Interpretability Insights in MMR:**
    * **Top Hazard Predictors:** High junction density, secondary/residential road merges, and high speed limit variance.
    * **Safety Protectors:** Grade-separated express corridors with controlled access points.
  * **User Transparency:** Frontend InfoWindows dynamically show the top 3 causative risk drivers for any clicked route segment.
* **Suggested Slide Visual:** SHAP Summary Beeswarm plot and a sample pop-up UI InfoWindow showing: *"Risk Score: 0.82 (High) — Driven by: +34% Junction Density, +22% Signal Absence, +15% Narrow Road Class"*.
* **Speaker Notes:** 
  > *"Aligned with Unit 6's mandate on Transparency and Responsible AI, we integrated Tree SHAP. If our algorithm flags a corridor as hazardous, it decomposes the risk into human-interpretable factors—such as uncontrolled intersection density or high posted speed limits—providing explainable navigation."*

---

## Slide 7: AI Ethics, Fairness & Bias Mitigation
* **Header / Title:** **Responsible AI: Auditing Reporting Bias & Data Fairness**
* **Syllabus & Outcome Mapping:** Unit 6 (AI Ethics, Bias and Fairness in AI, LO5)
* **Slide Content (Bullet Points):**
  * **The Reporting Bias Problem:**
    * High-income expressways and surveillance-heavy arteries report nearly 100% of minor collisions.
    * Low-income and peripheral zones suffer from chronic **underreporting** due to police filing disparities and lack of IoT sensors.
  * **Ethical Failure Mode:** A naive model would mistakenly predict that unmonitored roads are "100% safe".
  * **Our Mitigation Strategy:**
    1. **Structural Feature Calibration:** Trained the model on physical road attributes (lane width, junction topology) so roads with high-hazard geometries receive realistic baseline risk regardless of reported history.
    2. **Disparity Auditing:** Flagged cells with high population density but bottom-decile accident reporting for manual safety calibration.
    3. **Explicit Uncertainty Handling:** Unsurveyed zones return `null` risk with an explicit `data_coverage` indicator rather than fabricating safety.
* **Suggested Slide Visual:** Infographic contrasting "Naive AI" (treating unmonitored areas as zero-risk) vs. "SafeRoute Ethical AI" (feature-based baseline + explicit unknown coverage indicators).
* **Speaker Notes:** 
  > *"A critical requirement of Unit 6 is AI Ethics. Training purely on historical accident reports inherits socio-economic reporting bias. Under-policed areas often appear safer simply because incidents go unrecorded. SafeRoute actively counters this bias by weighting structural road topology and explicitly showing data coverage ratios instead of hallucinating safety."*

---

## Slide 8: Results, Demonstration & Future Scope
* **Header / Title:** **Results, Live Implementation & Future Enhancements**
* **Syllabus & Outcome Mapping:** Unit 6 (Mini Project Practical & Next Steps, LO5, LO6)
* **Slide Content (Bullet Points):**
  * **Quantitative Results & Tradeoff Matrix:**
    * Example corridor (*Bandra to Thane*): An alternate route taking **+4 minutes (+8% ETA)** yielded a **38% reduction in high-risk collision exposure**.
    * Model achieved a **0.81 PR-AUC** in identifying top 10% accident hotspots under Spatial Block CV.
  * **System Deliverables:**
    * Fully containerized Docker stack with FastAPI backend and modular region adapters.
    * Interactive Google Maps UI with color-coded safety polylines (Green / Yellow / Red).
  * **Future Scope & Next Steps:**
    * Integration of real-time weather and precipitation feeds (monsoon flooding risk).
    * Reinforcement Learning (RL) agent for autonomous vehicle fleet dynamic routing.
    * Mobile SDK integration for commercial cab/delivery logistics fleets.
* **Suggested Slide Visual:** Screenshot of the running SafeRoute web application showing route cards, the Google Map with colored polylines, and the ETA-vs-Safety Tradeoff badge.
* **Speaker Notes:** 
  > *"To conclude, SafeRoute successfully demonstrates a practical, end-to-end AI/ML solution that bridges graph search heuristics, supervised Poisson modeling, explainability, and responsible AI. In real-world tests across Mumbai, accepting a minor travel time increase of 4 to 6 minutes often reduces severe accident exposure by over a third. Thank you, and we welcome your questions."*
