import streamlit as st

def apply_rk_vista_theme(page_title=None, page_subtitle=None):
    """
    R K VISTA REALITY - Clean Ivory, Emerald Green & Warm Gold Corporate Theme
    Centralized UI Theme Controller for all pages.
    """
    st.markdown("""
    <style>
    /* 1. Main Background & Typography */
    .stApp {
        background-color: #F8FAF9;
        color: #1E293B;
        font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    }

    /* 2. Sidebar Styling - Deep Emerald Luxury */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #064E3B 0%, #022C22 100%);
        border-right: 2px solid #D4AF37;
    }
    [data-testid="stSidebar"] * {
        color: #ECFDF5 !important;
    }
    [data-testid="stSidebarNav"] a:hover {
        background-color: rgba(212, 175, 55, 0.2) !important;
        border-radius: 8px;
    }

    /* 3. Royal Header Banner */
    .rk-header-banner {
        background: linear-gradient(135deg, #065F46 0%, #047857 65%, #064E3B 100%);
        border-bottom: 3px solid #D4AF37;
        padding: 18px 24px;
        border-radius: 12px;
        margin-bottom: 20px;
        box-shadow: 0 4px 12px rgba(6, 78, 59, 0.15);
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .rk-header-title {
        color: #FFFFFF;
        font-size: 22px;
        font-weight: 700;
        letter-spacing: 0.5px;
        margin: 0;
    }
    .rk-header-sub {
        color: #FDE68A;
        font-size: 13px;
        margin-top: 4px;
    }
    .rk-badge-gold {
        background-color: #D4AF37;
        color: #022C22;
        padding: 5px 12px;
        border-radius: 20px;
        font-size: 12px;
        font-weight: 700;
    }

    /* 4. Designer 3D Metric / KPI Cards */
    [data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 5px solid #059669;
        border-radius: 10px;
        padding: 14px 16px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
        transition: transform 0.2s ease;
    }
    [data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 14px rgba(6, 95, 70, 0.12);
    }
    [data-testid="stMetricLabel"] {
        color: #475569 !important;
        font-weight: 600 !important;
        font-size: 13px !important;
    }
    [data-testid="stMetricValue"] {
        color: #064E3B !important;
        font-weight: 800 !important;
    }

    /* 5. Mobile-Friendly Rounded Buttons */
    .stButton > button {
        background: linear-gradient(135deg, #059669 0%, #047857 100%);
        color: #FFFFFF !important;
        border: 1px solid #D4AF37;
        border-radius: 8px;
        padding: 0.45rem 1.1rem;
        font-weight: 600;
        box-shadow: 0 2px 5px rgba(5, 150, 105, 0.2);
        transition: all 0.2s ease;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #047857 0%, #064E3B 100%);
        border-color: #FBBF24;
        transform: translateY(-1px);
    }

    /* 6. Tabs & Dataframes Polish */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background-color: #ECFDF5;
        padding: 6px;
        border-radius: 10px;
    }
    .stTabs [aria-selected="true"] {
        background-color: #065F46 !important;
        color: #FFFFFF !important;
        border-radius: 8px;
    }
    [data-testid="stDataFrame"] {
        border: 1px solid #CBD5E1;
        border-radius: 10px;
        overflow: hidden;
    }

    /* 7. Custom Status Pill Helpers */
    .status-available { background:#DCFCE7; color:#166534; padding:3px 10px; border-radius:12px; font-weight:600; font-size:12px; }
    .status-hot { background:#FEE2E2; color:#991B1B; padding:3px 10px; border-radius:12px; font-weight:600; font-size:12px; }
    .status-visit { background:#DBEAFE; color:#1E40AF; padding:3px 10px; border-radius:12px; font-weight:600; font-size:12px; }
    </style>
    """, unsafe_allow_html=True)

    # Render Royal Header Banner if title is provided
    if page_title:
        sub_html = f'<div class="rk-header-sub">{page_subtitle}</div>' if page_subtitle else ''
        st.markdown(f"""
        <div class="rk-header-banner">
            <div>
                <div class="rk-header-title">🏢 R K VISTA REALITY — {page_title}</div>
                {sub_html}
            </div>
            <div class="rk-badge-gold">Noida • Gr. Noida</div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown(
    """
    <style>
    [data-testid="stSidebar"] [data-testid="stAlert"] p,
    [data-testid="stSidebar"] [data-testid="stAlert"] span,
    [data-testid="stSidebar"] [data-testid="stAlert"] div {
        color: #111827 !important;
        font-weight: 600 !important;
    }
    /* Fix white-on-white labels in Mobile Dark Mode */
div[data-testid="stWidgetLabel"] p,
div[data-testid="stWidgetLabel"] label,
div[data-testid="stFileUploader"] label,
div[data-testid="stSelectbox"] label,
div[data-testid="stTextInput"] label,
div[data-testid="stTextArea"] label {
    color: #111827 !important;
    font-weight: 600 !important;
}

/* Fix unselected Tabs text color */
button[data-baseweb="tab"] p,
button[data-baseweb="tab"] span {
    color: #1F2937 !important;
    font-weight: 600 !important;
}

/* Keep selected Tab text white on green background */
button[data-baseweb="tab"][aria-selected="true"] p,
button[data-baseweb="tab"][aria-selected="true"] span {
    color: #FFFFFF !important;
}

/* Fix File Uploader button text visibility */
div[data-testid="stFileUploaderDropzone"] button {
    color: #FFFFFF !important;
    border-color: #FFFFFF !important;
}
    </style>
    """,
    unsafe_allow_html=True,
)