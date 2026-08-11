---
name: langfuse
description: Interact with Langfuse and access its documentation. Use when needing to (1) query or modify Langfuse data programmatically via the CLI — traces, prompts, datasets, scores, sessions, and any other API resource, (2) look up Langfuse documentation, concepts, integration guides, or SDK usage, or (3) instrument applications with Langfuse tracing.
---

# Langfuse Skill

This skill helps you use Langfuse effectively across all common workflows: instrumenting applications, migrating prompts, debugging traces, and accessing data programmatically.

## Core Principles

1. **Documentation First**: Always fetch current docs before writing code.
2. **CLI for Data Access**: Use `langfuse-cli` or API when querying/modifying Langfuse data.
3. **Best Practices by Use Case**: Check `references/instrumentation.md` for guidelines.
4. **Use latest Langfuse SDK versions**: Ensure decorators like `@observe` and client methods match official SDK contracts.

## Key Tracing Guidelines

| Requirement | Check | Why |
| --- | --- | --- |
| **Model name** | Is the LLM model captured? | Enables model comparison and filtering |
| **Token usage** | Are input/output tokens tracked? | Enables cost calculation and analytics |
| **Descriptive trace names** | Are names clear (`day13-chat`, `run`)? | Makes traces findable in Langfuse UI |
| **Span hierarchy** | Are sub-operations (retriever, generation) nested? | Localizes slow or failing steps |
| **Context metadata** | Are `user_id_hash`, `session_id`, `prompt_version` included? | Enables session-level and prompt-version analytics |
| **Sensitive data masked** | Is PII excluded or sanitized? | Prevents confidential data leakage |
