#!/bin/bash
# Installs everything Bandya needs into this folder (about 11 GB). ./setup.sh --cpu = no NVIDIA card
set -euo pipefail; cd "$(dirname "$(readlink -f "$0")")"
need() { command -v "$1" >/dev/null || { echo "Please install $2 first."; exit 1; }; }
need python3.12 "Python 3.12 (with venv)"; need curl curl; need tar tar; need zstd zstd; need pacat "pulseaudio-utils"
[ -d .venv ] || python3.12 -m venv .venv
if [ "${1:-}" = --cpu ]; then grep -v '^nvidia-' requirements.txt | .venv/bin/pip install -q -r /dev/stdin; else .venv/bin/pip install -q -r requirements.txt; fi
get() { [ -s "$1" ] && return; mkdir -p "$(dirname "$1")"; echo "Downloading $1"; curl -fL --retry 3 -C - --progress-bar -o "$1.part" "$2"; mv "$1.part" "$1"; }
HF=https://huggingface.co; MP=https://storage.googleapis.com/mediapipe-models; KO=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
get models/face.tflite $MP/face_detector/blaze_face_short_range/float16/latest/blaze_face_short_range.tflite
get models/gesture.task $MP/gesture_recognizer/gesture_recognizer/float16/latest/gesture_recognizer.task
for f in kokoro-v1.0.onnx voices-v1.0.bin; do get models/kokoro/$f $KO/$f; done
for f in config.json model.bin preprocessor_config.json tokenizer.json vocabulary.json; do get models/whisper/$f $HF/deepdml/faster-whisper-large-v3-turbo-ct2/resolve/main/$f; done
for v in hi/hi_IN/pratham hi/hi_IN/rohan hi/hi_IN/priyamvada mr/mr_IN/google; do IFS=/ read -r _ l n <<< "$v"; for x in onnx onnx.json; do get models/piper/$l-$n-medium.$x $HF/rhasspy/piper-voices/resolve/main/$v/medium/$l-$n-medium.$x; done; done
if [ ! -x bin/bin/ollama ]; then get bin/ollama.tar.zst https://github.com/ollama/ollama/releases/latest/download/ollama-linux-amd64.tar.zst; tar --zstd -xf bin/ollama.tar.zst -C bin; rm bin/ollama.tar.zst; fi
if [ ! -e models/ollama/manifests/registry.ollama.ai/library/gemma4/e4b ]; then
  export OLLAMA_HOST=127.0.0.1:11500 OLLAMA_MODELS="$PWD/models/ollama"; bin/bin/ollama serve >logs/ollama-setup.log 2>&1 & P=$!; trap 'kill $P 2>/dev/null' EXIT
  for _ in $(seq 40); do curl -sf -m 1 http://$OLLAMA_HOST/api/version >/dev/null && break; sleep .5; done; bin/bin/ollama pull gemma4:e4b
fi
echo; echo "Ready. Try it without an arm:  ./start.sh --sim"
