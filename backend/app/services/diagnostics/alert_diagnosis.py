from datetime import datetime, timedelta
from app.core.time import utc_now
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AdPlan, AdvertiserAccount, AlertEvent, MonitorRule


class DiagnosisState(TypedDict, total=False):
    db: Session
    alert_id: int
    alert: AlertEvent | None
    plan: AdPlan | None
    account: AdvertiserAccount | None
    rule: MonitorRule | None
    data_quality: str
    diagnosis_type: str
    summary: str
    evidence: list[dict[str, Any]]
    recommendations: list[str]
    limitations: list[str]
    result: dict[str, Any]


def _load_context(state: DiagnosisState) -> dict:
    db = state["db"]
    alert = db.get(AlertEvent, state["alert_id"])
    if alert is None:
        return {"alert": None, "plan": None, "account": None, "rule": None}

    account = db.get(AdvertiserAccount, alert.account_id)
    plan = db.scalar(
        select(AdPlan).where(
            AdPlan.account_id == alert.account_id,
            AdPlan.plan_id == alert.plan_id,
        )
    )
    rule = db.get(MonitorRule, alert.rule_id) if alert.rule_id else None
    return {"alert": alert, "plan": plan, "account": account, "rule": rule}


def _check_data_quality(state: DiagnosisState) -> dict:
    alert, plan, rule = state.get("alert"), state.get("plan"), state.get("rule")
    if alert is None or plan is None:
        return {"data_quality": "MISSING"}
    if plan.status not in {"RUNNING", "PAUSED"}:
        return {"data_quality": "UNKNOWN_STATUS"}

    max_age = rule.data_max_age_minutes if rule else 30
    stale = plan.data_updated_at < utc_now() - timedelta(minutes=max_age)
    if stale or alert.title.startswith("数据过期："):
        return {"data_quality": "STALE"}
    return {"data_quality": "FRESH"}


def _diagnose(state: DiagnosisState) -> dict:
    alert, plan, rule = state.get("alert"), state.get("plan"), state.get("rule")
    quality = state.get("data_quality", "MISSING")

    if alert is None or plan is None:
        return {
            "diagnosis_type": "DATA_UNAVAILABLE",
            "summary": "无法找到告警关联的计划数据，当前不足以判断异常原因。",
            "evidence": [],
            "recommendations": ["检查告警关联的账户和计划是否仍存在，再重新发起诊断。"],
            "limitations": ["未找到完整的告警与计划关联数据。"],
        }

    evidence = [
        {"label": "告警标题", "value": alert.title},
        {"label": "告警记录", "value": alert.message},
        {"label": "计划状态", "value": plan.status},
        {"label": "当前数据更新时间", "value": plan.data_updated_at.isoformat()},
    ]

    if quality == "UNKNOWN_STATUS":
        return {
            "diagnosis_type": "STATUS_UNKNOWN",
            "summary": "计划状态不在系统已知范围内，无法可靠判断当前投放情况。",
            "evidence": evidence,
            "recommendations": ["人工核对平台中的计划状态和数据同步情况。"],
            "limitations": ["计划状态未知，已跳过 ROI 原因分析。"],
        }

    if quality == "STALE":
        return {
            "diagnosis_type": "DATA_STALE",
            "summary": "计划数据已过期或告警本身属于数据过期告警，当前数据不足以支持可靠的 ROI 诊断。",
            "evidence": evidence + [
                {"label": "数据最大允许时效（分钟）", "value": rule.data_max_age_minutes if rule else 30}
            ],
            "recommendations": [
                "等待报表刷新后重新检查计划表现。",
                "核对数据同步任务和平台报表更新时间。",
                "在数据恢复新鲜前，不依据当前 ROI 作出暂停或预算调整决定。",
            ],
            "limitations": ["数据过期时不推断 ROI 异常原因。"],
        }

    if alert.title.startswith("ROI 触发规则："):
        if rule is None:
            return {
                "diagnosis_type": "INSUFFICIENT_RULE_CONTEXT",
                "summary": "检测到 ROI 告警，但关联规则不存在，无法核实触发阈值。",
                "evidence": evidence,
                "recommendations": ["检查告警关联规则是否已删除或数据关联是否异常。"],
                "limitations": ["缺少规则阈值，不能复核告警触发条件。"],
            }
        evidence.extend([
            {"label": "当前消耗", "value": str(plan.spend)},
            {"label": "当前 ROI", "value": str(plan.roi)},
            {"label": "规则最低消耗", "value": str(rule.min_spend)},
            {"label": "规则 ROI 条件", "value": f"{rule.roi_operator} {rule.roi_threshold}"},
        ])
        return {
            "diagnosis_type": "ROI_RULE_TRIGGERED",
            "summary": "该告警由已配置的 ROI 规则触发。规则命中说明指标满足告警条件，不代表已经确认具体经营原因。",
            "evidence": evidence,
            "recommendations": [
                "检查商品价格、毛利和近期转化表现是否发生变化。",
                "抽查广告素材点击率、转化率及落地页表现，定位可能的转化损耗环节。",
                "结合平台归因窗口和更完整的报表数据，再决定是否调整投放策略。",
            ],
            "limitations": [
                "建议属于排查方向，不是已证实的因果结论。",
                "告警消息记录触发时数据；计划指标展示当前数据，两者可能存在时间差。",
            ],
        }

    return {
        "diagnosis_type": "UNKNOWN_ALERT",
        "summary": "当前告警类型没有匹配到已定义的诊断规则，系统不会猜测异常原因。",
        "evidence": evidence,
        "recommendations": ["结合告警内容人工核查，并在补充对应诊断规则后重新分析。"],
        "limitations": ["该告警类型暂不支持自动诊断。"],
    }


def _build_result(state: DiagnosisState) -> dict:
    alert, plan, account = state.get("alert"), state.get("plan"), state.get("account")
    if alert is None:
        return {"result": {"detail": "告警不存在"}}

    return {
        "result": {
            "alert_id": alert.id,
            "alert_status": alert.status,
            "account_name": account.account_name if account else None,
            "plan_id": alert.plan_id,
            "plan_name": plan.plan_name if plan else None,
            "diagnosis_type": state["diagnosis_type"],
            "summary": state["summary"],
            "evidence": state["evidence"],
            "recommendations": state["recommendations"],
            "limitations": state["limitations"],
            "generated_at": utc_now().isoformat() + "Z",
            "mode": "READ_ONLY_RULE_BASED",
        }
    }


def _build_graph():
    graph = StateGraph(DiagnosisState)
    graph.add_node("load_context", _load_context)
    graph.add_node("check_data_quality", _check_data_quality)
    graph.add_node("diagnose", _diagnose)
    graph.add_node("build_result", _build_result)
    graph.add_edge(START, "load_context")
    graph.add_edge("load_context", "check_data_quality")
    graph.add_edge("check_data_quality", "diagnose")
    graph.add_edge("diagnose", "build_result")
    graph.add_edge("build_result", END)
    return graph.compile()


_diagnosis_graph = _build_graph()


def diagnose_alert(db: Session, alert_id: int) -> dict | None:
    state = _diagnosis_graph.invoke({"db": db, "alert_id": alert_id})
    result = state.get("result", {})
    if result.get("detail") == "告警不存在":
        return None
    return result
