#!/usr/bin/env bash
# Download the sound recordings into sounds_src/, backing off when Wikimedia rate-limits.
set -u
mkdir -p sounds_src && cd sounds_src || exit 1
C=https://upload.wikimedia.org/wikipedia/commons
FILES="
magpie-1.ogg $C/1/19/Magpiesong.ogg
magpie-2.ogg $C/9/95/Magpie_Caroling.ogg
kookaburra-1.ogg $C/c/ca/LaughingKookaburra.ogg
kookaburra-2.opus $C/5/57/Dacelo_novaeguineae_ANWC_X00520.opus
kookaburra-3.opus $C/c/ca/Dacelo_novaeguineae_ANWC_X00521.opus
flying-foxes.ogg $C/8/8e/Perrin_Park_Black_Flying_Foxes_-_2018-09-09_-_Andy_Mabbett_-_01.ogg
cicadas.wav $C/d/d4/Black-Prince-Cicada-_Psaltoda-plaga.wav
rain.ogg $C/e/e4/RAIN-1.ogg
thunder-1.ogg $C/f/fa/Thunder_01.ogg
thunder-2.ogg $C/7/75/Thunder_crack_2B.ogg
thunder-3.ogg $C/1/13/Booming_Thunder_2023-10-09_2-07-34_am.ogg
"
failed=0
while read -r name url; do
  [ -z "$name" ] && continue
  if [ -s "$name" ]; then echo "have $name"; continue; fi
  wait=30
  for attempt in 1 2 3 4 5 6 7 8; do
    code=$(curl -sS -L -A "Mozilla/5.0 (sound fetcher for a hobby map)" -D headers.tmp -o "$name.part" -w '%{http_code}' "$url")
    if [ "$code" = 200 ] && [ -s "$name.part" ]; then mv "$name.part" "$name"; echo "got  $name"; break; fi
    rm -f "$name.part"
    after=$(grep -i '^retry-after:' headers.tmp 2>/dev/null | tr -dc '0-9')
    pause=${after:-$wait}
    echo "HTTP $code for $name (try $attempt), waiting ${pause}s"
    sleep "$pause"
    wait=$(( wait * 2 > 600 ? 600 : wait * 2 ))
  done
  [ -s "$name" ] || { echo "gave up on $name"; failed=1; }
  sleep 5                                    # be polite between files
done <<< "$FILES"
rm -f headers.tmp
ls -la
exit $failed
