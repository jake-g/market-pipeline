# AI Cryptanalysis, Post-Quantum Shock & Autonomous Cyber Defense (2026–2027)

*Date: November 30, 2026 | Public Thematic Strategy Report · Abstract Relative Weights Only (`%`)*

> [!NOTE]
> **Public Research Scope:** Strictly public-market data and abstract relative
> sleeve weights (`%`). Zero personal balances, share counts, or account values.

---

## ⚡ TL;DR (Nov 30, 2026)

- **What Actually Happened vs. Rumors:** Alpöge + Claude proved the **Riemann
  Hypothesis** in Lean 4 (Nov 20; verified Nov 21), and Anthropic released **4
  theoretical quantum lattice papers** on Nov 30 targeting *structured*
  lattices (`Ring-LWE` / `ML-KEM` / `ML-DSA`) alongside a **6-week frontier
  training pause**. **CIRG & Cloudflare confirmed zero immediate threat**;
  rumors of *RSA factoring in P*, *broken Bitcoin ECC*, and *P = BQP* are
  **false**.
- **Why Markets Re-Priced Anyway:** (1) **Crypto-agility is now mandatory**
  ahead of the **Jan 1, 2027 NSA CNSA 2.0 mandate**; (2) **Polymarket** prices
  **17.5%** odds RSA-2048 is factored by end-2027 (**24.5%** by end-2028); and
  (3) live **AI zero-days** (GTIG, OpenAI/Hugging Face, Claude Mythos / Project
  Glasswing, >100K NVD CVEs) already triggered **`$71B+` in 2026 cyber M&A**.
- **Dominant Trade:** **Cybersecurity, PKI & Exposure (`CIBR`, `HACK`, `PANW`,
  `NET`, `THLLY`, `FFIV`, `TENB`, `FROG`)** is the **only pillar with positive
  expected payoff across all 5 scenarios** (`100%` of probability mass).
- **Avoid Reflexive Crypto Leverage:** Prefer clean spot **`IBIT`** over
  levered Digital Asset Treasuries (**`BMNR`**, **`MSTR`**), which amplify
  downside via a `$36B` industry unrealized-loss overhang.
- **Quantum Quality Filter:** Debunking `P = BQP` boosted quantum (`IONQ`
  +5.2% 1D / +12.5% 1W; `QTUM` +2.9%), but stick to commercial
  scale (`IONQ`, `HON`, `QTUM`) and cap pure-play PQC squeezes (`BTQ`, `LAES`,
  `ARQQ` at 175%–185% vol) to `≤5%`.

| Pillar | Nov 30 Verdict | Lead Proxies | Key Catalyst / Risk |
| :--- | :--- | :--- | :--- |
| **Cybersecurity, HSM & PKI** | 🟢 **Max Overweight** | `CIBR`, `HACK`, `PANW`, `NET`, `THLLY`, `FFIV` | Jan 1, 2027 CNSA 2.0 + mandatory crypto-agility |
| **AI Vuln & DevSecOps** | 🟢 **Overweight** | `TENB`, `FROG`, `QLYS`, `GTLB`, `S` *(ex-`VRNS` buyout)* | >100K CVEs; `OKTA`/`GTLB` (12/1) & `S` (12/3) prints |
| **Quantum & Pure-Play PQC** | 🟡 **Selective Leader OW** | `IONQ`, `QTUM`, `HON` *(cap microcaps ≤5%)* | `P = BQP` debunked; Q-safe networking demand |
| **Frontier AI & Compute** | 🟢 **Core Constructive** | `ANT`, `IBM`, `GOOG`, `MSFT`, `NVDA`, `TSM` | Test-time-compute Lean 4 scaling; `ANT` 6W pause |
| **Crypto & DATs** | 🔴 **Underweight DATs** | `IBIT` *(avoid `BMNR`, `MSTR`)* | Zero ECC break, but `$36B` DAT loss overhang |

### Thematic Pillar Quantitative Scorecard (Nov 30, 2026)

| Thematic Pillar                   | Count   | Avg 1D   | Avg 1W   | Avg YTD   | Avg RSI   | Avg vs 200MA   | Avg Sharpe   | Avg Vol 20D   |
|-----------------------------------|---------|----------|----------|-----------|-----------|----------------|--------------|---------------|
| **Crypto & DATs**                 | 8       | -0.9%    | -2.9%    | -42.4%    | 29.4      | -29.0%         | -0.66        | 71.2%         |
| **Quantum & Pure-Play PQC**       | 9       | +11.9%   | +24.1%   | -37.4%    | 40.2      | -29.4%         | -0.41        | 128.4%        |
| **Cybersecurity, HSM & PKI**      | 11      | +5.3%    | +8.7%    | +61.1%    | 64.7      | +21.6%         | 1.04         | 66.5%         |
| **AI Vuln, Exposure & DevSecOps** | 8       | +2.0%    | +6.6%    | +50.6%    | 62.9      | +45.0%         | 0.61         | 71.6%         |
| **Frontier AI & Compute**         | 6       | +4.2%    | +3.8%    | -3.4%     | 41.6      | -6.9%          | -0.16        | 66.3%         |

