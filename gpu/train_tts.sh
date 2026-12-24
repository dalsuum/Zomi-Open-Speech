#!/usr/bin/env bash
# Run in an activated upstream Piper training environment after manual QA.
set -euo pipefail
if [[ $# -lt 2 || $# -gt 3 ]]; then
  echo 'Usage: bash train_tts.sh /path/to/unzipped-tts /path/to/fresh-run [max-epochs]' >&2
  exit 2
fi
HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="$(realpath "$1")"
OUT="$(realpath -m "$2")"
EPOCHS="${3:-3}"
case "$OUT/" in "$DATA/"*) echo 'Use a new run directory outside your dataset.' >&2; exit 2;; esac
if [[ -e "$OUT" ]]; then echo 'Choose an unused run directory' >&2; exit 2; fi
python3 -m piper_tts.train fit --help >/dev/null
mkdir -p "$OUT"
python3 "$HERE/corpus.py" tts "$DATA" --piper-csv "$OUT/piper.csv"
python3 -m piper_tts.train fit \
    --data.voice_name ctd \
    --data.csv_path "$OUT/piper.csv" \
    --data.audio_dir "$DATA/train" \
    --model.sample_rate 22050 \
    --data.espeak_voice ctd \
    --data.phoneme_type text \
    --data.cache_dir "$OUT/cache" \
    --data.config_path "$OUT/ctd.onnx.json" \
    --data.batch_size 4 \
    --trainer.default_root_dir "$OUT" \
    --trainer.max_epochs "$EPOCHS"
