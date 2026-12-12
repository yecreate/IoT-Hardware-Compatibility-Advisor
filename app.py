import os
from pathlib import Path
import streamlit as st
import owlready2
from owlready2 import (
    World,
    sync_reasoner,
    FunctionalProperty,
    ThingClass,
    OwlReadyInconsistentOntologyError,
)

st.set_page_config(
    page_title="Smart IoT & Hardware Compatibility Advisor | FCIT - IU",
    page_icon="🔌",
    layout="wide",
)

# Project & Team Metadata
PROJECT_INFO = {
    "university": "Innovation University (IU)",
    "faculty": "Faculty of Computers and Information Technology (FCIT)",
    "course": "CF321 — Fundamentals of Artificial Intelligence",
    "project": "Project 2 — Knowledge Representation and Reasoning",
    "term": "Level 3 | Fall 2026",
    "live_url": "https://iot-hardware-compatibility-advisor-iu.streamlit.app/",
}

TEAM_MEMBERS = [
    {"#": 1, "Student Name": "Youssef Sameh Ahmed Noby", "Student ID": "24030126"},
    {"#": 2, "Student Name": "Mostafa Ibrahim Abdallah", "Student ID": "24030280"},
    {"#": 3, "Student Name": "Mohamed Nasrallah Hassan", "Student ID": "24030301"},
    {"#": 4, "Student Name": "Abdelrahman Ahmad Fouad", "Student ID": "24030245"},
]

# Exact OWL 2 Manchester axioms from the ontology (displayed in the Reasoning Proof Trace)
AXIOM_REFERENCE = {
    "WiFiCapableBoard": (
        "Microcontroller and (supportsProtocol value WiFi)",
        "Board is a Microcontroller that supports the WiFi protocol.",
    ),
    "WifiCapableBoard": (
        "Microcontroller and (supportsProtocol value WiFi)",
        "Board is a Microcontroller that supports the WiFi protocol.",
    ),
    "RequiresExternalPower": (
        "Peripheral and (hasMaxCurrent_mA some xsd:integer[>= 200])",
        "Peripheral draws 200 mA or more, exceeding safe microcontroller pin limits.",
    ),
    "Safe3V3Pairing": (
        "HardwarePairing and (usesController some (hasLogicVoltage value Logic_3_3V)) and (usesPeripheral some (hasLogicVoltage value Logic_3_3V))",
        "Both controller and peripheral operate at 3.3V logic.",
    ),
    "Safe5VPairing": (
        "HardwarePairing and (usesController some (hasLogicVoltage value Logic_5V)) and (usesPeripheral some (hasLogicVoltage value Logic_5V))",
        "Both controller and peripheral operate at 5V logic.",
    ),
    "DirectPlugAndPlayPairing": (
        "Safe3V3Pairing or Safe5VPairing",
        "Inferred automatically via union of Safe3V3Pairing and Safe5VPairing (matching logic voltages).",
    ),
    "NeedsLevelShifterPairing": (
        "HardwarePairing and ((3.3V Controller + 5V Peripheral) or (5V Controller + 3.3V Peripheral))",
        "Controller and peripheral use mismatched logic voltages (3.3V vs. 5V).",
    ),
    "GPIOOvervoltageRisk": (
        "HardwarePairing and (usesController some (hasLogicVoltage value Logic_3_3V)) and (usesPeripheral some (hasLogicVoltage value Logic_5V))",
        "A 5V peripheral connected to a 3.3V microcontroller risks damaging the 3.3V input pins.",
    ),
    "I2CReadyPairing": (
        "HardwarePairing and (usesController some (supportsProtocol value I2C)) and (usesPeripheral some (usesProtocol value I2C))",
        "Both controller and peripheral support the shared I2C communication bus.",
    ),
    "VerifiedSafeI2CBuild": (
        "DirectPlugAndPlayPairing and I2CReadyPairing",
        "Multi-step inference: combines DirectPlugAndPlayPairing AND I2CReadyPairing.",
    ),
}

KEY_PAIRING_INFERENCES = [
    "VerifiedSafeI2CBuild",
    "DirectPlugAndPlayPairing",
    "Safe3V3Pairing",
    "Safe5VPairing",
    "I2CReadyPairing",
    "NeedsLevelShifterPairing",
    "GPIOOvervoltageRisk",
]


# --- Ontology Helpers ---
def find_ontology_file() -> Path | None:
    folder = Path(__file__).parent
    for name in ("iot_advisor.owl", "iot_advisor.rdf"):
        candidate = folder / name
        if candidate.exists():
            return candidate
    return None


