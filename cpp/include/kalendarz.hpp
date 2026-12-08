// kalendarz.hpp – terminy wg art. 111 § 1 i art. 115 KC (port 1:1 z walidator/walidator_egzekucji.py)
#pragma once
#include <chrono>
#include <set>
#include <string>

namespace lp {

using Data = std::chrono::year_month_day;

Data wielkanoc(int rok);                       // algorytm Meeusa/Jonesa/Butchera (gregoriański)
std::set<Data> swieta(int rok);                // dni ustawowo wolne (ustawa z 18.01.1951; 24.12 od 2025)
bool dzien_wolny(const Data& d);               // sobota, niedziela albo święto
Data koniec_terminu(Data t);                   // przesunięcie na najbliższy dzień roboczy (art. 115 KC)
Data wymagalna_od(const Data& t);              // pierwszy dzień zaległości raty płatnej „do t”

Data parsuj(const std::string& iso);           // "RRRR-MM-DD"
std::string iso(const Data& d);

}  // namespace lp
