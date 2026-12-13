# 手册里的示例程序。用本仓库发布的静态包编译：
#   cmake -S . -B build -DCMAKE_PREFIX_PATH=/path/to/libvips-<版本>-<平台>-static
#   cmake --build build --parallel
# 每个程序都会在当前目录生成测试图片（test.jpg 等）。
cmake_minimum_required(VERSION 3.20)
project(libvips_zh_examples C CXX)

if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()
# Windows 静态包必须 /MT
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

find_package(libvips CONFIG REQUIRED)

# ex01 生成 test.jpg，ex02/ex03 依赖它，所以先建
foreach(name ex01 ex02 ex03 ex04 ex06 ex07 ex08)
  add_executable(${name} ${name}.c)
  target_link_libraries(${name} PRIVATE libvips::vips)
endforeach()

add_executable(ex05 ex05.cpp)
target_link_libraries(ex05 PRIVATE libvips::vips-cpp)