def find_entity(onto, world, *names):
    for name in names:
        entity = onto[name]
        if entity is not None:
            return entity
        entity = world.search_one(iri=f"*#{name}")
        if entity is not None:
            return entity
    return None


def get_prop_list(ind, prop) -> list:
    if prop is None:
        return []
    val = getattr(ind, prop.python_name, None)
    if val is None:
        return []
    return val if isinstance(val, list) else [val]


def set_prop_value(ind, prop, value):
    if prop is None:
        return
    if FunctionalProperty in prop.is_a:
        setattr(ind, prop.python_name, value)
    else:
        setattr(ind, prop.python_name, [value])


def get_named_classes(ind, indirect: bool = True) -> set[str]:
    source = ind.INDIRECT_is_a if indirect else ind.is_a
    return {c.name for c in source if isinstance(c, ThingClass) and c.name != "Thing"}


def evaluate_verdict(inferred: set[str], periph_inferred: set[str]) -> tuple[str, str, str, list[str]]:
    """Turns reasoner-derived OWL classes into visible engineering decisions."""
    actions = []

    if "GPIOOvervoltageRisk" in inferred:
        status = "error"
        short_label = "BLOCKED (Overvoltage Risk)"
        headline = "BLOCKED — GPIO Overvoltage Risk (3.3V Board + 5V Peripheral)"
        actions.append("Insert a 3.3V ↔ 5V bi-directional logic level shifter before wiring.")
    elif "NeedsLevelShifterPairing" in inferred:
        status = "warning"
        short_label = "CAUTION (Level Shifter)"
        headline = "CAUTION — Voltage Mismatch (Level Shifter Required)"
        actions.append("Add a logic level shifter between the microcontroller and peripheral.")
    elif "VerifiedSafeI2CBuild" in inferred:
        status = "success"
        short_label = "APPROVED (Verified Safe I2C)"
        headline = "APPROVED — Verified Safe Direct I2C Build"
        actions.append("Safe for direct SDA/SCL wiring (matching logic voltage + shared I2C bus).")
    elif "DirectPlugAndPlayPairing" in inferred:
        status = "success"
        short_label = "APPROVED (Plug & Play)"
        headline = "APPROVED — Direct Plug-and-Play Voltage Match"
        actions.append("Logic voltages match; connect directly according to pinout.")
    else:
        status = "info"
        short_label = "INCOMPLETE"
        headline = "INCOMPLETE — Missing Voltage or Protocol Facts"
        actions.append("Check that both components have voltage and protocol assertions.")

    if "RequiresExternalPower" in periph_inferred:
        actions.append(
            "⚡ External Power Required: Peripheral draws ≥ 200 mA — power via dedicated supply, not controller pins."
        )

    return status, short_label, headline, actions


