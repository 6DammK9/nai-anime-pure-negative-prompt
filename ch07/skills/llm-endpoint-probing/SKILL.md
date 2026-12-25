---
name: llm-endpoint-probing
description: Use when probing a self-hosted OpenAI-compatible LLM API.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [vllm, openai-api, responses-api, debugging, self-hosted]
    related_skills: [hermes-agent]
---

# Probing OpenAI-compatible LLM endpoints

## When to Use

Sending or debugging raw HTTP requests against a self-hosted inference server
(vLLM and forks): health/discovery probes, converting payloads between the
Chat Completions and Responses wire formats, and decoding schema validation
errors — e.g. turning a working chat-completions image-description script into
its `/v1/responses` equivalent.

## Procedure

1. **Recon before payloads**: `curl <base>/v1/models` and `curl <base>/version`.
   Custom forks report bogus version strings — trust observed endpoint behavior,
   never the version number or the upstream OpenAI schema.
2. **Iterate schema questions on minimal probes**: text-only string `input` / a
   plain `messages` call first, then a few-hundred-byte test image. Build the
   JSON with `json.dumps` (Python) or `ConvertTo-Json` (PowerShell) in a script,
   never by hand-editing giant files.
3. **Send with the body and the response both in files**:
   `curl -sS <url> -H "Content-Type: application/json" --data @body.json -o out.json -w '%{http_code}'`
   then parse `out.json`. Never let an experimental response hit stdout (see pitfalls).
4. On HTTP 400, decode the validation error (below), fix one field, re-probe.
5. Only after the schema passes, run the real production payload as final verification.

## Chat Completions → Responses API translation

| chat/completions | responses |
|---|---|
| `POST /v1/chat/completions` | `POST /v1/responses` |
| `messages` | `input` (also accepts a plain string for text-only) |
| `max_tokens` | `max_output_tokens` |
| `{"type":"text","text":…}` | `{"type":"input_text","text":…}` |
| `{"type":"image_url","image_url":{"url":"data:…"}}` | `{"type":"input_image","image_url":"data:…","detail":"auto"}` — URL is a **plain string**, not the nested object |
| answer at `.choices[0].message.content` | answer at `.output[].content[]` where `type=="output_text"` → `.text` |

## Decoding pydantic union validation errors

- **Never cat/echo the error body.** Pydantic echoes the full request payload
  for every union member it tried, so one base64 image multiplies into hundreds
  of MB and can blow the terminal capture window and the command timeout.
  Redirect to a file, then regex-extract: for each
  `{'type': …, 'loc': (…), 'msg': …}` entry strip the giant union-name string
  out of the loc, keep the last few loc elements, and group by
  (type, msg, tail) in a Counter.
- `Field required` entries whose loc tail is `('<ModelName>','<field>')` name
  exactly which fields the build's schema demands. A spec-correct payload can
  still be rejected because a fork made an upstream-optional field **required**
  (confirmed example: `ResponseInputImageParam` requiring `detail` on
  `/v1/responses`). Add the named field and re-probe — don't conclude the
  endpoint doesn't support images.

## Pitfalls

- Keep large base64 payloads out of both argv and stdout: `--data @file` in,
  `-o file` out. Failures are loudest exactly when payloads are biggest.
- PowerShell `ConvertTo-Json` serializes a single-element array held as a
  hashtable *value* as a real JSON list (verified end-to-end); the classic
  unwrap bug only bites pipeline input — no `-AsArray` gymnastics needed in
  this pattern.

## User's lab server (current setup)

vLLM fork "revolta" at `http://192.168.50.158:8000/v1`, model
`Qwen3.8-Flash-Next` (512k ctx); `/version` reports 0.3.1. Requires `detail` on
Responses-API image parts (see pitfall above); `/v1/chat/completions` behaves
to spec. Hermes talks to it as `custom:revolta` with
`api_mode: chat_completion`, so agent traffic never touches `/v1/responses` —
see the hermes-agent skill's "Providers & Model Aliases" reference,
§ Wire protocol.
