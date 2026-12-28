#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$PATH"
image='system-images;android-35;default;x86_64'
sdkmanager "$image" 'build-tools;35.0.0' 'emulator'
echo no | avdmanager create avd -n sensor -k "$image"
"$ANDROID_HOME/emulator/emulator" -avd sensor -no-window -no-audio -no-snapshot -no-boot-anim -gpu swiftshader_indirect -accel on > emulator.log 2>&1 &
trap 'adb emu kill || true' EXIT
timeout 240 bash -c 'until adb shell getprop sys.boot_completed 2>/dev/null | grep -q 1; do sleep 3; done' || { tail -40 emulator.log; exit 1; }
javac --release 8 Sensor.java
"$ANDROID_HOME/build-tools/35.0.0/d8" --min-api 35 Sensor.class
grep -Exq '[RCDX+-]+' commands.txt
adb push classes.dex /data/local/tmp/sensor.dex
for trial in 1 2; do
  adb shell "dalvikvm -cp /data/local/tmp/sensor.dex Sensor '$(cat commands.txt)'" > android.trace
  diff -u expected.txt android.trace
  python3 ../../tools/sensor.py compare android.trace --json
done