![Nov 2026 Cryptographic Shock Timeline](plots/01_nov2026_shock_timeline.png)
*💡 **Insight**: Between Oct 15 and Nov 30, Cyber/PKI (`NET`, `PANW`, `CIBR`) and Exposure/PKI (`TENB`, `FFIV`, `THLLY`) decoupled higher while Spot Bitcoin (`IBIT`) and levered DATs (`BMNR`, `MSTR`) sold off sharply.*

![Nov 30 Winner vs Loser Divergence](plots/02_nov30_divergence_bars.png)
*💡 **Insight**: Nov 30 and trailing 1W returns show PQC squeezes (`BTQ`, `LAES`, `ARQQ`), Frontier AI (`ANT`), and Cyber/PKI (`NET`, `PANW`, `CRWD`) leading, while Crypto/DATs (`BMNR`, `COIN`, `IBIT`, `MSTR`) lagged.*

![Pillar YTD and Drawdown](plots/09_pillar_ytd_and_drawdown.png)
*💡 **Insight**: Cyber & Exposure pillars sit `+51%` to `+61%` YTD near 52-week highs, whereas Crypto & Quantum remain `-37%` to `-42%` YTD in deep drawdowns.*

---

## 1. Fact vs. Rumor Technical Audit (Nov 20–30, 2026)

| Claim / Rumor | Status | Technical Reality | Market Impact |
| :--- | :--- | :--- | :--- |
| **Riemann Hypothesis proved by AI** | ✅ **VERIFIED** | Nov 20: Alpöge + Claude released 17M-line **Lean 4** proof of RH + GRH; kernel-verified Nov 21 by **Lean FRO & Mathlib**. | Proves AI+Lean can crack century-old math, raising priors on future cryptanalysis. |
| **Anthropic broke Ring-LWE / ML-KEM** | 🟡 **THEORETICAL** | Nov 30: 4 papers (283-pg *"Galactic quasi-polynomial quantum algorithms..."*). Targets *structured* lattices; requires non-existent CRQC & galactic overhead. | **Zero break today** (CIRG & Cloudflare). Weakens *structured* lattice confidence vs. `SLH-DSA`/`HQC`, forcing **Crypto-Agility**. |
| **RSA Factoring is in P** | ❌ **FALSE** | Zero papers or evidence; RSA-2048 remains unbroken classically. | Sparked weekend panic; Polymarket still prices **17.5%** by Dec 2027 (**24.5%** by 2028). |
| **Bitcoin / ECC cracked** | ❌ **FALSE** | `secp256k1` ECDSA/Schnorr is not lattice-based and was untouched. | Hit `IBIT`/`BMNR`/`MSTR` via FUD + existing `$36B` DAT losses; spotlights **BIP-360** & ETH **2029 PQ**. |
| **P = BQP proved at MIT** | ❌ **FALSE** | Debunked by Google Research (Tarun Kathuria) & Scott Aaronson. | If true, would crush quantum hardware (`IONQ`). Debunking sparked quantum relief bid. |
| **AI finds & chains 0-days** | ✅ **LIVE** | May GTIG 0-day; July OpenAI sandbox escape (Hugging Face); Apr–Oct **Claude Mythos / Project Glasswing** multi-OS 0-days (>100K NVD CVEs). | Immediate 2027 budget driver; catalyzed `$71B+` cyber M&A (`PANW`+CYBR; `CRWD`+`ZS`; `VRNS`). |

---

## 2. Macro Regime & Prediction-Market Tail Risk

Elevated yields (`US10Y` `4.94%`), widening HY spreads (`3.68%`), and 95th-percentile policy uncertainty reward **cash-generative cyber incumbents** over pre-profit duration.

| Macro Indicator             | Nov 30 Reading   | Cross-Asset Implication                                    |
|-----------------------------|------------------|------------------------------------------------------------|
| Fed Funds Effective (%)     | 3.88%            | Dec 9 FOMC 25bp hike priced at ~96% on Polymarket          |
| 2Y / 10Y Treasury Yields    | 4.69% / 4.94%    | Restrictive long-end rates penalize pre-profit duration    |
| HY Credit Spread (%)        | 3.68%            | Widening (+105bp 3M) — favors cash-generative leaders      |
| US Policy Uncertainty Index | 541.4            | 95th percentile (+2.1σ 5Y) — post-midterm & AI/tariff flux |
| WTI Crude / Unemployment    | $82.24 / 4.1%    | Hormuz shipping tail open; labor market resilient          |

