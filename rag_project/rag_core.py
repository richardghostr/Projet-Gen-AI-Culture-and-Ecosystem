"""Load the RAG pipeline from grounded_assistant.ipynb, without copying it.

The notebook stays the single source of truth. This module reads its code cells
from section 3 ("Environment and configuration") to section 15 ("The assistant"),
and executes only what the pipeline needs:

- every import, function and class definition, and every assignment
  (configuration, Ollama client, corpus, chunks, embedding index, prompt...);
- the explicit model check `require_models(...)`;
- in section 15, only the function definitions (`ask`, `show`): the demo
  scenarios that call the model on dev questions are skipped.

Top-level expressions used for display in the notebook (prints, tables,
example retrievals) are skipped. Sections 16+ (tests, evaluation) are never run.

Usage:
    from rag_core import load_pipeline
    rag = load_pipeline()
    response, trace = rag.ask("What is the price of the AP-60 pump?")
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
import types
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent
NOTEBOOK = PROJECT_DIR / "grounded_assistant.ipynb"
FIRST_SECTION, LAST_SECTION = 3, 15
# The configuration frozen on the dev questions (§17.7). Checked against the notebook below.
FINAL_CFG_LINE = "FINAL_CFG = replace(CFG, top_k=8)"
REQUIRED = ("CFG", "client", "INDEX", "CHUNKS", "DOCS", "ask", "AssistantResponse", "Trace")


def _section_code_cells(nb: dict) -> list[tuple[int, str]]:
    """(section number, source) for every code cell of sections FIRST..LAST."""
    cells, section = [], None
    for cell in nb["cells"]:
        source = "".join(cell["source"])
        if cell["cell_type"] == "markdown":
            match = re.search(r"^## (\d+)\.", source, re.M)
            if match:
                section = int(match.group(1))
        elif section is not None and FIRST_SECTION <= section <= LAST_SECTION:
            cells.append((section, source))
    return cells


def _keep(node: ast.stmt, section: int) -> bool:
    """Decide which top-level statements of a notebook cell the app needs."""
    if section == LAST_SECTION:
        return isinstance(node, (ast.FunctionDef, ast.Import, ast.ImportFrom))
    if isinstance(node, ast.Expr):
        call = node.value
        # keep the model check; drop prints, tables and example queries
        return isinstance(call, ast.Call) and getattr(call.func, "id", "") == "require_models"
    return True


@dataclass
class Pipeline:
    ns: dict[str, Any]
    cfg: Any

    def ask(self, question: str):
        """Same call as the notebook's evaluation: returns (AssistantResponse, Trace)."""
        return self.ns["ask"](question, client=self.ns["client"], index=self.ns["INDEX"], cfg=self.cfg)

    @property
    def chunk_text(self) -> dict[str, str]:
        return {c.chunk_id: c.text for c in self.ns["CHUNKS"]}


def load_pipeline(notebook: Path = NOTEBOOK) -> Pipeline:
    nb = json.loads(notebook.read_text(encoding="utf-8"))
    all_code = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    if FINAL_CFG_LINE not in all_code:
        raise RuntimeError(f"The notebook no longer contains '{FINAL_CFG_LINE}': update FINAL_CFG_LINE in rag_core.py.")

    cells = _section_code_cells(nb)
    if not cells:
        raise RuntimeError(f"No code cells found in sections {FIRST_SECTION}-{LAST_SECTION} of {notebook.name}.")

    # The notebook resolves its paths from the current folder (PROJECT_DIR = Path.cwd()).
    previous_cwd = Path.cwd()
    os.chdir(PROJECT_DIR)
    # A real module, so that dataclasses and Pydantic can resolve the notebook's annotations.
    module = types.ModuleType("rag_notebook")
    sys.modules[module.__name__] = module
    ns: dict[str, Any] = module.__dict__
    try:
        for section, source in cells:
            tree = ast.parse(source)
            tree.body = [node for node in tree.body if _keep(node, section)]
            exec(compile(tree, f"{notebook.name} §{section}", "exec", dont_inherit=True), ns)
    finally:
        os.chdir(previous_cwd)

    missing = [name for name in REQUIRED if name not in ns]
    if missing:
        raise RuntimeError(f"The notebook no longer defines {missing}: the app cannot run.")
    return Pipeline(ns=ns, cfg=replace(ns["CFG"], top_k=8))


if __name__ == "__main__":
    rag = load_pipeline()
    print(f"{len(rag.ns['DOCS'])} documents, {len(rag.ns['CHUNKS'])} chunks, "
          f"index source={rag.ns['INDEX'].source}, model={rag.cfg.llm_model}, top_k={rag.cfg.top_k}")
    response, trace = rag.ask("What is the price of the AP-60 pump?")
    print(json.dumps(response.model_dump(), indent=2, ensure_ascii=False))
