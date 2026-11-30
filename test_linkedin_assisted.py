
from linkedin_assisted import make_job_record
from linkedin_resume_agent.pdf_generator import (
    _format_date_range,
    build_pdf,
    markup,
)
from unittest.mock import patch
import builtins
import json
import threading
import tempfile
from pathlib import Path
from types import SimpleNamespace
import linkedin_assisted
from main import (
    include_preapproved_jd_bullet_proposals,
    load_job_description,
    resume_pdf_filename,
    select_resume_profile,
)
from linkedin_resume_agent.llm_analysis import generate_jd_bullet_proposals
from linkedin_resume_agent.matcher import score_job, tokens
from pypdf import PdfReader
from docx import Document

profile_settings = {
    "resume": {
        "master_json": "data/master_resume.example.json",
        "profiles": {
            "akhil": "data/master_resume.example.json",
            "divya": "data/master_resume.example.json",
        },
    }
}
with patch("builtins.input", side_effect=AssertionError("unexpected profile prompt")):
    selected_profile = select_resume_profile(profile_settings)
assert selected_profile == "akhil"
assert profile_settings["resume"]["master_json"].endswith(
    "data/master_resume.example.json"
)
assert select_resume_profile(profile_settings, "divya") == "divya"
print("Resume profile selection test passed; Akhil is the non-interactive default and Divya remains selectable.")

with tempfile.TemporaryDirectory() as temp_dir:
    jd_path = Path(temp_dir) / "Agentic-AI-Engineer-JD.docx"
    document = Document()
    document.add_paragraph("Agentic AI Engineer")
    document.add_paragraph(
        "Design and deliver production-grade agentic AI applications. "
        "Build LLM workflows, retrieval-augmented generation systems, "
        "evaluation pipelines, and secure cloud deployments. Collaborate "
        "with product and engineering teams to define architecture, improve "
        "reliability, monitor quality, and deliver solutions for customers. "
        "Lead technical reviews and communicate design tradeoffs."
    )
    document.add_table(rows=1, cols=1).cell(0, 0).text = (
        "Required skills: Python, cloud platforms, LLM orchestration, "
        "observability, testing, and production operations."
    )
    document.save(jd_path)
    loaded_jd = load_job_description(jd_path)
assert loaded_jd["title"] == "Agentic AI Engineer"
assert loaded_jd["company"] == "Unspecified"
assert loaded_jd["source"] == "jd_file"
assert "Required skills:" in loaded_jd["description"]
assert len(loaded_jd["description"]) >= 200
print("DOCX JD test passed; paragraphs and table content are extracted into a standalone tailoring job.")

assert {"ai", "ml", "qa", "ci"}.issubset(set(tokens("AI ML QA CI")))
coverage = score_job(
    {"basics": {"summary": "AI ML engineer"}, "work": [], "skills": []},
    {"description": "AI ML QA CI platform engineer engineer"},
)
assert coverage["score_type"] == "unique_jd_keyword_coverage"
assert {"ai", "ml"}.issubset(set(coverage["matched_terms"]))
assert {"qa", "ci"}.issubset(set(coverage["missing_terms"]))
assert "not an ATS score or hiring probability" in coverage["reason"]
assert resume_pdf_filename(
    {"basics": {"name": "Akhil Gollapudi"}},
    {"title": "Agentic AI Engineer"},
) == "Akhil_Gollapudi_Resume.pdf"
print("JD scoring and filename tests passed; technical acronyms count and filenames use the recruiter-friendly default.")

sample = {
    "title": "Forward Deployed AI Engineer",
    "company": "Example AI Company",
    "location": "Hyderabad, Telangana, India",
    "url": "https://www.linkedin.com/jobs/view/4489747790/",
    "description": (
        "Build enterprise AI applications, work with customers, "
        "design RAG pipelines, and deploy production AI systems."
    )
}

record = make_job_record(sample)

assert record["job_id"] == "4489747790"
assert record["title"] == "Forward Deployed AI Engineer"
assert record["company"] == "Example AI Company"
assert "RAG pipelines" in record["description"]