def run_reasoning(
    onto_path: Path,
    override_periph: str | None = None,
    override_voltage: str | None = None,
    override_current: int | None = None,
    custom_ctrl: str | None = None,
    custom_periph: str | None = None,
) -> dict:
    world = World()
    # Cross-platform binary load (avoids Windows '/D:/...' URI bug in owlready2)
    with open(onto_path.resolve(), "rb") as f:
        onto = world.get_ontology(onto_path.resolve().as_uri()).load(fileobj=f)

    p_volt = find_entity(onto, world, "hasLogicVoltage")
    p_supp = find_entity(onto, world, "supportsProtocol")
    p_uses = find_entity(onto, world, "usesProtocol")
    p_ctrl = find_entity(onto, world, "usesController")
    p_peri = find_entity(onto, world, "usesPeripheral")
    p_curr = find_entity(onto, world, "hasMaxCurrent_mA")

    # Apply live changed-fact override (if active)
    if override_periph:
        target = find_entity(onto, world, override_periph)
        if target is not None:
            if override_voltage:
                v_ind = find_entity(onto, world, override_voltage)
                if v_ind is not None:
                    set_prop_value(target, p_volt, v_ind)
            if override_current is not None:
                set_prop_value(target, p_curr, int(override_current))

    # Optionally insert a temporary pairing for the Custom Pairing tab
    custom_pairing_name = None
    if custom_ctrl and custom_periph:
        pairing_cls = find_entity(onto, world, "HardwarePairing")
        c_ind = find_entity(onto, world, custom_ctrl)
        pe_ind = find_entity(onto, world, custom_periph)
        if pairing_cls and c_ind and pe_ind:
            custom_pairing_name = "Custom_Live_Pairing"
            new_pair = pairing_cls(custom_pairing_name)
            set_prop_value(new_pair, p_ctrl, c_ind)
            set_prop_value(new_pair, p_peri, pe_ind)

    # Record ASSERTED-ONLY classes BEFORE running HermiT (for truthful proof traces)
    asserted_before = {
        ind.name: get_named_classes(ind, indirect=False) for ind in world.individuals()
    }

    # Run the real HermiT reasoner
    try:
        with onto:
            sync_reasoner(world, debug=0)
        inconsistent = [c.name for c in world.inconsistent_classes()]
        consistent = len(inconsistent) == 0
    except OwlReadyInconsistentOntologyError as exc:
        return {"consistent": False, "error": f"Ontology is logically inconsistent: {exc}"}

    cls_mcu = find_entity(onto, world, "Microcontroller")
    cls_periph = find_entity(onto, world, "Peripheral")
    cls_pairing = find_entity(onto, world, "HardwarePairing")
    cls_volt = find_entity(onto, world, "VoltageLevel")

    voltages = sorted([v.name for v in cls_volt.instances()]) if cls_volt else []

    mcus = {}
    if cls_mcu:
        for m in sorted(cls_mcu.instances(), key=lambda x: x.name):
            all_cls = get_named_classes(m, indirect=True)
            asserted_cls = asserted_before.get(m.name, set())
            mcus[m.name] = {
                "voltage": [v.name for v in get_prop_list(m, p_volt)],
                "protocols": sorted([p.name for p in get_prop_list(m, p_supp)]),
                "asserted": sorted(asserted_cls),
                "inferred": sorted(all_cls),
                "newly_inferred": sorted(all_cls - asserted_cls - {"HardwareComponent"}),
            }

    peripherals = {}
    if cls_periph:
        for p in sorted(cls_periph.instances(), key=lambda x: x.name):
            curr_vals = get_prop_list(p, p_curr)
            all_cls = get_named_classes(p, indirect=True)
            asserted_cls = asserted_before.get(p.name, set())
            peripherals[p.name] = {
                "voltage": [v.name for v in get_prop_list(p, p_volt)],
                "protocols": sorted([pr.name for pr in get_prop_list(p, p_uses)]),
                "current_mA": curr_vals[0] if curr_vals else None,
                "asserted": sorted(asserted_cls),
                "inferred": sorted(all_cls),
                "newly_inferred": sorted(all_cls - asserted_cls - {"HardwareComponent", "Peripheral"}),
            }

    pairings = {}
    if cls_pairing:
        for pair in sorted(cls_pairing.instances(), key=lambda x: x.name):
            ctrls = [c.name for c in get_prop_list(pair, p_ctrl)]
            pers = [p.name for p in get_prop_list(pair, p_peri)]
            all_cls = get_named_classes(pair, indirect=True)
            asserted_cls = asserted_before.get(pair.name, set())
            newly_inf = all_cls - asserted_cls

            per_inf = set()
            for pn in pers:
                per_inf.update(peripherals.get(pn, {}).get("inferred", []))

            status, short_label, headline, actions = evaluate_verdict(all_cls, per_inf)
            pairings[pair.name] = {
                "name": pair.name,
                "is_custom": pair.name == custom_pairing_name,
                "controllers": ctrls,
                "peripherals": pers,
                "asserted": sorted(asserted_cls),
                "inferred": sorted(all_cls),
                "newly_inferred": sorted(newly_inf),
                "periph_inferred": sorted(per_inf),
                "status": status,
                "short_label": short_label,
                "headline": headline,
                "actions": actions,
            }

    def class_instances(*names):
        cls = find_entity(onto, world, *names)
        return sorted([i.name for i in cls.instances()]) if cls else []

    dl_queries = [
        (
            "Wi-Fi Capable Microcontrollers",
            "WifiCapableBoard",
            class_instances("WiFiCapableBoard", "WifiCapableBoard"),
        ),
        (
            "Verified Safe I2C Builds (Multi-Step Inference)",
            "VerifiedSafeI2CBuild",
            class_instances("VerifiedSafeI2CBuild"),
        ),
        (
            "GPIO Overvoltage Risk Pairings (3.3V Board + 5V Peripheral)",
            "GPIOOvervoltageRisk",
            class_instances("GPIOOvervoltageRisk"),
        ),
        (
            "Peripherals Requiring External Power (≥ 200 mA)",
            "RequiresExternalPower",
            class_instances("RequiresExternalPower"),
        ),
        (
            "3.3V I2C Peripherals (Compound Query)",
            "Peripheral and (hasLogicVoltage value Logic_3_3V) and (usesProtocol value I2C)",
            sorted(
                [
                    name
                    for name, info in peripherals.items()
                    if "Logic_3_3V" in info["voltage"] and "I2C" in info["protocols"]
                ]
            ),
        ),
    ]

    return {
        "consistent": consistent,
        "inconsistent_classes": inconsistent,
        "voltages": voltages,
        "mcus": mcus,
        "peripherals": peripherals,
        "pairings": pairings,
        "dl_queries": dl_queries,
    }


