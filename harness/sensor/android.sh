#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$PATH"
export ANDROID_USER_HOME="$RUNNER_TEMP/sensor-android"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
mkdir -p "$ANDROID_AVD_HOME"
image='system-images;android-35;default;x86_64'
sdkmanager "$image" 'build-tools;35.0.0' 'emulator'
echo no | avdmanager create avd -n sensor -k "$image"
test -f "$ANDROID_AVD_HOME/sensor.ini"
"$ANDROID_HOME/emulator/emulator" -list-avds | grep -Fx sensor
adb start-server
"$ANDROID_HOME/emulator/emulator" -avd sensor -no-window -no-audio -no-snapshot -no-boot-anim -gpu swiftshader -accel on > emulator.log 2>&1 &
emulator_pid=$!
trap 'adb emu kill || true' EXIT
for attempt in {1..80}; do
  kill -0 "$emulator_pid" || { tail -40 emulator.log; exit 1; }
  if adb shell getprop sys.boot_completed 2>/dev/null | grep -q 1; then break; fi
  sleep 3
done
adb shell getprop sys.boot_completed | grep -q 1 || { tail -40 emulator.log; exit 1; }
javac --release 8 Sensor.java
"$ANDROID_HOME/build-tools/35.0.0/d8" --min-api 35 Sensor.class
grep -Exq '[RCDX+-]+' commands.txt
adb push classes.dex /data/local/tmp/sensor.dex
for trial in 1 2; do
  adb shell "dalvikvm -cp /data/local/tmp/sensor.dex Sensor '$(cat commands.txt)'" > android.trace
  diff -u expected.txt android.trace
  python3 ../../tools/sensor.py compare android.trace --json
done
