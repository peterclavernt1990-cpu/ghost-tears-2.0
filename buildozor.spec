[app]
title = Ghost Tears
package.name = ghosttears
package.domain = org.ghosttears
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 1.0

# certifi gives Android the certificates it needs to download the dictionary
requirements = python3,kivy,certifi,openssl

orientation = portrait
fullscreen = 0

# The dictionary is downloaded on first launch
android.permissions = INTERNET
android.accept_sdk_license = True
android.archs = arm64-v8a, armeabi-v7a

[buildozer]
log_level = 2
warn_on_root = 1