def render_proof_trace(pairing: dict, mcus: dict, peripherals: dict):
    """Renders the Facts -> Axioms -> Inferred Classes reasoning chain."""
    st.markdown("**1. Asserted Input Facts (Before Reasoning)**")
    st.markdown(f"- `{pairing['name']}` asserted class: `{', '.join(pairing['asserted']) or 'HardwarePairing'}`")
    for c_name in pairing["controllers"]:
        c = mcus.get(c_name, {})
        st.markdown(
            f"- `usesController`: **`{c_name}`** → Voltage: `{', '.join(c.get('voltage', []))}` | "
            f"Protocols: `{', '.join(c.get('protocols', []))}`"
        )
    for p_name in pairing["peripherals"]:
        p = peripherals.get(p_name, {})
        curr_txt = f"{p['current_mA']} mA" if p.get("current_mA") is not None else "N/A"
        st.markdown(
            f"- `usesPeripheral`: **`{p_name}`** → Voltage: `{', '.join(p.get('voltage', []))}` | "
            f"Protocols: `{', '.join(p.get('protocols', []))}` | Max Current: `{curr_txt}`"
        )

    st.markdown("**2. OWL Equivalent-Class Axioms Triggered by HermiT**")
    triggered = [c for c in KEY_PAIRING_INFERENCES if c in pairing["newly_inferred"]]
    if not triggered:
        st.caption("No compatibility axioms were triggered for this pairing.")
    else:
        for cls_name in triggered:
            axiom_str, explanation = AXIOM_REFERENCE.get(cls_name, ("OWL Equivalent Class", ""))
            st.markdown(f"- **`{cls_name}`** — {explanation}")
            st.code(axiom_str, language="text")

    if "RequiresExternalPower" in pairing["periph_inferred"]:
        ax, exp = AXIOM_REFERENCE["RequiresExternalPower"]
        st.markdown(f"- **`RequiresExternalPower`** *(on peripheral)* — {exp}")
        st.code(ax, language="text")

    st.markdown("**3. Multi-Step Reasoning Summary**")
    if "VerifiedSafeI2CBuild" in pairing["newly_inferred"]:
        base_safe = "Safe3V3Pairing" if "Safe3V3Pairing" in pairing["newly_inferred"] else "Safe5VPairing"
        st.success(
            f"Chain: `{base_safe}` → `DirectPlugAndPlayPairing`  **AND**  `I2CReadyPairing`  ⇒  **`VerifiedSafeI2CBuild`**"
        )
    elif "GPIOOvervoltageRisk" in pairing["newly_inferred"]:
        st.error(
            "Chain: 3.3V Controller + 5V Peripheral  ⇒  **`NeedsLevelShifterPairing`** + **`GPIOOvervoltageRisk`**"
        )
    elif "NeedsLevelShifterPairing" in pairing["newly_inferred"]:
        st.warning("Chain: Mismatched Logic Voltages  ⇒  **`NeedsLevelShifterPairing`**")
    elif "DirectPlugAndPlayPairing" in pairing["newly_inferred"]:
        base_safe = "Safe3V3Pairing" if "Safe3V3Pairing" in pairing["newly_inferred"] else "Safe5VPairing"
        st.success(f"Chain: `{base_safe}`  ⇒  **`DirectPlugAndPlayPairing`**")


