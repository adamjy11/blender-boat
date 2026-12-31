#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
test "$(find _qa/frames -name '????.png' | wc -l)" -eq 240
ffmpeg -nostdin -v error -y -framerate 24 -start_number 1 -i _qa/frames/%04d.png \
  -frames:v 240 -vf 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p' \
  -c:v libx264 -preset slow -crf 15 -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -movflags +faststart -an _qa/movie.mp4
ffmpeg -v error -xerror -i _qa/movie.mp4 -f null -
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 _qa/movie.mp4)" = 240
mv _qa/movie.mp4 NightShift.mp4
ffmpeg -nostdin -v error -y -i _qa/frames/0106.png -frames:v 1 -q:v 1 -pix_fmt yuvj444p NightShift.jpg
