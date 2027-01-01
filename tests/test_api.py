from __future__ import annotations

import logging
from pathlib import Path

import pytest


def resume_bytes(data_dir: Path, relative: str) -> bytes:
    return (data_dir / relative).read_bytes()


def jd_text(data_dir: Path, name: str) -> str:
    return (data_dir / "jds" / name).read_text(encoding="utf-8")


def post_pair(client, data_dir, resume_name: str, jd_name: str):
    raw = resume_bytes(data_dir, f"resumes/{resume_name}") if (data_dir / "resumes" / resume_name).exists() else resume_bytes(data_dir, f"edge/{resume_name}")
    mime = "application/pdf" if resume_name.endswith(".pdf") else "text/plain"
    return client.post(
        "/api/analyze",
        files={"resume": (resume_name, raw, mime)},
        data={"jd": jd_text(data_dir, jd_name)},
    )


def test_health(client) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["version"] == "1.0.0"
    assert response.headers["cache-control"] == "no-store"
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_normal_pdf_analysis_contract(client, data_dir) -> None:
    response = post_pair(client, data_dir, "rohan_verma_fde.pdf", "jd_ai_solutions_engineer.md")
    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "1.0"
    assert body["score"] == 75.0
    assert body["band"] == {"key": "moderate", "label": "Moderate fit"}
    assert body["ledger"] == {
        "earned_weight": 6.0,
        "total_weight": 8.0,
        "matched_count": 7,
        "gap_count": 3,
        "total_skills": 10,
        "required": {"matched": 5, "total": 6},
        "preferred": {"matched": 2, "total": 4},
        "weights": {"required": 1.0, "preferred": 0.5},
        "rounding": "half_up_1dp",
    }
    assert len(body["matched"]) == 7 and len(body["gaps"]) == 3
    assert {m["skill"] for m in body["matched"]}.isdisjoint({g["skill"] for g in body["gaps"]})
    assert len(body["questions"]) == 3
    assert len(body["summary"]["lines"]) == 5
    assert len(body["summary"]["text"].split("\n")) == 5
    assert body["meta"]["resume_format"] == "pdf"
    assert body["meta"]["taxonomy_version"] == "1.0"
    assert body["meta"]["resume_char_count"] > 800
    assert body["meta"]["jd_char_count"] > 500
    assert response.headers["cache-control"] == "no-store"


def test_normal_txt_analysis_contract(client, data_dir) -> None:
    response = post_pair(client, data_dir, "aisha_khan_ai_builder.txt", "jd_ai_solutions_engineer.md")
    assert response.status_code == 200
    body = response.json()
    assert body["score"] == 93.8
    assert body["band"]["key"] == "strong"
    assert body["meta"]["resume_format"] == "txt"
    assert [q["kind"] for q in body["questions"]] == ["missing_preferred", "resume_claim", "resume_claim"]
    assert body["gaps"] == [
        {
            "skill": "Docker",
            "category": "Engineering & Delivery",
            "requirement": "preferred",
            "weight": 0.5,
            "probing_priority": "medium",
        }
    ]


def test_different_pairs_produce_different_runtime_scores(client, data_dir) -> None:
    a = post_pair(client, data_dir, "aisha_khan_ai_builder.txt", "jd_ai_solutions_engineer.md").json()["score"]
    r = post_pair(client, data_dir, "rohan_verma_fde.pdf", "jd_ai_solutions_engineer.md").json()["score"]
    s = post_pair(client, data_dir, "sofia_alvarez_backend.txt", "jd_ai_solutions_engineer.md").json()["score"]
    assert (a, r, s) == (93.8, 75.0, 50.0)
    assert len({a, r, s}) == 3


def test_identical_requests_are_deterministic(client, data_dir) -> None:
    first = post_pair(client, data_dir, "aisha_khan_ai_builder.txt", "jd_ai_solutions_engineer.md")
    second = post_pair(client, data_dir, "aisha_khan_ai_builder.txt", "jd_ai_solutions_engineer.md")
    assert first.status_code == second.status_code == 200
    assert first.content == second.content


@pytest.mark.parametrize(
    ("name", "code", "status"),
    [
        ("empty_resume.txt", "empty_resume", 422),
        ("whitespace_resume.txt", "empty_resume", 422),
        ("scanned_resume.pdf", "scanned_pdf_no_text", 422),
        ("corrupt_resume.pdf", "invalid_pdf", 422),
        ("masqueraded.pdf", "invalid_pdf", 422),
        ("encrypted_resume.pdf", "encrypted_pdf", 422),
        ("binary_resume.txt", "unreadable_text", 422),
        ("not_a_resume.docx", "unsupported_file_type", 415),
    ],
)
def test_bad_resume_returns_plain_error_envelope(client, data_dir, name, code, status) -> None:
    response = post_pair(client, data_dir, name, "jd_ai_solutions_engineer.md")
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert body["error"]["field"] == "resume"
    assert body["error"]["message"]
    assert "Traceback" not in response.text
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(("jd", "expected_code"), [("", "invalid_request"), ("   \n\t  ", "empty_jd")])
def test_blank_jd_rejected(client, data_dir, jd, expected_code) -> None:
    raw = resume_bytes(data_dir, "resumes/aisha_khan_ai_builder.txt")
    response = client.post("/api/analyze", files={"resume": ("a.txt", raw, "text/plain")}, data={"jd": jd})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == expected_code
    assert response.json()["error"]["field"] == "jd"


