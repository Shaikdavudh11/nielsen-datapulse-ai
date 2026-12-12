from datapulse.modules.failure_testing.public import export_report, run_failure_evaluation

EXPECTED_SCENARIOS = {
    "kafka_consumer_stops",
    "consumer_lag_increases",
    "producer_stops",
    "etl_processing_fails",
    "schema_changes",
    "duplicate_records_appear",
    "dataset_becomes_incomplete",
    "kubernetes_pod_crashes",
    "cpu_or_memory_exhaustion",
    "storage_becomes_unavailable",
    "database_connection_fails",
    "downstream_service_unavailable",
    "resource_consumption_increases",
    "remediation_fails",
    "pipeline_recovers_successfully",
}


def test_failure_evaluation_covers_required_scenarios_without_live_claims() -> None:
    report = run_failure_evaluation()

    assert report.source == "simulation"
    assert report.simulated is True
    assert "no Kafka" in report.measurement_basis
    assert {scenario.name for scenario in report.scenarios} == EXPECTED_SCENARIOS
    assert report.summary["scenario_count"] == 15
    assert report.summary["detected_count"] == 15

    for scenario in report.scenarios:
        measurement = scenario.measurement
        assert measurement.detection_time_seconds >= 0
        assert measurement.investigation_time_seconds >= 0
        assert 0 <= measurement.diagnosis_accuracy <= 1
        assert 0 <= measurement.downstream_impact_accuracy <= 1
        assert measurement.false_positives == 0
        assert scenario.source == "simulation"
        assert scenario.analysis.origin == "simulation"
        assert "No disruptive action" in scenario.limitations[1]


def test_failure_evaluation_scores_specific_failure_and_recovery_paths() -> None:
    report = run_failure_evaluation()
    scenarios = {scenario.name: scenario for scenario in report.scenarios}

    lag = scenarios["consumer_lag_increases"]
    assert lag.measurement.detected_rules == ("consumer_lag",)
    assert lag.measurement.downstream_impact_accuracy == 1

    storage = scenarios["storage_becomes_unavailable"]
    assert storage.measurement.leading_mechanism == "storage_availability"
    assert storage.measurement.detected_rules == ("etl_failure", "missing_records")

    remediation = scenarios["remediation_fails"]
    assert remediation.measurement.remediation_success is False
    assert remediation.measurement.recovery_verified is False
    assert remediation.measurement.leading_mechanism == "remediation_failure"

    recovered = scenarios["pipeline_recovers_successfully"]
    assert recovered.measurement.detected_rules == ()
    assert recovered.measurement.remediation_success is True
    assert recovered.measurement.recovery_verified is True
    assert not recovered.analysis.impact.affected


def test_failure_evaluation_exports_reproducible_json_and_markdown() -> None:
    report = run_failure_evaluation()

    first = export_report(report, "json")
    second = export_report(run_failure_evaluation(), "json")
    assert first == second
    assert '"simulated": true' in first
    assert "actual AWS" not in first

    markdown = export_report(report, "markdown")
    assert "# Failure Simulation Evaluation" in markdown
    assert "Simulated: true" in markdown
    assert "Kafka consumer stops" in markdown
    assert "Pipeline recovers successfully" in markdown
