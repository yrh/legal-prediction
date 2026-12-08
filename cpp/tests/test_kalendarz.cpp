// Test 1:1 z prototypem Pythona: każdy dzień 2020–2035 musi dać ten sam wynik.
#include "kalendarz.hpp"
#include <fstream>
#include <iostream>
#include <sstream>

int main(int argc, char** argv) {
    std::ifstream f(argc > 1 ? argv[1] : "kalendarz_wzorzec.csv");
    if (!f) { std::cerr << "brak pliku wzorca\n"; return 2; }
    std::string linia; std::getline(f, linia);
    long n = 0, bledy = 0;
    while (std::getline(f, linia)) {
        std::stringstream ss(linia); std::string d, w, k, wy;
        std::getline(ss, d, ','); std::getline(ss, w, ','); std::getline(ss, k, ','); std::getline(ss, wy, ',');
        auto t = lp::parsuj(d);
        bool ok = (lp::dzien_wolny(t) == (w == "1")) && lp::iso(lp::koniec_terminu(t)) == k &&
                  lp::iso(lp::wymagalna_od(t)) == wy;
        if (!ok && ++bledy <= 5) std::cerr << "ROZNICA " << d << "\n";
        ++n;
    }
    std::cout << (bledy ? "BLAD" : "OK") << " – " << n << " dni, różnic: " << bledy << "\n";
    return bledy ? 1 : 0;
}
