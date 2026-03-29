"""
Streamlit UI for the Multi-Agent E-commerce Support Resolution System.
Command-center aesthetic: dark charcoal, amber accents, IBM Plex Mono + DM Serif Display.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from src.models.schemas import OrderContext, ResolutionOutput
from src.crew import resolve_ticket

# ── Page config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Support Resolution — Command Center",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Global CSS ────────────────────────────────────────────────────────────────

st.html("""
<link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=IBM+Plex+Mono:wght@300;400;500;600&family=IBM+Plex+Sans:wght@300;400;500&display=swap" rel="stylesheet">

<style>
.stApp {
    background: #0d0e11 !important;
    font-family: 'IBM Plex Sans', sans-serif;
    color: #e8eaf0;
}

.stApp::before {
    content: '';
    position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    background: repeating-linear-gradient(
        0deg,
        transparent,
        transparent 2px,
        rgba(0,0,0,0.025) 2px,
        rgba(0,0,0,0.025) 4px
    );
    pointer-events: none;
    z-index: 9999;
}

.stTextArea textarea,
.stSelectbox > div > div,
.stDateInput > div > div input {
    background: #181b22 !important;
    border: 1px solid rgba(255,255,255,0.13) !important;
    border-radius: 6px !important;
    color: #e8eaf0 !important;
    font-family: 'IBM Plex Mono', monospace !important;
    font-size: 13px !important;
}

.stTextArea textarea:focus {
    border-color: #f5a623 !important;
    box-shadow: 0 0 0 2px rgba(245,166,35,0.15) !important;
}

.stButton > button {
    background: #f5a623 !important;
    color: #0d0e11 !important;
    border: none !important;
    border-radius: 6px !important;
    font-family: 'IBM Plex Mono', monospace !important;
    font-size: 13px !important;
    font-weight: 600 !important;
    letter-spacing: 0.05em !important;
    padding: 0.65rem 1.5rem !important;
    text-transform: uppercase !important;
    transition: all 0.2s ease !important;
    box-shadow: 0 0 20px rgba(245,166,35,0.2) !important;
}

.stButton > button:hover {
    background: #fdb94a !important;
    box-shadow: 0 0 32px rgba(245,166,35,0.35) !important;
    transform: translateY(-1px) !important;
}

.stExpander {
    background: #181b22 !important;
    border: 1px solid rgba(255,255,255,0.07) !important;
    border-radius: 6px !important;
}

label,
.stSelectbox label,
.stDateInput label,
.stTextArea label {
    color: #8890a0 !important;
    font-family: 'IBM Plex Mono', monospace !important;
    font-size: 11px !important;
    text-transform: uppercase !important;
    letter-spacing: 0.1em !important;
}

header[data-testid="stHeader"] {
    background: transparent !important;
}

.main .block-container {
    padding: 2rem 2.5rem 4rem !important;
    max-width: 1400px !important;
}

hr {
    border-color: rgba(255,255,255,0.07) !important;
    margin: 1.5rem 0 !important;
}

section[data-testid="stSidebar"] {
    background: #13151a !important;
    border-right: 1px solid rgba(255,255,255,0.07) !important;
}

div[data-testid="stMarkdown"] p {
    color: #e8eaf0 !important;
}
</style>
""")

# ── Header ────────────────────────────────────────────────────────────────────

st.html("""
<div style="padding:2.5rem 0 1.5rem;border-bottom:1px solid rgba(255,255,255,0.07);margin-bottom:2rem;position:relative;overflow:hidden;">
    <div style="position:absolute;top:-60px;right:-80px;width:400px;height:300px;background:radial-gradient(ellipse,rgba(245,166,35,0.08) 0%,transparent 70%);pointer-events:none;"></div>
    <div style="display:flex;align-items:center;gap:1rem;margin-bottom:0.5rem;">
        <div style="width:36px;height:36px;background:#f5a623;border-radius:6px;display:flex;align-items:center;justify-content:center;font-size:18px;box-shadow:0 0 20px rgba(245,166,35,0.4);flex-shrink:0;">⚡</div>
        <div style="font-family:'IBM Plex Mono',monospace;font-size:10px;font-weight:500;letter-spacing:0.2em;text-transform:uppercase;color:#f5a623;border:1px solid rgba(245,166,35,0.3);padding:3px 10px;border-radius:3px;background:rgba(245,166,35,0.06);">SYSTEM ACTIVE · 4 AGENTS ONLINE</div>
    </div>
    <h1 style="font-family:'DM Serif Display',serif;font-size:2.8rem;font-weight:400;color:#e8eaf0;margin:0.4rem 0 0.3rem;line-height:1.1;letter-spacing:-0.01em;">Support Resolution<br><span style="font-style:italic;color:#f5a623;font-size:2.6rem;">Command Center</span></h1>
    <p style="font-family:'IBM Plex Sans',sans-serif;font-size:14px;color:#8890a0;margin:0.5rem 0 0;font-weight:300;letter-spacing:0.02em;">CrewAI · FAISS · BAAI/bge-base-en-v1.5 · LM Studio &nbsp;·&nbsp; Policy-grounded e-commerce ticket resolution</p>
