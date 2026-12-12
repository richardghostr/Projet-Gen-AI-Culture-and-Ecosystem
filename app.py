"""Chat interface for the grounded assistant (local only).

Run from any folder, with Ollama running and the project venv active:
    python app.py
then open http://127.0.0.1:7860 (the browser opens by itself).

The app does not contain any RAG logic: it loads the pipeline of
grounded_assistant.ipynb through rag_core.py and calls the notebook's `ask()`
with the frozen test configuration (qwen2.5:3b, top_k = 8).
"""
from __future__ import annotations

import html
import json
import os
import sys

# Local only: no usage statistics, no Hub calls. Set before importing gradio.
os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
os.environ["HF_HUB_OFFLINE"] = "1"

import gradio as gr  # noqa: E402
import httpx  # noqa: E402

from rag_core import load_pipeline  # noqa: E402

HOST, PORT = "127.0.0.1", 7860

BADGES = {
    "high": ("ok", "✅ Answered from the documents", "confidence: high"),
    "low": ("warn", "⚠️ Not fully supported by the documents", "confidence: low"),
    "none": ("no", "⛔ No answer", "confidence: none"),
}

EXAMPLES = [
    "What is the price of the AP-60 pump?",
    "How long is the DL-10 controller covered by the warranty?",
    "What must be done before maintenance work on a pump?",
    "What is the capital of Australia?",
]

CSS = """
.badge {display:inline-block; padding:2px 10px; border-radius:999px; font-size:0.85em; font-weight:600; margin-bottom:6px}
.badge.ok   {background:#e3f4e8; color:#1d6b35}
.badge.warn {background:#fdf1d8; color:#8a5a00}
.badge.no   {background:#ececec; color:#444}
.badge.err  {background:#fbe2e2; color:#9b1c1c}
.muted {color:#777; font-size:0.85em}
footer {display:none !important}
"""


def _md(text: str) -> str:
    """Escape corpus or model text so it is displayed, never interpreted as HTML."""
    return html.escape(text, quote=False)


def format_answer(response, trace) -> list[dict]:
    """Turn (AssistantResponse, Trace) into chat messages: answer, sources, audit details."""
    kind, label, conf = BADGES[response.confidence]
    if trace.gate_refusal:
        label = "⛔ Refused before calling the model (out of corpus)"
    header = f'<span class="badge {kind}">{label}</span> <span class="muted">{conf} · {trace.latency_s:.1f} s</span>'
    messages = [{"role": "assistant", "content": f"{header}\n\n{_md(response.answer)}"}]

    if response.sources:
        body = "\n\n".join(f"**{_md(s.document)}**\n> {_md(s.passage).replace(chr(10), chr(10) + '> ')}"
                           for s in response.sources)
        messages.append({"role": "assistant", "content": body,
                         "metadata": {"title": f"📄 Sources ({len(response.sources)}), verbatim from the corpus",
                                      "status": "done"}})

    lines = []
    if trace.retrieved:
        lines.append("**Retrieved passages** (cosine similarity)\n")
        lines.append("| # | passage | score |\n|---|---|---|")
        lines += [f"| {i} | `{cid}` | {score:.3f} |" for i, (cid, score) in enumerate(trace.retrieved, 1)]
    checks = {
        "citations proposed by the model": trace.proposed_citations or None,
        "citations rejected": trace.rejected_citations,
        "figures not found in cited passages": trace.unsupported_numbers,
        "adjustments": trace.adjustments,
        "errors": trace.errors,
    }
    shown = [f"- {name}: {_md(json.dumps(value, ensure_ascii=False))}" for name, value in checks.items() if value]
    if shown:
        lines.append("\n**Verification**\n")
        lines += shown
    lines.append("\n**Returned object** (`AssistantResponse`)\n")
    lines.append("```json\n" + json.dumps(response.model_dump(), indent=2, ensure_ascii=False) + "\n```")
    messages.append({"role": "assistant", "content": "\n".join(lines),
                     "metadata": {"title": "🔍 Retrieval and checks", "status": "done"}})
    return messages


def build_app(rag) -> gr.Blocks:
    cfg = rag.cfg

    def respond(message: str, history: list[dict]):
        history = (history or []) + [{"role": "user", "content": _md(message)}]
        yield "", history + [{"role": "assistant", "content": '<span class="muted">Searching the documents…</span>'}]
        try:
            response, trace = rag.ask(message)
        except (RuntimeError, OSError, httpx.HTTPError) as exc:  # e.g. Ollama stopped: show it, never hide it
            error = (f'<span class="badge err">❌ Error</span>\n\n{_md(str(exc))}\n\n'
                     "No answer was produced. Check that Ollama is running, then ask again.")
            yield "", history + [{"role": "assistant", "content": error}]
            return
        yield "", history + format_answer(response, trace)

    with gr.Blocks(title="Grounded assistant (local)") as demo:
        gr.Markdown(
            "## Grounded assistant: Aldervale Pump Systems documents\n"
            f"Runs **locally** with Ollama (`{cfg.embed_model}` + `{cfg.llm_model}`, top-k = {cfg.top_k}). "
            "Answers come only from the corpus, with verified sources, or the assistant says it cannot answer.\n\n"
            '<span class="muted">Each question is answered on its own: the conversation is shown, '
            "but earlier messages are not sent to the model. Ask complete questions "
            "(\"What is the price of the AP-60?\", not \"and its price?\").</span>"
        )
        chat = gr.Chatbot(height=560, feedback_options=None, sanitize_html=True, label="Conversation",
                          buttons=["copy"],  # no "share" button: it would upload the chat to Hugging Face
                          placeholder="Ask a question about the company's products, prices, warranty or procedures.")
        with gr.Row():
            box = gr.Textbox(placeholder="Type a question and press Enter", show_label=False, scale=8,
                             max_lines=4, autofocus=True)
            send = gr.Button("Send", variant="primary", scale=1)
        with gr.Row():
            gr.Examples(EXAMPLES, inputs=box, label="Examples")
            clear = gr.Button("Clear conversation", variant="secondary", size="sm")

        box.submit(respond, [box, chat], [box, chat])
        send.click(respond, [box, chat], [box, chat])
        clear.click(lambda: ("", []), None, [box, chat])
    return demo


def main() -> None:
    print("Loading the pipeline from grounded_assistant.ipynb (Ollama, corpus, index)…")
    try:
        rag = load_pipeline()
    except Exception as exc:  # stop with an explicit message: no degraded mode
        print(f"\nCannot start the assistant: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"Ready: {len(rag.ns['DOCS'])} documents, {len(rag.ns['CHUNKS'])} chunks, "
          f"model {rag.cfg.llm_model}, top_k={rag.cfg.top_k}.")
    theme = gr.themes.Soft(primary_hue="blue", font=["system-ui", "Segoe UI", "sans-serif"],
                           font_mono=["ui-monospace", "Consolas", "monospace"])
    build_app(rag).queue(default_concurrency_limit=1).launch(
        server_name=HOST, server_port=PORT, share=False, inbrowser="--no-browser" not in sys.argv, theme=theme, css=CSS)


if __name__ == "__main__":
    main()
