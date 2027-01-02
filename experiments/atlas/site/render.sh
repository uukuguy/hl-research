#!/usr/bin/env bash
# Run from experiments/atlas after generating scene traces and verifying the three ledgers.
set -euo pipefail
: "${ATLAS_STORAGE:?Choose an ATLAS_STORAGE directory}"
scratch="$(mktemp -d "$ATLAS_STORAGE/film.XXXXXX")"
output="$ATLAS_STORAGE/HL-Adroit.mp4"
if [[ -e "$output" ]]; then
    echo "Retaining existing $output. Use a new storage directory or move that file first." >&2
    exit 1
fi
(
    for start in 0 300 600 900 1200 1500
    do
        end=$((start + 300))
        if ((end > 1740)); then end=1740; fi
        node site/film.mjs "$start" "$end"
    done
) | ffmpeg -hide_banner -loglevel error -threads 1 -f rawvideo -pixel_format rgba -video_size 1600x900 -framerate 30 -i pipe:0 -an -c:v libx264 -threads 2 -preset fast -crf 17 -pix_fmt yuv420p -movflags +faststart "$scratch/movie.mp4"
frames="$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$scratch/movie.mp4")"
test "$frames" = 1740
mv -n "$scratch/movie.mp4" "$output"
echo "$output"
