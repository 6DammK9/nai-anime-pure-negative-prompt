# Lab network — LLM endpoint / Hermes harness / reForge box

Reconstructed 2026-12-24 from session logs (config.yaml `custom_providers:revolta`, `gen_run.py`, `caption_batch.py`, ReVolta README session) and live probes (`/v1/models` on .158, `/internal/ping` 200 on .136).

```mermaid
flowchart LR
    subgraph LAN["Home LAN — 192.168.50.0/24"]
        direction LR

        subgraph H["Hermes harness client — Windows 11 PC · 192.168.50.164 (Wi-Fi 6)"]
            direction TB
            UI["Desktop chat UI"]
            AG["Agent loop<br/>provider custom:revolta<br/>api_mode chat_completion"]
            TL["Tools & batch scripts<br/>gen_run.py · caption_batch.py<br/>patch_captions.py"]
            WK[("Workspace<br/>C:/Users/user/.hermes/workspace-*<br/>picked · pass/fail · captions · tar shards")]
            UI <--> AG
            AG <--> TL
            TL <--> WK
        end

        subgraph L["LLM endpoint — Arch Linux GPU box · 192.168.50.158"]
            direction TB
            VL["vLLM fork ReVolta 0.3.1 in Docker · port 8000<br/>OpenAI-compatible /v1/chat/completions<br/>Qwen3.8-Flash-Next · 512k ctx · NVLink GPUs"]
            DS[("/data/revolta model views<br/>host: WD SN810 drive")]
            VL --- DS
        end

        subgraph S["Image generation machine — Windows GPU box · 192.168.50.136"]
            direction TB
            RF["stable-diffusion-webui-reForge · port 7860<br/>launched with --api<br/>POST /sdapi/v1/txt2img · AstolfoRF ckpt"]
            OU[("outputs/txt2img-images/<br/>C:/PINKAMENA/NOVELAI/...")]
            RF --- OU
        end
    end

    AG <-->|"HTTP :8000 · JSON chat turns,<br/>base64 image parts, no API key"| VL
    TL <-->|"HTTP :8000 · vision captioning,<br/>JPEG max-side 768, 3–8 workers"| VL
    TL <-->|"HTTP :7860 · txt2img payload,<br/>PNG returned base64-in-JSON"| RF
```

## Notes

- **Star topology through the harness**: every path is client→server HTTP from the PC; .158 (chat + vision) and .136 (SD) never talk to each other — captioning and generation can run simultaneously on the two GPUs.
- **Two consumers of the LLM box**: the agent loop (pinned to `/v1/chat/completions`; the `detail`-required `/v1/responses` path is never used by Hermes for this provider) *and* batch scripts posting directly to the same endpoint — hence the ~4-worker cap mid-conversation.
- **Image data plane**: generated PNGs arrive base64-in-JSON from txt2img and also stay on the SD box under `outputs/`; captions land in the harness workspace, where both streams join (rubric gate, `picked/`).
- PC's other NICs (`172.24.80.1` WSL, `192.168.245.x/28.x` VMware) are host-only NAT, not part of this network.
