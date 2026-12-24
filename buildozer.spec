
[app]

title = AOS
package.name = aos
package.domain = org.aos

source.dir = .
source.include_exts = py,kv,png,jpg,jpeg,json,atlas,xml
source.exclude_dirs = .git,.github,.buildozer,bin,__pycache__

version = 6.0

requirements = python3,kivy,pyjnius,android

orientation = portrait
fullscreen = 0

android.permissions = USE_BIOMETRIC,READ_MEDIA_IMAGES,READ_EXTERNAL_STORAGE

android.api = 35
android.minapi = 28
android.ndk_api = 28

android.archs = arm64-v8a

android.accept_sdk_license = True
android.build_tools_version = 35.0.0

android.add_src = java

android.enable_androidx = True

[buildozer]

log_level = 2
warn_on_root = 1