| Polymarket Contract                   | Implied Prob   | 7D Change   | Volume   |
|---------------------------------------|----------------|-------------|----------|
| RSA-2048 Factored by Dec 2026         | **2.2%**       | —           | $52K     |
| RSA-2048 Factored by Mar 2027         | **5.1%**       | —           | $51K     |
| RSA-2048 Factored by Dec 2027         | **17.5%**      | —           | $106K    |
| RSA-2048 Factored by Dec 2028         | **24.5%**      | —           | $38K     |
| Bitcoin Replaces SHA-256 (2026)       | **2.1%**       | +0.3 pp     | $200K    |
| Next AI Millennium: Riemann           | **58.0%**      | -16.9 pp    | $468K    |
| Next AI Millennium: P vs NP           | **8.6%**       | -0.8 pp     | $181K    |
| No AI Millennium Solution by Dec 2027 | **6.2%**       | +0.4 pp     | $310K    |
| CMI Official Riemann by 2027          | **15.5%**      | +6.0 pp     | $163K    |
| Anthropic (ANT) Q4 Rev > $21.5B       | **53.5%**      | —           | $38K     |
| Anthropic > OpenAI Valuation (Dec 31) | **78.5%**      | +21.5 pp    | $142K    |
| Bitcoin Hits ≤ $55,000 in 2026        | **55.5%**      | +9.0 pp     | $10.04M  |
| Ethereum Hits ≤ $1,500 in 2026        | **51.5%**      | +3.7 pp     | $3.96M   |

![Polymarket Cryptographic & AI Formal-Math Odds](plots/03_polymarket_tail_risk.png)
*💡 **Insight**: Polymarket embeds a rising term structure on `RSA-2048 Factored` (2.2% Dec 2026 → 17.5% Dec 2027 → 24.5% Dec 2028) and 93.8% odds of another AI Millennium Prize announcement by end-2027.*

---

## 3. Pillar 1 — Crypto & Digital Asset Treasuries (`IBIT`, `BMNR`, `MSTR`, `COIN`)

- **Reflexive DAT Overhang (`BMNR`, `MSTR`):** With `BTC-USD` at **$59,536** and `ETH-USD` at **$1,663**, the top 10 corporate DATs sit on **`$36B` in unrealized losses**—**67% (`$24B`)** at **`MSTR`** (`~$11B–$14B` underwater, removed from MSCI USA) and **`BMNR`** (`6.09M ETH` = `4.98%` of supply at `~$3,380` avg cost). While `BMNR` generates **`$225M–$245M`** annualized staking yield on `5.22M` staked ETH, NAV-discount compression makes DATs far riskier than clean spot `IBIT`.
- **PQ Roadmap Asymmetry (BTC vs. ETH):**
  - **Bitcoin (`IBIT`, `MSTR`):** Draft **BIP-360 (`P2MR`)** removes Taproot's exposed key-path spend, but signature upgrades remain pending and `~1M` Satoshi-era `P2PK` coins remain exposed—posing a governance dilemma.
  - **Ethereum (`ETH-USD`, `BMNR`):** More crypto-agile for a post-lattice world—targeting **2029** via **hash-based signatures** (immune to lattice attacks, ~250x zkVM-compressed via *leanVM*) and **Account Abstraction (`EIP-8141`)** for seamless wallet key rotation.

![DAT Reflexivity Audit](plots/10_crypto_dat_reflexivity.png)
*💡 **Insight**: Since Oct 1, `CIBR` held flat/positive while `BMNR` and `MSTR` amplified spot `BTC`/`ETH` losses by ~1.5x–2.0x.*

| Ticker      | Close   | Mkt Cap   | 1D (11/30)   | 1W    | 1M     | YTD    | 52W DD   | RSI   | vs 200MA   | Fwd P/E   | P/S   | Sharpe   | Vol 20D   |
|-------------|---------|-----------|--------------|-------|--------|--------|----------|-------|------------|-----------|-------|----------|-----------|
| **BTC-USD** | $59,536 | $1.20T    | -0.7%        | -2.7% | -23.1% | -32.0% | -31.2%   | 26.9  | -17.5%     | —         | —     | -0.44    | 36.8%     |
| **ETH-USD** | $1,663  | $203.2B   | +0.5%        | -2.7% | -26.2% | -43.9% | -40.2%   | 28.1  | -21.5%     | —         | —     | -0.42    | 48.7%     |
| **SOL-USD** | $72.21  | $42.8B    | +1.2%        | +0.3% | -24.3% | -42.0% | -40.8%   | 51.7  | -17.4%     | —         | —     | -0.53    | 56.0%     |
| **IBIT**    | $32.92  | —         | -2.8%        | -4.9% | -24.1% | -33.7% | -40.6%   | 17.2  | -19.2%     | —         | —     | -0.89    | 45.3%     |
| **BMNR**    | $13.46  | $8.4B     | -3.0%        | -6.7% | -33.3% | -50.4% | -66.7%   | 28.1  | -33.1%     | 14.3x     | 67.6x | -0.74    | 101.3%    |
| **MSTR**    | $79.55  | $33.8B    | -2.5%        | -5.7% | -39.0% | -47.6% | -59.4%   | 17.1  | -39.0%     | 4.6x      | 68.4x | -0.72    | 82.9%     |
| **COIN**    | $103.91 | $27.5B    | -2.9%        | -4.5% | -27.6% | -54.1% | -62.5%   | 24.6  | -39.3%     | 40.8x     | 5.1x  | -0.92    | 70.6%     |
| **MARA**    | $5.77   | $2.2B     | +3.2%        | +3.4% | -14.8% | -35.7% | -61.1%   | 41.1  | -45.1%     | —         | 3.1x  | -0.63    | 128.0%    |

