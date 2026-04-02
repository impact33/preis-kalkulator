import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import io

st.set_page_config(page_title="Preisermittlung PRO", layout="wide")
st.title("🧾 Preisermittlung PRO – Web Version (Cloud)")

# ====================== DATENBANK ======================
def get_db_connection():
    return sqlite3.connect('preise_pro.db')

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    price REAL NOT NULL,
                    unit TEXT NOT NULL)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    street TEXT,
                    zip TEXT,
                    city TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY,
                    customer_id INTEGER,
                    date TEXT,
                    mwst_rate REAL DEFAULT 19.0,
                    notes TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS order_items (
                    id INTEGER PRIMARY KEY,
                    order_id INTEGER,
                    name TEXT,
                    qty REAL,
                    unit TEXT,
                    price_per REAL)''')
    
    # Beispieldaten
    c.execute("SELECT COUNT(*) FROM products")
    if c.fetchone()[0] == 0:
        samples = [
            ("Rasenschnitt", 5.50, "m²"),
            ("Hecke schneiden", 12.00, "m"),
            ("Stundenarbeit", 45.00, "Std"),
            ("Materiallieferung", 2.80, "Stück"),
            ("Boden verlegen", 38.00, "m²"),
        ]
        c.executemany("INSERT INTO products (name, price, unit) VALUES (?,?,?)", samples)
    conn.commit()
    conn.close()

init_db()

# ====================== SIDEBAR – DATENBANK BACKUP ======================
with st.sidebar:
    st.header("💾 Datenbank sichern")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("⬇️ DB herunterladen"):
            with open('preise_pro.db', 'rb') as f:
                st.download_button(
                    label="preise_pro.db herunterladen",
                    data=f.read(),
                    file_name="preise_pro.db",
                    mime="application/octet-stream"
                )
    with col2:
        uploaded = st.file_uploader("⬆️ DB hochladen", type="db", key="db_upload")
        if uploaded is not None:
            with open('preise_pro.db', 'wb') as f:
                f.write(uploaded.getbuffer())
            st.success("✅ Datenbank wurde erfolgreich hochgeladen!")
            st.rerun()

    st.divider()
    st.caption("Preisermittlung PRO – Cloud Version")

# ====================== HAUPTNAVIGATION ======================
page = st.sidebar.selectbox("Menü", 
    ["🏠 Start", "➕ Neuer Auftrag", "📦 Produkte verwalten", 
     "👥 Kunden verwalten", "📋 Gespeicherte Aufträge"])

# ====================== START ======================
if page == "🏠 Start":
    st.success("✅ Deine Web-App läuft jetzt auf Streamlit Cloud!")
    st.info("Wähle links im Menü, was du machen möchtest.\n\nTipp: Nutze die Datenbank-Buttons in der Sidebar, um deine Produkte, Kunden und Aufträge zu sichern.")

# ====================== PRODUKTE ======================
elif page == "📦 Produkte verwalten":
    st.subheader("📦 Produkte verwalten")
    col1, col2 = st.columns([3,1])
    with col1:
        name = st.text_input("Name der Leistung / des Produkts")
        price = st.number_input("Preis pro Einheit (€)", value=0.0, step=0.01)
        unit = st.text_input("Einheit (m², m, Std, Stück...)", value="m²")
        if st.button("➕ Produkt speichern"):
            if name:
                conn = get_db_connection()
                c = conn.cursor()
                c.execute("INSERT INTO products (name, price, unit) VALUES (?,?,?)", (name, price, unit))
                conn.commit()
                conn.close()
                st.success(f"✅ {name} wurde gespeichert!")
                st.rerun()

    st.subheader("Alle Produkte")
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT id, name, price, unit FROM products ORDER BY name", conn)
    conn.close()
    st.dataframe(df, use_container_width=True)

# ====================== KUNDEN ======================
elif page == "👥 Kunden verwalten":
    st.subheader("👥 Neuen Kunden anlegen")
    name = st.text_input("Name")
    street = st.text_input("Straße")
    zipc = st.text_input("PLZ")
    city = st.text_input("Ort")
    if st.button("Kunden speichern"):
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("INSERT INTO customers (name, street, zip, city) VALUES (?,?,?,?)", (name, street, zipc, city))
        conn.commit()
        conn.close()
        st.success("✅ Kunde gespeichert!")
        st.rerun()

    st.subheader("Alle Kunden")
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT id, name, street, zip, city FROM customers ORDER BY name", conn)
    conn.close()
    st.dataframe(df, use_container_width=True)

# ====================== NEUER AUFTRAG ======================
elif page == "➕ Neuer Auftrag":
    st.subheader("➕ Neuen Auftrag anlegen")

    conn = get_db_connection()
    customers = pd.read_sql_query("SELECT id, name FROM customers ORDER BY name", conn)
    conn.close()
    cust_options = ["— Bitte Kunden wählen —"] + customers['name'].tolist()
    selected_customer = st.selectbox("Kunde", cust_options)

    mwst_rate = st.number_input("MwSt-Satz (%)", value=19.0, step=0.1)

    if 'order_items' not in st.session_state:
        st.session_state.order_items = []

    with st.expander("➕ Neue Position hinzufügen", expanded=True):
        conn = get_db_connection()
        prods = pd.read_sql_query("SELECT name, price, unit FROM products ORDER BY name", conn)
        conn.close()
        prod_names = prods['name'].tolist()
        
        col1, col2, col3, col4 = st.columns([3,1,1,1])
        with col1:
            prod_name = st.selectbox("Produkt / Leistung", prod_names, key="prod_sel")
        with col2:
            qty = st.number_input("Menge", value=1.0, step=0.1, key="qty")
        with col3:
            unit = st.text_input("Einheit", value=prods[prods['name']==prod_name]['unit'].iloc[0] if not prods.empty else "Stück", key="unit")
        with col4:
            price = st.number_input("Einzelpreis €", value=float(prods[prods['name']==prod_name]['price'].iloc[0]) if not prods.empty else 0.0, step=0.01, key="price")

        if st.button("Position hinzufügen"):
            st.session_state.order_items.append({
                "name": prod_name,
                "qty": qty,
                "unit": unit,
                "price": price
            })
            st.rerun()

    st.subheader("Aktuelle Positionen")
    if st.session_state.order_items:
        df_items = pd.DataFrame(st.session_state.order_items)
        df_items['subtotal'] = df_items['qty'] * df_items['price']
        st.dataframe(df_items[['name', 'qty', 'unit', 'price', 'subtotal']], use_container_width=True)

        total_net = df_items['subtotal'].sum()
        mwst_amount = total_net * mwst_rate / 100
        total_gross = total_net + mwst_amount

        st.markdown(f"**Netto:** {total_net:.2f} €  **MwSt ({mwst_rate}%):** {mwst_amount:.2f} €  **Brutto:** {total_gross:.2f} €")

        if st.button("💾 Auftrag speichern"):
            if selected_customer == "— Bitte Kunden wählen —":
                st.warning("Bitte einen Kunden auswählen!")
            else:
                conn = get_db_connection()
                c = conn.cursor()
                cust_id = customers[customers['name'] == selected_customer]['id'].iloc[0]
                c.execute("INSERT INTO orders (customer_id, date, mwst_rate) VALUES (?,?,?)",
                          (cust_id, datetime.now().strftime("%Y-%m-%d %H:%M"), mwst_rate))
                order_id = c.lastrowid
                for item in st.session_state.order_items:
                    c.execute("INSERT INTO order_items (order_id, name, qty, unit, price_per) VALUES (?,?,?,?,?)",
                              (order_id, item['name'], item['qty'], item['unit'], item['price']))
                conn.commit()
                conn.close()
                st.success(f"✅ Auftrag #{order_id} wurde gespeichert!")
                st.session_state.order_items = []
                st.rerun()

        if st.button("📄 Als HTML/PDF exportieren"):
            html = f"""<h1>Auftrag / Angebot</h1>
            <p><strong>Datum:</strong> {datetime.now().strftime("%d.%m.%Y %H:%M")}</p>
            <h2>Kunde: {selected_customer}</h2>
            <table border="1" style="width:100%; border-collapse:collapse;">
            <tr><th>Leistung</th><th>Menge</th><th>Einheit</th><th>Einzelpreis</th><th>Gesamt</th></tr>"""
            for item in st.session_state.order_items:
                html += f"<tr><td>{item['name']}</td><td>{item['qty']}</td><td>{item['unit']}</td><td>{item['price']:.2f} €</td><td>{item['qty']*item['price']:.2f} €</td></tr>"
            html += f"</table><h3 style='text-align:right'>Netto: {total_net:.2f} €</h3>"
            html += f"<h3 style='text-align:right'>MwSt ({mwst_rate}%): {mwst_amount:.2f} €</h3>"
            html += f"<h2 style='text-align:right;color:green'>Brutto: {total_gross:.2f} €</h2>"
            
            st.download_button("⬇️ HTML-Datei herunterladen (danach Strg+P → Als PDF speichern)", 
                               data=html, file_name=f"auftrag_{datetime.now().strftime('%Y%m%d_%H%M')}.html",
                               mime="text/html")
    else:
        st.info("Noch keine Positionen hinzugefügt.")

# ====================== GESPEICHERTE AUFTRÄGE ======================
elif page == "📋 Gespeicherte Aufträge":
    st.subheader("📋 Gespeicherte Aufträge")
    conn = get_db_connection()
    df = pd.read_sql_query("""
        SELECT o.id, o.date, c.name as kunde, 
               ROUND((SELECT SUM(qty*price_per) FROM order_items WHERE order_id=o.id),2) as netto,
               o.mwst_rate,
               ROUND((SELECT SUM(qty*price_per) FROM order_items WHERE order_id=o.id) * (1 + o.mwst_rate/100),2) as brutto
        FROM orders o 
        LEFT JOIN customers c ON o.customer_id = c.id 
        ORDER BY o.id DESC""", conn)
    conn.close()
    st.dataframe(df, use_container_width=True)
    st.info("Doppelklick-Funktion kann später noch eingebaut werden – die Aufträge sind aber alle gespeichert.")

st.sidebar.caption("© 2026 – Dein persönlicher Preisermittler")
