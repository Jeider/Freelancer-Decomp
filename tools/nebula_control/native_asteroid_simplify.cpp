// Offline asset tool only. Do not alter the shipping renderer's simplifier.
#include "../vendor/meshoptimizer/meshoptimizer.h"
extern "C" __declspec(dllexport) size_t asteroid_simplify(unsigned* out,
    const unsigned* indices, size_t count, const float* vertices, size_t vertex_count,
    size_t floats, const float* weights, size_t attributes, const unsigned char* locks,
    size_t target, float error, float* result_error)
{
    size_t n = meshopt_simplifyWithAttributes(out, indices, count, vertices,
        vertex_count, floats * sizeof(float), vertices + 3, floats * sizeof(float),
        weights, attributes, locks, target, error, meshopt_SimplifyLockBorder, result_error);
    meshopt_optimizeVertexCache(out, out, n, vertex_count);
    return n;
}
extern "C" __declspec(dllexport) size_t asteroid_shape(unsigned* out,
    const unsigned* indices, size_t count, const float* vertices, size_t vertex_count,
    size_t target, float error, float* result_error)
{
    return meshopt_simplify(out, indices, count, vertices, vertex_count, 12,
        target, error, meshopt_SimplifyLockBorder, result_error);
}
