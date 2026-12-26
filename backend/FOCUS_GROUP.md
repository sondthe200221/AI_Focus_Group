# Focus Group simulation

The existing simulation runner and all three OASIS scripts now divide the
effective round count into three consecutive, approximately equal stages:

1. First impressions of the product concept.
2. Debate about core features and trade-offs.
3. Price evaluation and a buy / not-buy / conditional-buy decision.

Structured product briefs generate 12 synthetic personas with Gemini, then
adapt them to OASIS profiles. The three-stage schedule is 12 rounds for 12
personas, preserving at least 144 participant statements per room. Other
10–15 persona counts keep at least the same statement budget. The old
72-hour social media schedule is used only for legacy, unstructured inputs.

The product form may include up to three market reports (PDF text, TXT or
Markdown) with a declared title, publisher, market and optional publication
date. Their extracted text is stored per project and capped at 30,000 total
characters; each file is limited to 5 MB and all market files to 10 MB.
Gemini receives these reports during initial persona generation and must return
per-persona citations to exact source excerpts plus explicit assumptions.
The source metadata and citations are saved in the simulation configuration
and report data quality so users can inspect which persona traits were grounded.
Declared source metadata and report claims are not independently verified.
The report's simulation metrics still come from agent dialogue. The local
discussion model receives persona profiles and the original product brief;
reports are not repeatedly inserted into every local model turn. Without
market reports the brief-only route continues to work. No ML model is trained
from these uploads.
At least three rounds are required, including when using `--max-rounds`.
Participants take sequential turns each round, with the first speaker
rotating. The product brief is stored in agent memory once; each turn reads a
bounded set of real room posts and publishes one statement through OASIS.
OASIS databases, IPC and optional Zep memory updates remain in use.

## Local model

Set these in the existing project `.env` (or process environment):

```dotenv
LOCAL_LLM_BASE_URL=http://localhost:11434/v1
LOCAL_LLM_MODEL_NAME=qwen2.5:3b
LOCAL_LLM_API_KEY=ollama
```

Only the URL is required. The model defaults to `qwen2.5:3b`; `ollama` is a
placeholder credential for the local OpenAI-compatible endpoint. A bare server
URL is normalized to `/v1`. No fallback to `LLM_*` or `LLM_BOOST_*` is allowed.
The configured endpoint must be your local Ollama instance. Discussion uses
plain local responses followed by OASIS post actions, and logs model and post
latency for each turn. This change does not start Ollama or download a model.
Persona generation and report aggregation use the cloud LLM configuration.
Optional Zep services are separate from the local discussion model.

## Brief

The four-field home form uploads a JSON product brief. Preparation reads its
`product_description`, `target_customers` and `proposed_price`, calls
`PersonaService`, and creates matching OASIS profiles and agent configuration.
For legacy configurations, `simulation_requirement` remains the fallback.
Missing prices produce conditional decisions rather than invented prices.

## Verification

```sh
python -m unittest discover -s tests -p test_focus_group_runtime.py -v
```

These tests use fake models and OASIS participants; a live run still requires
the project's dependencies, prepared profiles, and a running local model.

## JSON reports

`ReportAgent.generate_report()` reads every row of each available platform's
SQLite `trace` table (including interviews). If a platform has no database, it
reads that platform's `actions.jsonl`; legacy logs cover platforms without either
source. Database and JSONL copies of the same platform are not counted twice.
Damaged logs fail report generation rather than silently dropping records.
The complete transcript is saved locally. Participant-authored posts and
follow-up interviews are sent to Gemini without sampling; internal discussion
interviews are excluded because the same words are already in the published
posts. If the provider's context limit is exceeded, generation fails explicitly.

The existing report API returns the analysis in `data.json_report`. Each report
folder also contains `focus_group_report.json` and a `transcript.jsonl` snapshot
for checking evidence. Existing Markdown and section endpoints remain available.

Set `LLM_BASE_URL` to your Gemini OpenAI-compatible endpoint, `LLM_API_KEY` to its
credential, and `LLM_MODEL_NAME` to an available Gemini model. Reporting rejects
non-Gemini model names and never uses `LOCAL_LLM_*`. No separate Zep search or
new agent interview is needed to aggregate the report.

JSON fields:

- `nps`: score, promoters/passives/detractors percentages and counts, respondent
  coverage, missing/conflicting ratings, and evidence. Percentages use only
  participants with explicit 0–10 recommendation scores; NPS is promoters minus
  detractors. Missing scores yield `null`, not sentiment-based estimates.
- `price_sensitivity`: qualitative summary and evidence-backed findings, with
  original price/currency context; no invented elasticity or optimal price.
  `acceptable_prices` contains explicit maximum amounts with currency, billing
  unit, persona, room and source quote. The result UI compares these separately
  by currency/unit/room. Older reports without this field show an empty state;
  regenerate them to extract numeric prices if the transcript contains them.
- `top_liked_features` and `top_purchase_barriers`: up to three items ranked by
  distinct supporting persona IDs, with quotes and source record IDs. Fewer
  than three are returned if the discussion does not support three items.
- `data_quality`: provenance, transcript coverage and synthetic-data limitations.

The last discussion stage now asks for an explicit `NPS: X/10` recommendation
score in future runs. Older logs without that question may have no NPS data.
The same persona ID across parallel rooms counts once. Its latest rating within
each room is used; conflicting final ratings across rooms are excluded and
reported explicitly. These metrics describe simulated personas, not a real
representative customer survey.

Offline report tests:

```sh
python -m unittest discover -s tests -p test_focus_group_report.py -v
```

## Product form and result charts

The home form takes product name, detailed description, expected price in VND
per product, and target customers. It packages the brief as a text document for
the existing graph upload flow and includes the same fields in the simulation
requirement. Product name becomes the project name; no manual file upload is
required. Existing graph, simulation and report endpoints are reused.

The report page reads `json_report` directly, displays the NPS distribution and
maximum acceptable price bars with source quotes, and retains legacy Markdown
reports. A missing NPS value is never displayed as zero. Generation failures and
loading errors are shown explicitly.

Frontend verification: `npm test` and `npm run build` from `frontend/`.
# Đánh giá hệ thống bằng khảo sát thật

Trang `/evaluation` đối chiếu các báo cáo Focus Group hoàn tất với kết quả khảo sát khách hàng thật. Dữ liệu khảo sát được lưu riêng tại `backend/uploads/evaluations/<report_id>.json`, không sửa báo cáo mô phỏng. Mỗi bản đối chứng ghi số người trả lời, nguồn/ngày khảo sát và các kết quả có sẵn; trường chưa khảo sát để `null`.

Trang tính sai số tuyệt đối NPS, sai số giá trung vị khi chọn cùng tiền tệ/đơn vị/phòng thảo luận, và Precision@3/Recall@3 cho tên tính năng/rào cản. Chỉ số tổng hợp MAE giá hiện giới hạn ở VND/sản phẩm để không trộn các đơn vị. Việc so khớp chủ đề chỉ chuẩn hóa chữ hoa và khoảng trắng; các từ đồng nghĩa cần chuẩn hóa thủ công trong dữ liệu đối chứng. Báo cáo hiện chưa có tỷ lệ ý định mua dạng cấu trúc nên không tính độ chính xác chỉ số đó.