---

## 4. Pillar 2 — Quantum Computing & Pure-Play PQC (`IONQ`, `QTUM`, `RGTI`, `QBTS`, `HON`)

- **The "P = BQP Paradox":** Classical simulation (`P = BQP`) would destroy quantum hardware moats; instead, Anthropic's Nov 30 paper outlined a **quantum** lattice algorithm—debunking `P = BQP` and expanding future quantum utility (`IONQ` +5.2% 1D / +12.5% 1W; `QTUM` +2.9%).
- **Quality Chasm:** **`IONQ`** (`$173.8M` Q3 rev `+336%` YoY, `$505M–$515M` FY26 guide, `$1.2B` backlog, `$3.7B` cash + ID Quantique QKD) and **`HON`** (Quantinuum `$9.1M` Q3 rev `+233%` YoY, `$104M` bookings) anchor institutional quality. **`RGTI`** (`$1.4M` Q3 rev, `$497M` cash) and **`QBTS`** (`$4.5M` Q3 rev, `$503M` cash) have CHIPS Act runways, while microcap PQC squeezes (**`BTQ` +36.8%**, **`LAES` +27.0%**, **`ARQQ` +18.7%**) carry `175%–185%` vol.

| Ticker   | Close   | Mkt Cap   | 1D (11/30)   | 1W     | 1M     | YTD    | 52W DD   | RSI   | vs 200MA   | Fwd P/E   | P/S    | Sharpe   | Vol 20D   |
|----------|---------|-----------|--------------|--------|--------|--------|----------|-------|------------|-----------|--------|----------|-----------|
| **IONQ** | $26.26  | $12.2B    | +5.2%        | +12.5% | -12.6% | -41.5% | -63.6%   | 29.4  | -35.4%     | —         | 32.0x  | -0.55    | 133.4%    |
| **QTUM** | $123.77 | —         | +2.9%        | +2.0%  | -7.5%  | +13.6% | -26.3%   | 43.2  | -10.4%     | —         | —      | 0.31     | 67.2%     |
| **RGTI** | $8.91   | $3.1B     | +4.5%        | +10.0% | -20.8% | -59.8% | -70.4%   | 26.3  | -44.7%     | —         | 238.3x | -0.72    | 133.9%    |
| **QBTS** | $8.12   | $3.1B     | +7.1%        | +11.1% | -23.8% | -68.9% | -74.8%   | 29.1  | -54.6%     | —         | 233.8x | -0.67    | 132.1%    |
| **QUBT** | $5.07   | $1.2B     | +5.0%        | +7.4%  | -23.2% | -50.6% | -62.7%   | 26.6  | -38.7%     | —         | 60.7x  | -0.70    | 105.7%    |
| **HON**  | $228.18 | $72.4B    | -0.1%        | +2.8%  | +4.8%  | +13.4% | -11.3%   | 49.9  | +0.3%      | 23.1x     | 1.9x   | 0.40     | 37.3%     |
| **LAES** | $1.74   | $391M     | +27.0%       | +72.3% | +18.4% | -54.0% | -66.4%   | 59.2  | -34.0%     | —         | 15.9x  | -0.71    | 175.5%    |
| **ARQQ** | $16.34  | $284M     | +18.7%       | +42.1% | +3.9%  | -25.3% | -48.1%   | 48.3  | -6.1%      | —         | 261.8x | -0.40    | 185.3%    |
| **BTQ**  | $1.86   | $279M     | +36.8%       | +56.3% | -6.1%  | -63.7% | -73.8%   | 49.5  | -40.5%     | —         | —      | -0.64    | 185.0%    |

---

## 5. Pillar 3 — Cybersecurity, HSMs & Crypto-Agility (`CIBR`, `HACK`, `PANW`, `NET`, `CRWD`, `THLLY`, `FFIV`)

