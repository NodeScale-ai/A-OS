[app]
title = AOS
package.name = aos
package.domain = org.aos
source.dir = .
source.include_exts = py
version = 6.0
requirements = python3,kivy,pyjnius,android
orientation = portrait
fullscreen = 0

android.permissions = USE_BIOMETRIC,READ_MEDIA_IMAGES,READ_EXTERNAL_STORAGE
android.api = 35
android.minapi = 28
android.archs = arm64-v8a
android.accept_sdk_license = True
android.add_src = java

[buildozer]
log_level = 2
