import streamlit as st
import pandas as pd
from io import BytesIO
import zipfile

# ================= CONFIG =================
SUP_ID1 = "Sub_id1"
SUP_ID2 = "Sub_id2"
SUP_ID3 = "Sub_id3"
SUP_ID4 = "Sub_id4"
COMMISSION_COL = "Tổng hoa hồng đơn hàng(₫)"

FIXED_LIST = [
    "tranchauduongden",
    "rinhdealdi",
    "sandealgiahoi"
]

# ================= UTIL =================
def safe(v):
    if v is None:
        return "UNKNOWN"
    s = str(v).strip()
    return s if s else "UNKNOWN"


def parse_money(v):
    """
    GIỐNG JAVA:
    raw.replace("đ", "").replace(",", "").trim()
    """
    if v is None or pd.isna(v):
        return 0
    s = str(v).strip()
    if not s:
        return 0

    s = (
        s.replace("đ", "")
         .replace(",", "")
         .strip()
    )

    try:
        return float(s)
    except:
        return 0


def df_to_csv_bytes(df):
    buf = BytesIO()
    df.to_csv(buf, index=False, encoding="utf-8-sig")
    buf.seek(0)
    return buf


# ================= CORE =================
def process_csv(file):
    df = pd.read_csv(file)
    df[COMMISSION_COL] = df[COMMISSION_COL].apply(parse_money)

    # ===== NORMALIZE (GIỐNG JAVA .contains) =====
    def normalize(row):
        sup2 = safe(row.get(SUP_ID2)).lower()
        sup3 = safe(row.get(SUP_ID4)).lower()

        if sup2 != "unknown" and any(fixed.find(sup2) != -1 for fixed in FIXED_LIST):
            sup2 = safe(row.get(SUP_ID1)).lower()
            sup3 = safe(row.get(SUP_ID3)).lower()

        return sup2, sup3

    df[["sup2", "sup3"]] = df.apply(lambda r: pd.Series(normalize(r)), axis=1)

    out_zip = BytesIO()
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zipf:

        summary_rows = []

        # ===== FILE THEO TỪNG supId2 =====
        for sup2, g in df.groupby("sup2"):

            detail = (
                g.groupby("sup3")
                 .agg(
                     so_don=("sup3", "count"),
                     hoa_hong=(COMMISSION_COL, "sum")
                 )
                 .reset_index()
                 .sort_values("hoa_hong", ascending=False)  # SORT GIỐNG JAVA
            )

            detail["hoa_hong"] = detail["hoa_hong"].apply(
                lambda x: f"{x:,.0f} đ"
            )

            zipf.writestr(
                f"{sup2}.csv",
                df_to_csv_bytes(detail).read()
            )

            summary_rows.append([
                sup2,
                len(g),
                g[COMMISSION_COL].sum()
            ])

        # ===== FILE ALL supId2 =====
        total_df = pd.DataFrame(
            summary_rows,
            columns=["Sup_id2", "Tổng số đơn", "Tổng hoa hồng"]
        ).sort_values("Tổng hoa hồng", ascending=False)

        # GRAND TOTAL
        grand_total_orders = total_df["Tổng số đơn"].sum()
        grand_total_money = total_df["Tổng hoa hồng"].sum()

        total_df["Tổng hoa hồng"] = total_df["Tổng hoa hồng"].apply(
            lambda x: f"{x:,.0f} đ"
        )

        grand_row = pd.DataFrame([[
            "TỔNG TẤT CẢ",
            grand_total_orders,
            f"{grand_total_money:,.0f} đ"
        ]], columns=total_df.columns)

        total_df = pd.concat([total_df, grand_row], ignore_index=True)

        zipf.writestr(
            "TONG_HOA_HONG_ALL_SUPID2.csv",
            df_to_csv_bytes(total_df).read()
        )

    out_zip.seek(0)
    return out_zip


# ================= UI =================
st.set_page_config(page_title="Affiliate Commission Tool", layout="centered")
st.title("📦 Xuất ZIP hoa hồng Affiliate")

uploaded = st.file_uploader("Upload CSV", type="csv")

if uploaded and st.button("Xuất ZIP"):
    zip_file = process_csv(uploaded)

    st.download_button(
        label="⬇️ Tải ZIP kết quả",
        data=zip_file,
        file_name="hoa_hong_affiliate.zip",
        mime="application/zip"
    )