def test_oversize_jd_rejected(client, data_dir) -> None:
    raw = resume_bytes(data_dir, "resumes/aisha_khan_ai_builder.txt")
    response = client.post("/api/analyze", files={"resume": ("a.txt", raw, "text/plain")}, data={"jd": "Python " + "a" * 20_000})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "jd_too_long"
    assert response.json()["error"]["field"] == "jd"


def test_no_skills_jd_rejected_not_fake_zero(client, data_dir) -> None:
    raw = resume_bytes(data_dir, "resumes/aisha_khan_ai_builder.txt")
    response = client.post("/api/analyze", files={"resume": ("a.txt", raw, "text/plain")}, data={"jd": "We need a kind teammate who enjoys solving client problems."})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "no_skills_in_jd"
    assert response.json()["error"]["field"] == "jd"


def test_insufficient_evidence_questions_returns_honest_422(client) -> None:
    response = client.post(
        "/api/analyze",
        files={"resume": ("skills.txt", b"Python, SQL", "text/plain")},
        data={"jd": "Required: Python, SQL"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "insufficient_evidence_for_questions"
    assert "No questions were generated" in response.json()["error"]["message"]
    assert "summary" not in response.json()


def test_oversize_upload_rejected_by_api(client) -> None:
    raw = b"x" * (5 * 1024 * 1024 + 1)
    response = client.post("/api/analyze", files={"resume": ("huge.txt", raw, "text/plain")}, data={"jd": "Required: Python"})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "resume_too_large"
    assert response.json()["error"]["field"] == "resume"


def test_missing_resume_returns_invalid_request(client) -> None:
    response = client.post("/api/analyze", data={"jd": "Required: Python"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert response.json()["error"]["field"] == "resume"


def test_missing_jd_returns_invalid_request(client, data_dir) -> None:
    raw = resume_bytes(data_dir, "resumes/aisha_khan_ai_builder.txt")
    response = client.post("/api/analyze", files={"resume": ("a.txt", raw, "text/plain")})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert response.json()["error"]["field"] == "jd"


def test_unknown_api_route_returns_json_404(client) -> None:
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.headers["content-type"].startswith("application/json")


def test_wrong_method_on_analyze_returns_json_405(client) -> None:
    response = client.get("/api/analyze")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_docs_routes_are_disabled(client, path) -> None:
    response = client.get(path)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_recovery_after_error_in_same_client(client, data_dir) -> None:
    bad = post_pair(client, data_dir, "scanned_resume.pdf", "jd_ai_solutions_engineer.md")
    assert bad.status_code == 422
    good = post_pair(client, data_dir, "rohan_verma_fde.pdf", "jd_ai_solutions_engineer.md")
    assert good.status_code == 200
    assert good.json()["score"] == 75.0
    assert len(good.json()["summary"]["lines"]) == 5


def test_resume_and_jd_contents_not_logged(client, data_dir, caplog) -> None:
    marker = "UNIQUE_PRIVATE_RESUME_SENTENCE_9271"
    raw = f"{marker}\nBuilt a Python reporting tool that reduced manual checks by 40%.".encode()
    jd_marker = "UNIQUE_PRIVATE_JD_SENTENCE_4183"
    with caplog.at_level(logging.DEBUG):
        response = client.post(
            "/api/analyze",
            files={"resume": ("sensitive-name.txt", raw, "text/plain")},
            data={"jd": f"Required: Python, SQL\n{jd_marker}"},
        )
    assert response.status_code == 200
    combined = "\n".join(record.getMessage() for record in caplog.records)
    for secret in (marker, jd_marker, "sensitive-name.txt"):
        assert secret not in combined


def test_error_envelopes_do_not_echo_uploaded_text(client) -> None:
    marker = b"DO_NOT_ECHO_THIS_MARKER_7788"
    response = client.post("/api/analyze", files={"resume": ("bad.pdf", marker, "application/pdf")}, data={"jd": "Required: Python"})
    assert response.status_code == 422
    assert "DO_NOT_ECHO_THIS_MARKER_7788" not in response.text


def test_unexpected_500_has_security_headers_and_leaks_nothing(monkeypatch, caplog) -> None:
    # Verifier finding D5: Starlette's outermost error middleware bypasses the
    # ordinary HTTP middleware, so the generic handler must set headers itself.
    from fastapi.testclient import TestClient
    import app.main as main_module

    def boom(*_args, **_kwargs):
        raise RuntimeError("SECRET_INTERNAL_DETAIL_DO_NOT_EXPOSE")

    monkeypatch.setattr(main_module, "analyze", boom)
    with TestClient(main_module.app, raise_server_exceptions=False) as failing_client:
        with caplog.at_level(logging.DEBUG):
            response = failing_client.post(
                "/api/analyze",
                files={"resume": ("ok.txt", b"Built a Python tool that reduced checks by 40%.", "text/plain")},
                data={"jd": "Required: Python, SQL"},
            )
        assert response.status_code == 500
        body = response.json()
        assert body["error"]["code"] == "internal_error"
        assert "SECRET_INTERNAL_DETAIL" not in response.text
        assert response.headers["content-security-policy"].startswith("default-src 'self'")
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["cache-control"] == "no-store"
        log_text = "\n".join(record.getMessage() for record in caplog.records)
        assert "SECRET_INTERNAL_DETAIL" not in log_text
        # Process remains healthy after the unexpected failure.
        health = failing_client.get("/api/health")
        assert health.status_code == 200
