#include <cuda_runtime.h>
#include <string>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;

void checkCuda(cudaError_t status) {
    if (status != cudaSuccess) throw runtime_error(cudaGetErrorString(status));
}

struct DeviceBuffer {
    double* ptr = nullptr;
    explicit DeviceBuffer(size_t bytes) { checkCuda(cudaMalloc(reinterpret_cast<void**>(&ptr), bytes)); }
    ~DeviceBuffer() { cudaFree(ptr); }
    DeviceBuffer(const DeviceBuffer&) = delete;
    DeviceBuffer& operator=(const DeviceBuffer&) = delete;
};

__global__ void multiplyKernel(const double* a, const double* b, double* c, int n) {
    int j = blockIdx.x * blockDim.x + threadIdx.x;
    int i = blockIdx.y * blockDim.y + threadIdx.y;
    if (i >= n || j >= n) return;
    double sum = 0;
    for (int k = 0; k < n; ++k)
        sum += a[i*n+k] * b[k*n+j];
    c[i*n+j] = sum;
}

class Matrix {
    int n;
    vector<vector<double>> data;
public:
    Matrix(int size) : n(size), data(size, vector<double>(size, 0)) {}
    static Matrix load(const string& filename) {
        ifstream in(filename);
        int size;
        if (!(in >> size) || size <= 0) throw runtime_error("Cannot read matrix: " + filename);
        Matrix m(size);
        for (auto& row : m.data)
            for (double& x : row)
                if (!(in >> x)) throw runtime_error("Invalid matrix data: " + filename);
        return m;
    }
    int size() const { return n; }
    Matrix multiply(const Matrix& b, int bx, int by) const {
        if (n != b.n) throw runtime_error("Matrix sizes differ");
        Matrix c(n);
        size_t count = size_t(n)*n, bytes = count*sizeof(double);
        vector<double> aFlat(count), bFlat(count), cFlat(count);
        for (int i = 0; i < n; ++i)
            for (int j = 0; j < n; ++j) {
                aFlat[i*n+j] = data[i][j];
                bFlat[i*n+j] = b.data[i][j];
            }
        DeviceBuffer da(bytes), db(bytes), dc(bytes);
        checkCuda(cudaMemcpy(da.ptr, aFlat.data(), bytes, cudaMemcpyHostToDevice));
        checkCuda(cudaMemcpy(db.ptr, bFlat.data(), bytes, cudaMemcpyHostToDevice));
        dim3 block(bx, by), grid((n+bx-1)/bx, (n+by-1)/by);
        multiplyKernel<<<grid, block>>>(da.ptr, db.ptr, dc.ptr, n);
        checkCuda(cudaGetLastError());
        checkCuda(cudaDeviceSynchronize());
        checkCuda(cudaMemcpy(cFlat.data(), dc.ptr, bytes, cudaMemcpyDeviceToHost));
        for (int i = 0; i < n; ++i)
            for (int j = 0; j < n; ++j)
                c.data[i][j] = cFlat[i*n+j];
        return c;
    }
    void save(const string& filename) const {
        ofstream out(filename);
        if (!out) throw runtime_error("Cannot create result file");
        out << n << '\n' << setprecision(17);
        for (const auto& row : data) {
            for (double x : row) out << x << ' ';
            out << '\n';
        }
    }
};

int main(int argc, char* argv[]) {
    try {
        string a = argc > 1 ? argv[1] : "A.txt";
        string b = argc > 2 ? argv[2] : "B.txt";
        string result = argc > 3 ? argv[3] : "result.txt";
        Matrix A = Matrix::load(a), B = Matrix::load(b);
        int bx = argc > 4 ? stoi(argv[4]) : 16;
        int by = argc > 5 ? stoi(argv[5]) : 16;
        cudaDeviceProp prop{};
        checkCuda(cudaGetDeviceProperties(&prop, 0));
        if (bx <= 0 || by <= 0 || bx > prop.maxThreadsDim[0] || by > prop.maxThreadsDim[1] || 1LL*bx*by > prop.maxThreadsPerBlock)
            throw runtime_error("Unsupported block dimensions");
        checkCuda(cudaFree(nullptr));
        cout << "GPU=" << prop.name << '\n';
        auto start = chrono::steady_clock::now();
        Matrix C = A.multiply(B, bx, by);
        auto finish = chrono::steady_clock::now();
        C.save(result);
        double seconds = chrono::duration<double>(finish - start).count();
        long long n = A.size();
        cout << fixed << setprecision(9)
             << "N=" << n << " time_sec=" << seconds
             << " operations=" << 2LL*n*n*n
             << " device_matrix_bytes=" << 3LL*n*n*sizeof(double) << '\n';
    } catch (const exception& e) {
        cerr << e.what() << '\n';
        return 1;
    }
}
