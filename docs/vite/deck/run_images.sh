#!/usr/bin/env bash
# Generates every missing image sequentially (MAI-Image-2.6-Flash is throttled). Resumable: gen_images.py skips existing files.
# Usage: ./run_images.sh   (loops until STOP file exists in this folder; re-reads prompts/*.json every round)
cd "$(dirname "$0")"
while [ ! -f STOP_IMAGES ]; do
  python3 gen_images.py >> gen_all.log 2>&1
  sleep 45
done
