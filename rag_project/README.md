# Grounded AI Assistant — local, audited RAG

Final project, *Generative AI Culture and Ecosystems* (ESILV A4 DIA). Team: Richard, Oussama, Clément. Deadline: Monday 14 December 2026.

An assistant that answers questions **only** from a fixed corpus, runs **entirely on the laptop** through Ollama (no API key, no cloud call), returns one Pydantic-validated object per question, verifies its own citations, and is evaluated on questions written before any run.

**Entry point: [`grounded_assistant.ipynb`](grounded_assistant.ipynb).** It is delivered with the outputs of a full run.

## Folder structure

```
rag_project/
├── grounded_assistant.ipynb   # the deliverable: pipeline, tests, evaluation, analysis, audit
├── corpus/                    # 31 .md/.txt files (fictional company "Aldervale Pump Systems", with deliberate traps)
├── eval/eval_set.json         # 36 questions: 15 dev + 21 test, reference answers and gold evidence
├── results/                   # CSV files written by the notebook (dev experiments, test results, manual review sheet)
├── requirements.txt           # pinned Python packages
├── DEFENSE_QA.md              # team notes: hard questions and answers (French)
├── app.py                     # optional chat interface (Gradio), local only
├── rag_core.py                # loads the notebook's pipeline for app.py (no copy of the code)
├── requirements-app.txt       # extra packages for app.py
└── cache/                     # embedding cache (created at run time, git-ignored)
```

## Setup (once per machine)

1. Install Ollama from <https://ollama.com/download> and start the app (on Linux: `ollama serve`).
2. Pull the local models:
   ```bash
   ollama pull embeddinggemma
   ollama pull qwen2.5:3b
   ollama pull llama3.2:1b     # only used for the model comparison in §17.5
   ```
3. Create the virtual environment from this folder (Python 3.10+; tested with 3.14):
   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Windows   (macOS/Linux: source .venv/bin/activate)
   pip install -r requirements.txt
   ```
   > **Windows: keep the folder path short.** If the full path of the project is very long (as in a deeply nested `Downloads\…` folder), Windows cannot load the Pillow DLL inside `.venv` (`DLL load failed … filename or extension is too long`), so `matplotlib` and `gradio` fail to import. Move the project to a short path (e.g. `C:\dev\rag_project`) or create the venv at a short path (`python -m venv C:\venvs\rag`) and use that one.
4. Open `grounded_assistant.ipynb` **from the `rag_project/` folder**, select the `.venv` kernel, and run all cells (Restart & Run All).

To run it headless:

```bash
.venv\Scripts\jupyter nbconvert --to notebook --execute grounded_assistant.ipynb --ExecutePreprocessor.timeout=-1 --output executed.ipynb
```

A full run took about 5 minutes (310 s, empty embedding cache) on the reference laptop (RTX 4050 Laptop 6 GB, 15 GB RAM). Expect several times longer on CPU only.

## Chat interface (optional)

A small local chat UI to try the assistant interactively. It reuses the notebook's pipeline as is: `rag_core.py` reads `grounded_assistant.ipynb` and executes the code cells of §3–§15 (configuration, corpus, chunking, index, prompt, Pydantic models, generation, verification, `ask()`), skipping display lines, the demo scenarios, the tests and the evaluation. It then calls `ask()` with the frozen test configuration (`qwen2.5:3b`, k = 8). The notebook is not modified.

```bash
pip install -r requirements-app.txt      # in the same venv, after requirements.txt
python app.py                            # opens http://127.0.0.1:7860
```

Each answer shows a confidence badge (answered / not fully supported / no answer, and refusals before the model call), the sources verbatim from the corpus, and a "Retrieval and checks" panel (retrieved passages and scores, rejected citations, unsupported figures, the returned JSON object).

Limits:
- **Each question is answered on its own.** The conversation is displayed, but earlier messages are not sent to the model: ask complete questions ("What is the price of the AP-60?", not "and its price?"). This keeps the app identical to the evaluated pipeline.
- The server listens on `127.0.0.1` only, with `share=False`, Gradio analytics disabled and no share button. One question is processed at a time.
- If Ollama or a model is missing, the app refuses to start with an explicit message; if Ollama stops during a session, the error is shown in the chat.
- The weaknesses measured in §17–§18 (contradictions, false premises) are the same in the app.

## Reproducibility notes

- All parameters live in `RAGConfig` (§3). Experiments use `dataclasses.replace`, never global edits.
- The embedding cache key hashes the model name and every embedded text, so changing the corpus or the chunking re-indexes automatically. Delete `cache/` to force a full re-index.
- If Ollama is down or a model is missing, the notebook stops with an explicit error. Any non-local host is refused.
- Generation uses temperature 0 and a fixed seed. This is **not** bit-exact on every stack: answers can change slightly between runs or machines. The notebook measures this (§17.6, §17.8): over three test runs, 19 of 21 answers stayed identical and the score stayed 13/21.

## Results (test split, 21 questions, frozen configuration `qwen2.5:3b`, k = 8)

| Metric | Value |
|---|---|
| Behaviour correct | 13/21 |
| Answerable questions answered correctly | 9/11 |
| Correct refusals / flags | 5/10 (T18 flagged `low` but still wrong) |
| Retrieval recall@8 / MRR | 0.97 / 0.92 |
| Citation validity (verified / proposed) | 23/27 |
| Median latency | 1.7 s |

Strengths: exact traceability, fabricated citations rejected, off-topic questions refused, forced prompt injections resisted. Main weakness: contradictions and false premises (0/4 on test). Details in §17 to §20 of the notebook.

## Suggested team split

| Member | Owns | Reviews |
|---|---|---|
| Richard | ingestion, chunking, embeddings, retrieval (§6–§9) | Oussama's part |
| Oussama | prompt, Pydantic models, generation, citation verification (§10–§15) | Clément's part |
| Clément | corpus, evaluation set, tests, evaluation, audit (§5, §16–§19) | Richard's part |

Everyone must be able to explain the whole pipeline: see `DEFENSE_QA.md`.