def build_knowledge_graph(results: dict, selected_pairings: list[str]) -> str:
    """Builds a Graphviz DOT string visualizing facts + HermiT inferences."""
    lines = [
        "digraph IoTOntology {",
        '  rankdir=LR;',
        '  bgcolor="transparent";',
        '  node [fontname="Helvetica", fontsize=11, fontcolor="#111111", style="filled,rounded", shape=box];',
        '  edge [fontname="Helvetica", fontsize=9, color="#adb5bd", fontcolor="#d0d7de"];',
    ]

    added_nodes = set()

    def add_node(node_id: str, label: str, fill: str, border: str, extra: str = ""):
        if node_id in added_nodes:
            return
        added_nodes.add(node_id)
        safe_label = label.replace('"', "'")
        lines.append(
            f'  "{node_id}" [label="{safe_label}", fillcolor="{fill}", color="{border}", penwidth=1.8 {extra}];'
        )

    status_colors = {
        "success": ("#d4edda", "#28a745"),
        "error": ("#f8d7da", "#dc3545"),
        "warning": ("#fff3cd", "#ffc107"),
        "info": ("#e2e3e5", "#6c757d"),
    }

    for pname in selected_pairings:
        p = results["pairings"].get(pname)
        if not p:
            continue

        fill, border = status_colors.get(p["status"], ("#e2e3e5", "#6c757d"))
        add_node(pname, f"{pname}\\n[{p['short_label']}]", fill, border)

        # Controllers
        for cname in p["controllers"]:
            cinfo = results["mcus"].get(cname, {})
            v_txt = ", ".join(cinfo.get("voltage", []))
            add_node(cname, f"MCU: {cname}\\n({v_txt})", "#d1ecf1", "#17a2b8")
            lines.append(f'  "{pname}" -> "{cname}" [label="usesController"];')
            for v in cinfo.get("voltage", []):
                v_fill = "#e8f4f8" if "3_3" in v else "#fdecea"
                add_node(v, v, v_fill, "#868e96", 'shape=diamond style="filled"')
                lines.append(f'  "{cname}" -> "{v}" [label="hasLogicVoltage"];')

        # Peripherals
        for pername in p["peripherals"]:
            peinfo = results["peripherals"].get(pername, {})
            v_txt = ", ".join(peinfo.get("voltage", []))
            curr = peinfo.get("current_mA")
            curr_str = f", {curr} mA" if curr is not None else ""
            needs_pwr = "RequiresExternalPower" in peinfo.get("inferred", [])
            per_border = "#dc3545" if needs_pwr else "#7952b3"
            add_node(pername, f"Peripheral: {pername}\\n({v_txt}{curr_str})", "#e9e2f8", per_border)
            lines.append(f'  "{pname}" -> "{pername}" [label="usesPeripheral"];')
            for v in peinfo.get("voltage", []):
                v_fill = "#e8f4f8" if "3_3" in v else "#fdecea"
                add_node(v, v, v_fill, "#868e96", 'shape=diamond style="filled"')
                lines.append(f'  "{pername}" -> "{v}" [label="hasLogicVoltage"];')
            if needs_pwr:
                inf_id = "INF_RequiresExternalPower"
                add_node(
                    inf_id,
                    "Inferred Class:\\nRequiresExternalPower",
                    "#fff9db",
                    "#f08c00",
                    'style="filled,dashed"',
                )
                lines.append(
                    f'  "{pername}" -> "{inf_id}" [label="inferred type", style=dashed, color="#ffa94d", fontcolor="#ffd8a8"];'
                )

        # Highlight top inferred classes for the pairing (yellow dashed = Protégé inferred style)
        shown_infs = [
            c
            for c in ("VerifiedSafeI2CBuild", "DirectPlugAndPlayPairing", "GPIOOvervoltageRisk", "NeedsLevelShifterPairing")
            if c in p["newly_inferred"]
        ]
        for inf_cls in shown_infs:
            inf_id = f"INF_{inf_cls}"
            is_risk = inf_cls in ("GPIOOvervoltageRisk", "NeedsLevelShifterPairing")
            inf_border = "#ff6b6b" if is_risk else "#51cf66"
            lbl_color = "#ffc9c9" if is_risk else "#b2f2bb"
            add_node(
                inf_id,
                f"Inferred Class:\\n{inf_cls}",
                "#fff9db",
                inf_border,
                'style="filled,dashed"',
            )
            lines.append(
                f'  "{pname}" -> "{inf_id}" [label="inferred type", style=dashed, color="{inf_border}", fontcolor="{lbl_color}", penwidth=1.6];'
            )

    lines.append("}")
    return "\n".join(lines)


# ========================
# UI LAYOUT
# ========================
st.title("🔌 Smart IoT & Hardware Compatibility Advisor")
st.caption(
    f"{PROJECT_INFO['university']} • {PROJECT_INFO['faculty']} | "
    f"{PROJECT_INFO['course']} ({PROJECT_INFO['project']})"
)

