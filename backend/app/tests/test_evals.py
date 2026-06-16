from app.services.evals import run_guardrail_evals


def test_guardrail_eval_suite_passes():
    result = run_guardrail_evals()

    assert result["failed"] == 0
    assert result["pass_rate"] == 1
