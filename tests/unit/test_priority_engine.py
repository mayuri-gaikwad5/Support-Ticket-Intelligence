
import pytest

from ai_engine.priority.priority_engine import determine_priority


def make_signals(
    security="No",
    scope="Individual",
    severity="Degraded",
    business_impact="Important",
    workaround="Unavailable",
):
    return {
        "security": security,
        "scope": scope,
        "severity": severity,
        "business_impact": business_impact,
        "workaround": workaround,
    }


@pytest.mark.parametrize(
    "signals, category, expected_priority, expected_status, expected_rule",
    [
        (
            make_signals(security="Yes"),
            None,
            "Critical",
            "Assigned",
            "confirmed_security_concern",
        ),
        (
            make_signals(security="Suspected"),
            None,
            None,
            "Review",
            "suspected_security_incident",
        ),
        (
            make_signals(
                scope="Organization-wide",
                severity="Total outage",
                business_impact="Critical",
            ),
            None,
            "Critical",
            "Assigned",
            "critical_business_impact",
        ),
        (
            make_signals(
                scope="Multiple users",
                severity="Degraded",
                business_impact="Important",
            ),
            None,
            "High",
            "Assigned",
            "important_multi_user_disruption",
        ),
        (
            make_signals(
                scope="Multiple users",
                severity="Degraded",
                business_impact="Important",
                workaround="Unknown",
            ),
            None,
            None,
            "Review",
            "important_disruption_workaround_unknown",
        ),
        (
            make_signals(
                scope="Individual",
                severity="Degraded",
                business_impact="Important",
            ),
            None,
            "Medium",
            "Assigned",
            "individual_functional_failure",
        ),
        (
            make_signals(
                scope="Individual",
                severity="Minor",
                business_impact="None",
            ),
            None,
            "Low",
            "Assigned",
            "minor_individual_issue",
        ),
        (
            make_signals(
                scope="Individual",
                severity="Minor",
                business_impact="Non-critical",
            ),
            None,
            "Medium",
            "Assigned",
            "non_critical_function_affected",
        ),
        (
            make_signals(
                scope="Individual",
                severity="Unknown",
                business_impact="Unknown",
            ),
            "General Inquiry",
            "Low",
            "Assigned",
            "general_inquiry_or_feature_request",
        ),
        (
            make_signals(
                scope="Individual",
                severity="Unknown",
                business_impact="Unknown",
            ),
            "Feature Request",
            "Low",
            "Assigned",
            "general_inquiry_or_feature_request",
        ),
        (
            make_signals(
                scope="Unknown",
                severity="Unknown",
                business_impact="Unknown",
            ),
            None,
            None,
            "Review",
            "insufficient_or_conflicting_evidence",
        ),
    ],
)
def test_priority_decision_scenarios(
    signals,
    category,
    expected_priority,
    expected_status,
    expected_rule,
):
    result = determine_priority(signals, category)

    assert result["priority"] == expected_priority
    assert result["status"] == expected_status
    assert result["rule_fired"] == expected_rule
    assert isinstance(result["reason"], str)
    assert result["reason"]


def test_missing_signal_is_rejected():
    signals = make_signals()
    del signals["workaround"]

    with pytest.raises(ValueError, match="Missing or unexpected"):
        determine_priority(signals)


def test_unexpected_signal_is_rejected():
    signals = make_signals()
    signals["sentiment"] = "Negative"

    with pytest.raises(ValueError, match="Missing or unexpected"):
        determine_priority(signals)


def test_invalid_signal_value_is_rejected():
    signals = make_signals(severity="Extreme")

    with pytest.raises(ValueError, match="Invalid value"):
        determine_priority(signals)


def test_non_dictionary_input_is_rejected():
    with pytest.raises(ValueError, match="Signals must be a dictionary"):
        determine_priority("invalid input")
