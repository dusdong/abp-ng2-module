#!/usr/bin/env bash
# GitHub 托管环境。固定工具原件，避免在暂存作业中安装项目依赖。
set -euo pipefail
[[ "$(node --version)" == v24.22.3 ]]
tool_root=$(mktemp -d "$RUNNER_TEMP/npm-tools.XXXXXXXX")
cd "$tool_root"
fetch_tool() {
  local name=$1 version=$2 expected=$3
  curl --fail --silent --show-error --max-time 90 "https://registry.npmjs.org/$name/-/$name-$version.tgz" -o "$name.tgz"
  [[ "$(openssl dgst -sha512 -binary "$name.tgz" | openssl base64 -A)" == "$expected" ]]
  mkdir "$name"
  tar -xzf "$name.tgz" --strip-components=1 -C "$name"
  local entry="$tool_root/$name/bin/$name${4:-.js}"
  chmod u+x "$entry"
  ln -s "$entry" "$tool_root/bin/$name"
}
mkdir bin
echo "$tool_root/bin" >> "$GITHUB_PATH"
fetch_tool npm 11.21.2 '7HPApk+AflMUavSseL1Pm6CnYqMIHk53x+KmuhqmTDqPkjPMgxIpTPcTqsE91EKNw4gFBJV9fnXiSdGm1DXq9A==' '-cli.js'
if [[ "${1:-}" != stage ]]; then
  fetch_tool yarn 1.22.22 'prL3kGtyG7o9Z9Sv8IPfBNrWTDmXB4Qbes8A9rEzt6wkJV8mUvoirjU0Mp3GGAU06Y0XQyA3/2/RQFVuK7MTfg=='
  chrome=$(command -v google-chrome)
  printf 'CHROME_BIN=%s\nCHROME=%s\n' "$chrome" "$chrome" >> "$GITHUB_ENV"
fi
"$tool_root/bin/npm" --version
