cmake_minimum_required(VERSION 3.21)

project({{ID}} VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED YES)

include(FetchContent)
option(RED4EXT_INSTALL "" OFF)
option(RED4EXT_USE_PCH "" ON)

# Pinned to a tested RED4ext.SDK commit (2026-12-17, SDK 1.1.0) declaring game
# 2.51 (runtime 3.0.88.65183) as the latest runtime; 2.51 support landed there.
# RED4ext refuses a plugin built for another runtime, and RED4ext 1.32.0+ runs
# only on 2.51. Move this pin only after a test build.
FetchContent_Declare(
  RED4ext.SDK
  GIT_REPOSITORY https://github.com/WopsS/RED4ext.SDK.git
  GIT_TAG        a8387fdd343564c0d5bf6fe6e0b9d9dc666ba551
)
FetchContent_MakeAvailable(RED4ext.SDK)

add_library(${PROJECT_NAME} SHARED src/Main.cpp)
target_link_libraries(${PROJECT_NAME} PRIVATE RED4ext::SDK)
target_compile_definitions(${PROJECT_NAME} PRIVATE
  PLUGIN_VERSION_MAJOR=${PROJECT_VERSION_MAJOR}
  PLUGIN_VERSION_MINOR=${PROJECT_VERSION_MINOR}
  PLUGIN_VERSION_PATCH=${PROJECT_VERSION_PATCH})
