from datetime import datetime, timedelta
from app.core.time import utc_now
from decimal import Decimal

from app.api.diagnostics import get_alert_diagnosis
from app.models import AlertEvent, OperationLog


def test_diagnose_roi_alert_returns_evidence_without_writing(db_session, alert, plan, rule):
    alert.title = "ROI 触发规则：测试计划"
    alert.message = "统计周期：TODAY；消耗：200；ROI：1.0000；阈值：LT 1.5000。"
    alert.rule_id = rule.id
    before_status = alert.status
    before_plan_status = plan.status

    result = get_alert_diagnosis(alert.id, db_session)

    assert result["diagnosis_type"] == "ROI_RULE_TRIGGERED"
    assert result["mode"] == "READ_ONLY_RULE_BASED"
    assert any(item["label"] == "规则 ROI 条件" for item in result["evidence"])
    assert alert.status == before_status
    assert plan.status == before_plan_status
    assert db_session.query(OperationLog).count() == 0


def test_diagnose_stale_data_does_not_infer_roi_cause(db_session, alert, plan, rule):
    alert.title = "数据过期：测试计划"
    alert.rule_id = rule.id
    plan.data_updated_at = utc_now() - timedelta(hours=2)

    result = get_alert_diagnosis(alert.id, db_session)

    assert result["diagnosis_type"] == "DATA_STALE"
    assert "不推断 ROI" in result["limitations"][0]
    assert db_session.query(OperationLog).count() == 0


def test_diagnose_unknown_alert_returns_no_guessed_cause(db_session, alert, plan):
    alert.title = "未知告警类型"
    result = get_alert_diagnosis(alert.id, db_session)

    assert result["diagnosis_type"] == "UNKNOWN_ALERT"
    assert "不会猜测" in result["summary"]


def test_diagnose_missing_alert_returns_404(db_session):
    from fastapi import HTTPException
    import pytest

    with pytest.raises(HTTPException) as exc:
        get_alert_diagnosis(99999, db_session)
    assert exc.value.status_code == 404
