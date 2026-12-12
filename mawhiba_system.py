import sqlite3
import random
import pandas as pd
import streamlit as st
from io import BytesIO

st.set_page_config(page_title="جداول موهبة", layout="wide")
st.markdown("<style>.stApp{direction:rtl;text-align:right;}table{direction:rtl;text-align:center!important;width:100%;}th{text-align:center!important;background:#1e3a8a!important;color:#fff!important;}</style>", unsafe_allow_html=True)

DB_NAME = 'mawhiba.db'
ADMIN_PASS = "RveBkPy6k4JJrAK"

def get_conn():
    return sqlite3.connect(DB_NAME, check_same_thread=False)

def init_db():
    with get_conn() as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS teachers (name TEXT UNIQUE, subject TEXT, day_off TEXT)')
        conn.execute('CREATE TABLE IF NOT EXISTS schedule (day TEXT, period TEXT, grade TEXT, teacher TEXT, subject TEXT, PRIMARY KEY (day, period, grade))')

DAYS = ["الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس"]
PERIODS = ["الأولى", "الثانية", "الثالثة", "الرابعة", "الخامسة", "السادسة", "السابعة"]
GRADES = ["رابع موهبة", "خامس موهبة", "سادس موهبة"]

def to_excel(df):
    out = BytesIO()
    with pd.ExcelWriter(out, engine='openpyxl') as writer:
        df.to_excel(writer, index=True, sheet_name='الجدول')
        writer.sheets['الجدول'].views.sheetView[0].rightToLeft = True
    return out.getvalue()

def build_schedule(quotas, allow_7):
    with get_conn() as conn:
        teachers = conn.execute("SELECT name, subject, day_off FROM teachers").fetchall()
        if not teachers:
            return False, "أضف معلمين أولاً"
        conn.execute("DELETE FROM schedule")
        active_p = PERIODS if allow_7 else PERIODS[:-1]
        slots = [(d, p) for d in DAYS for p in active_p]
        t_busy, g_busy = set(), set()

        for grade, count in quotas.items():
            done = 0
            random.shuffle(slots)
            for d, p in slots:
                if done >= count:
                    break
                if (d, p, grade) in g_busy:
                    continue
                avail = [(t, s) for t, s, off in teachers if d != off and (d, p, t) not in t_busy]
                if avail:
                    ct, cs = random.choice(avail)
                    conn.execute("INSERT INTO schedule VALUES (?,?,?,?,?)", (d, p, grade, ct, cs))
                    t_busy.add((d, p, ct))
                    g_busy.add((d, p, grade))
                    done += 1
    return True, "تم توليد الجدول بنجاح"

def main():
    init_db()
    st.title("🎓 نظام إدارة جداول فصول موهبة")
    t1, t2, t3 = st.tabs(["🏫 الجدول العام", "👨‍🏫 جدول المعلم", "⚙️ الإدارة"])

    with t1:
        with get_conn() as conn:
            df = pd.read_sql_query("SELECT * FROM schedule", conn)
        if df.empty:
            st.info("الجدول فارغ، قم بتوليده من تبويب الإدارة.")
        else:
            mode = st.selectbox("عرض:", ["الكل"] + GRADES)
            grid = pd.DataFrame(index=PERIODS, columns=DAYS).fillna("—")
            if mode != "الكل":
                for _, r in df[df['grade'] == mode].iterrows():
                    grid.loc[r['period'], r['day']] = f"{r['subject']} ({r['teacher']})"
            else:
                grid = grid.replace("—", "")
                for _, r in df.iterrows():
                    cur = grid.loc[r['period'], r['day']]
                    grid.loc[r['period'], r['day']] = (cur + f" | [{r['grade']}: {r['teacher']}]").strip(" | ")
                grid = grid.replace("", "—")
            st.table(grid)
            st.download_button("📥 تحميل Excel", to_excel(grid), f"جدول_{mode}.xlsx")

    with t2:
        with get_conn() as conn:
            t_list = [r[0] for r in conn.execute("SELECT name FROM teachers").fetchall()]
        if t_list:
            sel = st.selectbox("اختر المعلم:", t_list)
            with get_conn() as conn:
                dft = pd.read_sql_query("SELECT * FROM schedule WHERE teacher=?", conn, params=(sel,))
            t_grid = pd.DataFrame(index=PERIODS, columns=DAYS).fillna("فراغ")
            for _, r in dft.iterrows():
                t_grid.loc[r['period'], r['day']] = f"{r['grade']} ({r['subject']})"
            st.table(t_grid)
            st.download_button("📥 تحميل جدول المعلم", to_excel(t_grid), f"جدول_{sel}.xlsx")

    with t3:
        entered = st.text_input("رمز الإدارة:", type="password")
        if entered == ADMIN_PASS:
            c1, c2 = st.columns(2)
            with c1:
                st.subheader("المعلمون")
                name = st.text_input("الاسم:")
                subj = st.text_input("المادة/الوحدة:")
                off = st.selectbox("يوم التفريغ:", ["لا يوجد"] + DAYS)
                if st.button("➕ إضافة") and name and subj:
                    with get_conn() as conn:
                        conn.execute("INSERT OR REPLACE INTO teachers VALUES (?,?,?)", (name.strip(), subj.strip(), off))
                    st.rerun()
                with get_conn() as conn:
                    df_t = pd.read_sql_query("SELECT name AS المعلم, subject AS المادة, day_off AS التفريغ FROM teachers", conn)
                st.dataframe(df_t, use_container_width=True)
                if st.button("🗑️ مسح المعلمين"):
                    with get_conn() as conn:
                        conn.execute("DELETE FROM teachers")
                    st.rerun()

            with c2:
                st.subheader("التوليد والتعديل")
                q4 = st.number_input("حصص رابع:", 0, 35, 8)
                q5 = st.number_input("حصص خامس:", 0, 35, 8)
                q6 = st.number_input("حصص سادس:", 0, 35, 8)
                a7 = st.checkbox("تضمين الحصة السابعة")
                if st.button("⚡ توليد الجدول"):
                    ok, msg = build_schedule({"رابع موهبة": q4, "خامس موهبة": q5, "سادس موهبة": q6}, a7)
                    st.success(msg) if ok else st.error(msg)
                    if ok:
                        st.rerun()

                st.divider()
                md = st.selectbox("اليوم:", DAYS, key="d")
                mp = st.selectbox("الحصة:", PERIODS, key="p")
                mg = st.selectbox("الصف:", GRADES, key="g")
                with get_conn() as conn:
                    opts = conn.execute("SELECT name, subject FROM teachers").fetchall()
                if opts:
                    mt = st.selectbox("المعلم:", opts, format_func=lambda x: f"{x[0]} ({x[1]})")
                    if st.button("💾 تثبيت الحصة"):
                        with get_conn() as conn:
                            conf = conn.execute("SELECT grade FROM schedule WHERE day=? AND period=? AND teacher=? AND grade!=?", (md, mp, mt[0], mg)).fetchone()
                            if conf:
                                st.error(f"تعارض مع {conf[0]}")
                            else:
                                conn.execute("REPLACE INTO schedule VALUES (?,?,?,?,?)", (md, mp, mg, mt[0], mt[1]))
                                st.rerun()
        elif entered != "":
            st.error("رمز الإدارة غير صحيح")

if __name__ == "__main__":
    main()
