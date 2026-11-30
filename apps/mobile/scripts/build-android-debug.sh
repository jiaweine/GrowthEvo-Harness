#!/usr/bin/env bash
# Reproducible Expo 57 Android debug build. No generated native projects committed.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
: "${JAVA_HOME:?Set JAVA_HOME to a JDK 17 installation}"
java_version="$("$JAVA_HOME/bin/java" -version 2>&1)"
if ! grep -Eq 'version "17([."]|$)' <<< "$java_version"; then
  echo "Android builds require JDK 17; selected: $java_version" >&2
  exit 1
fi
export PATH="$JAVA_HOME/bin:$PATH"
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
test -n "$sdk" && test -d "$sdk" || { echo "Configure ANDROID_HOME to an installed Android SDK" >&2; exit 1; }
export ANDROID_HOME="$sdk" ANDROID_SDK_ROOT="$sdk"
for component in platforms/android-36 build-tools/36.0.0 ndk/27.1.12297006 cmake/3.22.1; do
  test -d "$sdk/$component" || { echo "Missing Android SDK component: $component" >&2; exit 1; }
done
if [[ -z "${EXPO_PUBLIC_GROWTHEVO_API:-}" ]]; then
  echo "Set EXPO_PUBLIC_GROWTHEVO_API explicitly (development API endpoint)" >&2
  exit 1
fi
npm ci
CI=1 npx expo install --check
npm run typecheck
CI=1 npx expo prebuild --platform android --no-install
cd android
./gradlew --version
./gradlew :app:assembleDebug --no-daemon --stacktrace \
  -Dorg.gradle.java.home="$JAVA_HOME" "-PreactNativeArchitectures=${GROWTHEVO_ANDROID_ARCHITECTURES:-arm64-v8a,x86_64}"
test -s app/build/outputs/apk/debug/app-debug.apk
echo "ANDROID_NATIVE_DEBUG_BUILD_PASS"
