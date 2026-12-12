# 🔌 Smart IoT & Hardware Compatibility Advisor

[![Streamlit Live App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://iot-hardware-compatibility-advisor-iu.streamlit.app/)

**Live Web Application:** [https://iot-hardware-compatibility-advisor-iu.streamlit.app/](https://iot-hardware-compatibility-advisor-iu.streamlit.app/)

**Course:** CF321 — Fundamentals of Artificial Intelligence (Project 2: Knowledge Representation & Reasoning)  
**Institution:** Faculty of Computers and Information Technology (FCIT), Innovation University  
**Academic Term:** Level 3 — Fall 2026  
**Tech Stack:** Protégé 5.6.x (OWL 2 DL), HermiT Reasoner, Python, Owlready2, Streamlit, Graphviz

---

## Team Members

| # | Student Name | Student ID |
| :- | :--- | :--- |
| 1 | **Youssef Sameh Ahmed Noby** | `24030126` |
| 2 | **Mostafa Ibrahim Abdallah** | `24030280` |
| 3 | **Mohamed Nasrallah Hassan** | `24030301` |
| 4 | **Abdelrahman Ahmad Fouad** | `24030245` |

---

## Repository Structure

```text
├── iot_advisor.owl                       # OWL 2 ontology (classes, properties, axioms, sample individuals)
├── app.py                                # Interactive Streamlit + Owlready2 bonus application
├── queries.txt                           # Copy-paste DL queries for Protégé
├── requirements.txt                      # Python dependencies (streamlit, owlready2)
├── packages.txt                          # System package (default-jre-headless) for HermiT on Streamlit Cloud
├── README.md                             # Project documentation, reproduction guide, and test cases
└── media/                                # Application screenshots
    ├── 01_dashboard_baseline.jpg
    ├── 02_dashboard_changed_fact_diff.jpg
    ├── 03_knowledge_graph_baseline.jpg
    ├── 04_knowledge_graph_changed_fact.jpg
    ├── 05_custom_pairing_proof.jpg
    ├── 06_dl_query_results.jpg
    └── 07_project_team_info.jpg
```

---

## 1. Problem Definition

* **Problem:** Prototyping IoT circuits frequently leads to hardware damage or non-functional builds caused by mismatched logic voltages (connecting a `5V` peripheral directly to a `3.3V` microcontroller pin), incompatible communication buses, or excessive current draw on microcontroller power rails.
* **Intended Users:** Engineering students, makers, and embedded/IoT developers verifying hardware combinations before wiring a circuit.
* **Knowledge Modeled:** Microcontrollers, peripherals (sensors, displays, actuators), logic voltage levels (`3.3V`, `5V`), communication protocols (`I2C`, `SPI`, `UART`, `WiFi`, `DigitalIO`), maximum current draw (in mA), and candidate hardware pairings.
* **Questions Answered by the System:**
  1. Which microcontrollers support built-in Wi-Fi?
  2. Which hardware pairings are directly plug-and-play and verified safe for I2C communication?
  3. Which pairings create a GPIO overvoltage risk or require a logic level shifter?
  4. Which peripherals draw enough current (`>= 200 mA`) to require an external power supply?
  5. Which available peripherals match specific voltage and protocol constraints (compound query)?

---

## 2. Ontology Overview (`iot_advisor.owl`)

### Class Hierarchy
* `HardwareComponent`
  * `Microcontroller` → `WifiCapableBoard` *(inferred)*
  * `Peripheral` → `Sensor`, `Display`, `Actuator`, `RequiresExternalPower` *(inferred)*
* `HardwarePairing`
  * `Safe3V3Pairing` *(inferred)*
  * `Safe5VPairing` *(inferred)*
  * `DirectPlugAndPlayPairing` *(inferred)*
  * `NeedsLevelShifterPairing` *(inferred)*
  * `GPIOOvervoltageRisk` *(inferred)*
  * `I2CReadyPairing` *(inferred)*
  * `VerifiedSafeI2CBuild` *(inferred)*
* `VoltageLevel` (`Logic_3_3V`, `Logic_5V` — asserted as `DifferentIndividuals`)
* `Protocol` (`I2C`, `SPI`, `UART`, `WiFi`, `DigitalIO`)

### Properties
| Property | Type | Domain | Range | Characteristics |
| :--- | :--- | :--- | :--- | :--- |
| `hasLogicVoltage` | Object | `HardwareComponent` | `VoltageLevel` | Functional |
| `supportsProtocol` | Object | `Microcontroller` | `Protocol` | — |
| `usesProtocol` | Object | `Peripheral` | `Protocol` | — |
| `usesController` | Object | `HardwarePairing` | `Microcontroller` | — |
| `usesPeripheral` | Object | `HardwarePairing` | `Peripheral` | — |
| `hasMaxCurrent_mA` | Data | `Peripheral` | `xsd:integer` | Functional |

### Key Logical Axioms (OWL 2 Equivalent Classes)
The ontology never manually asserts compatibility labels on any pairing. All classifications are deduced automatically by the **HermiT** reasoner from the following Equivalent Class definitions:

```text
WifiCapableBoard         ≡ Microcontroller and (supportsProtocol value WiFi)
RequiresExternalPower    ≡ Peripheral and (hasMaxCurrent_mA some xsd:integer[>= 200])
Safe3V3Pairing           ≡ HardwarePairing and (usesController some (hasLogicVoltage value Logic_3_3V)) and (usesPeripheral some (hasLogicVoltage value Logic_3_3V))
Safe5VPairing            ≡ HardwarePairing and (usesController some (hasLogicVoltage value Logic_5V)) and (usesPeripheral some (hasLogicVoltage value Logic_5V))
DirectPlugAndPlayPairing ≡ Safe3V3Pairing or Safe5VPairing
NeedsLevelShifterPairing ≡ HardwarePairing and (((usesController some (hasLogicVoltage value Logic_3_3V)) and (usesPeripheral some (hasLogicVoltage value Logic_5V))) or ((usesController some (hasLogicVoltage value Logic_5V)) and (usesPeripheral some (hasLogicVoltage value Logic_3_3V))))
GPIOOvervoltageRisk      ≡ HardwarePairing and (usesController some (hasLogicVoltage value Logic_3_3V)) and (usesPeripheral some (hasLogicVoltage value Logic_5V))
I2CReadyPairing          ≡ HardwarePairing and (usesController some (supportsProtocol value I2C)) and (usesPeripheral some (usesProtocol value I2C))
VerifiedSafeI2CBuild     ≡ DirectPlugAndPlayPairing and I2CReadyPairing
```

**Multi-Step Reasoning Chain Example:**  
`Pairing_WeatherNode` is only asserted as a `HardwarePairing` linking `ESP32_S3` (3.3V, I2C) and `BME280_Sensor` (3.3V, I2C). HermiT infers `Safe3V3Pairing` → `DirectPlugAndPlayPairing`, separately infers `I2CReadyPairing`, and combines both into **`VerifiedSafeI2CBuild`**.

---

## 3. How to Reproduce in Protégé

1. Open **Protégé Desktop** (v5.6.x).
2. Click **File → Open...** and select **`iot_advisor.owl`**.
3. *(Optional clean display)* Click **View → Render by entity IRI short name (Id)**.
4. Select **Reasoner → HermiT**, then click **Reasoner → Start reasoner** (`Ctrl + R`).
5. Confirm **Consistency**: no classes appear under `owl:Nothing` and the status bar displays `Reasoner active`.
6. Open the **Individuals by class** tab, switch the bottom-left sub-tab to **Individuals (Inferred)**, and inspect inferred memberships under `VerifiedSafeI2CBuild`, `GPIOOvervoltageRisk`, `RequiresExternalPower`, and `WifiCapableBoard`.
7. Open the **DL Query** tab, check **Instances** (uncheck `Subclasses`), and run the queries from **`queries.txt`**.

---

## 4. Test Cases (Expected vs. Actual Results)

| Test ID | Scenario / Input Change | Query / Class Checked | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Baseline: `Pairing_WeatherNode` links `ESP32_S3` (3.3V, I2C) + `BME280_Sensor` (3.3V, I2C) | `VerifiedSafeI2CBuild` | `Pairing_WeatherNode` inferred via multi-step chain (`Safe3V3Pairing` → `DirectPlugAndPlayPairing` + `I2CReadyPairing`) | `Pairing_WeatherNode` | Pass |
| **TC-02** | Baseline: `Pairing_UnsafeESP32` (3.3V + 5V) and `Pairing_SmartRelay` (3.3V + 5V) | `GPIOOvervoltageRisk` | `Pairing_UnsafeESP32`, `Pairing_SmartRelay` | `Pairing_UnsafeESP32`, `Pairing_SmartRelay` | Pass |
| **TC-03** | Baseline: `Relay_4Channel` has `hasMaxCurrent_mA = 280` | `RequiresExternalPower` | `Relay_4Channel` | `Relay_4Channel` | Pass |
| **TC-04** | **Changed-Fact Test:** Edit `BME280_Sensor` `hasLogicVoltage` from `Logic_3_3V` → `Logic_5V` and resync HermiT (`Ctrl + R`) | `VerifiedSafeI2CBuild` & `GPIOOvervoltageRisk` | `Pairing_WeatherNode` drops out of `VerifiedSafeI2CBuild` (0 instances) and enters `GPIOOvervoltageRisk` (3 instances) | `VerifiedSafeI2CBuild`: empty; `GPIOOvervoltageRisk`: `Pairing_WeatherNode`, `Pairing_UnsafeESP32`, `Pairing_SmartRelay` | Pass |
| **TC-05** | **Changed-Fact Test (Data Property):** Edit `Relay_4Channel` `hasMaxCurrent_mA` from `280` → `50` and resync HermiT | `RequiresExternalPower` | `Relay_4Channel` drops out of `RequiresExternalPower` (0 instances) | `RequiresExternalPower`: empty | Pass |

---

## 5. Integrated Application (Creativity Bonus)

**Live Demo:** [https://iot-hardware-compatibility-advisor-iu.streamlit.app/](https://iot-hardware-compatibility-advisor-iu.streamlit.app/)

`app.py` connects directly to **`iot_advisor.owl`** using **Owlready2** and executes the live **HermiT** reasoner (`sync_reasoner()`) to power an interactive **Streamlit** web application. Rather than using hardcoded business rules, the app reads HermiT's dynamically inferred OWL classes to approve or block wiring builds, recommend logic level shifters, flag external power requirements, render a live color-coded Knowledge Graph, and display a Before-vs.-After Reasoning Diff when facts are modified.

### Run Locally

**Prerequisites:** Python 3.10+ and Java Runtime Environment (JRE) for HermiT.

```bash
# 1. Install dependencies
pip install -r requirements.txt
# (On Windows if pip is not on PATH, use: py -m pip install -r requirements.txt)

# 2. Launch the web application
streamlit run app.py
# (On Windows: py -m streamlit run app.py)
```

*(Windows tip: If Java is not in your system PATH, paste the path to Protégé's bundled `jre\bin\java.exe` into the **Custom Java path** field in the app sidebar.)*

---

## 6. Application Showcase & Screenshots

### 6.1 Compatibility Dashboard — Baseline Reasoning
![Compatibility Dashboard Baseline](media/01_dashboard_baseline.jpg)  
*Figure 1: Baseline HermiT classification on `iot_advisor.owl`. The ontology passes consistency checking (`Consistent`), automatically classifies `Pairing_WeatherNode` as `VerifiedSafeI2CBuild` and `Pairing_UltrasonicBot` as `DirectPlugAndPlayPairing`, blocks both 3.3V-to-5V pairings (`Pairing_SmartRelay` and `Pairing_UnsafeESP32`) under `GPIOOvervoltageRisk`, and flags `Relay_4Channel` (280 mA) for external power.*

### 6.2 Changed-Fact Test & Live Reasoning Diff (`TC-04`)
![Changed-Fact Test and Live Reasoning Diff](media/02_dashboard_changed_fact_diff.jpg)  
*Figure 2: After switching `BME280_Sensor`'s `hasLogicVoltage` from `Logic_3_3V` to `Logic_5V` in the Changed-Fact Simulator, HermiT re-runs live. Top metrics update immediately (`Safe I2C Builds: 1 → 0`, `Overvoltage Risks: 2 → 3`), and the **Live Reasoning Diff** highlights the exact OWL classes removed (`DirectPlugAndPlayPairing`, `Safe3V3Pairing`, `VerifiedSafeI2CBuild`) and added (`GPIOOvervoltageRisk`, `NeedsLevelShifterPairing`) for `Pairing_WeatherNode`.*

### 6.3 Live Knowledge Graph — Before vs. After Fact Change
![Live Knowledge Graph Baseline](media/03_knowledge_graph_baseline.jpg)  
*Figure 3: Baseline Knowledge Graph rendered via Graphviz. Solid arrows represent asserted OWL object properties (`usesController`, `usesPeripheral`, `hasLogicVoltage`), while dashed arrows represent classes dynamically inferred by HermiT. `Pairing_WeatherNode` appears green and links to `VerifiedSafeI2CBuild` and `DirectPlugAndPlayPairing`.*

![Live Knowledge Graph After Changed Fact](media/04_knowledge_graph_changed_fact.jpg)  
*Figure 4: Updated Knowledge Graph after modifying `BME280_Sensor` to `Logic_5V`. The graph automatically re-routes `BME280_Sensor` to the `Logic_5V` node and flips `Pairing_WeatherNode` from green to red, attaching dashed `inferred type` edges to `GPIOOvervoltageRisk` and `NeedsLevelShifterPairing`.*

### 6.4 Custom Pairing Assembly & Reasoning Proof Trace
![Custom Pairing Test with Proof Trace and Subgraph](media/05_custom_pairing_proof.jpg)  
*Figure 5: Testing a newly assembled `Custom_Live_Pairing` (`Arduino_Uno` at 5V + `BME280_Sensor` at 3.3V) in memory. HermiT infers `I2CReadyPairing` and `NeedsLevelShifterPairing` (without triggering `GPIOOvervoltageRisk`, since the controller is 5V rather than 3.3V), displaying the full **Facts → OWL Axioms → Multi-Step Proof** alongside its inferred subgraph.*

### 6.5 Live DL Query Results (Matching Protégé)
![Live DL Query Results](media/06_dl_query_results.jpg)  
*Figure 6: Live query panel reproducing all five Protégé DL queries directly from the active HermiT reasoner state (`WifiCapableBoard`, `VerifiedSafeI2CBuild`, `GPIOOvervoltageRisk`, `RequiresExternalPower`, and the compound 3.3V I2C peripheral query).*

### 6.6 Academic Project & Team Information
![Project and Team Information](media/07_project_team_info.jpg)  
*Figure 7: Project overview tab listing Innovation University (FCIT), CF321 course metadata, the OWL 2 / HermiT / Owlready2 reasoning architecture, and all four team members.*
