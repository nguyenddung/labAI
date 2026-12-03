# Lab Requirements — Day 22: LangSmith + Prompt Versioning

## Python Version
Python 3.10–3.13

## Install All Dependencies

```bash
pip install -r requirements.txt
```

## requirements.txt

```
langchain>=1.0.0,<2.0.0
langchain-core>=1.0.0,<2.0.0
langchain-openai>=1.0.0,<2.0.0
langchain-anthropic>=1.0.0,<2.0.0
langchain-google-genai>=3.0.0,<5.0.0
langchain-ollama>=1.0.0,<2.0.0
langchain-community==0.3.31
langchain-text-splitters>=1.0.0,<2.0.0
langsmith>=0.11.0,<0.12.0
openai>=2.0.0,<3.0.0
faiss-cpu>=1.12.0,<2.0.0
ragas==0.4.3
guardrails-ai==0.11.0
click>=8.3.3,<9.0.0
python-dotenv>=1.0.0,<2.0.0
tiktoken>=0.13.0,<1.0.0
datasets>=5.0.1,<6.0.0
numpy>=1.26.0,<3.0.0
```

## Package Purposes

| Package | Used For |
|---------|---------|
| `langchain` | Core LLM framework |
| `langchain-openai` | ChatOpenAI, OpenAIEmbeddings |
| `langchain-anthropic` | ChatAnthropic |
| `langchain-google-genai` | Gemini chat và embeddings |
| `langchain-ollama` | Ollama chat và embeddings local |
| `langchain-community` | FAISS vectorstore integration |
| `langchain-text-splitters` | RecursiveCharacterTextSplitter |
| `langsmith` | LangSmith tracing, Prompt Hub client |
| `openai` | SDK dependency used by `langchain-openai` |
| `faiss-cpu` | Similarity search index |
| `ragas` | RAG evaluation metrics |
| `guardrails-ai` | Output validation framework |
| `click` | CLI dependency pinned above its patched minimum |
| `python-dotenv` | Load `.env` file |
| `tiktoken` | Token counting for text splitters |
| `datasets` | Required by RAGAS internally |
| `numpy` | Averaging RAGAS score lists |

## Important Version Notes

### RAGAS 0.4.x
- Lab dùng compatibility API `evaluate()` và các metric instance từ
  `ragas.metrics` để hỗ trợ thống nhất các LangChain provider. RAGAS 0.4.x đã
  deprecate API này; migration sang `experiment()`/`ragas.metrics.collections`
  là việc nâng cấp riêng, không nên trộn với lần chạy chấm điểm.
- `result[metric_name]` returns a **list** of floats for multiple samples — use `numpy.mean()` to average
- Pass `llm=` and `embeddings=` to the `evaluate()` function, not to metric constructors
- Keep `langchain-community==0.3.31`; RAGAS 0.4.3 imports a compatibility module removed in `langchain-community` 0.4.x

### Guardrails AI 0.11.0
- Supports Python 3.10–3.13
- `click>=8.3.3` and `datasets>=5.0.1` avoid advisories in older dependencies
- Custom validators override `_validate(value, metadata)`
- `on_fail` parameter belongs in the **validator constructor**: `MyValidator(on_fail=OnFailAction.FIX)`
- `Guard.use()` accepts validator **instances**, not classes
- `Guard.validate(text)` is the main entry point

### LangChain 1.x
- Guardrails AI 0.11.x requires `langchain-core` 1.x
- Use `ChatOpenAI(api_key=..., base_url=..., model=...)` for custom endpoints
- Use `OpenAIEmbeddings(api_key=..., base_url=..., model=...)` for custom embedding endpoints

### Security notes for RAGAS 0.4.3
- Upstream hiện chưa có bản vá cho advisory ở multi-modal URL/file processing
  và dependency `diskcache`.
- Lab chỉ dùng text metrics với context local, không dùng multi-modal processor
  hoặc shared `DiskCache`.
- Không đưa URL/path không tin cậy vào metric, không dùng cache directory mà
  người khác có thể ghi, và rà lại dependency khi upstream phát hành bản vá.

## Environment Variables

Copy the provided template, then replace placeholders with your own values:

```bash
cp .env.example .env
```

At minimum, configure LangSmith, `PROVIDER`, `EMBEDDING_PROVIDER`, the selected
provider credentials, and two unique Prompt Hub names. See `.env.example` for
all supported providers.

> ⚠️ **Never commit `.env` to git.** Add it to `.gitignore`.

## Verify Installation

Run the config check from the repository root:
```bash
python src/config.py
```

Expected output:
```
✅ Config OK  |  LLM: OPENAI  |  Embeddings: OPENAI  |  Project: day22-lab
```
