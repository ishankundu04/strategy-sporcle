import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd
import streamlit as st


# ----------------------------
# Buckets (from your PDF text)
# ----------------------------
BUCKETS_TEXT = r"""
1) Strategy Foundations & Performance
[Positioning & Fit] Porter (1979); Porter (1980); Porter (1996)
[Deliberate vs Emergent Strategy] Mintzberg (1987); Mintzberg (1991)
[Strategy Perspectives] Whittington (1996); Whittington (2001)
[Performance & Advantage Constructs] Lieberman (2021); Barney et al. (2023); Durand et al. (2017)
[Corporate Scope & Value Creation] Collis & Montgomery (1995); McGahan & Porter (1997); Carson et al. (2013)
[Methods & Causality in Strategy] Leiblein et al. (2018); Pascale (1984)

2) Industry Structure & Positioning
[Five Forces & Competitive Positioning] Porter (1979); Porter (1980); Porter (1996)
[Industry/Segment Effects] McGahan & Porter (1997)
[Market Definition & PLC Debate] Levitt (1960); Dhalla & Yuspeh (1976); Kumar et al. (2011)
[Digital Competition Evidence] Benner & Waldfogel (2016)

3) Resources, Capabilities & RBV
[RBV Foundations] Wernerfelt (1984); Barney (1991); Peteraf (1993)
[Core Competencies & Corporate Advantage] Prahalad & Hamel (1990); Collis & Montgomery (1995)
[Culture as Resource] Barney (1986)
[Dynamic Capabilities & Updates] Teece, Pisano & Shuen (1997); Schilke et al. (2018); Krakowski et al. (2023)

4) Dynamic Capabilities, Innovation & Technological Change
[Appropriability & Complementary Assets] Teece (1986); Armour & Teece (1978)
[Technological Discontinuities] Tushman & Anderson (1986); Schumpeter (1942)
[Disruption Theory] Bower & Christensen (1995); Christensen (1997)
[Digitization & Variety/Quality] Benner & Waldfogel (2016)

5) Entry Timing, Imitability & Substitutability
[First-Mover Advantages/Disadvantages] Lieberman & Montgomery (1988); Wernerfelt & Karnani (1987)
[Follower/Disruptor Advantage] Christensen (1997)
[Imitability & Sustainability Conditions] Barney (1991); Peteraf (1993); Wernerfelt (1984)

6) Corporate Strategy: Scope, Diversification & M&A
[Parenting Advantage & Scope] Porter (1987); Carson et al. (2013); Nippa et al. (2011)
[Divestiture/Refocusing] Schommer et al. (2019)
[M&A Integration & Performance] Feldman & Hernandez (2018); Bauer & Matzler (2014); Graebner et al. (2017)

7) Platforms, Ecosystems & Network Strategy
[Platform Competition & Strategy] Zhu & Iansiti (2019); McIntyre & Srinivasan (2017)
[Ecosystem Evolution & Bottlenecks] Kretschmer et al. (2022); Kapoor & Agarwal (2017)
[Platform Governance/Regulation Contexts] Cutolo et al. (2021); Apte & Davis (2019); Wormald et al. (2021)

8) Alliances, Coopetition & Inter-firm Advantage
[Relational View & Inter-firm Rents] Dyer & Singh (1998); Dyer et al. (2018); He et al. (2020)
[Coopetition Mechanisms] Czakon et al. (2020); Ritala (2012)
[Complementary Assets & Alliance Risk] Teece (1986); Christoffersen (2013); Brandenburger & Barry (2021)

9) Nonmarket Strategy, Institutions & Regulation (CPA)
[Institutions & Nonmarket Basics] North (1991); Baron (1995)
[Stakeholder Strategies] Ahuja et al. (2018); Dorobantu et al. (2017); Sutton et al. (2021)
[ESG, Disclosure & Political Context] Birkinshaw (2024); DeMello (2020); Robertson et al. (2008); Nyberg (2021); Bonardi (2011)
[Political CSR] Scherer & Palazzo (2011)

10) Organization, Culture, Leadership & Incentives
[Culture & Isomorphism] Schein (1984); Barney (1986); DiMaggio & Powell (1983)
[Trust, Coordination & Control] Legg (1994); Corritor et al. (2020); Lynn Meek (1988)
[Leadership & Climate] Goleman (1998); Gillespie (1991)
[Agency, Incentives & Performance] Jensen & Murphy (1990); Eisenhardt (1989); Bakotić (2016); Aldrich (1979)

11) Strategy Process, Practice & Decision Biases
[Process & Emergence] Mintzberg (1975); Mintzberg & Waters (1985); Mintzberg (1991)
[Strategy-as-Practice & Corporate Roles] Whittington (1996); Burgelman et al. (2018); Pascale (1984); Goold (1992)
[Management Fashions] Abrahamson (1996); Staw & Epstein (2000)
[Cognitive Biases & Decision Quality] Alós-Ferrer et al. (2016); Zajac & Bazerman (1991); Sibony et al. (2017); Denis et al. (2011)
[Executive Effects, Rhetoric & Execution] Chatterjee & Hambrick (2007); Barthélemy (2006); Knights & Morgan (1991); Liu & Maitlis (2014)
[Research Limits & Inference] Barber et al. (2019); Leiblein et al. (2018); Lindebaum et al. (2020); Trunk et al. (2020)

12) Sustainability, CSR & Stakeholders
[Shared Value & Materiality] Porter & Kramer (2019); Vishwanathan et al. (2020)
[RBV/Institutional Links to CSR] Barney (2018); Scherer & Palazzo (2011)
[CSR Strategy & Implementation] Bansal et al. (2024); Husted & Allen (2000)

13) Global Strategy & Adaptation
[AAA Framework] Ghemawat (2007)
[MNCs in Ecosystems] Wormald et al. (2021)
[Cross-border Nonmarket] Baron (1995)
""".strip()


