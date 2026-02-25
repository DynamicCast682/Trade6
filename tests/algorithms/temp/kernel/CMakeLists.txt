cmake_minimum_required(VERSION 3.18)
project(cuda_project CUDA CXX)

# Включаем CUDA
enable_language(CUDA)

# Архитектура GPU
set(CMAKE_CUDA_ARCHITECTURES 75)  # для RTX 2060/2070/2080

# Добавляем файл
add_executable(output output.cu dmi.cuh dmi_realtime.cu)

# Опции
set_target_properties(output PROPERTIES
        CUDA_SEPARABLE_COMPILATION ON
        CUDA_STANDARD 11
)