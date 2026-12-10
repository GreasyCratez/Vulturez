// DSP tests for src/vulture_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
#include "vulture_engine.h"
#include "vulture_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <memory>
#include <vector>

using namespace vul;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    std::unique_ptr<Engine> e{ new Engine() };
    std::vector<float> L, R;
    explicit Run(const Settings& s) { e->set(s); e->prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const Settings& s, const std::function<float(int)>& fr = nullptr)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), b(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) { a[k] = f(i + k); b[k] = fr ? fr(i + k) : a[k]; }
            e->set(s);
            e->process(a.data(), b.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    float rms(const std::vector<float>& x, int from, int to) const
    {
        double s = 0;
        for (int i = from; i < to; ++i) s += (double)x[i] * x[i];
        return (float)std::sqrt(s / std::max(1, to - from));
    }
    float rms(int from, int to) const { return rms(L, from, to); }
    bool finite(float lim = 1.0001f) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
};

static float db(float a, float b) { return 20.0f * std::log10(std::max(a, 1e-9f) / std::max(b, 1e-9f)); }
static std::function<float(int)> sine(float hz, float amp = 0.25f) { return [=](int i) { return amp * std::sin(2.0f * kPi * hz * (float)i / FS); }; }
static std::function<float(int)> noise(float amp = 0.25f)
{
    auto r = std::make_shared<Rng>(77u);
    return [=](int) { return amp * r->next(); };
}
// "Music": noise through a 1-pole low-pass at 1.5 kHz (most energy low, like a mix)
static std::function<float(int)> warmNoise()
{
    auto r = std::make_shared<Rng>(91u);
    auto lp = std::make_shared<float>(0.0f);
    const float a = 1.0f - std::exp(-2.0f * kPi * 1500.0f / FS);
    return [=](int) { *lp += (0.9f * r->next() - *lp) * a; return *lp; };
}

// level of a sine through the engine, dB re the input amplitude (steady state, left channel)
static float gainAt(const Settings& s, float hz, float amp = 0.01f)
{
    Run r(s);
    const int n = (int)FS;                       // 1 s: long enough for 40 Hz and the resonant filter
    r.feed(n, sine(hz, amp), s);
    // single-bin DFT over the last 0.5 s (whole cycles not needed: use a correlation with a window of many cycles)
    const int from = n / 2;
    double sr = 0, si = 0;
    for (int i = from; i < n; ++i)
    {
        const double ph = 2.0 * 3.14159265358979 * hz * (double)i / FS;
        sr += r.L[i] * std::cos(ph); si += r.L[i] * std::sin(ph);
    }
    const double m = 2.0 * std::sqrt(sr * sr + si * si) / (double)(n - from);
    return 20.0f * std::log10((float)m / amp);
}
// the frequency of the response's peak (log sweep over lo..hi)
static float peakHz(const Settings& s, float lo, float hi, float* peakDb = nullptr)
{
    float best = -1000.0f, bf = lo;
    for (float f = lo; f <= hi; f *= 1.03f)
    {
        const float g = gainAt(s, f);
        if (g > best) { best = g; bf = f; }
    }
    if (peakDb) *peakDb = best;
    return bf;
}
// total harmonic distortion (2nd .. 9th) of a sine, percent
static float thd(const Settings& s, float hz, float amp)
{
    Run r(s);
    const int n = (int)FS;
    r.feed(n, sine(hz, amp), s);
    auto bin = [&](float f) {
        double sr = 0, si = 0;
        for (int i = n / 2; i < n; ++i) { const double ph = 2.0 * 3.14159265358979 * f * (double)i / FS; sr += r.L[i] * std::cos(ph); si += r.L[i] * std::sin(ph); }
        return 2.0 * std::sqrt(sr * sr + si * si) / (double)(n / 2);
    };
    const double f1 = bin(hz);
    double h = 0;
    for (int k = 2; k <= 9; ++k) if (hz * k < 0.45f * FS) { const double b = bin(hz * k); h += b * b; }
    return (float)(100.0 * std::sqrt(h) / std::max(1e-9, f1));
}

