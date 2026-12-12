# Smart IoT & Hardware Compatibility Advisor

**Course:** CF321 — Fundamentals of Artificial Intelligence (Knowledge Representation & Reasoning)  
**Institution:** Faculty of Computers and Information Technology (FCIT), Innovation University  
**Tools:** Protégé 5.6.x (OWL 2 DL), HermiT Reasoner, Python, Owlready2, Streamlit

---

## Team Members

| # | Student Name | Student ID |
| :- | :--- | :--- |
| 1 | *Youssef Sameh Ahmed Noby* | *24030126* |
| 2 | *Mostafa Ibrahim Abdallah* | *24030280* |
| 3 | *Mohamed Nasrallah Hassan* | *24030301* |
| 4 | *Abdelrahman Ahmad Fouad* | *24030245* |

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

`app.py` connects directly to **`iot_advisor.owl`** using **Owlready2** and invokes the live **HermiT** reasoner to power an interactive **Streamlit** dashboard. Rather than displaying static data, the application acts directly on HermiT's inferred classes to approve/block wiring builds, recommend logic level shifters, flag external power requirements, render a live color-coded Knowledge Graph, and display a Before-vs.-After Reasoning Diff when facts are modified.

### Setup & Run Instructions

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

### Reproducing the Bonus Workflow
1. Open the app at `http://localhost:8501` and confirm `Pairing_WeatherNode` is **APPROVED — Verified Safe Direct I2C Build** on the Dashboard and green on the **Live Knowledge Graph** tab.
2. Expand **`Why did HermiT infer this?`** to inspect the asserted facts, triggered OWL axioms, and multi-step deduction chain.
3. In the left sidebar, toggle **Enable Changed-Fact Test**, select **`BME280_Sensor`**, and switch `hasLogicVoltage` to **`Logic_5V`**.
4. Observe HermiT rerun live: `Pairing_WeatherNode` flips to **BLOCKED — GPIO Overvoltage Risk**, the **Live Reasoning Diff** highlights removed/added OWL classes, and the Knowledge Graph updates from green to red.
5. Alternatively, edit and save `iot_advisor.owl` directly in Protégé and click **Reload Ontology from Disk** in the sidebar to see the app reflect the Protégé edit immediately.