print("Sample extraction test passed.")
print(record)

assert "cross-functional multi-agent end-to-end" in markup(
    "cross‑functional multi‑agent end‑to‑end"
)
print("PDF glyph regression test passed; Unicode hyphens are normalized to supported glyphs.")

assert _format_date_range("", "") == ""
assert _format_date_range("2020-03", "") == "Mar 2020 - Present"
assert _format_date_range("", "2023-08") == "Aug 2023"
assert _format_date_range("2020-03", "2023-08") == "Mar 2020 - Aug 2023"
undated_resume = {
    "basics": {"name": "Test Candidate", "summary": "Test summary."},
    "work": [{
        "company": "Example Co",
        "position": "Undated Role",
        "project": "Undated Project",
        "startDate": "",
        "endDate": "",
        "highlights": ["Delivered a verified project outcome."],
    }],
    "skills": [],
    "education": [],
    "awards": [],
}
with tempfile.TemporaryDirectory() as temp_dir:
    pdf_path = Path(temp_dir) / "undated-resume.pdf"
    build_pdf(undated_resume, pdf_path, target_pages=1)
    undated_text = "\n".join(
        page.extract_text() or "" for page in PdfReader(str(pdf_path)).pages
    )
assert "Undated Role" in undated_text
assert "Undated Project" in undated_text
assert "Present - Present" not in undated_text
print("Undated resume PDF test passed; role/project dates are omitted when not supplied.")

selected_ids = []


class ListenerPage:
    def expose_binding(self, name, callback):
        assert name == "notifyLinkedInJobClick"
        self.callback = callback

    def add_init_script(self, script):
        self.script = script

    def evaluate(self, script):
        assert script == self.script
        assert "document.addEventListener('click'" in script
        assert "notifyLinkedInJobClick(jobId)" in script
        assert "data-occludable-job-id" in script


listener_page = ListenerPage()
linkedin_assisted.install_job_click_listener(listener_page, selected_ids)
listener_page.callback({}, "4448867536")
assert selected_ids == ["4448867536"]


class UrlSelectionPage:
    url = "https://www.linkedin.com/jobs/search-results/?currentJobId=4492680169"


url_selected_ids = []
previous_id = linkedin_assisted.detect_url_job_selection(
    UrlSelectionPage(),
    "4487699672",
    url_selected_ids,
)
assert previous_id == "4492680169"
assert url_selected_ids == ["4492680169"]
print("URL selection fallback test passed; currentJobId changes enqueue the newly selected job.")

opened_url_selected_ids = []
opened_job_id = linkedin_assisted.enqueue_requested_job_url(
    UrlSelectionPage.url,
    opened_url_selected_ids,
)
assert opened_job_id == "4492680169"
assert opened_url_selected_ids == ["4492680169"]
print("Opened URL test passed; the job in the initial currentJobId is queued automatically.")

jobs_landing_selected_ids = []
landed_job_id = linkedin_assisted.enqueue_requested_job_url(
    "https://www.linkedin.com/jobs/",
    jobs_landing_selected_ids,
)
assert landed_job_id == ""
assert jobs_landing_selected_ids == []
print("Generic jobs URL test passed; a redirected/remembered job is not queued before user selection.")


queued_jobs = ["301", "302"]
already_processed = set()
captured_ids = []
with patch.object(
    linkedin_assisted,
    "capture_current_job",
    side_effect=lambda _page, _jobs, on_job_captured, expected_job_id, **_kwargs: (
        captured_ids.append(expected_job_id) or {"job_id": expected_job_id}
    ),
):
    linkedin_assisted.process_queued_job_selections(
        object(),
        {},
        queued_jobs,
        already_processed,
    )
assert captured_ids == ["301", "302"]
assert already_processed == {"301", "302"}
assert queued_jobs == []
print("Sequential selection test passed; the watcher processes the next job after the previous one finishes.")

