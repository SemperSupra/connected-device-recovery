#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tr -d '\r\n' < commands.txt > commands.bin
nasm -f bin sensor.asm -o sensor.img
for accel in kvm tcg; do
  code=0
  timeout 30 "$1" -accel "$accel" -m 32 -display none -monitor none -serial none \
    -nic none -no-reboot -device isa-debug-exit,iobase=0xf4,iosize=0x04 \
    -debugcon "file:$accel.trace" -drive file=sensor.img,format=raw,if=ide,snapshot=on || code=$?
  test "$code" = 33
  cmp "$accel.trace" <(tr -d '\r\n' < expected.txt)
  python3 ../../tools/sensor.py compare "$accel.trace" --json
  echo "$accel $(cat "$accel.trace")"
done
