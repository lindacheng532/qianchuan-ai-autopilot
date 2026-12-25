from app.api.operation_logs import list_operation_logs
from app.models import OperationLog


def test_operation_log_filters_and_pagination(db_session, account):
    for index in range(3):
        db_session.add(OperationLog(
            account_id=account.id,
            plan_id=f"PLAN-{index}",
            operation="ACKNOWLEDGE_ALERT" if index < 2 else "RESOLVE_ALERT",
            result="SUCCESS",
            detail={"index": index},
        ))
    db_session.commit()

    result = list_operation_logs(
        account_id=account.id,
        operation=" acknowledge_alert ",
        result=" success ",
        page=1,
        page_size=1,
        db=db_session,
    )

    assert result["total"] == 2
    assert result["page"] == 1
    assert result["page_size"] == 1
    assert len(result["items"]) == 1
    assert result["items"][0]["account_name"] == account.account_name
    assert result["items"][0]["operation"] == "ACKNOWLEDGE_ALERT"


def test_operation_log_empty_page_returns_no_items(db_session):
    result = list_operation_logs(page=2, page_size=20, db=db_session)

    assert result == {
        "items": [],
        "total": 0,
        "page": 2,
        "page_size": 20,
    }