queued_after_cancel = ["401", "402"]
processed_before_cancel = set()
with patch.object(
    linkedin_assisted,
    "capture_current_job",
    side_effect=[None, {"job_id": "402"}],
):
    linkedin_assisted.process_queued_job_selections(
        object(),
        {},
        queued_after_cancel,
        processed_before_cancel,
    )
    assert queued_after_cancel == []
assert queued_after_cancel == []
assert processed_before_cancel == {"402"}
print("Generation cancellation test passed; the cancelled job is skipped and queued selections continue.")

cancel_event = threading.Event()
generation_active = threading.Event()
assert not linkedin_assisted._request_generation_cancel(
    "q",
    cancel_event,
    generation_active,
)
generation_active.set()
assert linkedin_assisted._request_generation_cancel(
    "q",
    cancel_event,
    generation_active,
)
assert cancel_event.is_set()
print("Dedicated cancel-command test passed; q is accepted only during generation.")


class FakePage:
    def wait_for_timeout(self, _milliseconds):
        pass

details = iter([
    {
        "job_id": "101",
        "title": "First Engineer",
        "company": "First Co",
        "location": "Remote",
        "description": "Stale details from the previously selected job. " * 8,
    },
    {
        "job_id": "202",
        "title": "Second Engineer",
        "company": "Second Co",
        "location": "Remote",
        "description": "Details for the explicitly selected second job. " * 8,
    },
    {
        "job_id": "202",
        "title": "Second Engineer",
        "company": "Second Co",
        "location": "Remote",
        "description": "Details for the explicitly selected second job. " * 8,
    },
    {
        "job_id": "202",
        "title": "Second Engineer",
        "company": "Second Co",
        "location": "Remote",
        "description": "Details for the explicitly selected second job. " * 8,
    },
])
processed = []
with patch.object(linkedin_assisted, "is_linkedin_challenge", return_value=False):
    with patch.object(linkedin_assisted, "extract_current_job", side_effect=lambda _page: next(details)):
        with patch.object(linkedin_assisted, "add_or_update_job", return_value=True):
            with patch.object(linkedin_assisted, "save_jobs"):
                with patch.object(builtins, "input", side_effect=AssertionError("unexpected prompt")):
                    result = linkedin_assisted.capture_current_job(
                        FakePage(),
                        {},
                        on_job_captured=lambda job, _cancel: processed.append(job["job_id"]),
                        expected_job_id="202",
                    )

assert result["job_id"] == "202"
assert processed == ["202"]
print("Selected-job regression test passed; clicked job IDs trigger automatic processing after details stabilize.")

from linkedin_resume_agent.matcher import analyze_job_alignment, tailor_resume
from linkedin_resume_agent.llm_analysis import (
    GenerationCancelled,
    _create_completion_with_json_retry,
    _fallback_models,
    _llm_settings,
    _priority_jd_keywords,
    _reasoning_options,
    tailor_experience_with_llm,
    tailor_summary_with_llm,
)
with patch.dict(
    "os.environ",
    {"GEMINI_API_KEY": "test-key"},
    clear=True,
):
    assert _llm_settings() == (
        "gemini",
        "test-key",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "gemini-3.5-flash-lite",
    )
with patch.dict(
    "os.environ",
    {
        "LLM_PROVIDER": "groq",
        "GROQ_API_KEY": "test-key",
        "GROQ_MODEL": "openai/gpt-oss-20b",
    },
    clear=True,
):
    assert _llm_settings() == (
        "groq",
        "test-key",
        "https://api.groq.com/openai/v1",
        "openai/gpt-oss-20b",
    )
print("LLM provider selection test passed; direct Gemini is default and Groq remains opt-in.")
with patch.dict(
    "os.environ",
    {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "test-key"},
    clear=True,
):
    assert _llm_settings() == (
        "gemini",
        "test-key",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "gemini-3.5-flash-lite",
    )
    assert _reasoning_options("gemini", "gemini-3.5-flash-lite") == {
        "reasoning_effort": "low"
    }