# ----------------------------
# Utilities
# ----------------------------
def normalize_guess(s: str) -> str:
    """
    Aggressive normalization so these all match:
      - 'Collis & Montgomery (1995)'
      - 'collis and montgomery 1995'
      - 'Collis & Montgomery  (1995).'
    """
    s = s.strip().lower()
    s = s.replace("&", "and")
    s = s.replace("’", "'").replace("“", '"').replace("”", '"')
    # remove most punctuation incl parentheses; keep spaces and alphanumerics
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


SOURCE_PATTERN = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ&\.\- ]+?\(\d{4}\)")


def extract_sources_from_text(text: str) -> List[str]:
    raw = SOURCE_PATTERN.findall(text)
    # clean spacing
    cleaned = [re.sub(r"\s+", " ", r).strip() for r in raw]
    return cleaned


def parse_buckets(text: str) -> Dict[str, List[str]]:
    """
    Returns { "1) Strategy Foundations & Performance": ["Porter (1979)", ...], ... }
    """
    buckets: Dict[str, List[str]] = {}
    current_bucket: Optional[str] = None

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        m = re.match(r"^(\d+)\)\s+(.+)$", line)
        if m:
            current_bucket = f"{m.group(1)}) {m.group(2).strip()}"
            buckets[current_bucket] = []
            continue

        if current_bucket is None:
            continue

        # extract any Author (year) tokens from line
        buckets[current_bucket].extend(extract_sources_from_text(line))

    # de-duplicate per bucket while preserving order
    for k, lst in buckets.items():
        seen = set()
        deduped = []
        for x in lst:
            nx = normalize_guess(x)
            if nx not in seen:
                seen.add(nx)
                deduped.append(x)
        buckets[k] = deduped

    return buckets


def split_user_input(text: str) -> List[str]:
    """
    Allows users to paste multiple guesses separated by newlines, commas, or semicolons.
    """
    if not text:
        return []
    parts = re.split(r"[\n,;]+", text)
    return [p.strip() for p in parts if p.strip()]


@dataclass
class SourceDB:
    # normalized -> display
    norm_to_display: Dict[str, str]
    # display -> (optional) note/summary
    display_to_note: Dict[str, str]


