cmake_minimum_required(VERSION 3.20)
project(espocket_sim LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

add_executable(espocket_sim src/main.cpp src/host_platform.cpp)
target_compile_options(espocket_sim PRIVATE -Wall -Wextra -Wpedantic)
