# 73ML Android Save Editor

Android touch-port of the 73ML Save Editor v8.1.1 core.

## Source

The Android application source is in [`73ML_Mobile_Android/`](73ML_Mobile_Android/). It contains the Kivy touch UI, the UI-independent save model and embedded world database, Android Storage Access Framework import/export, Buildozer configuration, and regression tests.

## Build

A GitHub Actions workflow is installed at `.github/workflows/android.yml`. It runs on pushes to `main` that affect the Android project and can also be started manually from **Actions → Build 73ML Android APK → Run workflow**.

The workflow builds a debug APK for ARM64 and ARM32 using Ubuntu 22.04, JDK 17, Android API 35, NDK r25b, and NDK API 24. On success, download the artifact named `73ML-Android-APK-and-build-log` from the workflow run.

## Validation

Before Android packaging, the workflow runs Python syntax checks and the core regression tests. These tests validate save-model and new-save creation logic; they are not a substitute for Android device testing.