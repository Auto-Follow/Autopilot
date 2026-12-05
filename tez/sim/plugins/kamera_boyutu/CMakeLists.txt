cmake_minimum_required(VERSION 3.22)
project(KameraBoyutu)

find_package(gz-sim8 REQUIRED)

add_library(${PROJECT_NAME} SHARED KameraBoyutu.cpp)
target_link_libraries(${PROJECT_NAME} PRIVATE gz-sim8::gz-sim8)