- **32-Day Regulatory Cliff:** Finalized **NIST IR 8547** (Oct 2026) leads directly into the **Jan 1, 2027 NSA CNSA 2.0 mandate** requiring quantum-safe National Security Systems. Because Anthropic's papers weakened *structured* lattice confidence, enterprises must buy **crypto-agile** PKI, TLS, and HSMs that can swap to `HQC` or `SLH-DSA`.
- **Platform Consolidation & Hardware Moats:**
  - **`PANW` (+10.1%):** Owns **CyberArk + Venafi** (`$21.1B` Feb 2026)—controlling enterprise PKI/Certificate Lifecycle Management.
  - **`NET` (+11.8%):** Edge hybrid PQC TLS leader; instant algorithm-switching layer.
  - **`CRWD` + `ZS` (`$43.9B` Nov 23):** `>$10B` ARR endpoint + SASE giant (`1.135 CRWD/ZS`, close late-2027/early-2028) backed by **Project Glasswing**.
  - **`THLLY` (-2.8% YTD) & `FFIV` (+28.7% YTD):** Global #1 `Luna HSM` hardware (`THLLY`) and enterprise TLS termination (`FFIV`) monetize heavier PQC key sizes directly.
  - **`CIBR` (+3.6%) & `HACK` (+3.6%):** Diversified ETF anchors without single-name M&A or print risk.

| Ticker    | Close   | Mkt Cap   | 1D (11/30)   | 1W     | 1M     | YTD     | 52W DD   | RSI   | vs 200MA   | Fwd P/E   | P/S   | Sharpe   | Vol 20D   |
|-----------|---------|-----------|--------------|--------|--------|---------|----------|-------|------------|-----------|-------|----------|-----------|
| **CIBR**  | $101.20 | —         | +3.6%        | +6.7%  | +0.2%  | +42.0%  | -8.0%    | 62.1  | +18.0%     | —         | —     | 1.05     | 48.3%     |
| **HACK**  | $128.47 | —         | +3.6%        | +6.5%  | +3.2%  | +59.8%  | -3.8%    | 66.6  | +26.9%     | —         | —     | 1.42     | 52.6%     |
| **PANW**  | $403.96 | $331.7B   | +10.1%       | +14.3% | +10.4% | +119.3% | -3.8%    | 71.5  | +41.0%     | 82.1x     | 26.6x | 2.05     | 76.1%     |
| **CRWD**  | $235.24 | $242.4B   | +8.3%        | +12.6% | -6.1%  | +100.7% | -15.6%   | 53.2  | +31.4%     | 142.2x    | 42.2x | 1.38     | 75.3%     |
| **NET**   | $331.75 | $118.9B   | +11.8%       | +14.0% | +18.2% | +68.3%  | -8.1%    | 60.6  | +28.0%     | 178.0x    | 43.5x | 0.88     | 93.5%     |
| **FTNT**  | $144.42 | $106.1B   | +3.5%        | +10.2% | +6.1%  | +81.9%  | -25.8%   | 72.4  | +8.5%      | 37.0x     | 13.5x | 1.47     | 57.7%     |
| **ZS**    | $260.46 | $42.7B    | +8.8%        | +13.6% | +9.5%  | +15.8%  | +0.0%    | 77.3  | +54.7%     | 46.2x     | 12.2x | -0.01    | 88.4%     |
| **THLLY** | $51.84  | $53.3B    | -0.8%        | +5.3%  | -0.9%  | -2.8%   | -17.3%   | 52.1  | -5.0%      | —         | 2.3x  | -0.03    | 30.7%     |
| **FFIV**  | $328.64 | $18.7B    | +1.8%        | +2.3%  | -2.9%  | +28.7%  | -31.5%   | 56.4  | -10.6%     | 16.4x     | 5.5x  | 0.78     | 45.2%     |
| **OKTA**  | $216.20 | $37.8B    | +4.2%        | +4.8%  | +3.8%  | +150.0% | -6.9%    | 68.9  | +60.6%     | 49.4x     | 12.3x | 2.38     | 91.7%     |
| **AKAM**  | $94.10  | $13.6B    | +3.8%        | +5.5%  | +1.5%  | +7.9%   | -41.6%   | 70.7  | -15.7%     | 13.6x     | 3.1x  | 0.02     | 72.2%     |

---

## 6. Pillar 4 — AI Vulnerabilities, Exposure & DevSecOps (`TENB`, `QLYS`, `RPD`, `GTLB`, `FROG`, `S`)

- **The "Bug Burning Era":** 2026's autonomous 0-day milestones (GTIG, OpenAI/Hugging Face package-proxy escape, **Claude Mythos / Project Glasswing** multi-OS exploit chains, `>100K` NVD CVEs) make exposure management and DevSecOps non-discretionary:
  - **`TENB` (+6.7% 1W, `+107.8%` YTD):** CTEM market leader (*Tenable One* + *Hexa AI*).
  - **`FROG` (`+87.1%` YTD) & `GTLB` (reports Dec 1):** Binary artifact & shift-left SCA defense against AI-generated code and package-registry exploits.
  - **`S` (`+72.6%` YTD, reports Dec 3), `QLYS`, `RPD`:** Independent endpoint/VMDR beneficiaries; note **`VRNS`** is capped near **`$49.75`** all-cash Proofpoint/Thoma Bravo buyout (`$6.3B`, H1 2027 close).