with patch.dict(
    "os.environ",
    {
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "test-key",
        "GEMINI_MODEL": "gemini-3.6-flash",
    },
    clear=True,
):
    assert _llm_settings()[3] == "gemini-3.6-flash"
print("Gemini provider test passed; Google API key, model override, endpoint, and low reasoning are configured.")


class TransientModelError(Exception):
    def __init__(self, status_code):
        super().__init__(f"provider returned {status_code}")
        self.status_code = status_code


class GeminiFailoverClient:
    def __init__(self, failed_models):
        self.failed_models = failed_models
        self.requests = []

    def create_completion(self, **params):
        self.requests.append(params)
        if params["model"] in self.failed_models:
            raise TransientModelError(self.failed_models[params["model"]])
        return SimpleNamespace(model=params["model"])


def make_gemini_failover_client(failed_models):
    client = GeminiFailoverClient(failed_models)
    client.chat = SimpleNamespace(
        completions=SimpleNamespace(create=client.create_completion)
    )
    return client


with patch.dict(
    "os.environ",
    {"GEMINI_FALLBACK_MODELS": "gemini-3.6-flash,gemini-3.1-flash-lite"},
    clear=False,
):
    fallback_models = _fallback_models("gemini", "gemini-3.5-flash-lite")
assert fallback_models == ["gemini-3.6-flash", "gemini-3.1-flash-lite"]
failover_client = make_gemini_failover_client({
    "gemini-3.5-flash-lite": 429,
    "gemini-3.6-flash": 503,
})
failover_result = _create_completion_with_json_retry(
    failover_client,
    provider="gemini",
    fallback_models=fallback_models,
    model="gemini-3.5-flash-lite",
    messages=[],
    temperature=0.1,
    reasoning_effort="low",
)
assert failover_result.model == "gemini-3.1-flash-lite"
assert [item["model"] for item in failover_client.requests] == [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
]
assert failover_client.requests[-1].get("reasoning_effort") is None
print("Gemini rate-limit failover test passed; transient errors move to the next model.")

cancelled_request_client = make_gemini_failover_client({})
cancelled_request_event = threading.Event()
cancelled_request_event.set()
try:
    _create_completion_with_json_retry(
        cancelled_request_client,
        provider="gemini",
        model="gemini-3.5-flash-lite",
        cancellation_event=cancelled_request_event,
        messages=[],
        temperature=0.1,
    )
except GenerationCancelled:
    pass
else:
    raise AssertionError("Expected a pre-request cancellation")
assert cancelled_request_client.requests == []
print("In-flight generation cancellation test passed; no new model call starts after q.")

exhausted_client = make_gemini_failover_client({
    "gemini-3.5-flash-lite": 429,
    "gemini-3.6-flash": 429,
    "gemini-3.1-flash-lite": 429,
})
try:
    _create_completion_with_json_retry(
        exhausted_client,
        provider="gemini",
        fallback_models=fallback_models,
        model="gemini-3.5-flash-lite",
        messages=[],
        temperature=0.1,
    )
except TransientModelError as exc:
    assert exc.status_code == 429
else:
    raise AssertionError("Expected the final provider rate-limit error to be raised")
assert len(exhausted_client.requests) == 3
print("Gemini failover exhaustion test passed; the final provider error is surfaced.")


resume = {"basics": {"label": "Existing headline"}, "work": [], "skills": []}
targeted = tailor_resume(
    resume,
    {"job_id": "202", "title": "Second Engineer", "company": "Second Co", "description": ""},
    {"score": 0},
)
assert targeted["basics"]["label"] == "Existing headline"
assert targeted["targeting"]["role"] == "Second Engineer"
print("Tailoring regression test passed; resume headline stays unchanged while role remains in metadata.")

