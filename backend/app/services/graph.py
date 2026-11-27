"""Replaceable Customer Intelligence Graph builder and traversal service."""

from typing import Any, Dict, List


def build_customer_intelligence_graph(
    customer: Dict[str, Any],
    communications: List[Dict[str, Any]],
    predictions: List[Dict[str, Any]],
    recommendations: List[Dict[str, Any]],
    actions: List[Dict[str, Any]],
    outcomes: List[Dict[str, Any]],
    stored_edges: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    """Construct an explorable graph connecting Customer -> Subscription -> Signals -> Actions -> Outcome."""
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    cust_node_id = f"customer:{customer['id']}"
    nodes.append(
        {
            "id": cust_node_id,
            "type": "Customer",
            "label": customer.get("external_customer_id") or str(customer["id"])[:8],
        }
    )

    sub_node_id = f"subscription:{customer['id']}"
    nodes.append(
        {
            "id": sub_node_id,
            "type": "Subscription",
            "label": f"{customer.get('contract') or 'Standard'} (${customer.get('monthly_charges', 0)}/mo)",
        }
    )
    edges.append({"source": cust_node_id, "target": sub_node_id, "relation": "HAS_SUBSCRIPTION"})

    pay_node_id = f"payment:{customer['id']}"
    nodes.append(
        {
            "id": pay_node_id,
            "type": "Payment",
            "label": customer.get("payment_method") or "Payment Method",
        }
    )
    edges.append({"source": sub_node_id, "target": pay_node_id, "relation": "BILLED_VIA"})

    for comm in communications[:10]:
        c_id = f"voc:{comm['id']}"
        nodes.append(
            {
                "id": c_id,
                "type": "Support/VoC",
                "label": f"{comm['channel']} ({comm['sentiment_label']})",
            }
        )
        edges.append({"source": cust_node_id, "target": c_id, "relation": "REPORTED"})

    for pred in predictions[:5]:
        p_id = f"signal:{pred['id']}"
        nodes.append(
            {
                "id": p_id,
                "type": "ChurnSignal",
                "label": f"{round(pred['churn_probability'] * 100, 1)}% ({pred['risk_category']})",
            }
        )
        edges.append({"source": sub_node_id, "target": p_id, "relation": "SCORED_AS"})

    for rec in recommendations[:5]:
        r_id = f"rec:{rec['id']}"
        nodes.append({"id": r_id, "type": "Recommendation", "label": rec["rule_id"]})
        if rec.get("prediction_id"):
            edges.append(
                {"source": f"signal:{rec['prediction_id']}", "target": r_id, "relation": "TRIGGERED"}
            )
        else:
            edges.append({"source": cust_node_id, "target": r_id, "relation": "RECOMMENDED"})

    for act in actions[:5]:
        a_id = f"action:{act['id']}"
        nodes.append({"id": a_id, "type": "RetentionAction", "label": act["action_type"]})
        edges.append({"source": cust_node_id, "target": a_id, "relation": "EXECUTED_ACTION"})

    for out in outcomes[:5]:
        o_id = f"outcome:{out['id']}"
        nodes.append(
            {
                "id": o_id,
                "type": "Outcome",
                "label": "Churned" if out["actual_churned"] else f"Retained (${out['revenue_outcome']})",
            }
        )
        edges.append({"source": cust_node_id, "target": o_id, "relation": "VERIFIED_OUTCOME"})

    for se in stored_edges or []:
        edges.append(
            {
                "source": f"{se['source_type']}:{se['source_id']}",
                "target": f"{se['target_type']}:{se['target_id']}",
                "relation": se["relation"],
            }
        )

    return {"nodes": nodes, "edges": edges, "node_count": len(nodes), "edge_count": len(edges)}
