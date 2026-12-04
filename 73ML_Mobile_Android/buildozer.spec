[app]
title = 73ML 足球存档修改器
package.name = saveeditor
package.domain = com.seventy3ml
source.dir = .
source.include_exts = py,kv,imlsave,txt,json,ttf,otf
p4a.branch = develop
version = 1.1.1
requirements = python3,kivy,pyjnius
orientation = portrait
fullscreen = 0
android.api = 35
android.minapi = 24
android.ndk_api = 24
android.ndk = 25b
android.ant_path = /usr/share/ant
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True
android.private_storage = True
android.accept_sdk_license = True
android.release_artifact = apk

[buildozer]
log_level = 2
warn_on_root = 1