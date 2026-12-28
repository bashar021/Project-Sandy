#!/usr/bin/env bash
# Build the local-only macOS voice helper with a stable bundle identity.
# Ad-hoc signing supports owner-operated development acceptance only; it is not
# a substitute for a Developer ID signed and notarized public release.
set -euo pipefail

repo_root="$(cd "$(dirname "$0")/.." && pwd)"
bundle="$repo_root/runtime/voice/SandyVoice.app"
macos_dir="$bundle/Contents/MacOS"
resources_dir="$bundle/Contents/Resources"

rm -rf "$bundle"
mkdir -p "$macos_dir" "$resources_dir"
cp "$repo_root/native/macos/SandyVoice.app/Contents/Info.plist" "$bundle/Contents/Info.plist"

swiftc "$repo_root/native/macos/SandySensorHelper.swift" \
  -o "$macos_dir/SandySensorHelper" \
  -framework AVFoundation \
  -framework CoreAudio \
  -framework CoreGraphics \
  -framework CoreLocation \
  -framework Foundation

swiftc "$repo_root/native/macos/SandyVoiceShortcut.swift" \
  -o "$macos_dir/SandyVoiceShortcut" \
  -framework Carbon \
  -framework Foundation

codesign --force --sign - "$bundle"
codesign --verify --deep --strict --verbose=2 "$bundle"
printf 'Built local voice helper: %s\n' "$bundle"
