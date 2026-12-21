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
            "confirmed_security_incident",
        ),
        (
            make_signals(security="Suspected"),
            None,
            "Critical",
            "Assigned",
            "suspected_security_escalation",
        ),
        (
            make_signals(
                scope="Organization-wide",
                severity="Total outage",
                business_impact="Unknown",
            ),
            None,
            "Critical",
            "Assigned",
            "organization_wide_total_outage",
        ),
        (
            make_signals(
                severity="Degraded",
                business_impact="Critical",
            ),
            None,
            "Critical",
            "Assigned",
            "critical_business_impact",
        ),
        (
            make_signals(
                scope="Individual",
                severity="Degraded",
                business_impact="Important",
            ),
            None,
            "High",
            "Assigned",
            "important_business_operation_disrupted",
        ),
        (
            make_signals(
                scope="Multiple users",
                severity="Degraded",
                business_impact="Important",
                workaround="Unknown",
            ),
            None,
            "High",
            "Assigned",
            "important_business_operation_disrupted",
        ),
        (
            make_signals(
                scope="Individual",
                severity="Total outage",
                business_impact="Unknown",
            ),
            None,
            "Medium",
            "Assigned",
            "functional_failure_without_critical_or_important_impact",
        ),
        (
            make_signals(
                scope="Unknown",
                severity="Degraded",
                business_impact="Unknown",
            ),
            None,
            "Medium",
            "Assigned",
            "functional_failure_without_critical_or_important_impact",
        ),
        (
            make_signals(
                scope="Multiple users",
                severity="Degraded",
                business_impact="Non-critical",
            ),
            None,
            "Medium",
            "Assigned",
            "functional_failure_without_critical_or_important_impact",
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
            "minor_issue_low_impact",
        ),
        (
            make_signals(
                scope="Multiple users",
                severity="Minor",
                business_impact="Non-critical",
            ),
            None,
            "Low",
            "Assigned",
            "minor_issue_low_impact",
        ),
        (
            make_signals(
                scope="Unknown",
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
                scope="Unknown",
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
            "Other",
            None,
            "Review",
            "insufficient_or_conflicting_evidence",
        ),
        (
            make_signals(
                scope="Individual",
                severity="Unknown",
                business_impact="Critical",
            ),
            None,
            None,
            "Review",
            "critical_impact_without_significant_severity",
        ),
        (
            make_signals(
                scope="Individual",
                severity="Minor",
                business_impact="Important",
            ),
            None,
            None,
            "Review",
            "important_impact_without_significant_severity",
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


def test_workaround_does_not_change_high_priority_decision():
    base = make_signals(
        scope="Multiple users",
        severity="Degraded",
        business_impact="Important",
        workaround="Unavailable",
    )
    with_workaround = {
        **base,
        "workaround": "Available",
    }
    unknown_workaround = {
        **base,
        "workaround": "Unknown",
    }

    results = [
        determine_priority(signals)["priority"]
        for signals in (base, with_workaround, unknown_workaround)
    ]

    assert results == ["High", "High", "High"]


def test_sentiment_is_not_an_accepted_priority_signal():
    signals = make_signals()
    signals["sentiment"] = "Very Negative"

    with pytest.raises(ValueError, match="Missing or unexpected"):
        determine_priority(signals)


def test_missing_signal_is_rejected():
    signals = make_signals()
    del signals["workaround"]

    with pytest.raises(ValueError, match="Missing or unexpected"):
        determine_priority(signals)


def test_unexpected_signal_is_rejected():
    signals = make_signals()
    signals["extra"] = "value"

    with pytest.raises(ValueError, match="Missing or unexpected"):
        determine_priority(signals)


def test_invalid_signal_value_is_rejected():
    signals = make_signals(severity="Extreme")

    with pytest.raises(ValueError, match="Invalid value"):
        determine_priority(signals)


def test_non_string_signal_value_is_rejected():
    signals = make_signals(severity=["Degraded"])

    with pytest.raises(ValueError, match="Invalid value"):
        determine_priority(signals)


def test_non_dictionary_input_is_rejected():
    with pytest.raises(ValueError, match="Signals must be a dictionary"):
        determine_priority("invalid input")
