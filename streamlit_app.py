import base64
import json
import time
import math
import zlib
from dataclasses import asdict
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st

# Browser-Speicher: haelt die Route am Geraet fest, unabhaengig von der
# Adresszeile. Der Import darf scheitern - dann laeuft die App normal weiter
# und es fehlt nur das Wiederherstellen. Eine fehlende Zusatzbibliothek darf
# niemals die ganze App lahmlegen; du stehst sonst auf der Baustelle vor einer
# Fehlerseite, weil ein Nebenfeature nicht laden konnte.
try:
    from streamlit_local_storage import LocalStorage
except Exception:                              # nicht installiert oder kaputt
    LocalStorage = None

from modules.models import FittingItem, SavedCut
from modules.calculations import (
    PipeCalculator, HandbookCalculator,
    FieldCalc, PipeRef, zahl,
)
from modules.utils import Visualizer, Exporter, PLOTLY_AVAILABLE
from modules.optimization import CuttingOptimizer, CutRequest
from modules.ui import init_app_state
from modules.help_texts import render_tool_help
from modules.piktogramme import kachel_png

# --------------------------------------------------------------------
# Unterhalb dieser Grenze gibt es am Rohr keinen Unterschied.
#
# Anlass: Passstueck mit Laenge 500, Seite 500, Hoehe 0, 45 Grad. Das
# geht **genau** auf - 500 mm Versatz bei 45 Grad brauchen genau 500 mm
# Laenge. Der Rechner kommt aber auf 500,00000000000006, weil tan(45
# Grad) im Binaersystem nicht exakt 1 wird (45 Grad muessen erst ins
# Bogenmass, und das geht nie glatt auf - wie 1 geteilt durch 3).
# Die verbleibende Laenge war damit -0,00000000000006 mm, die Pruefung
# "kleiner als null" schlug an, und die App warnte vor einem Problem,
# das es nicht gab.
#
# Also nicht "kleiner als null" fragen, sondern "nennenswert kleiner".
MASS_TOLERANZ = 0.05        # mm


def _glatt(wert):
    """Winzige Rundungsreste zu echter Null machen.

    Sonst steht auf dem Schirm "-0.0 mm", und das sieht nach einem
    Fehler aus, obwohl es genau aufgeht.
    """
    return 0.0 if abs(float(wert)) < MASS_TOLERANZ else float(wert)


# Der Name der Saege-Seite steht an einer Stelle. Er kam frueher an sieben
# Stellen als Text vor - einmal sogar mit anderem Emoji-Schreibweg.
TAB_SAEGE = "\U0001FA9A Smarte S\u00e4ge"


def _an_saege(laenge):
    """Zur Smarten Saege wechseln und die Saegelaenge mitnehmen.

    Die Bereichsleiste oben ist ein st.pills mit dem Schluessel "nav_pills".
    Ein Widget mit Schluessel merkt sich seinen Wert SELBST; "default" gilt
    nur beim allerersten Durchlauf. Wer also nur active_tab umsetzt, wird
    beim naechsten Durchlauf von den Pills wieder ueberstimmt: der Knopf tat
    scheinbar nichts, und das Mass kam nie an der Saege an.

    Die Pills hier direkt umzustellen geht nicht - Streamlit verbietet das,
    sobald das Widget im laufenden Durchlauf schon gezeichnet wurde
    ("cannot be modified after the widget ... is instantiated"), und die
    Leiste steht ganz oben. Darum nur ein Zettel: main() liest ihn beim
    naechsten Durchlauf, bevor die Leiste gebaut wird.
    """
    st.session_state.springe_zu = TAB_SAEGE
    st.session_state.transfer_cut_length = float(laenge)
    st.rerun()


