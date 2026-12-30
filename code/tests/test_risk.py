from agent.risk import HIGH_RISK_TOPICS


def test_every_high_risk_topic_has_a_reason_and_at_least_one_phrase():
    assert "identity theft" in HIGH_RISK_TOPICS
    for topic, risk in HIGH_RISK_TOPICS.items():
        assert risk.reason.strip(), topic
        assert risk.phrases, topic
        assert all(phrase.strip() for phrase in risk.phrases), topic
