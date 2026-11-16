cmake_minimum_required(VERSION 3.22)
project(InsanHareket)

find_package(gz-sim8 REQUIRED)

add_library(${PROJECT_NAME} SHARED InsanHareket.cpp)
target_link_libraries(${PROJECT_NAME} PRIVATE gz-sim8::gz-sim8)
