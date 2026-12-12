# Mirrors vcpkg's builtin x64-windows-static triplet, plus an explicit
# release-only build type: the SDK we ship is release-only, so building debug
# artefacts would just double CI time.
set(VCPKG_TARGET_ARCHITECTURE x64)
set(VCPKG_CRT_LINKAGE static)
set(VCPKG_LIBRARY_LINKAGE static)
set(VCPKG_BUILD_TYPE release)
