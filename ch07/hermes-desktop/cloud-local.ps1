# Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process -Force

echo "Astolfo: Mimic Hermes-Setup.exe, but in specific version, with as many patches as it gets."

$repo = "https://github.com/NousResearch/hermes-agent.git"
echo $repo

$tag  = "v1.0.7"
# $tag  = "v0.21.6"
# $tag  = "v2026.8.31" #v0.21.0
echo $tag

# v1.0.4 = 3158e0779add50282a6fa69e16e4eb2a26a9a623
# v1.0.7 = 364f6582025d4c9c85690e1030924699f175b02d
$sha  = (git ls-remote --tags $repo "refs/tags/$tag^{}" | ForEach-Object { ($_ -split '\s+')[0] })
echo $sha

# iwr https://hermes-agent.nousresearch.com/install.ps1 -OutFile .\install.ps1
iwr https://raw.githubusercontent.com/NousResearch/hermes-agent/refs/tags/$tag/scripts/install.ps1 -OutFile .\install.ps1
.\install.ps1 -Branch main -Commit $sha -NonInteractive -IncludeDesktop

echo "Astolfo: Replace config.yaml and .env before first start."

# gpt-5.5
# Available install.ps1 parameters in v1.0.4:
# -Branch <string> (default: "main")
# -Commit <string> (default: "")
# -Channel <string> (default from HERMES_INSTALL_CHANNEL or "")
# -HermesHome <string> (default from HERMES_HOME or %LOCALAPPDATA%\hermes)
# -InstallDir <string> (default from HERMES_HOME or %LOCALAPPDATA%\hermes\hermes-agent)
# -Manifest
# -Stage <string>
# -ProtocolVersion
# -NonInteractive
# -SkipSetup
# -Json
# -IncludeDesktop
# -InstallGatewayService
# -NoGatewayService
# -SkipBrowser
# -SkipComputerUse
# -ShowResolvedPaths
