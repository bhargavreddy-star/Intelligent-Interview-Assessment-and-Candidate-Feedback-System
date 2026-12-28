# Mistral 7B QLoRA Fine-Tuning & Export Pipeline

This directory contains the fine-tuning datasets, schema validator, and Google Colab QLoRA + `Q4_K_M` GGUF export notebook for **`mistralai/Mistral-7B-Instruct-v0.3`**.

> **Human Review Notice:** Every record in `dataset/train.jsonl` (129 records) and `dataset/val.jsonl` (28 records) carries `"review_status": "SYNTHETIC_NEEDS_HUMAN_REVIEW"`. Do not treat synthetic records as human-verified until you review them manually.

---

## Files

- `dataset/train.jsonl` — 129 synthetic training examples across all 7 backend tasks (`interview_eval`, `interview_start`, `interview_next`, `topic_weak_areas`, `assessment_generate`, `topic_content`, `course_generate`).
- `dataset/val.jsonl` — 28 synthetic validation examples covering all 7 backend tasks.
- `validate_dataset.py` — Checks JSONL validity, exact schema keys, `course_generate` length (`< 15000` chars) and topic content word counts (`150..200` words), assessment distributions, and MCQ answer-position balance.
- `colab_qlora_mistral.ipynb` — Sequential 15-step Google Colab QLoRA training, validation, FP16 merge, and `Q4_K_M` GGUF export workflow.
- `../Backend/ollama/Modelfile` — Ollama model configuration for `ai-interview-assistant`.

---

## Hardware Expectations

- **Local RTX 3050 (4 GB VRAM) / 16 GB RAM:** Too small for 7B QLoRA training, so training **must** run in Google Colab (T4 15–16 GB VRAM).
- **Colab FP16 Merge Caveat (Step 11):** Merging FP16 weights (~14 GB) on CPU requires ~15–16 GB system RAM. Standard Colab free-tier CPU RAM (~12.7 GB) may run out of RAM during Step 11. Step 10 backs up `final_adapter/` to Google Drive so you can switch to Colab High-RAM or run Steps 11–14 on your 16 GB RAM machine if needed.
- **Local Ollama Runtime (`Q4_K_M` GGUF):** ~4.4 GB quantized file; runs on 4 GB VRAM + 16 GB system RAM via partial GPU/CPU offload in Ollama.

---

## Step-by-Step Instructions

### 1. Validate Locally

```cmd
python fine_tuning\validate_dataset.py
```

### 2. Train & Export GGUF in Google Colab

1. Open [colab_qlora_mistral.ipynb](colab_qlora_mistral.ipynb) in Google Colab and choose **Runtime -> Change runtime type -> T4 GPU**.
2. Accept the license for `mistralai/Mistral-7B-Instruct-v0.3` on Hugging Face and set `HF_TOKEN` in Colab Secrets.
3. Run Cells 1–15 sequentially, uploading `fine_tuning/validate_dataset.py`, `fine_tuning/dataset/train.jsonl`, and `fine_tuning/dataset/val.jsonl` at Step 4.
4. Download `ai-interview-assistant-mistral-q4_k_m.gguf` (via Step 14 or Google Drive).

### 3. Build & Test `ai-interview-assistant` in Windows CMD

Only run these commands **after** copying the exported `ai-interview-assistant-mistral-q4_k_m.gguf` into `Backend\ollama\` (if the GGUF file does not exist yet, Ollama returns `400 Bad Request: invalid model name`):

```cmd
copy "%USERPROFILE%\Downloads\ai-interview-assistant-mistral-q4_k_m.gguf" "Backend\ollama\ai-interview-assistant-mistral-q4_k_m.gguf"
ollama create ai-interview-assistant -f Backend\ollama\Modelfile
ollama list
ollama run ai-interview-assistant "What is HTML?"
```

Test the Ollama `/api/chat` HTTP endpoint directly from Windows CMD:

```cmd
curl http://localhost:11434/api/chat -d "{\"model\":\"ai-interview-assistant\",\"stream\":false,\"messages\":[{\"role\":\"user\",\"content\":\"What is HTML?\"}]}"
```

Then add these lines into `Backend\.env` (do **not** type them as CMD commands; preserve your existing MongoDB, JWT, and email variables):

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=ai-interview-assistant
OLLAMA_TIMEOUT_SECONDS=120
```
