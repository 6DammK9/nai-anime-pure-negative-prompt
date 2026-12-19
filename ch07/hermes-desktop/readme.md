# Install and setup Hermes Desktop for ReVolta #

Use the [PowerShell install script](./cloud-local.ps1) instead of the official oneliner.

Run this line if it is blocked.

```ps1
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process -Force
```

And then add / replace with this config (replace `model`, add `custom_providers`)

```yaml
model:
  default: "Qwen3.8-Flash-Next"
  provider: "custom:revolta"
  base_url: "http://192.168.50.158:8000/v1"
custom_providers:
  - name: revolta
    base_url: http://192.168.50.158:8000/v1
    # key_env: HERMES_CUSTOM_REVOLTA_API_KEY
    model: Qwen3.8-Flash-Next
    api_mode: chat_completion
    models:
      Qwen3.8-Flash-Next: {}
    models_discovered: true
```

It must be `chat_completion`, otherwise image input will screw up. LLM: strict require `detail` which should be optional by default. See [test-image-responses.ps1](./test-image-responses.ps1) for PoC.
