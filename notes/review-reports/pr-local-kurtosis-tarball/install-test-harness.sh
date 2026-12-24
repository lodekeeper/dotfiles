set -euo pipefail
archive="$RUNNER_TEMP/kurtosis-cli_${VERSION}_linux_amd64.tar.gz"
curl -fsSL --retry 5 --retry-all-errors --retry-delay 5 -o "$archive" \
  "https://github.com/kurtosis-tech/kurtosis-cli-release-artifacts/releases/download/${VERSION}/kurtosis-cli_${VERSION}_linux_amd64.tar.gz"
echo "${SHA256}  ${archive}" | sha256sum -c -
tar -xzf "$archive" -C "$BIN" kurtosis
"$BIN/kurtosis" version
echo would-disable-analytics
