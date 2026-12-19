# Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process -Force

$img  = "cover2.png"
$b64  = [Convert]::ToBase64String([IO.File]::ReadAllBytes($img))
$mime = switch -Regex ($img) { '\.png$' {'image/png'} '\.gif$' {'image/gif'} '\.webp$' {'image/webp'} default {'image/jpeg'} }

@{
  model      = "Qwen3.8-Flash-Next"
  max_tokens = 128
  messages   = @(@{
    role    = "user"
    content = @(
      @{ type = "image_url"; image_url = @{ url = "data:$mime;base64,$b64" } }
      @{ type = "text"; text = "Describe this image in one sentence." }
    )
  })
} | ConvertTo-Json -Depth 10 | Out-File -Encoding ascii body.json

curl.exe -sS http://192.168.50.158:8000/v1/chat/completions -H "Content-Type: application/json" --data "@body.json"
