cmake_minimum_required(VERSION 3.18)
project(cuda_project CUDA CXX)

# Включаем CUDA
enable_language(CUDA)

# Указываем архитектуру GPU
set(CMAKE_CUDA_ARCHITECTURES 75)  # для RTX 2060/2070/2080
# или 86 для RTX 3060/3070/3080
# или 89 для RTX 4060/4070/4080

# Добавляем файл
add_executable(kernel kernel.cu)

# Опции компиляции
set_target_properties(kernel PROPERTIES
        CUDA_SEPARABLE_COMPILATION ON
        CUDA_STANDARD 11
)