alignment = analyze_job_alignment(
    {
        "description": (
            "Lead distributed platform architecture and cloud delivery. "
            "Manage a global sales quota and own quarterly bookings."
        )
    },
    {
        "work": [{
            "company": "Example",
            "position": "Principal Engineer",
            "project": "Distributed Platform",
            "highlights": [
                "Designed distributed platform architecture and delivered cloud services."
            ],
        }],
        "skills": [{"name": "Cloud", "keywords": ["AWS"]}],
    },
)
assert alignment["requirements_reviewed"] == 2, alignment
assert alignment["requirements"][0]["status"] == "supported", alignment
assert alignment["requirements"][1]["status"] == "no_direct_match", alignment
assert alignment["requirements"][1]["evidence"] == [], alignment
print("JD alignment test passed; existing evidence is mapped and unsupported requirements remain gaps.")

experience_resume = {
    "work": [{
        "position": "Principal Engineer",
        "project": "Platform",
        "highlights": [
            "Designed distributed cloud services for the platform.",
            "Reduced deployment time by 30%.",
        ],
    }]
}
with patch.dict("os.environ", {}, clear=False):
    with patch("linkedin_resume_agent.llm_analysis.os.getenv", return_value=""):
        tailored_experience, experience_meta = tailor_experience_with_llm(
            {"title": "Principal Platform Engineer", "description": "Lead platform engineering."},
            experience_resume,
        )
assert tailored_experience == experience_resume
assert experience_meta["used"] is False
print("No-key experience fallback test passed; source facts remain unchanged without manual prompts.")


class FakeCompletion:
    def __init__(self):
        self.choices = [SimpleNamespace(
            message=SimpleNamespace(content=json.dumps({"bullets": [
                {"source_id": "w0b1", "text": "Reduced deployment time by 30%."},
                {"source_id": "w0b0", "text": "Designed distributed cloud services for the platform."},
            ]}))
        )]


class FakeOpenAI:
    client_options = None
    request_options = None

    def __init__(self, **kwargs):
        type(self).client_options = kwargs
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create_completion)
        )

    def create_completion(self, **params):
        type(self).request_options = params
        return FakeCompletion()


FakeOpenAI.client_options = None
FakeOpenAI.request_options = None
with patch.dict("os.environ", {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "test-key"}, clear=False):
    with patch("openai.OpenAI", FakeOpenAI):
        rewritten, rewrite_meta = tailor_experience_with_llm(
            {"title": "Principal Platform Engineer", "description": "Lead platform engineering."},
            experience_resume,
        )
assert rewritten["work"][0]["highlights"] == [
    "Reduced deployment time by 30%.",
    "Designed distributed cloud services for the platform.",
]
assert rewrite_meta["used"] is True
assert FakeOpenAI.client_options["max_retries"] == 0
assert FakeOpenAI.client_options["timeout"] == 90
assert FakeOpenAI.request_options["reasoning_effort"] == "low"
experience_prompt = FakeOpenAI.request_options["messages"][0]["content"]
assert "PRIORITY JD KEYWORDS" in experience_prompt
assert "platform" in experience_prompt.lower()
assert experience_resume["work"][0]["highlights"][0].startswith("Designed")
print("LLM experience test passed; existing bullets can be automatically rephrased/reordered without mutating master data.")

priority_keywords = _priority_jd_keywords({
    "description": "Build agentic AI platforms; build agentic AI systems."
})
assert priority_keywords[:2] == ["agentic", "ai"]
print("Priority keyword test passed; repeated JD terms are surfaced for evidence-aware prompt use.")


class MultiBatchOpenAI:
    call_count = 0
    last_prompt = ""

    def __init__(self, **_kwargs):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create_completion)
        )

    def create_completion(self, **params):
        type(self).call_count += 1
        prompt = params["messages"][0]["content"]
        type(self).last_prompt = prompt
        batch = json.loads(prompt.rsplit("SOURCE EXPERIENCE BULLETS:\n", 1)[1])
        content = json.dumps({
            "bullets": [
                {"source_id": item["source_id"], "text": item["bullet"]}
                for item in batch
            ]
        })
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content=content)
        )])