with st.expander("💡 Quick Non-Technical Guide (For Any Reviewer)", expanded=False):
    st.markdown(
        """
        This system acts as an **automated safety & compatibility checker** using **OWL 2 logical rules** (no hardcoded `if/else` lookup tables):
        - **Logic Voltage (`3.3V` vs. `5V`):** Think of plugging a `110V` appliance into a `220V` wall socket. Connecting a `5V` sensor directly to a `3.3V` controller causes **`GPIOOvervoltageRisk`**; matching voltages qualify as **`DirectPlugAndPlayPairing`**.
        - **Communication Protocol (`I2C`, `SPI`, `WiFi`):** Think of two devices needing to speak the same language. If both use `I2C` *and* match voltage, HermiT infers **`VerifiedSafeI2CBuild`** in a multi-step deduction.
        - **Current Draw (`hasMaxCurrent_mA`):** Any peripheral drawing **`≥ 200 mA`** is automatically classified under **`RequiresExternalPower`** so it isn't powered from delicate microcontroller pins.
        """
    )

onto_path = find_ontology_file()
if onto_path is None:
    st.error("Could not find `iot_advisor.owl` (or `iot_advisor.rdf`) in the same folder as `app.py`.")
    st.stop()

# Sidebar: Controls, Live Fact Modifier, Disk Reload, Team Credits
with st.sidebar:
    st.header("🧪 Live Demo Controls")
    st.write(f"Ontology file: **`{onto_path.name}`**")

    custom_java = st.text_input(
        "Optional: Custom Java path (Windows)",
        value=os.environ.get("JAVA_EXE", ""),
        placeholder=r"C:\...\Protege-5.6.9\jre\bin\java.exe",
    )
    if custom_java.strip():
        owlready2.JAVA_EXE = custom_java.strip()

    if st.button("🔄 Reload Ontology from Disk", use_container_width=True):
        st.session_state.pop("baseline_results", None)
        st.rerun()

    st.divider()
    st.subheader("Changed-Fact Simulator")
    st.caption("Edit a peripheral fact below to rerun HermiT and view the live Before-vs.-After reasoning diff.")

    # Cache baseline HermiT run so the UI stays fast and can compute diffs cleanly
    if "baseline_results" not in st.session_state:
        with st.spinner("Loading baseline ontology & running HermiT..."):
            st.session_state.baseline_results = run_reasoning(onto_path)

    baseline = st.session_state.baseline_results
    if not baseline.get("consistent"):
        st.error(baseline.get("error", "Baseline ontology is inconsistent!"))
        st.stop()

    enable_override = st.toggle("Enable Changed-Fact Test", value=False)
    override_periph = None
    override_voltage = None
    override_current = None

    if enable_override and baseline["peripherals"]:
        periph_names = list(baseline["peripherals"].keys())
        default_idx = periph_names.index("BME280_Sensor") if "BME280_Sensor" in periph_names else 0
        override_periph = st.selectbox("Peripheral to Modify", periph_names, index=default_idx)

        orig = baseline["peripherals"][override_periph]
        volt_options = baseline["voltages"] or ["Logic_3_3V", "Logic_5V"]
        orig_v = orig["voltage"][0] if orig["voltage"] else volt_options[0]
        v_idx = volt_options.index(orig_v) if orig_v in volt_options else 0

        override_voltage = st.radio(
            "Logic Voltage (`hasLogicVoltage`)",
            volt_options,
            index=v_idx,
            horizontal=True,
        )
        orig_c = int(orig["current_mA"]) if orig["current_mA"] is not None else 15
        override_current = st.number_input(
            "Max Current (`hasMaxCurrent_mA`)",
            min_value=1,
            max_value=2000,
            value=orig_c,
            step=10,
        )

    st.divider()
    st.markdown(f"**🎓 {PROJECT_INFO['university']}**")
    st.caption(f"{PROJECT_INFO['faculty']}\n\n{PROJECT_INFO['course']} ({PROJECT_INFO['term']})")
    with st.expander("👥 Team Members (4)", expanded=False):
        for member in TEAM_MEMBERS:
            st.caption(f"**{member['#']}. {member['Student Name']}** — `{member['Student ID']}`")

# Run HermiT only if changed-fact override is active; otherwise reuse cached baseline
if enable_override and override_periph:
    with st.spinner("Re-running HermiT on modified facts..."):
        results = run_reasoning(
            onto_path,
            override_periph=override_periph,
            override_voltage=override_voltage,
            override_current=override_current,
        )
else:
    results = baseline

if not results.get("consistent"):
    st.error(results.get("error", "Modified ontology is logically inconsistent!"))
    st.stop()

# Main Navigation Tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "📊 Compatibility Dashboard",
        "🕸️ Live Knowledge Graph",
        "🛠️ Test Custom Pairing",
        "🔍 DL Query Results",
        "🎓 Project & Team",
    ]
)

