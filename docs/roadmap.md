Active Aero (X-mode) Detection - Research & Implementation Roadmap
Phase 1 - Data collection and inspection
Objective: Understand what data is available before designing the detection algorithm.
- Collect OpenF1 car telemetry for the 2026 Silverstone Race.
- Collect location data for all cars.
- Collect lap and session metadata.
- Inspect timestamps, sampling frequency and missing values.
- Identify available signals and their limitations.
Deliverable: Data inventory and quality report.
Phase 2 - Physical dynamics and aerodynamic model
Objective: Understand the expected telemetry signature of X-mode.
- Study longitudinal vehicle dynamics.
- Understand aerodynamic drag and CdA.
- Establish Z-mode and X-mode drag assumptions.
- Estimate expected acceleration difference across speeds.
- Account for engine power, electrical power, rolling resistance and track gradient.
- Perform ΔCd sensitivity analysis.
Deliverable: Physical acceleration model and expected X-mode signal.
Phase 3 - Residual analysis and identifiability
Objective: Determine whether X-mode can be distinguished from other acceleration changes.
- Calculate observed longitudinal acceleration.
- Establish the predicted Z-mode acceleration baseline.
- Analyze residual distributions.
- Measure outside-zone residual noise.
- Investigate incorrect \(k_Z\) estimation.
- Compare absolute residual detection with change-point detection.
- Investigate tow, wind and power variation as confounding factors.
Deliverable: Identifiability assessment and candidate detection signal.
Phase 4 - Signal processing
Objective: Prepare telemetry for reliable detection within 2 seconds.
- Handle irregular timestamps.
- Investigate numerical differentiation.
- Compare causal filtering methods.
- Evaluate Savitzky-Golay filtering.
- Quantify filtering delay and noise reduction.
- Investigate gear-shift and braking masks.
Deliverable: Telemetry preprocessing specification.
Phase 5 - Detection algorithm and state machine
Objective: Design the actual deterministic detector.
- Define detection conditions and thresholds.
- Investigate change-point detection.
- Implement three states: Z_CONFIRMED, X_CONFIRMED, UNKNOWN.
- Define transition and hysteresis rules.
- Handle masked samples and lap-boundary initialization.
- Separate unconstrained and zone-constrained detection.
Deliverable: Detection algorithm specification.
Phase 6 - Synthetic validation (V0)
Objective: Test whether the algorithm works under controlled conditions.
- Generate synthetic Z-mode and X-mode trajectories.
- Sweep ΔCd across plausible ranges.
- Simulate power ramps and actuation delays.
- Simulate wind, tow and track gradients.
- Include incorrect aerodynamic parameters.
- Include negative controls where X-mode never activates.
- Measure false positives, missed detections and latency.
Deliverable: Synthetic validation report.
Phase 7 - Real telemetry validation (V1)
Objective: Evaluate detection behavior against FIA spatial constraints.
- Run unconstrained detection first.
- Compare detected intervals with FIA activation zones.
- Measure containment and non-zone control rates.
- Evaluate different circuits using their individual configurations.
- Identify unexplained detections and missed intervals.
Deliverable: FIA-zone consistency report.
Phase 8 - Independent video validation (V1b)
Objective: Evaluate actual X-mode detection against independently verified activation events.
- Collect onboard video.
- Manually label activation timestamps.
- Synchronize video and telemetry independently of acceleration residuals.
- Compare predicted and observed activation times.
- Evaluate detection latency and event-level accuracy.
- Report synchronization uncertainty and sample size.
Deliverable: Ground-truth evaluation report.
Phase 9 - Performance evaluation and sensitivity analysis
Objective: Determine whether the detector meets its requirements.
- Evaluate the 2-second latency target.
- Measure precision, recall and false-positive rate.
- Evaluate detection performance across speed ranges.
- Analyze sensitivity to ΔCd and detection thresholds.
- Quantify unknown and not-evaluable intervals.
- Document operational limitations.
Deliverable: Final performance and limitations report.

Phase overview
Phase	Main focus	Output
1	Data	Data inventory
2	Physics	Acceleration model
3	Identifiability	Detection feasibility
4	Signal processing	Preprocessing specification
5	Algorithm	Detector design
6	Synthetic testing	V0
7	FIA comparison	V1
8	Video ground truth	V1b
9	Performance	Final evaluation