multi_batch_resume = {
    "work": [{
        "position": "Principal Engineer",
        "project": "Platform",
        "highlights": [f"Implemented platform capability {index}." for index in range(12)],
    }]
}
long_jd = "Core platform engineering requirements. " * 500 + "COMPLETE_JD_TAIL_MARKER"
MultiBatchOpenAI.call_count = 0
with patch.dict("os.environ", {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "test-key"}, clear=False):
    with patch("openai.OpenAI", MultiBatchOpenAI):
        batched_resume, batch_meta = tailor_experience_with_llm(
            {"title": "Principal Platform Engineer", "description": long_jd},
            multi_batch_resume,
        )
assert MultiBatchOpenAI.call_count == 3
assert "COMPLETE_JD_TAIL_MARKER" in MultiBatchOpenAI.last_prompt
assert "3-5 highest-priority responsibilities" in MultiBatchOpenAI.last_prompt
assert "connection is explicit in the first clause" in MultiBatchOpenAI.last_prompt
assert batched_resume["work"][0]["highlights"] == multi_batch_resume["work"][0]["highlights"]
assert batch_meta["used"] is True
assert batch_meta["rewritten_bullets"] == 12
assert batch_meta["batches"] == 3
print("LLM experience batching test passed; all bullets are validated across bounded requests.")


class JsonValidationBatchError(Exception):
    body = {"code": "json_validate_failed"}


class RetrySummaryOpenAI:
    call_count = 0
    last_prompt = ""

    def __init__(self, **_kwargs):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create_completion)
        )

    def create_completion(self, **params):
        type(self).call_count += 1
        type(self).last_prompt = params["messages"][0]["content"]
        if type(self).call_count == 1:
            raise JsonValidationBatchError("Groq rejected generated JSON")
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content=json.dumps({
                "summary": (
                    "Experienced engineer delivering distributed cloud software systems "
                    "for customers and teams, with expertise in architecture, application "
                    "development, platform engineering, reliability, data workflows, and "
                    "technical collaboration across product and engineering groups. "
                    "Focused on building practical solutions, clarifying requirements, "
                    "improving quality, and supporting dependable delivery from design "
                    "through implementation in complex organizational environments."
                )
            }))
        )])


RetrySummaryOpenAI.call_count = 0
with patch.dict("os.environ", {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "test-key"}, clear=False):
    with patch("openai.OpenAI", RetrySummaryOpenAI):
        summary_result = tailor_summary_with_llm(
            {"title": "Principal Engineer", "description": "Build cloud systems."},
            {"basics": {"summary": "Software engineer."}, "work": [], "skills": []},
        )
assert RetrySummaryOpenAI.call_count == 2
assert summary_result["used"] is True
assert "Make the role fit obvious to a recruiter in the first sentence" in RetrySummaryOpenAI.last_prompt
assert "3-5 most important responsibilities" in RetrySummaryOpenAI.last_prompt
print("LLM JSON retry test passed; transient Groq JSON validation errors are retried once.")


class ShortSummaryOpenAI:
    def __init__(self, **_kwargs):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=lambda **_params: SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(
                    content="Architected and delivered a production-grade, multi-agent"
                ))]
            ))
        )


source_summary = (
    "Experienced engineer delivering distributed cloud software systems for "
    "customers and teams through architecture, platform development, and "
    "reliable production services."
)
with patch.dict("os.environ", {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "test-key"}, clear=False):
    with patch("openai.OpenAI", ShortSummaryOpenAI):
        short_summary_result = tailor_summary_with_llm(
            {"title": "Principal Engineer", "description": "Build multi-agent systems."},
            {"basics": {"summary": source_summary}, "work": [], "skills": []},
        )
assert short_summary_result["used"] is False
assert short_summary_result["summary"] == source_summary
assert "shorter than the 50-word minimum" in short_summary_result["reason"]
print("Short-summary regression test passed; incomplete LLM summaries fall back to source evidence.")


