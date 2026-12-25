import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.api.alerts import acknowledge_alert, batch_transition_alerts, resolve_alert
from app.models import AlertEvent, OperationLog
from app.schemas import AlertBatchUpdate


def test_acknowledge_changes_state_and_writes_one_log(db_session, alert):
    result = acknowledge_alert(alert.id, db_session)

    logs = db_session.scalars(select(OperationLog)).all()
    assert result["status"] == "ACKNOWLEDGED"
    assert len(logs) == 1
    assert logs[0].operation == "ACKNOWLEDGE_ALERT"
    assert logs[0].detail["from_status"] == "OPEN"
    assert logs[0].detail["to_status"] == "ACKNOWLEDGED"


def test_acknowledging_already_acknowledged_alert_is_rejected_without_log(db_session, alert):
    acknowledge_alert(alert.id, db_session)

    with pytest.raises(HTTPException) as exc:
        acknowledge_alert(alert.id, db_session)

    assert exc.value.status_code == 409
    assert db_session.scalar(select(OperationLog.id)) is not None
    assert len(db_session.scalars(select(OperationLog)).all()) == 1


def test_resolve_allows_open_and_acknowledged_states(db_session, alert):
    result = resolve_alert(alert.id, db_session)

    assert result["status"] == "RESOLVED"
    assert len(db_session.scalars(select(OperationLog)).all()) == 1


def test_batch_transition_deduplicates_ids_and_logs_changes_once(db_session, alert):
    payload = AlertBatchUpdate(alert_ids=[alert.id, alert.id], action="acknowledge")

    result = batch_transition_alerts(payload, db_session)

    assert result["updated"] == 1
    assert result["unchanged"] == 0
    assert len(result["alerts"]) == 1
    assert result["alerts"][0]["status"] == "ACKNOWLEDGED"
    assert len(db_session.scalars(select(OperationLog)).all()) == 1


def test_batch_transition_rolls_back_when_any_alert_is_missing(db_session, alert):
    payload = AlertBatchUpdate(alert_ids=[alert.id, alert.id + 999], action="resolve")

    with pytest.raises(HTTPException) as exc:
        batch_transition_alerts(payload, db_session)

    db_session.refresh(alert)
    assert exc.value.status_code == 404
    assert alert.status == "OPEN"
    assert db_session.scalars(select(OperationLog)).all() == []


def test_batch_acknowledge_rolls_back_when_one_alert_is_not_open(db_session, alert, account):
    already_acknowledged = AlertEvent(
        account_id=account.id,
        plan_id="PLAN-TEST-002",
        level="WARNING",
        title="已确认告警",
        message="测试",
        status="ACKNOWLEDGED",
    )
    db_session.add(already_acknowledged)
    db_session.flush()
    payload = AlertBatchUpdate(
        alert_ids=[alert.id, already_acknowledged.id],
        action="acknowledge",
    )

    with pytest.raises(HTTPException) as exc:
        batch_transition_alerts(payload, db_session)

    db_session.refresh(alert)
    assert exc.value.status_code == 409
    assert alert.status == "OPEN"
    assert db_session.scalars(select(OperationLog)).all() == []
