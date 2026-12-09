#include <mpi.h>
#include <string>
#include <algorithm>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;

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
    void setDimension(int size) { n = size; }
    Matrix multiply(const Matrix& b, int rank, int processes) const {
        vector<int> counts(processes), offsets(processes);
        int offset = 0;
        for (int p = 0; p < processes; ++p) {
            counts[p] = (n / processes + (p < n % processes)) * n;
            offsets[p] = offset;
            offset += counts[p];
        }
        vector<double> aFlat, cFlat;
        vector<double> bFlat(n * n);
        if (rank == 0) {
            aFlat.reserve(n * n);
            cFlat.resize(n * n);
            for (const auto& row : data)
                aFlat.insert(aFlat.end(), row.begin(), row.end());
            for (int i = 0; i < n; ++i)
                copy(b.data[i].begin(), b.data[i].end(), bFlat.begin() + i*n);
        }
        vector<double> localA(counts[rank]), localC(counts[rank], 0);
        MPI_Bcast(bFlat.data(), n*n, MPI_DOUBLE, 0, MPI_COMM_WORLD);
        MPI_Scatterv(aFlat.data(), counts.data(), offsets.data(), MPI_DOUBLE,
                     localA.data(), counts[rank], MPI_DOUBLE, 0, MPI_COMM_WORLD);
        for (int i = 0; i < counts[rank] / n; ++i)
            for (int j = 0; j < n; ++j)
                for (int k = 0; k < n; ++k)
                    localC[i*n+j] += localA[i*n+k] * bFlat[k*n+j];
        MPI_Gatherv(localC.data(), counts[rank], MPI_DOUBLE, cFlat.data(),
                    counts.data(), offsets.data(), MPI_DOUBLE, 0, MPI_COMM_WORLD);
        Matrix c(rank == 0 ? n : 0);
        if (rank == 0)
            for (int i = 0; i < n; ++i)
                copy_n(cFlat.data() + i*n, n, c.data[i].begin());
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
    MPI_Init(&argc, &argv);
    int rank, processes;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &processes);
    try {
        string a = argc > 1 ? argv[1] : "A.txt";
        string b = argc > 2 ? argv[2] : "B.txt";
        string result = argc > 3 ? argv[3] : "result.txt";
        Matrix A(0), B(0);
        int n = 0;
        if (rank == 0) {
            A = Matrix::load(a); B = Matrix::load(b);
            n = A.size();
            if (n != B.size()) throw runtime_error("Matrix sizes differ");
        }
        MPI_Bcast(&n, 1, MPI_INT, 0, MPI_COMM_WORLD);
        // Non-root ranks only need the dimension, not full input matrices.
        if (rank != 0) A.setDimension(n);
        MPI_Barrier(MPI_COMM_WORLD);
        double start = MPI_Wtime();
        Matrix C = A.multiply(B, rank, processes);
        double elapsed = MPI_Wtime() - start, seconds = 0;
        MPI_Reduce(&elapsed, &seconds, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
        if (rank == 0) {
            C.save(result);
            cout << fixed << setprecision(9) << "N=" << n
                 << " processes=" << processes << " time_sec=" << seconds
                 << " operations=" << 2LL*n*n*n
                 << " matrix_bytes=" << 3LL*n*n*sizeof(double) << '\n';
        }
    } catch (const exception& e) {
        cerr << "Rank " << rank << ": " << e.what() << '\n';
        MPI_Abort(MPI_COMM_WORLD, 1);
        return 1;
    }
    MPI_Finalize();
    return 0;
}
