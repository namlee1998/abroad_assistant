from app.services.prompts import prompt, prompt_manifest


def test_prompt_registry_has_versioned_prompts():
    # Fix 9: supervisor now defaults to v2 (per-worker goals).
    # Verify both versions exist and the default is v2.
    supervisor_v2 = prompt("supervisor")
    assert supervisor_v2.version == "v2"
    assert "Supervisor Agent" in supervisor_v2.content
    assert "worker_goals" in supervisor_v2.content   # v2 schema key

    # v1 is still available for rollback via env var
    supervisor_v1 = prompt("supervisor", default_version="v1")
    assert supervisor_v1.version == "v1"

    assert any(item["name"] == "worker_base" for item in prompt_manifest())


def test_prompt_manifest_includes_all_versions():
    manifest = prompt_manifest()
    names = [item["name"] for item in manifest]
    assert "supervisor" in names
    assert "worker_base" in names
    # Both v1 and v2 of supervisor should appear
    versions = {item["version"] for item in manifest if item["name"] == "supervisor"}
    assert "v1" in versions
    assert "v2" in versions
