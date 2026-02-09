import cupy as cp

device = cp.cuda.Device()

# Максимум потоков на мультипроцессоре
print(f"Потоков на SM: {device.attributes['MaxThreadsPerMultiProcessor']}")

# Максимум потоков в одном блоке
print(f"Потоков в блоке: {device.attributes['MaxThreadsPerBlock']}")

# Количество мультипроцессоров
print(f"Количество SM: {device.attributes['MultiProcessorCount']}")

# Warp size (потоки выполняются группами)
print(f"Warp size: {device.attributes['WarpSize']}")