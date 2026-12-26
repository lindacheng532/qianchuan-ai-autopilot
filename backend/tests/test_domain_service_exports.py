from app.services.analytics.metric_snapshots import collect_metric_snapshots as domain_collect_snapshots
from app.services.bootstrap.seed import seed_demo_data as domain_seed
from app.services.diagnostics import diagnose_alert
from app.services.diagnostics.alert_diagnosis import diagnose_alert as domain_diagnose
from app.services.metric_snapshots import collect_metric_snapshots
from app.services.mock_data.metrics import refresh_mock_plan_metrics as domain_refresh_mock
from app.services.mock_metrics import refresh_mock_plan_metrics
from app.services.monitoring.rule_engine import evaluate_enabled_rules as domain_evaluate
from app.services.rule_engine import evaluate_enabled_rules
from app.services.seed import seed_demo_data


def test_domain_service_imports_preserve_legacy_paths():
    assert diagnose_alert is domain_diagnose
    assert collect_metric_snapshots is domain_collect_snapshots
    assert refresh_mock_plan_metrics is domain_refresh_mock
    assert evaluate_enabled_rules is domain_evaluate
    assert seed_demo_data is domain_seed