| Ticker   | Close   | Mkt Cap   | 1D (11/30)   | 1W     | 1M     | YTD     | 52W DD   | RSI   | vs 200MA   | Fwd P/E   | P/S   | Sharpe   | Vol 20D   |
|----------|---------|-----------|--------------|--------|--------|---------|----------|-------|------------|-----------|-------|----------|-----------|
| **TENB** | $48.89  | $5.1B     | +3.6%        | +6.7%  | -3.7%  | +107.8% | -5.6%    | 60.7  | +57.8%     | 19.8x     | 4.8x  | 1.25     | 85.4%     |
| **QLYS** | $210.51 | $7.3B     | +2.0%        | +6.5%  | -6.1%  | +58.4%  | -8.6%    | 53.1  | +49.1%     | 24.1x     | 10.2x | 0.76     | 96.0%     |
| **RPD**  | $17.29  | $1.2B     | +1.3%        | +12.4% | +4.4%  | +13.7%  | -3.6%    | 64.1  | +76.0%     | 9.5x      | 1.4x  | 0.07     | 84.1%     |
| **VRNS** | $49.54  | $5.7B     | -0.1%        | +0.3%  | +1.4%  | +51.0%  | -1.2%    | 66.5  | +32.4%     | 115.8x    | 8.0x  | 0.89     | 4.4%      |
| **GTLB** | $46.22  | $7.7B     | +1.4%        | +5.5%  | -14.5% | +23.2%  | -20.3%   | 45.1  | +30.7%     | 44.5x     | 7.3x  | 0.15     | 38.4%     |
| **FROG** | $116.89 | $14.6B    | +4.8%        | +9.6%  | +23.8% | +87.1%  | +0.0%    | 56.6  | +52.5%     | 87.6x     | 22.7x | 1.09     | 146.6%    |
| **S**    | $25.89  | $9.0B     | +2.4%        | +5.7%  | +2.9%  | +72.6%  | -1.4%    | 60.8  | +39.5%     | 56.2x     | 8.2x  | 0.97     | 80.0%     |
| **CHKP** | $169.06 | $17.3B    | +0.3%        | +6.2%  | +11.1% | -8.9%   | -14.8%   | 96.6  | +22.3%     | 15.3x     | 6.3x  | -0.32    | 38.0%     |

---

## 7. Pillar 5 — Frontier AI & Compute (`ANT`, `IBM`, `GOOG`, `MSFT`, `NVDA`, `TSM`)

- **`ANT` ($106.45, +15.9% Nov 30):** Post-`$107B+` IPO, Anthropic proved **AI + Lean 4** formal discovery (Riemann + Lattice papers) and rallied ~16% despite CEO Dario Amodei's **6-week pretraining pause** (Polymarket prices **53.5%** odds Q4 rev >`$21.5B` and **78.5%** `ANT > OpenAI` valuation).
- **`IBM` & Compute (`NVDA`, `TSM`, `GOOG`, `MSFT`):** `IBM` co-authored `ML-KEM`/`ML-DSA` and runs **IBM Quantum Safe** + QPUs; formal proof verification scales **test-time compute**, supporting silicon/cloud backlog.

| Ticker   | Close   | Mkt Cap   | 1D (11/30)   | 1W     | 1M     | YTD    | 52W DD   | RSI   | vs 200MA   | Fwd P/E   | P/S   | Sharpe   | Vol 20D   |
|----------|---------|-----------|--------------|--------|--------|--------|----------|-------|------------|-----------|-------|----------|-----------|
| **ANT**  | $106.45 | $1.42T    | +15.9%       | +21.5% | —      | —      | +0.0%    | —     | —          | 186.5x    | 40.3x | —        | —         |
| **IBM**  | $245.24 | $231.8B   | -1.1%        | +5.3%  | -4.2%  | -14.9% | -24.5%   | 50.7  | +1.9%      | 18.5x     | 3.3x  | -0.44    | 33.6%     |
| **GOOG** | $291.78 | $3.59T    | +7.1%        | +4.4%  | +4.9%  | -6.8%  | -26.8%   | 53.2  | -12.5%     | 18.9x     | 7.6x  | -0.37    | 43.1%     |
| **MSFT** | $487.20 | $3.62T    | -1.1%        | -1.1%  | -6.5%  | +1.6%  | -12.2%   | 20.2  | +9.7%      | 20.1x     | 10.4x | -0.12    | 38.4%     |
| **NVDA** | $152.55 | $3.68T    | +1.4%        | -7.6%  | -25.5% | -18.0% | -36.2%   | 39.2  | -24.6%     | 9.2x      | 10.2x | -0.35    | 127.6%    |
| **TSM**  | $365.37 | $1.89T    | +3.4%        | +0.5%  | -10.0% | +21.2% | -24.8%   | 44.6  | -9.1%      | 15.6x     | 0.4x  | 0.49     | 88.7%     |

