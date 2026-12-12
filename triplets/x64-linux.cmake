# Mirrors vcpkg's builtin x64-linux triplet, plus an explicit release-only
# build type (see x64-windows-static.cmake for the rationale).
set(VCPKG_TARGET_ARCHITECTURE x64)
set(VCPKG_CRT_LINKAGE dynamic)
set(VCPKG_LIBRARY_LINKAGE static)
set(VCPKG_CMAKE_SYSTEM_NAME Linux)
set(VCPKG_BUILD_TYPE release)