def load_strategy_sources_from_file(file_bytes: bytes) -> SourceDB:
    """
    Expects the Strategy.txt format you have: tab-separated with first column = "Author (year)"
    and second column = notes/summary (can be empty).
    """
    # Try TSV read; if it fails, fall back to line parsing.
    try:
        df = pd.read_csv(pd.io.common.BytesIO(file_bytes), sep="\t", header=None, dtype=str)
        df = df.fillna("")
        # first col is key, second col is notes if present
        keys = df.iloc[:, 0].astype(str).tolist()
        notes = df.iloc[:, 1].astype(str).tolist() if df.shape[1] >= 2 else [""] * len(keys)
    except Exception:
        text = file_bytes.decode("utf-8", errors="ignore")
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        keys = []
        notes = []
        for ln in lines:
            # attempt tab split
            if "\t" in ln:
                a, b = ln.split("\t", 1)
                keys.append(a.strip())
                notes.append(b.strip())
            else:
                keys.append(ln.strip())
                notes.append("")

    norm_to_display: Dict[str, str] = {}
    display_to_note: Dict[str, str] = {}

    for disp, note in zip(keys, notes):
        # clean common quoting artifacts
        disp_clean = disp.strip().strip('"').strip("'")
        disp_clean = re.sub(r"\s+", " ", disp_clean)
        if not disp_clean:
            continue

        n = normalize_guess(disp_clean)
        # if duplicates (e.g., Barney (1986) appears twice), keep the first display but merge notes
        if n not in norm_to_display:
            norm_to_display[n] = disp_clean
            display_to_note[disp_clean] = note.strip()
        else:
            # merge notes into the existing display key if useful
            existing_disp = norm_to_display[n]
            existing_note = display_to_note.get(existing_disp, "")
            merged = existing_note
            if note.strip() and note.strip() not in existing_note:
                merged = (existing_note + "\n\n" + note.strip()).strip() if existing_note else note.strip()
            display_to_note[existing_disp] = merged

    return SourceDB(norm_to_display=norm_to_display, display_to_note=display_to_note)


def build_answer_set_for_bucket(
    bucket_sources: List[str],
    db: Optional[SourceDB],
) -> Tuple[Dict[str, str], Set[str]]:
    """
    Returns:
      - answers_norm_to_display: normalized -> display (what we accept)
      - missing_from_db: display tokens in bucket not found in db (informational only)
    If db is present, we prefer db display formatting; otherwise use bucket tokens as-is.
    """
    answers_norm_to_display: Dict[str, str] = {}
    missing: Set[str] = set()

    for token in bucket_sources:
        n = normalize_guess(token)
        if db and n in db.norm_to_display:
            disp = db.norm_to_display[n]
        else:
            disp = token
            if db:
                missing.add(token)
        answers_norm_to_display[n] = disp

    return answers_norm_to_display, missing


# ----------------------------
# Streamlit UI
# ----------------------------
st.set_page_config(page_title="Strategy Sporcle", page_icon="🧠", layout="wide")
st.title("🧠 Strategy Sporcle: Buckets → Author (year)")

buckets = parse_buckets(BUCKETS_TEXT)
bucket_names = list(buckets.keys())

with st.sidebar:
    st.header("Setup")
    uploaded = st.file_uploader("Upload Strategy.txt (tab-separated)", type=["txt", "tsv"])
    st.caption("If you don’t upload, the game still works, but won’t show summaries/notes.")

    selected_bucket = st.selectbox("Choose a bucket", ["All buckets (everything)"] + bucket_names)

    timed_mode = st.toggle("Timed mode", value=False)
    minutes = st.number_input("Minutes", min_value=1, max_value=60, value=10, disabled=not timed_mode)

    show_notes = st.toggle("Show notes for found items (if available)", value=True)
    reveal_remaining = st.toggle("Allow revealing remaining answers", value=False)

    st.divider()
    if st.button("Reset game", use_container_width=True):
        for k in ["found", "start_ts", "finished"]:
            if k in st.session_state:
                del st.session_state[k]
        st.rerun()


db: Optional[SourceDB] = None
if uploaded is not None:
    db = load_strategy_sources_from_file(uploaded.getvalue())

# Build the active answer list
if selected_bucket == "All buckets (everything)":
    bucket_sources = []
    for b in bucket_names:
        bucket_sources.extend(buckets[b])
else:
    bucket_sources = buckets[selected_bucket]

answers_norm_to_display, missing_from_db = build_answer_set_for_bucket(bucket_sources, db)

total = len(answers_norm_to_display)

if "found" not in st.session_state:
    st.session_state.found = set()  # type: ignore
