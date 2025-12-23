# JARVIS — Plotty Factory (Ollama + Workflows) ✅

Sistema end-to-end per generare libri (es. **Test Preparation KDP**) a partire da un file **RUFUS.md** compilato, usando:
- **Ollama** (LLM locale)
- **Workflow orchestrato** (ingest → template → toc → chapters → QA → export)
- **Memory MVP** (KB persistente: rules + manuali + esempi) con retrieval per task
- Export finale in **Markdown + DOCX + PDF**

---

## 1) Prerequisiti

### Software
- Python **>= 3.11**
- `uv` installato
- **Ollama** installato e funzionante

### Struttura progetto (attesa)
Repo con layout `src/` e package `factory`:

```
jarvis/
├─ main.py
├─ pyproject.toml
├─ configs/
├─ kb/
├─ data/
├─ runs/
└─ src/
   └─ factory/
      ├─ agents/
      ├─ workflows/
      ├─ render/
      ├─ memory/
      ├─ core/
      └─ prompts/
```

---

## 2) Avvio Ollama + download modelli

### 2.1 Avvia Ollama
Su macOS:
- apri l’app **Ollama** (deve restare attiva)

Verifica che risponda:
```bash
curl http://localhost:11434/api/tags
```

Se preferisci via CLI (se disponibile):
```bash
ollama serve
```

### 2.2 Scarica (pull) i modelli
Scegli **2 modelli**: uno “writer” e uno “reviewer” (anche lo stesso va bene).

Opzione consigliata:
```bash
ollama pull qwen2.5:14b
ollama pull qwen2.5:7b
```

Verifica:
```bash
ollama list
```

Test rapido:
```bash
ollama run qwen2.5:7b "Say: Ollama is working."
```

---

## 3) Setup Python (uv) + install editable

Dalla root del progetto:

```bash
cd /percorso/del/tuo/jarvis
uv venv
source .venv/bin/activate
uv pip install -e .
```

Test import (deve stampare `OK`):
```bash
python -c "from factory.agents.orchestrator import run_end_to_end; print('OK')"
```

---

## 4) Configurazione (configs/)

### 4.1 `configs/models.yaml` (esempio minimo)
> IMPORTANTE: i nomi modello devono combaciare con `ollama list`.

```yaml
ollama:
  host: "http://localhost:11434"

routing:
  tasks:
    fill_template: "writer"
    write_chapter: "writer"
    qa_review: "reviewer"

models:
  writer:
    name: "qwen2.5:14b"
    temperature: 0.7
    top_p: 0.9
  reviewer:
    name: "qwen2.5:7b"
    temperature: 0.2
    top_p: 0.9
```

### 4.2 `configs/generation.yaml` (smoke + output)
```yaml
debug:
  smoke_mode: true   # ✅ per test veloce (1 capitolo)

book:
  target_words_per_chapter: 1800

output:
  build_docx: true
  build_pdf: true
```

Quando vuoi la run completa:
```yaml
debug:
  smoke_mode: false
```

### 4.3 `configs/prompts.yaml` (minimo + file richiesti)
```yaml
prompts:
  system: "prompts/system/jarvis_system.txt"
  fill_template: "prompts/workflows/fill_template.txt"
  build_toc: "prompts/workflows/build_toc.txt"
  write_chapter: "prompts/workflows/write_chapter.txt"

  reviewer: "prompts/agents/reviewer.txt"
  qa_rewrite: "prompts/workflows/qa_review.txt"

  # file extra richiesti (hard-check in orchestrator)
  compliance_system: "prompts/system/compliance_system.txt"
  compliance_agent: "prompts/agents/compliance.txt"
  orchestrator_agent: "prompts/agents/orchestrator.txt"
  write_practice_tests: "prompts/workflows/write_practice_tests.txt"
  build_listing: "prompts/workflows/build_listing.txt"
```

### 4.4 `configs/qa.yaml`
Definisce: regole QA locali + dedup + numero iterazioni reviewer.
(già presente nel progetto)

---

## 5) File richiesti (prompt paths ESATTI)