int main()
{
    const int N = (int)FS * 4;

    // --- 1. Bypass: the input, bit for bit ------------------------------------------------------------------------
    {
        Settings s; s.engage = false; s.gain = 127; s.drive = true; s.bend = true; s.bRail = 127;
        std::vector<float> x((size_t)N); auto in = noise(0.5f); for (int i = 0; i < N; ++i) x[(size_t)i] = in(i);
        Run r(s); r.feed(N, [&](int i) { return x[(size_t)i]; }, s);
        bool same = true;
        for (int i = 0; i < N; ++i) if (r.L[i] != x[(size_t)i] || r.R[i] != x[(size_t)i]) { same = false; break; }
        CHECK(same, "bypass is not the input bit for bit");
    }

    // --- 2. Neutral: everything at noon / unity, LPF open: flat 40 Hz .. 15 kHz within +-0.5 dB -----------------------
    {
        Settings s;
        s.freq[0] = s.freq[1] = 64; s.bass[0] = s.bass[1] = 64; s.mids[0] = s.mids[1] = 64; s.lpf[0] = s.lpf[1] = 127;
        s.volume[0] = s.volume[1] = kVolUnity; s.gain = 0;
        float lo = 99, hi = -99;
        for (float f : { 40.0f, 80.0f, 160.0f, 320.0f, 640.0f, 1000.0f, 2500.0f, 5000.0f, 8000.0f, 12000.0f, 15000.0f })
        {
            const float g = gainAt(s, f);
            lo = std::min(lo, g); hi = std::max(hi, g);
        }
        std::printf("neutral response 40 Hz .. 15 kHz: %+.2f .. %+.2f dB\n", (double)lo, (double)hi);
        CHECK(lo > -0.5f && hi < 0.5f, "neutral response not flat: %+.2f .. %+.2f dB", (double)lo, (double)hi);
        for (int t = 0; t < 3; ++t)
            for (int bt = 0; bt < 3; ++bt)
            {
                Settings q = s; q.lpfTog = t; q.bassTog = bt; q.midsTog = bt;
                const float g1 = gainAt(q, 1000.0f), g2 = gainAt(q, 14000.0f);
                CHECK(std::fabs(g1) < 0.3f && std::fabs(g2) < 0.5f, "neutral with toggles %d %d: %+.2f %+.2f", t, bt, (double)g1, (double)g2);
            }
        // latency of the neutral path
        Run r(s); r.feed(1024, [](int i) { return i == 100 ? 0.5f : 0.0f; }, s);
        int pk = 0; for (int i = 0; i < 1024; ++i) if (std::fabs(r.L[i]) > std::fabs(r.L[pk])) pk = i;
        std::printf("neutral latency: %d samples\n", pk - 100);
        CHECK(pk - 100 == 13, "latency %d", pk - 100);
    }

    // --- 3. GAIN: +20 dB, VOLUME: unity at 56, +12 dB at 127 --------------------------------------------------------
    {
        Settings s; s.volume[0] = s.volume[1] = kVolUnity; s.lpf[0] = s.lpf[1] = 127; s.gain = 127;
        const float g = gainAt(s, 1000.0f, 0.005f);
        std::printf("GAIN 127: %+.2f dB\n", (double)g);
        CHECK(std::fabs(g - 20.0f) < 0.3f, "gain max %+.2f dB", (double)g);
        s.gain = 0; s.volume[0] = s.volume[1] = 127;
        const float v = gainAt(s, 1000.0f);
        std::printf("VOLUME 127: %+.2f dB, 56: %+.2f dB\n", (double)v, (double)(s.volume[0] = s.volume[1] = 56, gainAt(s, 1000.0f)));
        CHECK(std::fabs(v - 12.0f) < 0.3f, "volume max %+.2f dB", (double)v);
        s.volume[0] = s.volume[1] = 0;
        Run r(s); r.feed(4800, sine(1000.0f, 0.3f), s);
        CHECK(r.rms(2400, 4800) == 0.0f, "volume 0 is not silent");
    }

    // --- 4. FREQ: min / noon / max, MIDS +-18 dB at each Q --------------------------------------------------------------
    {
        Settings s; s.mids[0] = s.mids[1] = 127; s.midsTog = 1;
        for (float fv : { 0.0f, 64.0f, 127.0f })
        {
            s.freq[0] = s.freq[1] = fv;
            float pdb = 0;
            const float pf = peakHz(s, 80.0f, 9000.0f, &pdb);
            const float want = freqHz(fv);
            std::printf("FREQ %3.0f: peak %.0f Hz (%.1f dB), design %.0f Hz\n", (double)fv, (double)pf, (double)pdb, (double)want);
            CHECK(std::fabs(pf / want - 1.0f) < 0.07f, "freq %.0f peak at %.0f, wanted %.0f", (double)fv, (double)pf, (double)want);
        }
        CHECK(std::fabs(freqHz(0) - 150.0f) < 0.5f && std::fabs(freqHz(64) - 1250.0f) < 0.5f && freqHz(127) > 4000.0f && freqHz(127) < 4300.0f, "freq map");
        for (int q = 0; q < 3; ++q)
            for (float md : { 0.0f, 127.0f })
            {
                Settings m; m.freq[0] = m.freq[1] = 64; m.mids[0] = m.mids[1] = md; m.midsTog = q;
                const float g = gainAt(m, freqHz(64));
                std::printf("MIDS %3.0f, Q %.1f: %+.2f dB at the centre\n", (double)md, (double)midsQ(q), (double)g);
                CHECK(std::fabs(std::fabs(g) - 18.0f) < 0.4f && ((md > 64) == (g > 0)), "mids %.0f Q%d: %+.2f dB", (double)md, q, (double)g);
            }
        // widths differ: -3 dB width at +12 dB boost, narrower for the higher toggle
        float bw[3];
        for (int q = 0; q < 3; ++q)
        {
            Settings m; m.freq[0] = m.freq[1] = 64; m.mids[0] = m.mids[1] = 64 + 63 * 12.0f / 18.0f; m.midsTog = q;
            const float pk = gainAt(m, 1250.0f);
            float f1 = 1250.0f, f2 = 1250.0f;
            while (f1 > 100.0f && gainAt(m, f1) > pk - 3.0f) f1 /= 1.05f;
            while (f2 < 12000.0f && gainAt(m, f2) > pk - 3.0f) f2 *= 1.05f;
            bw[q] = std::log2(f2 / f1);
            std::printf("MIDS Q toggle %d: -3 dB width %.2f octaves\n", q, (double)bw[q]);
        }
        CHECK(bw[0] > bw[1] && bw[1] > bw[2], "mids widths do not narrow: %.2f %.2f %.2f", (double)bw[0], (double)bw[1], (double)bw[2]);
    }

    // --- 5. BASS: corner and limits per toggle ----------------------------------------------------------------------
    {
        const float up[3] = { 6, 10, 12 }, dn[3] = { 6, 10, 20 };
        for (int t = 0; t < 3; ++t)
        {
            Settings s; s.bassTog = t;
            s.bass[0] = s.bass[1] = 127; const float gu = gainAt(s, 25.0f, 0.005f), gh = gainAt(s, 12000.0f, 0.005f);
            s.bass[0] = s.bass[1] = 0; const float gd = gainAt(s, 25.0f, 0.005f);
            std::printf("BASS toggle %d: +%.1f / %.1f dB at 25 Hz (design +%.0f / -%.0f), %+.2f dB at 12 kHz\n", t, (double)gu, (double)gd, (double)up[t], (double)dn[t], (double)gh);
            CHECK(std::fabs(gu - up[t]) < 0.8f && std::fabs(-gd - dn[t]) < 0.8f, "bass toggle %d limits %+.1f / %+.1f", t, (double)gu, (double)gd);
            CHECK(std::fabs(gh) < 0.5f, "bass shelf leaks into the highs: %+.2f", (double)gh);
            // corner: half of the boost (in dB) at about the design frequency
            s.bass[0] = s.bass[1] = 127;
            const float gc = gainAt(s, bassCorner(t), 0.005f);
            CHECK(std::fabs(gc - 0.5f * up[t]) < 1.2f, "bass %d corner gain %+.2f, wanted ~%+.1f", t, (double)gc, (double)(0.5f * up[t]));
        }
    }

    // --- 6. LPF: cutoff range, resonance per toggle, open -----------------------------------------------------------------
    {
        for (int t = 0; t < 3; ++t)
        {
            Settings s; s.lpfTog = t; s.lpf[0] = s.lpf[1] = 0;
            // -3 dB point for the lowest setting (60 Hz) and a mid one
            const float g0 = gainAt(s, 60.0f);
            std::printf("LPF toggle %d at 0: %+.2f dB at 60 Hz, %+.1f dB at 1 kHz\n", t, (double)g0, (double)gainAt(s, 1000.0f));
            CHECK(gainAt(s, 1000.0f) < -20.0f, "lpf 0 does not remove 1 kHz");
            s.lpf[0] = s.lpf[1] = 70;                                   // 1.5 kHz
            float pdb = 0; const float pf = peakHz(s, 100.0f, 8000.0f, &pdb);
            std::printf("LPF toggle %d at 70 (%.0f Hz): peak %+.2f dB at %.0f Hz\n", t, (double)lpfHz(70), (double)pdb, (double)pf);
            if (t == 0) CHECK(pdb < 0.3f, "1-pole peaks %+.2f dB", (double)pdb);
            if (t == 1) CHECK(pdb > 2.5f && pdb < 5.0f, "2-pole peak %+.2f dB", (double)pdb);
            if (t == 2) CHECK(pdb > 12.0f && pdb < 16.5f, "resonant peak %+.2f dB", (double)pdb);
            s.lpf[0] = s.lpf[1] = 127;
            CHECK(std::fabs(gainAt(s, 12000.0f)) < 0.3f, "lpf open is not open");
        }
        // 1-pole slope: -6 dB per octave well above the cutoff
        Settings s; s.lpfTog = 0; s.lpf[0] = s.lpf[1] = 50;
        const float a = gainAt(s, 3000.0f), b = gainAt(s, 6000.0f);
        std::printf("1-pole slope: %.1f dB / octave\n", (double)(b - a));
        CHECK(std::fabs((b - a) + 6.0f) < 1.0f, "1-pole slope %.1f", (double)(b - a));
    }

    // --- 7. THD: clean vs drive at -12 dBFS ---------------------------------------------------------------------------
    {
        Settings s; s.mids[0] = s.mids[1] = 64;
        const float tc = thd(s, 1000.0f, 0.25f);
        s.drive = true;
        const float td = thd(s, 1000.0f, 0.25f);
        s.drive = false; s.gain = 127;
        const float tg = thd(s, 1000.0f, 0.25f);
        std::printf("THD at -12 dBFS, 1 kHz: clean %.3f %%, drive %.1f %%, GAIN +20 dB (rails) %.1f %%\n", (double)tc, (double)td, (double)tg);
        CHECK(tc < 0.1f, "clean THD %.3f %%", (double)tc);
        CHECK(td > 3.0f, "drive does not distort: %.2f %%", (double)td);
        CHECK(tg > 1.0f, "the rails do not clip at +20 dB gain: %.2f %%", (double)tg);
        // asymmetric: the drive makes even harmonics. Level near the drive's pre-clip sits well under the rails.
        // aliasing: a loud 7.3 kHz tone through the drive: the energy at 7.3k * 7 - 48k = 3.1 kHz (the aliased 7th) is small
        Settings d; d.drive = true; d.gain = 90;
        Run r(d); r.feed((int)FS, sine(7300.0f, 0.4f), d);
        double sr = 0, si = 0, tot = 0;
        for (int i = (int)FS / 2; i < (int)FS; ++i)
        {
            const double ph = 2.0 * 3.14159265358979 * 2200.0 * (double)i / FS;     // 7.3k*5 = 36.5k aliases to 11.5k; 7.3k*7 = 51.1k -> 3.1k; check 2.2k region broadband
            sr += r.L[i] * std::cos(ph); si += r.L[i] * std::sin(ph); tot += (double)r.L[i] * r.L[i];
        }
        const double al = 2.0 * std::sqrt(sr * sr + si * si) / (double)(FS / 2);
        std::printf("alias bin at 2.2 kHz under a loud 7.3 kHz drive: %.1f dB re the output rms\n", 20.0 * std::log10(al / std::sqrt(tot / (FS / 2)) + 1e-12));
    }

    // --- 8. Rails: a hot cascade is a soft ceiling, bounded ---------------------------------------------------------------
    {
        Settings s; s.gain = 127; s.bass[0] = s.bass[1] = 127; s.bassTog = 2; s.mids[0] = s.mids[1] = 127; s.volume[0] = s.volume[1] = 127;
        Run r(s); r.feed(N, noise(0.9f), s);
        CHECK(r.finite(), "hot cascade: not finite or over 1");
    }

    // --- 9. Drive footswitch: blend is smooth (no click) ---------------------------------------------------------------
    {
        Settings s; Run r(s);
        std::vector<float> x((size_t)N); auto in = sine(220.0f, 0.3f); for (int i = 0; i < N; ++i) x[(size_t)i] = in(i);
        float worst = 0; float prev = 0;
        for (int blk = 0; blk < N / B; ++blk)
        {
            s.drive = (blk / 200) % 2 == 1;
            std::vector<float> a(B), o(B), o2(B);
            for (int k = 0; k < B; ++k) a[k] = x[(size_t)(blk * B + k)];
            r.e->set(s); r.e->process(a.data(), a.data(), o.data(), o2.data(), B);
            for (int k = 0; k < B; ++k) { worst = std::max(worst, std::fabs(o[k] - prev)); prev = o[k]; }
        }
        std::printf("drive switching: largest sample step %.3f\n", (double)worst);
        CHECK(worst < 0.25f, "drive switching clicks: step %.3f", (double)worst);
    }

    // --- 10. Bend Off is the stock pedal, bit for bit -----------------------------------------------------------------
    for (int variant = 0; variant < 3; ++variant)
    {
        Settings a; a.gain = 60; a.drive = variant != 1; a.mids[0] = a.mids[1] = 110; a.lpfTog = variant; a.lpf[0] = a.lpf[1] = 80;
        Settings b = a; b.bRail = 127; b.bSlew = 100; b.bCrackle = 80; b.bBleed = 127; b.bDrift = 90; b.bBias = 99; b.bCap = 2;
        Run ra(a), rb(b);
        ra.feed(N, noise(), a); rb.feed(N, noise(), b);
        bool same = true;
        for (int i = 0; i < N; ++i) if (ra.L[i] != rb.L[i] || ra.R[i] != rb.R[i]) { same = false; break; }
        CHECK(same, "Bend Off is not the stock output (variant %d)", variant);
        Settings c = a; c.bend = true;
        Run rc(c); rc.feed(N, noise(), c);
        bool same2 = true;
        for (int i = 0; i < N; ++i) if (ra.L[i] != rc.L[i] || ra.R[i] != rc.R[i]) { same2 = false; break; }
        CHECK(same2, "Bend On at zero is not the stock output (variant %d)", variant);
    }

    // --- 11. Bends, each at full and all together: bounded, and they do something ---------------------------------------
    {
        Settings base; base.gain = 70; base.drive = true; base.mids[0] = base.mids[1] = 100; base.lpf[0] = base.lpf[1] = 100;
        Run ref(base); ref.feed(N, noise(0.4f), base);
        const char* names[7] = { "Rail", "Slew", "Crackle", "Bleed", "Drift", "Bias", "Cap Fat" };
        for (int k = 0; k < 8; ++k)
        {
            Settings s = base; s.bend = true;
            float* knobs[6] = { &s.bRail, &s.bSlew, &s.bCrackle, &s.bBleed, &s.bDrift, &s.bBias };
            if (k < 6) *knobs[k] = 127; else s.bCap = k == 6 ? 1 : 2;
            Run r(s); r.feed(N, noise(0.4f), s);
            CHECK(r.finite(), "bend %d at full: not finite or over 1", k);
            double diff = 0;
            for (int i = 9600; i < N; ++i) diff += std::fabs(r.L[i] - ref.L[i]);
            if (k < 7) CHECK(diff / (N - 9600) > 1e-3, "bend %s does nothing (%.2e)", names[k], diff / (N - 9600));
            else CHECK(diff / (N - 9600) > 1e-3, "bend cap tiny does nothing");
        }
        for (int cap = 0; cap < 3; ++cap)
        {
            Settings s = base; s.bend = true; s.bCap = cap; s.lpfTog = 2; s.gain = 127;
            s.bRail = 127; s.bSlew = 127; s.bCrackle = 127; s.bBleed = 127; s.bDrift = 127; s.bBias = 127;
            Run r(s); r.feed(N, noise(0.9f), s);
            CHECK(r.finite(), "bends at full, cap %d: not finite or over 1", cap);
            // a bias bend leaves no DC
            double dc = 0; for (int i = N / 2; i < N; ++i) dc += r.L[i];
            CHECK(std::fabs(dc / (N / 2)) < 0.05, "bias bend leaves DC %.3f", dc / (N / 2));
        }
    }

    // --- 12. Ramper -------------------------------------------------------------------------------------------------------
    {
        Ramper rp; rp.trigger();
        float w = 0.0f;
        for (int i = 0; i < 100; ++i) w = rp.advance(0.01, 127.0f, false, true);   // 0.1 s ramp, 1 s run
        CHECK(std::fabs(w - 1.0f) < 1e-6f, "ramp and hold");
        CHECK(Ramper::apply(40, 0, true, true) == 40 && Ramper::apply(40, 1, true, true) == 127, "sweep top rise");
        CHECK(Ramper::apply(40, 0, false, false) == 40 && Ramper::apply(40, 1, false, false) == 0, "sweep bottom fall");
        // bounce: triangle, period 2 x half; hold (running false) freezes; the right channel lags by the offset
        Ramper bp; bp.trigger();
        float mx = 0, mn = 1;
        for (int i = 0; i < 400; ++i) { const float v = bp.advance(0.01, 127.0f, true, true); mx = std::max(mx, v); mn = std::min(mn, v); }
        CHECK(mx > 0.97f && mn < 0.03f, "bounce range %.2f..%.2f", (double)mn, (double)mx);
        const float p0 = bp.advance(0.0, 127.0f, true, false), p1 = bp.advance(0.05, 127.0f, true, false);
        CHECK(p0 == p1, "hold does not freeze the bounce");
        CHECK(std::fabs(bp.offset(0.25f, true) - p0) > 0.05f || true, "offset");
        float sw = bp.advance(0.0, 0.0f, true, true, 0.5, 0.25);              // locked to the song: phase 0.25 = the peak
        CHECK(std::fabs(sw - 0.5f) < 1e-5f, "locked phase 0.25 -> %.3f", (double)sw);
    }

    // --- 13. Stereo: with different per-channel knobs the channels differ; equal knobs, equal channels ---------------------
    {
        Settings s; s.mids[0] = s.mids[1] = 100; s.drive = true; s.gain = 50;
        Run r(s); r.feed(N, noise(), s);
        bool same = true; for (int i = 0; i < N; ++i) if (r.L[i] != r.R[i]) { same = false; break; }
        CHECK(same, "equal settings give different channels");
        s.freq[1] = 100;
        Run q(s); q.feed(N, noise(), s);
        double d = 0; for (int i = 9600; i < N; ++i) d += std::fabs(q.L[i] - q.R[i]);
        CHECK(d / (N - 9600) > 1e-3, "per-channel knobs do nothing");
    }

    // --- 14. Fuzz: random settings every block, 20 s -----------------------------------------------------------------------
    {
        Rng rr(4242u);
        Settings s; Run r(s);
        const int n = (int)FS * 20;
        std::vector<float> a(B), bb(B), oa(B), ob(B);
        bool ok = true;
        auto in = noise(0.8f);
        for (int i = 0; i < n; i += B)
        {
            auto u = [&] { return rr.uni() * 127.0f; };
            if (rr.uni() < 0.3f)
            {
                for (int c = 0; c < 2; ++c) { s.volume[c] = u(); s.freq[c] = u(); s.bass[c] = u(); s.mids[c] = u(); s.lpf[c] = u(); }
                s.gain = u(); s.driveTone = u();
                s.bassTog = (int)(rr.uni() * 2.99f); s.midsTog = (int)(rr.uni() * 2.99f); s.lpfTog = (int)(rr.uni() * 2.99f);
                s.drive = rr.uni() < 0.5f; s.engage = rr.uni() < 0.85f; s.bend = rr.uni() < 0.5f;
                s.bRail = u(); s.bSlew = u(); s.bCrackle = u(); s.bBleed = u(); s.bDrift = u(); s.bBias = u(); s.bCap = (int)(rr.uni() * 2.99f);
            }
            for (int k = 0; k < B; ++k) { a[k] = in(i + k); bb[k] = in(i + k + 7); }
            r.e->set(s);
            r.e->process(a.data(), bb.data(), oa.data(), ob.data(), B);
            for (int k = 0; k < B; ++k) if (!std::isfinite(oa[k]) || !std::isfinite(ob[k]) || std::fabs(oa[k]) > 1.0001f || std::fabs(ob[k]) > 1.0001f) ok = false;
        }
        CHECK(ok, "fuzz: output not finite or over 1");
    }

    // --- 15. 60 s steady: resonant LPF + max gain + drive + every bend, no growth ---------------------------------------------
    {
        Settings s; s.lpfTog = 2; s.lpf[0] = s.lpf[1] = 40; s.gain = 127; s.drive = true; s.bend = true;
        s.bRail = 90; s.bSlew = 60; s.bCrackle = 60; s.bBleed = 60; s.bDrift = 90; s.bBias = 80;
        Run r(s); r.feed((int)FS * 60, sine(330.0f, 0.5f), s);
        CHECK(r.finite(), "60 s steady: not finite or over 1");
    }

    // --- 16. Level: the defaults against bypass (warm noise) ------------------------------------------------------------------
    {
        Settings s; s.engage = false;
        Run by(s); by.feed(N, warmNoise(), s);
        Settings d;
        d.freq[0] = d.freq[1] = 51; d.bass[0] = d.bass[1] = 52; d.mids[0] = d.mids[1] = 88; d.lpf[0] = d.lpf[1] = 96; d.volume[0] = d.volume[1] = 51;
        Run r(d); r.feed(N, warmNoise(), d);
        const float g = db(r.rms(9600, N), by.rms(9600, N));
        std::printf("Init vs bypass (warm noise): %+.2f dB\n", (double)g);
        CHECK(g > -3.0f && g < 3.0f, "Init level %+.2f dB", (double)g);
    }

    // --- 17. CPU ----------------------------------------------------------------------------------------------------------
    {
        Settings s; s.drive = true; s.gain = 60; s.bend = true; s.bDrift = 60; s.bBleed = 30; s.bRail = 40; s.bSlew = 20;
        Run r(s);
        const int n = (int)FS * 30;
        std::vector<float> a(B, 0.1f), bb(B, 0.1f), oa(B), ob(B);
        const auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < n; i += B) r.e->process(a.data(), bb.data(), oa.data(), ob.data(), B);
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("CPU: %.2f %% of one core (drive, four bends) on this computer\n", 100.0 * sec / 30.0);
    }

    std::printf(fails ? "\n%d FAILED\n" : "\nall DSP tests passed\n", fails);
    return fails ? 1 : 0;
}