# --- TAB 1: DASHBOARD + LIVE DIFF + PROOF TRACE ---
with tab1:
    base_safe_count = len(baseline["dl_queries"][1][2])
    curr_safe_count = len(results["dl_queries"][1][2])
    base_risk_count = len(baseline["dl_queries"][2][2])
    curr_risk_count = len(results["dl_queries"][2][2])
    base_pwr_count = len(baseline["dl_queries"][3][2])
    curr_pwr_count = len(results["dl_queries"][3][2])

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Ontology Consistency", "Consistent ✅")
    m2.metric(
        "Safe I2C Builds",
        curr_safe_count,
        delta=curr_safe_count - base_safe_count if enable_override else None,
    )
    m3.metric(
        "Overvoltage Risks",
        curr_risk_count,
        delta=curr_risk_count - base_risk_count if enable_override else None,
        delta_color="inverse",
    )
    m4.metric(
        "External Power Needed",
        curr_pwr_count,
        delta=curr_pwr_count - base_pwr_count if enable_override else None,
        delta_color="inverse",
    )

    # Live Before-vs.-After Diff Section
    if enable_override and override_periph:
        diffs = []
        for pname, curr_p in results["pairings"].items():
            if pname in baseline["pairings"]:
                base_set = set(baseline["pairings"][pname]["newly_inferred"])
                curr_set = set(curr_p["newly_inferred"])
                removed = sorted(base_set - curr_set)
                added = sorted(curr_set - base_set)
                if removed or added:
                    diffs.append(
                        (
                            pname,
                            baseline["pairings"][pname]["short_label"],
                            curr_p["short_label"],
                            removed,
                            added,
                        )
                    )

        per_diffs = []
        for per_name, curr_per in results["peripherals"].items():
            if per_name in baseline["peripherals"]:
                b_set = set(baseline["peripherals"][per_name]["newly_inferred"])
                c_set = set(curr_per["newly_inferred"])
                rem = sorted(b_set - c_set)
                add = sorted(c_set - b_set)
                if rem or add:
                    per_diffs.append((per_name, rem, add))

        with st.container(border=True):
            st.markdown(
                f"### 🔄 Live Reasoning Diff (`{override_periph}` → `{override_voltage}`, `{override_current} mA`)"
            )
            if not diffs and not per_diffs:
                st.info(
                    "No inferred classes changed yet — try flipping the voltage (3.3V ↔ 5V) or crossing the 200 mA threshold."
                )
            else:
                for pname, old_lbl, new_lbl, rem, add in diffs:
                    st.markdown(f"**Pairing `{pname}`:** `{old_lbl}` → **`{new_lbl}`**")
                    c_rem, c_add = st.columns(2)
                    with c_rem:
                        st.markdown(
                            "**➖ Removed Inferred Classes:** "
                            + (", ".join(f"`{x}`" for x in rem) if rem else "*None*")
                        )
                    with c_add:
                        st.markdown(
                            "**➕ Added Inferred Classes:** "
                            + (", ".join(f"`{x}`" for x in add) if add else "*None*")
                        )
                for per_name, rem, add in per_diffs:
                    st.markdown(f"**Peripheral `{per_name}`:**")
                    c_rem, c_add = st.columns(2)
                    with c_rem:
                        st.markdown(
                            "**➖ Removed:** " + (", ".join(f"`{x}`" for x in rem) if rem else "*None*")
                        )
                    with c_add:
                        st.markdown(
                            "**➕ Added:** " + (", ".join(f"`{x}`" for x in add) if add else "*None*")
                        )

    st.subheader("Hardware Pairings (Auto-Classified by HermiT)")
    for pname, p in results["pairings"].items():
        if p["is_custom"]:
            continue
        with st.container(border=True):
            c1, c2 = st.columns([2, 3])
            with c1:
                st.markdown(f"### `{pname}`")
                st.write(f"**Controller:** {', '.join(p['controllers'])}")
                st.write(f"**Peripheral:** {', '.join(p['peripherals'])}")
                st.caption(f"Asserted in OWL: {', '.join(p['asserted'])}")
            with c2:
                getattr(st, p["status"])(f"**{p['headline']}**")
                st.write(
                    "**Newly Inferred by HermiT:** "
                    + (", ".join(f"`{c}`" for c in p["newly_inferred"]) or "*None*")
                )
                for act in p["actions"]:
                    st.write(f"- {act}")

            with st.expander(f"🧠 Why did HermiT infer this for `{pname}`? (Facts → Axioms → Proof)"):
                render_proof_trace(p, results["mcus"], results["peripherals"])

