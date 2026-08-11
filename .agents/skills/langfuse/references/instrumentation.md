# Langfuse Tracing Best Practices

## Baseline Requirements

1. **Observe Decorator & Observation Types**:
   - Use `@observe()` for top-level agent execution or generation functions.
   - Set `as_type="generation"` for LLM generation spans or `as_type="trace"` for root request traces.
2. **Metadata & Session Tracking**:
   - Capture `user_id` (hashed or anonymized for PII compliance).
   - Capture `session_id` for multi-turn chat analysis.
   - Attach `tags` for environment, feature, and model.
3. **Prompt Versioning Tracking**:
   - Record `prompt_name`, `prompt_label`, `prompt_version`, and `prompt_source` in trace and generation metadata.
4. **Token Usage & Cost Details**:
   - Track `prompt_tokens` (input) and `completion_tokens` (output).
   - Pass `cost_details` or estimate USD cost.
5. **PII Protection**:
   - Redact raw email, phone number, national ID, and credit card numbers before logging or creating previews.
