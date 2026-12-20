#!/bin/bash
# film.sh <frames folder> <out.mp4>: renders the 264 frames in three chunks, then lays the voice under them
B=/Applications/Blender.app/Contents/MacOS/Blender; R=$1; mkdir -p "$R"; VOICE=${VOICE:-voice}
for c in "0 84" "84 168" "168 252"; do ( for try in 1 2 3; do L=$($B -b --python-exit-code 1 -P scene.py -- $c 1280 720 40 "$R" 2>&1); E=$?; echo "$L" | grep -i "error\|Trace\|line \|TIME"; [ $E = 0 ] && break; echo "chunk $c: Blender stopped (code $E), try $try"; done ) & done; wait
for i in $(seq -f %04g 0 251); do [ -s "$R/$i.png" ] || { echo "missing frame: $i, nothing muxed" >&2; exit 1; }; done
echo "frames: $(find "$R" -name '*.png' | wc -l)"
ffmpeg -nostdin -v error -y -framerate 24 -i "$R/%04d.png" -i "$VOICE/salut.wav" -i "$VOICE/savais.wav" -i "$VOICE/gout.wav" -i "$VOICE/beurk.wav" -filter_complex "[1]adelay=600:all=1[a];[2]adelay=2000:all=1[b];[3]adelay=6450:all=1[c];[4]adelay=8300:all=1[d];[a][b][c][d]amix=4:normalize=0,loudnorm=I=-16:TP=-1.5,aresample=48000,apad=whole_dur=10.5[s]" -map 0:v -map "[s]" -t 10.5 -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart "$2"
ffprobe -v error -show_entries stream=codec_name,width,height,duration -of csv=p=0 "$2"