---

## 8. Cross-Pillar Correlation, Valuation & Risk-Return

![EWMA Correlation Heatmap](plots/04_ewma_correlation_heatmap.png)
*💡 **Insight**: `CIBR ↔ IBIT` (`+0.53`) and `THLLY ↔ SPY` (`+0.24`) confirm Cyber/HSMs diversify crypto FUD, whereas `BMNR ↔ IBIT` (`+0.90`) shows pure levered overlap.*

![Valuation vs Growth](plots/11_valuation_vs_growth.png)
*💡 **Insight**: `NVDA` (9.2x Fwd P/E) and `TSM` (15.6x) anchor high-growth value, while profitable Cyber/Exposure leaders (`TENB` 19.8x, `QLYS` 24.1x, `FTNT` 37.0x, `PANW` 82.1x) justify premiums via durable security spend.*

![Technical Regime Map](plots/05_technical_regime_map.png)
*💡 **Insight**: Cyber/Exposure names hold constructive momentum above 200DMAs; Crypto/DATs and speculative quantum pure-plays sit oversold below trend.*

![Risk-Return Frontier](plots/06_risk_return_frontier.png)
*💡 **Insight**: Cyber/PKI (`CIBR`, `HACK`, `PANW`, `OKTA`, `TENB`, `FFIV`) dominates 1Y Sharpe at roughly half the volatility of microcap quantum (`LAES`, `ARQQ`, `BTQ`) and DATs (`BMNR`, `MSTR`).*

---

## 9. Backfilled News Topic Velocity (2024–2026)

| Tracked News Topic                 | Total Archive (2024–26)   | Nov 2026   | Nov 18–30 Shock   | Nov Sentiment   | Tone               |
|------------------------------------|---------------------------|------------|-------------------|-----------------|--------------------|
| **Riemann Hypothesis**             | 381                       | 177        | 177               | +0.059          | 🟢 Constructive    |
| **AI Cryptanalysis**               | 202                       | 156        | 152               | +0.034          | ⚪ Mixed / Neutral |
| **AI Safety Pause**                | 676                       | 129        | 124               | +0.011          | ⚪ Mixed / Neutral |
| **Post-Quantum Cryptography**      | 622                       | 133        | 109               | +0.035          | ⚪ Mixed / Neutral |
| **AI Formal Math**                 | 214                       | 85         | 83                | +0.026          | ⚪ Mixed / Neutral |
| **Software Supply Chain Security** | 482                       | 78         | 68                | +0.017          | ⚪ Mixed / Neutral |
| **AI Vulnerability Discovery**     | 290                       | 81         | 63                | +0.014          | ⚪ Mixed / Neutral |
| **Lattice Cryptography**           | 304                       | 72         | 62                | +0.061          | 🟢 Constructive    |
| **RSA Factoring**                  | 237                       | 63         | 55                | +0.005          | ⚪ Mixed / Neutral |
| **Elliptic Curve Cryptography**    | 262                       | 58         | 55                | +0.005          | ⚪ Mixed / Neutral |
| **Bitcoin Quantum Resistance**     | 176                       | 53         | 37                | +0.019          | ⚪ Mixed / Neutral |
| **AI Zero-Day Exploits**           | 190                       | 70         | 34                | +0.039          | ⚪ Mixed / Neutral |
| **P vs BQP**                       | 66                        | 29         | 26                | +0.083          | 🟢 Constructive    |
| **Vulnerability Management**       | 559                       | 43         | 19                | +0.053          | 🟢 Constructive    |
| **Agentic AI Security**            | 239                       | 35         | 16                | +0.029          | ⚪ Mixed / Neutral |
| **Crypto Agility**                 | 229                       | 18         | 6                 | -0.004          | ⚪ Mixed / Neutral |

![News Topic Velocity and Sentiment](plots/07_news_velocity_sentiment.png)
*💡 **Insight**: All 16 newly added `config.py` topics captured the Nov 18–30 shock surge (`4,229` total historical articles indexed across 2024–2026).*

---

## 10. Five-Scenario Matrix & Abstract Sleeve Templates

![Strategic Scenario Decision Tree](plots/08_scenario_decision_tree.png)
*💡 **Insight**: Scenario tree mapping 2027 cryptographic & AI-security triggers to relative sector actions.*