</div>
""")

# ── Agent Pipeline Visualization ──────────────────────────────────────────────

st.html("""
<div style="display:flex;align-items:center;gap:0;margin-bottom:2.5rem;overflow-x:auto;padding:1.5rem;background:#13151a;border:1px solid rgba(255,255,255,0.07);border-radius:10px;position:relative;">
    <div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 50%,rgba(245,166,35,0.04) 0%,transparent 70%);pointer-events:none;border-radius:10px;"></div>

    <div style="flex:1;min-width:150px;text-align:center;position:relative;z-index:1;">
        <div style="background:linear-gradient(135deg,#1e2230,#181b22);border:1px solid rgba(245,166,35,0.35);border-radius:8px;padding:1rem 0.75rem;margin:0 0.5rem;box-shadow:0 0 16px rgba(245,166,35,0.1);">
            <div style="font-size:22px;margin-bottom:6px;">🔍</div>
            <div style="font-family:'IBM Plex Mono',monospace;font-size:10px;font-weight:600;letter-spacing:0.12em;color:#f5a623;text-transform:uppercase;margin-bottom:4px;">TRIAGE</div>
            <div style="font-family:'IBM Plex Sans',sans-serif;font-size:11px;color:#8890a0;line-height:1.4;">Classifies issue type &amp; confidence</div>
        </div>
    </div>

    <div style="color:rgba(245,166,35,0.5);font-size:18px;flex-shrink:0;z-index:1;padding:0 2px;">→</div>

    <div style="flex:1;min-width:150px;text-align:center;position:relative;z-index:1;">
        <div style="background:linear-gradient(135deg,#1e2230,#181b22);border:1px solid rgba(45,212,191,0.25);border-radius:8px;padding:1rem 0.75rem;margin:0 0.5rem;box-shadow:0 0 16px rgba(45,212,191,0.06);">
            <div style="font-size:22px;margin-bottom:6px;">📚</div>
            <div style="font-family:'IBM Plex Mono',monospace;font-size:10px;font-weight:600;letter-spacing:0.12em;color:#2dd4bf;text-transform:uppercase;margin-bottom:4px;">RETRIEVER</div>
            <div style="font-family:'IBM Plex Sans',sans-serif;font-size:11px;color:#8890a0;line-height:1.4;">FAISS semantic policy search</div>
        </div>
    </div>

    <div style="color:rgba(45,212,191,0.4);font-size:18px;flex-shrink:0;z-index:1;padding:0 2px;">→</div>

    <div style="flex:1;min-width:150px;text-align:center;position:relative;z-index:1;">
        <div style="background:linear-gradient(135deg,#1e2230,#181b22);border:1px solid rgba(74,222,128,0.22);border-radius:8px;padding:1rem 0.75rem;margin:0 0.5rem;box-shadow:0 0 16px rgba(74,222,128,0.06);">
            <div style="font-size:22px;margin-bottom:6px;">✍️</div>
            <div style="font-family:'IBM Plex Mono',monospace;font-size:10px;font-weight:600;letter-spacing:0.12em;color:#4ade80;text-transform:uppercase;margin-bottom:4px;">RESOLUTION</div>
            <div style="font-family:'IBM Plex Sans',sans-serif;font-size:11px;color:#8890a0;line-height:1.4;">Policy-grounded draft &amp; rationale</div>
        </div>
    </div>

    <div style="color:rgba(74,222,128,0.4);font-size:18px;flex-shrink:0;z-index:1;padding:0 2px;">→</div>

    <div style="flex:1;min-width:150px;text-align:center;position:relative;z-index:1;">
        <div style="background:linear-gradient(135deg,#1e2230,#181b22);border:1px solid rgba(251,146,60,0.25);border-radius:8px;padding:1rem 0.75rem;margin:0 0.5rem;box-shadow:0 0 16px rgba(251,146,60,0.06);">
            <div style="font-size:22px;margin-bottom:6px;">🛡️</div>
            <div style="font-family:'IBM Plex Mono',monospace;font-size:10px;font-weight:600;letter-spacing:0.12em;color:#fb923c;text-transform:uppercase;margin-bottom:4px;">COMPLIANCE</div>
            <div style="font-family:'IBM Plex Sans',sans-serif;font-size:11px;color:#8890a0;line-height:1.4;">Anti-hallucination &amp; safety check</div>
        </div>
    </div>
