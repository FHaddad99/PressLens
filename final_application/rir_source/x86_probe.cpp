// Execute one original kernel call in an x86-64 subprocess.
#include <cstdio>
#include <vector>

extern "C" int grid(int, int, const double*, const double*, const double*, const double*, const double*,
                    const double*, const double*, const double*, double, double, double*);
extern "C" void calc(int, int, const double*, const double*, const double*, const double*, const double*,
                     const double*, const double*, const double*, int*);

bool read(std::vector<double>& values) {
    return std::fread(values.data(), sizeof(double), values.size(), stdin) == values.size();
}

int main() {
    int receivers_count, defenders_count;
    if (std::fread(&receivers_count, sizeof(int), 1, stdin) != 1 ||
        std::fread(&defenders_count, sizeof(int), 1, stdin) != 1 ||
        receivers_count < 1 || receivers_count > 11 || defenders_count != 11) return 2;

    std::vector<double> receivers(receivers_count * 7);
    std::vector<double> defender_positions(defenders_count * 2);
    std::vector<double> defender_velocities(defenders_count * 2);
    std::vector<double> origin(2), bounds(2), ball_times(9), ball_progress(15);
    std::vector<double> parameters(5), radius(1), movement_profiles(156);
    if (!(read(receivers) && read(defender_positions) && read(defender_velocities) && read(origin) &&
          read(bounds) && read(ball_times) && read(ball_progress) && read(parameters) &&
          read(radius) && read(movement_profiles))) return 3;

    std::vector<double> rows(receivers_count * 33 * 7);
    const int count = grid(receivers_count, defenders_count, receivers.data(), defender_positions.data(),
                           defender_velocities.data(), origin.data(), bounds.data(), ball_times.data(),
                           ball_progress.data(), parameters.data(), radius[0], .05, rows.data());
    std::vector<double> routes(count * 3);
    for (int i = 0; i < count; i++) {
        routes[3 * i] = rows[7 * i + 3];
        routes[3 * i + 1] = rows[7 * i + 4];
        routes[3 * i + 2] = rows[7 * i + 2];
    }
    std::vector<int> masks(count * 4);
    calc(count, defenders_count, origin.data(), defender_positions.data(), defender_velocities.data(),
         routes.data(), ball_times.data(), ball_progress.data(), parameters.data(), movement_profiles.data(),
         masks.data());
    std::fwrite(&count, sizeof(int), 1, stdout);
    std::fwrite(rows.data(), sizeof(double), count * 7, stdout);
    std::fwrite(masks.data(), sizeof(int), count * 4, stdout);
}
