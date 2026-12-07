#!/bin/bash
# Assemble the TailLens demo video: 6 still frames + narration.
# Durations sum to ~71s to match the 70.5s narration.
# NOTE: inputs are single still images (no -loop); zoompan d= generates
# exactly duration*fps frames per image. -loop 1 breaks zoompan output.
set -e
cd "$(dirname "$0")"
FPS=25
declare -a FRAMES=("frames/01-title.png:4" "frames/02-dd.png:10" "frames/03-memo.png:26" "frames/04-watch.png:13" "frames/05-how.png:11" "frames/06-close.png:7")
INPUTS=()
FILTER=""
i=0
for entry in "${FRAMES[@]}"; do
  f="${entry%%:*}"; d="${entry##*:}"
  INPUTS+=(-i "$f")
  frames=$((d * FPS))
  FILTER+="[$i:v]scale=2560:1440,zoompan=z='min(1+0.04*on/$frames,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=$frames:s=1280x720:fps=$FPS,format=yuv420p[v$i];"
  i=$((i+1))
done
FILTER+="[v0][v1][v2][v3][v4][v5]concat=n=6:v=1:a=0,format=yuv420p[vout]"
ffmpeg -y "${INPUTS[@]}" -i narration.wav -filter_complex "$FILTER" \
  -map "[vout]" -map 6:a -c:v libx264 -preset medium -crf 20 \
  -c:a aac -b:a 128k -shortest -movflags +faststart demo.mp4
ffprobe -v error -show_entries format=duration,size -of default=noprint_wrappers=1 demo.mp4