if "start_ts" not in st.session_state:
    st.session_state.start_ts = time.time()
if "finished" not in st.session_state:
    st.session_state.finished = False

found: Set[str] = st.session_state.found  # normalized keys


# Timer logic
time_left_s: Optional[int] = None
if timed_mode and not st.session_state.finished:
    elapsed = int(time.time() - st.session_state.start_ts)
    limit = int(minutes * 60)
    remaining = max(0, limit - elapsed)
    time_left_s = remaining
    if remaining == 0:
        st.session_state.finished = True

# Top status row
c1, c2, c3, c4 = st.columns([2, 1, 1, 2])
with c1:
    st.subheader(selected_bucket)
with c2:
    st.metric("Found", f"{len(found)}/{total}")
with c3:
    pct = 0 if total == 0 else round(100 * len(found) / total, 1)
    st.metric("Completion", f"{pct}%")
with c4:
    if timed_mode:
        mm = (time_left_s or 0) // 60
        ss = (time_left_s or 0) % 60
        st.metric("Time left", f"{mm:02d}:{ss:02d}")
    else:
        elapsed = int(time.time() - st.session_state.start_ts)
        st.metric("Elapsed", f"{elapsed//60:02d}:{elapsed%60:02d}")

st.divider()

if total == 0:
    st.warning("No answers found for this bucket (parsing issue or empty bucket).")
    st.stop()

if timed_mode and st.session_state.finished and (time_left_s == 0):
    st.error("Time! You can still reveal remaining answers if enabled in the sidebar.")

# Input form
with st.form("guess_form", clear_on_submit=True):
    user_text = st.text_area(
        "Type guesses (one per line, or paste multiple separated by commas/newlines).",
        height=100,
        disabled=st.session_state.finished and timed_mode,
        placeholder="e.g., Porter (1979)\nMintzberg (1987)\n...",
    )
    submitted = st.form_submit_button("Submit guesses")

if submitted and user_text:
    guesses = split_user_input(user_text)
    hits = 0
    for g in guesses:
        ng = normalize_guess(g)
        if ng in answers_norm_to_display and ng not in found:
            found.add(ng)
            hits += 1

    st.session_state.found = found

    if hits > 0:
        st.success(f"✅ {hits} new correct.")
    else:
        st.info("No new matches. (Check spelling/year; punctuation/case doesn’t matter.)")

    if len(found) == total:
        st.session_state.finished = True
        st.balloons()

# Main display: found list + optionally notes
colA, colB = st.columns([1, 1])

with colA:
    st.markdown("### ✅ Found")
    found_displays = [answers_norm_to_display[n] for n in sorted(found)]
    if found_displays:
        st.write("\n".join(f"- {x}" for x in found_displays))
    else:
        st.caption("None yet.")

with colB:
    st.markdown("### ⏳ Remaining")
    remaining_norms = [n for n in answers_norm_to_display.keys() if n not in found]
    remaining_displays = [answers_norm_to_display[n] for n in sorted(remaining_norms)]
    st.caption(f"{len(remaining_displays)} left.")
    if reveal_remaining:
        with st.expander("Reveal remaining answers"):
            st.write("\n".join(f"- {x}" for x in remaining_displays))
    else:
        st.caption("Reveal disabled (toggle in sidebar).")

# Notes section
if show_notes and db is not None and len(found) > 0:
    st.divider()
    st.markdown("### 🗒️ Notes for found sources")
    for n in sorted(found):
        disp = answers_norm_to_display[n]
        note = db.display_to_note.get(disp, "").strip()
        with st.expander(disp, expanded=False):
            st.write(note if note else "_No note found for this entry in Strategy.txt._")

# Diagnostics
with st.expander("Diagnostics (optional)", expanded=False):
    st.write(f"Answers in this mode: {total}")
    if db is None:
        st.write("No Strategy.txt uploaded, so matching uses bucket tokens only and notes are unavailable.")
    else:
        st.write(f"Unique sources loaded from Strategy.txt: {len(db.norm_to_display)}")
        if missing_from_db:
            st.warning(
                "These bucket items were not found in Strategy.txt (format mismatch or missing entry). "
                "Game still accepts them based on bucket text:"
            )
            st.write("\n".join(f"- {x}" for x in sorted(missing_from_db)))
