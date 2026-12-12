cmake_minimum_required(VERSION 3.20)
project(libvips_consumer LANGUAGES C CXX)

# The SDK is built with the static MSVC runtime; consumers must match it.
# CMP0091 is NEW by default for cmake_minimum_required >= 3.15.
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)

find_package(libvips CONFIG REQUIRED)
message(STATUS "found libvips ${libvips_VERSION} at ${libvips_PREFIX}")

add_executable(consumer_c main.c)
target_link_libraries(consumer_c PRIVATE libvips::vips)
target_compile_options(consumer_c PRIVATE $<$<C_COMPILER_ID:MSVC>:/W4>)

set(_consumer_targets consumer_c)

if(TARGET libvips::vips-cpp)
  add_executable(consumer_cpp main.cpp)
  target_link_libraries(consumer_cpp PRIVATE libvips::vips-cpp)
  target_compile_options(consumer_cpp PRIVATE $<$<CXX_COMPILER_ID:MSVC>:/W4>)
  list(APPEND _consumer_targets consumer_cpp)
else()
  message(STATUS "package has no C++ API, skipping consumer_cpp")
endif()

# Flatten the multi-config output so CI can find the binaries at a fixed path.
foreach(_target IN LISTS _consumer_targets)
  set_target_properties(${_target} PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin"
    RUNTIME_OUTPUT_DIRECTORY_DEBUG "${CMAKE_BINARY_DIR}/bin"
    RUNTIME_OUTPUT_DIRECTORY_RELEASE "${CMAKE_BINARY_DIR}/bin"
    RUNTIME_OUTPUT_DIRECTORY_RELWITHDEBINFO "${CMAKE_BINARY_DIR}/bin"
    RUNTIME_OUTPUT_DIRECTORY_MINSIZEREL "${CMAKE_BINARY_DIR}/bin")
endforeach()