Devono esistere ESATTAMENTE in:

- `src/factory/prompts/system/compliance_system.txt`
- `src/factory/prompts/workflows/write_practice_tests.txt`
- `src/factory/prompts/workflows/build_listing.txt`
- `src/factory/prompts/agents/orchestrator.txt`
- `src/factory/prompts/agents/compliance.txt`

Se uno manca, `orchestrator.py` fallisce subito (voluto).

---

## 6) Input: RUFUS.md

Puoi:
- mettere un RUFUS compilato in `data/inputs/RUFUS.md`
oppure
- passarlo via CLI con `--rufus /path/...`

Esempio:
```bash
cp /path/del/tuo/RUFUS.md ./data/inputs/RUFUS.md
```

---

## 7) Run end-to-end (Smoke Test)

### 7.1 Comando smoke (1 capitolo)
```bash
python main.py run --project-root . --rufus ./data/inputs/RUFUS.md --run-id v1_smoke_001
```

Esempi run-id “puliti”:
- `v1_smoke_shsat_001`
- `v1_smoke_police_001`
- `v1_full_shsat_2025_12_14`
- `v1_full_police_2025_12_14`

### 7.2 Dove trovi gli output
Dopo la run:

```
runs/<run-id>/
├─ lock/                         # snapshot input/config
├─ state/run_manifest.json       # manifest progress
├─ artifacts/
│  ├─ intermediate/
│  │  ├─ rufus.json
│  │  ├─ filled_template.md
│  │  └─ toc.lock.md
│  ├─ manuscript/
│  │  ├─ chapters/*.md
│  │  └─ book.md
│  └─ final/
│     ├─ book.linted.md
│     ├─ book.docx
│     └─ book.pdf
└─ logs/run.log
```

Controlli rapidi:
```bash
ls -R runs/v1_smoke_001/artifacts
tail -n 80 runs/v1_smoke_001/logs/run.log
```

---

## 8) Run completa (tutto il libro)

1) Disattiva smoke mode:
```yaml
debug:
  smoke_mode: false
```

2) Lancia:
```bash
python main.py run --project-root . --rufus ./data/inputs/RUFUS.md --run-id v1_full_001
```

---

## 9) Smoke test “1 minuto” (verifica wiring senza macinare ore)

1) Import check:
```bash
python -c "from factory.agents.orchestrator import run_end_to_end; print('OK import orchestrator')"
```

2) Run smoke:
```bash
python main.py run --project-root . --rufus ./data/inputs/RUFUS.md --run-id v1_smoke_001
```

3) Verifica file chiave:
- `runs/v1_smoke_001/artifacts/intermediate/rufus.json`
- `runs/v1_smoke_001/artifacts/intermediate/filled_template.md`
- `runs/v1_smoke_001/artifacts/intermediate/toc.lock.md`
- `runs/v1_smoke_001/artifacts/manuscript/book.md`
- `runs/v1_smoke_001/artifacts/final/book.docx`
- `runs/v1_smoke_001/artifacts/final/book.pdf`

---

## 10) Troubleshooting

### PyCharm: “Unresolved reference 'factory'”
- click destro su `jarvis/src` → **Mark Directory as → Sources Root**
- assicurati di aver fatto:
```bash
uv pip install -e .
```

### Ollama non risponde
- verifica:
```bash
curl http://localhost:11434/api/tags
```
- se non risponde: apri l’app Ollama oppure `ollama serve`

### Modello non trovato
- verifica:
```bash
ollama list
```
- il nome in `configs/models.yaml` deve essere IDENTICO (es. `qwen2.5:14b`)

---

## 11) Note operative

- **Memory MVP** usa `data/cache/memory.sqlite3`
- Retrieval per task usa KB in:
  - `kb/rules/` (Instructions + PlottyBot Manual estratti in txt)
  - `kb/examples/` (es. PoliceOfficer.md)
  - `kb/templates/` (TEMPLATE.md)

---

## 12) Licenza / Uso
Questo repo è pensato per generare contenuti originali.
Non generare o riprodurre item ufficiali d’esame reali.
