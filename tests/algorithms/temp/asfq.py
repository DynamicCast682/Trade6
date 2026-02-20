import cupy as cp
import cudf
cudf.DataFrame


# kernel_code = r'''
# #include <stdio.h>
# extern "C" __global__
# void my_kernel() {
#     printf("Hello from GPU!\n");
# }
# '''
#
# kernel = cp.RawKernel(kernel_code, 'my_kernel', jitify=True)
# kernel((1,), (1,), ())
# cp.cuda.Stream.null.synchronize()
