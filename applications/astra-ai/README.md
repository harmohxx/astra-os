# ASTRA AI

Configure an approved OpenAI-compatible service without committing secrets:

```bash
export ASTRA_AI_ENDPOINT=https://provider.example/v1
export ASTRA_AI_MODEL=approved-model
export ASTRA_AI_API_KEY=operator-supplied-secret
python3 astra_ai.py "Summarize this approved document"
```

The client does not return substitute or hardcoded responses. Output is visibly
marked AI-generated and is not verified evidence. Local-model use is supported
when a llama.cpp-compatible HTTP server exposes the same API shape.