# --- TAB 2: LIVE KNOWLEDGE GRAPH ---
with tab2:
    st.subheader("Live Knowledge Graph (Asserted Facts + Inferred OWL Classes)")
    st.caption(
        "Solid arrows = asserted OWL object properties | Dashed arrows = classes dynamically inferred by HermiT. "
        "Toggle the sidebar Changed-Fact Test to watch nodes switch colors live."
    )

    all_pnames = [k for k, v in results["pairings"].items() if not v["is_custom"]]
    graph_filter = st.selectbox(
        "Focus Graph View",
        ["All Hardware Pairings"] + all_pnames,
        index=0,
    )
    selected = all_pnames if graph_filter == "All Hardware Pairings" else [graph_filter]
    dot_source = build_knowledge_graph(results, selected)
    st.graphviz_chart(dot_source, use_container_width=True)

    st.caption(
        "Legend: 🟢 Green = Safe/Verified | 🔴 Red = Overvoltage Risk | 🟡 Dashed Yellow = HermiT-Inferred Class | 🔵 Blue = Microcontroller | 🟣 Purple = Peripheral"
    )

# --- TAB 3: TEST CUSTOM PAIRING ---
with tab3:
    st.subheader("Assemble & Reason Over Any New Pairing Live")
    st.caption(
        "Creates a brand-new `HardwarePairing` individual in memory, asserts only `usesController` and `usesPeripheral`, "
        "and asks HermiT to classify it from scratch."
    )
    col_a, col_b = st.columns(2)
    with col_a:
        pick_mcu = st.selectbox("Choose Microcontroller", list(results["mcus"].keys()))
    with col_b:
        pick_periph = st.selectbox("Choose Peripheral", list(results["peripherals"].keys()))

    if st.button("⚡ Run HermiT on Custom Pairing", type="primary"):
        with st.spinner("Running HermiT on your custom pairing..."):
            custom_results = run_reasoning(
                onto_path,
                override_periph=override_periph if enable_override else None,
                override_voltage=override_voltage if enable_override else None,
                override_current=override_current if enable_override else None,
                custom_ctrl=pick_mcu,
                custom_periph=pick_periph,
            )

        cp = custom_results["pairings"].get("Custom_Live_Pairing")
        if cp:
            getattr(st, cp["status"])(f"**{cp['headline']}**")
            for act in cp["actions"]:
                st.write(f"- {act}")

            c_left, c_right = st.columns([1, 1])
            with c_left:
                with st.container(border=True):
                    st.markdown("#### 🧠 Reasoning Proof")
                    render_proof_trace(cp, custom_results["mcus"], custom_results["peripherals"])
            with c_right:
                with st.container(border=True):
                    st.markdown("#### 🕸️ Inferred Subgraph")
                    st.graphviz_chart(
                        build_knowledge_graph(custom_results, ["Custom_Live_Pairing"]),
                        use_container_width=True,
                    )

# --- TAB 4: DL QUERIES ---
with tab4:
    st.subheader("Live Reasoner Query Results (Matching Protégé DL Query Tab)")
    st.caption("Each query below reflects the current HermiT reasoner state (including any active Changed-Fact override).")
    for q_title, dl_expr, instances in results["dl_queries"]:
        with st.container(border=True):
            st.markdown(f"**{q_title}**")
            st.code(dl_expr, language="text")
            if instances:
                st.write("**Inferred Instances:** " + ", ".join(f"`{i}`" for i in instances))
            else:
                st.caption("*(0 instances)*")

# --- TAB 5: PROJECT & TEAM INFO ---
with tab5:
    st.subheader("🎓 Academic Project & Team Information")

    col_info, col_stack = st.columns([3, 2])
    with col_info:
        with st.container(border=True):
            st.markdown(f"### {PROJECT_INFO['university']}")
            st.markdown(f"**{PROJECT_INFO['faculty']}**")
            st.write(f"- **Course:** {PROJECT_INFO['course']}")
            st.write(f"- **Deliverable:** {PROJECT_INFO['project']}")
            st.write(f"- **Academic Term:** {PROJECT_INFO['term']}")
            st.write(f"- **Live Deployment:** [{PROJECT_INFO['live_url']}]({PROJECT_INFO['live_url']})")

    with col_stack:
        with st.container(border=True):
            st.markdown("### ⚙️ Reasoning Architecture")
            st.write("- **Ontology Modeling:** Protégé 5.6.x (OWL 2 DL)")
            st.write("- **Inference Engine:** HermiT Reasoner (`sync_reasoner`)")
            st.write("- **Python Bridge:** Owlready2")
            st.write("- **Interactive Frontend:** Streamlit + Graphviz")

    with st.container(border=True):
        st.markdown("### 👥 Project Team Members")
        st.table(TEAM_MEMBERS)