st.set_page_config(
    page_title="PipeCraft",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    /* Der Streamlit-Kopfbereich ist 60 px hoch und liegt mit hohem z-index
       ueber dem Inhalt. Bei 2rem Abstand steckte die Menueleiste zur Haelfte
       darunter - darum so viel Luft, dass sie frei darunter liegt. */
    div[data-testid="stMainBlockContainer"] { padding-top: 4.75rem; padding-bottom: 3rem; }
    div[data-testid="stSidebar"] { min-width: 300px !important; }
    h1, h2, h3, h4, h5 { font-family: 'Segoe UI', sans-serif; font-weight: 600; color: #1e293b; }
    .machine-header-saw { border-bottom: 4px solid #f97316; color: #f97316; padding: 5px 0; font-weight: 700; font-size: 1.2rem; margin-bottom: 15px; text-transform: uppercase; }
    .machine-header-geo { border-bottom: 4px solid #0ea5e9; color: #0ea5e9; padding: 5px 0; font-weight: 700; font-size: 1.2rem; margin-bottom: 15px; text-transform: uppercase; }
    .machine-header-doc { border-bottom: 4px solid #64748b; color: #64748b; padding: 5px 0; font-weight: 700; font-size: 1.2rem; margin-bottom: 15px; text-transform: uppercase; }
    /* "stVerticalBlockBorderWrapper" stand hier mal fuer den Rahmen-Kasten
       (st.container(border=True)). Diesen Container gibt es in Streamlit 1.62
       nicht mehr - nachgezaehlt im laufenden Browser: null Treffer. Die Regel
       hat also nichts getan. Ersatzlos raus statt umgehaengt: der heutige
       Kasten heisst "stVerticalBlock", und so heisst JEDER Block - weiss und
       gerahmt waere dann die ganze Seite. Den Rahmen zeichnet Streamlit
       inzwischen selbst. */
    div[data-testid="stMetric"] { background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 15px; }

    /* --- Hauptmenue (st.pills) ---------------------------------------------
       Streamlit gibt dem Emoji-Icon weniger Hoehe, als es braucht (14 px bei
       19 px Inhalt) und schneidet es unten ab - die Reiter sahen dadurch halb
       verdeckt aus. Icon frei atmen lassen und die Leiste etwas groesser
       machen: es ist das Hauptmenue, nicht ein Nebenschalter. */
    div[data-testid="stButtonGroup"] [data-testid="stIconEmoji"] {
        height: auto !important;
        line-height: 1.3 !important;
        overflow: visible !important;
        font-size: 1.05rem !important;
    }
    div[data-testid="stButtonGroup"] button,
    div[data-testid="stButtonGroup"] button > div,
    div[data-testid="stButtonGroup"] button > div > span {
        overflow: visible !important;
    }
    div[data-testid="stButtonGroup"] button {
        min-height: 44px !important;
        padding: 6px 18px !important;
        border: 1px solid #cbd5e1 !important;
        background: #f8fafc !important;
    }
    /* Der aktive Bereich muss sich deutlich abheben - sonst sucht man, wo man
       gerade ist. Streamlit markiert ihn als role="radio" mit aria-checked. */
    div[data-testid="stButtonGroup"] button[aria-checked="true"],
    div[data-testid="stButtonGroup"] button[data-selected="true"] {
        background: #1e293b !important;
        border-color: #1e293b !important;
    }
    div[data-testid="stButtonGroup"] button[aria-checked="true"] p,
    div[data-testid="stButtonGroup"] button[data-selected="true"] p,
    div[data-testid="stButtonGroup"] button[aria-checked="true"] [data-testid="stIconEmoji"],
    div[data-testid="stButtonGroup"] button[data-selected="true"] [data-testid="stIconEmoji"] {
        color: #ffffff !important;
    }
    div[data-testid="stButtonGroup"] button:hover {
        border-color: #94a3b8 !important;
        background: #eef2f7 !important;
    }
    div[data-testid="stButtonGroup"] button p {
        font-size: 0.95rem !important;
        font-weight: 600 !important;
    }
    div[data-testid="stButtonGroup"] {
        display: flex !important;
        flex-wrap: wrap !important;
        gap: 6px !important;
    }

    /* --- RESPONSIVE / MOBILE --- */
    @media (max-width: 1024px) {
        div[data-testid="stSidebar"] { min-width: 250px !important; }
        div[data-testid="stMainBlockContainer"] { padding-left: 1rem !important; padding-right: 1rem !important; }
        h1 { font-size: 1.8rem !important; }
    }
    @media (max-width: 768px) {
        div[data-testid="stSidebar"] { min-width: 100% !important; }
        div[data-testid="stMainBlockContainer"] { padding-left: 0.6rem !important; padding-right: 0.6rem !important; }

        /* alle st.columns-Reihen auf dem Handy untereinander stapeln */
        div[data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: 0.5rem !important; }
        div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"],
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
            flex: 1 1 100% !important;
            width: 100% !important;
            min-width: 100% !important;
        }

        /* Ausnahme: das Kachelgitter der Geometrie-Seite bleibt
           dreispaltig. Die Kachel lebt davon, dass man alle auf einmal
           sieht - untereinander waere es wieder eine Liste zum Scrollen,
           also genau das, was die Reiterleiste vorher war. */
        .st-key-geo_kacheln div[data-testid="stHorizontalBlock"] {
            flex-wrap: nowrap !important;
            gap: 0.35rem !important;
        }
        .st-key-geo_kacheln div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"],
        .st-key-geo_kacheln div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
            flex: 1 1 0 !important;
            width: auto !important;
            min-width: 0 !important;
        }
        /* Streamlit 1.62 nennt den Rahmen-Container "stLayoutWrapper";
           "stVerticalBlockBorderWrapper" aus aelteren Fassungen trifft
           nichts mehr. Beide stehen hier, damit es nach einem Update in
           die eine oder andere Richtung nicht still kaputtgeht. */
        .st-key-geo_kacheln div[data-testid="stLayoutWrapper"],
        .st-key-geo_kacheln div[data-testid="stVerticalBlockBorderWrapper"] {
            padding: 0.45rem !important;
            /* Die Spalte ist schon auf die hoechste Kachel gestreckt -
               mit 100 % zieht der Rahmen mit, und die Reihe steht
               gerade, egal ob die Beschriftung zwei oder drei Zeilen
               braucht. */
            height: 100% !important;
        }
        /* Beschriftung umbrechen lassen statt abschneiden - "Verdrehte
           Etage, festes Mass" passt in 110 px nur in zwei Zeilen. */
        .st-key-geo_kacheln button p {
            font-size: 0.72rem !important;
            line-height: 1.15 !important;
            white-space: normal !important;
            /* Nur an Leerzeichen umbrechen. Ohne das zerlegte Streamlit
               "Einbaumass" in "Einbauma" und "ss" - das liest sich wie
               ein Tippfehler. */
            word-break: keep-all !important;
            overflow-wrap: normal !important;
        }
        .st-key-geo_kacheln button {
            padding: 0.25rem 0.2rem !important;
            width: 100% !important;
        }
        /* Streamlit haengt an jedes Bild einen Vollbild-Knopf. Auf einer
           95 px breiten Kachel liegt der genau da, wo der Daumen
           hinkommt - und oeffnet dann ein Strichbild bildschirmfuellend,
           statt den Rechner. Weg damit. */
        .st-key-geo_kacheln [data-testid="StyledFullScreenButton"],
        .st-key-geo_kacheln button[title="View fullscreen"],
        .st-key-geo_kacheln [data-testid="stElementToolbar"] {
            display: none !important;
        }
        /* Gleich hohe Kacheln: sonst steht die Beschriftung der einen
           Kachel auf Hoehe der Zahl der naechsten und das Gitter franst
           aus. 9rem reicht fuer Bild, zweizeilige Beschriftung und
           Untertitel. */
        .st-key-geo_kacheln div[data-testid="stLayoutWrapper"] {
            min-height: 9rem !important;
        }
        .st-key-geo_kacheln [data-testid="stCaptionContainer"] p,
        .st-key-geo_kacheln .stCaption p {
            font-size: 0.62rem !important;
            line-height: 1.15 !important;
        }

        div[data-testid="stMetricValue"] { font-size: 1.35rem !important; }
        div[data-testid="stMetric"] { padding: 10px !important; }
        /* Hier stand dieselbe tote Regel fuers Handy. Gemessen bei 375 px:
           der Kasten hat von sich aus 15 px Rand - die Regel haette ihn auf
           16 px VERGROESSERT. Nichts verloren. */
        div[data-testid="stImage"] img, .stImage img { max-width: 100% !important; height: auto !important; }
        .machine-header-saw, .machine-header-geo, .machine-header-doc { font-size: 1.05rem !important; }

        /* Unter-Reiter umbrechen statt horizontal scrollen */
        div[data-testid="stTabs"] [role="tablist"] {
            flex-wrap: wrap !important;
            overflow-x: visible !important;
            row-gap: 4px !important;
        }
        div[data-testid="stTabs"] [role="tab"] {
            white-space: normal !important;
            height: auto !important;
        }
    }
</style>
""", unsafe_allow_html=True)

DATA_DIR = Path(__file__).parent / "data"


@st.cache_data(show_spinner=False)
def load_pipe_table() -> pd.DataFrame:
    """Rohrmaß-Tabelle laden (Pfad relativ zu dieser Datei, UTF-8)."""
    fp = DATA_DIR / "pipe_dimensions.json"
    try:
        with open(fp, "r", encoding="utf-8") as f:
            return pd.DataFrame(json.load(f))
    except FileNotFoundError:
        st.error(f"Rohrdaten nicht gefunden: {fp}")
    except (json.JSONDecodeError, ValueError) as e:
        st.error(f"Rohrdaten defekt ({fp.name}): {e}")
    st.stop()


def render_smart_saw(calc: PipeCalculator, df: pd.DataFrame, current_dn: int, pn: str):
    st.markdown('<div class="machine-header-saw">🪚 SMARTE SÄGE</div>', unsafe_allow_html=True)
    render_tool_help("saege")

    # Init saved cuts clean up
    if st.session_state.saved_cuts:
        try: _ = st.session_state.saved_cuts[0].fittings
        except AttributeError: st.session_state.saved_cuts = []

    # Transfer logic: Update the widget state directly if a transfer exists
    if 'transfer_cut_length' in st.session_state:
        new_val = st.session_state.pop('transfer_cut_length')
        st.session_state['saw_raw_input'] = float(new_val)
        st.toast("✅ Maß aus Geometrie übernommen!", icon="📏")
        
    c_calc, c_list = st.columns([1.3, 1.7])

    # --- LINKER BEREICH: RECHNER ---
    with c_calc:
        with st.container(border=True):
            
            # 1. DAS EINGABE-FORMULAR (Ganz oben)
            st.markdown("**1. Schnitt & Bauteile**")
            with st.form(key="combined_saw_form"):
                cut_name = st.text_input("Bezeichnung / Spool", placeholder="z.B. Strang A - 01")
                # Removed 'value=default_raw' and rely on key state or default 0.0
                raw_len = st.number_input("Schnittmaß (Roh) [mm]", min_value=0.0, step=10.0, format="%.1f", key="saw_raw_input")
                
                cg1, cg2, cg3 = st.columns(3)
                gap = cg1.number_input("Spalt (mm)", value=3.0, step=0.5)
                dicht_anz = cg2.number_input("Dichtungen", 0, 5, 0)
                dicht_thk = cg3.number_input("Dicke", 0.0, 5.0, 2.0)

                st.markdown("---")
                st.caption("Optional: Fitting hinzufügen")
                
                cf1, cf2 = st.columns([1.5, 1])
                f_type = cf1.selectbox("Typ", ["Bogen", "Flansch (Vorschweiß)", "T-Stück", "Reduzierung"], label_visibility="collapsed")

                try:
                    default_dn_idx = df['DN'].tolist().index(current_dn)
                except ValueError:
                    default_dn_idx = 0
                f_dn = cf2.selectbox("DN", df['DN'], index=default_dn_idx, label_visibility="collapsed")

                cf3, cf4 = st.columns([1, 1])
                f_cnt = cf3.number_input("Anzahl", 1, 10, 1)
                f_ang = 90.0
                if f_type == "Bogen":
                    f_ang = cf4.number_input("Winkel (°)", min_value=1.0, max_value=90.0,
                                             value=90.0, step=0.5, format="%.1f",
                                             help="Bogen-Zuschnittwinkel. 90° = Standard-BA3-Bogen.")
                else:
                    cf4.markdown("") # Spacer

                st.markdown("<br>", unsafe_allow_html=True)
                
                col_btn_add, col_btn_calc = st.columns(2)
                
                # Button A: Fügt Bauteil hinzu UND berechnet
                submitted_add = col_btn_add.form_submit_button("➕ Bauteil dazu", type="secondary", width="stretch")
                
                # Button B: Nur Berechnen
                submitted_calc = col_btn_calc.form_submit_button("🔄 Berechnen", type="primary", width="stretch")

            # --- LOGIK NACH DEM FORMULAR-SUBMIT ---
            
            # Fall A: Bauteil hinzufügen
            if submitted_add:
                deduct = calc.get_deduction(f_type, f_dn, pn, f_ang)
                uid = f"{len(st.session_state.fitting_list)}_{datetime.now().timestamp()}"
                nm = f"{f_type} DN{f_dn}" + (f" ({f_ang:g}°)" if f_type == "Bogen" else "")
                st.session_state.fitting_list.append(FittingItem(uid, nm, f_cnt, deduct, f_dn))
                st.toast(f"✅ {nm} hinzugefügt!", icon="➕")

            # Fall B oder A: Berechnen
            if submitted_add or submitted_calc:
                sum_fit = sum(i.total_deduction for i in st.session_state.fitting_list)
                sum_gap = sum(i.count for i in st.session_state.fitting_list) * gap
                sum_gskt = dicht_anz * dicht_thk
                total = sum_fit + sum_gap + sum_gskt
                final = raw_len - total
                
                st.session_state.last_calc_result = {
                    "final": final, "raw": raw_len, "total_deduct": total,
                    "info": f"Teile -{zahl(sum_fit, 1)} | Spalte -{zahl(sum_gap, 1)} | Dicht. -{zahl(sum_gskt, 1)}"
                }

            # 2. LISTE DER BEREITS GEWÄHLTEN BAUTEILE (JETZT HIER UNTERHALB)
            if st.session_state.fitting_list:
                st.divider()
                st.markdown("###### 🛒 Enthaltene Teile:")
                for i, item in enumerate(st.session_state.fitting_list):
                    with st.container():
                        cr1, cr2, cr3 = st.columns([3, 1.5, 0.5])
                        cr1.text(f"{item.count}x {item.name}")
                        cr2.text(f"-{zahl(item.total_deduction, 1)}")
                        if cr3.button("🗑️", key=f"d_{item.id}", help="Entfernen"):
                            st.session_state.fitting_list.pop(i)
                            st.rerun()
                
                if st.button("Alle Teile entfernen", type="secondary", key="clear_fits"):
                    st.session_state.fitting_list = []
                    st.rerun()

            # 3. ERGEBNIS & SPEICHERN
            if 'last_calc_result' in st.session_state:
                res = st.session_state.last_calc_result
                st.divider()
                
                if res['final'] < -MASS_TOLERANZ:
                    st.error(f"⚠️ Negativmaß! ({zahl(res['final'], 1)} mm)")
                else:
                    st.metric("Sägelänge", f"{zahl(res['final'], 1)} mm")
                    st.caption(res['info'])
                    
                    # Tolerance Stack Calculator
                    with st.expander("⚠️ Schweißnaht-Schrumpfung berücksichtigen", expanded=False):
                        st.caption("Kompensiert die Schrumpfung durch Schweißnähte (typisch: 1-3mm pro Naht)")
                        # Vorschlag aus der Bauteilliste: je Bauteil eine Naht + Anschlussnaht
                        est_welds = min(20, sum(i.count for i in st.session_state.fitting_list) + 1) \
                            if st.session_state.fitting_list else 2
                        tc1, tc2 = st.columns(2)
                        num_welds = tc1.number_input("Anzahl Nähte", min_value=1, max_value=20,
                                                     value=est_welds, step=1,
                                                     help="Vorbelegt aus der Bauteilliste – bei Bedarf überschreiben.")
                        shrinkage = tc2.number_input("Schrumpfung/Naht (mm)", min_value=0.5, max_value=5.0, value=2.0, step=0.5)
                        
                        tol_result = calc.apply_tolerance_stack(res['final'], num_welds, shrinkage)
                        
                        st.divider()
                        tm1, tm2 = st.columns(2)
                        tm1.metric("Original", f"{zahl(tol_result['original'], 1)} mm")
                        tm2.metric("Korrigiert", f"{zahl(tol_result['adjusted'], 1)} mm", delta=f"+{zahl(tol_result['compensation'], 1)} mm")
                        st.caption(f"📏 Für {tol_result['num_welds']} Nähte à {tol_result['shrinkage_per_weld']}mm")
                    
                    if st.button("💾 IN LISTE SPEICHERN", type="primary", width="stretch"):
                        final_name = cut_name if cut_name.strip() else f"Schnitt"
                        current_fittings_copy = list(st.session_state.fitting_list)
                        new_id = int(time.time() * 1000)
                        
                        new_cut = SavedCut(new_id, final_name, res['raw'], res['final'], 
                                         f"{len(current_fittings_copy)} Teile", 
                                         datetime.now().strftime("%H:%M"), 
                                         current_fittings_copy)
                        
                        st.session_state.saved_cuts.append(new_cut)
                        st.session_state.fitting_list = [] 
                        del st.session_state.last_calc_result
                        
                        st.toast("✅ Schnitt gespeichert!", icon="💾")
                        time.sleep(0.5)
                        st.rerun()

    # --- RECHTER BEREICH: LISTE ---
    with c_list:
        st.markdown("#### 📋 Schnittliste")
        action_bar = st.container()

        if not st.session_state.saved_cuts:
            st.info("Noch keine Schnitte vorhanden.")
            with action_bar:
                st.button("🗑️ Löschen", disabled=True, width="stretch")
        else:
            data = [asdict(c) for c in st.session_state.saved_cuts]
            df_s = pd.DataFrame(data)
            if 'Auswahl' not in df_s.columns: df_s['Auswahl'] = False
            
            df_display = df_s[['Auswahl', 'name', 'raw_length', 'cut_length', 'details', 'id']]
            
            edited_df = st.data_editor(
                df_display, 
                hide_index=True, 
                width="stretch",
                column_config={
                    "Auswahl": st.column_config.CheckboxColumn("☑️", width="small", default=False),
                    "name": st.column_config.TextColumn("Bez.", width="medium"), 
                    "raw_length": st.column_config.NumberColumn("Roh", format="%.0f"), 
                    "cut_length": st.column_config.NumberColumn("Säge", format="%.1f", width="medium"), 
                    "details": st.column_config.TextColumn("Info", width="small"), 
                    "id": None
                },
                disabled=["name", "raw_length", "cut_length", "details", "id"], 
                key="saw_editor_v4"
            )
            
            selected_rows = edited_df[edited_df['Auswahl'] == True]
            selected_ids = selected_rows['id'].tolist()
            num_sel = len(selected_ids)
            
            with action_bar:
                btns_disabled = (num_sel == 0)
                col_del, col_excel = st.columns([1, 1])

                if col_del.button(f"🗑️ Löschen ({num_sel})", disabled=btns_disabled, type="secondary", width="stretch"):
                    st.session_state.saved_cuts = [c for c in st.session_state.saved_cuts if c.id not in selected_ids]
                    st.toast(f"🗑️ {num_sel} Einträge gelöscht!", icon="🗑️")
                    time.sleep(0.5)
                    st.rerun()

                fname_base = f"Saege_PipeCraft_{datetime.now().strftime('%Y%m%d')}"
                excel_data = Exporter.to_excel(df_s)
                col_excel.download_button("📥 Excel (Alle)", excel_data, f"{fname_base}.xlsx", width="stretch")

            # --- OPTIMIZER BLOCK ---
            st.markdown("<div style='margin-top: 20px;'></div>", unsafe_allow_html=True)
            with st.expander("✂️ Schnitt-Optimierung (Verschnitt-Minimierung)", expanded=False):
                st.caption("Berechnet die optimale Aufteilung der gewählten Schnitte auf Stangen.")
                
                c_opt1, c_opt2 = st.columns(2)
                stock_len = c_opt1.number_input("Stangenlänge (mm)", value=6000.0, step=500.0)
                saw_width = c_opt2.number_input("Sägeblatt (mm)", value=3.0, step=0.5)
                
                if st.button("🚀 Optimierung starten", disabled=btns_disabled, width="stretch"):
                    # Gather cuts
                    requests = []
                    for cut in st.session_state.saved_cuts:
                        if cut.id in selected_ids: 
                            requests.append(CutRequest(id=cut.name, length=cut.cut_length))
                    
                    if not requests:
                        st.error("Bitte Schnitte auswählen!")
                    else:
                        result_bars = CuttingOptimizer.solve_ffd(requests, stock_len, saw_width)
                        st.session_state.opt_results = result_bars
                        st.toast("Optimierung fertig!")

                if 'opt_results' in st.session_state and st.session_state.opt_results:
                    bars = st.session_state.opt_results
                    total_waste = sum(b.waste for b in bars)
                    
                    st.divider()
                    st.markdown("##### Ergebnis:")
                    m1, m2 = st.columns(2)
                    m1.metric("Benötigte Stangen", f"{len(bars)} Stk")
                    m2.metric("Gesamtabfall", f"{zahl(total_waste/1000, 2)} m")
                    
                    fig_opt = Visualizer.plot_cutting_plan(bars)
                    if fig_opt:
                        st.pyplot(fig_opt, width="stretch")
                    
                    with st.expander("Detailliste"):
                        for b in bars:
                            st.markdown(f"**Stange {b.id}** (Rest: {zahl(b.waste, 1)}mm)")
                            txts = [f"{zahl(c.length, 0)}" for c in b.cuts]
                            st.caption(" | ".join(txts))

            st.markdown("<div style='margin-top: 20px;'></div>", unsafe_allow_html=True)
            if st.button("Alles Reset (Liste leeren)", type="secondary"):
                st.session_state.saved_cuts = []
                st.rerun()


def _spool_leer():
    return pd.DataFrame({
        "Bauteil": pd.Series(dtype="object"),
        "Mass (mm)": pd.Series(dtype="float"),
        "Einheit": pd.Series(dtype="object"),
        "Massart": pd.Series(dtype="object"),
        "Seite (mm)": pd.Series(dtype="float"),
        "Winkel": pd.Series(dtype="float"),
        "Richtung": pd.Series(dtype="object"),
        "DN": pd.Series(dtype="float"),
    })


def _spool_demo():
    z = lambda t, m=None, r=None, d=None, ma=None, s=None, w=None, e=None: {
        "Bauteil": t, "Mass (mm)": m, "Einheit": e, "Massart": ma,
        "Seite (mm)": s, "Winkel": w, "Richtung": r, "DN": d}
    return pd.DataFrame([
        z("Rohr", 800),
        z("Vorschweissflansch"),
        z("Armatur mit Flanschen", 300),
        z("Armatur mit Flanschen", 250),
        z("Vorschweissflansch"),
        z("Rohr", 1200),
        z("Bogen 90", r="N"),
        z("Rohr", 2500, ma="Achsmass"),
        z("T-Stueck"),
        z("Rohr", 1800),
        z("Versprung", 800, s=600, w=45),
        z("Bogen 90", r="Hoch"),
        z("Rohr", 1500),
    ])


# Ein Rohr in der Trasse ist 300 m lang. "300000" in ein Feld zu tippen, in dem
# eine Null zu viel oder zu wenig niemandem auffaellt, ist eine Fehlerquelle -
# darum die Spalte "Einheit". Gerechnet, gezeichnet und gesaegt wird weiter in
# mm: ein Vorbau von 47 mm und ein Rohr von 300 m stehen in derselben Rechnung.
_EINHEIT_TEILE = ("Rohr",)


def _spalten_fuer(d: pd.DataFrame, alle=False):
    """Welche Spalten diese Route in der Tabelle braucht.

    Sieben Spalten passen auf einem Handy nicht nebeneinander - man wischt bei
    jeder Zeile an Feldern vorbei, die fast immer leer sind. Seite und Winkel
    gehoeren zum Versprung, Einheit zum Rohr, DN zur Reduzierung: also erst
    zeigen, wenn so ein Bauteil in der Liste steht.
    """
    if alle:
        return ["Bauteil", "Mass (mm)", "Einheit", "Massart", "Seite (mm)",
                "Winkel", "Richtung", "DN"]
    vorhanden = set(d.get("Bauteil", pd.Series(dtype="object")).dropna())
    sp = ["Bauteil", "Mass (mm)", "Richtung"]
    if "Einheit" in d.columns and "Rohr" in vorhanden:
        sp.insert(2, "Einheit")
    if "Versprung" in vorhanden:
        sp[-1:-1] = ["Seite (mm)", "Winkel"]
    # Der Bogenwinkel wird selten gebraucht - die allermeisten Boegen sind 90er.
    # Darum steht die Spalte nicht dauernd im Weg, sondern kommt ueber "Alle
    # Spalten zeigen" dazu. Sobald aber irgendwo ein Winkel eingetragen ist,
    # bleibt sie sichtbar: sonst verschwindet der Wert aus dem Blick, obwohl er
    # die Saegelaenge veraendert.
    elif _hat_werte(d, "Winkel"):
        sp.insert(-1, "Winkel")
    if "Reduzierung" in vorhanden:
        sp.append("DN")
    return sp


def _route_knoepfe(bauteile: pd.DataFrame, abzweige: pd.DataFrame):
    """Leeren und Beispiel laden - **unter** der Zeichnung.

    Oben standen sie als erste Knoepfe ueber der Tabelle, mitten im Arbeiten.
    Und wichtiger: dort laufen sie, **bevor** die Tabelle gezeichnet ist. Der
    Knopf sah deshalb nur den zuletzt geladenen Bestand, nicht das gerade
    Eingetippte - bei einer frisch getippten Route hielt er sie fuer leer,
    fragte nicht nach und warf sie weg. Hier unten liegt beides vor.
    """
    b1, b2 = st.columns(2)
    if b1.button("\U0001f5d1️ Leeren", key="sp_clear", width="stretch"):
        # Leeren wirft die ganze Route weg und laesst sich nicht rueckgaengig
        # machen - der einzige Knopf hier, der das tut. Also nachfragen. Ist
        # wirklich nichts da, gibt es nichts zu verlieren; dann nicht fragen.
        leer = (bauteile.dropna(how="all").empty
                and abzweige.dropna(how="all").empty)
        if leer:
            st.session_state.sp_base = _spool_leer()
            st.session_state.sp_bbase = _branch_leer()
            st.session_state.sp_nonce += 1
        else:
            st.session_state.sp_leeren_frage = True
        st.rerun()
    if b2.button("\U0001f4ce Beispiel laden", key="sp_demo", width="stretch"):
        st.session_state.sp_base = _spool_demo()
        st.session_state.sp_bbase = _branch_demo()
        st.session_state.sp_nonce += 1
        st.rerun()

    if st.session_state.get("sp_leeren_frage"):
        st.warning("Wirklich alles leeren? Bauteile und Abzweige sind dann "
                   "weg - das laesst sich nicht rueckgaengig machen. "
                   "Vorher lieber ueber **Route speichern** sichern.")
        l1, l2 = st.columns(2)
        if l1.button("\U0001f5d1️ Ja, leeren", key="sp_clear_ja",
                     type="primary", width="stretch"):
            st.session_state.sp_base = _spool_leer()
            st.session_state.sp_bbase = _branch_leer()
            st.session_state.sp_nonce += 1
            st.session_state.pop("sp_leeren_frage", None)
            st.rerun()
        if l2.button("Abbrechen", key="sp_clear_nein", width="stretch"):
            st.session_state.pop("sp_leeren_frage", None)
            st.rerun()


def _tabelle_uebernehmen():
    """Das Getippte in den Bestand holen und die Tabelle neu aufbauen lassen.

    Streamlit bildet die Kennung einer Tabelle mit `num_rows="dynamic"` unter
    anderem aus der **Spaltenreihenfolge** (data_editor.py: die stabile
    Kennung ueber eine Datensignatur gibt es nur bei `num_rows="fixed"`).
    Aendert sich der Spaltensatz, ist das fuer Streamlit eine *andere*
    Tabelle: der Editor faengt leer an, und alles, was seit dem letzten Laden
    eingetippt wurde, ist weg - ohne Meldung.

    Genau das ist passiert, wenn man "Alle Spalten zeigen" umgelegt hat.
    Darum vor jedem Spaltenwechsel hier durch: erst sichern, dann umbauen.
    """
    d = st.session_state.get("sp_aktuell")
    if d is not None:
        st.session_state.sp_base = d.copy()
    st.session_state.sp_nonce = st.session_state.get("sp_nonce", 0) + 1


def _hat_werte(d: pd.DataFrame, spalte):
    """Steht in dieser Spalte ueberhaupt etwas? Danach entscheidet sich, ob
    sie in der Tabelle eingeblendet wird - eine leere Spalte kostet auf dem
    Handy nur Breite."""
    return spalte in d.columns and bool(d[spalte].notna().any())


def _parts_in_mm(d: pd.DataFrame):
    """Bauteilzeilen fuer den Rechner - Meter-Angaben in mm umrechnen.

    Gibt die Zeilen und eine Liste von Hinweisen zurueck. Die Einheit wirkt
    nur beim Rohr: eine Armatur hat ihre Baulaenge in mm, ein Versprung seinen
    Versatz, ein Bogen gar kein Mass. Steht dort trotzdem "m", wird das
    gemeldet statt still geschluckt - eine verschluckte Einheit waere ein
    Schnitt um Faktor tausend daneben.
    """
    zeilen, hinweise = [], []
    for nr, z in enumerate(d.to_dict("records"), start=1):
        z = dict(z)
        eh = z.get("Einheit")
        eh = "" if eh is None or pd.isna(eh) else str(eh).strip()
        if eh == "m":
            teil = z.get("Bauteil")
            teil = "" if pd.isna(teil) else str(teil).strip()
            mass = z.get("Mass (mm)")
            if teil in _EINHEIT_TEILE:
                if not pd.isna(mass):
                    z["Mass (mm)"] = float(mass) * 1000.0
            else:
                hinweise.append(
                    "Zeile %d (%s): die Einheit 'm' wirkt nur beim Bauteil "
                    "Rohr - das Mass wird als mm gerechnet."
                    % (nr, teil or "ohne Bauteil"))
        zeilen.append(z)
    return zeilen, hinweise


def _branch_leer():
    return pd.DataFrame({
        "An Bauteil": pd.Series(dtype="float"),
        "Art": pd.Series(dtype="object"),
        "Richtung": pd.Series(dtype="object"),
        "DN": pd.Series(dtype="float"),
        "Abstand (mm)": pd.Series(dtype="float"),
        "Rohrlaenge (mm)": pd.Series(dtype="float"),
        "Ende": pd.Series(dtype="object"),
    })


def _branch_demo():
    return pd.DataFrame([
        {"An Bauteil": 9, "Art": "Fertig-T", "Richtung": "Runter", "DN": 80,
         "Abstand (mm)": None, "Rohrlaenge (mm)": 1200,
         "Ende": "Vorschweissflansch"},
        {"An Bauteil": 8, "Art": "Anschweissstutzen", "Richtung": "Hoch", "DN": 50,
         "Abstand (mm)": 800, "Rohrlaenge (mm)": 600, "Ende": "offenes Ende"},
    ])


def _abzweig_position_ergaenzen(branches, parts):
    """Die Bauteilnummer eines Abzweigs selbst finden.

    "An Bauteil Nr." ist die Zeilennummer aus der Bauteilliste. Die musste
    man bisher abzaehlen und abtippen - am Graben, auf dem Handy, in einer
    Liste mit dreizehn Zeilen. Dabei ist sie meistens eindeutig: ein
    Fertig-T kann nur auf einem T-Stueck sitzen, ein Anschweissstutzen nur
    auf einem Rohr.

    Gezaehlt wird genau wie in build_spool: die **Zeilennummer der
    Eingabetabelle**, leere und ungueltige Zeilen mitgezaehlt (dort
    `enumerate(parts)`, `row = i + 1`). Wuerde hier anders gezaehlt, zeigte
    der Abzweig stillschweigend auf das falsche Bauteil - schlimmer als
    gar keine Automatik.

    Gibt die ergaenzten Zeilen und Hinweise zurueck. Was die App selbst
    eingesetzt hat, kommt auf den Schirm: wer die Zahl nicht sieht, prueft
    sie nicht.
    """
    WIRT = {"Fertig-T": "T-Stueck", "Anschweissstutzen": "Rohr"}

    def _txt(v):
        return "" if v is None or pd.isna(v) else str(v).strip()

    # Zeilennummern je Bauteilart - dieselbe Zaehlung wie build_spool
    kandidaten = {}
    for nr, teil in enumerate((parts or [])[:60], start=1):
        kandidaten.setdefault(_txt(teil.get("Bauteil")), []).append(nr)

    # Von Hand eingetragene Nummern nicht ein zweites Mal vergeben
    belegt = set()
    for b in branches:
        try:
            belegt.add(int(b.get("An Bauteil")))
        except (TypeError, ValueError):
            pass

    raus, hinweise = [], []
    for b in branches:
        b = dict(b)
        try:
            int(b.get("An Bauteil"))
            hat_nummer = True
        except (TypeError, ValueError):
            hat_nummer = False
        # Eine voellig leere Zeile ist keine Eingabe, sondern die freie
        # Zeile, die die Tabelle immer unten anhaengt.
        leer = not any(_txt(b.get(k)) for k in
                       ("Art", "Richtung", "DN", "Rohrlaenge (mm)"))
        if hat_nummer or leer:
            raus.append(b)
            continue

        art = _txt(b.get("Art")) or "Fertig-T"
        wirt = WIRT.get(art, "T-Stueck")
        alle = kandidaten.get(wirt, [])
        frei = [n for n in alle if n not in belegt]
        if not alle:
            hinweise.append(
                "Abzweig (%s): in der Bauteilliste steht kein %s - "
                "erst eins in die Kette einfuegen." % (art, wirt))
        elif not frei:
            hinweise.append(
                "Abzweig (%s): alle %s der Liste (Nr. %s) haben schon einen "
                "Abzweig. Nummer von Hand eintragen."
                % (art, wirt, ", ".join(str(n) for n in alle)))
        else:
            b["An Bauteil"] = float(frei[0])
            belegt.add(frei[0])
            hinweise.append(
                "Abzweig (%s) automatisch auf **Bauteil %d** gesetzt%s."
                % (art, frei[0],
                   " - das einzige %s in der Liste" % wirt if len(alle) == 1
                   else " - erstes freies %s von %d" % (wirt, len(alle))))
        raus.append(b)
    return raus, hinweise


def _df_rein(d: pd.DataFrame):
    """DataFrame -> Liste einfacher Dicts, JSON-tauglich (NaN wird None)."""
    return [{k: (None if pd.isna(v) else v) for k, v in z.items()}
            for z in d.to_dict("records")]


def _df_zurueck(rows, leer_fn):
    """Gespeicherte Zeilen zurueck in eine Tabelle, Spalten wie im Original."""
    leer = leer_fn()
    if not rows:
        return leer
    d = pd.DataFrame(rows)
    for sp_ in leer.columns:                  # fehlende Spalten ergaenzen
        if sp_ not in d.columns:
            d[sp_] = None
    return d[list(leer.columns)]


SPEICHER_SCHLUESSEL = "pipecraft_route"
SPEICHER_SEITE = "pipecraft_seite"


def _speicher():
    """Zugriff auf den Browser-Speicher, oder None wenn es ihn nicht gibt."""
    if LocalStorage is None:
        return None
    try:
        return LocalStorage(key="pc_store")
    except Exception:
        return None                            # privates Surfen, gesperrt


def _speicher_schreiben(gepackt: str):
    _speicher_setzen(SPEICHER_SCHLUESSEL, gepackt, "pc_store_set")


def _speicher_setzen(schluessel: str, wert: str, komp_key: str):
    sp_ = _speicher()
    if sp_ is None:
        return
    try:
        if sp_.getItem(schluessel) != wert:
            sp_.setItem(schluessel, wert, key=komp_key)
    except Exception:
        pass


def _speicher_lesen(schluessel: str = SPEICHER_SCHLUESSEL):
    sp_ = _speicher()
    if sp_ is None:
        return None
    try:
        return sp_.getItem(schluessel)
    except Exception:
        return None


def _stand_packen(stand: dict) -> str:
    """Route klein genug fuer die Adresszeile: kompaktes JSON, gepackt, base64.

    Gemessen: 13 Zeilen ergeben rund 440 Zeichen, 52 Zeilen rund 510 - die
    Zeilen wiederholen sich stark, deshalb packt es so gut. Browser vertragen
    ein Vielfaches davon.
    """
    roh = json.dumps(stand, separators=(",", ":"), ensure_ascii=False)
    return base64.urlsafe_b64encode(
        zlib.compress(roh.encode("utf-8"), 9)).decode("ascii")


def _stand_entpacken(text: str) -> dict:
    roh = zlib.decompress(base64.urlsafe_b64decode(text.encode("ascii")))
    return json.loads(roh.decode("utf-8"))


def _stand_anwenden(geladen: dict):
    """Geladene Route in den Sitzungsspeicher schreiben.

    Wird von zwei Seiten benutzt: beim Laden einer Datei und beim
    Wiederherstellen aus der Adresszeile. Die Widgets holen sich ihren Wert
    aus dem Zustand - setzen und neu laden, dann stehen die Felder richtig.
    """
    if not isinstance(geladen, dict) or "bauteile" not in geladen:
        raise ValueError("keine PipeCraft-Route")
    st.session_state.sp_base = _df_zurueck(geladen.get("bauteile"), _spool_leer)
    st.session_state.sp_bbase = _df_zurueck(geladen.get("abzweige"),
                                            _branch_leer)
    st_ = geladen.get("start") or {}
    pj = geladen.get("projekt") or {}
    for schluessel, wert in (
            ("sp_dn", st_.get("dn")), ("sp_dir", st_.get("richtung")),
            ("sp_stock", st_.get("stange")), ("sp_ends", st_.get("enden")),
            ("sp_werk", pj.get("werkstoff")), ("sp_sched", pj.get("schedule")),
            ("sp_line", pj.get("leitung")), ("sp_dwg", pj.get("zeichnr")),
            ("sp_prj", pj.get("projekt")), ("sp_by", pj.get("ersteller")),
            ("sp_p", pj.get("druck")), ("sp_t", pj.get("temp")),
            ("sp_iso", pj.get("isol")),
            ("sp_x", pj.get("x")), ("sp_y", pj.get("y")),
            ("sp_z", pj.get("z"))):
        if wert is None:
            continue
        if schluessel in ("sp_dn", "sp_stock"):
            wert = int(wert)
        elif schluessel in ("sp_x", "sp_y", "sp_z"):
            wert = int(round(float(wert)))
        st.session_state[schluessel] = wert
    st.session_state.sp_nonce = st.session_state.get("sp_nonce", 0) + 1


def render_spool(calc: PipeCalculator, df: pd.DataFrame, dn_global: int, pn: str):
    st.markdown('<div class="machine-header-geo">\U0001f9ed ROHRFOLGE-SKIZZE</div>',
                unsafe_allow_html=True)
    render_tool_help("spool")

    dn_list = list(df['DN'])
    try:
        dn_idx = dn_list.index(dn_global)
    except ValueError:
        dn_idx = 5

    # Startwerte und Projektdaten in die Seitenleiste: die stellt man einmal je
    # Job ein und fasst sie danach nicht mehr an. Vorne standen sie im Weg -
    # am Handy war die Seite schon mit leerer Route fast zwei Bildschirme hoch,
    # bevor ueberhaupt eine Zeichnung kam. Tabelle und Zeichnung ruecken damit
    # nach oben, wo man sie braucht.
    with st.sidebar:
        st.markdown("#### 🧭 Rohrfolge")
        dn_start = st.selectbox("Start-Nennweite", dn_list, index=dn_idx,
                                key="sp_dn")
        dir_start = st.selectbox("Start-Richtung",
                                 list(PipeCalculator.ROUTE_DIRS.keys()),
                                 index=2, key="sp_dir")
        stock = st.number_input(
            "Rohr-Stangenlaenge (mm)", min_value=1000, value=6000, step=500,
            key="sp_stock",
            help="Ab dieser Laenge braucht ein Rohrstueck zusaetzliche "
                 "Rundnaehte - die werden mitgezaehlt.")
        count_ends = st.checkbox(
            "Anschluesse aussen mitzaehlen", value=True, key="sp_ends",
            help="Zaehlt die beiden freien Enden der Kette als Anschlussnaht "
                 "bzw. Flanschverbindung mit.")

        with st.expander("📋 Projektdaten", expanded=False):
            werkstoff = st.text_input(
                "Werkstoff", value="P235GH", key="sp_werk",
                help="Steht in der Stueckliste bei Rohr, Boegen, T-Stuecken "
                     "und Flanschen. Verbindlich ist die Projektspezifikation.")
            schedule = st.selectbox(
                "Schedule / Wanddicke", ["STD", "Sch10", "XS", "Sch160", "XXS"],
                key="sp_sched",
                help="Nach ASME B36.10M. Bestimmt die Wanddicke in der "
                     "Stueckliste. STD = Sch40 bis 12 Zoll.")
            leitung = st.text_input(
                "Leitungsnummer", value="", key="sp_line",
                help="Zum Beispiel 80-PL-1001-P235GH. Steht im Titelblock.")
            zeichnr = st.text_input("Zeichnungsnummer", value="", key="sp_dwg")
            projekt = st.text_input("Projekt / Anlage", value="", key="sp_prj")
            ersteller = st.text_input("Erstellt von", value="", key="sp_by")
            druck = st.text_input("Auslegungsdruck", value="", key="sp_p",
                                  help="Zum Beispiel 16 bar.")
            temp = st.text_input("Auslegungstemperatur", value="", key="sp_t",
                                 help="Zum Beispiel 120 Grad C.")
            isol = st.text_input("Isolierung", value="", key="sp_iso",
                                 help="Zum Beispiel 60 mm MW oder keine.")
            x_start = st.number_input(
                "X Startpunkt (mm)", value=0, step=100, key="sp_x",
                help="Ost-Koordinate im Anlagenraster. Nur fuer die Nahtliste "
                     "- die Skizze aendert sich dadurch nicht.")
            y_start = st.number_input(
                "Y Startpunkt (mm)", value=0, step=100, key="sp_y",
                help="Nord-Koordinate im Anlagenraster.")
            z_start = st.number_input(
                "Z Startpunkt (mm)", value=0, step=100, key="sp_z",
                help="Hoehe des ersten Bauteils. Nur der Nullpunkt fuer die "
                     "Z-Spalte der Nahtliste - ohne Anlagenraster auf 0 "
                     "lassen.")
            st.caption("X = Ost, Y = Nord, Z = Hoehe (EL). Ohne Anlagenraster "
                       "alles auf 0 lassen - dann sind es Relativmasse ab dem "
                       "ersten Bauteil. Leere Felder bleiben im Titelblock "
                       "leer.")

    # Nur das Noetigste steht offen. Der Rest ist Nachschlagewissen und stand
    # frueher als Textwand ueber der Tabelle - man liest sie einmal und danach
    # nimmt sie nur noch Platz weg.
    st.caption(
        "Eine Zeile = **ein Bauteil**, in Einbaureihenfolge. **Mass** nur bei "
        "*Rohr* und *Armatur*. **Zeile loeschen:** links am Zeilenkopf "
        "anklicken und Entf druecken."
    )
    with st.expander("ℹ️ Was in welche Spalte gehoert", expanded=False):
        st.markdown(
            "- **Mass** - bei *Rohr* die Saegelaenge, bei *Armatur* die "
            "Baulaenge. Boegen, Flansche und T-Stuecke kommen aus der "
            "DN-Tabelle, da bleibt das Feld leer.\n"
            "- **Massart** - normalerweise leer, dann gilt **Achsmass**: die "
            "App zieht Boegen, Flansche, T-Stuecke und Reduzierungen selbst "
            "ab. Nur wenn du schon die fertige Saegelaenge hast, stellst du "
            "*Rohrlaenge* ein.\n"
            "- **Richtung** - beim Bogen die **neue** Laufrichtung.\n"
            "- **Winkel** - beim *Bogen* der Richtungswechsel in Grad, leer "
            "= 90. Fuer krumme Winkel wie 66 Grad: die Ecke wird weiter auf "
            "der Achse gezeichnet, auf dem Blatt steht die echte Zahl - und "
            "der Abzug je Bogenseite stimmt (R x tan(Winkel/2)). Die Spalte "
            "kommt ueber **Alle Spalten zeigen** dazu und bleibt sichtbar, "
            "sobald ein Winkel drinsteht.\n"
            "- **Einheit** - beim *Rohr*: **m** statt mm, fuer lange "
            "Trassenrohre (300 statt 300000).\n"
            "- **DN** - nur bei einer Reduzierung (neue Nennweite ab dort)."
            "\n"
            "- **Versprung** - *Mass* ist die **Hoehe**, dazu *Seite* und "
            "*Winkel* (45 Grad ueblich). **Richtung** sagt, wohin der Versatz "
            "geht: *Hoch/Runter* fuer die Hoehe, *N/O/S/W* fuer die Seite "
            "(leer = Hoehe nach Vorzeichen, Seite nach links). Die App macht "
            "daraus zwei Boegen mit schraegem Rohr und rechnet Rohrweg, "
            "Verdrehung und Saegelaenge.\n\n"
            "Bauteile duerfen direkt aneinander stossen - ein Rohr dazwischen "
            "ist nicht noetig."
        )


    if "sp_base" not in st.session_state:
        st.session_state.sp_base = _spool_leer()
        st.session_state.sp_bbase = _branch_leer()
        st.session_state.sp_nonce = 0
        # Frische Sitzung, aber in der Adresse steht eine Route: das ist der
        # Fall "Seite war weg" - Handy gesperrt, App gewechselt, aus Versehen
        # geschlossen. Nicht einfach einspielen, sondern fragen; sonst legt
        # sich ein alter Stand ueber einen neu angefangenen.
        mit = st.query_params.get("r")
        if mit:
            try:
                st.session_state.sp_wieder = _stand_entpacken(mit)
            except Exception:
                pass                          # kaputte Adresse: einfach ignorieren

    if "sp_wieder" in st.session_state:
        st.info("Es ist noch ein Stand von vorhin da - die Seite war "
                "zwischendurch zu. Laden?")
        w1, w2 = st.columns(2)
        if w1.button("↩️ Stand laden", key="sp_wieder_ja",
                     type="primary", width="stretch"):
            try:
                _stand_anwenden(st.session_state.pop("sp_wieder"))
            except Exception as exc:
                st.session_state.pop("sp_wieder", None)
                st.error("Der Stand liess sich nicht laden: %s" % exc)
            st.rerun()
        if w2.button("🗑️ Verwerfen", key="sp_wieder_nein",
                     width="stretch"):
            st.session_state.pop("sp_wieder", None)
            st.rerun()

    nonce = st.session_state.sp_nonce
    spalten = _spalten_fuer(st.session_state.sp_base,
                            st.session_state.get("sp_alle_spalten"))
    # Steht die Einheit daneben, waere "Mass (mm)" in der Ueberschrift gelogen.
    mass_titel = "Mass" if "Einheit" in spalten else "Mass (mm)"

    edited = st.data_editor(
        st.session_state.sp_base, num_rows="dynamic", width="stretch",
        key=f"sp_ed_{nonce}", column_order=spalten,
        column_config={
            # Feste Breiten statt "medium": auf einem 375-Pixel-Handyschirm
            # muessen Bauteil, Mass und Einheit nebeneinander passen, sonst
            # haengt die Einheit halb ueber dem Rand und man findet sie nicht.
            "Bauteil": st.column_config.SelectboxColumn(
                "Bauteil", options=PipeCalculator.SPOOL_PARTS, required=True,
                width=124),
            # Kein festes "%d" mehr: eine Trassenlaenge von 287,45 m braucht
            # Nachkommastellen, ein Saegemass von 800 mm nicht. "%g" zeigt
            # beides so, wie man es hinschreibt - 800 bleibt 800.
            "Mass (mm)": st.column_config.NumberColumn(
                mass_titel, min_value=0, format="%g", width=80,
                help="Rohr = das gemessene Mass (standardmaessig **Achsmass**, "
                     "siehe Spalte Massart), Armatur = Baulaenge (EN 558). "
                     "Sonst leer. Steht daneben die Spalte **Einheit** auf "
                     "'m', ist das Mass in Metern gemeint."),
            "Einheit": st.column_config.SelectboxColumn(
                "Einheit", options=["mm", "m"], width=78,
                help="Leer oder **mm** = wie bisher. **m** = das Mass daneben "
                     "ist in Metern, fuer lange Trassenrohre: 300 statt "
                     "300000. Gilt nur beim Bauteil **Rohr**; gerechnet, "
                     "gezeichnet und gesaegt wird weiter in Millimetern."),
            "Seite (mm)": st.column_config.NumberColumn(
                "Seite (mm) - Versprung", step=10, format="%d",
                help="Nur Versprung: Seitenversatz. + = nach links zur "
                     "Laufrichtung. Die Hoehe kommt in die Spalte 'Mass (mm)'."),
            "Winkel": st.column_config.NumberColumn(
                "Winkel", min_value=1, max_value=179, format="%g", width=72,
                help="**Bogen**: der Richtungswechsel in Grad - leer = 90. Die "
                     "Ecke wird weiter auf der Isometrie-Achse gezeichnet, auf "
                     "dem Blatt steht aber die echte Zahl. Wichtig fuers Saegen: "
                     "der Abzug je Bogenseite ist R x tan(Winkel/2), bei einem "
                     "flacheren Bogen also deutlich kleiner. "
                     "**Versprung**: Bogenwinkel der beiden Boegen (5 bis 85 "
                     "Grad), ueblich 45."),
            "Massart": st.column_config.SelectboxColumn(
                "Massart (leer = Achsmass)", options=PipeCalculator.MASSARTEN,
                help="**Leer oder Achsmass** (Voreinstellung): das Mass geht "
                     "von Bezugspunkt zu Bezugspunkt der Nachbarn - Bogen = "
                     "Eckpunkt, Flansch = Dichtflaeche, Armatur = "
                     "Aussenflaeche, T-Stueck = Rohrmitte. Die Formteile "
                     "werden abgezogen, der Abzug steht in der Saegeliste. "
                     "**Rohrlaenge**: das Mass ist schon die fertige "
                     "Saegelaenge, es wird nichts abgezogen."),
            "Richtung": st.column_config.SelectboxColumn(
                "Richtung", options=list(PipeCalculator.ROUTE_DIRS.keys()),
                help="Beim **Bogen**: die neue Laufrichtung dahinter. Beim "
                     "**Versprung**: wohin der Versatz geht - Hoch/Runter "
                     "setzt die Hoehenrichtung, N/O/S/W die Seitenrichtung. "
                     "Leer = Hoehe nach dem Vorzeichen, Seite nach links. "
                     "Zeigt sie in die Laufrichtung, gaebe es keinen Versatz - "
                     "das wird gemeldet."),
            "DN": st.column_config.NumberColumn(
                "DN (nur Reduzierung)", min_value=10, step=5, format="%d"),
        },
    )
    # Was gerade in der Tabelle steht - auch das, was noch nirgends gesichert
    # ist. Daran haengen der Leeren-Knopf weiter unten und der Spaltensatz.
    st.session_state.sp_aktuell = edited

    st.toggle("Alle Spalten zeigen", key="sp_alle_spalten",
              on_change=_tabelle_uebernehmen,
              help="Blendet auch Massart, Seite, Winkel und DN ein - die "
                   "braucht man nur beim Versprung, bei der Reduzierung oder "
                   "wenn man schon die fertige Saegelaenge hat. Steht ein "
                   "Versprung oder eine Reduzierung in der Liste, erscheinen "
                   "die passenden Spalten von selbst.")

    # Braucht die Route inzwischen andere Spalten - weil gerade ein Rohr, ein
    # Versprung oder eine Reduzierung dazugekommen ist? Dann die Tabelle einmal
    # neu aufbauen und vorher das Getippte sichern. Ohne das Sichern waeren die
    # Zeilen weg, siehe _tabelle_uebernehmen.
    if _spalten_fuer(edited, st.session_state.get("sp_alle_spalten")) != spalten:
        _tabelle_uebernehmen()
        st.rerun()

    # bewusst NICHT zurueckschreiben - der Rechner bekommt eine Kopie
    parts, einheit_hinweise = _parts_in_mm(edited)
    for h in einheit_hinweise:
        st.warning("⚠️ " + h)

    with st.expander("\u2795 Abzweige / Stutzen", expanded=False):
        st.caption("**An Bauteil** = Nummer aus der Bauteilliste unten. *Fertig-T* "
                   "sitzt auf einem **T-Stueck** der Kette, *Anschweissstutzen* auf "
                   "einem **Rohr**. **Stutzen bei** = Abstand ab Rohranfang, wo der "
                   "Stutzen aufgeschweisst wird (leer = Mitte). "
                   "**Rohrlaenge** = Saegelaenge des Abzweigrohrs.")
        bedited = st.data_editor(
            st.session_state.sp_bbase, num_rows="dynamic", width="stretch",
            key=f"sp_bed_{nonce}",
            column_config={
                "An Bauteil": st.column_config.NumberColumn(
                    "An Bauteil Nr.", min_value=1, step=1, format="%d"),
                "Art": st.column_config.SelectboxColumn(
                    "Art", options=PipeCalculator.BRANCH_ARTEN),
                "Richtung": st.column_config.SelectboxColumn(
                    "Richtung", options=list(PipeCalculator.ROUTE_DIRS.keys())),
                "DN": st.column_config.NumberColumn("DN Abzweig", min_value=10,
                                                    step=5, format="%d"),
                "Abstand (mm)": st.column_config.NumberColumn(
                    "Stutzen bei (mm)", min_value=0, step=10, format="%d",
                    help="Nur Anschweissstutzen: Abstand ab **Achspunkt** des "
                         "Rohres (Bogenecke bzw. Flanschflaeche) bis zur "
                         "Stutzenmitte - dieselbe Stelle, ab der auch das "
                         "Rohrmass zaehlt. Leer = Rohrmitte. Die Saegeliste "
                         "rechnet daraus die Zahl, die du auf dem "
                         "geschnittenen Rohr anreisst."),
                "Rohrlaenge (mm)": st.column_config.NumberColumn(
                    "Mass ab OK Rohr (mm)", min_value=0, step=10, format="%d",
                    help="Von der **Oberkante des Hauptrohres** bis zum Ende "
                         "des Abzweigs (Flanschflaeche). Nicht ab Rohrmitte - "
                         "sonst steckt der halbe Rohrdurchmesser im Mass. "
                         "Stutzenhoehe und Endbauteil werden abgezogen, die "
                         "Saegeliste zeigt die Rohrlaenge zum Saegen."),
                "Ende": st.column_config.SelectboxColumn(
                    "Ende", options=PipeCalculator.BRANCH_ENDS),
            },
        )
        branches = bedited.to_dict("records")
        # Fehlende "An Bauteil Nr." selbst einsetzen - und zeigen, was
        # eingesetzt wurde. Die Hinweise stehen noch IM Kasten, direkt
        # unter der Tabelle: dort schaut man hin, waehrend man die Zeile
        # tippt. Eine Zeile weiter draussen waere der Kasten zugeklappt
        # und der Hinweis unsichtbar.
        branches, _abz_hinweise = _abzweig_position_ergaenzen(branches, parts)
        for _h in _abz_hinweise:
            st.caption("\u2139\ufe0f " + _h)

    # ---- Speichern / Laden ---------------------------------------------
    # Als Datei, nicht "im Programm": auf Streamlit Cloud gehoert dir kein
    # Speicher, der Server wird neu gestartet und waere wieder leer. Die Datei
    # liegt bei dir, geht per Mail an den Kollegen und kann zum Job abgeheftet
    # werden.
    with st.expander("💾 Route speichern / laden", expanded=False):
        stand = {
            "pipecraft": 1,
            "gespeichert": datetime.now().strftime("%d.%m.%Y %H:%M"),
            "bauteile": _df_rein(edited),
            "abzweige": _df_rein(bedited),
            "start": {"dn": int(dn_start), "richtung": dir_start,
                      "stange": float(stock), "enden": bool(count_ends)},
            "projekt": {"werkstoff": werkstoff, "schedule": schedule,
                        "leitung": leitung, "zeichnr": zeichnr,
                        "projekt": projekt, "ersteller": ersteller,
                        "druck": druck, "temp": temp, "isol": isol,
                        "x": float(x_start), "y": float(y_start),
                        "z": float(z_start)},
        }
        name = (leitung or zeichnr or "Rohrfolge").strip().replace(" ", "_")
        s1, s2 = st.columns([1, 2])
        s1.download_button(
            "💾 Route speichern",
            json.dumps(stand, indent=1, ensure_ascii=False),
            file_name="%s_DN%d.json" % (name, int(dn_start)),
            mime="application/json", key="sp_save", width="stretch",
            help="Speichert Bauteile, Abzweige, Startwerte und Projektdaten "
                 "in eine Datei. Die kannst du spaeter wieder laden oder "
                 "weitergeben.")
        hoch = s2.file_uploader("Route laden", type=["json"],
                                key="sp_load_%d" % nonce,
                                label_visibility="collapsed")
        if hoch is not None:
            try:
                _stand_anwenden(json.loads(hoch.getvalue().decode("utf-8")))
                st.rerun()
            except Exception as exc:          # kaputte oder fremde Datei
                st.error("Die Datei liess sich nicht laden: %s" % exc)

    # Autospeichern in die Adresszeile. Streamlit haelt alles nur im
    # Arbeitsspeicher der laufenden Sitzung - laedt die Seite neu (auf dem
    # iPhone reicht ein Wechsel in eine andere App), ist die Route weg. In der
    # Adresse ueberlebt sie das, laesst sich als Lesezeichen ablegen und dem
    # Kollegen schicken.
    #
    # Nicht schreiben, solange ein Wiederherstellen ansteht: sonst
    # ueberschreibt der leere Anfangszustand genau den Stand, den man gerade
    # angeboten bekommt.
    if "sp_wieder" not in st.session_state:
        gepackt = _stand_packen(stand)
        if st.query_params.get("r") != gepackt:
            st.query_params["r"] = gepackt
        # Eine leere Route nicht ablegen: sonst wird man beim naechsten
        # Oeffnen nach einem Stand gefragt, in dem nichts drinsteht.
        if not edited.dropna(how="all").empty:
            _speicher_schreiben(gepackt)

    sp = calc.build_spool(parts, int(dn_start), pn, dir_start=dir_start,
                          el_start=float(z_start), stock_len=float(stock),
                          branches=branches,
                          count_ends=bool(count_ends),
                          x_start=float(x_start), y_start=float(y_start),
                          werkstoff=werkstoff.strip() or "-", schedule=schedule)
    if "error" in sp:
        st.info(sp["error"])
        _route_knoepfe(edited, bedited)
        return

    for w in sp["warnings"]:
        st.warning("\u26a0\ufe0f " + w)

    z1, z2, z3, z4 = st.columns([2, 1, 1, 1])
    modus = z1.selectbox(
        "Ansicht", Visualizer.MODI, index=0, key="sp_modus",
        help="Eine Zeichnung kann nicht alles gleichzeitig zeigen, ohne "
             "unleserlich zu werden. Jede Ansicht bringt das, was fuer "
             "diesen Job gebraucht wird: **Aufmass & Saegen** = "
             "Bauteilnummern und Versprung-Details. **Schweissen** = "
             "Nahtzeichen und Nahtnummern. **Montage** = Positionsballons. "
             "**Alles** legt alles uebereinander - nur fuer den Ueberblick. "
             "Die **Masse stehen in jeder Ansicht** dabei; raus nimmt sie "
             "nur der Schalter 'Masse ausblenden'.")
    massstab = z2.toggle("massstaeblich", value=False, key="sp_scale",
                         help="Aus (empfohlen): wie eine echte Isometrie - kurze "
                              "Teile bleiben sichtbar, lange Laeufe erdruecken die "
                              "Zeichnung nicht. Die Masse stimmen trotzdem.")
    ohne_masse = z3.toggle("Masse ausblenden", value=False, key="sp_nomass",
                           help="Nimmt alle Masslinien raus - Rohrfolge, "
                                "Bauteile und Symbole bleiben. Gut, um die "
                                "Leitung selbst zu zeigen oder ein Blatt zum "
                                "Selbst-Eintragen mitzunehmen. Die Masse "
                                "stehen weiter in der Saegeliste und im "
                                "Excel-Export.")
    raster = z4.toggle("Isometriepapier", value=False, key="sp_raster",
                       help="Legt das Raster in den Hintergrund, auf dem man "
                            "eine Iso von Hand zeichnet: Linien in den drei "
                            "Achsrichtungen (30 Grad rechts, 30 Grad links, "
                            "senkrecht). Hilft beim Lesen der Richtungen und "
                            "macht das ausgedruckte Blatt zum "
                            "Weiterzeichnen brauchbar.")
    fig = Visualizer.plot_spool(
        sp,
        # Komma wie an der Masslinie und in der Stueckliste
        ("DN %d - Rohr %s - %d Naehte - %d Flanschverbindungen"
         % (dn_start, zahl(sp["total_axis"] / 1000.0, 2, "m"), sp["naehte"],
            sp["flanschverbindungen"])),
        massstab=massstab, naht_nr=True, ballons=True, modus=modus,
        masse=not ohne_masse, raster=raster)
    st.pyplot(fig, width="stretch")

    _route_knoepfe(edited, bedited)

    st.markdown("**Feldzettel A3** - Skizze, Listen, Legende und Titelblock auf "
                "einem Blatt zum Ausdrucken und Mitnehmen.")
    kopf = {"zeichnr": zeichnr, "leitung": leitung, "projekt": projekt,
            "dn": dn_start, "druck": druck, "temp": temp, "isol": isol,
            "ersteller": ersteller,
            "datum": datetime.now().strftime("%d.%m.%Y")}
    blatt = Visualizer.plot_iso_blatt(sp, kopf=kopf, massstab=massstab,
                                      modus=modus, masse=not ohne_masse,
                                      raster=raster)
    a1, a2 = st.columns(2)
    for col, fmt, mime, lbl in ((a1, "pdf", "application/pdf", "PDF"),
                                (a2, "png", "image/png", "PNG")):
        buf = BytesIO()
        blatt.savefig(buf, format=fmt, dpi=200, facecolor="white")
        col.download_button(f"📄 Feldzettel A3 als {lbl}", buf.getvalue(),
                            f"Rohrfolge_A3_DN{dn_start}.{fmt}", mime=mime,
                            key=f"sp_a3_{fmt}", width="stretch")
    with st.expander("👁️ Feldzettel ansehen", expanded=False):
        st.pyplot(blatt, width="stretch")
        st.caption("Passt eine Liste nicht komplett aufs Blatt, steht das rot "
                   "darunter - vollstaendig sind die Listen im Excel-Export.")

    d1, d2 = st.columns(2)
    for col, fmt, mime, lbl in ((d1, "png", "image/png", "PNG"),
                                (d2, "pdf", "application/pdf", "PDF")):
        buf = BytesIO()
        fig.savefig(buf, format=fmt, dpi=200, bbox_inches="tight", facecolor="white")
        col.download_button(f"\U0001f4e5 Skizze als {lbl}", buf.getvalue(),
                            f"Rohrfolge_DN{dn_start}.{fmt}", mime=mime,
                            key=f"sp_dl_{fmt}", width="stretch")


    st.caption(
        "**Symbole:** roter Querstrich = Vorschweissflansch (1 Strich = 1 Flansch) - "
        "Fliege mit Spindel = Armatur - offener Kreis = Montagestoss - "
        "grauer Doppelstrich = Reduzierung - rotes Quadrat = Fertig-T - "
        "rote Raute = Anschweissstutzen - Knick = Bogen - "
        "**grau gestrichelter Stummel mit ?** = T-Stueck ohne Abzweig-Zeile: "
        "Richtung und Laenge des Abgangs fehlen noch. "
        "**Nahtzeichen:** schwarzer Punkt = Werkstattnaht - roter Kreis mit "
        "Kreuz = Baustellennaht. "
        "**Bemassung:** auf der Zeichnung steht nur je ein **Gesamtmass "
        "pro geradem Lauf** (Eckpunkt zu Eckpunkt), in Bahnen ausserhalb der "
        "Leitung. Die Bauteile tragen nur ihre **Nummer** - die Einzellaengen "
        "und Abzuege stehen in der Saegeliste. Der **Abzweig** bekommt ein "
        "Mass direkt neben sich: von der Rohrachse bis zu seinem Ende. "
        "Beim **Versprung** spannt die schraffierte Flaeche den Versatz auf; "
        "die drei Werte stehen als Block daneben: **H** = Hoehe, **S** = Seite, "
        "**L** = Länge. Beschriftungen weichen einander aus - es ueberschneidet "
        "sich nichts. "
        "Die Kompassrose zeigt, wo N/O/S/W liegen."
    )

    st.markdown("**Stueckliste (Richtwert)**")
    mto_df = pd.DataFrame(sp["pos_rows"])
    st.dataframe(mto_df, hide_index=True, width="stretch")
    st.caption("Die **Pos**-Nummer ist die Nummer im Ballon in der Skizze. "
               "Wanddicke nach %s - nur bei Rohr, Schweissformteilen und "
               "Vorschweissflansch, die anderen haben keine." % sp["schedule"])
    st.download_button("📥 Stueckliste (Excel)", Exporter.to_excel(mto_df),
                       f"Rohrfolge_MTO_DN{dn_start}.xlsx", key="sp_mto_xls")

    st.markdown("**Saegeliste** (nur die Rohrstuecke)")
    cut_df = pd.DataFrame(sp["cut_rows"])
    if not cut_df.empty:
        st.dataframe(cut_df, hide_index=True, width="stretch")
        st.download_button("📥 Saegeliste (Excel)", Exporter.to_excel(cut_df),
                           f"Rohrfolge_Schnitte_DN{dn_start}.xlsx", key="sp_cut_xls")
    else:
        st.caption("Noch kein Rohrstueck in der Kette.")

    st.markdown("**Nahtliste** (Richtwert)")
    naht_df = pd.DataFrame(sp["naht_rows"])
    if not naht_df.empty:
        n_feld = int((naht_df["Werkstatt/Feld"] == "Baustelle").sum())
        st.caption("%d Naehte gesamt - davon %d auf der Baustelle. "
                   "X/Y/Z sind die Koordinaten der Nahtmitte."
                   % (len(naht_df), n_feld))
        st.dataframe(naht_df, hide_index=True, width="stretch")
        st.download_button("📥 Nahtliste (Excel)", Exporter.to_excel(naht_df),
                           f"Rohrfolge_Naehte_DN{dn_start}.xlsx", key="sp_wf_xls")
    else:
        st.caption("Noch keine Naht in der Kette.")

    with st.expander("\U0001f4cb Bauteilliste (aufgeloest)", expanded=False):
        rows = [{"Nr": it["row"], "Bauteil": it["part"], "DN": it["dn"],
                 "Baulaenge (mm)": round(it["len"] * (2 if it["turn"] else 1)),
                 "Enden": "%s - %s" % it["ends"]} for it in sp["items"]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        if sp["offene_enden"]:
            st.caption("Freie Enden: " + " - ".join(f"{w} = {a}" for w, a in sp["offene_enden"]))
        st.caption("Bogen: Baulaenge = beide Schenkel ab Eckpunkt. "
                   "Enden: S = Schweissende, F = Flanschende, X = geschlossen.")

    st.caption(
        "**Naeherung fuer Aufmass und Bestellung - keine Fertigungsisometrie.** "
        "Naehte und Flanschverbindungen kommen aus den Stoessen zwischen "
        "benachbarten Bauteilen; trifft ein Schweissende auf ein Flanschende, "
        "wird das als Fehler gemeldet. Baulaengen von Boegen, Flanschen, "
        "T-Stuecken und Reduzierungen sind Richtwerte nach EN 10253 / EN 1092-1 - "
        "Herstellerkatalog hat Vorrang. Reduzierte T-Stuecke werden mit dem Mass "
        "des Hauptrohrs gerechnet."
    )


def render_tab_handbook(calc: PipeCalculator, dn: int, pn: str):
    st.markdown('<div class="machine-header-doc">📚 SMART DATA</div>', unsafe_allow_html=True)
    render_tool_help("smartdata")
    row = calc.get_row(dn)
    suffix = "_16" if pn == "PN 16" else "_10"
    st.markdown(f"**DN {dn} / {pn}**")

    od = float(row['D_Aussen'])
    flange_b = float(row[f'Flansch_b{suffix}'])          # Typ-11-Baulänge (Weld-Neck)
    flange_c = HandbookCalculator.flange_thickness_c(dn)  # Blattdicke C (Bolzen-Klemmlänge)
    lk = float(row[f'LK_k{suffix}'])
    bolt = row[f'Schraube_M{suffix}']
    n_holes = int(row[f'Lochzahl{suffix}'])
    

    sd_tabs = st.tabs([
        "🏗️ Flansch & Schrauben", "📏 Rohrmaße / Schedule",
        "📋 Fitting-Einbaumaße",
    ])

    with sd_tabs[0]:
        wt_input = st.number_input("Wandstärke (mm) – für die Dichtungs-/Bolzenrechnung",
                                   value=6.3, min_value=1.0, step=0.1, key="sd_wt")

        c_geo1, c_geo2 = st.columns(2)
        with c_geo1:
            with st.container(border=True):
                st.markdown("##### 📐 Flansch")
                st.write(f"**Baulänge (Typ 11):** {zahl(flange_b, 0)} mm | "
                         f"**Blattdicke C:** {zahl(flange_c, 0)} mm")
                st.write(f"**Lochkreis:** {zahl(lk, 0)} mm | **Bohrung:** {n_holes} x {bolt}")
                progress_val = min(lk / (od + 100), 1.0)
                st.progress(progress_val, text="Lochkreis Verhältnis")

        with c_geo2:
            with st.container(border=True):
                st.markdown("##### 🔘 Dichtung (Check)")
                d_innen = od - (2*wt_input) 
                d_aussen = lk - (int(bolt.replace("M","")) * 1.5)
                st.info(f"ID: ~{zahl(d_innen, 0)} mm | AD: ~{zahl(d_aussen, 0)} mm | 2.0mm")

        st.divider()
    
        with st.container(border=True):
            st.markdown("#### 🔧 Montage & Drehmomente (8.8)")
        
            cb_col1, cb_col2 = st.columns([1, 2.5])
        
            with cb_col1:
                st.caption("Konfiguration")
                conn_type = st.radio("Typ", ["Fest-Fest", "Fest-Los", "Fest-Blind"], index=0, label_visibility="collapsed")
                is_stud = st.toggle("Stiftschraube (2 Muttern)", value=False,
                                    help="Aus = Sechskantschraube + 1 Mutter (EN-Feldpraxis). "
                                         "An = Stiftschraube/Stud mit 2 Muttern (Prozess/ASME).")
                use_washers = st.checkbox("2x U-Scheibe", value=False)
                is_lubed = st.toggle("Geschmiert (MoS2)", value=True)
                gasket_thk = st.number_input("Dichtung", value=2.0, step=0.5)

            with cb_col2:
                bolt_info = HandbookCalculator.BOLT_DATA.get(bolt, [0, 0, 0])
                sw, nm_dry, nm_lube = bolt_info

                # Klemmlänge über die Flansch-Blattdicke C (nicht die Typ-11-Baulänge!)
                # Los-/Blindflansch sind Plattenflansche und deutlich dicker als
                # der Vorschweißflansch (EN 1092-1 Typ 02 / Typ 05 ≈ 1,25–1,35·C).
                t1 = flange_c
                t2 = flange_c
                if "Los" in conn_type:
                    t2 = round(1.25 * flange_c)           # Losflansch (Typ 02) auf Bund
                elif "Blind" in conn_type:
                    t2 = round(1.35 * flange_c)           # Blindflansch (Typ 05)

                n_washers = 2 if use_washers else 0
                calc_len = HandbookCalculator.get_bolt_length(
                    t1, t2, bolt, n_washers, gasket_thk, stud=is_stud)
                torque = nm_lube if is_lubed else nm_dry
                bez = "Stiftschraube" if is_stud else "Sechskantschraube"

                m1, m2, m3 = st.columns(3)
                m1.metric(bez, f"{bolt} x {calc_len}", f"{n_holes} Stk.")
                m2.metric("Schlüsselweite", f"SW {sw} mm", "Nuss/Ring")
                m3.metric("Drehmoment", f"{torque} Nm", "Geschmiert" if is_lubed else "Trocken")
                st.caption(
                    f"Länge = C + C + 2·Dichtleiste(2 mm) + Dichtung + "
                    f"{'2·' if is_stud else ''}(Mutter ≈ 0,85·d + 2 Gewindegänge), "
                    f"aufgerundet auf 5 mm (hier C = {zahl(flange_c, 0)} mm, EN 1092-1 Typ 11). "
                    "So stehen real ~2–3½ Gänge über die Mutter. "
                    "Richtwert; Blind-/Losflansch und RTJ weichen ab."
                )

    # ---------------------------------------------- Rohrmaße / Schedule -----
    with sd_tabs[1]:
        render_tool_help("sd_schedule")
        by = st.radio("Auswahl über", ["NPS (Zoll)", "DN (aus App-Tabelle)"], horizontal=True, key="sd_by")
        if by.startswith("DN"):
            dn_sel = st.selectbox("DN", calc.df['DN'], index=8, key="sd_dn")
            nps = PipeRef.nps_for_dn(int(dn_sel)) or '12"'
            if PipeRef.nps_for_dn(int(dn_sel)) is None:
                st.info(f"Für DN {dn_sel} liegt keine ASME-Schedule-Zeile vor – zeige DN 300.")
        else:
            nps = st.selectbox("Nennweite (NPS)", list(PipeRef.SCHEDULE.keys()), index=11, key="sd_nps")
        sc = PipeRef.schedule_rows(nps)
        m1, m2 = st.columns(2)
        m1.metric("DN", f"DN {sc['dn']}")
        m2.metric("Außendurchmesser", _fmt_len(sc['od']),
                  f'{zahl(sc["od"]/25.4, 3)}"' if st.session_state.get("global_unit") != "Zoll" else f"{zahl(sc['od'], 1)} mm")
        _df_sched = pd.DataFrame(sc["rows"])
        if st.session_state.get("global_unit") == "Zoll":
            for col in ("Wand (mm)", "Innen-Ø (mm)"):
                _df_sched[col] = _df_sched[col].map(
                    lambda v: round(v / 25.4, 3) if isinstance(v, (int, float)) else v)
            _df_sched = _df_sched.rename(columns={"Wand (mm)": 'Wand (")', "Innen-Ø (mm)": 'Innen-Ø (")'})
        st.dataframe(_df_sched, hide_index=True, width="stretch")
        st.caption("ASME B36.10M · \"STD\" = Sch 40 bis NPS 12, darüber fest 9,53 mm · "
                   "\"XS\" = Sch 80 bis NPS 8, darüber fest 12,7 mm · XXS für NPS ≥ 14 nicht definiert. "
                   "Innen-Ø = OD − 2·Wand. Im Zweifel Norm / Werksbescheinigung.")

    # ---------------------------------------------- Fitting-Einbaumaße ------
    with sd_tabs[2]:
        render_tool_help("sd_fittings")
        st.markdown(f"**Einbau-/Abzugsmaße je DN – {pn}** (mm)")
        bend_ang = st.number_input("Bogenwinkel für die Vorbau-Spalte (°)",
                                   min_value=1.0, max_value=90.0, value=90.0, step=0.5,
                                   format="%.1f", key="sd_fit_ang",
                                   help="Vorbau = R·tan(Winkel/2). 90° → Vorbau = Bogenradius. "
                                        "Übliche Bögen: 90 · 45 · 30 · 22,5 · 11,25°.")
        tan_half = math.tan(math.radians(bend_ang / 2.0))
        rows_fit = []
        for _, r in calc.df.iterrows():
            R = float(r['Radius_BA3'])
            rows_fit.append({
                "DN": int(r['DN']),
                "Ø außen": round(float(r['D_Aussen']), 1),
                "Bogen R": round(R, 0),
                f"Vorbau {bend_ang:g}°": round(R * tan_half, 0),
                "Flansch Baul.": round(float(r[f'Flansch_b{suffix}']), 0),
                "T-Stück H": round(float(r['T_Stueck_H']), 0),
                "Reduz. L": round(float(r['Red_Laenge_L']), 0),
            })
        st.dataframe(pd.DataFrame(rows_fit), hide_index=True, width="stretch", height=460)
        st.caption(
            "**Vorbau** (= Z-Maß) = Abzug pro Bogenseite bei der Sägelänge: R·tan(Winkel/2) "
            "– Winkel oben einstellbar, bei 90° = Bogenradius R. "
            "**Flansch Baul.** = Baulänge Vorschweißflansch Typ 11 (Weld-Neck), "
            "Abzug pro Flansch. **T-Stück H** = Mitte Hauptrohr → Stutzen-Ende. "
            "**Reduz. L** = Baulänge konzentrische Reduzierung (ein Sprung). "
            "Werte sind Richtwerte nach EN 10253 / EN 1092-1 – Herstellerkatalog hat Vorrang."
        )


def _fmt_len(mm, digits=2):
    """Längenwert je nach globaler Anzeige-Einheit (mm oder Zoll) formatieren."""
    if not isinstance(mm, (int, float)):
        return mm
    if st.session_state.get("global_unit") == "Zoll":
        return f'{mm / 25.4:.{max(digits, 3)}f}"'
    return f"{mm:.{digits}f} mm"


def _anreiss_tabelle(daten, key, hoehe=260):
    """Anreisstabelle zeigen - im Scroll-Fenster oder ganz zum Ausdrucken.

    st.dataframe baut nur die Zeilen auf, die gerade sichtbar sind. Was man
    wegscrollt, steht gar nicht auf der Seite - der Browser kann es beim
    Drucken also nicht mitnehmen. Bei 36 Stationen fehlt dann der groesste
    Teil, ohne dass es auffaellt. st.table schreibt alle Zeilen fest ins
    Blatt, dafuer wird es auf dem Handy lang. Darum der Haken statt einer
    festen Entscheidung.
    """
    ganz = st.checkbox(
        "🖨️ Zum Ausdrucken (ganze Tabelle)", key=key,
        help="Zeigt alle Stationen untereinander statt im Scroll-Fenster. "
             "Nur so kommt die vollstaendige Tabelle mit, wenn du die Seite "
             "ueber den Browser druckst oder als PDF sicherst.")
    if not ganz:
        st.dataframe(daten, hide_index=True, width="stretch", height=hoehe)
        return
    d = daten.copy()
    for sp in d.columns:
        # Als Text, nicht gerundet: st.table zeigt Kommazahlen sonst mit vier
        # Stellen an - "267.7000 mm" liest am Massband niemand ab. Ganze
        # Zahlen (Stationsnummer) bleiben, wie sie sind.
        if pd.api.types.is_float_dtype(d[sp]):
            d[sp] = d[sp].map(lambda v: "" if pd.isna(v) else zahl(v, 1))
    d.index = [""] * len(d)          # st.table kennt kein hide_index
    st.table(d)
    st.caption("Alle %d Stationen stehen auf dem Blatt. Drucken: Teilen "
               "→ Drucken bzw. „Als PDF sichern“." % len(d))


def _pdf_button(title, inputs, results, note="", key=None):
    """Einheitlicher 'als PDF'-Download für einen Rechner."""
    try:
        data = Exporter.to_pdf_report(title, inputs, results, note)
    except Exception:
        data = b""
    if not data:
        return
    fname = f"{title.replace(' ', '_').replace('/', '-')}_{datetime.now():%Y%m%d}.pdf"
    st.download_button("📄 als PDF", data, fname, mime="application/pdf",
                       key=key or f"pdf_{title}")


def render_field_calc(calc: PipeCalculator, df: pd.DataFrame):
    st.markdown('<div class="machine-header-geo">🧮 FELD-RECHNER</div>', unsafe_allow_html=True)
    t_tri, t_circ = st.tabs(["📐 Trigonometrie", "⭕ Kreisteiler"])

    # ---------------------------------------------------------------- Trig ---
    with t_tri:
        render_tool_help("fc_tri")
        mode = st.radio("Dreieckstyp", ["Rechtwinklig", "Schräg (Kosinussatz)"],
                        horizontal=True, key="tri_mode")
        c_in, c_out = st.columns([1, 1.4])

        if mode == "Rechtwinklig":
            with c_in:
                with st.container(border=True):
                    st.markdown("**Zwei Werte eingeben, Rest wird berechnet**")
                    st.caption("a = Ankathete zu α · b = Gegenkathete zu α · c = Hypotenuse")
                    use_a = st.checkbox("a (mm)", value=True, key="rt_ua")
                    a = st.number_input("a", value=300.0, step=1.0, key="rt_a", disabled=not use_a, label_visibility="collapsed")
                    use_b = st.checkbox("b (mm)", value=True, key="rt_ub")
                    b = st.number_input("b", value=400.0, step=1.0, key="rt_b", disabled=not use_b, label_visibility="collapsed")
                    use_c = st.checkbox("c (mm)", value=False, key="rt_uc")
                    c = st.number_input("c", value=500.0, step=1.0, key="rt_c", disabled=not use_c, label_visibility="collapsed")
                    use_al = st.checkbox("α (Grad)", value=False, key="rt_ual")
                    al = st.number_input("α", value=45.0, step=0.5, key="rt_al", disabled=not use_al, label_visibility="collapsed")
            res = FieldCalc.right_triangle(
                a=a if use_a else None, b=b if use_b else None,
                c=c if use_c else None, alpha=al if use_al else None,
            )
            with c_out:
                if "error" in res:
                    st.warning(res["error"])
                else:
                    with st.container(border=True):
                        st.markdown("**Ergebnis**")
                        m1, m2, m3 = st.columns(3)
                        m1.metric("a", f"{zahl(res['a'], 1)} mm")
                        m2.metric("b", f"{zahl(res['b'], 1)} mm")
                        m3.metric("c", f"{zahl(res['c'], 1)} mm")
                        m4, m5, m6 = st.columns(3)
                        m4.metric("α", f"{zahl(res['alpha'], 2)}°")
                        m5.metric("β", f"{zahl(res['beta'], 2)}°")
                        m6.metric("Fläche", f"{zahl(res['area']/100, 1)} cm²")
        else:
            with c_in:
                with st.container(border=True):
                    st.markdown("**Kosinussatz**")
                    sub = st.radio("Bekannt", ["a, b, γ (eingeschl. Winkel)", "a, b, c (3 Seiten)"],
                                   key="ot_sub")
                    a = st.number_input("a (mm)", value=500.0, step=1.0, key="ot_a")
                    b = st.number_input("b (mm)", value=400.0, step=1.0, key="ot_b")
                    if sub.startswith("a, b, γ"):
                        g = st.number_input("γ (Grad)", value=60.0, min_value=0.1, max_value=179.9, step=0.5, key="ot_g")
                        res = FieldCalc.oblique_triangle(a=a, b=b, gamma=g)
                    else:
                        cc = st.number_input("c (mm)", value=600.0, step=1.0, key="ot_c")
                        res = FieldCalc.oblique_triangle(a=a, b=b, c=cc)
            with c_out:
                if "error" in res:
                    st.warning(res["error"])
                else:
                    with st.container(border=True):
                        st.markdown("**Ergebnis**")
                        m1, m2, m3 = st.columns(3)
                        m1.metric("a", f"{zahl(res['a'], 1)} mm")
                        m2.metric("b", f"{zahl(res['b'], 1)} mm")
                        m3.metric("c", f"{zahl(res['c'], 1)} mm")
                        m4, m5, m6 = st.columns(3)
                        m4.metric("α", f"{zahl(res['alpha'], 2)}°")
                        m5.metric("β", f"{zahl(res['beta'], 2)}°")
                        m6.metric("γ", f"{zahl(res['gamma'], 2)}°")
                        st.caption(f"Umfang {zahl(res['umfang'], 1)} mm · Fläche {zahl(res['area']/100, 1)} cm²")

    # ---------------------------------------------------------------- Circle -
    with t_circ:
        render_tool_help("fc_circle")
        c_in, c_out = st.columns([1, 1.4])
        with c_in:
            with st.container(border=True):
                by = st.radio("Vorgabe", ["Durchmesser", "Umfang"], horizontal=True, key="cd_by")
                d_in = st.number_input(f"{'Teil-/Lochkreis-Ø' if by=='Durchmesser' else 'Gemessener Umfang'} (mm)",
                                       value=200.0, min_value=1.0, step=1.0, key="cd_d")
                n = st.number_input("Anzahl Teile / Löcher", value=6, min_value=2, step=1, key="cd_n")
        res = FieldCalc.divide_circle(d_in, int(n), by)
        with c_out:
            if "error" in res:
                st.warning(res["error"])
            else:
                with st.container(border=True):
                    st.markdown("**Anreißmaße**")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Winkelschritt", f"{zahl(res['step_deg'], 2)}°")
                    m2.metric("Bogenmaß / Teil", f"{zahl(res['arc'], 2)} mm")
                    m3.metric("Sehne (Teilung)", f"{zahl(res['chord'], 2)} mm")
                    st.caption(f"Ø {zahl(res['D'], 1)} mm · Umfang {zahl(res['circ'], 1)} mm · "
                               f"Maß über Eck/gegenüber {zahl(res['across'], 1)} mm")
        if "error" not in res:
            cga, cgb = st.columns([1, 1])
            with cga:
                st.pyplot(Visualizer.plot_bolt_circle(res['points'], res['D']), width="stretch")
            with cgb:
                st.markdown("**Koordinaten (Nullpunkt unten links)**")
                st.dataframe(pd.DataFrame(res['points']), hide_index=True, width="stretch", height=260)


# Die Geometrie-Seite als Bildergitter statt als Reiterleiste.
#
# Warum: neun Reiter sind auf dem Handy breiter als der Bildschirm - man
# muss sie seitlich wegschieben und sieht nie alle auf einmal. Mit
# Handschuhen und Sonne auf dem Display sucht man dann laenger nach dem
# Fall, als die Rechnung dauert. Ein Bild erkennt das Auge sofort.
#
# Aufbau je Eintrag: (Schluessel, Bildname, Beschriftung, Untertitel).
# Der Schluessel steht auch in der Adresse - kommst du auf die App
# zurueck, landest du wieder in deinem Fall und nicht in der Uebersicht.
GEO_FAELLE = [
    ("Etage – Versatz überbrücken", [
        ("etage_2bogen", "etage_2bogen", "Etage aus zwei Bögen",
         "Winkel gibst du vor"),
        ("etage_festmass", "etage_festmass", "Etage, festes Maß",
         "Länge steht fest, Winkel gesucht"),
        ("etage_90", "etage_90", "Vollversatz 90°",
         "zwei 90er, keine Länge"),
        ("etage_rolling", "etage_rolling", "Verdrehte Etage",
         "Höhe und Seite zugleich"),
        ("etage_rolling_fest", "etage_rolling_fest",
         "Verdreht, festes Maß", "Höhe, Seite und Länge stehen fest"),
        ("passstueck", "passstueck", "Passstück 3D",
         "zwei Punkte im Raum"),
    ]),
    ("Bogen", [
        ("bogen", "bogen", "Bogen (Standard)", "Vorbau und Abwicklung"),
        ("bogen_schneiden", "bogen_schneiden", "Bogen schneiden",
         "90° auf X° kürzen"),
        ("segment", "segment", "Segment-Bogen", "Lobster Back"),
        ("knickstoss", "knickstoss", "Knickstoß", "zwei Rohre gegehrt"),
    ]),
    ("Stutzen & Verschneidung", [
        ("stutzen", "stutzen", "Stutzen", "Abwicklung senkrecht"),
        ("stutzen_schraeg", "stutzen_schraeg", "Stutzen schräg/versetzt",
         "Hillside und schräg"),
        ("verschneidung", "verschneidung", "Rohr-Verschneidung",
         "Abzweig und Y"),
    ]),
    ("Sonstiges", [
        ("spalt", "spalt", "Spalt-Ausgleich", "Keilspalt am Stoß"),
        ("gewicht", "gewicht", "Gewicht & Inhalt", "Kran und Druckprobe"),
    ]),
]

_GEO_NAMEN = {k: (name, unter)
              for _, kacheln in GEO_FAELLE for k, _b, name, unter in kacheln}


@st.cache_data(show_spinner=False)
def _kachelbild(art: str) -> bytes:
    """Strichbild einer Kachel. Wird je Sitzung nur einmal gemalt."""
    return kachel_png(art)


def _geo_fall_setzen(key):
    """Fall merken - im Zustand und in der Adresse."""
    st.session_state.geo_fall = key
    if key:
        st.query_params["g"] = key
    else:
        try:
            del st.query_params["g"]
        except KeyError:
            pass


def _versprung_ansicht(key, seite, hoehe, lauf, rohrweg=None, winkel=None):
    """Unter dem Ergebnis: derselbe Versprung flach **oder** im Raum.

    Flach ist die Vorgabe - das ist die Skizze, die man aufs Blatt
    macht und am Rohr nachmisst. Im Raum sieht man, wohin es zusaetzlich
    seitlich geht; das ist zum Begreifen gut, zum Abmessen nicht.

    Vorher hatte jedes Werkzeug nur eine der beiden Ansichten, und
    welche, war Zufall: das Passstueck nur flach, die verdrehte Etage
    nur im Raum.
    """
    wahl = st.radio("Ansicht", ["\U0001F4D0 2D-Skizze", "\U0001F9CA 3D im Raum"],
                    horizontal=True, key=key, label_visibility="collapsed")
    if wahl.endswith("3D im Raum"):
        fig = (Visualizer.plot_rolling_offset_interactive(seite, hoehe, lauf)
               if PLOTLY_AVAILABLE else None)
        if fig is not None:
            st.plotly_chart(fig, width="stretch")
            st.caption("Mit dem Finger drehen. Massstabstreu \u2013 was l\u00e4nger "
                       "ist, ist auch l\u00e4nger gezeichnet.")
            return
        st.caption("3D ist hier nicht verf\u00fcgbar \u2013 daf\u00fcr die flache Skizze.")
    st.pyplot(Visualizer.plot_2d_offset(
        lauf, math.hypot(float(seite), float(hoehe)),
        rohrweg=rohrweg, winkel=winkel), width="stretch")


def _geo_kachelgitter():
    """Uebersicht zeigen - oder den gewaehlten Fall zurueckgeben.

    Gibt None zurueck, solange das Gitter dran ist. `render_geometry_tools`
    steigt dann aus, und keiner der Rechner laeuft ueberhaupt los.
    """
    # Beim ersten Aufruf nachsehen, ob in der Adresse schon ein Fall steht.
    if "geo_aus_adresse" not in st.session_state:
        st.session_state.geo_aus_adresse = True
        aus_adresse = st.query_params.get("g")
        if aus_adresse in _GEO_NAMEN:
            st.session_state.geo_fall = aus_adresse

    fall = st.session_state.get("geo_fall")
    if fall in _GEO_NAMEN:
        name, unter = _GEO_NAMEN[fall]
        k1, k2 = st.columns([1, 2])
        with k1:
            if st.button("‹ Übersicht", key="geo_zurueck", width="stretch"):
                _geo_fall_setzen(None)
                st.rerun()
        with k2:
            st.markdown("#### %s" % name)
            st.caption(unter)
        st.divider()
        return fall

    st.caption("Welchen Fall rechnest du? Tipp aufs Bild.")
    # Benannter Container: nur hier drin duerfen die Spalten auf dem Handy
    # **nebeneinander** bleiben. Ueberall sonst stapelt die App sie
    # absichtlich - ein Gitter, das sich zu einer Liste aufzieht, ist aber
    # kein Gitter mehr, sondern 14 Kacheln Scrollweg.
    with st.container(key="geo_kacheln"):
        for gruppe, kacheln in GEO_FAELLE:
            st.markdown("**%s**" % gruppe)
            for reihe in range(0, len(kacheln), 3):
                spalten = st.columns(3)
                for sp, (key, bild, name, unter) in zip(
                        spalten, kacheln[reihe:reihe + 3]):
                    with sp:
                        with st.container(border=True):
                            st.image(_kachelbild(bild), width="stretch")
                            if st.button(name, key="geo_kachel_" + key,
                                         width="stretch"):
                                _geo_fall_setzen(key)
                                st.rerun()
                            st.caption(unter)
            st.write("")
    return None


def render_geometry_tools(calc: PipeCalculator, df: pd.DataFrame):
    st.markdown('<div class="machine-header-geo">📐 GEOMETRIE & BERECHNUNG</div>', unsafe_allow_html=True)
    fall = _geo_kachelgitter()
    if fall is None:
        return
    
    if fall == "etage_2bogen":
        render_tool_help("geo_2d")
        c1, c2 = st.columns([1, 2])
        with c1:
            with st.container(border=True):
                with st.form(key="geo_2d_form"):
                    dn = st.selectbox("Nennweite", df['DN'], index=5, key="2d_dn")
                    offset = st.number_input("Versprung (H) [mm]", value=500.0, step=10.0, key="2d_off")
                    angle = st.number_input("Fittings (°)", value=45.0, min_value=0.1, max_value=90.0, step=0.5, key="2d_ang")
                    submit_2d = st.form_submit_button("Berechnen 🚀", type="primary", width="stretch")
                
                if submit_2d:
                    res = calc.calculate_2d_offset(dn, offset, angle)
                    st.session_state.calc_res_2d = res 
        
        with c2:
            if 'calc_res_2d' in st.session_state:
                res = st.session_state.calc_res_2d
                if "error" in res: st.error(res["error"])
                else:
                    st.markdown("**Ergebnis**")
                    m1, m2 = st.columns(2)
                    m1.metric("Sägelänge", f"{zahl(res['cut_length'], 1)} mm")
                    m2.metric("Etagenlänge", f"{zahl(res['hypotenuse'], 1)} mm")
                    st.info(f"Benötigter Platz (Länge): {zahl(res['run'], 1)} mm")
                    
                    if st.button("➡️ An Säge (2D)", key="btn_2d_saw"):
                        _an_saege(res['cut_length'])

    if fall == "etage_rolling":
        render_tool_help("geo_3d")
        c1, c2 = st.columns([1, 2])
        with c1:
            with st.container(border=True):
                with st.form(key="geo_3d_form"):
                    dn_roll = st.selectbox("Nennweite", df['DN'], index=5, key="3d_dn")
                    roll = st.number_input("Roll (Seite) [mm]", value=300.0, step=10.0)
                    set_val = st.number_input("Set (Höhe) [mm]", value=400.0, step=10.0)
                    fit_angle = st.number_input("Fitting Typ (°)", value=45.0, min_value=1.0,
                                                max_value=89.0, step=0.5, format="%.1f")
                    submit_3d = st.form_submit_button("Berechnen 🚀", type="primary", width="stretch")

                if submit_3d:
                    # reiner Rolling-Offset: ΔX = 0, der Versatz steckt in Roll (Y) + Set (Z)
                    sp = calc.calculate_spool_3d(0.0, roll, set_val, fit_angle)
                    if "error" in sp:
                        st.error(sp["error"])
                    else:
                        ded = calc.calculate_bend_details(dn_roll, fit_angle)["vorbau"]
                        st.session_state.calc_res_3d = {
                            "roll_val": roll, "set_val": set_val,
                            "travel_center": sp["travel"],
                            "run_length": sp["run"],
                            "cut_length": sp["travel"] - 2 * ded,
                            "deduction": ded,
                            "angle": fit_angle,
                            "roll_angle": sp["roll_angle"],
                        }

        with c2:
            if 'calc_res_3d' in st.session_state:
                res = st.session_state.calc_res_3d

                col_res1, col_res2 = st.columns(2)
                col_res1.metric("Sägelänge", f"{zahl(res['cut_length'], 1)} mm")
                col_res1.caption(f"Abzug 2x {zahl(res['deduction'], 1)} mm")

                col_res2.metric("Rohrweg (Mitte)", f"{zahl(res['travel_center'], 1)} mm")
                col_res2.caption(f"Hypotenuse bei {zahl(res['angle'], 1)}°")

                st.info(f"Benötigte Baulänge (Run): {zahl(res['run_length'], 1)} mm · "
                        f"Verdrehung (Roll) {zahl(res['roll_angle'], 1)}°")
                if res['cut_length'] < -MASS_TOLERANZ:
                    st.warning("⚠️ Negative Sägelänge – die zwei Bögen brauchen mehr "
                               "Weg, als der Versatz hergibt. Steileren Bogenwinkel wählen.")

                if st.button("➡️ An Säge (3D)", key="btn_3d_saw"):
                    _an_saege(res['cut_length'])

                _versprung_ansicht("roll_ansicht", res['roll_val'],
                                   res['set_val'], res['run_length'],
                                   rohrweg=res['travel_center'],
                                   winkel=res['angle'])


    if fall == "bogen":
        st.markdown("##### Standard Bogen-Rechner")
        render_tool_help("geo_bogen")
        c_in, c_out = st.columns([1, 1.6])

        with c_in:
            with st.container(border=True):
                st.markdown("**Eingabe**")
                dn_bend = st.selectbox("Nennweite", df['DN'], index=6, key="bend_dn")
                angle_bend = st.number_input("Winkel (°)", min_value=0.0, max_value=180.0,
                                             value=90.0, step=0.5, key="bend_angle")
                row_b = calc.get_row(dn_bend)
                st.caption(
                    f"Bogenradius (BA3): **{zahl(float(row_b['Radius_BA3']), 0)} mm**  ·  "
                    f"Ø außen: **{zahl(float(row_b['D_Aussen']), 1)} mm**"
                )

        bend_res = calc.calculate_bend_details(dn_bend, angle_bend)

        with c_out:
            with st.container(border=True):
                st.markdown(f"**Ergebnis — DN {dn_bend} / {zahl(angle_bend, 1)}°**")
                st.metric("Vorbau (Z-Maß)", f"{zahl(bend_res['vorbau'], 1)} mm",
                          help="Achsmaß Rohrende → Achsen-Schnittpunkt = Fitting-Abzug pro Seite.")
                st.divider()
                st.caption("Abwicklungslängen über den Bogen")
                m1, m2, m3 = st.columns(3)
                m1.metric("Rücken (außen)", f"{zahl(bend_res['bogen_aussen'], 1)} mm")
                m2.metric("Mitte (Achse)", f"{zahl(bend_res['bogen_mitte'], 1)} mm")
                m3.metric("Bauch (innen)", f"{zahl(bend_res['bogen_innen'], 1)} mm")

        st.caption(
            "ℹ️ **Vorbau** = Abzug pro Seite bei der Sägelängen-Berechnung.  "
            "**Rücken / Bauch** = Abwicklung außen bzw. innen — zum Anreißen von Falten- oder Segmentschnitten."
        )

    if fall == "segment":
        st.markdown("##### 🦞 Segment-Bogen (Lobster Back)")
        st.caption("Ein Bogen, aus geraden Rohrstücken mit Gehrungsschnitten zusammengeschweißt "
                   "— wenn kein fertiger Bogen da ist.")
        render_tool_help("geo_segment")
        c_in, c_out = st.columns([1, 1.6])

        with c_in:
            with st.container(border=True):
                st.markdown("**Eingabe**")
                dn_seg = st.selectbox("Nennweite", df['DN'], index=8, key="seg_dn")
                r_seg = st.number_input("Bogenradius R [mm] (Rohrmitte)", min_value=1.0, value=1000.0,
                                        step=10.0, key="seg_r")
                cs1, cs2 = st.columns(2)
                n_seg = cs1.number_input("Anzahl Segmente", min_value=2, value=4, step=1, key="seg_n",
                                         help="Gerade Rohrstücke im Bogen. Mehr Segmente = "
                                              "glatterer Bogen, aber mehr Nähte.")
                tot_ang = cs2.number_input("Gesamtwinkel (°)", min_value=1.0, max_value=180.0,
                                           value=90.0, step=5.0, key="seg_ang")

        res_seg = calc.calculate_segment_bend(dn_seg, r_seg, int(n_seg), tot_ang)

        with c_out:
            if "error" in res_seg:
                st.error(res_seg["error"])
            else:
                with st.container(border=True):
                    st.markdown(f"**DN {dn_seg} · {res_seg['num_segments']} Segmente "
                                f"({res_seg['num_segments'] - 2} ganze + 2 halbe) · "
                                f"{res_seg['num_welds']} Nähte**")
                    h1, h2, h3 = st.columns(3)
                    h1.metric("Sägeblatt-Neigung", f"{zahl(res_seg['miter_angle'], 1)}°",
                              help="So schräg stellst du das Sägeblatt für jede Schnittfläche.")
                    h2.metric("Knick je Naht", f"{zahl(res_seg['turn_per_weld'], 1)}°",
                              help="Um so viel ändert sich die Rohrachse an jeder Schweißnaht "
                                   "(= 2 × Sägeblatt-Neigung).")
                    h3.metric("Ø außen", f"{zahl(res_seg['od'], 1)} mm")

        if "error" not in res_seg:
            st.pyplot(Visualizer.plot_segment_bend(
                r_seg, res_seg['od'], res_seg['num_segments'], tot_ang), width="stretch")

            st.markdown("**Anreißmaße** (Abwicklung an der Rohr-Außenkontur, gemessen am fertigen Stück)")
            r1, r2 = st.columns(2)
            with r1:
                st.markdown("Ganzes Segment · *beide Enden geschnitten*")
                st.metric("Rücken (außen, lang)", f"{zahl(res_seg['mid_back'], 1)} mm")
                st.metric("Achse (Mitte)", f"{zahl(res_seg['mid_center'], 1)} mm")
                st.metric("Bauch (innen, kurz)", f"{zahl(res_seg['mid_belly'], 1)} mm")
            with r2:
                st.markdown("Endstück · *ein Ende geschnitten, ein Ende gerade*")
                st.metric("Rücken", f"{zahl(res_seg['end_back'], 1)} mm")
                st.metric("Achse", f"{zahl(res_seg['end_center'], 1)} mm")
                st.metric("Bauch", f"{zahl(res_seg['end_belly'], 1)} mm")
            with st.expander("📐 Ein Segment flach (Anreißhilfe)", expanded=False):
                st.pyplot(Visualizer.plot_segment_schematic(
                    res_seg['mid_back'], res_seg['mid_belly'], res_seg['od'], res_seg['miter_angle']),
                    width="stretch")
            st.caption(
                "**So geht's:** Rohr rundum in Rücken- und Bauchlinie teilen. Am Rücken (außen) den "
                "langen Wert abtragen, am Bauch (innen) den kurzen – Punkte mit einem Papierstreifen "
                "zur schrägen Schnittlinie verbinden, sägen, Segmente aneinanderlegen und heften. "
                "Die 2 Endstücke sind halbe Segmente, damit die Anschlüsse gerade sind."
            )

    if fall == "knickstoss":
        st.markdown("##### Knickstoß – zwei Rohre gegehrt")
        st.caption("Richtungswechsel ohne Formteil: beide Rohre bekommen dieselbe "
                   "Gehrung und werden stumpf zusammengeschweißt. Der Knick ist "
                   "die Summe aus beiden.")
        render_tool_help("geo_knickstoss")
        c_in, c_out = st.columns([1, 1.5])
        with c_in:
            with st.container(border=True):
                dn_k = st.selectbox("Nennweite (beide Rohre)", df['DN'],
                                    index=8, key="knick_dn")
                # Beides erlauben: an der Säge denkt man in der Gehrung, an
                # der Trasse im Knick. Umrechnen soll der Rechner, nicht der
                # Kopf - Faktor zwei ist genau die Stelle, an der man sich
                # vertut.
                art_k = st.radio("Was gibst du vor?",
                                 ["Gehrung je Rohr", "Knick gesamt"],
                                 horizontal=True, key="knick_art")
                if art_k.startswith("Gehrung"):
                    g_k = st.number_input("Gehrung je Rohr (°)", min_value=0.1,
                                          max_value=44.9, value=2.0, step=0.5,
                                          key="knick_g")
                else:
                    kn_k = st.number_input("Knick gesamt (°)", min_value=0.2,
                                           max_value=89.8, value=4.0, step=1.0,
                                           key="knick_k")
                    g_k = kn_k / 2.0
                st_k = st.number_input("Stangenlänge (mm)", min_value=100.0,
                                       value=12000.0, step=500.0, key="knick_st",
                                       help="Nur für den Versatz unten - wie weit "
                                            "ein Knick auf einer Stange trägt.")
        rk = calc.calculate_miter_joint(dn_k, g_k, st_k)
        with c_out:
            if "error" in rk:
                st.error(rk["error"])
            else:
                with st.container(border=True):
                    st.markdown(f"**Ergebnis — DN {rk['dn']}, Ø außen "
                                f"{zahl(rk['od'], 1)} mm**")
                    k1, k2, k3 = st.columns(3)
                    k1.metric("Sägeblatt-Neigung", f"{zahl(rk['gehrung'], 2)}°",
                              help="So schräg stellst du das Sägeblatt – an "
                                   "jedem der beiden Rohre gleich.")
                    k2.metric("Knick an der Naht", f"{zahl(rk['knick'], 2)}°",
                              help="Um so viel ändert die Rohrachse ihre "
                                   "Richtung (= 2 × Sägeblatt-Neigung).")
                    k3.metric("Abtrag", f"{zahl(rk['abtrag'], 1)} mm",
                              help="Von der Ferse (dort wird nichts "
                                   "weggenommen) bis zur Zunge – über den "
                                   "Durchmesser gemessen.")
                    st.caption(
                        f"Zum Anreißen ohne Schablone: ab dem Achsmaß am Rücken "
                        f"**{zahl(rk['halb'], 1)} mm länger**, am Bauch "
                        f"**{zahl(rk['halb'], 1)} mm kürzer**. Rücken ist die "
                        "Seite, zu der der Knick hin *aufmacht*.")
                with st.container(border=True):
                    st.markdown("**Was der Knick bringt**")
                    v1, v2 = st.columns(2)
                    v1.metric(f"Versatz auf {zahl(rk['stange'] / 1000.0, 1)} m",
                              f"{zahl(rk['versatz'], 0)} mm")
                    v2.metric("Stöße für 90°", "%d" % rk["stoesse_90"])
                    st.caption(
                        f"Das sind {zahl(rk['versatz_je_m'], 1)} mm je Meter. "
                        "Richtwert für die Trasse – gilt gemessen ab der Naht, "
                        "und nur solange die Rohre gerade bleiben.")
        if "error" not in rk:
            st.pyplot(Visualizer.plot_template_curve(
                rk['dev_s'], rk['dev_h'], rk['circ'],
                f"Schablone Knickstoß · Gehrung {zahl(rk['gehrung'], 2)}°"),
                width="stretch")
            _anreiss_tabelle(pd.DataFrame(rk['stations']), "druck_knickstoss", 260)
            st.caption(
                "**Mit Schablone:** Anreißlinie rundum anzeichnen, Station 0 "
                "an die Ferse (die Seite, zu der der Knick *zumacht*). Bei "
                "jedem `s`-Wert `h` von der Anreißlinie **Richtung Rohrende** "
                "abtragen, Punkte verbinden, sägen – unter der Linie bleibt "
                "das Rohr stehen. Dieselbe Zählweise wie beim Stutzen. Das "
                "zweite Rohr genauso; beide Schnitte sind gleich. Beim Heften "
                "die Rücken-Seiten gegeneinander legen, sonst knickt es in die "
                "falsche Richtung. "
                "**Richtwert – die Spaltvorgabe der WPS geht vor.**")

    if fall == "stutzen":
        st.markdown("##### Stutzen-Abwicklung (Sattelschnitt)")
        st.caption(
            "1:1-Schablone für einen **rechtwinklig und mittig** aufgesetzten Stutzen "
            "(Set-on). Alle Maße auf Basis der Rohr-Außendurchmesser."
        )
        render_tool_help("geo_stutzen")

        c_in, c_out = st.columns([1, 1.7])
        with c_in:
            with st.container(border=True):
                st.markdown("**Eingabe**")
                dnh = st.selectbox("Hauptrohr DN", df['DN'], index=8, key="st_dn1")
                dns = st.selectbox("Stutzen DN", df['DN'], index=5, key="st_dn2")
                n_st = st.select_slider(
                    "Stationen (Umfangsteilung)", options=[8, 12, 16, 24, 36, 48],
                    value=24, key="st_n"
                )

        res = calc.calculate_branch_development(dnh, dns, n_st)

        with c_out:
            if "error" in res:
                st.error(res["error"])
            else:
                with st.container(border=True):
                    st.markdown(f"**Ergebnis — Stutzen DN {dns} auf Hauptrohr DN {dnh}**")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Stutzen-Umfang", f"{zahl(res['branch_circ'], 1)} mm")
                    m2.metric("Größter Abtrag h", f"{zahl(res['h_max'], 1)} mm")
                    m3.metric("Ø-Verhältnis d/D", f"{zahl(res['r'] / res['R'], 2)}")
                    st.caption(
                        "**h** = Materialabtrag ab der Anreißlinie im tiefsten Punkt "
                        "(Kontakt am Hauptrohr-Scheitel). **s** = Maßband-Weg um den "
                        "Stutzen ab derselben Linie (Station 0 = Scheitelpunkt)."
                    )

        if "error" not in res:
            fig = Visualizer.plot_branch_development(
                res['dev_s'], res['dev_h'], res['branch_circ'],
                res['hole_u'], res['hole_a']
            )
            st.pyplot(fig, width="stretch")

            c_tab, c_howto = st.columns([1, 1])
            with c_tab:
                st.markdown("**Anreißtabelle Stutzen**")
                tbl = pd.DataFrame(res['stations'])
                _anreiss_tabelle(tbl, "druck_stutzen", 280)
                st.download_button(
                    "📥 Tabelle als Excel", Exporter.to_excel(tbl),
                    f"Stutzen_DN{dns}_auf_DN{dnh}.xlsx", key="st_xls"
                )
            with c_howto:
                st.markdown("**Schablone übertragen**")
                st.markdown(
                    "1. Am Stutzen eine **Anreißlinie** rundum anzeichnen "
                    "(Abstand vom Rohrende frei, aber ≥ größter Abtrag).\n"
                    "2. Maßband um den Stutzen legen, **Nullpunkt** = Punkt in Richtung "
                    "der Hauptrohrachse (Scheitelkontakt).\n"
                    "3. Bei jedem `s`-Wert einen Strich, dort `h` von der Anreißlinie "
                    "**Richtung Rohrende** abtragen.\n"
                    "4. Punkte zur Wellenlinie verbinden → Brennschnitt am Stutzen.\n"
                    "5. Ausschnitt im Hauptrohr nach der **rechten Kurve** anzeichnen "
                    "(Nullpunkt = Rohrscheitel)."
                )
            
    if fall == "spalt":
        st.markdown("##### 📐 Keilspalt-Rechner (Angular Misalignment)")
        st.caption("Berechnet den Korrekturschnitt für nicht planparallele Rohrenden.")
        render_tool_help("geo_spalt")

        c1, c2 = st.columns([1, 1.5])
        
        with c1:
            with st.container(border=True):
                dn_sel = st.selectbox("Nennweite", df['DN'], index=5, key="gap_dn_geo")
                st.markdown("**Spaltmaße (mm)**")
                cg1, cg2 = st.columns(2)
                g12 = cg1.number_input("12 Uhr (Oben)", 0.0, 100.0, 5.0, step=0.5, key="g12_geo")
                g6 = cg2.number_input("6 Uhr (Unten)", 0.0, 100.0, 0.0, step=0.5, key="g6_geo")
                
                cg3, cg4 = st.columns(2)
                g3 = cg3.number_input("3 Uhr (Rechts)", 0.0, 100.0, 2.0, step=0.5, key="g3_geo")
                g9 = cg4.number_input("9 Uhr (Links)", 0.0, 100.0, 2.0, step=0.5, key="g9_geo")
                
                if st.button("Berechnen 📐", type="primary", width="stretch", key="btn_calc_wedge"):
                    res = calc.calculate_wedge_gap(dn_sel, {'12': g12, '3': g3, '6': g6, '9': g9})
                    st.session_state.gap_res = res
        
        with c2:
            if 'gap_res' in st.session_state:
                res = st.session_state.gap_res
                
                if res['max_gap'] == 0:
                    st.success("✅ Rohrenden sind parallel!")
                else:
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Klaffen", f"{res['angle']}°")
                    m2.metric("Max. Spalt", f"{res['max_gap']} mm")
                    m3.metric("Ausrichtung", res['orientation'])
                    
                    st.info(f"Die Rohrenden klaffen am stärksten bei **{res['orientation']}**. Dort ist der Spalt {res['max_gap']} mm höher.")
                    
                    st.markdown("###### ✂️ Anreiß-Tabelle (Maßband & Abtrag)")
                    cut_df = pd.DataFrame(res['cut_data'])
                    
                    # Highlight Columns
                    st.dataframe(
                        cut_df, 
                        width="stretch",
                        column_config={
                            "Pos": st.column_config.TextColumn("Uhrzeit"),
                            "Maßband (mm)": st.column_config.NumberColumn("Maßband (Umfang)", format="%.0f mm"),
                            "Abtrag (mm)": st.column_config.NumberColumn("Abtrag (Schnitt)", format="%.1f mm"),
                        },
                        hide_index=True
                    )
                    
                    st.caption("ℹ️ 'Maßband' ist der Weg am Umfang ab 12 Uhr. 'Abtrag' ist das Maß, das weg muss.")

                    with st.expander("📝 Anleitung: So überträgst du das Maß", expanded=False):
                        st.markdown("""
                        1.  **Nullpunkt (12 Uhr):** Markiere "Oben" auf dem Rohr. Das ist 0 mm.
                        2.  **Umfang anzeichnen:** Lege das Maßband an. Mache bei jedem Wert aus der Spalte `Maßband (mm)` einen kleinen Strich.
                        3.  **Tiefe übertragen:** An jedem Strich misst du nun vom Rohrende nach hinten den Wert `Abtrag (mm)` und machst ein Kreuz.
                        4.  **Verbinden:** Verbinde die Kreuze zu einer Wellenlinie (z.B. mit einem Papierstreifen).
                        5.  **Schneiden:** Diese Linie ist dein Schnitt.
                        """)

    # ---------------------------------------------- Stutzen schräg/versetzt --
    if fall == "stutzen_schraeg":
        st.markdown("##### Stutzen-Abwicklung – schräg angestellt / außermittig")
        render_tool_help("geo_stutzen_schraeg")
        c_in, c_out = st.columns([1, 1.6])
        with c_in:
            with st.container(border=True):
                st.markdown("**Eingabe**")
                dnh = st.selectbox("Hauptrohr DN", df['DN'], index=8, key="ss_dn1")
                dns = st.selectbox("Stutzen DN", df['DN'], index=5, key="ss_dn2")
                beta = st.slider("Anstellwinkel β (° aus der Senkrechten)", 0, 70, 0, 1, key="ss_b")
                ecc = st.slider("Seitlicher Versatz e (mm)", 0.0, 100.0, 0.0, 1.0, key="ss_e")
                nst = st.select_slider("Stationen", options=[12, 16, 24, 36, 48], value=24, key="ss_n")
        res = calc.calculate_branch_development(dnh, dns, nst, beta_deg=beta, offset_e=ecc)
        with c_out:
            if "error" in res:
                st.error(res["error"])
            else:
                with st.container(border=True):
                    st.markdown(f"**Ergebnis — DN {dns} auf DN {dnh}, β = {zahl(res['beta_deg'], 0)}°, e = {zahl(res['offset_e'], 0)} mm**")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Stutzen-Umfang", f"{zahl(res['branch_circ'], 1)} mm")
                    m2.metric("Größter Abtrag h", f"{zahl(res['h_max'], 1)} mm")
                    m3.metric("Ø-Verhältnis d/D", f"{zahl(res['r']/res['R'], 2)}")
        if "error" not in res:
            st.pyplot(Visualizer.plot_branch_development(
                res['dev_s'], res['dev_h'], res['branch_circ'], res['hole_u'], res['hole_a']),
                width="stretch")
            _anreiss_tabelle(pd.DataFrame(res['stations']), "druck_stutzen_schraeg", 260)
            st.caption("β und e machen den Sattel unsymmetrisch – Nullpunkt der Schablone ist "
                       "weiterhin der Punkt in Richtung Hauptrohrachse. Bei β > 0 die Schablone "
                       "seitenrichtig auflegen (Markierung am Stutzen anbringen).")

    # ---------------------------------------------- Rohr-Verschneidung -------
    if fall == "verschneidung":
        st.markdown("##### Rohr-Verschneidung – gleicher Durchmesser")
        render_tool_help("geo_verschneidung")
        c_in, c_out = st.columns([1, 1.6])
        with c_in:
            with st.container(border=True):
                dn_v = st.selectbox("Nennweite (beide Rohre)", df['DN'], index=8, key="v_dn")
                mode_v = st.radio("Fall", ["Abzweig / Lateral", "Y symmetrisch"], key="v_mode")
                ang_v = st.slider("Winkel zwischen den Rohrachsen (°)", 2, 178, 90, 1,
                                  key="v_ang",
                                  help="90° = rechtwinkliger Abzweig. Werte nahe 180° "
                                       "sind der flache Knick - dafür gibt es die "
                                       "Kachel „Knickstoß“ mit der Eingabe, die man "
                                       "an der Säge im Kopf hat.")
                nst_v = st.select_slider("Stationen", options=[12, 16, 24, 36], value=24, key="v_n")
        rv = calc.calculate_equal_pipe_miter(dn_v, ang_v, nst_v, mode_v)
        with c_out:
            if "error" in rv:
                st.error(rv["error"])
            else:
                with st.container(border=True):
                    st.markdown(f"**Ergebnis — DN {dn_v}, Achswinkel {ang_v}°**")
                    m1, m2, m3 = st.columns(3)
                    if rv["eben"]:
                        m1.metric("Sägeblatt-Neigung", f"{zahl(rv['miter_angle'], 1)}°",
                                  help="Je Rohr, gemessen zur Querschnittsebene.")
                    else:
                        m1.metric("Schnittform", "Sattel",
                                  help="Zwei Ebenenstücke mit Knick bei 90° Umfang – "
                                       "keine einzelne Gehrung, also auch kein "
                                       "Sägeblattwinkel.")
                    m2.metric("Rohr-Umfang", f"{zahl(rv['circ'], 1)} mm")
                    m3.metric("Abtrag Ferse→Zunge", f"{zahl(rv['h_peak'], 1)} mm")
                    if rv["eben"]:
                        st.caption("Zwei Rohre stumpf gegeneinander: der Schnitt liegt in "
                                   "der Winkelhalbierenden und ist **eben** – eine "
                                   "Gehrung. Beide Rohre werden identisch geschnitten.")
                    else:
                        st.caption("Aufgesetztes Rohr gleichen Durchmessers: der Schnitt "
                                   "ist **kein** ebener Gehrungsschnitt, sondern ein "
                                   "**Sattel** aus zwei Ebenenstücken, die bei 90° "
                                   "Umfang aufeinandertreffen. Bei genau 90° Achswinkel "
                                   "deckt er sich mit der Stutzen-Abwicklung.")
        if "error" not in rv:
            titel_v = ("Gehrungs-Schablone · %s°" % zahl(rv['miter_angle'], 1)
                       if rv["eben"] else
                       "Sattel-Schablone · Achswinkel %d°" % int(ang_v))
            st.pyplot(Visualizer.plot_template_curve(
                rv['dev_s'], rv['dev_h'], rv['circ'], titel_v), width="stretch")
            _anreiss_tabelle(pd.DataFrame(rv['stations']), "druck_verschneidung", 260)
            st.caption(
                "**Übertragen:** Anreißlinie rundum anzeichnen (Abstand vom Rohrende "
                "frei, aber mindestens so groß wie der größte Abtrag). Station 0 liegt "
                "in Richtung der anderen Rohrachse. Bei jedem `s`-Wert `h` von der "
                "Anreißlinie **Richtung Rohrende** abtragen, Punkte verbinden, "
                "schneiden – unter der Linie bleibt das Rohr stehen. "
                "**Richtwert; die Spaltvorgabe der WPS geht vor.**")
    # ---------------------------------------------- Passstück 3D ----------
    if fall == "passstueck":
        st.markdown("##### Passstück 3D – aus zwei vermessenen Anschlusspunkten")
        render_tool_help("geo_passstueck")
        c_in, c_out = st.columns([1, 1.4])
        with c_in:
            with st.container(border=True):
                st.markdown("**Achsversatz Anschluss 1 → Anschluss 2 (mm)**")
                # Eigene Namen: "sp_*" gehoert der Rohrfolge-Skizze. Diese
                # Felder hiessen frueher genauso wie X/Y/Z Startpunkt dort.
                # Streamlit fuehrt Eingaben unter ihrem Namen in **einem**
                # Speicher - es waren also dieselben Felder: was man hier
                # eintippte, stand danach als Startkoordinate in der
                # Nahtliste der Skizze, und umgekehrt.
                dx = st.number_input("Länge ΔX (entlang Rohrachse 1)", value=800.0, step=10.0, key="pass_dx")
                dy = st.number_input("Seite ΔY", value=300.0, step=10.0, key="pass_dy")
                dz = st.number_input("Höhe ΔZ", value=400.0, step=10.0, key="pass_dz")
                elb = st.number_input("Bogenwinkel (°)", value=45.0, min_value=1.0, max_value=89.0,
                                      step=0.5, key="pass_winkel")
                # Ohne Nennweite gab es hier keine Saegelaenge, nur den
                # Rohrweg Mitte-Mitte. Den Vorbau musste man sich von einer
                # anderen Seite holen und zweimal von Hand abziehen - an der
                # Saege, auf dem Handy. Das ist genau die Rechnung, bei der
                # ein Rohr zu lang wird.
                dn_pass = st.selectbox("Nennweite", df['DN'], index=5,
                                       key="pass_dn")
        sp = calc.calculate_spool_3d(dx, dy, dz, elb)
        with c_out:
            if "error" in sp:
                st.warning(sp["error"])
            else:
                with st.container(border=True):
                    st.markdown("**Ergebnis**")
                    m1, m2 = st.columns(2)
                    m1.metric("Wahrer Achsversatz", f"{zahl(sp['true_offset'], 1)} mm")
                    m2.metric("Raumdiagonale", f"{zahl(sp['space_diag'], 1)} mm")
                    if sp.get("straight"):
                        st.success("Anschlüsse fluchten – gerades Passstück genügt.")
                    else:
                        m3, m4 = st.columns(2)
                        m3.metric("Rohrweg Mitte-Mitte", f"{zahl(sp['travel'], 1)} mm")
                        m4.metric("Verdrehung (Roll)", f"{zahl(sp['roll_angle'], 1)}°")
                        st.caption(f"Baulänge in Laufrichtung {zahl(sp['run'], 1)} mm; "
                                   f"verbleibende gerade Länge auf ΔX ≈ {zahl(_glatt(sp['run_vs_dx']), 1)} mm. "
                                   f"Zwei Bögen à {zahl(sp['elbow_deg'], 0)}°.")
                        if sp['run_vs_dx'] < -MASS_TOLERANZ:
                            st.warning("⚠️ Die zwei Bögen brauchen mehr Baulänge, als ΔX hergibt "
                                       "(verbleibende Länge negativ). Steileren Bogenwinkel wählen "
                                       "oder den Versatz anders aufteilen.")
                        elif _glatt(sp['run_vs_dx']) == 0.0:
                            st.success("Geht genau auf – die zwei Bögen füllen ΔX "
                                       "vollständig aus, kein gerades Rohr dazwischen.")

                        # Saegelaenge: Rohrweg minus Vorbau an beiden Enden.
                        vorbau_p = calc.calculate_bend_details(
                            int(dn_pass), elb)["vorbau"]
                        saege_p = sp['travel'] - 2.0 * vorbau_p
                        st.metric("Sägelänge", f"{zahl(saege_p, 1)} mm")
                        st.caption(
                            f"Rohrweg {zahl(sp['travel'], 1)} mm minus 2 × "
                            f"Vorbau {zahl(vorbau_p, 1)} mm (DN {int(dn_pass)}, "
                            f"{zahl(elb, 1)}°). Richtwert – Vorbau am "
                            "gelieferten Bogen nachmessen.")
                        if saege_p < -MASS_TOLERANZ:
                            st.warning("⚠️ Negative Sägelänge – die beiden Bögen "
                                       "stoßen zusammen. Steileren Bogenwinkel "
                                       "wählen oder den Versatz anders aufteilen.")
                        elif _glatt(saege_p) == 0.0:
                            st.info("Die Bögen stoßen direkt aneinander – "
                                    "kein Zwischenrohr, nur eine Naht.")
                        elif st.button("➡️ An Säge", key="btn_pass_saw"):
                            _an_saege(saege_p)
                if not sp.get("straight"):
                    # **Nicht** dx an die 3D-Ansicht geben, sondern den
                    # Bogenlauf: beide Zeichnungen beschriften ihre
                    # Diagonale als "Rohrweg". Mit dx stuende dort eine
                    # andere Zahl als in der Kennzahl darueber.
                    _versprung_ansicht("pass_ansicht", dy, dz, sp["run"],
                                       rohrweg=sp["travel"],
                                       winkel=sp["elbow_deg"])

    # ---------------------------------------------- Etage, Winkel gesucht ---
    if fall == "etage_festmass":
        render_tool_help("geo_etage_fest")
        c1, c2 = st.columns([1, 2])
        with c1:
            with st.container(border=True):
                with st.form(key="geo_ef_form"):
                    dn_ef = st.selectbox("Nennweite", df['DN'], index=5,
                                         key="ef_dn")
                    off_ef = st.number_input("Versatz [mm]", value=800.0,
                                             min_value=0.1, step=10.0,
                                             key="ef_off")
                    lauf_ef = st.number_input("Länge [mm]", value=1200.0,
                                              min_value=0.1, step=10.0,
                                              key="ef_lauf")
                    ok_ef = st.form_submit_button("Berechnen \U0001F680",
                                                  type="primary",
                                                  width="stretch")
                if ok_ef:
                    st.session_state.calc_res_ef = \
                        calc.calculate_2d_offset_fixed(dn_ef, off_ef, lauf_ef)
        with c2:
            if 'calc_res_ef' in st.session_state:
                r = st.session_state.calc_res_ef
                if "error" in r:
                    st.error(r["error"])
                else:
                    m1, m2, m3 = st.columns(3)
                    m1.metric("N\u00f6tiger Winkel", zahl(r['angle'], 2) + "\u00b0")
                    m2.metric("S\u00e4gel\u00e4nge", zahl(r['cut_length'], 1, "mm"))
                    m3.metric("Rohrweg", zahl(r['hypotenuse'], 1, "mm"))
                    st.info("Z-Ma\u00df je Bogen %s \u2013 das zieht an "
                            "jeder Ecke vom Nachbarrohr ab."
                            % zahl(r['z_mass_single'], 1, "mm"))
                    if r['std_delta'] < 0.05:
                        st.success("Das ist genau ein %g\u00b0-Bogen \u2013 "
                                   "Formteil aus dem Regal, nichts "
                                   "schneiden." % r['std_angle'])
                    else:
                        st.warning(
                            "Kein Standardwinkel. N\u00e4chster w\u00e4re "
                            "%g\u00b0 (%s\u00b0 daneben) \u2013 daf\u00fcr "
                            "br\u00e4uchte es %.0f mm Länge statt %.0f mm. "
                            "Sonst Bogen schneiden."
                            % (r['std_angle'], zahl(r['std_delta'], 2),
                               r['run_fuer_std'], r['run']))
                    if r.get("warnung"):
                        st.error("\u26a0\ufe0f " + r["warnung"])
                    if st.button("\u27a1\ufe0f An S\u00e4ge", key="btn_ef_saw"):
                        _an_saege(r['cut_length'])
                    # Winkel und Rohrweg mitgeben: bei **diesem** Rechner
                    # ist der Winkel das Ergebnis - ihn in der Zeichnung
                    # wegzulassen war Unsinn.
                    st.pyplot(Visualizer.plot_2d_offset(
                        r['run'], r['offset'], rohrweg=r['hypotenuse'],
                        winkel=r['angle']), width="stretch")

    # ------------------------------------------------- Vollversatz 90 Grad ---
    if fall == "etage_90":
        render_tool_help("geo_etage_90")
        c1, c2 = st.columns([1, 2])
        with c1:
            with st.container(border=True):
                with st.form(key="geo_e90_form"):
                    dn_90 = st.selectbox("Nennweite", df['DN'], index=5,
                                         key="e90_dn")
                    off_90 = st.number_input("Versatz [mm]", value=1500.0,
                                             min_value=0.1, step=10.0,
                                             key="e90_off")
                    luft_90 = st.number_input("Luft / Wurzelspalt [mm]",
                                              value=0.0, min_value=0.0,
                                              step=1.0, key="e90_luft")
                    ok_90 = st.form_submit_button("Berechnen \U0001F680",
                                                  type="primary",
                                                  width="stretch")
                if ok_90:
                    st.session_state.calc_res_e90 = \
                        calc.calculate_full_offset_90(dn_90, off_90, luft_90)
        with c2:
            if 'calc_res_e90' in st.session_state:
                r = st.session_state.calc_res_e90
                m1, m2 = st.columns(2)
                m1.metric("S\u00e4gel\u00e4nge", zahl(r['cut_length'], 1, "mm"))
                m1.caption("das Zwischenrohr zwischen den beiden 90ern")
                m2.metric("Mindestversatz", "%.0f mm" % r['minimum'])
                st.info("Zwei 90er, Z-Ma\u00df je Bogen %.0f mm. In "
                        "Laufrichtung kostet das gar nichts \u2013 daf\u00fcr "
                        "frisst es zweimal den vollen Radius."
                        % r['z_mass_single'])
                if r.get("warnung"):
                    st.error("\u26a0\ufe0f " + r["warnung"])
                elif st.button("\u27a1\ufe0f An S\u00e4ge", key="btn_e90_saw"):
                    _an_saege(r['cut_length'])

    # ------------------------------- Verdrehte Etage, Winkel gesucht --------
    if fall == "etage_rolling_fest":
        render_tool_help("geo_rolling_fest")
        c1, c2 = st.columns([1, 2])
        with c1:
            with st.container(border=True):
                with st.form(key="geo_rf_form"):
                    dn_rf = st.selectbox("Nennweite", df['DN'], index=5,
                                         key="rf_dn")
                    h_rf = st.number_input("H\u00f6he [mm]", value=600.0,
                                           step=10.0, key="rf_h")
                    s_rf = st.number_input("Seite [mm]", value=400.0,
                                           step=10.0, key="rf_s")
                    l_rf = st.number_input("Länge [mm]", value=1500.0,
                                           min_value=0.1, step=10.0,
                                           key="rf_l")
                    ok_rf = st.form_submit_button("Berechnen \U0001F680",
                                                  type="primary",
                                                  width="stretch")
                if ok_rf:
                    st.session_state.calc_res_rf = \
                        calc.calculate_rolling_offset_fixed(dn_rf, h_rf,
                                                            s_rf, l_rf)
        with c2:
            if 'calc_res_rf' in st.session_state:
                r = st.session_state.calc_res_rf
                if "error" in r:
                    st.error(r["error"])
                else:
                    m1, m2, m3 = st.columns(3)
                    m1.metric("N\u00f6tiger Winkel", zahl(r['angle'], 2) + "\u00b0")
                    m2.metric("Verdrehung", zahl(r['roll_angle'], 1) + "\u00b0")
                    m3.metric("S\u00e4gel\u00e4nge", zahl(r['cut_length'], 1, "mm"))
                    st.info("Wahrer Versatz %s, Raumdiagonale %s, "
                            "Z-Ma\u00df je Bogen %s. Verdrehung 0\u00b0 = "
                            "rein nach oben, 90\u00b0 = rein zur Seite."
                            % (zahl(r['true_offset'], 1, "mm"),
                               zahl(r['hypotenuse'], 1, "mm"),
                               zahl(r['z_mass_single'], 1, "mm")))
                    if r['std_delta'] < 0.05:
                        st.success("Das ist genau ein %g\u00b0-Bogen."
                                   % r['std_angle'])
                    else:
                        st.warning("Kein Standardwinkel \u2013 n\u00e4chster "
                                   "w\u00e4re %g\u00b0 (%s\u00b0 daneben)."
                                   % (r['std_angle'], zahl(r['std_delta'], 2)))
                    if r.get("warnung"):
                        st.error("\u26a0\ufe0f " + r["warnung"])
                    if st.button("\u27a1\ufe0f An S\u00e4ge", key="btn_rf_saw"):
                        _an_saege(r['cut_length'])
                    st.pyplot(Visualizer.plot_rolling_offset_3d_room(
                        r['seite'], r['run'], r['hoehe']), width="stretch")

    # ----------------------------------------------------- Bogen schneiden ---
    if fall == "bogen_schneiden":
        render_tool_help("geo_bogen_schneiden")
        c1, c2 = st.columns([1, 2])
        with c1:
            with st.container(border=True):
                with st.form(key="geo_bs_form"):
                    dn_bs = st.selectbox("Nennweite", df['DN'], index=6,
                                         key="bs_dn")
                    aus_bs = st.number_input("Ausgangsbogen [\u00b0]",
                                             value=90.0, min_value=2.0,
                                             max_value=180.0, step=0.5,
                                             key="bs_aus")
                    ziel_bs = st.number_input("Zielwinkel [\u00b0]", value=52.0,
                                              min_value=0.5, max_value=179.0,
                                              step=0.5, key="bs_ziel")
                    ok_bs = st.form_submit_button("Berechnen \U0001F680",
                                                  type="primary",
                                                  width="stretch")
                if ok_bs:
                    st.session_state.calc_res_bs = \
                        calc.calculate_bend_cut(dn_bs, ziel_bs, aus_bs)
        with c2:
            if 'calc_res_bs' in st.session_state:
                r = st.session_state.calc_res_bs
                if "error" in r:
                    st.error(r["error"])
                else:
                    st.markdown("**Abtrag ab der vorhandenen Stirnfl\u00e4che "
                                "\u2013 %s\u00b0 kommen weg**"
                                % zahl(r['weg_winkel'], 1))
                    m1, m2, m3 = st.columns(3)
                    m1.metric("R\u00fccken (au\u00dfen)",
                              "%.0f mm" % r['ab_ruecken'])
                    m2.metric("Mitte", "%.0f mm" % r['ab_mitte'])
                    m3.metric("Bauch (innen)", "%.0f mm" % r['ab_bauch'])
                    st.warning(
                        "Neues Z-Ma\u00df **%.0f mm** statt %.0f mm. Den Abzug "
                        "am Nachbarrohr mit\u00e4ndern \u2013 wer den alten "
                        "stehen l\u00e4sst, s\u00e4gt %.0f mm zu lang."
                        % (r['z_neu'], r['z_alt'], r['z_alt'] - r['z_neu']))
                    st.caption("Es bleibt stehen: R\u00fccken %.0f, Mitte %.0f, "
                               "Bauch %.0f mm. Der Schnitt ist ein gerader "
                               "Schnitt quer durchs Rohr \u2013 die drei Ma\u00dfe "
                               "zusammen legen die Ebene fest. Werksfase ist "
                               "danach weg, neu anfasen."
                               % (r['rest_ruecken'], r['rest_mitte'],
                                  r['rest_bauch']))
                    st.pyplot(Visualizer.plot_bend_cut(
                        r['radius'], r['od'], r['ausgang_winkel'],
                        r['ziel_winkel'], r), width="stretch")

    # ------------------------------------------------------ Gewicht & Inhalt -
    if fall == "gewicht":
        render_tool_help("geo_gewicht")
        c1, c2 = st.columns([1, 2])
        with c1:
            with st.container(border=True):
                with st.form(key="geo_gw_form"):
                    dn_gw = st.selectbox("Nennweite", df['DN'], index=8,
                                         key="gw_dn")
                    wand_gw = st.number_input("Wandst\u00e4rke [mm]", value=8.0,
                                              min_value=0.1, step=0.1,
                                              key="gw_wand")
                    len_gw = st.number_input("L\u00e4nge [mm]", value=12000.0,
                                             min_value=1.0, step=100.0,
                                             key="gw_len")
                    ok_gw = st.form_submit_button("Berechnen \U0001F680",
                                                  type="primary",
                                                  width="stretch")
                if ok_gw:
                    da_gw = float(calc.get_row(dn_gw)['D_Aussen'])
                    st.session_state.calc_res_gw = dict(
                        HandbookCalculator.calculate_weight(da_gw, wand_gw,
                                                            len_gw),
                        da=da_gw, wand=wand_gw, laenge=len_gw, dn=dn_gw)
        with c2:
            if 'calc_res_gw' in st.session_state:
                r = st.session_state.calc_res_gw
                m1, m2 = st.columns(2)
                m1.metric("Leer", "%.0f kg" % r['total_steel'])
                m2.metric("Wassergef\u00fcllt", "%.0f kg" % r['total_filled'])
                m3, m4 = st.columns(2)
                m3.metric("je Meter", zahl(r['kg_per_m_steel'], 1, "kg/m"))
                m4.metric("Inhalt", "%.0f l" % r['volume_l'])
                st.caption("DN %d, Au\u00dfendurchmesser %s, Wand %s, "
                           "L\u00e4nge %.0f mm. Gerechnet mit 7850 kg/m\u00b3 "
                           "Stahl und 1000 kg/m\u00b3 Wasser \u2013 Richtwert "
                           "f\u00fcr Kran und B\u00f6cke, kein Wiegeschein."
                           % (r['dn'], zahl(r['da'], 1, "mm"),
                              zahl(r['wand'], 1, "mm"), r['laenge']))


ALL_TABS = [TAB_SAEGE, "🧭 Rohrfolge-Skizze", "📐 Geometrie", "🧮 Rechner",
            "📚 Smart Data"]


def main():
    init_app_state()

    st.sidebar.title("🏗️ PipeCraft")
    st.sidebar.caption("Feld-Rechner Rohrleitungsbau")

    df_pipe = load_pipe_table()
    calc = PipeCalculator(df_pipe)

    # Sidebar Settings
    with st.sidebar.expander("⚙️ Einstellungen", expanded=False):
        dn = st.selectbox("Standard Nennweite", df_pipe['DN'], index=5, key="global_dn",
                          help="Rohrgröße DN, für die Smart Data die Nachschlagewerte anzeigt.")
        pn = st.selectbox("Druckklasse", ["PN 6", "PN 10", "PN 16", "PN 25", "PN 40"], index=2, key="global_pn",
                          help="Druckstufe. Bestimmt in Smart Data die Flansch- und Schraubenmaße.")
        st.radio("Längen-Anzeige", ["mm", "Zoll"], key="global_unit", horizontal=True,
                 help="Betrifft Nachschlage-Anzeigen (Rohrmaße). Eingabefelder bleiben in mm.")

    st.sidebar.divider()
    st.sidebar.caption(
        "⚠️ Alle Zahlen sind **Richtwerte**. Verbindlich sind die freigegebene WPS, "
        "die Norm (API 1104 / ISO / EN) und die Projektspezifikation."
    )

    # --- Hauptmenü: immer sichtbare Chip-Leiste oben (bricht auf dem Handy um) ---
    tabs = ALL_TABS
    # Der offene Bereich steht mit in der Adresse. Kommst du auf die App
    # zurueck - Handy gesperrt, App gewechselt, Tab zu -, landest du wieder
    # dort, wo du warst, statt auf der Startseite. Vorher stand die Frage
    # "Stand laden?" auf der Rohrfolge-Seite, man kam aber auf der Saege an
    # und dachte, es sei nichts passiert.
    if "nav_aus_adresse" not in st.session_state:
        st.session_state.nav_aus_adresse = True
        wohin = st.query_params.get("t")
        try:
            name = ALL_TABS[int(wohin)]
            if name in tabs:
                st.session_state.active_tab = name
        except (TypeError, ValueError, IndexError):
            pass                              # keine oder kaputte Angabe
    # Einmal je Sitzung im Browser-Speicher nachsehen - **hier oben**, nicht
    # auf der Rohrfolge-Seite. Wer ueber das Symbol auf dem Home-Bildschirm
    # kommt, landet auf der Saege; lag die Suche auf der Rohrfolge-Seite,
    # sah dort nie jemand nach und es passierte scheinbar nichts.
    #
    # Der Browser-Speicher antwortet nicht sofort: der Baustein wird erst
    # eingehaengt und liefert im **ersten** Durchlauf leer, der Wert kommt
    # eine Runde spaeter. Also ein paar Runden Zeit geben, statt nach dem
    # ersten Fehlschlag aufzugeben - genau daran ist es vorher gescheitert.
    if (st.session_state.get("speicher_versuche", 0) < 3
            and not st.query_params.get("r")):
        st.session_state.speicher_versuche = (
            st.session_state.get("speicher_versuche", 0) + 1)
        gemerkt = _speicher_lesen()
        gemerkte_seite = _speicher_lesen(SPEICHER_SEITE)
        if gemerkt or gemerkte_seite:
            # Nicht selbst wiederherstellen, sondern in die Adresse legen und
            # neu laufen lassen - dann greift derselbe Weg wie beim
            # Zurueckkommen ueber einen offenen Tab, samt Rueckfrage.
            #
            # Die Seite kommt mit: die App startet sonst immer auf der Saege,
            # obwohl man zuletzt woanders war. Ueber das Home-Symbol ist die
            # Adresse leer, da hilft nur der Speicher.
            if not st.query_params.get("t"):
                st.query_params["t"] = gemerkte_seite or str(
                    ALL_TABS.index("🧭 Rohrfolge-Skizze"))
            if gemerkt:
                st.query_params["r"] = gemerkt
            st.session_state.speicher_versuche = 99
            st.rerun()
        elif st.session_state.speicher_versuche < 3:
            st.rerun()                        # eine Runde warten

    # Zettel von "An Saege" einloesen - muss VOR st.pills passieren, sonst
    # laesst Streamlit den Schluessel nicht mehr umsetzen.
    _sprung = st.session_state.pop("springe_zu", None)
    if _sprung in tabs:
        st.session_state.active_tab = _sprung
        st.session_state.nav_pills = _sprung

    if st.session_state.active_tab not in tabs:
        st.session_state.active_tab = tabs[0]

    sel = st.pills("Bereich", tabs, selection_mode="single",
                   default=st.session_state.active_tab, key="nav_pills",
                   label_visibility="collapsed")
    active = sel or st.session_state.active_tab
    if str(ALL_TABS.index(active)) != st.query_params.get("t"):
        st.query_params["t"] = str(ALL_TABS.index(active))
    # Die offene Seite auch im Geraet merken - die Adresse ist beim Start ueber
    # das Home-Symbol leer.
    _speicher_setzen(SPEICHER_SEITE, str(ALL_TABS.index(active)),
                     "pc_seite_set")
    if active != st.session_state.active_tab:
        st.session_state.active_tab = active
        # Scratch-Ergebnisse des vorherigen Bereichs verwerfen (Listen bleiben)
        for k in ("calc_res_2d", "calc_res_3d", "gap_res", "last_calc_result", "opt_results"):
            st.session_state.pop(k, None)
        st.rerun()
    st.divider()

    if st.session_state.active_tab == TAB_SAEGE:
        render_smart_saw(calc, df_pipe, dn, pn)
    elif st.session_state.active_tab == "🧭 Rohrfolge-Skizze":
        render_spool(calc, df_pipe, dn, pn)
    elif st.session_state.active_tab == "📐 Geometrie":
        render_geometry_tools(calc, df_pipe)
    elif st.session_state.active_tab == "🧮 Rechner":
        render_field_calc(calc, df_pipe)
    elif st.session_state.active_tab == "📚 Smart Data":
        render_tab_handbook(calc, dn, pn)

if __name__ == "__main__":
    main()