class EmptySummaryOpenAI:
    request_options = None

    def __init__(self, **_kwargs):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create_completion)
        )

    def create_completion(self, **params):
        type(self).request_options = params
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content=None),
            finish_reason="stop",
        )])


EmptySummaryOpenAI.request_options = None
with patch.dict("os.environ", {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "test-key"}, clear=False):
    with patch("openai.OpenAI", EmptySummaryOpenAI):
        empty_summary_result = tailor_summary_with_llm(
            {"title": "Principal Engineer", "description": "Build cloud systems."},
            {"basics": {"summary": source_summary}, "work": [], "skills": []},
        )
assert empty_summary_result["used"] is False
assert empty_summary_result["summary"] == source_summary
assert "finish_reason=stop" in empty_summary_result["reason"]
assert EmptySummaryOpenAI.request_options["reasoning_effort"] == "low"
print("Empty-summary regression test passed; GPT-OSS uses low reasoning and preserves evidence fallback.")


class AdaptiveBatchOpenAI(MultiBatchOpenAI):
    def create_completion(self, **params):
        type(self).call_count += 1
        prompt = params["messages"][0]["content"]
        batch = json.loads(prompt.rsplit("SOURCE EXPERIENCE BULLETS:\n", 1)[1])
        if type(self).call_count <= 2 and len(batch) > 1:
            raise JsonValidationBatchError("Groq rejected generated JSON")
        content = json.dumps({
            "bullets": [
                {"source_id": item["source_id"], "text": item["bullet"]}
                for item in batch
            ]
        })
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content=content)
        )])


AdaptiveBatchOpenAI.call_count = 0
with patch.dict("os.environ", {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "test-key"}, clear=False):
    with patch("openai.OpenAI", AdaptiveBatchOpenAI):
        retried_resume, retried_meta = tailor_experience_with_llm(
            {"title": "Principal Platform Engineer", "description": "Build platforms."},
            multi_batch_resume,
        )
assert AdaptiveBatchOpenAI.call_count == 6
assert retried_resume["work"][0]["highlights"] == multi_batch_resume["work"][0]["highlights"]
assert retried_meta["used"] is True
assert retried_meta["rewritten_bullets"] == 12
assert retried_meta["batches"] == 5
print("LLM JSON-validation retry test passed; rejected batches are subdivided and retried.")


class ProposalCompletion:
    def __init__(self):
        self.choices = [SimpleNamespace(message=SimpleNamespace(content=json.dumps({
            "proposals": [
                {
                    "role_index": 0,
                    "responsibility": "Drive operational readiness.",
                    "bullet": "Coordinated operational readiness for platform services.",
                },
                {
                    "role_index": 99,
                    "responsibility": "Invalid role index.",
                    "bullet": "Built imaginary systems.",
                },
            ]
        })))]


class ProposalOpenAI:
    last_prompt = ""

    def __init__(self, **_kwargs):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(
                create=self.create_completion
            )
        )

    def create_completion(self, **params):
        type(self).last_prompt = params["messages"][0]["content"]
        return ProposalCompletion()


with patch.dict("os.environ", {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "test-key"}, clear=False):
    with patch("openai.OpenAI", ProposalOpenAI):
        proposals, proposal_meta = generate_jd_bullet_proposals(
            {
                "title": "Principal Platform Engineer",
                "description": "Drive operational readiness for cloud platforms.",
            },
            experience_resume,
        )
assert len(proposals) == 1
assert proposals[0]["status"] == "ai_generated_user_preapproved"
assert proposals[0]["approved"] is False
assert proposal_meta["used"] is True
assert "Select proposals that close the clearest gaps" in ProposalOpenAI.last_prompt
assert "responsibility explicitly and connect it to the supplied evidence" in ProposalOpenAI.last_prompt
approved = include_preapproved_jd_bullet_proposals(proposals)
assert approved == proposals
assert proposals[0]["approved"] is True
assert proposals[0]["approval_basis"] == "User authorized automatic inclusion"
print("JD proposal test passed; validated Groq proposals are included automatically under user authorization.")
