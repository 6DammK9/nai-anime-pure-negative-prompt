# Responses API (/v1/responses) equivalent of test-image.ps1 (/v1/chat/completions)
# Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process -Force

$img  = "cover2.png"
$b64  = [Convert]::ToBase64String([IO.File]::ReadAllBytes($img))
$mime = switch -Regex ($img) { '\.png$' {'image/png'} '\.gif$' {'image/gif'} '\.webp$' {'image/webp'} default {'image/jpeg'} }

@{
  model             = "Qwen3.8-Flash-Next"
  max_output_tokens = 128
  input             = @(@{
    role    = "user"
    content = @(
      @{ type = "input_image"; image_url = "data:$mime;base64,$b64"; detail = "auto" }
      @{ type = "input_text";  text      = "Describe this image in one sentence." }
    )
  })
} | ConvertTo-Json -Depth 10 | Out-File -Encoding ascii body-responses.json

curl.exe -sS http://192.168.50.158:8000/v1/responses -H "Content-Type: application/json" --data "@body-responses.json"

# Answer text lives at:  .output[] | select .type=="message" | .content[] | select .type=="output_text" | .text
# (instead of .choices[0].message.content for chat completions)