| Scenario (12–18M Prob) | Trigger | Crypto (`IBIT`/`BMNR`) | Quantum (`IONQ`/`QTUM`) | Cyber & PKI (`CIBR`/`PANW`/`NET`/`THLLY`) | Frontier AI (`ANT`/`NVDA`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **A. Theoretical Only (~50%)** | CNSA 2.0 hits Jan 1; no practical break | 🟡 Neutral (`IBIT` > DATs) | 🟢 Leaders (`IONQ`, `QTUM`) | 🟢 **Strong Outperform** | 🟢 Outperform |
| **B. Lattice Weakens (~25%)** | NIST accelerates `HQC`/`SLH-DSA` | 🟡 ETH > BTC on PQ agility | 🟢 Bullish QKD (`IONQ`, `IBM`) | 🟢 **Max Outperform** (`NET`, `PANW`, `THLLY`, `FFIV`) | 🟢 Outperform |
| **C. Classical RSA/ECC Break (~12%)** | `rsa_2048_factored` >40% | 🔴 **Severe Drawdown** | 🟡 Mixed | 🟢 **Emergency Surge** | 🟡 Volatile |
| **D. Q-Day < 2030 (~8%)** | Logical-qubit leap | 🔴 **Bearish Unmigrated BTC** | 🟢 **Parabolic Re-Rating** | 🟢 **Strong Outperform** | 🟢 Positive |
| **E. P = BQP (~5% Tail)** | Classical simulates BQP | 🔴 **Severe Drawdown** | 🔴 **Hardware Collapse** | 🟢 **Emergency Surge** | 🟢 **Max Outperform** (`NVDA`, `ANT`) |

![Abstract Sleeve Templates](plots/12_sleeve_allocations.png)
*💡 **Insight**: Stylized 100% relative sleeve templates keep 70%–85% of risk anchored in Cyber ETFs, PKI/HSMs, and Exposure/DevSecOps, capping microcap quantum/PQC (`≤5%`) and avoiding DAT leverage.*

### 2027 Monitoring Playbook & Upcoming Earnings
1. **Dec 1–3, 2026 Prints:** **`OKTA`** & **`GTLB`** (Dec 1) and **`S`** (Dec 3) — first post-Nov 30 cyber demand & CNSA 2.0 pipeline reads.
2. **Jan 1, 2027:** **NSA CNSA 2.0** hard acquisition gate (`PANW`, `THLLY`, `FFIV`, `IBM`, `NET`).
3. **Mid-Jan 2027:** End of Anthropic's **6-week training pause** + Q4 rev (`$21.5B` Polymarket bar).
4. **Live Tripwires (`config.py`):** `rsa_2048_factored` (alert >`30%`), `BIP-360` / `EIP-8141` governance, and `CRWD`/`ZS` + `Proofpoint`/`VRNS` deal clearances.

| Next Earnings   | Ticker   | Pillar                        | Close   |
|-----------------|----------|-------------------------------|---------|
| 2026-12-01      | **GTLB** | AI Vuln, Exposure & DevSecOps | $46.22  |
| 2026-12-01      | **OKTA** | Cybersecurity, HSM & PKI      | $216.20 |
| 2026-12-03      | **S**    | AI Vuln, Exposure & DevSecOps | $25.89  |
| 2027-01-12      | **BMNR** | Crypto & DATs                 | $13.46  |
| 2027-01-26      | **FFIV** | Cybersecurity, HSM & PKI      | $328.64 |
| 2027-01-27      | **IBM**  | Frontier AI & Compute         | $245.24 |
| 2027-01-27      | **MSFT** | Frontier AI & Compute         | $487.20 |
| 2027-01-28      | **HON**  | Quantum & Pure-Play PQC       | $228.18 |
| 2027-02-02      | **QLYS** | AI Vuln, Exposure & DevSecOps | $210.51 |
| 2027-02-03      | **GOOG** | Frontier AI & Compute         | $291.78 |
| 2027-02-03      | **TENB** | AI Vuln, Exposure & DevSecOps | $48.89  |
| 2027-02-04      | **FTNT** | Cybersecurity, HSM & PKI      | $144.42 |
| 2027-02-04      | **MSTR** | Crypto & DATs                 | $79.55  |
| 2027-02-09      | **NET**  | Cybersecurity, HSM & PKI      | $331.75 |
| 2027-02-09      | **VRNS** | AI Vuln, Exposure & DevSecOps | $49.54  |
| 2027-02-10      | **RPD**  | AI Vuln, Exposure & DevSecOps | $17.29  |
| 2027-02-11      | **COIN** | Crypto & DATs                 | $103.91 |
| 2027-02-11      | **FROG** | AI Vuln, Exposure & DevSecOps | $116.89 |

---
*Data Engine: All metrics computed from `market_data/` as of `2026-11-30` (`λ = 0.94` EWMA correlation). Strictly public research.*
