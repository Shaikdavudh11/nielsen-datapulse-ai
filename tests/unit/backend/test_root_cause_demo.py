import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.modules.catalog.public import default_graph
from datapulse.modules.investigation.root_cause import correlate
from datapulse.modules.simulation.public import root_cause_scenario


@pytest.mark.parametrize(
    "scenario,component,mechanism",
    [
        ("consumer-oom", "consumer", "memory_exhaustion"),
        ("consumer-image-pull", "consumer", "image_pull_failure"),
        ("broker-scheduling", "kafka", "scheduling_failure"),
    ],
)
def test_several_related_failures_identify_supported_upstream_hypothesis(
    scenario, component, mechanism
):
    anchor, job = datetime(2026, 12, 13, tzinfo=UTC), UUID(int=1)
    bundle = root_cause_scenario(scenario, anchor, "demo", job)
    report = correlate(
        default_graph(),
        bundle,
        "etl",
        "demo",
        job,
        anchor,
        anchor + timedelta(seconds=100),
        RootCausePolicy(),
    )
    assert report.origin == "simulation" and report.assessment == "probable"
    lead = report.ranked_causes[0]
    assert (lead.component, lead.mechanism) == (component, mechanism)
    assert lead.classification == "hypothesis"
    assert all(s.origin == "simulation" for s in report.evidence.signals)
    observed = {s.id for s in report.evidence.signals}
    assert all(set(c.supporting_ids) <= observed for c in report.ranked_causes)
    impact = {i.component: i for i in report.impact.affected}
    assert impact["etl"].state == impact["dataset"].state == "observed_failure"
    assert impact["downstream-service"].state == "potential_impact"
    assert len(impact["downstream-service"].paths) >= 3
    assert len(report.model_dump_json().encode()) < 131072


def test_demo_cli_prints_reproducible_simulations_without_network(monkeypatch, capsys):
    from datapulse.root_cause_demo import main

    monkeypatch.setattr("sys.argv", ["root_cause_demo", "--full"])
    main()
    output = json.loads(capsys.readouterr().out)
    assert "Synthetic fixtures only" in output["verification"]
    assert len(output["scenarios"]) == 3
    assert all(s["report"]["origin"] == "simulation" for s in output["scenarios"])
