#include "kalendarz.hpp"
#include <cstdio>
#include <stdexcept>

namespace lp {
using namespace std::chrono;

static Data dodaj(const Data& d, int dni) { return Data{sys_days{d} + days{dni}}; }

Data wielkanoc(int y) {
    int a = y % 19, b = y / 100, c = y % 100, dd = b / 4, e = b % 4;
    int f = (b + 8) / 25, g = (b - f + 1) / 3, h = (19 * a + b - dd - g + 15) % 30;
    int i = c / 4, k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = (a + 11 * h + 22 * l) / 451;
    int mies = (h + l - 7 * m + 114) / 31, dzien = (h + l - 7 * m + 114) % 31 + 1;
    return Data{year{y}, month{static_cast<unsigned>(mies)}, day{static_cast<unsigned>(dzien)}};
}

std::set<Data> swieta(int y) {
    auto D = [y](unsigned m, unsigned d) { return Data{year{y}, month{m}, day{d}}; };
    Data w = wielkanoc(y);
    std::set<Data> s{D(1, 1), D(1, 6), w, dodaj(w, 1), D(5, 1), D(5, 3), dodaj(w, 49), dodaj(w, 60),
                     D(8, 15), D(11, 1), D(11, 11), D(12, 25), D(12, 26)};
    if (y >= 2025) s.insert(D(12, 24));
    return s;
}

bool dzien_wolny(const Data& d) {
    weekday wd{sys_days{d}};
    if (wd == Saturday || wd == Sunday) return true;
    auto s = swieta(static_cast<int>(d.year()));
    return s.count(d) > 0;
}

Data koniec_terminu(Data t) {
    while (dzien_wolny(t)) t = dodaj(t, 1);
    return t;
}

Data wymagalna_od(const Data& t) { return dodaj(koniec_terminu(t), 1); }

Data parsuj(const std::string& s) {
    int y; unsigned m, d;
    if (std::sscanf(s.c_str(), "%d-%u-%u", &y, &m, &d) != 3) throw std::invalid_argument("data: " + s);
    Data r{year{y}, month{m}, day{d}};
    if (!r.ok()) throw std::invalid_argument("data: " + s);
    return r;
}

std::string iso(const Data& d) {
    char b[16];
    std::snprintf(b, sizeof b, "%04d-%02u-%02u", static_cast<int>(d.year()), static_cast<unsigned>(d.month()),
                  static_cast<unsigned>(d.day()));
    return b;
}

}  // namespace lp