</div>
""")

# ── Layout ────────────────────────────────────────────────────────────────────

left, right = st.columns([1, 1], gap="large")

# ── LEFT: Input Panel ─────────────────────────────────────────────────────────

with left:
    st.html("""
    <div style="font-family:'IBM Plex Mono',monospace;font-size:10px;font-weight:600;letter-spacing:0.2em;text-transform:uppercase;color:#f5a623;margin-bottom:1rem;display:flex;align-items:center;gap:8px;">
        <span style="width:6px;height:6px;background:#f5a623;border-radius:50%;display:inline-block;box-shadow:0 0 6px #f5a623;"></span>
        INPUT — TICKET &amp; ORDER CONTEXT
    </div>
    """)

    ticket_text = st.text_area(
        "CUSTOMER MESSAGE",
        height=160,
        placeholder="Paste the customer's support message here...",
        help="The full text of the customer's support ticket",
    )

    st.html("""
    <div style="font-family:'IBM Plex Mono',monospace;font-size:10px;font-weight:600;letter-spacing:0.2em;text-transform:uppercase;color:#8890a0;margin:1.25rem 0 0.75rem;display:flex;align-items:center;gap:8px;border-top:1px solid rgba(255,255,255,0.06);padding-top:1.25rem;">
        <span style="width:6px;height:6px;background:#525870;border-radius:50%;display:inline-block;"></span>
        ORDER METADATA
    </div>
    """)

    col1, col2 = st.columns(2)
    with col1:
        order_date = st.date_input("ORDER DATE")
        item_category = st.selectbox(
            "ITEM CATEGORY",
            ["electronics", "apparel", "perishable", "hygiene", "other"],
        )
        fulfillment_type = st.selectbox(
            "FULFILLMENT TYPE",
            ["first-party", "marketplace"],
        )
        order_status = st.selectbox(
            "ORDER STATUS",
            ["placed", "shipped", "delivered", "returned"],
        )

    with col2:
        delivery_date = st.date_input("DELIVERY DATE (if received)", value=None)
        shipping_region = st.selectbox(
            "SHIPPING REGION",
            ["US", "EU", "IN", "UK", "CA", "AU"],
        )
        payment_method = st.selectbox(
            "PAYMENT METHOD",
            ["credit_card", "debit_card", "paypal", "bank_transfer", "gift_card", "other"],
        )

    st.html("<div style='height:0.75rem'></div>")
    submitted = st.button("⚡  RUN RESOLUTION PIPELINE", type="primary", use_container_width=True)

# ── RIGHT: Output Panel ───────────────────────────────────────────────────────

with right:
    st.html("""
    <div style="font-family:'IBM Plex Mono',monospace;font-size:10px;font-weight:600;letter-spacing:0.2em;text-transform:uppercase;color:#2dd4bf;margin-bottom:1rem;display:flex;align-items:center;gap:8px;">
        <span style="width:6px;height:6px;background:#2dd4bf;border-radius:50%;display:inline-block;box-shadow:0 0 6px #2dd4bf;"></span>
        OUTPUT — RESOLUTION ANALYSIS
    </div>
    """)

    if not submitted:
        st.html("""
        <div style="background:#13151a;border:1px dashed rgba(255,255,255,0.1);border-radius:10px;padding:3rem 2rem;text-align:center;">
            <div style="font-size:2.5rem;margin-bottom:1rem;opacity:0.3;">⚡</div>
            <div style="font-family:'IBM Plex Mono',monospace;font-size:12px;color:#525870;letter-spacing:0.05em;line-height:1.8;">
                AWAITING INPUT<br>
                <span style="font-size:11px;opacity:0.6;">Fill in ticket details and run the pipeline</span>
            </div>
        </div>
        """)

    elif not ticket_text.strip():
        st.html("""
        <div style="background:rgba(248,113,113,0.06);border:1px solid rgba(248,113,113,0.25);border-radius:8px;padding:1rem 1.25rem;font-family:'IBM Plex Mono',monospace;font-size:12px;color:#f87171;">
            ⚠ &nbsp; CUSTOMER MESSAGE is required — please enter the ticket text.
        </div>
        """)

    else:
        order_ctx = OrderContext(
            order_date=str(order_date),
            delivery_date=str(delivery_date) if delivery_date else None,
            item_category=item_category,
            fulfillment_type=fulfillment_type,
            shipping_region=shipping_region,
            order_status=order_status,
            payment_method=payment_method,
        )

        with st.spinner("Running multi-agent resolution pipeline..."):
            try:
                resolution: ResolutionOutput = resolve_ticket(ticket_text, order_ctx)
            except Exception as e:
                st.html(f"""
                <div style="background:rgba(248,113,113,0.08);border:1px solid rgba(248,113,113,0.3);border-radius:8px;padding:1rem 1.25rem;font-family:'IBM Plex Mono',monospace;font-size:12px;color:#f87171;">
                    ⛔ PIPELINE ERROR<br><span style="opacity:0.7">{e}</span>
                </div>
                """)
                st.stop()

        # ── Decision Banner ──────────────────────────────────────────────────

        decision = resolution.decision
        decision_cfg = {
            "approve":          ("#4ade80", "rgba(74,222,128,0.10)",  "APPROVED"),
            "deny":             ("#f87171", "rgba(248,113,113,0.10)", "DENIED"),
            "partial":          ("#fbbf24", "rgba(251,191,36,0.10)",  "PARTIAL"),
            "needs_escalation": ("#fb923c", "rgba(251,146,60,0.10)",  "ESCALATE"),
        }
        d_color, d_bg, d_label = decision_cfg.get(
            decision, ("#8890a0", "rgba(136,144,160,0.1)", decision.upper())
        )

        cl = resolution.classification
        conf_pct = int(cl.confidence * 100)
        conf_color = "#4ade80" if cl.confidence > 0.8 else "#fbbf24" if cl.confidence > 0.5 else "#f87171"

        cs = resolution.compliance_status
        cs_color = {"PASS": "#4ade80", "REWRITE_NEEDED": "#fbbf24", "ESCALATE": "#f87171"}.get(cs, "#8890a0")

        st.html(f"""
        <div style="background:{d_bg};border:1px solid {d_color}44;border-left:4px solid {d_color};border-radius:8px;padding:1.25rem 1.5rem;margin-bottom:1rem;">
            <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.75rem;">
                <div>
                    <div style="font-family:'IBM Plex Mono',monospace;font-size:9px;letter-spacing:0.2em;text-transform:uppercase;color:#8890a0;margin-bottom:4px;">DECISION</div>
                    <div style="font-family:'DM Serif Display',serif;font-size:2rem;color:{d_color};line-height:1;">{d_label}</div>
                </div>
                <div style="display:flex;gap:0.6rem;flex-wrap:wrap;align-items:flex-start;">
                    <div style="background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);border-radius:5px;padding:0.4rem 0.75rem;text-align:center;">
                        <div style="font-family:'IBM Plex Mono',monospace;font-size:9px;color:#525870;text-transform:uppercase;letter-spacing:0.1em;margin-bottom:3px;">ISSUE TYPE</div>
                        <div style="font-family:'IBM Plex Mono',monospace;font-size:12px;font-weight:600;color:#f5a623;">{cl.issue_type.upper()}</div>
                    </div>
                    <div style="background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);border-radius:5px;padding:0.4rem 0.75rem;text-align:center;">
                        <div style="font-family:'IBM Plex Mono',monospace;font-size:9px;color:#525870;text-transform:uppercase;letter-spacing:0.1em;margin-bottom:3px;">CONFIDENCE</div>
                        <div style="font-family:'IBM Plex Mono',monospace;font-size:12px;font-weight:600;color:{conf_color};">{conf_pct}%</div>
                    </div>
                    <div style="background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);border-radius:5px;padding:0.4rem 0.75rem;text-align:center;">
                        <div style="font-family:'IBM Plex Mono',monospace;font-size:9px;color:#525870;text-transform:uppercase;letter-spacing:0.1em;margin-bottom:3px;">COMPLIANCE</div>
                        <div style="font-family:'IBM Plex Mono',monospace;font-size:12px;font-weight:600;color:{cs_color};">{cs}</div>
                    </div>
                </div>
            </div>
        </div>
        """)

        # ── Policy Rationale ─────────────────────────────────────────────────

        st.html(f"""
        <div style="background:#13151a;border:1px solid rgba(255,255,255,0.07);border-radius:8px;padding:1.25rem 1.5rem;margin-bottom:1rem;">
            <div style="font-family:'IBM Plex Mono',monospace;font-size:9px;letter-spacing:0.2em;text-transform:uppercase;color:#525870;margin-bottom:0.75rem;">POLICY RATIONALE</div>
            <div style="font-family:'IBM Plex Sans',sans-serif;font-size:13.5px;color:#c8ccd8;line-height:1.75;">{resolution.rationale}</div>
        </div>
        """)

        # ── Citations ────────────────────────────────────────────────────────

        st.html("""
        <div style="font-family:'IBM Plex Mono',monospace;font-size:9px;letter-spacing:0.2em;text-transform:uppercase;color:#525870;margin-bottom:0.5rem;">POLICY CITATIONS</div>
        """)

        if resolution.citations:
            for i, cit in enumerate(resolution.citations):
                with st.expander(f"[{i+1}]  {cit.chunk_id}  ·  {cit.company.title()}  ·  {cit.section}"):
                    st.html(f"""
                    <div style="font-family:'IBM Plex Mono',monospace;font-size:11px;color:#8890a0;margin-bottom:0.5rem;">
                        SOURCE: <a href="{cit.source_url}" style="color:#2dd4bf;">{cit.source_url}</a>
                    </div>
                    <div style="background:rgba(45,212,191,0.05);border-left:3px solid rgba(45,212,191,0.27);border-radius:0 4px 4px 0;padding:0.75rem 1rem;font-family:'IBM Plex Sans',sans-serif;font-size:13px;color:#a0a8b8;line-height:1.65;font-style:italic;">{cit.verbatim_text}</div>
                    """)
        else:
            st.html("""
            <div style="background:rgba(251,191,36,0.06);border:1px solid rgba(251,191,36,0.2);border-radius:6px;padding:0.75rem 1rem;font-family:'IBM Plex Mono',monospace;font-size:12px;color:#fbbf24;margin-bottom:0.5rem;">
                ⚠ NO CITATIONS — escalation or clarification required
            </div>
            """)

        # ── Customer Response Draft ──────────────────────────────────────────

        st.html("""
        <div style="font-family:'IBM Plex Mono',monospace;font-size:9px;letter-spacing:0.2em;text-transform:uppercase;color:#525870;margin:1rem 0 0.5rem;">CUSTOMER RESPONSE DRAFT</div>
        """)

        st.text_area(
            "",
            value=resolution.customer_response_draft,
            height=130,
            key="customer_draft",
            label_visibility="collapsed",
        )

        # ── Clarifying Questions ─────────────────────────────────────────────

        if cl.clarifying_questions:
            st.html("""
            <div style="font-family:'IBM Plex Mono',monospace;font-size:9px;letter-spacing:0.2em;text-transform:uppercase;color:#525870;margin:1rem 0 0.4rem;">CLARIFYING QUESTIONS</div>
            """)
            qs_html = "".join(
                f'<div style="display:flex;gap:0.5rem;align-items:flex-start;padding:0.35rem 0;">'
                f'<span style="color:#f5a623;font-family:\'IBM Plex Mono\',monospace;font-size:11px;margin-top:1px;flex-shrink:0;">→</span>'
                f'<span style="font-family:\'IBM Plex Sans\',sans-serif;font-size:13px;color:#c8ccd8;">{q}</span></div>'
                for q in cl.clarifying_questions
            )
            st.html(f'<div style="background:#13151a;border:1px solid rgba(255,255,255,0.07);border-radius:8px;padding:0.75rem 1rem;">{qs_html}</div>')

        # ── Next Steps ───────────────────────────────────────────────────────

        with st.expander("INTERNAL NEXT STEPS"):
            steps_html = "".join(
                f'<div style="display:flex;gap:0.5rem;align-items:flex-start;padding:0.3rem 0;">'
                f'<span style="color:#fb923c;font-family:\'IBM Plex Mono\',monospace;font-size:11px;margin-top:1px;flex-shrink:0;">{i+1:02d}.</span>'
                f'<span style="font-family:\'IBM Plex Sans\',sans-serif;font-size:13px;color:#c8ccd8;line-height:1.5;">{step}</span></div>'
                for i, step in enumerate(resolution.next_steps)
            )
            st.html(f'<div style="padding:0.25rem 0;">{steps_html}</div>')

        # ── Raw JSON ─────────────────────────────────────────────────────────

        with st.expander("RAW RESOLUTION JSON"):
            st.json(resolution.model_dump())
