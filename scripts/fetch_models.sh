#!/usr/bin/env bash
# Resumable download of candidate GGUF models at pinned Hugging Face revisions (bash 3.2 compatible).
# Usage: scripts/fetch_models.sh [qwen3-4b|llama32-3b|phi4-mini ...]   (default: all)
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p models
url_for() {
  case "$1" in
    qwen3-4b) echo "https://huggingface.co/bartowski/Qwen_Qwen3-4B-Instruct-2507-GGUF/resolve/ae44f08e1392f39c0e474af10c3ff8355c8b6688/Qwen_Qwen3-4B-Instruct-2507-Q8_0.gguf" ;;
    llama32-3b) echo "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/5ab33fa94d1d04e903623ae72c95d1696f09f9e8/Llama-3.2-3B-Instruct-Q8_0.gguf" ;;
    phi4-mini) echo "https://huggingface.co/bartowski/microsoft_Phi-4-mini-instruct-GGUF/resolve/7ff82c2aaa4dde30121698a973765f39be5288c0/microsoft_Phi-4-mini-instruct-Q8_0.gguf" ;;
    *) echo "unknown model $1" >&2; exit 1 ;;
  esac
}
[ $# -eq 0 ] && set -- qwen3-4b llama32-3b phi4-mini
for n in "$@"; do
  url="$(url_for "$n")"; f="models/$(basename "$url")"
  echo "[$(date '+%F %T')] $n -> $f"
  until curl -sSfL --retry 20 --retry-delay 5 --speed-limit 1000 --speed-time 60 -C - -o "$f" "$url"; do
    rc=$?; [ $rc -eq 22 ] && { echo "HTTP error (maybe already complete, rc=22)"; break; }
    echo "[$(date '+%T')] retrying $n (rc=$rc)"; sleep 5; done
  shasum -a 256 "$f" | tee -a models/SHA256SUMS
done
echo "[$(date '+%F %T')] DONE"
